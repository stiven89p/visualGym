# CloudFront delante del ALB: HTTPS con el certificado *.cloudfront.net (sin dominio propio), que es
# lo que exige la app Android firmada. CloudFront -> ALB va por HTTP dentro de la red de AWS.
#
# Caché: /api/* y /panel/* nunca (datos por usuario); /media/* (logos con hash en el nombre) y
# /panel/static/* (CSS) sí.
#
# Origen: se usa la política gestionada AllViewerAndCloudFrontHeaders en lugar de
# AllViewerExceptHostHeader. Reenvía el Host del usuario (xxxx.cloudfront.net) y
# CloudFront-Forwarded-Proto; con ellos las URL absolutas que genera la app (CSS del panel,
# redirecciones de barra final) apuntan a CloudFront con https y no al DNS del ALB, que respondería
# 403. El ALB no mira el Host (la regla es por encabezado), así que no estorba.

data "aws_cloudfront_cache_policy" "disabled" {
  name = "Managed-CachingDisabled"
}

data "aws_cloudfront_cache_policy" "optimized" {
  name = "Managed-CachingOptimized"
}

data "aws_cloudfront_origin_request_policy" "all_viewer" {
  name = "Managed-AllViewerAndCloudFrontHeaders-2022-06"
}

locals {
  alb_origin_id = "alb-${local.name}"
  dynamic_paths = ["/api/*", "/panel/*"]
  cached_paths  = ["/media/*", "/panel/static/*"]
}

resource "aws_cloudfront_distribution" "main" {
  enabled         = true
  comment         = "GYMVISUAL API y panel"
  is_ipv6_enabled = true
  price_class     = "PriceClass_100"
  http_version    = "http2and3"
  web_acl_id      = var.enable_waf ? aws_wafv2_web_acl.cdn[0].arn : null

  origin {
    origin_id   = local.alb_origin_id
    domain_name = aws_lb.api.dns_name

    custom_origin_config {
      http_port              = 80
      https_port             = 443
      origin_protocol_policy = "http-only"
      origin_ssl_protocols   = ["TLSv1.2"]
    }

    custom_header {
      name  = "X-Origin-Verify"
      value = random_password.origin_verify.result
    }
  }

  # Cualquier otra ruta (/, /docs...) se trata como dinámica.
  default_cache_behavior {
    target_origin_id         = local.alb_origin_id
    viewer_protocol_policy   = "redirect-to-https"
    allowed_methods          = ["GET", "HEAD", "OPTIONS", "PUT", "POST", "PATCH", "DELETE"]
    cached_methods           = ["GET", "HEAD"]
    cache_policy_id          = data.aws_cloudfront_cache_policy.disabled.id
    origin_request_policy_id = data.aws_cloudfront_origin_request_policy.all_viewer.id
    compress                 = true
  }

  # El orden importa: /panel/static/* va antes que /panel/*.
  dynamic "ordered_cache_behavior" {
    for_each = local.cached_paths
    content {
      path_pattern           = ordered_cache_behavior.value
      target_origin_id       = local.alb_origin_id
      viewer_protocol_policy = "redirect-to-https"
      allowed_methods        = ["GET", "HEAD"]
      cached_methods         = ["GET", "HEAD"]
      cache_policy_id        = data.aws_cloudfront_cache_policy.optimized.id
      compress               = true
    }
  }

  dynamic "ordered_cache_behavior" {
    for_each = local.dynamic_paths
    content {
      path_pattern             = ordered_cache_behavior.value
      target_origin_id         = local.alb_origin_id
      viewer_protocol_policy   = "redirect-to-https"
      allowed_methods          = ["GET", "HEAD", "OPTIONS", "PUT", "POST", "PATCH", "DELETE"]
      cached_methods           = ["GET", "HEAD"]
      cache_policy_id          = data.aws_cloudfront_cache_policy.disabled.id
      origin_request_policy_id = data.aws_cloudfront_origin_request_policy.all_viewer.id
      compress                 = true
    }
  }

  restrictions {
    geo_restriction {
      restriction_type = "none"
    }
  }

  viewer_certificate {
    cloudfront_default_certificate = true
  }

  tags = { Name = "${local.name}-cdn" }
}

# --- WAF opcional (enable_waf) -------------------------------------------------------------
# Ámbito CLOUDFRONT (debe vivir en us-east-1). Reglas comunes de AWS + límite por IP.

resource "aws_wafv2_web_acl" "cdn" {
  count = var.enable_waf ? 1 : 0
  name  = "${local.name}-cdn"
  scope = "CLOUDFRONT"

  default_action {
    allow {}
  }

  rule {
    name     = "aws-common"
    priority = 1

    override_action {
      none {}
    }

    statement {
      managed_rule_group_statement {
        vendor_name = "AWS"
        name        = "AWSManagedRulesCommonRuleSet"

        # La regla bloquea cuerpos de más de 8 KB: el logo (hasta 1 MB) y el sync de la app los
        # superan. Se deja en modo "contar".
        rule_action_override {
          name = "SizeRestrictions_BODY"
          action_to_use {
            count {}
          }
        }
      }
    }

    visibility_config {
      cloudwatch_metrics_enabled = true
      metric_name                = "${local.name}-aws-common"
      sampled_requests_enabled   = true
    }
  }

  rule {
    name     = "rate-limit"
    priority = 2

    action {
      block {}
    }

    statement {
      rate_based_statement {
        limit                 = var.waf_rate_limit
        aggregate_key_type    = "IP"
        evaluation_window_sec = 300
      }
    }

    visibility_config {
      cloudwatch_metrics_enabled = true
      metric_name                = "${local.name}-rate-limit"
      sampled_requests_enabled   = true
    }
  }

  visibility_config {
    cloudwatch_metrics_enabled = true
    metric_name                = "${local.name}-cdn"
    sampled_requests_enabled   = true
  }
}
