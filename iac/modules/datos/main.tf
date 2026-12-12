data "aws_rds_engine_version" "aurora" {
  engine       = "aurora-postgresql"
  version      = "16"
  default_only = true
}

resource "aws_rds_cluster" "este" {
  cluster_identifier          = "${var.prefijo}-aurora"
  engine                      = data.aws_rds_engine_version.aurora.engine
  engine_mode                 = "provisioned"
  engine_version              = data.aws_rds_engine_version.aurora.version_actual
  database_name               = "terrafleet"
  master_username             = "terrafleet_admin"
  manage_master_user_password = true
  storage_encrypted           = true
  enable_http_endpoint        = true
  backup_retention_period     = 7
  copy_tags_to_snapshot       = true
  deletion_protection         = var.proteger
  skip_final_snapshot         = !var.proteger
  final_snapshot_identifier   = var.proteger ? "${var.prefijo}-aurora-final" : null
  db_subnet_group_name        = aws_db_subnet_group.este.name
  vpc_security_group_ids      = [aws_security_group.aurora.id]

  serverlessv2_scaling_configuration {
    min_capacity = 0.5
    max_capacity = var.capacidad_maxima
  }
}

resource "aws_rds_cluster_instance" "este" {
  count = var.instancias

  identifier         = "${var.prefijo}-aurora-${count.index + 1}"
  cluster_identifier = aws_rds_cluster.este.id
  engine             = aws_rds_cluster.este.engine
  engine_version     = aws_rds_cluster.este.engine_version
  instance_class     = "db.serverless"
  availability_zone  = data.aws_availability_zones.disponibles.names[count.index]
  promotion_tier     = count.index
}

resource "random_password" "usuario" {
  for_each = toset(["lectura", "escritura"])

  length  = 32
  special = false
}

resource "aws_secretsmanager_secret" "usuario" {
  for_each = random_password.usuario

  name                    = "${var.prefijo}/db/${each.key}"
  recovery_window_in_days = var.proteger ? 30 : 0
}

resource "aws_secretsmanager_secret_version" "usuario" {
  for_each = random_password.usuario

  secret_id = aws_secretsmanager_secret.usuario[each.key].id
  secret_string = jsonencode({
    username = "terrafleet_${each.key}"
    password = each.value.result
  })
}

locals {
  archivos_sql   = [for nombre in ["schema.sql", "permisos.sql", "seed.sql"] : "${var.ruta_sql}/${nombre}"]
  secreto_master = aws_rds_cluster.este.master_user_secret[0].secret_arn
}

module "migrar" {
  source = "../funcion"

  nombre      = "${var.prefijo}-migrar-base"
  codigo      = "${var.codigo_funciones}/migrar-base"
  adicionales = local.archivos_sql
  timeout     = 180

  entorno = {
    DB_CLUSTER_ARN    = aws_rds_cluster.este.arn
    DB_SECRET_ARN     = local.secreto_master
    DB_NAME           = aws_rds_cluster.este.database_name
    SECRETO_LECTURA   = aws_secretsmanager_secret.usuario["lectura"].arn
    SECRETO_ESCRITURA = aws_secretsmanager_secret.usuario["escritura"].arn
    CORREO_EMPRESA    = var.correo_empresa
  }

  permisos = [
    {
      acciones = ["rds-data:ExecuteStatement"]
      recursos = [aws_rds_cluster.este.arn]
    },
    {
      acciones = ["secretsmanager:GetSecretValue"]
      recursos = concat([local.secreto_master], [for s in aws_secretsmanager_secret.usuario : s.arn])
    },
  ]
}

resource "aws_lambda_invocation" "migrar" {
  function_name = module.migrar.nombre
  input         = jsonencode({})

  triggers = {
    cluster = aws_rds_cluster.este.cluster_resource_id
    correo  = var.correo_empresa
    sql     = sha1(join("", [for ruta in local.archivos_sql : filesha1(ruta)]))
    codigo  = filesha1("${var.codigo_funciones}/migrar-base/app.py")
  }

  depends_on = [aws_rds_cluster_instance.este, aws_secretsmanager_secret_version.usuario]
}
