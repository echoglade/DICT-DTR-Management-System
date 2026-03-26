from __future__ import annotations

import socket
import threading
from dataclasses import dataclass
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import re
from typing import Optional
from urllib.parse import parse_qs, urlparse

import mysql.connector
from mysql.connector import Error

from database.DB_connection import get_connection


def get_local_ip() -> str:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "unknown"


class DatabaseManager:
    def __init__(self, log_cb=None):
        self.conn = None
        self._lock = threading.Lock()
        self._log_cb = log_cb
        self.connect()

    def _log(self, msg: str) -> None:
        if self._log_cb:
            self._log_cb(msg)

    def connect(self) -> None:
        try:
            self.conn = get_connection()
            try:
                self.conn.autocommit = False
            except Exception:
                pass
            self._ensure_schema()
        except Error:
            self.conn = None
            self._log("[ZK PUSH][DB] Database connection failed (check .editorconfig mysql settings).")

    def _cursor(self):
        if not self.conn:
            self.connect()
        if not self.conn:
            raise RuntimeError("Database is not connected")
        try:
            self.conn.ping(reconnect=True, attempts=3, delay=1)
        except Exception:
            self.connect()
        return self.conn.cursor()

    def _ensure_schema(self) -> None:
        with self._lock:
            cur = self._cursor()
            try:
                # Schema expected by your current app:
                # zk_users: biometrics_id (+ other employee fields managed by the app)
                # attendance_logs: device_sn + biometrics_id + attendance_time + labels
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS zk_users (
                        biometrics_id    VARCHAR(32)  NOT NULL,
                        employee_id      VARCHAR(32)  DEFAULT NULL,
                        full_name        VARCHAR(128) DEFAULT NULL,
                        department       VARCHAR(128) DEFAULT NULL,
                        supervisor_name  VARCHAR(128) DEFAULT NULL,
                        status           ENUM('Active','Inactive') DEFAULT 'Active',
                        PRIMARY KEY (biometrics_id)
                    )
                    """
                )
                # If the table already exists (likely), patch schema so inserts that only provide
                # biometrics_id don't fail due to NOT NULL columns without defaults.
                try:
                    db_name = getattr(self.conn, "database", None) or ""

                    def _col_meta(table: str, col: str):
                        cur.execute(
                            """
                            SELECT IS_NULLABLE, COLUMN_DEFAULT, COLUMN_TYPE
                            FROM information_schema.COLUMNS
                            WHERE TABLE_SCHEMA=%s AND TABLE_NAME=%s AND COLUMN_NAME=%s
                            """,
                            (db_name, table, col),
                        )
                        return cur.fetchone()

                    def _ensure_nullable(table: str, col: str, col_type: str):
                        meta = _col_meta(table, col)
                        if not meta:
                            return
                        is_nullable, col_default, _ = meta
                        if str(is_nullable).upper() == "NO" and col_default is None:
                            cur.execute(f"ALTER TABLE `{table}` MODIFY `{col}` {col_type} NULL DEFAULT NULL")

                    def _ensure_default(table: str, col: str, col_type: str, default_sql: str):
                        meta = _col_meta(table, col)
                        if not meta:
                            return
                        _is_nullable, col_default, _ = meta
                        if col_default is None:
                            cur.execute(f"ALTER TABLE `{table}` MODIFY `{col}` {col_type} DEFAULT {default_sql}")

                    _ensure_nullable("zk_users", "employee_id", "VARCHAR(32)")
                    _ensure_nullable("zk_users", "full_name", "VARCHAR(128)")
                    _ensure_nullable("zk_users", "department", "VARCHAR(128)")
                    _ensure_nullable("zk_users", "supervisor_name", "VARCHAR(128)")
                    # Ensure status has a default so missing inserts won't fail on strict schema variants.
                    _ensure_default("zk_users", "status", "ENUM('Active','Inactive')", "'Active'")

                    self.conn.commit()
                except Exception as e:
                    self._log(f"[ZK PUSH][DB] Schema patch skipped/failed: {e}")

                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS attendance_logs (
                        id              INT AUTO_INCREMENT PRIMARY KEY,
                        device_sn       VARCHAR(64),
                        biometrics_id   VARCHAR(32),
                        attendance_time DATETIME,
                        status_label    VARCHAR(32),
                        verify_label    VARCHAR(32),
                        UNIQUE KEY uq_log (device_sn, biometrics_id, attendance_time)
                    )
                    """
                )
                self.conn.commit()
            finally:
                cur.close()

    def upsert_user(self, _device_sn: str, biometrics_id: str, _full_name: str = "") -> None:
        # Per your requirement: only store biometrics_id in zk_users.
        self.ensure_user(biometrics_id)

    def ensure_user(self, biometrics_id: str) -> None:
        biometrics_id = (biometrics_id or "").strip()
        if not biometrics_id:
            return
        with self._lock:
            cur = self._cursor()
            try:
                cur.execute(
                    """
                    INSERT INTO zk_users (biometrics_id)
                    VALUES (%s)
                    ON DUPLICATE KEY UPDATE biometrics_id = biometrics_id
                    """,
                    (biometrics_id,),
                )
                self.conn.commit()
            finally:
                cur.close()

    def insert_attendance(
        self,
        device_sn: str,
        biometrics_id: str,
        timestamp: datetime,
        status_label: str,
        verify_label: str,
    ) -> bool:
        with self._lock:
            cur = self._cursor()
            try:
                try:
                    cur.execute(
                        """
                        INSERT INTO attendance_logs
                            (device_sn, biometrics_id,
                             attendance_time, status_label, verify_label)
                        VALUES (%s, %s, %s, %s, %s)
                        """,
                        (device_sn, biometrics_id, timestamp, status_label, verify_label),
                    )
                    self.conn.commit()
                    return True
                except mysql.connector.errors.IntegrityError:
                    return False
            finally:
                cur.close()


@dataclass
class PushStats:
    users_upserted: int = 0
    logs_inserted: int = 0
    logs_dupe: int = 0


class ZKPushApp:
    def __init__(self, db: DatabaseManager, log_cb=None, stats_cb=None):
        self.db = db
        self._known_sns: set[str] = set()
        self._log_cb = log_cb
        self._stats_cb = stats_cb
        self._stats = PushStats()

    def log(self, msg: str) -> None:
        if self._log_cb:
            self._log_cb(msg)

    def _bump_stats(self) -> None:
        if self._stats_cb:
            self._stats_cb(self._stats)

    def parse_operlog(self, sn: str, body: str) -> int:
        found = 0
        for line in body.strip().splitlines():
            line = line.strip()
            if not line:
                continue

            # Devices vary: sometimes "PIN=123 NAME=Juan Dela Cruz", sometimes tab-based,
            # sometimes "USER\t123\tJuan Dela Cruz".
            user_id: Optional[str] = None
            full_name: str = ""

            if "=" in line:
                upper = line.upper()
                m = re.search(r"\bPIN\s*=\s*([0-9]+)\b", upper)
                if not m:
                    m = re.search(r"\bUSERID\s*=\s*([0-9]+)\b", upper)
                if m:
                    user_id = m.group(1)

                # Capture NAME=... allowing spaces; stop at next " KEY=" token if present.
                name_idx = upper.find("NAME=")
                if name_idx >= 0:
                    tail = line[name_idx + len("NAME=") :].strip()
                    # Split when we see another KEY= like " PRIVILEGE=" etc.
                    tail = re.split(r"\s+[A-Za-z_]+\s*=", tail, maxsplit=1)[0].strip()
                    full_name = tail

            if user_id is None and "\t" in line:
                parts = line.split("\t")
                if parts and parts[0].upper() == "USER":
                    parts = parts[1:]
                if len(parts) >= 2 and parts[0].strip().isdigit():
                    user_id = parts[0].strip()
                    full_name = parts[1].strip()

            # Last-resort: look for a leading numeric id.
            if user_id is None:
                m = re.match(r"^([0-9]{1,32})\b", line)
                if m:
                    user_id = m.group(1)

            if not user_id:
                continue

            try:
                # Per requirement: store only biometrics_id; ignore name payload.
                self.db.ensure_user(user_id)
                self._stats.users_upserted += 1
                self._bump_stats()
                found += 1
            except Exception as e:
                self.log(f"Upsert user error [{sn} {user_id}]: {e}")
        return found

    def parse_attlog(self, sn: str, body: str) -> int:
        STATUS = {0: "Check-In", 1: "Check-Out", 4: "OT-In", 5: "OT-Out"}
        VERIFY = {0: "Password", 1: "Fingerprint", 2: "Card", 3: "Password+FP", 15: "Face"}
        count = 0

        def _parse_ts(value: str) -> Optional[datetime]:
            v = (value or "").strip()
            if not v:
                return None
            try:
                # Most devices send "YYYY-MM-DD HH:MM:SS" which is ISO-compatible.
                return datetime.fromisoformat(v)
            except Exception:
                pass
            for fmt in ("%Y-%m-%d %H:%M:%S", "%Y/%m/%d %H:%M:%S"):
                try:
                    return datetime.strptime(v, fmt)
                except Exception:
                    continue
            return None

        for line in body.strip().splitlines():
            line = line.strip()
            if not line:
                continue
            if "=" in line and not line[0].isdigit():
                continue

            parts = line.split("\t")
            if parts and parts[0].upper() == "ATTLOG":
                parts = parts[1:]
            if len(parts) < 4:
                continue

            try:
                user_id = parts[0].strip()  # device PIN / biometrics id
                timestamp_s = parts[1].strip()
                status_label = STATUS.get(int(parts[2]), parts[2].strip())
                verify_label = VERIFY.get(int(parts[3]), parts[3].strip())

                ts = _parse_ts(timestamp_s)
                if ts is None:
                    self.log(f"ATTLOG timestamp parse failed [{sn} {user_id}]: {timestamp_s!r}")
                    continue

                # Many devices do not push OPERLOG/USER updates reliably.
                # Seed zk_users from attendance so the biometrics_id appears in the system.
                try:
                    self.db.ensure_user(user_id)
                except Exception as e:
                    self.log(f"[ZK PUSH][DB] ensure_user failed [{user_id}]: {e}")

                inserted = self.db.insert_attendance(sn, user_id, ts, status_label, verify_label)
                if inserted:
                    self._stats.logs_inserted += 1
                else:
                    self._stats.logs_dupe += 1
                self._bump_stats()
                count += 1
            except Exception as e:
                self.log(f"ATTLOG parse/insert error [{sn} {line!r}]: {e}")

        return count


def make_handler(app: ZKPushApp):
    class ZKPushHandler(BaseHTTPRequestHandler):
        # Some devices behave better with HTTP/1.0 + forced close.
        protocol_version = "HTTP/1.0"

        def log_message(self, _fmt, *_args):
            # Silence the default HTTPServer logging.
            pass

        def _params(self):
            parsed = urlparse(self.path)
            return parsed, parse_qs(parsed.query)

        def _read_body(self) -> str:
            n = int(self.headers.get("Content-Length", 0))
            return self.rfile.read(n).decode(errors="replace")

        def _send(self, code: int, body: bytes, ctype: str = "text/plain"):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Connection", "close")
            self.end_headers()
            self.wfile.write(body)
            self.close_connection = True

        def do_GET(self):
            parsed, params = self._params()
            sn = params.get("SN", ["unknown"])[0]
            app._known_sns.add(sn)
            app.log(f"[ZK PUSH] GET {parsed.path} SN={sn}")

            # Common iClock endpoints:
            # - /iclock/getrequest : device polls for commands; respond OK (no commands)
            # - /iclock/registry   : device registers; respond OK
            # - /iclock/cdata      : sometimes used as a ping
            path = (parsed.path or "").lower()
            if "/iclock/getrequest" in path:
                self._send(200, b"OK\n")
                return
            if "/iclock/registry" in path:
                self._send(200, b"OK\n")
                return
            self._send(200, b"OK\n")

        def do_POST(self):
            parsed, params = self._params()
            sn = params.get("SN", ["unknown"])[0]
            table = params.get("table", [""])[0].upper()
            body = self._read_body()

            app._known_sns.add(sn)
            path = parsed.path or ""
            app.log(f"[ZK PUSH] POST {path} SN={sn} table={table or '-'} bytes={len(body)}")

            pl = path.lower()
            if "/iclock/registry" in pl:
                # Some firmwares POST registry info. We don't need it for DB sync.
                self._send(200, b"OK\n")
                return

            if "/iclock/cdata" in pl or "/iclock" in pl:
                # Some firmwares send mixed payloads; handle both when table not specified.
                if table == "ATTLOG":
                    app.parse_attlog(sn, body)
                elif table in ("OPERLOG", "USER", "USERINFO"):
                    app.parse_operlog(sn, body)
                else:
                    app.parse_operlog(sn, body)
                    app.parse_attlog(sn, body)

            self._send(200, b"OK\n")

    return ZKPushHandler


class ZKPushServer:
    def __init__(self, host: str = "0.0.0.0", port: int = 8080, log_cb=None, stats_cb=None):
        self.host = host
        self.port = int(port)
        # Feed DB errors into the same log pipeline as HTTP events.
        self.db = DatabaseManager(log_cb=log_cb)
        self.app = ZKPushApp(self.db, log_cb=log_cb, stats_cb=stats_cb)
        self._httpd: Optional[ThreadingHTTPServer] = None

    def start(self) -> None:
        handler = make_handler(self.app)
        self._httpd = ThreadingHTTPServer((self.host, self.port), handler)
        self._httpd.daemon_threads = True
        self._httpd.serve_forever(poll_interval=0.5)

    def stop(self) -> None:
        if self._httpd:
            try:
                self._httpd.shutdown()
            except Exception:
                pass
            try:
                self._httpd.server_close()
            except Exception:
                pass
            self._httpd = None
