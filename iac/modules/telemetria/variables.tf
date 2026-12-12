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
  type = map(object({
    empresa = string
    ciudad  = string
  }))
}

variable "geocerca" {
  type = object({
    radio_km = number
    ciudades = map(object({
      latitud  = number
      longitud = number
    }))
  })
}

variable "radio_base_km" {
  description = "Distancia (km) a la que se considera que el equipo está en la empresa o en la obra"
  type        = number
  default     = 1

  validation {
    condition     = var.radio_base_km > 0 && var.radio_base_km <= 10
    error_message = "radio_base_km debe estar entre 0 y 10 km."
  }
}
