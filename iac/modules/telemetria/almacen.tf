resource "aws_dynamodb_table" "telemetria" {
  name                        = "${var.prefijo}-telemetria"
  billing_mode                = "PAY_PER_REQUEST"
  hash_key                    = "equipoId"
  range_key                   = "timestamp"
  deletion_protection_enabled = var.proteger

  attribute {
    name = "equipoId"
    type = "S"
  }

  attribute {
    name = "timestamp"
    type = "S"
  }

  attribute {
    name = "empresaId"
    type = "S"
  }

  global_secondary_index {
    name            = "empresa-timestamp"
    hash_key        = "empresaId"
    range_key       = "timestamp"
    projection_type = "ALL"
  }

  ttl {
    attribute_name = "ttl"
    enabled        = true
  }

  point_in_time_recovery {
    enabled = true
  }

  server_side_encryption {
    enabled = true
  }
}

resource "aws_dynamodb_table_item" "registro" {
  for_each = var.dispositivos

  table_name = aws_dynamodb_table.telemetria.name
  hash_key   = aws_dynamodb_table.telemetria.hash_key
  range_key  = aws_dynamodb_table.telemetria.range_key

  item = jsonencode({
    equipoId  = { S = "#REGISTRO" }
    timestamp = { S = each.key }
    empresa   = { S = each.value.empresa }
    ciudad    = { S = each.value.ciudad }
  })

  lifecycle {
    precondition {
      condition     = contains(keys(var.geocerca.ciudades), each.value.ciudad)
      error_message = "La ciudad de cada dispositivo debe tener coordenadas en la geocerca."
    }
  }
}
