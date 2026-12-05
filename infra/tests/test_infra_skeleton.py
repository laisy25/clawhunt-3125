"""infra 骨架的自检：结构、变量校验、远程状态、锁、文档、以及真实 terraform 运行。

约定：
- 需要 terraform 的用例在找不到 terraform 时 skip（CI 里装好 terraform 后全量跑）；
- 真实 terraform 用例全部用 -backend=false，不需要任何云凭证；
- 变量校验用例在临时目录里只放 variables.tf，用 plan 触发 validation，不碰真实后端。
"""
from __future__ import annotations

import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
INFRA = REPO / "infra"
ENVS = ["dev", "test", "prod"]
MODULES = ["network", "security_group", "postgres", "redis", "oss", "kms", "bastion", "compute"]
TF = os.environ.get("TERRAFORM_BIN") or shutil.which("terraform")
needs_tf = pytest.mark.skipif(not TF, reason="terraform 不在 PATH 且未设置 TERRAFORM_BIN")


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def run(cmd, cwd: Path, timeout: int = 300):
    env = dict(os.environ)
    env["TF_IN_AUTOMATION"] = "1"
    env.pop("TF_LOG", None)
    return subprocess.run(
        cmd, cwd=str(cwd), env=env, capture_output=True, text=True,
        timeout=timeout, encoding="utf-8", errors="replace",
    )


def tf(args, cwd: Path, timeout: int = 300):
    return run([TF, *args], cwd, timeout)


# ------------------------------------------------------------------ 结构
def test_infra_layout():
    assert (INFRA / "Makefile").is_file()
    assert (REPO / ".gitignore").is_file()
    for name in MODULES:
        mod = INFRA / "modules" / name
        for f in ("main.tf", "variables.tf", "outputs.tf", "README.md"):
            assert (mod / f).is_file(), f"缺 {mod / f}"
    for env in ENVS:
        env_dir = INFRA / "envs" / env
        for f in ("main.tf", "variables.tf", "outputs.tf", "backend.tf",
                  "versions.tf", "terraform.tfvars.example"):
            assert (env_dir / f).is_file(), f"缺 {env_dir / f}"
    for f in ("main.tf", "variables.tf", "outputs.tf", "versions.tf"):
        assert (INFRA / "bootstrap" / f).is_file()


def test_module_readme_is_a_contract():
    for name in MODULES:
        text = read(INFRA / "modules" / name / "README.md")
        for heading in ("## 变量", "## 输出", "## 对接点", "## 待实现清单"):
            assert heading in text, f"{name} 的 README 缺 {heading}"
        assert name in text


def test_modules_have_no_resources_yet():
    # 本单只交付空壳：模块里不出现未注释的 resource 块
    for name in MODULES:
        for line in read(INFRA / "modules" / name / "main.tf").splitlines():
            stripped = line.strip()
            if stripped.startswith("resource "):
                pytest.fail(f"{name}/main.tf 出现了真实 resource：{stripped}")


def test_versions_pinned():
    for root in [INFRA / "envs" / e for e in ENVS] + [INFRA / "bootstrap"]:
        text = read(root / "versions.tf")
        assert 'required_version = ">= 1.6.0' in text
        assert 'source  = "aliyun/alicloud"' in text
        assert 'version = "1.231.0"' in text


def test_env_declares_required_variables():
    required = ["region", "project_prefix", "env", "state_bucket", "lock_table", "tags"]
    for env in ENVS:
        text = read(INFRA / "envs" / env / "variables.tf")
        for var in required:
            assert f'variable "{var}"' in text, f"{env} 缺变量 {var}"


def test_tags_validation_requires_three_keys():
    for env in ENVS + ["bootstrap"]:
        text = read(INFRA / "envs" / env / "variables.tf") if env != "bootstrap" \
            else read(INFRA / "bootstrap" / "variables.tf")
        assert 'for key in ["env", "owner_team", "cost_center"]' in text
        assert "tags 必须包含 env、owner_team、cost_center 三个键" in text
    # 环境层的 tags.env 还必须与 var.env 一致
    for env in ENVS:
        assert 'try(var.tags["env"], "") == var.env' in read(INFRA / "envs" / env / "variables.tf")


def test_env_enum_and_naming_validation():
    for env in ENVS:
        text = read(INFRA / "envs" / env / "variables.tf")
        assert 'contains(["dev", "test", "prod"], var.env)' in text
        assert "var.project_prefix" in text and '^[a-z][a-z0-9-]{2,15}$' in text
        assert '^[a-z]{2}-[a-z]+(-[a-z0-9]+)*$' in text


# ------------------------------------------------------------------ 远程状态
def test_backend_is_oss_with_tablestore_lock():
    for env in ENVS:
        text = read(INFRA / "envs" / env / "backend.tf")
        assert 'backend "oss"' in text
        assert re.search(r'bucket\s*=\s*"member-space-tfstate-%s"' % env, text)
        assert re.search(r'key\s*=\s*"member-space/%s/terraform\.tfstate"' % env, text)
        assert re.search(r'encrypt\s*=\s*true', text)
        assert re.search(r'acl\s*=\s*"private"', text)
        assert re.search(r'tablestore_endpoint\s*=\s*"https://[^"]+\.ots\.aliyuncs\.com"', text)
        assert re.search(r'tablestore_table\s*=\s*"tfstate_lock"', text)


def test_backend_matches_bootstrap_defaults():
    boot = read(INFRA / "bootstrap" / "variables.tf")
    pairs = dict(re.findall(r'(dev|test|prod)\s*=\s*"([a-z0-9-]+)"', boot))
    for env in ENVS:
        assert pairs[env] == f"member-space-tfstate-{env}"
        assert f'"{pairs[env]}"' in read(INFRA / "envs" / env / "backend.tf")


def test_state_keys_are_unique():
    keys = []
    for env in ENVS:
        keys += re.findall(r'key\s*=\s*"([^"]+)"', read(INFRA / "envs" / env / "backend.tf"))
    assert len(keys) == len(set(keys)) == 3


def test_tfvars_examples_are_consistent():
    for env in ENVS:
        text = read(INFRA / "envs" / env / "terraform.tfvars.example")
        values = dict(re.findall(r'^([a-z_]+)\s*=\s*"([^"]*)"', text, re.M))
        assert values["env"] == env
        assert values["state_bucket"] == f"member-space-tfstate-{env}"
        assert values["lock_table"] == "tfstate_lock"
        for key in ("env", "owner_team", "cost_center"):
            assert f"{key} " in text
        assert "region" in values and "project_prefix" in values


def test_bootstrap_protects_state():
    boot = read(INFRA / "bootstrap" / "main.tf")
    assert 'resource "alicloud_oss_bucket" "tfstate"' in boot
    assert 'resource "alicloud_oss_bucket_acl" "tfstate"' in boot
    assert re.search(r'acl\s*=\s*"private"', boot)
    assert "versioning {" in boot and 'status = "Enabled"' in boot
    assert "server_side_encryption_rule" in boot and 'sse_algorithm = "AES256"' in boot
    assert boot.count("prevent_destroy = true") >= 4
    assert "for_each = var.state_buckets" in boot


def test_bootstrap_lock_table_contract():
    boot = read(INFRA / "bootstrap" / "main.tf")
    assert 'resource "alicloud_ots_instance" "tflock"' in boot
    assert 'resource "alicloud_ots_table" "tflock"' in boot
    assert re.search(r'name\s*=\s*"LockID"', boot)
    assert re.search(r'type\s*=\s*"String"', boot)
    assert re.search(r'time_to_live\s*=\s*-1', boot)
    assert re.search(r'max_version\s*=\s*1', boot)


# ------------------------------------------------------------------ 安全与门禁
def test_gitignore_covers_state_and_vars():
    text = read(REPO / ".gitignore")
    lines = {line.strip() for line in text.splitlines()}
    for pattern in ("*.tfstate", "*.tfstate.*", "*.tfvars", ".terraform/"):
        assert pattern in lines, f".gitignore 缺 {pattern}"
    assert "!*.tfvars.example" in lines
    assert ".terraform.lock.hcl" not in lines  # 锁文件要入库，保证 provider 版本可复现


def test_no_accesskey_plaintext():
    result = run([sys.executable, str(INFRA / "scripts" / "check_no_secrets.py"), str(REPO)], REPO)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "未发现 AccessKey/SecretKey 明文" in result.stdout


def test_secret_scanner_catches_planted_key(tmp_path):
    planted = tmp_path / "prod.tfvars"
    # 运行时拼接，避免本测试文件自己命中扫描规则（反向用例仍验证真实检测能力）
    fake_key = "LTAI" + "5tQwertyuiop1234"
    planted.write_text(f'access_key = "{fake_key}"\n', encoding="utf-8")
    result = run([sys.executable, str(INFRA / "scripts" / "check_no_secrets.py"), str(tmp_path)], REPO)
    assert result.returncode == 1
    assert "AccessKey ID 明文" in result.stdout


def test_makefile_has_plan_gate():
    text = read(INFRA / "Makefile")
    for target in ("init:", "init-backend:", "validate:", "plan:", "apply:", "bootstrap:", "lock-demo:"):
        assert f"\n{target}" in "\n" + text or text.startswith(target), f"缺目标 {target}"
    assert "ENV      ?= dev" in text
    assert "-out=plan.out" in text
    assert "未找到" in text and "已过期" in text
    assert "make plan ENV=$(ENV)" in text


# ------------------------------------------------------------------ 文档
def test_readme_documents_init_and_variables():
    text = read(INFRA / "README.md")
    for needle in ("make init ENV=dev", "make init-backend ENV=dev", "terraform init",
                   "-backend-config", "| 变量 |", "state_bucket", "lock_table", "tags"):
        assert needle in text, f"README 缺 {needle}"


def test_readme_documents_state_rollback():
    text = read(INFRA / "README.md")
    for needle in ("状态回退", "ossutil", "--version-id", "terraform state pull",
                   "prevent_destroy", "terraform force-unlock", "版本控制"):
        assert needle in text, f"README 缺 {needle}"


def test_root_readme_indexes_evidence():
    text = read(REPO / "README.md")
    for needle in ("evidence/tests.txt", "evidence/terraform-init-validate.txt",
                   "evidence/lock-demo.txt", "虚构"):
        assert needle in text


# ------------------------------------------------------------------ 真实 terraform
@needs_tf
def test_terraform_fmt_is_clean():
    result = tf(["fmt", "-recursive", "-check", "-diff"], INFRA)
    assert result.returncode == 0, result.stdout + result.stderr


@needs_tf
@pytest.mark.parametrize("env", ENVS)
def test_terraform_validate_env(env):
    env_dir = INFRA / "envs" / env
    # 清掉上一次完整 init 留下的后端缓存（.terraform/terraform.tfstate 会记着旧 endpoint）
    cache = env_dir / ".terraform"
    if (cache / "terraform.tfstate").exists():
        shutil.rmtree(cache)
    init = tf(["init", "-backend=false", "-input=false", "-no-color"], env_dir)
    assert init.returncode == 0, init.stdout + init.stderr
    validate = tf(["validate", "-no-color"], env_dir)
    assert validate.returncode == 0, validate.stdout + validate.stderr
    assert "Success! The configuration is valid." in validate.stdout


@needs_tf
def test_bootstrap_validate():
    boot = INFRA / "bootstrap"
    init = tf(["init", "-backend=false", "-input=false", "-no-color"], boot)
    assert init.returncode == 0, init.stdout + init.stderr
    validate = tf(["validate", "-no-color"], boot)
    assert validate.returncode == 0, validate.stdout + validate.stderr
    assert "Success! The configuration is valid." in validate.stdout


@needs_tf
def test_plan_is_no_change_without_backend(tmp_path):
    work = tmp_path / "infra"
    shutil.copytree(INFRA, work, ignore=shutil.ignore_patterns(".terraform", "__pycache__", "*.out"))
    for env in ENVS:
        (work / "envs" / env / "backend.tf").unlink()
    env_dir = work / "envs" / "dev"
    init = tf(["init", "-backend=false", "-input=false", "-no-color"], env_dir)
    assert init.returncode == 0, init.stdout + init.stderr
    plan = tf(["plan", "-input=false", "-no-color", "-var-file=terraform.tfvars.example"], env_dir)
    assert plan.returncode == 0, plan.stdout + plan.stderr
    # 八个空壳模块不产生任何资源，只新增输出
    assert "without changing any real infrastructure" in plan.stdout
    assert "Plan:" not in plan.stdout or "0 to add, 0 to change, 0 to destroy" in plan.stdout
    for module in MODULES:
        assert f'"{module}"' in plan.stdout


@needs_tf
def test_oss_backend_init_with_local_stub(tmp_path):
    """真正的 oss 后端 init（endpoint 指向本地兼容桩），证明 backend.tf 可初始化。"""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    stub = subprocess.Popen(
        [sys.executable, str(INFRA / "scripts" / "local_oss_stub.py"), "--port", str(port)],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
    )
    try:
        time.sleep(1.0)
        work = tmp_path / "infra"
        shutil.copytree(INFRA, work, ignore=shutil.ignore_patterns(".terraform", "__pycache__", "*.out"))
        env = dict(
            os.environ,
            ALICLOUD_ACCESS_KEY="LTAI" + "localdummy0000",
            ALICLOUD_SECRET_KEY="local-dummy-secret",
            TF_IN_AUTOMATION="1",
        )
        result = subprocess.run(
            [TF, "init", "-input=false", "-no-color",
             f"-backend-config=endpoint=http://127.0.0.1:{port}",
             "-backend-config=tablestore_table="],
            cwd=str(work / "envs" / "dev"), env=env, capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=300,
        )
        out = result.stdout + result.stderr
        assert result.returncode == 0, out
        assert "Terraform has been successfully initialized!" in out
    finally:
        stub.terminate()
        try:
            stub.wait(timeout=10)
        except subprocess.TimeoutExpired:
            stub.kill()


def _validation_workdir(tmp_path: Path) -> Path:
    work = tmp_path / "vars"
    work.mkdir()
    shutil.copy(INFRA / "envs" / "dev" / "variables.tf", work / "variables.tf")
    init = tf(["init", "-backend=false", "-input=false", "-no-color"], work)
    assert init.returncode == 0, init.stdout + init.stderr
    return work


@needs_tf
def test_tags_validation_rejects_missing_cost_center(tmp_path):
    work = _validation_workdir(tmp_path)
    bad = tmp_path / "bad.tfvars"
    bad.write_text('tags = { env = "dev", owner_team = "platform-infra" }\n', encoding="utf-8")
    plan = tf(["plan", "-input=false", "-no-color", f"-var-file={bad}"], work)
    assert plan.returncode != 0
    assert "tags 必须包含 env、owner_team、cost_center 三个键" in (plan.stdout + plan.stderr)


@needs_tf
def test_env_validation_rejects_unknown_env(tmp_path):
    work = _validation_workdir(tmp_path)
    bad = tmp_path / "bad.tfvars"
    bad.write_text('env = "staging"\n', encoding="utf-8")
    plan = tf(["plan", "-input=false", "-no-color", f"-var-file={bad}"], work)
    assert plan.returncode != 0
    assert "env 只能是 dev、test、prod" in (plan.stdout + plan.stderr)


@needs_tf
def test_tags_validation_accepts_example(tmp_path):
    work = _validation_workdir(tmp_path)
    example = tmp_path / "ok.tfvars"
    shutil.copy(INFRA / "envs" / "dev" / "terraform.tfvars.example", example)
    plan = tf(["plan", "-input=false", "-no-color", f"-var-file={example}"], work)
    assert plan.returncode == 0, plan.stdout + plan.stderr


@needs_tf
def test_state_lock_blocks_second_plan():
    result = run(
        [sys.executable, str(INFRA / "scripts" / "lock_demo.py"), "--hold-seconds", "6"],
        REPO, timeout=240,
    )
    out = result.stdout + result.stderr
    assert result.returncode == 0, out
    assert "Error acquiring the state lock" in out
    assert "LOCK    /lock   409" in out
    assert "exit=0" in out and "exit=1" in out
