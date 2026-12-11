INSERT INTO empresas (id, nombre, correo, ciudad, condiciones, hora_apertura, hora_cierre) VALUES
    ('EMP-001', 'Maquistore', '{{CORREO_EMPRESA}}', 'Trujillo', 'Presentar DNI o RUC al recibir el equipo. El combustible corre por cuenta del cliente.', 7, 22)
ON CONFLICT (id) DO UPDATE SET nombre = EXCLUDED.nombre, correo = EXCLUDED.correo;

INSERT INTO equipos (id, empresa_id, nombre, categoria, marca, ciudad, tarifa_dia, unidad, con_operador, descripcion) VALUES
    ('EQ-001', 'EMP-001', 'Excavadora 320', 'Excavadora', 'Caterpillar', 'Trujillo', 1200.00, 'dia', TRUE, 'Excavadora de 20 toneladas para movimiento de tierras'),
    ('EQ-002', 'EMP-001', 'Retroexcavadora 310L', 'Retroexcavadora', 'John Deere', 'Trujillo', 650.00, 'dia', FALSE, 'Retroexcavadora para zanjas y obras urbanas'),
    ('EQ-004', 'EMP-001', 'Rodillo vibratorio CA2500', 'Rodillo compactador', 'Dynapac', 'Trujillo', 600.00, 'dia', FALSE, 'Rodillo para compactar bases y asfalto'),
    ('EQ-005', 'EMP-001', 'Minicargador S650', 'Minicargador', 'Bobcat', 'Trujillo', 95.00, 'hora', TRUE, 'Minicargador para limpieza de obra y carga de material')
ON CONFLICT (id) DO NOTHING;


INSERT INTO reservas (equipo_id, cliente_id, cliente_correo, fecha_inicio, fecha_fin, monto, estado, destino, destino_latitud, destino_longitud, clave_idempotencia, referencia_pago, encolada, aviso_publicado)
SELECT v.equipo, 'demo-' || v.cliente, v.cliente || '@correo.pe', CURRENT_DATE + v.inicio, CURRENT_DATE + v.inicio + v.dias - 1,
    e.tarifa_dia * v.dias, v.estado,
    CASE WHEN v.n = 10 THEN 'Obra Huanchaco, Av. La Ribera' END, CASE WHEN v.n = 10 THEN -8.079000 END, CASE WHEN v.n = 10 THEN -79.118000 END, 'demo-' || v.n, CASE WHEN v.estado = 'confirmada' THEN 'pago-demo-' || v.n END, TRUE, TRUE
FROM (VALUES
        (1, 'EQ-001', 'obras.andina', -172, 5, 'confirmada'),
        (2, 'EQ-001', 'constructora.sol', -150, 7, 'confirmada'),
        (3, 'EQ-001', 'vial.norte', -141, 4, 'confirmada'),
        (4, 'EQ-001', 'agro.chavimochic', -118, 6, 'confirmada'),
        (5, 'EQ-001', 'inmobiliaria.pacifico', -104, 3, 'cancelada'),
        (6, 'EQ-001', 'minera.sierra', -86, 8, 'confirmada'),
        (7, 'EQ-001', 'obras.andina', -63, 5, 'confirmada'),
        (8, 'EQ-001', 'constructora.sol', -45, 4, 'confirmada'),
        (9, 'EQ-001', 'vial.norte', -28, 7, 'confirmada'),
        (10, 'EQ-001', 'agro.chavimochic', -5, 6, 'confirmada'),
        (12, 'EQ-002', 'minera.sierra', -165, 6, 'confirmada'),
        (13, 'EQ-002', 'obras.andina', -140, 8, 'confirmada'),
        (14, 'EQ-002', 'constructora.sol', -122, 4, 'confirmada'),
        (15, 'EQ-002', 'vial.norte', -95, 5, 'confirmada'),
        (16, 'EQ-002', 'agro.chavimochic', -80, 3, 'rechazada'),
        (17, 'EQ-002', 'inmobiliaria.pacifico', -58, 7, 'confirmada'),
        (18, 'EQ-002', 'minera.sierra', -37, 6, 'confirmada'),
        (19, 'EQ-002', 'obras.andina', -20, 4, 'confirmada'),
        (20, 'EQ-002', 'constructora.sol', -4, 4, 'confirmada'),
        (21, 'EQ-004', 'vial.norte', -160, 4, 'confirmada'),
        (22, 'EQ-004', 'agro.chavimochic', -130, 5, 'confirmada'),
        (23, 'EQ-004', 'inmobiliaria.pacifico', -100, 6, 'confirmada'),
        (24, 'EQ-004', 'minera.sierra', -72, 4, 'confirmada'),
        (25, 'EQ-004', 'obras.andina', -50, 7, 'confirmada'),
        (26, 'EQ-004', 'constructora.sol', -30, 5, 'confirmada'),
        (27, 'EQ-004', 'vial.norte', -10, 3, 'confirmada')
    ) AS v (n, equipo, cliente, inicio, dias, estado)
    JOIN equipos e ON e.id = v.equipo
ON CONFLICT DO NOTHING;

INSERT INTO reservas (equipo_id, cliente_id, cliente_correo, fecha_inicio, fecha_fin, por_horas, hora_inicio, hora_fin, monto, estado, destino, destino_latitud, destino_longitud, clave_idempotencia, referencia_pago, encolada, aviso_publicado)
SELECT 'EQ-005', 'demo-' || v.cliente, v.cliente || '@correo.pe', CURRENT_DATE + v.dia, CURRENT_DATE + v.dia, TRUE, v.desde, v.hasta,
    e.tarifa_dia * (v.hasta - v.desde), 'confirmada', 'Obra en ' || v.lugar, v.latitud, v.longitud, 'demo-' || v.n, 'pago-demo-' || v.n, TRUE, TRUE
FROM (VALUES
        (31, 'obras.andina', -150, 8, 16, 'La Esperanza', -8.071000, -79.050000),
        (32, 'vial.norte', -110, 7, 13, 'Víctor Larco', -8.135000, -79.040000),
        (33, 'constructora.sol', -75, 8, 17, 'El Porvenir', -8.080000, -78.995000),
        (34, 'agro.chavimochic', -40, 7, 12, 'Moche', -8.170000, -79.010000),
        (35, 'minera.sierra', -12, 9, 18, 'Florencia de Mora', -8.083000, -79.025000)
    ) AS v (n, cliente, dia, desde, hasta, lugar, latitud, longitud)
    JOIN equipos e ON e.id = 'EQ-005'
ON CONFLICT DO NOTHING;
