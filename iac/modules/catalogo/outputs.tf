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
  }
}

output "fotos_dominio" {
  value = module.fotos.dominio
}
