"""
tools/test_zk_push_client.py

Local "fake device" client to test the iClock push listener.

Run the main app first (so it listens on :8080), then run:
  python tools/test_zk_push_client.py --sn MB160PLUS --user-id 123 --name "Juan Dela Cruz"
  python tools/test_zk_push_client.py --sn MB160PLUS --att "2026-03-11 08:00:00" --user-id 123
"""

from __future__ import annotations

import argparse
import urllib.parse
import urllib.request


def _post(host: str, port: int, path: str, qs: dict[str, str], body: str) -> str:
    url = f"http://{host}:{port}{path}?{urllib.parse.urlencode(qs)}"
    data = body.encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST")
    req.add_header("Content-Type", "text/plain")
    req.add_header("Content-Length", str(len(data)))
    with urllib.request.urlopen(req, timeout=5) as resp:
        return resp.read().decode("utf-8", errors="replace")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", default=8080, type=int)
    ap.add_argument("--sn", default="TESTSN")

    ap.add_argument("--user-id", dest="user_id", default="")
    ap.add_argument("--name", default="Test User")
    ap.add_argument("--send-user", action="store_true")

    ap.add_argument("--att", default="")
    ap.add_argument("--status", default="0")
    ap.add_argument("--verify", default="1")
    ap.add_argument("--send-att", action="store_true")

    args = ap.parse_args()

    if args.send_user or args.user_id:
        body = f"PIN={args.user_id or '123'}\tNAME={args.name}\n"
        print(_post(args.host, args.port, "/iclock/cdata", {"SN": args.sn, "table": "OPERLOG"}, body).strip())

    if args.send_att or args.att:
        if not args.att:
            raise SystemExit("--att is required for attendance test")
        body = f"{args.user_id or '123'}\t{args.att}\t{args.status}\t{args.verify}\n"
        print(_post(args.host, args.port, "/iclock/cdata", {"SN": args.sn, "table": "ATTLOG"}, body).strip())

    return 0


if __name__ == "__main__":
    raise SystemExit(main())

