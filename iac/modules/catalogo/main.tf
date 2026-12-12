data "aws_iam_policy_document" "fotos" {
  statement {
    actions   = ["s3:GetObject"]
    resources = ["arn:aws:s3:::${var.prefijo}-fotos-${var.sufijo}/fotos/*"]

    principals {
      type        = "Service"
      identifiers = ["cloudfront.amazonaws.com"]
    }

    condition {
      test     = "StringEquals"
      variable = "AWS:SourceArn"
      values   = [var.distribucion_arn]
    }
  }
}

module "fotos" {
  source = "../bucket"

  nombre    = "${var.prefijo}-fotos-${var.sufijo}"
  proteger  = var.proteger
  politicas = [data.aws_iam_policy_document.fotos.json]
}

resource "aws_s3_bucket_cors_configuration" "fotos" {
  bucket = module.fotos.id

  cors_rule {
    allowed_methods = ["POST"]
    allowed_origins = var.origen_web
    allowed_headers = ["*"]
    max_age_seconds = 3000
  }
}

module "buscar_equipos" {
  source = "../funcion"

  nombre      = "${var.prefijo}-buscar-equipos"
  codigo      = "${var.codigo_funciones}/buscar-equipos"
  adicionales = [var.codigo_db, var.codigo_api]
  entorno     = var.lectura.entorno
  permisos    = var.lectura.permisos
}

module "ver_disponibilidad" {
  source = "../funcion"

  nombre      = "${var.prefijo}-ver-disponibilidad"
  codigo      = "${var.codigo_funciones}/ver-disponibilidad"
  adicionales = [var.codigo_db, var.codigo_api]
  entorno     = merge(var.lectura.entorno, { TZ = "America/Lima" })
  permisos    = var.lectura.permisos
}

module "publicar_equipo" {
  source = "../funcion"

  nombre      = "${var.prefijo}-publicar-equipo"
  codigo      = "${var.codigo_funciones}/publicar-equipo"
  adicionales = [var.codigo_db, var.codigo_api]
  entorno     = var.escritura.entorno
  permisos    = var.escritura.permisos
}

module "subir_foto" {
  source = "../funcion"

  nombre      = "${var.prefijo}-subir-foto"
  codigo      = "${var.codigo_funciones}/subir-foto"
  adicionales = [var.codigo_db, var.codigo_api]
  entorno     = merge(var.lectura.entorno, { BUCKET_FOTOS = module.fotos.id })

  permisos = concat(var.lectura.permisos, [
    {
      acciones = ["s3:PutObject"]
      recursos = ["${module.fotos.arn}/fotos/*"]
    },
  ])
}

module "crear_reserva" {
  source = "../funcion"

  nombre      = "${var.prefijo}-crear-reserva"
  codigo      = "${var.codigo_funciones}/crear-reserva"
  adicionales = [var.codigo_db, var.codigo_api]

  entorno = merge(var.escritura.entorno, {
    COLA_RESERVAS       = var.cola_reservas.url
    MINUTOS_VENCIMIENTO = tostring(var.minutos_vencimiento)
    MONTO_MAXIMO        = tostring(var.monto_maximo)
    TZ                  = "America/Lima"
  })

  permisos = concat(var.escritura.permisos, [
    {
      acciones = ["sqs:SendMessage"]
      recursos = [var.cola_reservas.arn]
    },
  ])
}

module "gestionar_flota" {
  source = "../funcion"

  nombre      = "${var.prefijo}-gestionar-flota"
  codigo      = "${var.codigo_funciones}/gestionar-flota"
  adicionales = [var.codigo_db, var.codigo_api]
  entorno     = merge(var.escritura.entorno, { TABLA = var.telemetria.nombre })

  permisos = concat(var.escritura.permisos, [
    {
      acciones = ["dynamodb:PutItem"]
      recursos = [var.telemetria.arn]
    },
  ])
}

module "administrar_reservas" {
  source = "../funcion"

  nombre      = "${var.prefijo}-administrar-reservas"
  codigo      = "${var.codigo_funciones}/administrar-reservas"
  adicionales = [var.codigo_db, var.codigo_api, var.codigo_cancela]

  entorno = merge(var.escritura.entorno, {
    COLA_NOTIFICACIONES = var.cola_notificaciones.url
    COLA_RESERVAS       = var.cola_reservas.url
    MINUTOS_VENCIMIENTO = tostring(var.minutos_vencimiento)
    MONTO_MAXIMO        = tostring(var.monto_maximo)
    TZ                  = "America/Lima"
  })

  permisos = concat(var.escritura.permisos, [
    {
      acciones = ["sqs:SendMessage"]
      recursos = [var.cola_notificaciones.arn, var.cola_reservas.arn]
    },
  ])
}

module "administrar_cuentas" {
  source = "../funcion"

  nombre      = "${var.prefijo}-administrar-cuentas"
  codigo      = "${var.codigo_funciones}/administrar-cuentas"
  adicionales = [var.codigo_db, var.codigo_api, var.codigo_cancela]
  timeout     = 30

  entorno = merge(var.escritura.entorno, {
    COLA_NOTIFICACIONES = var.cola_notificaciones.url
    USER_POOL_ID        = var.usuarios.id
    TZ                  = "America/Lima"
  })

  permisos = concat(var.escritura.permisos, [
    {
      acciones = ["sqs:SendMessage"]
      recursos = [var.cola_notificaciones.arn]
    },
    {
      acciones = [
        "cognito-idp:ListUsers",
        "cognito-idp:ListUsersInGroup",
        "cognito-idp:AdminGetUser",
        "cognito-idp:AdminListGroupsForUser",
        "cognito-idp:AdminDisableUser",
        "cognito-idp:AdminEnableUser",
        "cognito-idp:AdminUserGlobalSignOut",
        "cognito-idp:AdminDeleteUser",
      ]
      recursos = [var.usuarios.arn]
    },
  ])
}

module "validar_foto" {
  source = "../funcion"

  nombre = "${var.prefijo}-validar-foto"
  codigo = "${var.codigo_funciones}/validar-foto"

  permisos = [
    {
      acciones = ["s3:GetObject", "s3:GetObjectVersion", "s3:DeleteObject", "s3:DeleteObjectVersion"]
      recursos = ["${module.fotos.arn}/fotos/*"]
    },
  ]
}

resource "aws_lambda_permission" "fotos" {
  statement_id  = "s3-fotos"
  action        = "lambda:InvokeFunction"
  function_name = module.validar_foto.nombre
  qualifier     = "vivo"
  principal     = "s3.amazonaws.com"
  source_arn    = module.fotos.arn
}

resource "aws_s3_bucket_notification" "fotos" {
  bucket = module.fotos.id

  lambda_function {
    lambda_function_arn = module.validar_foto.arn
    events              = ["s3:ObjectCreated:*"]
    filter_prefix       = "fotos/"
  }

  depends_on = [aws_lambda_permission.fotos]
}
