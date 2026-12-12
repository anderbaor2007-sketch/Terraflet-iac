variable "prefijo" {
  type = string
}

variable "codigo_funciones" {
  type = string
}

variable "codigo_db" {
  type = string
}

variable "remitente" {
  type = string
}

variable "identidades_arn" {
  type = list(string)
}

variable "escritura" {
  type = object({
    entorno = map(string)
    permisos = list(object({
      acciones = list(string)
      recursos = list(string)
    }))
  })
}

variable "usuarios" {
  type = list(object({
    correo     = string
    grupo      = string
    empresa_id = optional(string)
  }))
}

variable "claves" {
  type      = map(string)
  sensitive = true
}
