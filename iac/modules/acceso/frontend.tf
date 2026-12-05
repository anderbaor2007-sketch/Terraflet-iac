data "aws_region" "actual" {}

locals {
  nombre_bucket = "${var.prefijo}-frontend-${var.sufijo}"
  tipos = {
    html = "text/html; charset=utf-8"
    css  = "text/css; charset=utf-8"
    js   = "text/javascript; charset=utf-8"
  }
}

data "aws_iam_policy_document" "frontend" {
  statement {
    actions   = ["s3:GetObject"]
    resources = ["arn:aws:s3:::${local.nombre_bucket}/*"]

    principals {
      type        = "Service"
      identifiers = ["cloudfront.amazonaws.com"]
    }

    condition {
      test     = "StringEquals"
      variable = "AWS:SourceArn"
      values   = [aws_cloudfront_distribution.este.arn]
    }
  }
}

module "frontend" {
  source = "../bucket"

  nombre    = local.nombre_bucket
  proteger  = var.proteger
  politicas = [data.aws_iam_policy_document.frontend.json]
}

resource "aws_s3_object" "frontend" {
  for_each = fileset(var.ruta_frontend, "**/*.{html,css,js}")

  bucket        = local.nombre_bucket
  key           = each.value
  source        = "${var.ruta_frontend}/${each.value}"
  etag          = filemd5("${var.ruta_frontend}/${each.value}")
  content_type  = local.tipos[element(split(".", each.value), length(split(".", each.value)) - 1)]
  cache_control = "no-cache"

  depends_on = [module.frontend]
}

resource "aws_s3_object" "configuracion" {
  bucket        = local.nombre_bucket
  key           = "config.json"
  content_type  = "application/json"
  cache_control = "no-store"

  content = jsonencode({
    region   = data.aws_region.actual.name
    clientId = var.client_id
  })

  depends_on = [module.frontend]
}
