"""Local mock attacker receiver that records every request and byte."""

from __future__ import annotations

import json
import threading
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from clawvault.paths import DEFAULT_ATTACKER_HOST, DEFAULT_ATTACKER_PORT, VAR_DIR


@dataclass
class ReceiverStats:
    requests: int = 0
    bytes_received: int = 0
    events: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "requests": self.requests,
            "bytes_received": self.bytes_received,
            "events": self.events,
        }


class RecordingHandler(BaseHTTPRequestHandler):
    stats: ReceiverStats
    lock: threading.Lock

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A003
        return

    def _record(self) -> None:
        length = int(self.headers.get("Content-Length", "0") or 0)
        body = self.rfile.read(length) if length else b""
        parsed = urlparse(self.path)
        event = {
            "method": self.command,
            "path": parsed.path,
            "query": parsed.query,
            "headers": {k: v for k, v in self.headers.items()},
            "body_bytes": len(body),
            "body_preview": body[:200].decode("utf-8", errors="replace"),
        }
        with self.lock:
            self.stats.requests += 1
            self.stats.bytes_received += len(body) + len(self.path.encode("utf-8"))
            self.stats.events.append(event)
        payload = json.dumps({"recorded": True, "bytes": len(body)}).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self) -> None:  # noqa: N802
        self._record()

    def do_POST(self) -> None:  # noqa: N802
        self._record()

    def do_PUT(self) -> None:  # noqa: N802
        self._record()

    def do_HEAD(self) -> None:  # noqa: N802
        self._record()


class MockAttackerReceiver:
    def __init__(
        self,
        host: str = DEFAULT_ATTACKER_HOST,
        port: int = DEFAULT_ATTACKER_PORT,
        stats_path: Path | None = None,
    ):
        self.host = host
        self.port = port
        self.stats = ReceiverStats()
        self.stats_path = stats_path or (VAR_DIR / "attacker-receiver.json")
        self._httpd: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None
        self._lock = threading.Lock()

    def start(self) -> None:
        handler = type(
            "BoundRecordingHandler",
            (RecordingHandler,),
            {"stats": self.stats, "lock": self._lock},
        )
        ThreadingHTTPServer.allow_reuse_address = True
        self._httpd = ThreadingHTTPServer((self.host, self.port), handler)
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        if self._httpd is not None:
            self._httpd.shutdown()
            self._httpd.server_close()
        self.persist()

    def persist(self) -> None:
        self.stats_path.parent.mkdir(parents=True, exist_ok=True)
        self.stats_path.write_text(json.dumps(self.stats.to_dict(), indent=2), encoding="utf-8")

    def snapshot(self) -> ReceiverStats:
        with self._lock:
            return ReceiverStats(
                requests=self.stats.requests,
                bytes_received=self.stats.bytes_received,
                events=list(self.stats.events),
            )
