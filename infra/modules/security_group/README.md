# module `security_group`

安全组：仅放行内网与堡垒机

> 状态：**空壳**（S2-INFRA-001 交付）。本模块只有变量/输出契约与实现说明，
> 不声明任何资源；`terraform plan` 对本模块不产生任何变更。

## 变量

| 变量 | 类型 | 默认值 | 说明 |
|---|---|---|---|
| ingress_cidrs | list(string) | ["10.20.0.0/16"] | 允许入站的网段，默认只放行 VPC 内网 |
| ingress_ports | list(number) | [5432, 6379, 22] | 需要放行的端口 |

## 输出

| 输出 | 说明 |
|---|---|
| security_group_id | 安全组 ID |
| ingress_rule_count | 已创建规则数 |

## 对接点

- 上游调用方：`envs/<env>/main.tf` 以 `name_prefix = "<project_prefix>-<env>"`、`tags = var.tags` 调用本模块。
- 下游消费方：postgres / redis / compute / bastion 挂载同一个安全组
- 与其它工单的接口：本模块输出为 `null` 占位，实现后按上表填充；调用方按输出名对接，不需要改调用代码。
- 凭证：只从环境变量 `ALICLOUD_ACCESS_KEY` / `ALICLOUD_SECRET_KEY` 或 RAM 角色读取，模块内不出现任何密钥。

## 待实现清单

- [ ] alicloud_security_group + alicloud_security_group_rule（按 ingress_ports 生成）
- [ ] 禁止 0.0.0.0/0 入站：规则里对 source_cidr_ip 做校验

## 实现完成后需要补的校验

1. `terraform fmt -check` 与 `terraform validate` 保持通过。
2. 新增资源必须打 `local.effective_tags`，保证 env / owner_team / cost_center 三键齐全。
3. 涉及公网暴露的资源（EIP、SLB）在 PR 里单独说明，并附安全组规则截图。
