CREATE EXTENSION IF NOT EXISTS btree_gist;

CREATE TABLE IF NOT EXISTS empresas (
    id TEXT PRIMARY KEY,
    nombre TEXT NOT NULL,
    correo TEXT NOT NULL,
    ciudad TEXT NOT NULL,
    creado TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE SEQUENCE IF NOT EXISTS equipos_codigo START 1001;

CREATE TABLE IF NOT EXISTS equipos (
    id TEXT PRIMARY KEY DEFAULT 'EQ-' || nextval('equipos_codigo'),
    empresa_id TEXT NOT NULL REFERENCES empresas (id),
    nombre TEXT NOT NULL,
    categoria TEXT NOT NULL,
    marca TEXT NOT NULL,
    ciudad TEXT NOT NULL,
    tarifa_dia NUMERIC(10, 2) NOT NULL CHECK (tarifa_dia > 0),
    descripcion TEXT NOT NULL DEFAULT '',
    activo BOOLEAN NOT NULL DEFAULT TRUE,
    creado TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS equipos_busqueda ON equipos (lower(ciudad), lower(categoria), lower(marca), tarifa_dia);

CREATE TABLE IF NOT EXISTS reservas (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    equipo_id TEXT NOT NULL REFERENCES equipos (id),
    cliente_id TEXT NOT NULL,
    cliente_correo TEXT NOT NULL,
    fecha_inicio DATE NOT NULL,
    fecha_fin DATE NOT NULL,
    monto NUMERIC(12, 2) NOT NULL,
    estado TEXT NOT NULL DEFAULT 'pendiente' CHECK (estado IN ('pendiente', 'confirmada', 'rechazada')),
    clave_idempotencia TEXT NOT NULL,
    encolada BOOLEAN NOT NULL DEFAULT FALSE,
    aviso_publicado BOOLEAN NOT NULL DEFAULT FALSE,
    referencia_pago TEXT,
    creado TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (fecha_fin >= fecha_inicio),
    UNIQUE (cliente_id, clave_idempotencia),
    CONSTRAINT reservas_sin_cruce EXCLUDE USING gist (
        equipo_id WITH =,
        daterange(fecha_inicio, fecha_fin, '[]') WITH &&
    ) WHERE (estado IN ('pendiente', 'confirmada'))
);

CREATE INDEX IF NOT EXISTS reservas_equipo_fechas ON reservas (equipo_id, fecha_inicio, fecha_fin);
