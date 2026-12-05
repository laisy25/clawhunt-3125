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

variable "vpc_cidr" {
  description = "VPC 网段，与客户现有网络不重叠"
  type        = string
  default     = "10.20.0.0/16"
}

variable "zones" {
  description = "可用区列表，至少两个"
  type        = list(string)
  default     = ["cn-shenzhen-a", "cn-shenzhen-b"]
}
