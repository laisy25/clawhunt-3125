# module `compute`

应用计算：ECS 与负载均衡

> 状态：**空壳**（S2-INFRA-001 交付）。本模块只有变量/输出契约与实现说明，
> 不声明任何资源；`terraform plan` 对本模块不产生任何变更。

## 变量

| 变量 | 类型 | 默认值 | 说明 |
|---|---|---|---|
| instance_type | string | "ecs.e-c1m2.large" | 应用实例规格 |
| instance_count | number | 2 | 应用实例数量，至少 2 台避免单点 |
| vswitch_cidrs | list(string) | ["10.20.20.0/24", "10.20.21.0/24"] | 应用子网网段 |

## 输出

| 输出 | 说明 |
|---|---|
| instance_ids | ECS 实例 ID 列表 |
| slb_id | 负载均衡实例 ID |

## 对接点

- 上游调用方：`envs/<env>/main.tf` 以 `name_prefix = "<project_prefix>-<env>"`、`tags = var.tags` 调用本模块。
- 下游消费方：CI/CD 工单把 FastAPI 镜像发布到这些实例
- 与其它工单的接口：本模块输出为 `null` 占位，实现后按上表填充；调用方按输出名对接，不需要改调用代码。
- 凭证：只从环境变量 `ALICLOUD_ACCESS_KEY` / `ALICLOUD_SECRET_KEY` 或 RAM 角色读取，模块内不出现任何密钥。

## 待实现清单

- [ ] alicloud_instance + alicloud_slb_load_balancer + alicloud_slb_backend_server
- [ ] 云助手安装 Docker，镜像与启动参数由 CI/CD 工单注入

## 实现完成后需要补的校验

1. `terraform fmt -check` 与 `terraform validate` 保持通过。
2. 新增资源必须打 `local.effective_tags`，保证 env / owner_team / cost_center 三键齐全。
3. 涉及公网暴露的资源（EIP、SLB）在 PR 里单独说明，并附安全组规则截图。
