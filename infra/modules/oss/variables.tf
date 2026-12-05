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

variable "bucket_suffix" {
  description = "桶名后缀，最终桶名为 <prefix>-<suffix>"
  type        = string
  default     = "assets"
}

variable "versioning_enabled" {
  description = "是否开启版本控制"
  type        = bool
  default     = true
}

variable "retention_days" {
  description = "生命周期保留天数"
  type        = number
  default     = 365
}
