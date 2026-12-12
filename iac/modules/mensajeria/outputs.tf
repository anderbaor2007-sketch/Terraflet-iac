output "colas" {
  value = {
    for clave, cola in aws_sqs_queue.este : clave => {
      nombre = cola.name
      arn    = cola.arn
      url    = cola.url
    }
  }
}

output "tema_alertas_arn" {
  value = aws_sns_topic.alertas.arn

  depends_on = [aws_sns_topic_subscription.notificaciones]
}

output "identidades_arn" {
  value = var.crear_identidades ? [for identidad in aws_sesv2_email_identity.este : identidad.arn] : [for identidad in data.aws_sesv2_email_identity.existente : identidad.arn]
}
