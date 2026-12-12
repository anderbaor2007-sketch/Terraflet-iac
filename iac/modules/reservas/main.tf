locals {
  consumo = ["sqs:ReceiveMessage", "sqs:DeleteMessage", "sqs:GetQueueAttributes"]
}

resource "aws_secretsmanager_secret" "pasarela" {
  name                    = "${var.prefijo}/pasarela"
  recovery_window_in_days = 0
}

resource "aws_secretsmanager_secret_version" "pasarela" {
  secret_id     = aws_secretsmanager_secret.pasarela.id
  secret_string = var.pasarela_credencial
}

module "cobrar_reserva" {
  source = "../funcion"

  nombre  = "${var.prefijo}-cobrar-reserva"
  codigo  = "${var.codigo_funciones}/cobrar-reserva"
  timeout = 30

  entorno = {
    SECRETO_PASARELA = aws_secretsmanager_secret.pasarela.arn
    PASARELA_URL     = var.pasarela_url
    COLA_RESULTADOS  = var.colas["resultados"].url
  }

  permisos = [
    {
      acciones = local.consumo
      recursos = [var.colas["reservas"].arn]
    },
    {
      acciones = ["sqs:SendMessage"]
      recursos = [var.colas["resultados"].arn]
    },
    {
      acciones = ["secretsmanager:GetSecretValue"]
      recursos = [aws_secretsmanager_secret.pasarela.arn]
    },
  ]
}

module "confirmar_reserva" {
  source = "../funcion"

  nombre      = "${var.prefijo}-confirmar-reserva"
  codigo      = "${var.codigo_funciones}/confirmar-reserva"
  adicionales = [var.codigo_db]
  timeout     = 30

  entorno = merge(var.escritura.entorno, {
    COLA_NOTIFICACIONES = var.colas["notificaciones"].url
  })

  permisos = concat(var.escritura.permisos, [
    {
      acciones = local.consumo
      recursos = [var.colas["resultados"].arn]
    },
    {
      acciones = ["sqs:SendMessage"]
      recursos = [var.colas["notificaciones"].arn]
    },
  ])
}

module "enviar_correo" {
  source = "../funcion"

  nombre      = "${var.prefijo}-enviar-correo"
  codigo      = "${var.codigo_funciones}/enviar-correo"
  adicionales = [var.codigo_db]
  timeout     = 30

  entorno = merge(var.escritura.entorno, {
    REMITENTE = var.remitente
  })

  permisos = concat(var.escritura.permisos, [
    {
      acciones = local.consumo
      recursos = [var.colas["notificaciones"].arn]
    },
    {
      acciones = ["ses:SendEmail"]
      recursos = var.identidades_arn
    },
  ])
}

module "recuperar_reservas" {
  source = "../funcion"

  nombre      = "${var.prefijo}-recuperar-reservas"
  codigo      = "${var.codigo_funciones}/recuperar-reservas"
  adicionales = [var.codigo_db]
  timeout     = 30

  entorno = merge(var.lectura.entorno, {
    COLA_RESULTADOS = var.colas["resultados"].url
    MINUTOS_LIMITE  = tostring(var.minutos_vencimiento)
  })

  permisos = concat(var.lectura.permisos, [
    {
      acciones = ["sqs:SendMessage"]
      recursos = [var.colas["resultados"].arn]
    },
  ])
}

module "horario_reservas" {
  source = "../programada"

  nombre      = "${var.prefijo}-recuperar-reservas"
  expresion   = "rate(5 minutes)"
  funcion_arn = module.recuperar_reservas.arn
}

resource "aws_lambda_event_source_mapping" "cola" {
  for_each = {
    reservas       = module.cobrar_reserva.arn
    resultados     = module.confirmar_reserva.arn
    notificaciones = module.enviar_correo.arn
  }

  event_source_arn        = var.colas[each.key].arn
  function_name           = each.value
  batch_size              = 5
  function_response_types = ["ReportBatchItemFailures"]

  scaling_config {
    maximum_concurrency = 5
  }
}
