# Cómo desplegar GYMVISUAL en tu cuenta de AWS

Guía para levantar la demo en vivo en **tu propia cuenta** (por ejemplo, para la sustentación) y
borrarla al terminar. Tarda unos 20 minutos.

> **Cuesta unos 0,13 US$ por hora** mientras esté encendido (unos 3,20 US$ al día), lo paga tu
> cuenta o tus créditos. **Bórralo al terminar** (paso 6). Si tu cuenta es del plan gratuito y se
> acaban los créditos, AWS la cierra.

## 1. Instalar (una sola vez)

| Programa | Para qué | Dónde |
|---|---|---|
| Git para Windows | Bajar el proyecto; trae **Git Bash**, donde se corre todo | https://git-scm.com/download/win |
| AWS CLI v2 (versión reciente) | Hablar con tu cuenta de AWS | https://aws.amazon.com/cli/ |
| Terraform 1.6 o más nuevo | Crear la infraestructura | https://developer.hashicorp.com/terraform/install |
| Docker Desktop | Construir la imagen del servidor | https://www.docker.com/products/docker-desktop/ |

Comprobar en Git Bash que todo responde:

```bash
git --version
aws --version
terraform -version
docker version
```

**Docker Desktop tiene que estar abierto** durante el despliegue.

## 2. Bajar el proyecto

```bash
git clone https://github.com/stiven89p/visualGym.git
cd visualGym
```

Se necesita el repositorio completo, no solo la carpeta `infra/`: el despliegue construye el
servidor a partir de `backend/`.

## 3. Entrar a tu cuenta de AWS

```bash
aws login --profile gymvisual
```

Se abre el navegador: entra con tu cuenta de AWS y, si pregunta la región, elige **us-east-1**.
Luego, **en cada ventana nueva de Git Bash**:

```bash
export AWS_PROFILE=gymvisual
aws sts get-caller-identity
```

**Revisa que el número de `Account` sea el de tu cuenta** (arriba a la derecha en la consola de
AWS). Si sale otro número, estás en otra cuenta y ahí se cobraría.

Si `aws login` no existe, actualiza la AWS CLI o usa `aws configure --profile gymvisual` con una
llave de acceso de un usuario IAM.

## 4. Desplegar

Cambia el correo por el tuyo (te llegan las alarmas y el aviso del presupuesto de 15 US$):

```bash
AUTO_APPROVE=1 TF_VAR_alert_email=tu_correo@ejemplo.com bash infra/deploy.sh
```

**Todo desde la carpeta `visualGym` y en Git Bash.** En PowerShell, el formato `VARIABLE=valor
comando` no funciona (`El término 'AUTO_APPROVE=1' no se reconoce...`). Si prefieres PowerShell:

```powershell
cd <ruta>\visualGym
$env:AWS_PROFILE = "gymvisual"; $env:AUTO_APPROVE = "1"; $env:TF_VAR_alert_email = "tu_correo@ejemplo.com"
& "C:\Program Files\Git\bin\bash.exe" infra/deploy.sh
```

Usa la ruta completa de Git Bash: `bash` a secas puede abrir el de WSL, que no ve tus credenciales.

Al terminar imprime algo así:

```
Listo: https://d1a2b3c4xyz.cloudfront.net
  Salud:  https://d1a2b3c4xyz.cloudfront.net/api/v1/health
  Panel:  https://d1a2b3c4xyz.cloudfront.net/panel/
```

**Guarda esa dirección.** Después carga los usuarios de ejemplo:

```bash
bash infra/seed.sh
```

Te llega un correo de AWS Notifications: ábrelo y dale **Confirm subscription**, o no recibirás las
alarmas.

## 5. Comprobar que funciona

```bash
URL=$(terraform -chdir=infra/terraform output -raw cloudfront_url)
for i in $(seq 10); do curl -s $URL/api/v1/health; echo; done
```

Cada línea dice qué nodo respondió. Deben salir **las dos zonas**, `us-east-1a` y `us-east-1b`, con
`"database":"ok"`.

**Panel web** (se abre también desde el celular): `https://<tu-dirección>/panel/`

| Usuario | Contraseña | Rol |
|---|---|---|
| `admin.demo@example.com` | `demo1234` | Administrador |
| `socio.demo@example.com` | `demo1234` | Socio (para la app) |

**Prueba completa opcional** (inicio de sesión, sincronización y logo en S3; requiere Python 3):

```bash
python -I infra/prueba_funcional.py $URL
```

**App Android opcional:** la dirección cambia en cada despliegue, así que la APK se compila de nuevo
con la tuya (requiere Android Studio y la llave de firma del proyecto):

```bash
cd android
./gradlew assembleRelease -PapiBaseUrl=$URL/api/v1/
```

## 6. Borrar todo (no te lo saltes)

Desde la carpeta `visualGym`:

```bash
export AWS_PROFILE=gymvisual
terraform -chdir=infra/terraform destroy -auto-approve -var image_tag=x
```

Tarda unos 10 minutos y debe terminar con `Destroy complete! Resources: 68 destroyed.` Para revisar
que no quedó nada (todo debe dar `0`):

```bash
aws ec2 describe-instances --filters Name=instance-state-name,Values=running --query 'length(Reservations)'
aws ec2 describe-nat-gateways --filter Name=state,Values=available --query 'length(NatGateways)'
aws rds describe-db-instances --query 'length(DBInstances)'
```

**No borres la carpeta `infra/terraform/` antes del destroy.** Ahí queda el archivo
`terraform.tfstate`, con el que Terraform sabe qué borrar. Sin él toca borrar todo a mano en la
consola.

## Problemas conocidos

| Mensaje | Qué hacer |
|---|---|
| `Access denied ... AWSServiceRoleForAutoScaling` (cuenta nueva) | Esperar un minuto y volver a correr `deploy.sh`. Ya no debería pasar, el script crea el rol antes. |
| `timeout while waiting for plugin to start` | `export TF_PLUGIN_TIMEOUT=5m` y repetir. |
| `Cannot connect to the Docker daemon` | Abrir Docker Desktop y esperar a que diga *Running*. |
| `ExpiredToken` o `credentials` | La sesión de `aws login` venció: repetir el paso 3. |
| `No hay 2 nodos sanos tras 15 minutos` | Ver el error con `aws logs tail /gymvisual/api --since 30m`. |
| La URL responde `502` o `504` al principio | CloudFront tarda unos minutos más en estar listo; esperar 5 minutos. |

Detalle técnico de cada archivo de Terraform: [terraform/README.md](terraform/README.md).
