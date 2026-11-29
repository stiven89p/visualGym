#!/usr/bin/env bash
# Recoge las evidencias del despliegue en infra/evidencias/*.txt (se versionan para el informe).
# Ejecutar con la infraestructura en marcha, después de deploy.sh (y de seed.sh si se quiere).
set -uo pipefail # sin -e: si una consulta falla se anota y se sigue con las demás
export MSYS_NO_PATHCONV=1

cd "$(dirname "$0")"
TF=(terraform -chdir=terraform)
OUT=evidencias
mkdir -p "$OUT"

REGION="$("${TF[@]}" output -raw region)"
URL="$("${TF[@]}" output -raw cloudfront_url)"
ASG="$("${TF[@]}" output -raw asg_name)"
TG="$("${TF[@]}" output -raw target_group_arn)"
LOG_GROUP="$("${TF[@]}" output -raw log_group)"
VPC_ID="$(aws ec2 describe-vpcs --region "$REGION" --filters Name=tag:Project,Values=gymvisual \
  --query 'Vpcs[0].VpcId' --output text)"
AWS=(aws --region "$REGION")

run() { # run <archivo> <comando...>: guarda el comando y su salida
  local file="$OUT/$1"
  shift
  {
    echo "# $(date -u +%Y-%m-%dT%H:%M:%SZ)"
    echo "\$ $*"
    echo
    "$@" 2>&1 || echo "(el comando terminó con error $?)"
  } >"$file"
  echo "  $file"
}

echo "== Evidencias en infra/$OUT/"

run 01-terraform-output.txt "${TF[@]}" output

run 02-security-groups.txt "${AWS[@]}" ec2 describe-security-groups \
  --filters "Name=vpc-id,Values=$VPC_ID" "Name=tag:Name,Values=sg-alb,sg-api,sg-rds" \
  --query 'SecurityGroups[].{Nombre:Tags[?Key==`Name`]|[0].Value,Id:GroupId,NombreAWS:GroupName,Descripcion:Description}' \
  --output table

run 03-security-groups-detalle.txt "${AWS[@]}" ec2 describe-security-group-rules \
  --filters "Name=group-id,Values=$("${AWS[@]}" ec2 describe-security-groups --filters "Name=vpc-id,Values=$VPC_ID" "Name=tag:Name,Values=sg-alb,sg-api,sg-rds" --query 'join(`,`,SecurityGroups[].GroupId)' --output text)" \
  --query 'SecurityGroupRules[].{Grupo:GroupId,Salida:IsEgress,Protocolo:IpProtocol,Desde:FromPort,Hasta:ToPort,CIDR:CidrIpv4,Prefijos:PrefixListId,GrupoRef:ReferencedGroupInfo.GroupId,Descripcion:Description}' \
  --output table

run 04-subredes.txt "${AWS[@]}" ec2 describe-subnets --filters "Name=vpc-id,Values=$VPC_ID" \
  --query 'sort_by(Subnets,&CidrBlock)[].{Nombre:Tags[?Key==`Name`]|[0].Value,CIDR:CidrBlock,Zona:AvailabilityZone,Id:SubnetId}' \
  --output table

run 05-instancias.txt "${AWS[@]}" ec2 describe-instances \
  --filters "Name=tag:aws:autoscaling:groupName,Values=$ASG" "Name=instance-state-name,Values=running" \
  --query 'Reservations[].Instances[].{Id:InstanceId,Zona:Placement.AvailabilityZone,Subred:SubnetId,IP:PrivateIpAddress,Tipo:InstanceType,Estado:State.Name,IMDSv2:MetadataOptions.HttpTokens}' \
  --output table

run 06-rds.txt "${AWS[@]}" rds describe-db-instances --db-instance-identifier gymvisual-db \
  --query 'DBInstances[].{Id:DBInstanceIdentifier,Motor:Engine,Version:EngineVersion,Clase:DBInstanceClass,Zona:AvailabilityZone,MultiAZ:MultiAZ,Cifrado:StorageEncrypted,Publica:PubliclyAccessible,Endpoint:Endpoint.Address,Subredes:DBSubnetGroup.Subnets[].SubnetIdentifier|join(`,`,@)}' \
  --output table

run 07-target-health.txt "${AWS[@]}" elbv2 describe-target-health --target-group-arn "$TG" \
  --query 'TargetHealthDescriptions[].{Instancia:Target.Id,Puerto:Target.Port,Zona:AvailabilityZone,Estado:TargetHealth.State}' \
  --output table

health_loop() {
  for i in $(seq 1 20); do
    printf '%2d  ' "$i"
    curl -s --max-time 10 "$URL/api/v1/health"
    echo
  done
  echo
  echo "Acceso directo al ALB (debe ser 403, solo se entra por CloudFront):"
  curl -s -o /dev/null -w '%{http_code}\n' --max-time 10 "http://$("${TF[@]}" output -raw alb_dns)/api/v1/health"
}
run 08-health-20-peticiones.txt health_loop

run 09-cloudwatch-logs.txt "${AWS[@]}" logs tail "$LOG_GROUP" --since 1h --format short

run 10-alarmas.txt "${AWS[@]}" cloudwatch describe-alarms --alarm-name-prefix gymvisual \
  --query 'MetricAlarms[].{Alarma:AlarmName,Estado:StateValue,Metrica:MetricName,Umbral:Threshold}' \
  --output table

START="$(date -u -d '7 days ago' +%Y-%m-%d 2>/dev/null || date -u -v-7d +%Y-%m-%d)"
END="$(date -u -d tomorrow +%Y-%m-%d 2>/dev/null || date -u -v+1d +%Y-%m-%d)"
run 11-costos-por-etiqueta.txt aws ce get-cost-and-usage --region us-east-1 \
  --time-period "Start=$START,End=$END" --granularity DAILY --metrics UnblendedCost \
  --group-by Type=TAG,Key=Project --output table

run 12-costos-por-servicio.txt aws ce get-cost-and-usage --region us-east-1 \
  --time-period "Start=$START,End=$END" --granularity MONTHLY --metrics UnblendedCost \
  --group-by Type=DIMENSION,Key=SERVICE --output table

echo "Listo."
