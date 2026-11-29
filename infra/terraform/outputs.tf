output "cloudfront_url" {
  description = "URL pública (HTTPS). La app Android usa <url>/api/v1/."
  value       = "https://${aws_cloudfront_distribution.main.domain_name}"
}

output "alb_dns" {
  description = "DNS del ALB (directo responde 403: solo se entra por CloudFront)."
  value       = aws_lb.api.dns_name
}

output "rds_endpoint" {
  value = aws_db_instance.main.endpoint
}

output "rds_secret_arn" {
  description = "Secreto de Secrets Manager con el usuario y la contraseña de RDS."
  value       = aws_db_instance.main.master_user_secret[0].secret_arn
}

output "ecr_repo_url" {
  value = aws_ecr_repository.api.repository_url
}

output "bucket" {
  description = "Bucket de los logos."
  value       = aws_s3_bucket.logos.bucket
}

output "asg_name" {
  value = aws_autoscaling_group.api.name
}

output "target_group_arn" {
  value = aws_lb_target_group.api.arn
}

output "log_group" {
  value = aws_cloudwatch_log_group.api.name
}

output "dashboard_url" {
  value = "https://${var.region}.console.aws.amazon.com/cloudwatch/home?region=${var.region}#dashboards/dashboard/${aws_cloudwatch_dashboard.main.dashboard_name}"
}

output "region" {
  value = var.region
}

# Instancias en marcha del ASG en el momento del apply (pueden cambiar si escala o se reemplazan;
# para el valor actual: terraform refresh && terraform output instance_ids).
data "aws_instances" "api" {
  instance_tags = {
    "aws:autoscaling:groupName" = aws_autoscaling_group.api.name
  }
  instance_state_names = ["running", "pending"]
}

output "instance_ids" {
  value = data.aws_instances.api.ids
}

output "instance_private_ips" {
  value = data.aws_instances.api.private_ips
}
