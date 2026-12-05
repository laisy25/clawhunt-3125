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

output "vpc_id" {
  description = "VPC 实例 ID（本单为空壳，实现后填充）"
  value       = null
}

output "vswitch_ids" {
  description = "各可用区 vSwitch ID 列表（本单为空壳，实现后填充）"
  value       = null
}

output "cidr_block" {
  description = "实际生效的 VPC 网段（本单为空壳，实现后填充）"
  value       = null
}
