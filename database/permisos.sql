GRANT USAGE ON SCHEMA public TO terrafleet_lectura, terrafleet_escritura;

GRANT SELECT ON empresas, equipos, reservas TO terrafleet_lectura;

GRANT SELECT ON empresas, equipos, reservas, sanciones, notificaciones TO terrafleet_escritura;

GRANT INSERT ON equipos, reservas, sanciones, notificaciones TO terrafleet_escritura;

GRANT UPDATE (estado, referencia_pago, encolada, aviso_publicado, fecha_inicio, fecha_fin, hora_inicio, hora_fin, monto, motivo_cancelacion, reembolso, reembolso_referencia, modificado_por, modificado) ON reservas TO terrafleet_escritura;

GRANT UPDATE (condiciones, terminos, terminos_pdf, dias_minimos, dias_maximos, hora_apertura, hora_cierre, telefono, suspendida) ON empresas TO terrafleet_escritura;

GRANT UPDATE (nombre, categoria, marca, ciudad, tarifa_dia, unidad, con_operador, descripcion, mantenimiento_falla, mantenimiento_desde, mantenimiento_hasta, activo, retiro_motivo, retirado_por, retirado) ON equipos TO terrafleet_escritura;

GRANT UPDATE (leida) ON notificaciones TO terrafleet_escritura;

GRANT USAGE ON SEQUENCE equipos_codigo, sanciones_id_seq, notificaciones_id_seq TO terrafleet_escritura
