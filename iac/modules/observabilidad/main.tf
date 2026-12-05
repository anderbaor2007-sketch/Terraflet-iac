data "aws_region" "actual" {}

data "aws_caller_identity" "actual" {}

locals {
  metricas_funcion = {
    for par in setproduct(range(length(var.funciones)), ["Errors", "Throttles"]) :
    "${par[0]}-${par[1]}" => { indice = par[0], metrica = par[1] }
  }
  bitacora = "${var.prefijo}-bitacora-${var.sufijo}"
  rastro   = "arn:aws:cloudtrail:${data.aws_region.actual.name}:${data.aws_caller_identity.actual.account_id}:trail/${var.prefijo}-auditoria"
}

resource "aws_cloudwatch_metric_alarm" "retraso_kinesis" {
  alarm_name          = "${var.prefijo}-kinesis-retraso"
  namespace           = "AWS/Kinesis"
  metric_name         = "GetRecords.IteratorAgeMilliseconds"
  statistic           = "Maximum"
  period              = 60
  evaluation_periods  = 5
  threshold           = 60000
  comparison_operator = "GreaterThanThreshold"
  treat_missing_data  = "notBreaching"

  dimensions = {
    StreamName = var.stream
  }
}

resource "aws_cloudwatch_metric_alarm" "cola_profundidad" {
  for_each = var.colas

  alarm_name          = "${each.value.nombre}-profundidad"
  namespace           = "AWS/SQS"
  metric_name         = "ApproximateNumberOfMessagesVisible"
  statistic           = "Maximum"
  period              = 60
  evaluation_periods  = 5
  threshold           = 100
  comparison_operator = "GreaterThanThreshold"
  treat_missing_data  = "notBreaching"

  dimensions = {
    QueueName = each.value.nombre
  }
}

resource "aws_cloudwatch_metric_alarm" "cola_antiguedad" {
  for_each = var.colas

  alarm_name          = "${each.value.nombre}-antiguedad"
  namespace           = "AWS/SQS"
  metric_name         = "ApproximateAgeOfOldestMessage"
  statistic           = "Maximum"
  period              = 60
  evaluation_periods  = 5
  threshold           = 300
  comparison_operator = "GreaterThanThreshold"
  treat_missing_data  = "notBreaching"

  dimensions = {
    QueueName = each.value.nombre
  }
}

resource "aws_cloudwatch_metric_alarm" "funcion" {
  for_each = local.metricas_funcion

  alarm_name          = "${var.funciones[each.value.indice]}-${lower(each.value.metrica)}"
  namespace           = "AWS/Lambda"
  metric_name         = each.value.metrica
  statistic           = "Sum"
  period              = 300
  evaluation_periods  = 1
  threshold           = 0
  comparison_operator = "GreaterThanThreshold"
  treat_missing_data  = "notBreaching"

  dimensions = {
    FunctionName = var.funciones[each.value.indice]
  }
}

resource "aws_cloudwatch_metric_alarm" "latencia_api" {
  alarm_name          = "${var.prefijo}-api-latencia-p95"
  namespace           = "AWS/ApiGateway"
  metric_name         = "Latency"
  extended_statistic  = "p95"
  period              = 300
  evaluation_periods  = 2
  threshold           = 2000
  comparison_operator = "GreaterThanThreshold"
  treat_missing_data  = "notBreaching"

  dimensions = {
    ApiName = var.api
    Stage   = "api"
  }
}

data "aws_iam_policy_document" "bitacora" {
  statement {
    actions   = ["s3:GetBucketAcl"]
    resources = ["arn:aws:s3:::${local.bitacora}"]

    principals {
      type        = "Service"
      identifiers = ["cloudtrail.amazonaws.com"]
    }

    condition {
      test     = "StringEquals"
      variable = "aws:SourceArn"
      values   = [local.rastro]
    }
  }

  statement {
    actions   = ["s3:PutObject"]
    resources = ["arn:aws:s3:::${local.bitacora}/AWSLogs/${data.aws_caller_identity.actual.account_id}/*"]

    principals {
      type        = "Service"
      identifiers = ["cloudtrail.amazonaws.com"]
    }

    condition {
      test     = "StringEquals"
      variable = "aws:SourceArn"
      values   = [local.rastro]
    }

    condition {
      test     = "StringEquals"
      variable = "s3:x-amz-acl"
      values   = ["bucket-owner-full-control"]
    }
  }
}

module "bitacora" {
  source = "../bucket"

  nombre    = local.bitacora
  proteger  = var.proteger
  politicas = [data.aws_iam_policy_document.bitacora.json]
}

resource "aws_cloudtrail" "auditoria" {
  name                          = "${var.prefijo}-auditoria"
  s3_bucket_name                = module.bitacora.id
  include_global_service_events = true
  is_multi_region_trail         = true
  enable_log_file_validation    = true

  depends_on = [module.bitacora]
}
