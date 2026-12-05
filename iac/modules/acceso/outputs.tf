output "distribucion_arn" {
  value = aws_cloudfront_distribution.este.arn
}

output "origenes" {
  value = [
    for host in compact([aws_cloudfront_distribution.este.domain_name, local.con_dominio ? var.dominio : ""]) :
    "https://${host}"
  ]
}

output "url" {
  value = "https://${local.con_dominio ? var.dominio : aws_cloudfront_distribution.este.domain_name}"
}
