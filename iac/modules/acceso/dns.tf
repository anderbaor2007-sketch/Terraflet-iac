locals {
  con_dominio = var.dominio != "" && var.zona_id != ""
}

resource "aws_acm_certificate" "este" {
  count    = local.con_dominio ? 1 : 0
  provider = aws.global

  domain_name       = var.dominio
  validation_method = "DNS"

  lifecycle {
    create_before_destroy = true
  }
}

resource "aws_route53_record" "validacion" {
  for_each = {
    for opcion in flatten(aws_acm_certificate.este[*].domain_validation_options) : opcion.domain_name => opcion
  }

  zone_id         = var.zona_id
  name            = each.value.resource_record_name
  type            = each.value.resource_record_type
  records         = [each.value.resource_record_value]
  ttl             = 60
  allow_overwrite = true
}

resource "aws_acm_certificate_validation" "este" {
  count    = local.con_dominio ? 1 : 0
  provider = aws.global

  certificate_arn         = aws_acm_certificate.este[0].arn
  validation_record_fqdns = [for registro in aws_route53_record.validacion : registro.fqdn]
}

resource "aws_route53_record" "aplicacion" {
  for_each = toset(local.con_dominio ? ["A", "AAAA"] : [])

  zone_id = var.zona_id
  name    = var.dominio
  type    = each.key

  alias {
    name                   = aws_cloudfront_distribution.este.domain_name
    zone_id                = aws_cloudfront_distribution.este.hosted_zone_id
    evaluate_target_health = false
  }
}

resource "aws_route53_health_check" "web" {
  fqdn              = local.con_dominio ? var.dominio : aws_cloudfront_distribution.este.domain_name
  type              = "HTTPS"
  port              = 443
  resource_path     = "/"
  request_interval  = 30
  failure_threshold = 3

  tags = {
    Name = "${var.prefijo}-web"
  }
}
