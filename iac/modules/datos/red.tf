data "aws_availability_zones" "disponibles" {
  state = "available"
}

resource "aws_vpc" "este" {
  cidr_block           = "10.40.0.0/16"
  enable_dns_support   = true
  enable_dns_hostnames = true

  tags = {
    Name = var.prefijo
  }
}

resource "aws_default_security_group" "este" {
  vpc_id = aws_vpc.este.id
}

resource "aws_subnet" "privada" {
  count = 2

  vpc_id            = aws_vpc.este.id
  cidr_block        = cidrsubnet(aws_vpc.este.cidr_block, 8, count.index)
  availability_zone = data.aws_availability_zones.disponibles.names[count.index]

  tags = {
    Name = "${var.prefijo}-privada-${count.index + 1}"
  }
}

resource "aws_db_subnet_group" "este" {
  name       = "${var.prefijo}-aurora"
  subnet_ids = aws_subnet.privada[*].id
}

resource "aws_security_group" "aurora" {
  name        = "${var.prefijo}-aurora"
  description = "Aurora sin acceso de red entrante"
  vpc_id      = aws_vpc.este.id
}
