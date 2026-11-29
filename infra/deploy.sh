#!/usr/bin/env bash
# Despliegue de GYMVISUAL en AWS (Git Bash en Windows, Linux o macOS).
#
#   1. terraform init
#   2. crea solo el repositorio ECR
#   3. construye la imagen de backend/ y la sube a ECR
#   4. terraform apply completo (VPC, RDS, ALB, ASG, CloudFront...)
#   5. espera a que el target group tenga 2 nodos sanos e imprime la URL
#
# Uso:   infra/deploy.sh
#        IMAGE_TAG=v1 AUTO_APPROVE=1 TF_VAR_alert_email=equipo@example.com infra/deploy.sh
# Requisitos: terraform >= 1.6, AWS CLI v2 con credenciales, Docker en marcha.
set -euo pipefail
export MSYS_NO_PATHCONV=1 # Git Bash: no convertir /gymvisual/api ni ARN en rutas de Windows

cd "$(dirname "$0")"
TF=(terraform -chdir=terraform)
IMAGE_TAG="${IMAGE_TAG:-$(git rev-parse --short HEAD 2>/dev/null || echo manual)-$(date +%Y%m%d%H%M%S)}"
APPROVE=()
if [[ "${AUTO_APPROVE:-}" == "1" ]]; then APPROVE=(-auto-approve); fi
REGION="$(aws configure get region || true)"
REGION="${REGION:-us-east-1}"

echo "== Cuenta: $(aws sts get-caller-identity --query Account --output text)  Región: $REGION  Imagen: $IMAGE_TAG"

echo "== 1/5 terraform init"
"${TF[@]}" init -input=false

echo "== 2/5 Repositorio ECR"
"${TF[@]}" apply -input=false "${APPROVE[@]}" -var "image_tag=$IMAGE_TAG" -target=aws_ecr_repository.api -target=aws_ecr_lifecycle_policy.api
REPO="$(aws ecr describe-repositories --region "$REGION" --repository-names gymvisual-api --query 'repositories[0].repositoryUri' --output text)"
REGISTRY="${REPO%%/*}"

echo "== 3/5 Imagen $REPO:$IMAGE_TAG"
aws ecr get-login-password --region "$REGION" | docker login --username AWS --password-stdin "$REGISTRY"
docker build --platform linux/amd64 -t "$REPO:$IMAGE_TAG" ../backend
docker push "$REPO:$IMAGE_TAG"

# En una cuenta nueva, el rol de servicio de Auto Scaling se crea con el primer ASG y tarda en
# propagarse: el ASG falla con "Access denied ... AWSServiceRoleForAutoScaling". Se crea antes.
if aws iam create-service-linked-role --aws-service-name autoscaling.amazonaws.com >/dev/null 2>&1; then
  echo "== Rol de servicio de Auto Scaling creado; esperando a que se propague"
  sleep 20
fi

echo "== 4/5 terraform apply completo (CloudFront tarda 5-10 minutos)"
"${TF[@]}" apply -input=false "${APPROVE[@]}" -var "image_tag=$IMAGE_TAG"

echo "== 5/5 Esperando 2 nodos sanos en el balanceador"
TG="$("${TF[@]}" output -raw target_group_arn)"
for i in $(seq 1 90); do
  HEALTHY="$(aws elbv2 describe-target-health --region "$REGION" --target-group-arn "$TG" \
    --query "length(TargetHealthDescriptions[?TargetHealth.State=='healthy'])" --output text)"
  echo "  intento $i: $HEALTHY sanos"
  if [[ "$HEALTHY" -ge 2 ]]; then break; fi
  if [[ "$i" -eq 90 ]]; then
    echo "No hay 2 nodos sanos tras 15 minutos. Revisar: aws logs tail /gymvisual/api --since 30m" >&2
    exit 1
  fi
  sleep 10
done

URL="$("${TF[@]}" output -raw cloudfront_url)"
echo
echo "Listo: $URL"
echo "  Salud:  $URL/api/v1/health"
echo "  Panel:  $URL/panel/"
echo "  App:    gradlew.bat assembleRelease -PapiBaseUrl=$URL/api/v1/"
echo "  Datos de ejemplo: infra/seed.sh    Evidencias: infra/evidencias.sh"
echo "  Para borrar todo: terraform -chdir=infra/terraform destroy -var image_tag=$IMAGE_TAG"
