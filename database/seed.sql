INSERT INTO empresas (id, nombre, correo, ciudad) VALUES
    ('EMP-001', 'Maquinarias del Norte', '{{CORREO_EMPRESA}}', 'Trujillo'),
    ('EMP-002', 'Equipos Piura', '{{CORREO_EMPRESA}}', 'Piura')
ON CONFLICT (id) DO UPDATE SET correo = EXCLUDED.correo;

INSERT INTO equipos (id, empresa_id, nombre, categoria, marca, ciudad, tarifa_dia, descripcion) VALUES
    ('EQ-001', 'EMP-001', 'Excavadora 320', 'Excavadora', 'Caterpillar', 'Trujillo', 1200.00, 'Excavadora de 20 toneladas para movimiento de tierras'),
    ('EQ-002', 'EMP-001', 'Retroexcavadora 310L', 'Retroexcavadora', 'John Deere', 'Trujillo', 650.00, 'Retroexcavadora para zanjas y obras urbanas'),
    ('EQ-003', 'EMP-002', 'Cargador frontal WA380', 'Cargador frontal', 'Komatsu', 'Piura', 950.00, 'Cargador frontal para acarreo de material'),
    ('EQ-004', 'EMP-001', 'Rodillo vibratorio CA2500', 'Rodillo compactador', 'Dynapac', 'Trujillo', 600.00, 'Rodillo para compactar bases y asfalto'),
    ('EQ-005', 'EMP-002', 'Minicargador S650', 'Minicargador', 'Bobcat', 'Piura', 420.00, 'Minicargador para espacios reducidos'),
    ('EQ-006', 'EMP-002', 'Montacargas 8FG25', 'Montacargas', 'Toyota', 'Piura', 300.00, 'Montacargas de 2.5 toneladas para almacén')
ON CONFLICT (id) DO NOTHING;
