output "user_pool_id" {
  value = aws_cognito_user_pool.este.id
}

output "user_pool_arn" {
  value = aws_cognito_user_pool.este.arn
}

output "client_id" {
  value = aws_cognito_user_pool_client.web.id
}

output "validador" {
  value = module.validar_registro.nombre
}
