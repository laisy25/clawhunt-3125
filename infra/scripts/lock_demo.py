#!/usr/bin/env python3
"""并发 plan 状态锁演示：不需要任何云凭证就能复现「后到者被状态锁拒掉」。

原理
----
Terraform 的 `oss` 后端与 `http` 后端走同一套状态锁协议：
plan/apply 开始前先向后端申请锁，拿到锁才读写 state，结束时释放；
后端若已有锁，返回 409，Terraform 打印
`Error acquiring the state lock` 并以非 0 退出。

本脚本用本地 HTTP 服务实现这套协议（GET/POST state、LOCK、UNLOCK），
并让第一次 state 读取慢速返回，制造「A 已持锁、B 随后到达」的真实竞争。
它验证的是 Terraform 自身的锁语义；真实 OSS 后端把锁记录写在
`tablestore_table` 指向的 OTS 表里，行为一致（见 README「远程状态与锁」）。

用法
----
    python scripts/lock_demo.py                     # 默认持锁 12 秒
    python scripts/lock_demo.py --hold-seconds 6
    python scripts/lock_demo.py --out ../evidence/lock-demo.txt
退出码：0 演示符合预期（A 成功、B 被锁拒绝）；1 不符合预期；2 环境问题。
"""
from __future__ import annotations

import argparse
import http.server
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

STATE_BODY = json.dumps(
    {
        "version": 4,
        "terraform_version": "1.17.3",
        "serial": 1,
        "lineage": "00000000-lock-demo",
        "outputs": {},
        "resources": [],
        "check_results": None,
    }
).encode()

DEMO_TF = """terraform {
  backend "http" {
    address        = "http://127.0.0.1:{port}/state"
    lock_address   = "http://127.0.0.1:{port}/lock"
    unlock_address = "http://127.0.0.1:{port}/lock"
    lock_method    = "POST"
    unlock_method  = "DELETE"
    retry_wait_min = 1
  }
}

# 空配置：只演示锁行为，不创建任何资源
"""


class State:
    def __init__(self, hold_seconds: float) -> None:
        self.mu = threading.Lock()
        self.holder: str | None = None
        self.hold_seconds = hold_seconds
        self.state_reads = 0
        self.delayed = False
        self.events: list[str] = []

    def log(self, line: str) -> None:
        stamp = datetime.now(timezone.utc).astimezone().strftime("%H:%M:%S.%f")[:-3]
        self.events.append(f"{stamp}  {line}")


STATE: State | None = None


class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):  # 静默默认访问日志，事件自己记
        pass

    def _read_body(self) -> bytes:
        length = int(self.headers.get("content-length") or 0)
        return self.rfile.read(length) if length else b""

    def _send(self, code: int, payload: bytes = b"", ctype: str = "application/json") -> None:
        self.send_response(code)
        self.send_header("content-type", ctype)
        self.send_header("content-length", str(len(payload)))
        self.end_headers()
        if payload:
            self.wfile.write(payload)

    # ---- Terraform http backend 协议 ----
    def do_GET(self):
        if self.path != "/state":
            self._send(404, b"{}")
            return
        with STATE.mu:
            holder = STATE.holder
            slow = bool(holder) and not STATE.delayed
            if slow:
                STATE.delayed = True
        if slow:
            # A 已持锁，本次 state 读取慢速返回（模拟跨地域对象存储的读取耗时）；
            # B 在这段时间内申请锁必然撞锁。
            STATE.log(f"GET     /state  慢读 {STATE.hold_seconds:g}s  持锁者={holder}")
            time.sleep(STATE.hold_seconds)
        STATE.log(f"GET     /state  200  holder={holder or '-'}")
        self._send(200, STATE_BODY)

    def _lock_info(self, lock_id: str) -> dict:
        return {
            "ID": lock_id,
            "Operation": "OperationTypePlan",
            "Who": "lock-demo",
            "Version": "1.17.3",
            "Created": datetime.now(timezone.utc).isoformat(),
            "Path": "/lock",
        }

    def do_POST(self):
        self._read_body()
        if self.path != "/lock":
            self._send(404, b"{}")
            return
        with STATE.mu:
            if STATE.holder:
                holder = STATE.holder
                STATE.log(f"LOCK    /lock   409  held_by={holder}  <- 后到者被拒")
                # 409 的响应体就是当前锁的信息，Terraform 会原样打印在报错里
                body = json.dumps(self._lock_info(holder)).encode()
                self._send(409, body)
                return
            STATE.holder = str(uuid.uuid4())
            info = self._lock_info(STATE.holder)
            STATE.log(f"LOCK    /lock   200  id={STATE.holder}  <- 先到者拿到锁")
            self._send(200, json.dumps(info).encode())

    def do_DELETE(self):
        self._read_body()
        with STATE.mu:
            was = STATE.holder
            STATE.holder = None
        STATE.log(f"UNLOCK  /lock   200  released={was}")
        self._send(200, b"{}")


class QuietServer(http.server.ThreadingHTTPServer):
    """客户端在锁冲突后会主动断开连接，属预期行为，不打印噪声 traceback。"""

    daemon_threads = True

    def handle_error(self, request, client_address):
        pass


def pick_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def wait_until(predicate, timeout: float, interval: float = 0.05) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        if predicate():
            return True
        time.sleep(interval)
    return False


def ts() -> str:
    return datetime.now(timezone.utc).astimezone().strftime("%H:%M:%S.%f")[:-3]


def child_env() -> dict:
    env = dict(os.environ)
    env["TF_IN_AUTOMATION"] = "1"
    env["TF_INPUT"] = "0"
    env.pop("TF_LOG", None)
    return env


def run_plan(tf: str, cwd: Path, log_path: Path) -> tuple[subprocess.Popen, object]:
    fh = open(log_path, "wb")
    proc = subprocess.Popen(
        [tf, "plan", "-input=false", "-no-color", "-lock-timeout=0s"],
        cwd=str(cwd), stdout=fh, stderr=subprocess.STDOUT, env=child_env(),
    )
    return proc, fh


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def main() -> int:
    parser = argparse.ArgumentParser(description="Terraform 并发 plan 状态锁演示")
    parser.add_argument("--hold-seconds", type=float, default=12.0, help="A 持锁时长（秒）")
    parser.add_argument("--out", type=Path, default=None, help="把完整报告写入文件")
    parser.add_argument("--terraform", default=None, help="terraform 可执行文件路径")
    parser.add_argument("--keep", action="store_true", help="保留临时工作目录")
    args = parser.parse_args()

    tf = args.terraform or os.environ.get("TERRAFORM_BIN") or shutil.which("terraform")
    if not tf:
        print("❌ 找不到 terraform：用 --terraform 指定，或把 terraform 放进 PATH。")
        return 2
    if not Path(tf).exists() and shutil.which(tf) is None:
        print(f"❌ terraform 不可执行：{tf}")
        return 2

    global STATE
    STATE = State(args.hold_seconds)
    port = pick_port()
    tmpdir = Path(tempfile.mkdtemp(prefix="tf-lock-demo-"))
    (tmpdir / "main.tf").write_text(DEMO_TF.replace("{port}", str(port)), encoding="utf-8", newline="\n")

    server = QuietServer(("127.0.0.1", port), Handler)
    server.daemon_threads = True
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    log_a = tmpdir / "plan-a.log"
    log_b = tmpdir / "plan-b.log"
    init_log = tmpdir / "init.log"

    report: list[str] = []
    ok = True

    def emit(line: str = "") -> None:
        report.append(line)
        print(line)

    try:
        init = subprocess.run(
            [tf, "init", "-input=false", "-no-color"],
            cwd=str(tmpdir), capture_output=True, text=True, timeout=180, env=child_env(),
        )
        init_log.write_text(init.stdout + init.stderr, encoding="utf-8")
        if init.returncode != 0:
            emit("❌ terraform init 失败：")
            emit((init.stdout + init.stderr).strip()[-2000:])
            return 2

        tf_version = subprocess.run(
            [tf, "version"], capture_output=True, text=True, timeout=60, env=child_env()
        ).stdout.splitlines()[0]

        emit("=== 并发 plan 状态锁演示 ===")
        emit(f"Terraform：{tf_version}")
        emit(f"后端：http（LOCK/UNLOCK 协议与 oss 后端同源），本地服务 127.0.0.1:{port}")
        emit(f"做法：A 先 plan 并持锁 {args.hold_seconds:g}s；1s 后 B 用同一 state 执行 plan。")
        emit("")

        emit("")
        emit(f"[{ts()}] [A] 命令：terraform plan -input=false -no-color -lock-timeout=0s")
        proc_a, fh_a = run_plan(tf, tmpdir, log_a)
        if not wait_until(lambda: STATE.holder is not None, timeout=15):
            emit("❌ A 没有拿到锁（演示环境异常）")
            proc_a.kill()
            return 1
        acquired_at = time.time()
        emit(f"[{ts()}] [A] 已持锁：{STATE.holder}")
        time.sleep(1.0)
        emit(f"[{ts()}] [B] 命令：terraform plan -input=false -no-color -lock-timeout=0s")
        proc_b, fh_b = run_plan(tf, tmpdir, log_b)
        rc_b = proc_b.wait(timeout=120)
        fh_b.close()
        rc_a = proc_a.wait(timeout=120)
        fh_a.close()
        held_seconds = time.time() - acquired_at

        text_a = read_text(log_a)
        text_b = read_text(log_b)
        lock_error = "Error acquiring the state lock" in text_b

        emit("")
        emit("[服务端事件]")
        for line in STATE.events:
            emit("  " + line)
        emit("")
        emit(f"[A] exit={rc_a}（plan 成功后释放锁，持锁 {held_seconds:.1f}s）")
        emit("[A] 日志尾部：")
        for line in text_a.strip().splitlines()[-6:]:
            emit("  " + line)
        emit("")
        emit(f"[B] exit={rc_b}（后到者被锁拒绝）")
        emit("[B] 锁冲突原文：")
        b_lines = text_b.splitlines()
        at = next((i for i, line in enumerate(b_lines) if "Error acquiring the state lock" in line), None)
        if at is None:
            emit("  (未找到 Error acquiring the state lock)")
        else:
            for line in b_lines[max(0, at - 1):at + 12]:
                emit("  " + line)
        emit("")
        emit("[B] 日志尾部：")
        for line in b_lines[-8:]:
            emit("  " + line)
        emit("")

        if rc_a != 0:
            ok = False
            emit("❌ A 的 plan 未成功")
        if rc_b == 0:
            ok = False
            emit("❌ B 的 plan 竟然成功了：锁没有生效")
        if not lock_error:
            ok = False
            emit("❌ B 的日志里没有出现「Error acquiring the state lock」")
        if ok:
            emit("结论：A 持锁期间 B 报「Error acquiring the state lock」并非 0 退出，")
            emit("      与验收标准 2（并发 plan 后执行者被状态锁拒掉）一致。")
    finally:
        server.shutdown()
        server.server_close()
        if args.out:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text("\n".join(report) + "\n", encoding="utf-8", newline="\n")
            print(f"\n报告已写入 {args.out}")
        if not args.keep:
            shutil.rmtree(tmpdir, ignore_errors=True)
        else:
            print(f"临时目录保留：{tmpdir}")

    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
