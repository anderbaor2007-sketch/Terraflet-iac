resource "aws_s3_bucket" "este" {
  bucket        = var.nombre
  force_destroy = !var.proteger
}

resource "aws_s3_bucket_public_access_block" "este" {
  bucket                  = aws_s3_bucket.este.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_ownership_controls" "este" {
  bucket = aws_s3_bucket.este.id

  rule {
    object_ownership = "BucketOwnerEnforced"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "este" {
  bucket = aws_s3_bucket.este.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

resource "aws_s3_bucket_versioning" "este" {
  bucket = aws_s3_bucket.este.id

  versioning_configuration {
    status = "Enabled"
  }
}

data "aws_iam_policy_document" "este" {
  source_policy_documents = var.politicas

  statement {
    sid       = "SoloTls"
    effect    = "Deny"
    actions   = ["s3:*"]
    resources = [aws_s3_bucket.este.arn, "${aws_s3_bucket.este.arn}/*"]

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

resource "aws_s3_bucket_policy" "este" {
  bucket = aws_s3_bucket.este.id
  policy = data.aws_iam_policy_document.este.json

  depends_on = [aws_s3_bucket_public_access_block.este]
}
