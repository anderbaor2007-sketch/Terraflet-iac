output "funciones_api" {
  value = {
    "consultar-telemetria" = {
      nombre     = module.consultar.nombre
      invoke_arn = module.consultar.invoke_arn
    }
  }
}

output "funciones" {
  value = [module.procesar.nombre, module.consultar.nombre]
}

output "stream_nombre" {
  value = aws_kinesis_stream.telemetria.name
}

output "tabla" {
  value = aws_dynamodb_table.telemetria.name
}

output "athena_workgroup" {
  value = aws_athena_workgroup.historico.name
}

output "simulador" {
  value = {
    endpoint = data.aws_iot_endpoint.datos.endpoint_address
    tema     = "${var.prefijo}/equipos"
    geocerca = var.geocerca
    equipos = {
      for equipo, empresa in var.dispositivos : equipo => {
        empresa_id  = empresa
        certificado = aws_iot_certificate.equipo[equipo].certificate_pem
        llave       = aws_iot_certificate.equipo[equipo].private_key
      }
    }
  }
  sensitive = true

  depends_on = [
    aws_iot_policy_attachment.equipo,
    aws_iot_thing_principal_attachment.equipo,
  ]
}
