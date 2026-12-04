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
    COLA_RESERVAS = var.cola_reservas.url
    TZ            = "America/Lima"
  })

  permisos = concat(var.escritura.permisos, [
    {
      acciones = ["sqs:SendMessage"]
      recursos = [var.cola_reservas.arn]
    },
  ])
}
