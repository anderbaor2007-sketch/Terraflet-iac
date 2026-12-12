output "bucket_estado" {
  value = aws_s3_bucket.estado.bucket
}

output "variables_github" {
  value = merge(
    {
      AWS_REGION    = var.region
      ESTADO_BUCKET = aws_s3_bucket.estado.bucket
      ROL_PLAN      = aws_iam_role.plan.arn
    },
    { for ambiente, rol in aws_iam_role.despliegue : "ROL_${upper(ambiente)}" => rol.arn }
  )
}
