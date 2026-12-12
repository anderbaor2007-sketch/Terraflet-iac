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

variable "codigo_cancela" {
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

variable "cola_notificaciones" {
  type = object({
    nombre = string
    arn    = string
    url    = string
  })
}

variable "usuarios" {
  type = object({
    id  = string
    arn = string
  })
}

variable "minutos_vencimiento" {
  type = number
}

variable "telemetria" {
  type = object({
    nombre = string
    arn    = string
  })
}

variable "monto_maximo" {
  type = number
}

variable "distribucion_arn" {
  type = string
}

variable "origen_web" {
  type = list(string)
}
