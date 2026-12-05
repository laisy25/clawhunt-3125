# module `oss`

对象存储：附件与导出文件

> 状态：**空壳**（S2-INFRA-001 交付）。本模块只有变量/输出契约与实现说明，
> 不声明任何资源；`terraform plan` 对本模块不产生任何变更。

## 变量

| 变量 | 类型 | 默认值 | 说明 |
|---|---|---|---|
| bucket_suffix | string | "assets" | 桶名后缀，最终桶名为 <prefix>-<suffix> |
| versioning_enabled | bool | true | 是否开启版本控制 |
| retention_days | number | 365 | 生命周期保留天数 |

## 输出

| 输出 | 说明 |
|---|---|
| bucket | 桶名 |
| internal_endpoint | 内网访问域名 |

## 对接点

- 上游调用方：`envs/<env>/main.tf` 以 `name_prefix = "<project_prefix>-<env>"`、`tags = var.tags` 调用本模块。
- 下游消费方：知识库与会员附件工单通过 bucket / internal_endpoint 读写
- 与其它工单的接口：本模块输出为 `null` 占位，实现后按上表填充；调用方按输出名对接，不需要改调用代码。
- 凭证：只从环境变量 `ALICLOUD_ACCESS_KEY` / `ALICLOUD_SECRET_KEY` 或 RAM 角色读取，模块内不出现任何密钥。

## 待实现清单

- [ ] alicloud_oss_bucket（acl=private，开启 versioning 与 SSE）
- [ ] alicloud_oss_bucket_lifecycle_rule（按 retention_days 转低频/删除）

## 实现完成后需要补的校验

1. `terraform fmt -check` 与 `terraform validate` 保持通过。
2. 新增资源必须打 `local.effective_tags`，保证 env / owner_team / cost_center 三键齐全。
3. 涉及公网暴露的资源（EIP、SLB）在 PR 里单独说明，并附安全组规则截图。
