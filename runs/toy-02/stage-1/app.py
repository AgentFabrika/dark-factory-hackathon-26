"""Toy stage 1: a tiny shared counter HTTP service."""
from __future__ import annotations

import json
import os
import socketserver
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

STATE = {"value": 0}
LOCK = threading.Lock()


class Handler(BaseHTTPRequestHandler):
    """Routes each request to the stage-1 counter API."""
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def send_json(self, status: int, payload) -> None:
        body = b"" if payload is None else json.dumps(payload).encode()
        self.send_response(status)
        if body:
            self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if body:
            self.wfile.write(body)

    def fail(self, status: int, code: str) -> None:
        self.send_json(status, {"error": {"code": code, "message": code}})

    def read_body(self):
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b""
        if not raw:
            return {}
        try:
            parsed = json.loads(raw)
            return parsed if isinstance(parsed, dict) else None
        except ValueError:
            return None

    def do_GET(self):  # pylint: disable=invalid-name
        self.route("GET")

    def do_POST(self):  # pylint: disable=invalid-name
        self.route("POST")

    def route(self, method: str) -> None:
        path = urlparse(self.path).path.rstrip("/") or "/"

        if method == "GET" and path == "/health":
            return self.send_json(200, {"status": "ok"})

        if method == "GET" and path == "/counter":
            with LOCK:
                value = STATE["value"]
            return self.send_json(200, {"value": value})

        if method == "POST" and path == "/counter/increment":
            body = self.read_body()
            if body is None:
                return self.fail(400, "malformed_request")
            with LOCK:
                STATE["value"] += 1
                value = STATE["value"]
            return self.send_json(200, {"value": value})

        if method == "POST" and path == "/_test/reset":
            fixture = self.read_body()
            if fixture is None:
                return self.fail(400, "malformed_request")
            value = fixture.get("value")
            if type(value) is not int or not 0 <= value <= 1_000_000:
                return self.fail(422, "validation_failed")
            with LOCK:
                STATE["value"] = value
            return self.send_json(204, None)

        return self.fail(404, "not_found")


class Server(ThreadingHTTPServer):
    """A threaded server with a listen backlog deep enough for the harness."""
    request_queue_size = 256
    daemon_threads = True

    def server_bind(self) -> None:
        """Bind without the reverse-DNS lookup that stalls with no network."""
        socketserver.TCPServer.server_bind(self)
        self.server_name = self.server_address[0]
        self.server_port = self.server_address[1]


def main() -> None:
    """Serve on PORT (default 8080) until killed."""
    port = int(os.environ.get("PORT", "8080"))
    print(f"counter listening on 0.0.0.0:{port}", flush=True)
    Server(("0.0.0.0", port), Handler).serve_forever()


if __name__ == "__main__":
    main()
