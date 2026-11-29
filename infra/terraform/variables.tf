variable "region" {
  description = "Región de AWS."
  type        = string
  default     = "us-east-1"
}

variable "project" {
  description = "Nombre del proyecto; prefijo de los recursos y valor de la etiqueta Project."
  type        = string
  default     = "gymvisual"
}

variable "env" {
  description = "Entorno (etiqueta Env)."
  type        = string
  default     = "demo"
}

variable "azs" {
  description = "Las dos zonas de disponibilidad (la primera aloja RDS y el NAT)."
  type        = list(string)
  default     = ["us-east-1a", "us-east-1b"]

  validation {
    condition     = length(var.azs) == 2
    error_message = "Se esperan exactamente dos zonas."
  }
}

variable "vpc_cidr" {
  type    = string
  default = "10.0.0.0/16"
}

variable "public_subnet_cidrs" {
  description = "Subredes públicas (ALB y NAT), una por zona."
  type        = list(string)
  default     = ["10.0.1.0/24", "10.0.2.0/24"]
}

variable "app_subnet_cidrs" {
  description = "Subredes privadas de aplicación (instancias de la API), una por zona."
  type        = list(string)
  default     = ["10.0.11.0/24", "10.0.12.0/24"]
}

variable "data_subnet_cidrs" {
  description = "Subredes privadas de datos (RDS), una por zona."
  type        = list(string)
  default     = ["10.0.21.0/24", "10.0.22.0/24"]
}

variable "enable_nat" {
  description = "NAT Gateway para que las instancias lleguen a ECR, Secrets Manager y CloudWatch. Sin él (y sin endpoints de interfaz) las instancias no pueden arrancar la API."
  type        = bool
  default     = true
}

variable "image_tag" {
  description = "Etiqueta de la imagen de la API en ECR (la sube infra/deploy.sh)."
  type        = string
}

variable "instance_type" {
  type    = string
  default = "t3.micro"
}

variable "asg_min" {
  type    = number
  default = 2
}

variable "asg_desired" {
  type    = number
  default = 2
}

variable "asg_max" {
  type    = number
  default = 4
}

variable "cpu_target" {
  description = "CPU media del grupo (%) que mantiene la política de escalado."
  type        = number
  default     = 60
}

variable "db_instance_class" {
  type    = string
  default = "db.t3.micro"
}

variable "db_engine_version" {
  description = "Versión mayor de PostgreSQL (RDS elige la menor más reciente)."
  type        = string
  default     = "16"
}

variable "db_multi_az" {
  description = "RDS Multi-AZ (dobla el costo de la base). Apagado en la demo."
  type        = bool
  default     = false
}

variable "timezone" {
  type    = string
  default = "America/Bogota"
}

variable "enable_waf" {
  description = "AWS WAF delante de CloudFront (reglas comunes + límite de peticiones). Unos 7 USD/mes."
  type        = bool
  default     = false
}

variable "waf_rate_limit" {
  description = "Peticiones máximas por IP en 5 minutos antes de bloquear."
  type        = number
  default     = 1000
}

variable "alert_email" {
  description = "Correo para alarmas y presupuesto. Vacío = sin suscripción ni Budget. No se guarda en el repositorio (terraform.tfvars o TF_VAR_alert_email)."
  type        = string
  default     = ""
}

variable "budget_usd" {
  description = "Presupuesto mensual en USD para los recursos con Project=gymvisual."
  type        = number
  default     = 15
}

variable "log_retention_days" {
  type    = number
  default = 7
}
