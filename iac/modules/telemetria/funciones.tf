module "procesar" {
  source = "../funcion"

  nombre  = "${var.prefijo}-procesar-telemetria"
  codigo  = "${var.codigo_funciones}/procesar-telemetria"
  timeout = 60
  memoria = 512

  entorno = {
    TABLA              = aws_dynamodb_table.telemetria.name
    TEMA_ALERTAS       = var.tema_alertas_arn
    CORREO_ALERTAS     = var.correo_alertas
    GEOCERCA_LATITUD   = tostring(var.geocerca.latitud)
    GEOCERCA_LONGITUD  = tostring(var.geocerca.longitud)
    GEOCERCA_RADIO_KM  = tostring(var.geocerca.radio_km)
    SEGUNDOS_SIN_SENAL = "120"
    DIAS_RETENCION     = "30"
  }

  permisos = [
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
  ]
}

resource "aws_lambda_event_source_mapping" "procesar" {
  event_source_arn                   = aws_kinesis_stream.telemetria.arn
  function_name                      = module.procesar.arn
  starting_position                  = "TRIM_HORIZON"
  batch_size                         = 100
  maximum_batching_window_in_seconds = 1
  parallelization_factor             = 10
  function_response_types            = ["ReportBatchItemFailures"]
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
