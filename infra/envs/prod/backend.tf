# prod 环境远程状态：OSS 桶（私有、开启版本控制与服务端加密）+ OTS 锁表。
#
# bucket / key / tablestore_* 与 bootstrap 创建的默认值一致；
# 若客户账号里改名，用 -backend-config 覆盖，不要改这里的默认值以外的东西：
#   terraform init -backend-config="bucket=客户自有桶名" -backend-config="tablestore_endpoint=..."
terraform {
  backend "oss" {
    bucket  = "member-space-tfstate-prod"
    key     = "member-space/prod/terraform.tfstate"
    region  = "cn-shenzhen"
    encrypt = true
    acl     = "private"

    # 状态锁：表格存储实例 mspace-tflock 中的 tfstate_lock 表（bootstrap 创建）
    tablestore_endpoint = "https://mspace-tflock.cn-shenzhen.ots.aliyuncs.com"
    tablestore_table    = "tfstate_lock"
  }
}
