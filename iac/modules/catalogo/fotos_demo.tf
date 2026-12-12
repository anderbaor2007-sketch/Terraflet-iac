locals {
  ruta_fotos = "${path.root}/../database/fotos"
}

locals {
  tipos_foto = {
    jpg  = "image/jpeg"
    jpeg = "image/jpeg"
    png  = "image/png"
    webp = "image/webp"
  }
}

locals {
  fotos_demo = {
    for archivo in fileset(local.ruta_fotos, "*.{jpg,jpeg,png,webp,JPG,JPEG,PNG,WEBP}") :
    trimsuffix(archivo, ".${regex("[^.]+$", archivo)}") => archivo
  }
}

locals {
  terminos_demo = {
    for archivo in fileset("${local.ruta_fotos}/terminos", "*.pdf") :
    trimsuffix(archivo, ".pdf") => archivo
  }
}

resource "aws_s3_object" "fotos_demo" {
  for_each = local.fotos_demo

  bucket       = module.fotos.id
  key          = "fotos/${each.key}"
  source       = "${local.ruta_fotos}/${each.value}"
  etag         = filemd5("${local.ruta_fotos}/${each.value}")
  content_type = local.tipos_foto[lower(regex("[^.]+$", each.value))]

  depends_on = [aws_s3_bucket_notification.fotos]
}

resource "aws_s3_object" "terminos_demo" {
  for_each = local.terminos_demo

  bucket       = module.fotos.id
  key          = "fotos/terminos/${each.key}"
  source       = "${local.ruta_fotos}/terminos/${each.value}"
  etag         = filemd5("${local.ruta_fotos}/terminos/${each.value}")
  content_type = "application/pdf"

  depends_on = [aws_s3_bucket_notification.fotos]
}
