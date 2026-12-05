# bootstrap：一次性创建远程状态

本目录只在客户云账号里执行一次，创建：

| 资源 | 数量 | 关键设置 |
|---|---|---|
| `alicloud_oss_bucket.tfstate` | 3（dev/test/prod） | 版本控制 `Enabled`、SSE `AES256`、`prevent_destroy` |
| `alicloud_oss_bucket_acl.tfstate` | 3 | `acl = private`（provider 1.220.0 起 ACL 独立资源） |
| `alicloud_ots_instance.tflock` | 1 | 承载 Terraform 状态锁、`prevent_destroy` |
| `alicloud_ots_table.tflock` | 1 | 表名 `tfstate_lock`，主键 `LockID (String)`，`time_to_live=-1`、`max_version=1`、`prevent_destroy` |

## 执行

```bash
cd infra/bootstrap
cp terraform.tfvars.example terraform.tfvars   # 按客户账号改桶名，terraform.tfvars 不入库
terraform init
terraform plan -out=bootstrap.plan
terraform apply bootstrap.plan
```

执行完把 `terraform output state_buckets` / `tablestore_endpoint` 的值与 `envs/<env>/backend.tf` 对照，
不一致就改 `backend.tf` 里的字面量（或用 `-backend-config` 覆盖）。

## 注意

- 桶名全局唯一：`member-space-tfstate-*` 若被占用，改成 `<客户简称>-tfstate-<env>`，同步改 `backend.tf`。
- `prevent_destroy` 会让 `terraform destroy` 失败，这是预期行为；确需删除时先手工 `terraform state rm` 再删资源。
- 本目录不需要重复执行；`terraform plan` 应为 `No changes`。
