data "aws_caller_identity" "actual" {}

locals {
  prefijo = "${var.proyecto}-${var.entorno}"
  sufijo  = "${data.aws_caller_identity.actual.account_id}-${var.region}"
  backend = "${path.root}/../backend"

  codigo_funciones = "${local.backend}/funciones"
  codigo_db        = "${local.backend}/comun/db.py"
  codigo_api       = "${local.backend}/comun/api.py"
  codigo_cancela   = "${local.backend}/comun/cancelacion.py"

  etiquetas = {
    Proyecto = var.proyecto
    Entorno  = var.entorno
    Gestion  = "terraform"
  }
}

module "identidad" {
  source = "./modules/identidad"

  prefijo          = local.prefijo
  codigo_funciones = local.codigo_funciones
  codigo_db        = local.codigo_db
  escritura        = module.datos.escritura
  remitente        = var.correo_remitente
  identidades_arn  = module.mensajeria.identidades_arn
  usuarios         = var.usuarios_demo
  claves           = var.claves_usuarios
}

module "datos" {
  source = "./modules/datos"

  prefijo          = local.prefijo
  codigo_funciones = local.codigo_funciones
  ruta_sql         = "${path.root}/../database"
  correo_empresa   = var.correo_remitente
  proteger         = var.proteger_datos
  instancias       = var.instancias_aurora
  capacidad_maxima = var.aurora_capacidad_max
}

module "mensajeria" {
  source = "./modules/mensajeria"

  prefijo = local.prefijo
  correos = distinct(concat(
    [var.correo_remitente],
    var.correos_verificados,
    [for usuario in var.usuarios_demo : lower(usuario.correo) if usuario.grupo == "administradores"],
  ))

  crear_identidades = var.crear_identidades_ses
}

module "catalogo" {
  source = "./modules/catalogo"

  prefijo             = local.prefijo
  sufijo              = local.sufijo
  proteger            = var.proteger_datos
  codigo_funciones    = local.codigo_funciones
  codigo_db           = local.codigo_db
  codigo_api          = local.codigo_api
  codigo_cancela      = local.codigo_cancela
  lectura             = module.datos.lectura
  escritura           = module.datos.escritura
  cola_reservas       = module.mensajeria.colas["reservas"]
  cola_notificaciones = module.mensajeria.colas["notificaciones"]
  usuarios            = { id = module.identidad.user_pool_id, arn = module.identidad.user_pool_arn }
  minutos_vencimiento = var.minutos_vencimiento
  monto_maximo        = var.monto_maximo
  telemetria          = module.telemetria.registro
  distribucion_arn    = module.acceso.distribucion_arn
  origen_web          = module.acceso.origenes
}

module "reservas" {
  source = "./modules/reservas"

  prefijo             = local.prefijo
  codigo_funciones    = local.codigo_funciones
  codigo_db           = local.codigo_db
  escritura           = module.datos.escritura
  lectura             = module.datos.lectura
  minutos_vencimiento = var.minutos_vencimiento
  colas               = module.mensajeria.colas
  remitente           = var.correo_remitente
  identidades_arn     = module.mensajeria.identidades_arn
  pasarela_url        = var.pasarela_url
  pasarela_credencial = var.pasarela_credencial
}

module "telemetria" {
  source = "./modules/telemetria"

  prefijo          = local.prefijo
  sufijo           = local.sufijo
  proteger         = var.proteger_datos
  codigo_funciones = local.codigo_funciones
  codigo_db        = local.codigo_db
  codigo_api       = local.codigo_api
  lectura          = module.datos.lectura
  tema_alertas_arn = module.mensajeria.tema_alertas_arn
  correo_alertas   = var.correo_remitente
  dispositivos     = var.dispositivos
  geocerca         = var.geocerca
}

module "api" {
  source = "./modules/api"

  prefijo        = local.prefijo
  user_pool_arn  = module.identidad.user_pool_arn
  funciones      = merge(module.catalogo.funciones, module.telemetria.funciones_api)
  limite_por_seg = 100
  limite_rafagas = 150
}

module "acceso" {
  source = "./modules/acceso"

  providers = {
    aws        = aws
    aws.global = aws.global
  }

  prefijo       = local.prefijo
  sufijo        = local.sufijo
  proteger      = var.proteger_datos
  ruta_frontend = "${path.root}/../frontend"
  api_dominio   = module.api.dominio
  fotos_dominio = module.catalogo.fotos_dominio
  client_id     = module.identidad.client_id
  dominio       = var.dominio
  zona_id       = var.zona_id
}

module "observabilidad" {
  source = "./modules/observabilidad"

  prefijo  = local.prefijo
  sufijo   = local.sufijo
  proteger = var.proteger_datos
  colas    = module.mensajeria.colas
  stream   = module.telemetria.stream_nombre
  api      = module.api.nombre
  funciones = concat(
    [for f in values(module.catalogo.funciones) : f.nombre],
    module.reservas.funciones,
    module.telemetria.funciones,
    [module.reservas.recuperador, module.catalogo.validador, module.identidad.validador],
  )
}
