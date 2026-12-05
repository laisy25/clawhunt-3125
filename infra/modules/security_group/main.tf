# 安全组：仅放行内网与堡垒机
#
# 本单（S2-INFRA-001）只交付空壳：变量契约、输出契约与 README 模板，
# 不声明任何 alicloud 资源，避免 plan 阶段误创建真实资源。
# 资源实现由后续工单承接，实现时把下面注释掉的示例替换成正式代码。

locals {
  module_name = "security_group"

  effective_tags = merge(var.tags, {
    managed_by = "terraform"
    module     = "security_group"
  })
}

# 资源实现示例（当前注释，勿直接启用）：
# resource "alicloud_example" "this" {
#   name = "${var.name_prefix}-security_group"
#   tags = local.effective_tags
# }
