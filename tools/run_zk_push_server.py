"""
tools/run_zk_push_server.py

Headless iClock push listener for debugging. Prints all received requests and DB actions.

Usage:
  python tools/run_zk_push_server.py --host 0.0.0.0 --port 8080
"""

from __future__ import annotations

import argparse

from services.zk_push_sync import ZKPushServer


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--port", default=8080, type=int)
    args = ap.parse_args()

    server = ZKPushServer(
        host=args.host,
        port=args.port,
        log_cb=lambda m: print(m, flush=True),
        stats_cb=None,
    )
    print(f"[ZK PUSH] Listening on {args.host}:{args.port}", flush=True)
    server.start()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

