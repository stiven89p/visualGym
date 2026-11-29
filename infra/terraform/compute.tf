# Nodos de la API: Auto Scaling Group de 2 a 4 t3.micro en las subredes privadas de las dos zonas.
# Cada instancia arranca Docker y corre la imagen de ECR (ver user_data.sh.tftpl).

data "aws_ssm_parameter" "al2023" {
  name = "/aws/service/ami-amazon-linux-latest/al2023-ami-kernel-default-x86_64"
}

locals {
  user_data = templatefile("${path.module}/user_data.sh.tftpl", {
    region         = var.region
    registry       = split("/", aws_ecr_repository.api.repository_url)[0]
    image          = "${aws_ecr_repository.api.repository_url}:${var.image_tag}"
    db_secret_arn  = aws_db_instance.main.master_user_secret[0].secret_arn
    secret_key_arn = aws_secretsmanager_secret.secret_key.arn
    db_host        = aws_db_instance.main.address
    db_port        = aws_db_instance.main.port
    db_name        = aws_db_instance.main.db_name
    bucket         = aws_s3_bucket.logos.bucket
    s3_prefix      = local.logos_prefix
    log_group      = aws_cloudwatch_log_group.api.name
    timezone       = var.timezone
  })
  instance_tags = merge(local.tags, { Name = "${local.name}-api" })
}

resource "aws_launch_template" "api" {
  name_prefix   = "${local.name}-api-"
  image_id      = data.aws_ssm_parameter.al2023.insecure_value
  instance_type = var.instance_type
  user_data     = base64encode(local.user_data)

  update_default_version = true
  vpc_security_group_ids = [aws_security_group.api.id]

  iam_instance_profile {
    arn = aws_iam_instance_profile.api.arn
  }

  # IMDSv2 obligatorio. Salto 2: el contenedor (red bridge de Docker) también llega al IMDS para
  # que boto3 tome las credenciales del rol.
  metadata_options {
    http_endpoint               = "enabled"
    http_tokens                 = "required"
    http_put_response_hop_limit = 2
  }

  block_device_mappings {
    device_name = "/dev/xvda"
    ebs {
      volume_size           = 16
      volume_type           = "gp3"
      encrypted             = true
      delete_on_termination = true
    }
  }

  # default_tags no llega a lo que lanza el ASG: se etiqueta aquí (FinOps).
  tag_specifications {
    resource_type = "instance"
    tags          = local.instance_tags
  }

  tag_specifications {
    resource_type = "volume"
    tags          = local.instance_tags
  }

  tag_specifications {
    resource_type = "network-interface"
    tags          = local.instance_tags
  }

  lifecycle {
    create_before_destroy = true
  }
}

resource "aws_autoscaling_group" "api" {
  name                = "${local.name}-api"
  vpc_zone_identifier = aws_subnet.app[*].id
  min_size            = var.asg_min
  desired_capacity    = var.asg_desired
  max_size            = var.asg_max

  target_group_arns         = [aws_lb_target_group.api.arn]
  health_check_type         = "ELB"
  health_check_grace_period = 300

  launch_template {
    id      = aws_launch_template.api.id
    version = aws_launch_template.api.latest_version
  }

  # Una imagen nueva (image_tag) cambia la plantilla y reemplaza los nodos de uno en uno.
  instance_refresh {
    strategy = "Rolling"
    preferences {
      min_healthy_percentage = 50
      instance_warmup        = 120
    }
  }

  dynamic "tag" {
    for_each = local.instance_tags
    content {
      key                 = tag.key
      value               = tag.value
      propagate_at_launch = true
    }
  }

  depends_on = [aws_route.app_nat, aws_vpc_endpoint.s3]
}

resource "aws_autoscaling_policy" "cpu" {
  name                   = "${local.name}-cpu-${var.cpu_target}"
  autoscaling_group_name = aws_autoscaling_group.api.name
  policy_type            = "TargetTrackingScaling"

  target_tracking_configuration {
    predefined_metric_specification {
      predefined_metric_type = "ASGAverageCPUUtilization"
    }
    target_value = var.cpu_target
  }
}
