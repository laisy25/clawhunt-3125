# 一次性创建远程状态资源。只在客户账号里跑一次，产物是三个状态桶 + 一个锁表。
#
# 生命周期保护：桶与锁表都设置 prevent_destroy，
# 误执行 terraform destroy 时会被拦下（这是本单「回滚/防误删」要求的一半）。
provider "alicloud" {
  region = var.region
}

locals {
  bucket_tags = merge(var.tags, {
    managed_by = "terraform"
    purpose    = "terraform-state"
  })
}

resource "alicloud_oss_bucket" "tfstate" {
  for_each = var.state_buckets

  bucket = each.value

  versioning {
    status = "Enabled"
  }

  server_side_encryption_rule {
    sse_algorithm = "AES256"
  }

  tags = merge(local.bucket_tags, {
    env = each.key
  })

  lifecycle {
    prevent_destroy = true
  }
}

# 桶 ACL 单独用 alicloud_oss_bucket_acl 管理：provider 1.220.0 起
# alicloud_oss_bucket 的 acl 字段已废弃。
resource "alicloud_oss_bucket_acl" "tfstate" {
  for_each = alicloud_oss_bucket.tfstate

  bucket = each.value.bucket
  acl    = "private"

  lifecycle {
    prevent_destroy = true
  }
}

resource "alicloud_ots_instance" "tflock" {
  name        = var.lock_instance
  description = "Terraform state lock (member-space platform)"
  accessed_by = "Any"

  tags = merge(local.bucket_tags, {
    purpose = "terraform-state-lock"
  })

  lifecycle {
    prevent_destroy = true
  }
}

resource "alicloud_ots_table" "tflock" {
  instance_name = alicloud_ots_instance.tflock.name
  table_name    = var.lock_table

  # -1 表示永不过期：锁记录由 Terraform 自己写入与删除
  time_to_live = -1
  max_version  = 1

  # OTS 主键类型只接受 Integer / String / Binary（区分大小写）
  primary_key {
    name = "LockID"
    type = "String"
  }

  lifecycle {
    prevent_destroy = true
  }
}
