variable "prefijo" {
  type = string
}

variable "sufijo" {
  type = string
}

variable "proteger" {
  type = bool
}

variable "colas" {
  type = map(object({
    nombre = string
    arn    = string
    url    = string
  }))
}

variable "stream" {
  type = string
}

variable "api" {
  type = string
}

variable "funciones" {
  type = list(string)
}
