locals {
  usuarios = { for u in var.usuarios : lower(u.correo) => u }
  pools    = "arn:aws:cognito-idp:${data.aws_region.actual.name}:${data.aws_caller_identity.actual.account_id}:userpool/*"
}

data "aws_region" "actual" {}

data "aws_caller_identity" "actual" {}

module "validar_registro" {
  source = "../funcion"

  nombre = "${var.prefijo}-validar-registro"
  codigo = "${var.codigo_funciones}/validar-registro"

  permisos = [
    {
      acciones = ["cognito-idp:ListUsers"]
      recursos = [local.pools]
    },
  ]
}

module "registrar_cuenta" {
  source = "../funcion"

  nombre      = "${var.prefijo}-registrar-cuenta"
  codigo      = "${var.codigo_funciones}/registrar-cuenta"
  adicionales = [var.codigo_db]
  entorno     = var.escritura.entorno
  permisos    = var.escritura.permisos
}

module "autenticar" {
  source = "../funcion"

  nombre = "${var.prefijo}-autenticar"
  codigo = "${var.codigo_funciones}/autenticar"

  entorno = {
    REMITENTE = var.remitente
  }

  permisos = [
    {
      acciones = ["cognito-idp:AdminListGroupsForUser", "cognito-idp:AdminInitiateAuth"]
      recursos = [local.pools]
    },
    {
      acciones = ["ses:SendEmail"]
      recursos = var.identidades_arn
    },
  ]
}

resource "aws_cognito_user_pool" "este" {
  name                     = "${var.prefijo}-usuarios"
  username_attributes      = ["email"]
  auto_verified_attributes = ["email"]
  mfa_configuration        = "OFF"

  account_recovery_setting {
    recovery_mechanism {
      name     = "verified_email"
      priority = 1
    }
  }

  lambda_config {
    pre_sign_up                    = module.validar_registro.arn
    post_confirmation              = module.registrar_cuenta.arn
    define_auth_challenge          = module.autenticar.arn
    create_auth_challenge          = module.autenticar.arn
    verify_auth_challenge_response = module.autenticar.arn
  }

  password_policy {
    minimum_length    = 8
    require_lowercase = true
    require_uppercase = true
    require_numbers   = true
    require_symbols   = true
  }

  schema {
    name                = "empresa_id"
    attribute_data_type = "String"
    mutable             = true
    required            = false

    string_attribute_constraints {
      min_length = 1
      max_length = 64
    }
  }
}

resource "aws_lambda_permission" "registro" {
  statement_id  = "cognito-registro"
  action        = "lambda:InvokeFunction"
  function_name = module.validar_registro.nombre
  qualifier     = "vivo"
  principal     = "cognito-idp.amazonaws.com"
  source_arn    = aws_cognito_user_pool.este.arn
}

resource "aws_lambda_permission" "confirmacion" {
  statement_id  = "cognito-confirmacion"
  action        = "lambda:InvokeFunction"
  function_name = module.registrar_cuenta.nombre
  qualifier     = "vivo"
  principal     = "cognito-idp.amazonaws.com"
  source_arn    = aws_cognito_user_pool.este.arn
}

resource "aws_lambda_permission" "autenticar" {
  statement_id  = "cognito-autenticar"
  action        = "lambda:InvokeFunction"
  function_name = module.autenticar.nombre
  qualifier     = "vivo"
  principal     = "cognito-idp.amazonaws.com"
  source_arn    = aws_cognito_user_pool.este.arn
}

resource "aws_cognito_user_pool_client" "web" {
  name                          = "${var.prefijo}-web"
  user_pool_id                  = aws_cognito_user_pool.este.id
  generate_secret               = false
  explicit_auth_flows           = ["ALLOW_CUSTOM_AUTH", "ALLOW_ADMIN_USER_PASSWORD_AUTH", "ALLOW_REFRESH_TOKEN_AUTH"]
  auth_session_validity         = 5
  prevent_user_existence_errors = "ENABLED"
  read_attributes               = ["email", "email_verified", "name", "custom:empresa_id"]
  write_attributes              = ["email", "name", "phone_number"]
}

resource "aws_cognito_user_group" "este" {
  for_each = toset(["clientes", "empresas", "administradores"])

  name         = each.key
  user_pool_id = aws_cognito_user_pool.este.id
}

resource "aws_cognito_user" "demo" {
  for_each = local.usuarios

  user_pool_id   = aws_cognito_user_pool.este.id
  username       = each.key
  password       = var.claves[each.key]
  message_action = "SUPPRESS"

  attributes = merge(
    {
      email          = each.key
      email_verified = "true"
    },
    each.value.empresa_id == null ? {} : { "custom:empresa_id" = each.value.empresa_id },
  )

  depends_on = [aws_lambda_permission.registro]

  lifecycle {
    precondition {
      condition     = contains(nonsensitive(keys(var.claves)), each.key)
      error_message = "Falta la contraseña de ${each.key} en claves_usuarios (credenciales.auto.tfvars)."
    }
  }
}

resource "aws_cognito_user_in_group" "demo" {
  for_each = local.usuarios

  user_pool_id = aws_cognito_user_pool.este.id
  group_name   = aws_cognito_user_group.este[each.value.grupo].name
  username     = aws_cognito_user.demo[each.key].username
}
