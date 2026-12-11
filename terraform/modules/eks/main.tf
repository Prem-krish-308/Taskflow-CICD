variable "name" { type = string }
variable "vpc_id" { type = string }
variable "subnets" { type = list(string) }
variable "kubernetes_version" { type = string }
variable "admin_cidrs" { type = list(string) }
variable "desired" { type = number }
variable "instance_type" { type = string }
module "eks" {
  source                                   = "terraform-aws-modules/eks/aws"
  version                                  = "20.37.2"
  cluster_name                             = var.name
  cluster_version                          = var.kubernetes_version
  vpc_id                                   = var.vpc_id
  subnet_ids                               = var.subnets
  cluster_endpoint_public_access           = true
  cluster_endpoint_private_access          = true
  cluster_endpoint_public_access_cidrs     = var.admin_cidrs
  enable_cluster_creator_admin_permissions = true
  enable_irsa                              = true
  cluster_addons = {
    coredns    = {}
    kube-proxy = {}
    vpc-cni    = { before_compute = true }
  }
  eks_managed_node_groups = {
    workers = {
      instance_types = [var.instance_type]
      min_size       = 2
      max_size       = 5
      desired_size   = var.desired
      ami_type       = "AL2023_x86_64_STANDARD"
    }
  }
}
output "cluster_name" { value = module.eks.cluster_name }
output "oidc_provider_arn" { value = module.eks.oidc_provider_arn }
