"""Start a throwaway PostgreSQL 16 (pgserver) in the foreground and print its URL.

本机没有系统 PostgreSQL 时用它手动跑 alembic：

    python scripts/local_pg.py            # 前台常驻，打印 URL
    # 另一个终端：
    #   PowerShell:  $env:CRM_DATABASE_URL = "<上面打印的 URL>"
    #   bash:        export CRM_DATABASE_URL="<上面打印的 URL>"
    alembic upgrade head

Ctrl+C 停止实例。默认数据目录在系统临时目录（纯 ASCII 路径，避开 Windows 上
非 ASCII 路径让 initdb 输出解码失败的问题）；需要复用时用 --data-dir 指到
纯 ASCII 目录，比如 D:\\pgdata\\crm。
"""

from __future__ import annotations

import argparse
import signal
import sys
import tempfile
import time

import pgserver


def main() -> int:
    parser = argparse.ArgumentParser(description="start an embedded PostgreSQL 16 for local alembic runs")
    parser.add_argument("--data-dir", default=None, help="PGDATA directory (ASCII path; default: system temp)")
    args = parser.parse_args()

    data_dir = args.data_dir or tempfile.mkdtemp(prefix="crm_pg_")
    server = pgserver.get_server(data_dir, cleanup_mode="stop")
    url = server.get_uri().replace("postgresql://", "postgresql+psycopg://", 1)
    print(f"CRM_DATABASE_URL={url}", flush=True)
    print(f"PGDATA={data_dir}", file=sys.stderr, flush=True)
    print("running; press Ctrl+C to stop", file=sys.stderr, flush=True)

    def _stop(signum, frame):
        raise KeyboardInterrupt

    signal.signal(signal.SIGINT, _stop)
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("stopping...", file=sys.stderr)
    finally:
        server.cleanup()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
