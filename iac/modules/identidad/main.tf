locals {
  usuarios = { for u in var.usuarios : u.correo => u }
}

resource "aws_cognito_user_pool" "este" {
  name                     = "${var.prefijo}-usuarios"
  username_attributes      = ["email"]
  auto_verified_attributes = ["email"]

  password_policy {
    minimum_length    = 8
    require_lowercase = true
    require_uppercase = true
    require_numbers   = true
    require_symbols   = false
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

resource "aws_cognito_user_pool_client" "web" {
  name                          = "${var.prefijo}-web"
  user_pool_id                  = aws_cognito_user_pool.este.id
  generate_secret               = false
  explicit_auth_flows           = ["ALLOW_USER_PASSWORD_AUTH", "ALLOW_REFRESH_TOKEN_AUTH"]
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
  password       = var.clave
  message_action = "SUPPRESS"

  attributes = merge(
    {
      email          = each.key
      email_verified = "true"
    },
    each.value.empresa_id == null ? {} : { "custom:empresa_id" = each.value.empresa_id },
  )

  lifecycle {
    precondition {
      condition     = nonsensitive(var.clave != null)
      error_message = "Defina clave_usuarios_demo para crear usuarios_demo."
    }
  }
}

resource "aws_cognito_user_in_group" "demo" {
  for_each = local.usuarios

  user_pool_id = aws_cognito_user_pool.este.id
  group_name   = aws_cognito_user_group.este[each.value.grupo].name
  username     = aws_cognito_user.demo[each.key].username
}
