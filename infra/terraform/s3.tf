# Logos de los gimnasios (GV_S3_BUCKET). Privado: solo la API lo lee con el rol de la instancia y
# los sirve en /media/logos/... (CloudFront los guarda en caché).

locals {
  logos_prefix = "logos/"
}

resource "aws_s3_bucket" "logos" {
  bucket_prefix = "${local.name}-logos-"
  force_destroy = true # demo: el destroy lo vacía (con versiones) y lo borra
}

resource "aws_s3_bucket_ownership_controls" "logos" {
  bucket = aws_s3_bucket.logos.id
  rule {
    object_ownership = "BucketOwnerEnforced"
  }
}

resource "aws_s3_bucket_public_access_block" "logos" {
  bucket                  = aws_s3_bucket.logos.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_server_side_encryption_configuration" "logos" {
  bucket = aws_s3_bucket.logos.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

resource "aws_s3_bucket_versioning" "logos" {
  bucket = aws_s3_bucket.logos.id
  versioning_configuration {
    status = "Enabled"
  }
}

# Las versiones antiguas (logos reemplazados) se borran solas a los 30 días.
resource "aws_s3_bucket_lifecycle_configuration" "logos" {
  bucket = aws_s3_bucket.logos.id

  rule {
    id     = "versiones-antiguas"
    status = "Enabled"
    filter {}

    noncurrent_version_expiration {
      noncurrent_days = 30
    }
  }

  depends_on = [aws_s3_bucket_versioning.logos]
}
