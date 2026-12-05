# module `postgres`

PostgreSQL 16（含 pgvector）

> 状态：**空壳**（S2-INFRA-001 交付）。本模块只有变量/输出契约与实现说明，
> 不声明任何资源；`terraform plan` 对本模块不产生任何变更。

## 变量

| 变量 | 类型 | 默认值 | 说明 |
|---|---|---|---|
| pg_version | string | "16" | 数据库大版本，必须为 16 |
| instance_class | string | "pg.n2.2c.2m" | 实例规格 |
| db_name | string | "member_space" | 初始库名 |
| storage_gb | number | 100 | 存储容量（GB） |

## 输出

| 输出 | 说明 |
|---|---|
| instance_id | RDS PostgreSQL 实例 ID |
| connection_string | 内网连接串（不含口令） |
| database_name | 初始库名 |

## 对接点

- 上游调用方：`envs/<env>/main.tf` 以 `name_prefix = "<project_prefix>-<env>"`、`tags = var.tags` 调用本模块。
- 下游消费方：数据中台与 CRM 工单通过 connection_string 连接
- 与其它工单的接口：本模块输出为 `null` 占位，实现后按上表填充；调用方按输出名对接，不需要改调用代码。
- 凭证：只从环境变量 `ALICLOUD_ACCESS_KEY` / `ALICLOUD_SECRET_KEY` 或 RAM 角色读取，模块内不出现任何密钥。

## 待实现清单

- [ ] alicloud_db_instance（engine=PostgreSQL, engine_version=16）
- [ ] alicloud_db_connection + alicloud_rds_account，口令从环境变量注入 datasource 参数
- [ ] CREATE EXTENSION vector：由后续迁移工单在 Alembic 迁移中执行

## 实现完成后需要补的校验

1. `terraform fmt -check` 与 `terraform validate` 保持通过。
2. 新增资源必须打 `local.effective_tags`，保证 env / owner_team / cost_center 三键齐全。
3. 涉及公网暴露的资源（EIP、SLB）在 PR 里单独说明，并附安全组规则截图。
