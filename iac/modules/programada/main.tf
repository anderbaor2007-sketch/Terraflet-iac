data "aws_iam_policy_document" "confianza" {
  statement {
    actions = ["sts:AssumeRole"]

    principals {
      type        = "Service"
      identifiers = ["scheduler.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "este" {
  name               = "${var.nombre}-horario"
  assume_role_policy = data.aws_iam_policy_document.confianza.json
}

data "aws_iam_policy_document" "invocar" {
  statement {
    actions   = ["lambda:InvokeFunction"]
    resources = [var.funcion_arn]
  }
}

resource "aws_iam_role_policy" "este" {
  name   = "${var.nombre}-horario"
  role   = aws_iam_role.este.id
  policy = data.aws_iam_policy_document.invocar.json
}

resource "aws_scheduler_schedule" "este" {
  name                = var.nombre
  schedule_expression = var.expresion

  flexible_time_window {
    mode = "OFF"
  }

  target {
    arn      = var.funcion_arn
    role_arn = aws_iam_role.este.arn
  }

  depends_on = [aws_iam_role_policy.este]
}
