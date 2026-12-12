locals {
  archivos = merge(
    { "app.py" = "${var.codigo}/app.py" },
    { for ruta in var.adicionales : basename(ruta) => ruta },
  )
}

data "archive_file" "paquete" {
  type        = "zip"
  output_path = "${path.root}/.build/${var.nombre}.zip"

  dynamic "source" {
    for_each = local.archivos

    content {
      filename = source.key
      content  = file(source.value)
    }
  }
}

data "aws_iam_policy_document" "confianza" {
  statement {
    actions = ["sts:AssumeRole"]

    principals {
      type        = "Service"
      identifiers = ["lambda.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "este" {
  name               = var.nombre
  assume_role_policy = data.aws_iam_policy_document.confianza.json
}

resource "aws_cloudwatch_log_group" "este" {
  name              = "/aws/lambda/${var.nombre}"
  retention_in_days = 14
}

data "aws_iam_policy_document" "permisos" {
  statement {
    actions   = ["logs:CreateLogStream", "logs:PutLogEvents"]
    resources = ["${aws_cloudwatch_log_group.este.arn}:*"]
  }

  dynamic "statement" {
    for_each = var.permisos

    content {
      actions   = statement.value.acciones
      resources = statement.value.recursos
    }
  }
}

resource "aws_iam_role_policy" "este" {
  name   = var.nombre
  role   = aws_iam_role.este.id
  policy = data.aws_iam_policy_document.permisos.json
}

resource "aws_lambda_function" "este" {
  function_name    = var.nombre
  role             = aws_iam_role.este.arn
  runtime          = "python3.13"
  architectures    = ["arm64"]
  handler          = "app.handler"
  filename         = data.archive_file.paquete.output_path
  source_code_hash = data.archive_file.paquete.output_base64sha256
  timeout          = var.timeout
  memory_size      = var.memoria
  publish          = true

  dynamic "environment" {
    for_each = length(var.entorno) > 0 ? [var.entorno] : []

    content {
      variables = environment.value
    }
  }

  depends_on = [aws_iam_role_policy.este, aws_cloudwatch_log_group.este]
}

resource "aws_lambda_alias" "vivo" {
  name             = "vivo"
  function_name    = aws_lambda_function.este.function_name
  function_version = aws_lambda_function.este.version
}
