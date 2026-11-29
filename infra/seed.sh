#!/usr/bin/env bash
# Carga los datos de ejemplo (python -m app.seed) dentro del contenedor de una instancia del ASG,
# por SSM (sin SSH). El seed se niega a correr en producción, así que solo a este comando se le
# pasa GV_ENVIRONMENT=development; el contenedor sigue en producción.
# Crea cuentas con la contraseña conocida demo1234: solo para la demostración.
set -euo pipefail
export MSYS_NO_PATHCONV=1

cd "$(dirname "$0")"
TF=(terraform -chdir=terraform)
REGION="$("${TF[@]}" output -raw region)"
ASG="$("${TF[@]}" output -raw asg_name)"

INSTANCE="$(aws autoscaling describe-auto-scaling-groups --region "$REGION" --auto-scaling-group-names "$ASG" \
  --query "AutoScalingGroups[0].Instances[?LifecycleState=='InService'] | [0].InstanceId" --output text)"
if [[ -z "$INSTANCE" || "$INSTANCE" == "None" ]]; then
  echo "No hay instancias en servicio en $ASG" >&2
  exit 1
fi
echo "== Seed en $INSTANCE"

COMMAND_ID="$(aws ssm send-command --region "$REGION" --instance-ids "$INSTANCE" \
  --document-name AWS-RunShellScript --comment "GYMVISUAL seed" \
  --parameters 'commands=["docker exec -e GV_ENVIRONMENT=development gymvisual-api python -m app.seed"]' \
  --query Command.CommandId --output text)"

aws ssm wait command-executed --region "$REGION" --command-id "$COMMAND_ID" --instance-id "$INSTANCE" || true
aws ssm get-command-invocation --region "$REGION" --command-id "$COMMAND_ID" --instance-id "$INSTANCE" \
  --query '{Estado: Status, Salida: StandardOutputContent, Errores: StandardErrorContent}' --output json
