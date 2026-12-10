terraform {
  required_version = ">= 1.10.0"
  required_providers {
    aws = { source = "hashicorp/aws", version = "~> 5.0" }
  }
  backend "s3" {}
}
provider "aws" { region = "ap-southeast-2" }
variable "kubernetes_version" { type = string }
variable "admin_cidrs" { type = list(string) }
module "network" {
  source          = "../../modules/network"
  name            = "taskflow-prod-eks"
  cidr            = "10.20.0.0/16"
  azs             = ["ap-southeast-2a", "ap-southeast-2b"]
  public_subnets  = ["10.20.1.0/24", "10.20.2.0/24"]
  private_subnets = ["10.20.10.0/24", "10.20.20.0/24"]
  single_nat      = false
}
module "eks" {
  source             = "../../modules/eks"
  name               = "taskflow-prod-eks"
  vpc_id             = module.network.vpc_id
  subnets            = module.network.private_subnets
  kubernetes_version = var.kubernetes_version
  admin_cidrs        = var.admin_cidrs
  desired            = 3
  instance_type      = "c7i-flex.large"
}
output "cluster_name" { value = module.eks.cluster_name }
output "vpc_id" { value = module.network.vpc_id }
output "oidc_provider_arn" { value = module.eks.oidc_provider_arn }
