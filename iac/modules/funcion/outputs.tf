output "nombre" {
  value = aws_lambda_function.este.function_name
}

output "arn" {
  value = aws_lambda_function.este.arn
}

output "invoke_arn" {
  value = aws_lambda_function.este.invoke_arn
}
