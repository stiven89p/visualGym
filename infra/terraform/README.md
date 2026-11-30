# GYMVISUAL en AWS con Terraform

Despliegue de la API y el panel en tres capas y dos zonas de disponibilidad, siguiendo la topología
del documento del curso. **La cuenta es real y cobra**: se crea, se toman las evidencias y se destruye.

```
Usuario / app Android
   │ HTTPS (*.cloudfront.net)
   ▼
CloudFront (+ WAF opcional) ── añade X-Origin-Verify
   │ HTTP :80 (solo IP de CloudFront, lista de prefijos gestionada)
   ▼
ALB  ─ subredes públicas 10.0.1.0/24 (a) y 10.0.2.0/24 (b)          [sg-alb]
   │ :8000 (solo si X-Origin-Verify coincide; si no, 403)
   ▼
ASG 2–4 × EC2 t3.micro (Docker + imagen de ECR)                       [sg-api]
   subredes privadas de app 10.0.11.0/24 (a) y 10.0.12.0/24 (b)
   │ :5432 TLS                     │ HTTPS             │ endpoint gateway
   ▼                               ▼                   ▼
RDS PostgreSQL 16 (zona a)      NAT → ECR, Secrets   S3 (logos)
subredes de datos 10.0.21.0/24 y 10.0.22.0/24        [sg-rds]
```

La instancia de la zona b habla con RDS en la zona a: es la conexión entre zonas que se demuestra.
`/api/v1/health` devuelve `instancia` y `zona`, así que con varias peticiones se ve cómo el ALB
reparte entre las dos zonas.

## Archivos

| Archivo | Qué crea |
|---|---|
| `versions.tf` | Proveedores (AWS ~> 6, random) y etiquetas por defecto `Project`, `Env`, `ManagedBy`. |
| `variables.tf` | Parámetros (CIDR, tamaños, `image_tag`, `enable_nat`, `enable_waf`, `db_multi_az`, `alert_email`...). |
| `network.tf` | VPC 10.0.0.0/16, 6 subredes, IGW, 1 NAT Gateway, tablas de rutas, endpoint gateway de S3. |
| `security.tf` | `sg-alb` (80 desde CloudFront), `sg-api` (8000 desde sg-alb), `sg-rds` (5432 desde sg-api). Sin puerto 22. |
| `ecr.tf` | Repositorio `gymvisual-api`: escaneo al subir, conserva 5 imágenes. |
| `iam.tf` | Rol de instancia: SSM + leer 2 secretos, logos en S3, descargar de ECR, escribir logs. |
| `secrets.tf` | Secreto `GV_SECRET_KEY` (aleatorio) y valor del encabezado de origen. |
| `rds.tf` | PostgreSQL 16 db.t3.micro, 20 GB gp3 cifrado, contraseña gestionada por RDS en Secrets Manager, `rds.force_ssl=1`. |
| `s3.tf` | Bucket privado de logos: SSE, bloqueo de acceso público, versionado. |
| `compute.tf` | Plantilla Amazon Linux 2023 (IMDSv2, EBS cifrado), ASG 2/2/4 con política de CPU al 60 % e instance refresh. |
| `user_data.sh.tftpl` | Arranque del nodo: Docker, identidad por IMDSv2, secretos, `docker run` con logs a CloudWatch. |
| `alb.tf` | ALB, target group :8000 con health check `/api/v1/health` cada 10 s, regla del encabezado secreto. |
| `cdn.tf` | CloudFront (HTTPS, caché solo en `/media/*` y `/panel/static/*`) y WAF opcional. |
| `observability.tf` | Log group `/gymvisual/api` (7 días), 5 alarmas a SNS, dashboard. |
| `finops.tf` | AWS Budget de 15 USD/mes por etiqueta `Project` con avisos al 50 % y 100 % (si hay `alert_email`). |
| `outputs.tf` | URL de CloudFront, DNS del ALB, endpoint de RDS, ECR, bucket, ASG, instancias, logs, dashboard. |

## Requisitos

- Terraform ≥ 1.6, AWS CLI v2 con credenciales de la cuenta (`aws sts get-caller-identity`), Docker
  en marcha. En Windows, todo desde **Git Bash**.
- Opcional: `terraform.tfvars` copiado de `terraform.tfvars.example` con `alert_email` (o
  `export TF_VAR_alert_email=...`). El correo no se guarda en el repositorio.

## Desplegar

```bash
bash infra/deploy.sh          # pide confirmar cada apply; AUTO_APPROVE=1 para no preguntar
bash infra/seed.sh            # opcional: datos de ejemplo (contraseña demo1234) por SSM
bash infra/evidencias.sh      # guarda las evidencias en infra/evidencias/*.txt
```

`deploy.sh` hace: `init` → `apply -target` del ECR → `docker build` y `push` → `apply` completo →
espera 2 nodos sanos → imprime la URL. La primera vez tarda unos 15 minutos (RDS y CloudFront son
lo más lento).

Comprobar:

```bash
URL=$(terraform -chdir=infra/terraform output -raw cloudfront_url)
for i in $(seq 10); do curl -s $URL/api/v1/health; echo; done   # alterna us-east-1a / us-east-1b
curl -s -m 10 -o /dev/null -w '%{http_code}\n' http://$(terraform -chdir=infra/terraform output -raw alb_dns)/   # sin respuesta: el SG solo deja entrar a CloudFront
```

Entrar a una instancia sin SSH: `aws ssm start-session --target <instance-id>` (requiere el plugin
de Session Manager). El arranque queda en `/var/log/gymvisual-user-data.log`.

Una imagen nueva: `IMAGE_TAG=v2 bash infra/deploy.sh`; la plantilla cambia y el *instance refresh*
reemplaza los nodos de uno en uno (mínimo 50 % sano).

## Destruir

```bash
terraform -chdir=infra/terraform destroy -var image_tag=x
aws resourcegroupstaggingapi get-resources --tag-filters Key=Project,Values=gymvisual   # debe salir vacío
```

ECR (`force_delete`), S3 (`force_destroy`), RDS (`skip_final_snapshot`) y el secreto
(`recovery_window_in_days = 0`) se borran sin pasos manuales. El secreto de RDS lo borra RDS.

## Costo estimado (us-east-1, con WAF apagado)

| Recurso | USD/hora |
|---|---|
| NAT Gateway | 0,045 |
| ALB (hora + ~1 LCU) | 0,0225 + ~0,008 |
| 2 × EC2 t3.micro | 0,0208 |
| RDS db.t3.micro (Single-AZ) | 0,018 |
| 3 IPv4 públicas (ALB en 2 zonas + NAT) | 0,015 |
| EBS 2 × 16 GB gp3 + RDS 20 GB gp3 | ~0,007 |
| Secrets Manager (2), alarmas (5), dashboard, logs, CloudFront y S3 (capa gratuita/uso mínimo) | ~0,003 |
| **Total aproximado** | **~0,14 USD/h ≈ 3,3 USD/día** |

Con `db_multi_az = true` la base cuesta el doble; con `enable_waf = true` se suman unos 7 USD/mes
(ACL + 2 reglas) más 0,60 USD por millón de peticiones. Más tráfico por el NAT cuesta 0,045 USD/GB.

## Decisiones

- **Nombres de los grupos de seguridad:** AWS no permite nombres que empiecen por `sg-`; se llaman
  `gymvisual-sg-alb`, etc., y la etiqueta `Name` es `sg-alb`, `sg-api`, `sg-rds` (lo que muestra la consola).
- **Solo puerto 80 en sg-alb:** la lista de prefijos de CloudFront pesa ~55 reglas de las 60 por
  grupo; abrir también 443 superaría la cuota. CloudFront → ALB va por HTTP dentro de AWS; el
  usuario siempre usa HTTPS (CloudFront redirige).
- **Política de origen `AllViewerAndCloudFrontHeaders`:** reenvía el Host de CloudFront y
  `CloudFront-Forwarded-Proto`; la API los usa para que las URL absolutas (CSS del panel,
  redirecciones) salgan con `https://xxxx.cloudfront.net` y no con el DNS del ALB.
- **Migraciones:** cada contenedor corre `alembic upgrade head` al arrancar; un `pg_advisory_lock`
  hace que solo uno migre a la vez y los demás esperen.
- **Logos en S3:** `GV_S3_BUCKET` activa el modo S3 de la API; la URL `/media/logos/...` no cambia
  y CloudFront la guarda en caché (el nombre lleva un hash del contenido).
- **TLS con RDS:** `GV_DATABASE_SSL=require` (asyncpg cifra; no verifica el certificado de la CA de RDS).
- **IMDSv2 con salto 2:** el contenedor también llega al servicio de metadatos para que boto3 use
  el rol de la instancia.
- **Un solo NAT:** ahorro para la demo; si cae la zona a, los nodos de b siguen atendiendo pero no
  podrían descargar una imagen nueva.
