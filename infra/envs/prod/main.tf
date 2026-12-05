# prod 环境根模块：只做模块拼装，不直接声明资源。
#
# 凭证来源（三选一，均不落仓库）：
#   1) 环境变量 ALICLOUD_ACCESS_KEY / ALICLOUD_SECRET_KEY
#   2) 环境变量 ALICLOUD_SECURITY_TOKEN + 上面的临时凭证
#   3) ECS RAM 角色：ALICLOUD_ECS_ROLE_NAME（免密钥）
provider "alicloud" {
  region = var.region
}

locals {
  # 所有资源名统一前缀：<project_prefix>-<env>，便于按环境做成本归集
  name_prefix = "${var.project_prefix}-${var.env}"
}

module "network" {
  source      = "../../modules/network"
  name_prefix = local.name_prefix
  tags        = var.tags
}

module "security_group" {
  source      = "../../modules/security_group"
  name_prefix = local.name_prefix
  tags        = var.tags
}

module "postgres" {
  source      = "../../modules/postgres"
  name_prefix = local.name_prefix
  tags        = var.tags
}

module "redis" {
  source      = "../../modules/redis"
  name_prefix = local.name_prefix
  tags        = var.tags
}

module "oss" {
  source      = "../../modules/oss"
  name_prefix = local.name_prefix
  tags        = var.tags
}

module "kms" {
  source      = "../../modules/kms"
  name_prefix = local.name_prefix
  tags        = var.tags
}

module "bastion" {
  source      = "../../modules/bastion"
  name_prefix = local.name_prefix
  tags        = var.tags
}

module "compute" {
  source      = "../../modules/compute"
  name_prefix = local.name_prefix
  tags        = var.tags
}
