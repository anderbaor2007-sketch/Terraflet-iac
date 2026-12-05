module "historico" {
  source = "../bucket"

  nombre   = "${var.prefijo}-historico-${var.sufijo}"
  proteger = var.proteger
}

locals {
  base_glue = replace("${var.prefijo}_historico", "-", "_")
  columnas = [
    { nombre = "equipoid", tipo = "string" },
    { nombre = "empresaid", tipo = "string" },
    { nombre = "latitud", tipo = "double" },
    { nombre = "longitud", tipo = "double" },
    { nombre = "velocidad", tipo = "double" },
    { nombre = "motor", tipo = "string" },
    { nombre = "ts", tipo = "string" },
  ]
  glue_arn = "arn:aws:glue:${data.aws_region.actual.name}:${data.aws_caller_identity.actual.account_id}"
}

resource "aws_glue_catalog_database" "historico" {
  name = local.base_glue
}

resource "aws_glue_catalog_table" "telemetria" {
  name          = "telemetria"
  database_name = aws_glue_catalog_database.historico.name
  table_type    = "EXTERNAL_TABLE"

  parameters = {
    "classification"            = "parquet"
    "projection.enabled"        = "true"
    "projection.fecha.type"     = "date"
    "projection.fecha.format"   = "yyyy-MM-dd"
    "projection.fecha.range"    = "2026-01-01,NOW"
    "storage.location.template" = "s3://${module.historico.id}/telemetria/fecha=$${fecha}/"
  }

  partition_keys {
    name = "fecha"
    type = "string"
  }

  storage_descriptor {
    location      = "s3://${module.historico.id}/telemetria/"
    input_format  = "org.apache.hadoop.hive.ql.io.parquet.MapredParquetInputFormat"
    output_format = "org.apache.hadoop.hive.ql.io.parquet.MapredParquetOutputFormat"

    ser_de_info {
      serialization_library = "org.apache.hadoop.hive.ql.io.parquet.serde.ParquetHiveSerDe"
    }

    dynamic "columns" {
      for_each = local.columnas

      content {
        name = columns.value.nombre
        type = columns.value.tipo
      }
    }
  }
}

resource "aws_cloudwatch_log_group" "firehose" {
  name              = "/aws/kinesisfirehose/${var.prefijo}-historico"
  retention_in_days = 14
}

resource "aws_cloudwatch_log_stream" "firehose" {
  name           = "entrega"
  log_group_name = aws_cloudwatch_log_group.firehose.name
}

data "aws_iam_policy_document" "confianza_firehose" {
  statement {
    actions = ["sts:AssumeRole"]

    principals {
      type        = "Service"
      identifiers = ["firehose.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "firehose" {
  name               = "${var.prefijo}-firehose"
  assume_role_policy = data.aws_iam_policy_document.confianza_firehose.json
}

data "aws_iam_policy_document" "firehose" {
  statement {
    actions = [
      "kinesis:DescribeStream",
      "kinesis:GetRecords",
      "kinesis:GetShardIterator",
      "kinesis:ListShards",
    ]
    resources = [aws_kinesis_stream.telemetria.arn]
  }

  statement {
    actions   = ["s3:GetBucketLocation", "s3:ListBucket", "s3:ListBucketMultipartUploads"]
    resources = [module.historico.arn]
  }

  statement {
    actions   = ["s3:AbortMultipartUpload", "s3:GetObject", "s3:PutObject"]
    resources = ["${module.historico.arn}/*"]
  }

  statement {
    actions = ["glue:GetTable", "glue:GetTableVersion", "glue:GetTableVersions"]
    resources = [
      "${local.glue_arn}:catalog",
      aws_glue_catalog_database.historico.arn,
      aws_glue_catalog_table.telemetria.arn,
    ]
  }

  statement {
    actions   = ["logs:PutLogEvents"]
    resources = ["${aws_cloudwatch_log_group.firehose.arn}:log-stream:${aws_cloudwatch_log_stream.firehose.name}"]
  }
}

resource "aws_iam_role_policy" "firehose" {
  name   = "${var.prefijo}-firehose"
  role   = aws_iam_role.firehose.id
  policy = data.aws_iam_policy_document.firehose.json
}

resource "aws_kinesis_firehose_delivery_stream" "historico" {
  name        = "${var.prefijo}-historico"
  destination = "extended_s3"

  kinesis_source_configuration {
    kinesis_stream_arn = aws_kinesis_stream.telemetria.arn
    role_arn           = aws_iam_role.firehose.arn
  }

  extended_s3_configuration {
    role_arn            = aws_iam_role.firehose.arn
    bucket_arn          = module.historico.arn
    prefix              = "telemetria/fecha=!{timestamp:yyyy-MM-dd}/"
    error_output_prefix = "errores/!{firehose:error-output-type}/"
    buffering_size      = 64
    buffering_interval  = 60

    data_format_conversion_configuration {
      input_format_configuration {
        deserializer {
          open_x_json_ser_de {
            column_to_json_key_mappings = {
              ts = "timestamp"
            }
          }
        }
      }

      output_format_configuration {
        serializer {
          parquet_ser_de {}
        }
      }

      schema_configuration {
        database_name = aws_glue_catalog_database.historico.name
        table_name    = aws_glue_catalog_table.telemetria.name
        role_arn      = aws_iam_role.firehose.arn
        region        = data.aws_region.actual.name
      }
    }

    cloudwatch_logging_options {
      enabled         = true
      log_group_name  = aws_cloudwatch_log_group.firehose.name
      log_stream_name = aws_cloudwatch_log_stream.firehose.name
    }
  }

  depends_on = [aws_iam_role_policy.firehose]
}

resource "aws_athena_workgroup" "historico" {
  name          = "${var.prefijo}-historico"
  force_destroy = !var.proteger

  configuration {
    enforce_workgroup_configuration = true

    result_configuration {
      output_location = "s3://${module.historico.id}/athena/"

      encryption_configuration {
        encryption_option = "SSE_S3"
      }
    }
  }
}
