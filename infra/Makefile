# 会员空间平台 · infra 操作入口
#
#   make init ENV=dev      # 有云凭证：下载 provider 并连接 OSS 远程状态
#   make plan ENV=dev      # 生成 envs/dev/plan.out（apply 的唯一输入）
#   make apply ENV=dev     # 只执行 plan.out；缺文件或已过期直接失败
#
# 无云凭证（CI / 评审）用 make validate ENV=dev，它走 init-backend（-backend=false）。
TF       ?= terraform
ENV      ?= dev
PYTHON   ?= python
ENV_DIR  := envs/$(ENV)
PLAN     := $(ENV_DIR)/plan.out

.PHONY: help init init-backend validate fmt fmt-check plan apply bootstrap destroy test lock-demo secrets-scan state-versions

help: ## 列出所有目标
	@grep -E '^[a-zA-Z0-9_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN{FS=":.*?## "}{printf "  %-18s %s\n", $$1, $$2}'

init: ## 初始化 envs/$(ENV)：下载 provider 并连远程状态（需凭证）
	cd $(ENV_DIR) && $(TF) init -input=false

init-backend: ## 无凭证初始化（不连后端），供 CI 与评审复跑
	cd $(ENV_DIR) && $(TF) init -backend=false -input=false

validate: init-backend ## 语法、变量与模块引用校验
	cd $(ENV_DIR) && $(TF) validate

fmt-check: ## 只读格式检查
	$(TF) fmt -recursive -check -diff

fmt: ## 格式化
	$(TF) fmt -recursive

plan: ## 生成 $(PLAN)
	cd $(ENV_DIR) && $(TF) plan -input=false -lock-timeout=60s -out=plan.out

apply: ## 只执行刚生成的 plan.out（缺文件/过期都拒绝）
	@test -f $(PLAN) || { echo "❌ 未找到 $(PLAN)，先执行: make plan ENV=$(ENV)"; exit 1; }
	@stale=$$(find . -name '*.tf' -newer $(PLAN) -print -quit); \
	  if [ -n "$$stale" ]; then echo "❌ $(PLAN) 已过期（$$stale 比它新），请重新 make plan ENV=$(ENV)"; exit 1; fi
	cd $(ENV_DIR) && $(TF) apply -input=false plan.out
	@rm -f $(PLAN)

bootstrap: ## 一次性创建状态桶与 OTS 锁表（prevent_destroy）
	cd bootstrap && $(TF) init -input=false && $(TF) apply -input=false

destroy: ## 仅限非 prod；bootstrap 资源有 prevent_destroy 保护
	@test "$(ENV)" != "prod" || { echo "❌ prod 环境禁止直接 destroy"; exit 1; }
	cd $(ENV_DIR) && $(TF) destroy -input=false

test: ## 复跑仓库自检
	cd .. && $(PYTHON) -m pytest

lock-demo: ## 并发 plan 状态锁演示（无需云凭证）
	$(PYTHON) scripts/lock_demo.py

secrets-scan: ## 扫描 AccessKey / SecretKey 明文
	$(PYTHON) scripts/check_no_secrets.py .

state-versions: ## 列出状态对象历史版本（需 ossutil 与凭证）
	@echo '# 桶与前缀取自 envs/$(ENV)/backend.tf'
	@echo 'ossutil ls oss://member-space-tfstate-$(ENV)/member-space/$(ENV)/ --all-versions'
