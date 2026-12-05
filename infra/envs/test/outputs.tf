output "env" {
  description = "当前环境"
  value       = var.env
}

output "name_prefix" {
  description = "资源名前缀"
  value       = local.name_prefix
}

output "state_bucket" {
  description = "远程状态桶（与 backend.tf 中一致）"
  value       = var.state_bucket
}

output "lock_table" {
  description = "状态锁表（与 backend.tf 中一致）"
  value       = var.lock_table
}

output "modules" {
  description = "本环境已拼装的模块名"
  value = [
    module.network.module_name,
    module.security_group.module_name,
    module.postgres.module_name,
    module.redis.module_name,
    module.oss.module_name,
    module.kms.module_name,
    module.bastion.module_name,
    module.compute.module_name,
  ]
}
