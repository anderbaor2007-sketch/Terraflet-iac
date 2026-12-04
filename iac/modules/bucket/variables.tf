variable "nombre" {
  type = string
}

variable "proteger" {
  type = bool
}

variable "politicas" {
  type    = list(string)
  default = []
}
