output "funciones" {
  value = [
    module.cobrar_reserva.nombre,
    module.confirmar_reserva.nombre,
    module.enviar_correo.nombre,
  ]
}
