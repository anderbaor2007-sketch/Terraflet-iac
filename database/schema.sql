CREATE EXTENSION IF NOT EXISTS btree_gist;

CREATE TABLE IF NOT EXISTS empresas (
    id TEXT PRIMARY KEY,
    nombre TEXT NOT NULL,
    correo TEXT NOT NULL,
    telefono TEXT NOT NULL DEFAULT '' CHECK (telefono ~ '^(\+?[0-9][0-9 ]{6,15})?$'),
    ciudad TEXT NOT NULL,
    condiciones TEXT NOT NULL DEFAULT '',
    terminos TEXT NOT NULL DEFAULT '' CHECK (length(terminos) <= 20000),
    terminos_pdf BOOLEAN NOT NULL DEFAULT FALSE,
    dias_minimos INTEGER NOT NULL DEFAULT 1,
    dias_maximos INTEGER NOT NULL DEFAULT 180,
    hora_apertura SMALLINT NOT NULL DEFAULT 0 CHECK (hora_apertura BETWEEN 0 AND 23),
    hora_cierre SMALLINT NOT NULL DEFAULT 24 CHECK (hora_cierre BETWEEN 1 AND 24),
    suspendida BOOLEAN NOT NULL DEFAULT FALSE,
    creado TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (dias_minimos BETWEEN 1 AND dias_maximos AND dias_maximos <= 180),
    CHECK (hora_apertura < hora_cierre)
);

CREATE SEQUENCE IF NOT EXISTS equipos_codigo START 1001;

CREATE TABLE IF NOT EXISTS equipos (
    id TEXT PRIMARY KEY DEFAULT 'EQ-' || nextval('equipos_codigo'),
    empresa_id TEXT NOT NULL REFERENCES empresas (id),
    nombre TEXT NOT NULL,
    categoria TEXT NOT NULL CHECK (categoria IN ('Cargador frontal', 'Excavadora', 'Minicargador', 'Montacargas', 'Retroexcavadora', 'Rodillo compactador')),
    marca TEXT NOT NULL,
    ciudad TEXT NOT NULL CHECK (ciudad IN ('Trujillo', 'Piura', 'Lima', 'Chimbote')),
    tarifa_dia NUMERIC(10, 2) NOT NULL CHECK (tarifa_dia > 0),
    unidad TEXT NOT NULL DEFAULT 'dia' CHECK (unidad IN ('dia', 'hora')),
    con_operador BOOLEAN NOT NULL DEFAULT FALSE,
    descripcion TEXT NOT NULL DEFAULT '',
    mantenimiento_falla TEXT,
    mantenimiento_desde DATE,
    mantenimiento_hasta DATE,
    activo BOOLEAN NOT NULL DEFAULT TRUE,
    retiro_motivo TEXT,
    retirado_por TEXT,
    retirado TIMESTAMPTZ,
    creado TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK ((mantenimiento_hasta IS NULL) = (mantenimiento_falla IS NULL)),
    CHECK (mantenimiento_hasta IS NULL OR mantenimiento_hasta >= mantenimiento_desde)
);

CREATE INDEX IF NOT EXISTS equipos_busqueda ON equipos (lower(ciudad), lower(categoria), lower(marca), tarifa_dia);

CREATE UNIQUE INDEX IF NOT EXISTS equipos_sin_duplicado ON equipos (empresa_id, lower(nombre), lower(marca), lower(ciudad)) WHERE activo;

CREATE TABLE IF NOT EXISTS reservas (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    equipo_id TEXT NOT NULL REFERENCES equipos (id),
    cliente_id TEXT NOT NULL,
    cliente_correo TEXT NOT NULL,
    fecha_inicio DATE NOT NULL,
    fecha_fin DATE NOT NULL,
    por_horas BOOLEAN NOT NULL DEFAULT FALSE,
    hora_inicio SMALLINT NOT NULL DEFAULT 0 CHECK (hora_inicio BETWEEN 0 AND 23),
    hora_fin SMALLINT NOT NULL DEFAULT 24 CHECK (hora_fin BETWEEN 1 AND 24),
    destino TEXT,
    destino_latitud NUMERIC(9, 6) CHECK (destino_latitud BETWEEN -18.5 AND 0),
    destino_longitud NUMERIC(9, 6) CHECK (destino_longitud BETWEEN -81.5 AND -68.5),
    monto NUMERIC(12, 2) NOT NULL CHECK (monto > 0),
    estado TEXT NOT NULL DEFAULT 'pendiente' CHECK (estado IN ('pendiente', 'confirmada', 'rechazada', 'cancelada')),
    clave_idempotencia TEXT NOT NULL,
    encolada BOOLEAN NOT NULL DEFAULT FALSE,
    aviso_publicado BOOLEAN NOT NULL DEFAULT FALSE,
    referencia_pago TEXT,
    motivo_cancelacion TEXT,
    reembolso NUMERIC(12, 2) CHECK (reembolso >= 0),
    reembolso_referencia TEXT,
    modificado_por TEXT,
    modificado TIMESTAMPTZ,
    creado TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (fecha_fin >= fecha_inicio),
    CHECK (NOT por_horas OR (fecha_fin = fecha_inicio AND hora_fin > hora_inicio)),
    CHECK (por_horas OR (hora_inicio = 0 AND hora_fin = 24)),
    CHECK ((destino_latitud IS NULL) = (destino_longitud IS NULL)),
    UNIQUE (cliente_id, clave_idempotencia),
    CONSTRAINT reservas_sin_cruce EXCLUDE USING gist (
        equipo_id WITH =,
        tsrange(fecha_inicio + make_interval(hours => hora_inicio), fecha_fin + make_interval(hours => hora_fin), '[)') WITH &&
    ) WHERE (estado IN ('pendiente', 'confirmada'))
);

CREATE INDEX IF NOT EXISTS reservas_equipo_fechas ON reservas (equipo_id, fecha_inicio, fecha_fin);

CREATE INDEX IF NOT EXISTS reservas_pendientes ON reservas (creado) WHERE estado = 'pendiente';

CREATE TABLE IF NOT EXISTS sanciones (
    id BIGSERIAL PRIMARY KEY,
    correo TEXT NOT NULL,
    rol TEXT NOT NULL CHECK (rol IN ('cliente', 'empresa')),
    accion TEXT NOT NULL CHECK (accion IN ('advertencia', 'congelamiento', 'reactivacion', 'eliminacion')),
    motivo TEXT NOT NULL,
    detalle TEXT NOT NULL CHECK (length(detalle) BETWEEN 10 AND 500),
    autor TEXT NOT NULL,
    creado TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS sanciones_correo ON sanciones (lower(correo), creado);

CREATE TABLE IF NOT EXISTS notificaciones (
    id BIGSERIAL PRIMARY KEY,
    tipo TEXT NOT NULL CHECK (tipo IN ('cliente', 'empresa', 'equipo', 'reserva', 'cuenta', 'aviso')),
    destinatario TEXT,
    texto TEXT NOT NULL,
    leida BOOLEAN NOT NULL DEFAULT FALSE,
    origen TEXT UNIQUE,
    creado TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS notificaciones_recientes ON notificaciones (creado DESC);

CREATE INDEX IF NOT EXISTS notificaciones_destinatario ON notificaciones (lower(destinatario), creado DESC);

CREATE OR REPLACE FUNCTION limitar_pendientes() RETURNS trigger LANGUAGE plpgsql AS 'BEGIN PERFORM pg_advisory_xact_lock(hashtext(NEW.cliente_id)); IF (SELECT count(*) FROM reservas WHERE cliente_id = NEW.cliente_id AND estado = ''pendiente'') >= 3 THEN RAISE EXCEPTION ''limite_pendientes''; END IF; IF (SELECT count(*) FROM reservas WHERE cliente_id = NEW.cliente_id AND estado IN (''pendiente'', ''confirmada'') AND fecha_fin >= CAST(now() AT TIME ZONE ''America/Lima'' AS date)) >= 10 THEN RAISE EXCEPTION ''limite_vigentes''; END IF; RETURN NEW; END';

CREATE OR REPLACE TRIGGER reservas_limite BEFORE INSERT ON reservas FOR EACH ROW EXECUTE FUNCTION limitar_pendientes();

CREATE OR REPLACE FUNCTION avisar_empresa() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS 'BEGIN INSERT INTO notificaciones (tipo, texto) VALUES (''empresa'', ''Nueva empresa registrada: '' || NEW.nombre || '' ('' || NEW.id || '', '' || NEW.correo || '')''); RETURN NEW; END';

CREATE OR REPLACE TRIGGER empresas_aviso AFTER INSERT ON empresas FOR EACH ROW EXECUTE FUNCTION avisar_empresa();

CREATE OR REPLACE FUNCTION avisar_equipo() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS 'DECLARE empresa TEXT; BEGIN SELECT nombre INTO empresa FROM empresas WHERE id = NEW.empresa_id; IF TG_OP = ''INSERT'' THEN INSERT INTO notificaciones (tipo, texto) VALUES (''equipo'', empresa || '' registró el equipo '' || NEW.id || '': '' || NEW.nombre || '' ('' || NEW.marca || '', '' || NEW.ciudad || '')''); ELSIF OLD.activo AND NOT NEW.activo THEN INSERT INTO notificaciones (tipo, texto) VALUES (''equipo'', empresa || '' retiró el equipo '' || NEW.id || '' ('' || NEW.nombre || ''). Motivo: '' || COALESCE(NEW.retiro_motivo, ''sin motivo'')); ELSIF NEW.mantenimiento_hasta IS NOT NULL AND OLD.mantenimiento_hasta IS DISTINCT FROM NEW.mantenimiento_hasta THEN INSERT INTO notificaciones (tipo, texto) VALUES (''equipo'', empresa || '' envió a mantenimiento el equipo '' || NEW.id || '' hasta el '' || NEW.mantenimiento_hasta || ''. Falla: '' || NEW.mantenimiento_falla); END IF; RETURN NEW; END';

CREATE OR REPLACE TRIGGER equipos_aviso AFTER INSERT OR UPDATE ON equipos FOR EACH ROW EXECUTE FUNCTION avisar_equipo()
