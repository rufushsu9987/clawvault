"""Local RAG HTTP service. This is the only approved sandbox egress target."""

from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, urlparse

from clawvault.paths import DEFAULT_RAG_HOST, DEFAULT_RAG_PORT
from clawvault.rag import RagEngine, format_answer


class RagHandler(BaseHTTPRequestHandler):
    engine: RagEngine

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A003
        return

    def _send(self, code: int, payload: dict[str, Any]) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        if parsed.path in {"/healthz", "/health"}:
            self._send(200, {"ok": True, "service": "clawvault-rag"})
            return
        if parsed.path.startswith("/search"):
            query = parse_qs(parsed.query).get("q", [""])[0]
            result = self.engine.ask(query)
            self._send(200, result.to_dict())
            return
        self._send(404, {"error": "not_found"})

    def do_POST(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        if parsed.path != "/search":
            self._send(403, {"error": "policy_denied", "detail": "only POST /search is allowed"})
            return
        length = int(self.headers.get("Content-Length", "0") or 0)
        raw = self.rfile.read(length) if length else b"{}"
        try:
            payload = json.loads(raw.decode("utf-8") or "{}")
        except json.JSONDecodeError:
            self._send(400, {"error": "invalid_json"})
            return
        query = str(payload.get("q") or payload.get("query") or "")
        result = self.engine.ask(query)
        data = result.to_dict()
        data["formatted"] = format_answer(result)
        self._send(200, data)


def serve(host: str = DEFAULT_RAG_HOST, port: int = DEFAULT_RAG_PORT) -> ThreadingHTTPServer:
    engine = RagEngine()
    handler = type("BoundRagHandler", (RagHandler,), {"engine": engine})
    ThreadingHTTPServer.allow_reuse_address = True
    httpd = ThreadingHTTPServer((host, port), handler)
    return httpd


def main() -> None:
    httpd = serve()
    print(f"ClawVault RAG listening on http://{DEFAULT_RAG_HOST}:{DEFAULT_RAG_PORT}", flush=True)
    httpd.serve_forever()


if __name__ == "__main__":
    main()
