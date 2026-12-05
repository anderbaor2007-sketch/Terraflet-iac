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

variable "tema_alertas_arn" {
  type = string
}

variable "correo_alertas" {
  type = string
}

variable "dispositivos" {
  type = map(string)
}

variable "geocerca" {
  type = object({
    latitud  = number
    longitud = number
    radio_km = number
  })
}
