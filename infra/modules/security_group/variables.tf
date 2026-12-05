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

variable "ingress_cidrs" {
  description = "允许入站的网段，默认只放行 VPC 内网"
  type        = list(string)
  default     = ["10.20.0.0/16"]
}

variable "ingress_ports" {
  description = "需要放行的端口"
  type        = list(number)
  default     = [5432, 6379, 22]
}
