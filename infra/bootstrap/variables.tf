variable "region" {
  description = "阿里云地域，与三环境一致"
  type        = string
  default     = "cn-shenzhen"

  validation {
    condition     = can(regex("^[a-z]{2}-[a-z]+(-[a-z0-9]+)*$", var.region))
    error_message = "region 必须形如 cn-shenzhen。"
  }
}

variable "state_buckets" {
  description = "环境 => 状态桶名，bootstrap 一次性创建"
  type        = map(string)
  default = {
    dev  = "member-space-tfstate-dev"
    test = "member-space-tfstate-test"
    prod = "member-space-tfstate-prod"
  }

  validation {
    condition     = length(setsubtract(["dev", "test", "prod"], keys(var.state_buckets))) == 0
    error_message = "state_buckets 必须覆盖 dev、test、prod 三个环境。"
  }

  validation {
    condition     = alltrue([for b in values(var.state_buckets) : can(regex("^[a-z0-9][a-z0-9-]{1,61}[a-z0-9]$", b))])
    error_message = "state_buckets 的每个桶名必须是 3-63 位小写字母/数字/短横线。"
  }
}

variable "lock_instance" {
  description = "表格存储（OTS）实例名，承载状态锁"
  type        = string
  default     = "mspace-tflock"

  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{2,15}$", var.lock_instance))
    error_message = "lock_instance 必须是 3-16 位小写字母/数字/短横线。"
  }
}

variable "lock_table" {
  description = "状态锁表名，与 envs/*/backend.tf 的 tablestore_table 一致"
  type        = string
  default     = "tfstate_lock"

  validation {
    condition     = can(regex("^[a-z][a-z0-9_]{2,15}$", var.lock_table))
    error_message = "lock_table 必须是 3-16 位小写字母/数字/下划线。"
  }
}

variable "tags" {
  description = "bootstrap 资源标签，必须包含 env、owner_team、cost_center"
  type        = map(string)
  default = {
    env         = "shared"
    owner_team  = "platform-infra"
    cost_center = "cc-infra-001"
  }

  validation {
    condition = alltrue([
      for key in ["env", "owner_team", "cost_center"] : contains(keys(var.tags), key)
    ])
    error_message = "tags 必须包含 env、owner_team、cost_center 三个键。"
  }
}
