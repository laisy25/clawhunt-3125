output "name_prefix" {
  description = "透传的资源名前缀"
  value       = var.name_prefix
}

output "module_name" {
  description = "模块名，便于在 plan 输出中定位"
  value       = local.module_name
}

output "tags" {
  description = "合并后的标签集合"
  value       = local.effective_tags
}

output "instance_id" {
  description = "Redis 实例 ID（本单为空壳，实现后填充）"
  value       = null
}

output "connection_domain" {
  description = "内网连接地址（本单为空壳，实现后填充）"
  value       = null
}
