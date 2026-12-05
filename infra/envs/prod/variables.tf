variable "region" {
  description = "阿里云地域，例如 cn-shenzhen"
  type        = string
  default     = "cn-shenzhen"

  validation {
    condition     = can(regex("^[a-z]{2}-[a-z]+(-[a-z0-9]+)*$", var.region))
    error_message = "region 必须形如 cn-shenzhen / cn-hangzhou / ap-southeast-1。"
  }
}

variable "project_prefix" {
  description = "项目前缀，资源名统一为 <project_prefix>-<env>-<role>"
  type        = string
  default     = "member-space"

  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{2,15}$", var.project_prefix))
    error_message = "project_prefix 必须是 3-16 位小写字母/数字/短横线，且以字母开头。"
  }
}

variable "env" {
  description = "环境标识"
  type        = string
  default     = "prod"

  validation {
    condition     = contains(["dev", "test", "prod"], var.env)
    error_message = "env 只能是 dev、test、prod 三者之一。"
  }
}

variable "state_bucket" {
  description = "远程状态桶名，由 bootstrap 创建"
  type        = string
  default     = "member-space-tfstate-prod"

  validation {
    condition     = can(regex("^[a-z0-9][a-z0-9-]{1,61}[a-z0-9]$", var.state_bucket))
    error_message = "state_bucket 必须是 3-63 位小写字母/数字/短横线。"
  }
}

variable "lock_table" {
  description = "表格存储（OTS）状态锁表名，由 bootstrap 创建"
  type        = string
  default     = "tfstate_lock"

  validation {
    condition     = can(regex("^[a-z][a-z0-9_]{2,15}$", var.lock_table))
    error_message = "lock_table 必须是 3-16 位小写字母/数字/下划线，且以字母开头。"
  }
}

variable "tags" {
  description = "统一标签，必须包含 env、owner_team、cost_center 三个键"
  type        = map(string)
  default = {
    env         = "prod"
    owner_team  = "platform-infra"
    cost_center = "cc-infra-001"
  }

  validation {
    condition = alltrue([
      for key in ["env", "owner_team", "cost_center"] : contains(keys(var.tags), key)
    ])
    error_message = "tags 必须包含 env、owner_team、cost_center 三个键。"
  }

  validation {
    condition     = try(var.tags["env"], "") == var.env
    error_message = "tags.env 必须与 var.env 一致，避免标签与环境错配。"
  }
}
