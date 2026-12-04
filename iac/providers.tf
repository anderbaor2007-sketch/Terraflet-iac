provider "aws" {
  region = var.region

  default_tags {
    tags = local.etiquetas
  }
}

provider "aws" {
  alias  = "global"
  region = "us-east-1"

  default_tags {
    tags = local.etiquetas
  }
}
