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

  validation {
    condition     = contains(["dev", "prod"], var.entorno)
    error_message = "entorno debe ser dev o prod."
  }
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

variable "crear_identidades_ses" {
  type    = bool
  default = true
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

  validation {
    condition     = alltrue([for u in var.usuarios_demo : u.grupo != "empresas" || u.empresa_id != null])
    error_message = "Toda cuenta del grupo empresas necesita empresa_id."
  }

  validation {
    condition     = length(var.usuarios_demo) == length(distinct([for u in var.usuarios_demo : lower(u.correo)]))
    error_message = "No repitas correos en usuarios_demo."
  }
}

variable "claves_usuarios" {
  description = "Contraseña de cada usuario de usuarios_demo, por correo. Va en credenciales.auto.tfvars, que Git ignora"
  type        = map(string)
  default     = {}
  sensitive   = true

  validation {
    condition = alltrue([
      for clave in values(var.claves_usuarios) :
      length(clave) >= 8 && can(regex("[a-z]", clave)) && can(regex("[A-Z]", clave)) && can(regex("[0-9]", clave)) && can(regex("[^A-Za-z0-9]", clave))
    ])
    error_message = "Cada contraseña necesita al menos 8 caracteres, mayúscula, minúscula, número y símbolo."
  }
}

variable "pasarela_url" {
  type    = string
  default = ""
}

variable "monto_maximo" {
  type    = number
  default = 50000

  validation {
    condition     = var.monto_maximo > 0
    error_message = "monto_maximo debe ser mayor que cero."
  }
}

variable "minutos_vencimiento" {
  description = "Minutos que tiene el cliente para pagar una reserva antes de que se cancele"
  type        = number
  default     = 15

  validation {
    condition     = var.minutos_vencimiento >= 5 && var.minutos_vencimiento <= 1440
    error_message = "minutos_vencimiento debe estar entre 5 y 1440."
  }
}

variable "pasarela_credencial" {
  type      = string
  default   = "simulada"
  sensitive = true
}

variable "dispositivos" {
  type = map(object({
    empresa = string
    ciudad  = string
  }))
  default = {
    "EQ-001" = { empresa = "EMP-001", ciudad = "Trujillo" }
    "EQ-002" = { empresa = "EMP-001", ciudad = "Trujillo" }
  }
}

variable "geocerca" {
  type = object({
    radio_km = number
    ciudades = map(object({
      latitud  = number
      longitud = number
    }))
  })
  default = {
    radio_km = 50
    ciudades = {
      Trujillo = { latitud = -8.1116, longitud = -79.0288 }
      Piura    = { latitud = -5.1945, longitud = -80.6328 }
      Lima     = { latitud = -12.0464, longitud = -77.0428 }
      Chimbote = { latitud = -9.0745, longitud = -78.5936 }
    }
  }

  validation {
    condition     = var.geocerca.radio_km > 0
    error_message = "El radio de la geocerca debe ser mayor que cero."
  }
}

variable "proteger_datos" {
  type    = bool
  default = false
}

variable "instancias_aurora" {
  description = "Instancias del clúster Aurora: 1 solo escritor, 2 agrega réplica de alta disponibilidad en otra zona"
  type        = number
  default     = 1

  validation {
    condition     = contains([1, 2], var.instancias_aurora)
    error_message = "instancias_aurora debe ser 1 o 2."
  }
}

variable "aurora_capacidad_max" {
  description = "Capacidad máxima de Aurora Serverless v2 en ACU"
  type        = number
  default     = 2

  validation {
    condition     = var.aurora_capacidad_max >= 1 && var.aurora_capacidad_max <= 16
    error_message = "aurora_capacidad_max debe estar entre 1 y 16 ACU."
  }
}

variable "dominio" {
  type    = string
  default = ""
}

variable "zona_id" {
  type    = string
  default = ""
}
