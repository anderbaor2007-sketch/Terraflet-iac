variable "prefijo" {
  type = string
}

variable "correos" {
  type = list(string)
}

variable "crear_identidades" {
  type    = bool
  default = true
}
