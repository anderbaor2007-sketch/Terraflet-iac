output "lectura" {
  value = {
    entorno = {
      DB_CLUSTER_ARN = aws_rds_cluster.este.arn
      DB_SECRET_ARN  = aws_secretsmanager_secret.usuario["lectura"].arn
      DB_NAME        = aws_rds_cluster.este.database_name
    }
    permisos = [
      {
        acciones = ["rds-data:ExecuteStatement"]
        recursos = [aws_rds_cluster.este.arn]
      },
      {
        acciones = ["secretsmanager:GetSecretValue"]
        recursos = [aws_secretsmanager_secret.usuario["lectura"].arn]
      },
    ]
  }

  depends_on = [aws_lambda_invocation.migrar]
}

output "escritura" {
  value = {
    entorno = {
      DB_CLUSTER_ARN = aws_rds_cluster.este.arn
      DB_SECRET_ARN  = aws_secretsmanager_secret.usuario["escritura"].arn
      DB_NAME        = aws_rds_cluster.este.database_name
    }
    permisos = [
      {
        acciones = ["rds-data:ExecuteStatement"]
        recursos = [aws_rds_cluster.este.arn]
      },
      {
        acciones = ["secretsmanager:GetSecretValue"]
        recursos = [aws_secretsmanager_secret.usuario["escritura"].arn]
      },
    ]
  }

  depends_on = [aws_lambda_invocation.migrar]
}
