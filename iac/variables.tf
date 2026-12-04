variable "region" {
  type    = string
  default = "us-east-2"
}

variable "proyecto" {
  type    = string
  default = "terrafleet"
}

variable "entorno" {
  type    = string
  default = "dev"
}

variable "correo_remitente" {
  type = string

  validation {
    condition     = can(regex("^[^@\\s']+@[^@\\s']+\\.[^@\\s']+$", var.correo_remitente))
    error_message = "correo_remitente debe ser un correo válido."
  }
}

variable "correos_verificados" {
  type    = list(string)
  default = []
}

variable "usuarios_demo" {
  type = list(object({
    correo     = string
    grupo      = string
    empresa_id = optional(string)
  }))
  default = []

  validation {
    condition = alltrue([
      for u in var.usuarios_demo : contains(["clientes", "empresas", "administradores"], u.grupo)
    ])
    error_message = "El grupo debe ser clientes, empresas o administradores."
  }
}

variable "clave_usuarios_demo" {
  type      = string
  default   = null
  sensitive = true
}

variable "pasarela_url" {
  type    = string
  default = ""
}

variable "pasarela_credencial" {
  type      = string
  default   = "simulada"
  sensitive = true
}

variable "dispositivos" {
  type = map(string)
  default = {
    "EQ-001" = "EMP-001"
    "EQ-002" = "EMP-001"
    "EQ-003" = "EMP-002"
  }
}

variable "geocerca" {
  type = object({
    latitud  = number
    longitud = number
    radio_km = number
  })
  default = {
    latitud  = -8.1116
    longitud = -79.0288
    radio_km = 50
  }
}

variable "proteger_datos" {
  type    = bool
  default = false
}

variable "dominio" {
  type    = string
  default = ""
}

variable "zona_id" {
  type    = string
  default = ""
}
