data "aws_region" "actual" {}

locals {
  rutas = {
    buscar    = { metodo = "GET", recurso = "equipos", funcion = "buscar-equipos" }
    publicar  = { metodo = "POST", recurso = "equipos", funcion = "publicar-equipo" }
    foto      = { metodo = "POST", recurso = "foto", funcion = "subir-foto" }
    fechas    = { metodo = "GET", recurso = "disponibilidad_id", funcion = "ver-disponibilidad" }
    reservar  = { metodo = "POST", recurso = "reservas", funcion = "crear-reserva" }
    ultima    = { metodo = "GET", recurso = "ultima", funcion = "consultar-telemetria" }
    recorrido = { metodo = "GET", recurso = "ruta", funcion = "consultar-telemetria" }
  }

  recursos = merge(
    aws_api_gateway_resource.nivel_1,
    aws_api_gateway_resource.nivel_2,
    aws_api_gateway_resource.nivel_3,
  )
}

resource "aws_api_gateway_rest_api" "este" {
  name = "${var.prefijo}-api"

  endpoint_configuration {
    types = ["REGIONAL"]
  }
}

resource "aws_api_gateway_resource" "nivel_1" {
  for_each = toset(["equipos", "disponibilidad", "reservas", "telemetria"])

  rest_api_id = aws_api_gateway_rest_api.este.id
  parent_id   = aws_api_gateway_rest_api.este.root_resource_id
  path_part   = each.key
}

resource "aws_api_gateway_resource" "nivel_2" {
  for_each = {
    equipo_id         = "equipos"
    disponibilidad_id = "disponibilidad"
    telemetria_id     = "telemetria"
  }

  rest_api_id = aws_api_gateway_rest_api.este.id
  parent_id   = aws_api_gateway_resource.nivel_1[each.value].id
  path_part   = "{id}"
}

resource "aws_api_gateway_resource" "nivel_3" {
  for_each = {
    foto   = "equipo_id"
    ultima = "telemetria_id"
    ruta   = "telemetria_id"
  }

  rest_api_id = aws_api_gateway_rest_api.este.id
  parent_id   = aws_api_gateway_resource.nivel_2[each.value].id
  path_part   = each.key
}

resource "aws_api_gateway_authorizer" "cognito" {
  name          = "${var.prefijo}-cognito"
  rest_api_id   = aws_api_gateway_rest_api.este.id
  type          = "COGNITO_USER_POOLS"
  provider_arns = [var.user_pool_arn]
}

resource "aws_api_gateway_method" "este" {
  for_each = local.rutas

  rest_api_id   = aws_api_gateway_rest_api.este.id
  resource_id   = local.recursos[each.value.recurso].id
  http_method   = each.value.metodo
  authorization = "COGNITO_USER_POOLS"
  authorizer_id = aws_api_gateway_authorizer.cognito.id
}

resource "aws_api_gateway_integration" "este" {
  for_each = local.rutas

  rest_api_id             = aws_api_gateway_rest_api.este.id
  resource_id             = local.recursos[each.value.recurso].id
  http_method             = aws_api_gateway_method.este[each.key].http_method
  integration_http_method = "POST"
  type                    = "AWS_PROXY"
  uri                     = var.funciones[each.value.funcion].invoke_arn
}

resource "aws_lambda_permission" "api" {
  for_each = local.rutas

  statement_id  = "api-${each.key}"
  action        = "lambda:InvokeFunction"
  function_name = var.funciones[each.value.funcion].nombre
  principal     = "apigateway.amazonaws.com"
  source_arn    = "${aws_api_gateway_rest_api.este.execution_arn}/*/${each.value.metodo}${replace(local.recursos[each.value.recurso].path, "{id}", "*")}"
}

resource "aws_api_gateway_deployment" "este" {
  rest_api_id = aws_api_gateway_rest_api.este.id

  triggers = {
    version = sha1(jsonencode([
      local.rutas,
      [for r in local.recursos : r.id],
      [for m in aws_api_gateway_method.este : [m.id, m.authorizer_id]],
      [for i in aws_api_gateway_integration.este : [i.id, i.uri]],
    ]))
  }

  lifecycle {
    create_before_destroy = true
  }

  depends_on = [aws_api_gateway_integration.este]
}

resource "aws_api_gateway_stage" "api" {
  rest_api_id   = aws_api_gateway_rest_api.este.id
  deployment_id = aws_api_gateway_deployment.este.id
  stage_name    = "api"
}

resource "aws_api_gateway_method_settings" "este" {
  rest_api_id = aws_api_gateway_rest_api.este.id
  stage_name  = aws_api_gateway_stage.api.stage_name
  method_path = "*/*"

  settings {
    metrics_enabled        = true
    throttling_rate_limit  = var.limite_por_seg
    throttling_burst_limit = var.limite_rafagas
  }
}
