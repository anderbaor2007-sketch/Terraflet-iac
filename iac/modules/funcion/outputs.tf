output "nombre" {
  value = aws_lambda_function.este.function_name

  depends_on = [aws_lambda_alias.vivo]
}

output "arn" {
  value = aws_lambda_alias.vivo.arn
}

output "invoke_arn" {
  value = aws_lambda_alias.vivo.invoke_arn
}
