GRANT USAGE ON SCHEMA public TO terrafleet_lectura, terrafleet_escritura;

GRANT SELECT ON empresas, equipos, reservas TO terrafleet_lectura, terrafleet_escritura;

GRANT INSERT ON equipos, reservas TO terrafleet_escritura;

GRANT UPDATE (estado, referencia_pago, encolada, aviso_publicado) ON reservas TO terrafleet_escritura;

GRANT USAGE ON SEQUENCE equipos_codigo TO terrafleet_escritura;
