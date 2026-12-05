# 会员空间平台 · 基础设施仓库（infra）

本目录是「云环境、CI/CD 与运维基础」阶段的基础设施骨架，交付内容是**可运行、可校验、可回滚的 Terraform 工程结构**，不含任何真实资源实现：

- Terraform `>= 1.6.0, < 2.0.0`，provider 固定为 `aliyun/alicloud`，版本在各自的 `versions.tf` 里锁死（`1.231.0`）；
- `modules/` 八个空壳模块，只有变量契约、输出契约、对接点与待实现清单；
- `envs/dev`、`envs/test`、`envs/prod` 三套根模块，各自带 OSS 远程状态与 OTS 锁表配置；
- `bootstrap/` 一次性创建「状态桶 + 锁表」，全部设置 `prevent_destroy`；
- `Makefile` 统一入口，`apply` 只接受刚生成的 `plan.out`；
- 仓库内没有任何 AccessKey，凭证只从环境变量或 RAM 角色读取。

本目录所有数据均为虚构示例（`member-space`、`platform-infra`、`cc-infra-001`），不含任何客户名称或真实企业信息。

## 目录结构

```
infra/
├── Makefile                    # 统一入口：init / plan / apply / bootstrap / lock-demo
├── modules/
│   ├── network/                # VPC、vSwitch、路由、NAT
│   ├── security_group/         # 安全组与入站规则
│   ├── postgres/               # PostgreSQL 16（pgvector）
│   ├── redis/                  # Redis 缓存与队列
│   ├── oss/                    # 附件与导出对象存储
│   ├── kms/                    # 字段级加密密钥
│   ├── bastion/                # 堡垒机（唯一运维入口）
│   └── compute/                # 应用 ECS 与负载均衡
├── envs/
│   ├── dev/{versions,main,variables,outputs,backend}.tf + terraform.tfvars.example
│   ├── test/…
│   └── prod/…
├── bootstrap/                  # 状态桶（3 个）+ OTS 实例与锁表
├── scripts/
│   ├── check_no_secrets.py     # AccessKey/SecretKey 明文扫描
│   └── lock_demo.py            # 并发 plan 状态锁演示（无需云凭证）
└── tests/test_infra_skeleton.py
```

每个模块的 `README.md` 就是该模块的接口契约：变量表、输出表、对接点、待实现清单。

## 凭证（不落仓库）

| 凭证 | 用途 | 获取方式 |
|---|---|---|
| `ALICLOUD_ACCESS_KEY` | 阿里云 API 身份 | RAM 用户 AccessKey，由客户账号管理员签发 |
| `ALICLOUD_SECRET_KEY` | 阿里云 API 密钥 | 同上，只在 CI 密钥库/本机环境变量里存在 |
| `ALICLOUD_SECURITY_TOKEN` | 临时凭证（STS） | 使用 STS 时由 `AssumeRole` 返回，短期有效 |
| `ALICLOUD_ECS_ROLE_NAME` | ECS RAM 角色免密钥 | 在 ECS 上绑定 RAM 角色，provider 自动取用 |
| `ALICLOUD_REGION` | 默认地域 | 可省略，三环境都显式写了 `region` |

`provider "alicloud"` 只写了 `region`，其余全部由 provider 从环境变量读取；仓库里不出现 `access_key` / `secret_key` 字面量（由 `scripts/check_no_secrets.py` 扫描保证）。

## 一次性初始化：bootstrap

只在客户云账号里执行一次，创建三个状态桶（dev/test/prod）与一张锁表：

```bash
cd infra/bootstrap
cp terraform.tfvars.example terraform.tfvars    # 桶名按客户账号调整；terraform.tfvars 不入库
terraform init
terraform plan -out=bootstrap.plan
terraform apply bootstrap.plan
```

产物：

- `alicloud_oss_bucket.tfstate`：版本控制 `Enabled`、SSE `AES256`、`prevent_destroy`；
- `alicloud_oss_bucket_acl.tfstate`：`acl = private`（provider 1.220.0 起 ACL 是独立资源）；
- `alicloud_ots_instance.tflock` + `alicloud_ots_table.tflock`：锁表主键 `LockID (String)`、`time_to_live=-1`、`max_version=1`、`prevent_destroy`。

`.terraform.lock.hcl` 会入库，且包含 `windows_amd64` 与 `linux_amd64` 两个平台的 provider 校验和，Linux CI 与 Windows 本机都能直接 `terraform init`。

## 三环境初始化与日常操作

```bash
cd infra

# 有云凭证：下载 provider 并连接 OSS 远程状态（会创建 .terraform/ 与锁上下文）
make init ENV=dev

# 无云凭证（CI / 代码评审）：只装 provider 与模块，不连后端
make init-backend ENV=dev
make validate ENV=dev

# 变更：先生成 plan.out，再执行 plan.out
make plan ENV=dev
make apply ENV=dev
```

要点：

- `make plan ENV=xxx` 固定写 `envs/xxx/plan.out`；
- `make apply ENV=xxx` 先检查 `plan.out` 是否存在，再用 `find -newer` 判断它是否比任何 `.tf` 旧，缺失或过期直接失败，不会退化成「无计划直接 apply」；
- 如果客户账号里的桶名与本仓库默认值不同，不要改代码，用后端覆盖：
  `terraform init -backend-config="bucket=客户桶名" -backend-config="tablestore_endpoint=https://<实例>.<region>.ots.aliyuncs.com"`。

## 变量表（三环境一致）

| 变量 | 类型 | 默认值 | 校验规则 |
|---|---|---|---|
| `region` | string | `cn-shenzhen` | 形如 `cn-shenzhen` / `cn-hangzhou` |
| `project_prefix` | string | `member-space` | 3–16 位小写字母/数字/短横线，以字母开头 |
| `env` | string | `dev` / `test` / `prod`（各目录不同） | 只能是 `dev`、`test`、`prod` |
| `state_bucket` | string | `member-space-tfstate-<env>` | 3–63 位小写字母/数字/短横线 |
| `lock_table` | string | `tfstate_lock` | 3–16 位小写字母/数字/下划线 |
| `tags` | map(string) | `env` / `owner_team` / `cost_center` 三键 | 必须含三键，且 `tags.env == var.env` |

`tags` 的两条 validation：一条保证三个键都存在（缺任意一个就报「tags 必须包含 env、owner_team、cost_center 三个键」），另一条保证标签里的 `env` 与环境目录一致，避免把 prod 资源打成 dev 标签。

## 远程状态与状态锁

| 环境 | 状态桶 | 状态 key | 锁 |
|---|---|---|---|
| dev | `member-space-tfstate-dev` | `member-space/dev/terraform.tfstate` | OTS 实例 `mspace-tflock` / 表 `tfstate_lock` |
| test | `member-space-tfstate-test` | `member-space/test/terraform.tfstate` | 同上 |
| prod | `member-space-tfstate-prod` | `member-space/prod/terraform.tfstate` | 同上 |

锁的行为：`plan` / `apply` 开始时先向 OTS 写一条 `LockID` 记录，写完才读状态；同一状态已有锁时，后到者拿到 409，Terraform 打印 `Error acquiring the state lock` 并退出。

复现方式（两个终端）：

```bash
# 终端 1
cd infra && make plan ENV=dev
# 终端 2（在终端 1 还没结束时）
cd infra && make plan ENV=dev     # 报 Error acquiring the state lock
```

无云凭证时用 `scripts/lock_demo.py` 复现同一条锁语义（`evidence/lock-demo.txt`）：

```bash
python scripts/lock_demo.py --hold-seconds 12 --out ../evidence/lock-demo.txt
```

脚本用本地 HTTP 服务实现 Terraform 的 `LOCK` / `UNLOCK` 协议，让 A 持锁期间 B 触发同一个状态：服务端日志先 `LOCK 200`、后 `LOCK 409`，B 的日志出现 `Error acquiring the state lock`。真实 OSS 后端把锁记录写进 OTS 表，语义一致。

锁残留（例如 CI 被杀）时，按报错里的 Lock ID 解锁：

```bash
terraform force-unlock <LOCK_ID>
```

## 状态回退到上一版本（验收标准 4）

状态桶开了版本控制，任何一次 `apply` 都会生成新的对象版本；回退就是把上一版状态对象复制回去。**先确认没有并发的 plan/apply**（否则回退会被下一次写覆盖，且可能读到半旧状态）。

1. **停掉写入**：暂停 CI 里对目标环境的 pipeline，确认本机没有在跑的 `terraform plan/apply`；`terraform state pull` 能正常拉取当前状态。
2. **定位上一版**：列出该状态对象的历史版本，记下要回退的 `VersionId`（OSS 控制台「历史版本」里也能看到，效果相同）：

   ```bash
   ossutil ls oss://member-space-tfstate-dev/member-space/dev/terraform.tfstate --all-versions
   ```

3. **下载并校验**：把目标版本下载到本地，确认 JSON 合法、`serial` 比当前小、资源清单符合预期：

   ```bash
   ossutil cp oss://member-space-tfstate-dev/member-space/dev/terraform.tfstate \
     /tmp/rollback.tfstate --version-id <VersionId>
   python -c "import json;d=json.load(open('/tmp/rollback.tfstate'));print('serial=',d['serial'],'resources=',len(d.get('resources',[])))"
   ```

4. **写回并核对**：把校验过的状态复制回原 key（这会生成一个新版本，旧版本仍然保留，可再次回退），然后核对 `serial`：

   ```bash
   ossutil cp /tmp/rollback.tfstate oss://member-space-tfstate-dev/member-space/dev/terraform.tfstate
   cd infra/envs/dev && terraform state pull | head -20   # serial 应等于回退版本的值
   ```

补充约定：

- 回退前先 `terraform state pull > backup.tfstate` 留一份现场，回退错了还能再退回来；
- 状态桶与锁表都设了 `prevent_destroy`，`terraform destroy` 删不掉它们，误删只能人工在控制台操作；
- 只回退状态、不回退代码会出现「代码比状态新」的漂移，回退后立刻 `make plan ENV=dev` 看差异，再决定是否补一次 apply。

## 模块与对接点

| 模块 | 负责内容 | 输出（实现后） | 下游工单 |
|---|---|---|---|
| `network` | VPC、vSwitch、路由、NAT | `vpc_id`、`vswitch_ids`、`cidr_block` | postgres / redis / compute / bastion |
| `security_group` | 安全组与入站规则 | `security_group_id`、`ingress_rule_count` | 所有需要网络访问的模块 |
| `postgres` | PostgreSQL 16 + pgvector | `instance_id`、`connection_string` | 数据中台、CRM、Alembic 迁移 |
| `redis` | 会话、队列、限流 | `instance_id`、`connection_domain` | 会话与任务队列 |
| `oss` | 附件、导出文件 | `bucket`、`internal_endpoint` | 知识库、会员附件 |
| `kms` | 字段级加密密钥 | `key_id`、`key_alias` | 手机号等敏感字段加解密 |
| `bastion` | 唯一运维入口 | `instance_id`、`private_ip` | 运维与 DBA |
| `compute` | 应用 ECS 与 SLB | `instance_ids`、`slb_id` | CI/CD 发布 |

本单八个模块都不声明资源，`plan` 对它们没有任何变更；输出先以 `null` 占位，实现工单按同名输出填充，调用方不需要改代码。

## Makefile 目标

| 目标 | 作用 |
|---|---|
| `make init ENV=dev` | 安装 provider、连接远程状态（需凭证） |
| `make init-backend ENV=dev` | 不连后端的初始化（CI / 评审） |
| `make validate ENV=dev` | `terraform validate` |
| `make plan ENV=dev` | 生成 `envs/dev/plan.out` |
| `make apply ENV=dev` | 只执行 `plan.out`，缺失或过期直接失败 |
| `make bootstrap` | 一次性创建状态桶与锁表 |
| `make lock-demo` | 并发 plan 状态锁演示 |
| `make secrets-scan` | AccessKey/SecretKey 明文扫描 |
| `make test` | 复跑仓库自检（pytest） |
| `make destroy ENV=dev` | 仅限非 prod；bootstrap 资源有 `prevent_destroy` |

## 自检

```bash
cd ..
python -m pytest
```

没有客户云凭证时，想验证 `backend "oss"` 本身能否初始化，用本地兼容桩：

```bash
python infra/scripts/local_oss_stub.py --port 18080 &
cd infra/envs/dev
ALICLOUD_ACCESS_KEY=<本地占位值> ALICLOUD_SECRET_KEY=<本地占位值> \
  terraform init -backend-config="endpoint=http://127.0.0.1:18080" -backend-config="tablestore_table="
```

桩只回答「列桶」与「读状态对象」（404 视为空状态），不模拟 OTS 锁；完整输出见 `evidence/terraform-init-oss-backend.txt`。真实账号下把这两条 `-backend-config` 去掉，就是 `make init ENV=dev`。

自检覆盖：目录与模块契约、版本锁定、变量 validation（缺 `cost_center`、`env=staging` 都会被拒）、三环境 backend 与 bootstrap 默认值一致性、`prevent_destroy`、`.gitignore` 覆盖、AccessKey 扫描（含反向用例：故意放一个 `LTAI...` 必须被抓到）、`apply` 门禁、README 的回退步骤、真实 `terraform fmt` / `init -backend=false` / `validate`、`plan` 无变更，以及并发状态锁演示。
