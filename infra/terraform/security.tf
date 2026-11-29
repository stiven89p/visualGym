# Grupos de seguridad encadenados: CloudFront -> sg-alb:80 -> sg-api:8000 -> sg-rds:5432.
# No hay puerto 22: a las instancias se entra con SSM Session Manager.
# AWS no deja que el nombre de un grupo empiece por "sg-", así que el nombre lleva el prefijo del
# proyecto y la etiqueta Name es la del diseño (sg-alb, sg-api, sg-rds).

# Lista de prefijos gestionada con las IP de origen de CloudFront. Cuenta como ~55 reglas en la
# cuota de 60 por grupo, por eso sg-alb solo abre el puerto 80 (CloudFront -> ALB va por HTTP).
data "aws_ec2_managed_prefix_list" "cloudfront" {
  name = "com.amazonaws.global.cloudfront.origin-facing"
}

resource "aws_security_group" "alb" {
  name        = "${local.name}-sg-alb"
  description = "ALB: HTTP 80 solo desde CloudFront"
  vpc_id      = aws_vpc.main.id
  tags        = { Name = "sg-alb" }
}

resource "aws_vpc_security_group_ingress_rule" "alb_from_cloudfront" {
  security_group_id = aws_security_group.alb.id
  description       = "HTTP desde los origenes de CloudFront"
  ip_protocol       = "tcp"
  from_port         = 80
  to_port           = 80
  prefix_list_id    = data.aws_ec2_managed_prefix_list.cloudfront.id
}

resource "aws_vpc_security_group_egress_rule" "alb_to_api" {
  security_group_id            = aws_security_group.alb.id
  description                  = "Peticiones y health checks a la API"
  ip_protocol                  = "tcp"
  from_port                    = 8000
  to_port                      = 8000
  referenced_security_group_id = aws_security_group.api.id
}

resource "aws_security_group" "api" {
  name        = "${local.name}-sg-api"
  description = "API: 8000 solo desde el ALB"
  vpc_id      = aws_vpc.main.id
  tags        = { Name = "sg-api" }
}

resource "aws_vpc_security_group_ingress_rule" "api_from_alb" {
  security_group_id            = aws_security_group.api.id
  description                  = "API desde el ALB"
  ip_protocol                  = "tcp"
  from_port                    = 8000
  to_port                      = 8000
  referenced_security_group_id = aws_security_group.alb.id
}

resource "aws_vpc_security_group_egress_rule" "api_to_rds" {
  security_group_id            = aws_security_group.api.id
  description                  = "PostgreSQL en RDS"
  ip_protocol                  = "tcp"
  from_port                    = 5432
  to_port                      = 5432
  referenced_security_group_id = aws_security_group.rds.id
}

# HTTPS de salida: ECR, Secrets Manager, CloudWatch Logs, SSM, S3 y los repositorios de paquetes
# de Amazon Linux (por el NAT o el endpoint de S3).
resource "aws_vpc_security_group_egress_rule" "api_https" {
  security_group_id = aws_security_group.api.id
  description       = "HTTPS a servicios de AWS"
  ip_protocol       = "tcp"
  from_port         = 443
  to_port           = 443
  cidr_ipv4         = "0.0.0.0/0"
}

resource "aws_security_group" "rds" {
  name        = "${local.name}-sg-rds"
  description = "RDS: 5432 solo desde la API"
  vpc_id      = aws_vpc.main.id
  tags        = { Name = "sg-rds" }
  # Sin reglas de salida: Terraform quita la regla "todo permitido" que crea AWS.
}

resource "aws_vpc_security_group_ingress_rule" "rds_from_api" {
  security_group_id            = aws_security_group.rds.id
  description                  = "PostgreSQL desde la API"
  ip_protocol                  = "tcp"
  from_port                    = 5432
  to_port                      = 5432
  referenced_security_group_id = aws_security_group.api.id
}
