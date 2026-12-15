"""Stage-1 shared counter service."""
from __future__ import annotations

import json
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

STATE = {"value": 0}
LOCK = threading.Lock()


class Handler(BaseHTTPRequestHandler):
    """Serve the shared-counter HTTP API."""

    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def send_json(self, status: int, payload) -> None:
        body = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def send_empty(self, status: int) -> None:
        self.send_response(status)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def fail(self, status: int, code: str) -> None:
        self.send_json(status, {"error": {"code": code, "message": code}})

    def body(self) -> dict | None:
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b""
        if not raw:
            return {}
        try:
            parsed = json.loads(raw)
        except ValueError:
            return None
        return parsed if isinstance(parsed, dict) else None

    def do_GET(self):  # pylint: disable=invalid-name
        self.route("GET")

    def do_POST(self):  # pylint: disable=invalid-name
        self.route("POST")

    def do_PATCH(self):  # pylint: disable=invalid-name
        self.route("PATCH")

    def route(self, method: str) -> None:
        path = urlparse(self.path).path.rstrip("/") or "/"

        if method == "GET" and path == "/health":
            return self.send_json(200, {"status": "ok"})

        if method == "GET" and path == "/counter":
            with LOCK:
                value = STATE["value"]
            return self.send_json(200, {"value": value})

        if method == "POST" and path == "/counter/increment":
            data = self.body()
            if data is None:
                return self.fail(400, "malformed_request")
            with LOCK:
                STATE["value"] += 1
                value = STATE["value"]
            return self.send_json(200, {"value": value})

        if method == "POST" and path == "/_test/reset":
            data = self.body()
            if data is None:
                return self.fail(400, "malformed_request")
            value = data.get("value")
            if (
                not isinstance(value, int)
                or isinstance(value, bool)
                or not 0 <= value <= 1_000_000
            ):
                return self.fail(400, "malformed_request")
            with LOCK:
                STATE["value"] = value
            return self.send_empty(204)

        return self.fail(501, "not_implemented")


class Server(ThreadingHTTPServer):
    """A threaded server with a listen backlog deep enough for the harness."""

    request_queue_size = 256
    daemon_threads = True


def main() -> None:
    """Serve on PORT (default 8080) until killed."""
    port = int(os.environ.get("PORT", "8080"))
    print(f"counter listening on 0.0.0.0:{port}", flush=True)
    Server(("0.0.0.0", port), Handler).serve_forever()


if __name__ == "__main__":
    main()
