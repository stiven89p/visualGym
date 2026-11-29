# Versiones y proveedor. El estado queda local (terraform.tfstate, ignorado por git): es una demo
# que se crea, se documenta y se destruye.

terraform {
  required_version = ">= 1.6"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
    random = {
      source  = "hashicorp/random"
      version = "~> 3.6"
    }
  }
}

provider "aws" {
  region = var.region

  # FinOps: todo lo que crea Terraform lleva estas etiquetas (el Budget filtra por Project).
  default_tags {
    tags = local.tags
  }
}

locals {
  name = var.project
  tags = {
    Project   = var.project
    Env       = var.env
    ManagedBy = "terraform"
  }
}

data "aws_caller_identity" "current" {}
