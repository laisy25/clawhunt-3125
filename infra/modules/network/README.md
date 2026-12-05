# module `network`

网络：VPC / vSwitch / 路由 / NAT

> 状态：**空壳**（S2-INFRA-001 交付）。本模块只有变量/输出契约与实现说明，
> 不声明任何资源；`terraform plan` 对本模块不产生任何变更。

## 变量

| 变量 | 类型 | 默认值 | 说明 |
|---|---|---|---|
| vpc_cidr | string | "10.20.0.0/16" | VPC 网段，与客户现有网络不重叠 |
| zones | list(string) | ["cn-shenzhen-a", "cn-shenzhen-b"] | 可用区列表，至少两个 |

## 输出

| 输出 | 说明 |
|---|---|
| vpc_id | VPC 实例 ID |
| vswitch_ids | 各可用区 vSwitch ID 列表 |
| cidr_block | 实际生效的 VPC 网段 |

## 对接点

- 上游调用方：`envs/<env>/main.tf` 以 `name_prefix = "<project_prefix>-<env>"`、`tags = var.tags` 调用本模块。
- 下游消费方：postgres / redis / compute / bastion 通过 vpc_id、vswitch_ids 接入
- 与其它工单的接口：本模块输出为 `null` 占位，实现后按上表填充；调用方按输出名对接，不需要改调用代码。
- 凭证：只从环境变量 `ALICLOUD_ACCESS_KEY` / `ALICLOUD_SECRET_KEY` 或 RAM 角色读取，模块内不出现任何密钥。

## 待实现清单

- [ ] alicloud_vpc + alicloud_vswitch（按 zones 逐个创建）
- [ ] alicloud_nat_gateway + alicloud_eip_address + alicloud_route_table

## 实现完成后需要补的校验

1. `terraform fmt -check` 与 `terraform validate` 保持通过。
2. 新增资源必须打 `local.effective_tags`，保证 env / owner_team / cost_center 三键齐全。
3. 涉及公网暴露的资源（EIP、SLB）在 PR 里单独说明，并附安全组规则截图。
