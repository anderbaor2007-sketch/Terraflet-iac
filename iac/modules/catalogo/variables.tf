variable "prefijo" {
  type = string
}

variable "sufijo" {
  type = string
}

variable "proteger" {
  type = bool
}

variable "codigo_funciones" {
  type = string
}

variable "codigo_db" {
  type = string
}

variable "codigo_api" {
  type = string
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

variable "escritura" {
  type = object({
    entorno = map(string)
    permisos = list(object({
      acciones = list(string)
      recursos = list(string)
    }))
  })
}

variable "cola_reservas" {
  type = object({
    nombre = string
    arn    = string
    url    = string
  })
}

variable "distribucion_arn" {
  type = string
}

variable "origen_web" {
  type = list(string)
}
