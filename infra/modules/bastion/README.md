# module `bastion`

堡垒机：唯一运维入口

> 状态：**空壳**（S2-INFRA-001 交付）。本模块只有变量/输出契约与实现说明，
> 不声明任何资源；`terraform plan` 对本模块不产生任何变更。

## 变量

| 变量 | 类型 | 默认值 | 说明 |
|---|---|---|---|
| instance_type | string | "ecs.e-c1m1.large" | 堡垒机实例规格 |
| allowed_cidrs | list(string) | ["10.20.0.0/16"] | 允许登录堡垒机的网段 |

## 输出

| 输出 | 说明 |
|---|---|
| instance_id | 堡垒机 ECS 实例 ID |
| private_ip | 内网 IP |

## 对接点

- 上游调用方：`envs/<env>/main.tf` 以 `name_prefix = "<project_prefix>-<env>"`、`tags = var.tags` 调用本模块。
- 下游消费方：运维与 DBA 通过堡垒机跳转数据库，数据库不暴露公网
- 与其它工单的接口：本模块输出为 `null` 占位，实现后按上表填充；调用方按输出名对接，不需要改调用代码。
- 凭证：只从环境变量 `ALICLOUD_ACCESS_KEY` / `ALICLOUD_SECRET_KEY` 或 RAM 角色读取，模块内不出现任何密钥。

## 待实现清单

- [ ] alicloud_instance（无公网 IP，仅内网）
- [ ] alicloud_eip_address 可选：按需绑定，默认不绑定
- [ ] 会话审计与命令审计由运维工单配置

## 实现完成后需要补的校验

1. `terraform fmt -check` 与 `terraform validate` 保持通过。
2. 新增资源必须打 `local.effective_tags`，保证 env / owner_team / cost_center 三键齐全。
3. 涉及公网暴露的资源（EIP、SLB）在 PR 里单独说明，并附安全组规则截图。
