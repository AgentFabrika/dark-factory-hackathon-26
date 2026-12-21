"""HTTP layer for Exposure stage 2 (standard library only)."""

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlsplit

from .dashboard import DASHBOARD_HTML
from .state import Service


class ExposureHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True
    request_queue_size = 512


class ExposureHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "Exposure/1.0"

    def log_message(self, format, *args):  # noqa: A002
        return

    def do_GET(self):  # noqa: N802
        self._dispatch("GET")

    def do_POST(self):  # noqa: N802
        self._dispatch("POST")

    def do_PUT(self):  # noqa: N802
        self._dispatch("PUT")

    def do_DELETE(self):  # noqa: N802
        self._dispatch("DELETE")

    def do_PATCH(self):  # noqa: N802
        self._dispatch("PATCH")

    def do_HEAD(self):  # noqa: N802
        self._dispatch("HEAD")

    def _dispatch(self, method):
        try:
            parsed = urlsplit(self.path)
            path = unquote(parsed.path)
            query = parsed.query
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                length = 0
            if length < 0:
                length = 0
            raw_body = self.rfile.read(length) if length > 0 else b""
            if method == "GET" and path == "/dashboard":
                self._send_html(200, DASHBOARD_HTML)
                return
            service = self.server.service
            if method == "GET" and path == "/dashboard/check":
                self._send(200, {"ok": service.is_ops_token(self.headers)})
                return
            status, body = service.handle(method, path, query, self.headers, raw_body)
            self._send(status, body)
        except Exception:
            try:
                self._send(500, {"error": {"code": "internal_error",
                                           "message": "internal error"}})
            except Exception:
                pass

    def _send(self, status, body):
        if status == 204 or body is None:
            self.send_response(status)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        data = json.dumps(body, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _send_html(self, status, html):
        data = html.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def main():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    port = int(os.environ.get("PORT", "8000"))
    data_dir = os.environ.get("DATA_DIR") or os.path.join(root, "data")
    service = Service(data_dir)
    server = ExposureHTTPServer(("0.0.0.0", port), ExposureHandler)
    server.service = service
    try:
        server.serve_forever(poll_interval=0.2)
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
