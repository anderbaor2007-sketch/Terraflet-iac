variable "region" {
  type    = string
  default = "us-east-2"
}

variable "proyecto" {
  type    = string
  default = "terrafleet"
}

variable "repositorio" {
  description = "Repositorio de GitHub con mayúsculas y minúsculas exactas, como dueño/nombre"
  type        = string
  default     = "anderbaor2007-sketch@297744286/Terraflet-iac@1482923495"

  validation {
    condition     = can(regex("^[A-Za-z0-9_.@-]+/[A-Za-z0-9_.@-]+$", var.repositorio))
    error_message = "repositorio debe tener la forma dueño/nombre."
  }
}

variable "ambientes" {
  type    = list(string)
  default = ["dev", "prod"]
}

variable "crear_proveedor_oidc" {
  description = "Poner en false si la cuenta ya tiene el proveedor token.actions.githubusercontent.com"
  type        = bool
  default     = true
}
