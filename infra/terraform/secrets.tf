# Secretos. La contraseña de RDS la genera y guarda el propio RDS (manage_master_user_password,
# ver rds.tf). Aquí van la clave que firma los tokens y el valor del encabezado de origen.

resource "random_password" "secret_key" {
  length  = 64
  special = false
}

resource "aws_secretsmanager_secret" "secret_key" {
  name_prefix             = "${local.name}/secret-key-"
  description             = "GV_SECRET_KEY de la API (firma de JWT y cookies del panel)"
  recovery_window_in_days = 0 # demo: se borra al momento en el destroy
}

resource "aws_secretsmanager_secret_version" "secret_key" {
  secret_id     = aws_secretsmanager_secret.secret_key.id
  secret_string = random_password.secret_key.result
}

# CloudFront añade X-Origin-Verify con este valor y el ALB solo reenvía si coincide: así nadie
# puede saltarse CloudFront (y el WAF) entrando directo al DNS del ALB.
resource "random_password" "origin_verify" {
  length  = 40
  special = false
}
