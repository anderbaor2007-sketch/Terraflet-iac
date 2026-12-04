variable "nombre" {
  type = string
}

variable "codigo" {
  type = string
}

variable "adicionales" {
  type    = list(string)
  default = []
}

variable "entorno" {
  type    = map(string)
  default = {}
}

variable "permisos" {
  type = list(object({
    acciones = list(string)
    recursos = list(string)
  }))
  default = []
}

variable "timeout" {
  type    = number
  default = 10
}

variable "memoria" {
  type    = number
  default = 256
}
