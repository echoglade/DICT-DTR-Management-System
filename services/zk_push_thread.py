from __future__ import annotations

import os
from pathlib import Path
from datetime import datetime

from PySide6.QtCore import QThread, Signal

from services.zk_push_sync import ZKPushServer, get_local_ip


class ZKPushSyncThread(QThread):
    log = Signal(str)
    stats = Signal(object)  # PushStats
    started_listening = Signal(str)  # "host:port"
    failed = Signal(str)

    def __init__(self, host: str = "0.0.0.0", port: int = 8080, parent=None):
        super().__init__(parent)
        self._host = host
        self._port = int(port)
        self._server: ZKPushServer | None = None
        self._log_path = self._default_log_path()

    def _default_log_path(self) -> Path:
        appdata = os.getenv("APPDATA")
        if appdata:
            return Path(appdata) / "dtr_system" / "zk_push.log"
        return Path.home() / ".dtr_system" / "zk_push.log"

    def _write_log(self, msg: str) -> None:
        try:
            self._log_path.parent.mkdir(parents=True, exist_ok=True)
            ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            with self._log_path.open("a", encoding="utf-8") as f:
                f.write(f"{ts} {msg}\n")
        except Exception:
            pass

    def run(self):
        try:
            def _log(m: str):
                self._write_log(m)
                self.log.emit(m)

            self._server = ZKPushServer(
                host=self._host,
                port=self._port,
                log_cb=_log,
                stats_cb=lambda s: self.stats.emit(s),
            )
            _log(f"[ZK PUSH] Starting listener on {self._host}:{self._port} (LAN IP: {get_local_ip()})")
            self.started_listening.emit(f"{self._host}:{self._port} (LAN IP: {get_local_ip()})")
            self._server.start()
        except Exception as e:
            self._write_log(f"[ZK PUSH] Failed to start: {e}")
            self.failed.emit(str(e))

    def stop(self):
        if self._server:
            self._server.stop()
