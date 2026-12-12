variable "prefijo" {
  type = string
}

variable "codigo_funciones" {
  type = string
}

variable "codigo_db" {
  type = string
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

variable "lectura" {
  type = object({
    entorno = map(string)
    permisos = list(object({
      acciones = list(string)
      recursos = list(string)
    }))
  })
}

variable "minutos_vencimiento" {
  type = number
}

variable "colas" {
  type = map(object({
    nombre = string
    arn    = string
    url    = string
  }))
}

variable "remitente" {
  type = string
}

variable "identidades_arn" {
  type = list(string)
}

variable "pasarela_url" {
  type = string
}

variable "pasarela_credencial" {
  type      = string
  sensitive = true
}
