output "dominio" {
  value = "${aws_api_gateway_rest_api.este.id}.execute-api.${data.aws_region.actual.name}.amazonaws.com"
}

output "nombre" {
  value = aws_api_gateway_rest_api.este.name
}
