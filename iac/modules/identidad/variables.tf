variable "prefijo" {
  type = string
}

variable "usuarios" {
  type = list(object({
    correo     = string
    grupo      = string
    empresa_id = optional(string)
  }))
}

variable "clave" {
  type      = string
  sensitive = true
}
