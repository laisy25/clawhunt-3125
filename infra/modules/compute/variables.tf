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

variable "instance_type" {
  description = "应用实例规格"
  type        = string
  default     = "ecs.e-c1m2.large"
}

variable "instance_count" {
  description = "应用实例数量，至少 2 台避免单点"
  type        = number
  default     = 2
}

variable "vswitch_cidrs" {
  description = "应用子网网段"
  type        = list(string)
  default     = ["10.20.20.0/24", "10.20.21.0/24"]
}
