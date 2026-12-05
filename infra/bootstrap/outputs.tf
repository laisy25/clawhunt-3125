output "state_buckets" {
  description = "环境 => 状态桶名"
  value       = { for env, b in alicloud_oss_bucket.tfstate : env => b.bucket }
}

output "lock_instance" {
  description = "OTS 实例名"
  value       = alicloud_ots_instance.tflock.name
}

output "lock_table" {
  description = "OTS 锁表名"
  value       = alicloud_ots_table.tflock.table_name
}

output "tablestore_endpoint" {
  description = "填进 envs/*/backend.tf 的 tablestore_endpoint"
  value       = "https://${alicloud_ots_instance.tflock.name}.${var.region}.ots.aliyuncs.com"
}
