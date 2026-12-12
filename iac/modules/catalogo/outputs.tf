output "funciones" {
  value = {
    "buscar-equipos" = {
      nombre     = module.buscar_equipos.nombre
      invoke_arn = module.buscar_equipos.invoke_arn
    }
    "ver-disponibilidad" = {
      nombre     = module.ver_disponibilidad.nombre
      invoke_arn = module.ver_disponibilidad.invoke_arn
    }
    "publicar-equipo" = {
      nombre     = module.publicar_equipo.nombre
      invoke_arn = module.publicar_equipo.invoke_arn
    }
    "subir-foto" = {
      nombre     = module.subir_foto.nombre
      invoke_arn = module.subir_foto.invoke_arn
    }
    "crear-reserva" = {
      nombre     = module.crear_reserva.nombre
      invoke_arn = module.crear_reserva.invoke_arn
    }
    "gestionar-flota" = {
      nombre     = module.gestionar_flota.nombre
      invoke_arn = module.gestionar_flota.invoke_arn
    }
    "administrar-reservas" = {
      nombre     = module.administrar_reservas.nombre
      invoke_arn = module.administrar_reservas.invoke_arn
    }
    "administrar-cuentas" = {
      nombre     = module.administrar_cuentas.nombre
      invoke_arn = module.administrar_cuentas.invoke_arn
    }
  }
}

output "validador" {
  value = module.validar_foto.nombre
}

output "fotos_dominio" {
  value = module.fotos.dominio
}
