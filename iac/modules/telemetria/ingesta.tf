data "aws_region" "actual" {}

data "aws_caller_identity" "actual" {}

data "aws_iot_endpoint" "datos" {
  endpoint_type = "iot:Data-ATS"
}

locals {
  iot_arn = "arn:aws:iot:${data.aws_region.actual.name}:${data.aws_caller_identity.actual.account_id}"
}

resource "aws_kinesis_stream" "telemetria" {
  name             = "${var.prefijo}-telemetria"
  shard_count      = 1
  retention_period = 24
  encryption_type  = "KMS"
  kms_key_id       = "alias/aws/kinesis"
}

resource "aws_iot_thing" "equipo" {
  for_each = var.dispositivos

  name = each.key
}

resource "aws_iot_certificate" "equipo" {
  for_each = var.dispositivos

  active = true
}

resource "aws_iot_policy" "equipo" {
  name = "${var.prefijo}-equipo"

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect   = "Allow"
        Action   = "iot:Connect"
        Resource = "${local.iot_arn}:client/$${iot:Connection.Thing.ThingName}"
      },
      {
        Effect   = "Allow"
        Action   = "iot:Publish"
        Resource = "${local.iot_arn}:topic/${var.prefijo}/equipos/$${iot:Connection.Thing.ThingName}/telemetria"
      },
    ]
  })
}

resource "aws_iot_policy_attachment" "equipo" {
  for_each = var.dispositivos

  policy = aws_iot_policy.equipo.name
  target = aws_iot_certificate.equipo[each.key].arn
}

resource "aws_iot_thing_principal_attachment" "equipo" {
  for_each = var.dispositivos

  thing     = aws_iot_thing.equipo[each.key].name
  principal = aws_iot_certificate.equipo[each.key].arn
}

data "aws_iam_policy_document" "confianza_iot" {
  statement {
    actions = ["sts:AssumeRole"]

    principals {
      type        = "Service"
      identifiers = ["iot.amazonaws.com"]
    }
  }
}

resource "aws_cloudwatch_log_group" "regla_iot" {
  name              = "/aws/iot/${var.prefijo}-errores"
  retention_in_days = 14
}

resource "aws_iam_role" "regla_iot" {
  name               = "${var.prefijo}-regla-iot"
  assume_role_policy = data.aws_iam_policy_document.confianza_iot.json
}

data "aws_iam_policy_document" "regla_iot" {
  statement {
    actions   = ["kinesis:PutRecord"]
    resources = [aws_kinesis_stream.telemetria.arn]
  }

  statement {
    actions   = ["logs:CreateLogStream", "logs:DescribeLogStreams", "logs:PutLogEvents"]
    resources = ["${aws_cloudwatch_log_group.regla_iot.arn}:*"]
  }
}

resource "aws_iam_role_policy" "regla_iot" {
  name   = "${var.prefijo}-regla-iot"
  role   = aws_iam_role.regla_iot.id
  policy = data.aws_iam_policy_document.regla_iot.json
}

resource "aws_iot_topic_rule" "telemetria" {
  name        = replace("${var.prefijo}_telemetria", "-", "_")
  enabled     = true
  sql         = "SELECT * FROM '${var.prefijo}/equipos/+/telemetria' WHERE equipoId = topic(3)"
  sql_version = "2016-03-23"

  kinesis {
    role_arn      = aws_iam_role.regla_iot.arn
    stream_name   = aws_kinesis_stream.telemetria.name
    partition_key = "$${equipoId}"
  }

  error_action {
    cloudwatch_logs {
      log_group_name = aws_cloudwatch_log_group.regla_iot.name
      role_arn       = aws_iam_role.regla_iot.arn
    }
  }

  depends_on = [aws_iam_role_policy.regla_iot]
}
