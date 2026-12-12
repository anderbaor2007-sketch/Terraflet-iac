data "aws_caller_identity" "actual" {}

locals {
  bucket        = "${var.proyecto}-tfstate-${data.aws_caller_identity.actual.account_id}-${var.region}"
  proveedor_url = "token.actions.githubusercontent.com"
  proveedor_arn = var.crear_proveedor_oidc ? aws_iam_openid_connect_provider.github[0].arn : data.aws_iam_openid_connect_provider.github[0].arn
}

resource "aws_s3_bucket" "estado" {
  bucket = local.bucket
}

resource "aws_s3_bucket_versioning" "estado" {
  bucket = aws_s3_bucket.estado.id

  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "estado" {
  bucket = aws_s3_bucket.estado.id

  rule {
    bucket_key_enabled = true

    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

resource "aws_s3_bucket_public_access_block" "estado" {
  bucket = aws_s3_bucket.estado.id

  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_lifecycle_configuration" "estado" {
  bucket = aws_s3_bucket.estado.id

  rule {
    id     = "versiones-antiguas"
    status = "Enabled"

    filter {}

    noncurrent_version_expiration {
      noncurrent_days = 90
    }

    abort_incomplete_multipart_upload {
      days_after_initiation = 7
    }
  }
}

data "aws_iam_policy_document" "solo_tls" {
  statement {
    sid       = "SoloTLS"
    effect    = "Deny"
    actions   = ["s3:*"]
    resources = [aws_s3_bucket.estado.arn, "${aws_s3_bucket.estado.arn}/*"]

    principals {
      type        = "*"
      identifiers = ["*"]
    }

    condition {
      test     = "Bool"
      variable = "aws:SecureTransport"
      values   = ["false"]
    }
  }
}

resource "aws_s3_bucket_policy" "estado" {
  bucket = aws_s3_bucket.estado.id
  policy = data.aws_iam_policy_document.solo_tls.json

  depends_on = [aws_s3_bucket_public_access_block.estado]
}

resource "aws_iam_openid_connect_provider" "github" {
  count = var.crear_proveedor_oidc ? 1 : 0

  url            = "https://${local.proveedor_url}"
  client_id_list = ["sts.amazonaws.com"]
}

data "aws_iam_openid_connect_provider" "github" {
  count = var.crear_proveedor_oidc ? 0 : 1

  url = "https://${local.proveedor_url}"
}

data "aws_iam_policy_document" "confianza_plan" {
  statement {
    actions = ["sts:AssumeRoleWithWebIdentity"]

    principals {
      type        = "Federated"
      identifiers = [local.proveedor_arn]
    }

    condition {
      test     = "StringEquals"
      variable = "${local.proveedor_url}:aud"
      values   = ["sts.amazonaws.com"]
    }

    condition {
      test     = "StringEquals"
      variable = "${local.proveedor_url}:sub"
      values = [
        "repo:${var.repositorio}:pull_request",
        "repo:${var.repositorio}:ref:refs/heads/development",
        "repo:${var.repositorio}:ref:refs/heads/main",
      ]
    }
  }
}

resource "aws_iam_role" "plan" {
  name               = "${var.proyecto}-github-plan"
  assume_role_policy = data.aws_iam_policy_document.confianza_plan.json
}

resource "aws_iam_role_policy_attachment" "plan_lectura" {
  role       = aws_iam_role.plan.name
  policy_arn = "arn:aws:iam::aws:policy/ReadOnlyAccess"
}

data "aws_iam_policy_document" "plan_secretos" {
  statement {
    actions   = ["secretsmanager:GetSecretValue"]
    resources = ["arn:aws:secretsmanager:*:${data.aws_caller_identity.actual.account_id}:secret:${var.proyecto}-*"]
  }
}

resource "aws_iam_role_policy" "plan_secretos" {
  name   = "leer-secretos-del-proyecto"
  role   = aws_iam_role.plan.id
  policy = data.aws_iam_policy_document.plan_secretos.json
}

data "aws_iam_policy_document" "confianza_despliegue" {
  for_each = toset(var.ambientes)

  statement {
    actions = ["sts:AssumeRoleWithWebIdentity"]

    principals {
      type        = "Federated"
      identifiers = [local.proveedor_arn]
    }

    condition {
      test     = "StringEquals"
      variable = "${local.proveedor_url}:aud"
      values   = ["sts.amazonaws.com"]
    }

    condition {
      test     = "StringEquals"
      variable = "${local.proveedor_url}:sub"
      values   = ["repo:${var.repositorio}:environment:${each.key}"]
    }
  }
}

resource "aws_iam_role" "despliegue" {
  for_each = toset(var.ambientes)

  name               = "${var.proyecto}-github-${each.key}"
  assume_role_policy = data.aws_iam_policy_document.confianza_despliegue[each.key].json
}

resource "aws_iam_role_policy_attachment" "despliegue" {
  for_each = toset(var.ambientes)

  role       = aws_iam_role.despliegue[each.key].name
  policy_arn = "arn:aws:iam::aws:policy/AdministratorAccess"
}
