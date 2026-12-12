resource "aws_sqs_queue" "este" {
  for_each = toset(["reservas", "resultados", "notificaciones"])

  name                       = "${var.prefijo}-${each.key}"
  visibility_timeout_seconds = 180
  message_retention_seconds  = 1209600
  receive_wait_time_seconds  = 20
  sqs_managed_sse_enabled    = true
}

resource "aws_sns_topic" "alertas" {
  name              = "${var.prefijo}-alertas-flota"
  kms_master_key_id = "alias/aws/sns"
}

data "aws_iam_policy_document" "alertas_a_cola" {
  statement {
    actions   = ["sqs:SendMessage"]
    resources = [aws_sqs_queue.este["notificaciones"].arn]

    principals {
      type        = "Service"
      identifiers = ["sns.amazonaws.com"]
    }

    condition {
      test     = "ArnEquals"
      variable = "aws:SourceArn"
      values   = [aws_sns_topic.alertas.arn]
    }
  }
}

resource "aws_sqs_queue_policy" "notificaciones" {
  queue_url = aws_sqs_queue.este["notificaciones"].id
  policy    = data.aws_iam_policy_document.alertas_a_cola.json
}

resource "aws_sns_topic_subscription" "notificaciones" {
  topic_arn            = aws_sns_topic.alertas.arn
  protocol             = "sqs"
  endpoint             = aws_sqs_queue.este["notificaciones"].arn
  raw_message_delivery = true

  depends_on = [aws_sqs_queue_policy.notificaciones]
}

resource "aws_sesv2_email_identity" "este" {
  for_each = var.crear_identidades ? toset(var.correos) : toset([])

  email_identity = each.key
}

data "aws_sesv2_email_identity" "existente" {
  for_each = var.crear_identidades ? toset([]) : toset(var.correos)

  email_identity = each.key
}
