output "url_aplicacion" {
  value = module.acceso.url
}

output "user_pool_id" {
  value = module.identidad.user_pool_id
}

output "tabla_telemetria" {
  value = module.telemetria.tabla
}

output "athena_workgroup" {
  value = module.telemetria.athena_workgroup
}

output "simulador" {
  value     = module.telemetria.simulador
  sensitive = true
}
