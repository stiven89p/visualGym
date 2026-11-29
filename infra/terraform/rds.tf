# PostgreSQL 16 en las subredes de datos. Sin Multi-AZ queda en la zona a: la instancia de la
# zona b le habla a través de zonas (la conexión entre zonas que pide el entregable).

resource "aws_db_subnet_group" "main" {
  name       = "${local.name}-data"
  subnet_ids = aws_subnet.data[*].id
  tags       = { Name = "${local.name}-data" }
}

resource "aws_db_parameter_group" "pg" {
  name_prefix = "${local.name}-pg16-"
  family      = "postgres16"
  description = "GYMVISUAL: TLS obligatorio"

  parameter {
    name         = "rds.force_ssl"
    value        = "1"
    apply_method = "pending-reboot"
  }

  lifecycle {
    create_before_destroy = true
  }
}

resource "aws_db_instance" "main" {
  identifier     = "${local.name}-db"
  engine         = "postgres"
  engine_version = var.db_engine_version
  instance_class = var.db_instance_class

  allocated_storage = 20
  storage_type      = "gp3"
  storage_encrypted = true

  db_name  = "gymvisual"
  username = "gymvisual"
  # RDS genera la contraseña y la guarda en Secrets Manager; nunca pasa por Terraform ni el estado.
  manage_master_user_password = true

  db_subnet_group_name   = aws_db_subnet_group.main.name
  vpc_security_group_ids = [aws_security_group.rds.id]
  parameter_group_name   = aws_db_parameter_group.pg.name
  publicly_accessible    = false
  multi_az               = var.db_multi_az
  availability_zone      = var.db_multi_az ? null : var.azs[0]

  backup_retention_period    = 1
  skip_final_snapshot        = true
  deletion_protection        = false
  apply_immediately          = true
  auto_minor_version_upgrade = true

  performance_insights_enabled = false

  tags = { Name = "${local.name}-db" }
}
