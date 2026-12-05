variable "name_prefix" {
  description = "资源名前缀，形如 member-space-dev"
  type        = string

  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{2,40}$", var.name_prefix))
    error_message = "name_prefix 只能包含小写字母、数字与短横线，且以字母开头。"
  }
}

variable "tags" {
  description = "统一标签，必须包含 env / owner_team / cost_center"
  type        = map(string)

  validation {
    condition = alltrue([
      for key in ["env", "owner_team", "cost_center"] : contains(keys(var.tags), key)
    ])
    error_message = "tags 必须包含 env、owner_team、cost_center 三个键。"
  }
}

variable "pg_version" {
  description = "数据库大版本，必须为 16"
  type        = string
  default     = "16"
}

variable "instance_class" {
  description = "实例规格"
  type        = string
  default     = "pg.n2.2c.2m"
}

variable "db_name" {
  description = "初始库名"
  type        = string
  default     = "member_space"
}

variable "storage_gb" {
  description = "存储容量（GB）"
  type        = number
  default     = 100
}
