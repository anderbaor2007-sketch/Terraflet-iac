locals {
  segundos_sin_senal = "120"
}

module "procesar" {
  source = "../funcion"

  nombre      = "${var.prefijo}-procesar-telemetria"
  codigo      = "${var.codigo_funciones}/procesar-telemetria"
  adicionales = [var.codigo_db]
  timeout     = 60
  memoria     = 512

  entorno = merge(var.lectura.entorno, {
    TABLA              = aws_dynamodb_table.telemetria.name
    TEMA_ALERTAS       = var.tema_alertas_arn
    CORREO_ALERTAS     = var.correo_alertas
    GEOCERCAS          = jsonencode(var.geocerca.ciudades)
    RADIO_BASE_KM      = tostring(var.radio_base_km)
    SEGUNDOS_SIN_SENAL = local.segundos_sin_senal
    DIAS_RETENCION     = "30"
  })

  permisos = concat(var.lectura.permisos, [
    {
      acciones = [
        "kinesis:DescribeStream",
        "kinesis:DescribeStreamSummary",
        "kinesis:GetRecords",
        "kinesis:GetShardIterator",
        "kinesis:ListShards",
      ]
      recursos = [aws_kinesis_stream.telemetria.arn]
    },
    {
      acciones = ["dynamodb:GetItem", "dynamodb:PutItem"]
      recursos = [aws_dynamodb_table.telemetria.arn]
    },
    {
      acciones = ["sns:Publish"]
      recursos = [var.tema_alertas_arn]
    },
  ])
}

resource "aws_lambda_event_source_mapping" "procesar" {
  event_source_arn                   = aws_kinesis_stream.telemetria.arn
  function_name                      = module.procesar.arn
  starting_position                  = "TRIM_HORIZON"
  batch_size                         = 100
  maximum_batching_window_in_seconds = 1
  parallelization_factor             = 10
  function_response_types            = ["ReportBatchItemFailures"]

  depends_on = [aws_dynamodb_table_item.registro]
}

module "revisar_senal" {
  source = "../funcion"

  nombre  = "${var.prefijo}-revisar-senal"
  codigo  = "${var.codigo_funciones}/revisar-senal"
  timeout = 60

  entorno = {
    TABLA              = aws_dynamodb_table.telemetria.name
    TEMA_ALERTAS       = var.tema_alertas_arn
    CORREO_ALERTAS     = var.correo_alertas
    SEGUNDOS_SIN_SENAL = local.segundos_sin_senal
  }

  permisos = [
    {
      acciones = ["dynamodb:GetItem", "dynamodb:Query", "dynamodb:UpdateItem"]
      recursos = [aws_dynamodb_table.telemetria.arn]
    },
    {
      acciones = ["sns:Publish"]
      recursos = [var.tema_alertas_arn]
    },
  ]
}

module "horario_senal" {
  source = "../programada"

  nombre      = "${var.prefijo}-revisar-senal"
  expresion   = "rate(1 minute)"
  funcion_arn = module.revisar_senal.arn
}

module "consultar" {
  source = "../funcion"

  nombre      = "${var.prefijo}-consultar-telemetria"
  codigo      = "${var.codigo_funciones}/consultar-telemetria"
  adicionales = [var.codigo_db, var.codigo_api]
  memoria     = 512
  entorno     = merge(var.lectura.entorno, { TABLA = aws_dynamodb_table.telemetria.name })

  permisos = concat(var.lectura.permisos, [
    {
      acciones = ["dynamodb:GetItem", "dynamodb:Query"]
      recursos = [aws_dynamodb_table.telemetria.arn]
    },
  ])
}
