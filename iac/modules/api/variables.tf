variable "prefijo" {
  type = string
}

variable "user_pool_arn" {
  type = string
}

variable "funciones" {
  type = map(object({
    nombre     = string
    invoke_arn = string
  }))
}

variable "limite_por_seg" {
  type = number
}

variable "limite_rafagas" {
  type = number
}
