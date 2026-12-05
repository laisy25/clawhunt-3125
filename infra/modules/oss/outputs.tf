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

output "bucket" {
  description = "桶名（本单为空壳，实现后填充）"
  value       = null
}

output "internal_endpoint" {
  description = "内网访问域名（本单为空壳，实现后填充）"
  value       = null
}
