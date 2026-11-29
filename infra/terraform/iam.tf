# Rol de las instancias: SSM (Session Manager, sin SSH) + lo mínimo que usa la API.
# Sin llaves de acceso en ningún sitio: boto3, la AWS CLI y Docker toman las credenciales del rol.

data "aws_iam_policy_document" "ec2_assume" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["ec2.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "api" {
  name               = "${local.name}-api-ec2"
  assume_role_policy = data.aws_iam_policy_document.ec2_assume.json
}

resource "aws_iam_role_policy_attachment" "ssm" {
  role       = aws_iam_role.api.name
  policy_arn = "arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore"
}

data "aws_iam_policy_document" "api" {
  statement {
    sid       = "LeerSecretos"
    actions   = ["secretsmanager:GetSecretValue"]
    resources = [aws_db_instance.main.master_user_secret[0].secret_arn, aws_secretsmanager_secret.secret_key.arn]
  }

  statement {
    sid       = "LogosEnS3"
    actions   = ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"]
    resources = ["${aws_s3_bucket.logos.arn}/${local.logos_prefix}*"]
  }

  # Sin ListBucket, S3 responde 403 (no 404) a un logo que no existe. Va sin condición de prefijo
  # porque esa comprobación implícita de GetObject no trae s3:prefix (el bucket solo tiene logos).
  statement {
    sid       = "ListarLogos"
    actions   = ["s3:ListBucket"]
    resources = [aws_s3_bucket.logos.arn]
  }

  statement {
    sid       = "LoginECR"
    actions   = ["ecr:GetAuthorizationToken"]
    resources = ["*"]
  }

  statement {
    sid       = "DescargarImagen"
    actions   = ["ecr:BatchCheckLayerAvailability", "ecr:GetDownloadUrlForLayer", "ecr:BatchGetImage"]
    resources = [aws_ecr_repository.api.arn]
  }

  statement {
    sid       = "LogsDelContenedor"
    actions   = ["logs:CreateLogStream", "logs:PutLogEvents"]
    resources = ["${aws_cloudwatch_log_group.api.arn}:*"]
  }
}

resource "aws_iam_role_policy" "api" {
  name   = "${local.name}-api-minimo"
  role   = aws_iam_role.api.id
  policy = data.aws_iam_policy_document.api.json
}

resource "aws_iam_instance_profile" "api" {
  name = "${local.name}-api-ec2"
  role = aws_iam_role.api.name
}
