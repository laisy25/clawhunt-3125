#!/usr/bin/env python3
"""本地 OSS 兼容桩：只为在没有云凭证的环境里验证 `backend "oss"` 能否完成初始化。

它不是 OSS 的替代品，也不模拟 OTS 锁：只回答 Terraform OSS 后端在 init / plan
阶段真正发出的两类请求——
  1. 列桶（GET /<bucket>/?...，用于工作区枚举）→ 返回空 ListBucketResult；
  2. 读状态对象（GET /<bucket>/<key>）→ 返回 404 NoSuchKey，Terraform 视为空状态。
其余请求一律 404。写入与加锁不在本桩范围内（真实环境由 OSS + OTS 承担）。

用法：
    python infra/scripts/local_oss_stub.py --port 18080
    # 另开终端
    cd infra/envs/dev
    ALICLOUD_ACCESS_KEY=LTAI...local ALICLOUD_SECRET_KEY=local \
      terraform init -backend-config="endpoint=http://127.0.0.1:18080" \
                     -backend-config="tablestore_table="
"""
from __future__ import annotations

import argparse
import http.server
import sys
from urllib.parse import unquote, urlsplit

LIST_XML = (
    '<?xml version="1.0" encoding="UTF-8"?>'
    "<ListBucketResult>"
    "<Name>member-space-tfstate-dev</Name>"
    "<Prefix></Prefix><Marker></Marker><MaxKeys>1000</MaxKeys>"
    "<IsTruncated>false</IsTruncated>"
    "</ListBucketResult>"
).encode()

NO_SUCH_KEY = (
    '<?xml version="1.0" encoding="UTF-8"?>'
    "<Error><Code>NoSuchKey</Code><Message>The specified key does not exist.</Message>"
    "<RequestId>0000</RequestId><HostId>local-stub</HostId></Error>"
).encode()


class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        sys.stderr.write("stub: " + fmt % args + "\n")

    def _send(self, code: int, body: bytes = b"", ctype: str = "application/xml") -> None:
        self.send_response(code)
        self.send_header("content-type", ctype)
        self.send_header("content-length", str(len(body)))
        self.end_headers()
        if body:
            self.wfile.write(body)

    def do_GET(self):
        path = unquote(urlsplit(self.path).path)
        if path.endswith("/"):
            self._send(200, LIST_XML)
        elif path.endswith("/terraform.tfstate"):
            self._send(404, NO_SUCH_KEY)
        else:
            self._send(404, NO_SUCH_KEY)

    def do_HEAD(self):
        self._send(404)

    def do_PUT(self):
        self._send(200)

    def do_POST(self):
        self._send(200)


def main() -> int:
    parser = argparse.ArgumentParser(description="本地 OSS 兼容桩（仅用于验证 oss backend 初始化）")
    parser.add_argument("--port", type=int, default=18080)
    args = parser.parse_args()
    server = http.server.ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    server.daemon_threads = True
    print(f"OSS 兼容桩已启动：http://127.0.0.1:{args.port}（Ctrl+C 结束）", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
