import json
import os
from http.server import BaseHTTPRequestHandler
from urllib.parse import urlsplit

from concurrency import BurstHTTPServer
from counter import Counter

INDEX_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "index.html")
with open(INDEX_PATH, "r", encoding="utf-8") as index_file:
    INDEX_TEMPLATE = index_file.read()


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    counter = None

    def log_message(self, format, *args):
        pass

    def _send_bytes(self, status, content_type, body):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _send_json(self, status, payload):
        body = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        self._send_bytes(status, "application/json", body)

    def _send_html(self, status, html):
        self._send_bytes(status, "text/html; charset=utf-8", html.encode("utf-8"))

    def _send_empty(self, status):
        self.send_response(status)
        self.send_header("Content-Length", "0")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()

    def _read_body(self):
        encoding = self.headers.get("Transfer-Encoding", "")
        if "chunked" in encoding.lower():
            parts = []
            while True:
                line = self.rfile.readline(65536)
                if not line:
                    break
                size_token = line.split(b";", 1)[0].strip()
                if not size_token:
                    continue
                try:
                    size = int(size_token, 16)
                except ValueError:
                    raise ValueError("invalid chunk size")
                if size == 0:
                    while True:
                        trailer = self.rfile.readline(65536)
                        if trailer in (b"\r\n", b"\n", b""):
                            break
                    break
                parts.append(self.rfile.read(size))
                self.rfile.read(2)
            return b"".join(parts)
        length_header = self.headers.get("Content-Length")
        if length_header is None:
            return b""
        try:
            length = int(length_header)
        except ValueError:
            raise ValueError("invalid content length")
        if length <= 0:
            return b""
        return self.rfile.read(length)

    def _path(self):
        return urlsplit(self.path).path

    def _increment_amount(self, body):
        if not body:
            return 1
        try:
            payload = json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise ValueError("invalid json")
        if not isinstance(payload, dict):
            raise ValueError("body must be an object")
        if "by" not in payload:
            return 1
        amount = payload["by"]
        if (
            not isinstance(amount, int)
            or isinstance(amount, bool)
            or amount < 1
        ):
            raise ValueError("by must be an integer of 1 or more")
        return amount

    def do_GET(self):
        path = self._path()
        if path == "/health":
            self._send_json(200, {"status": "ok"})
        elif path == "/counter":
            self._send_json(200, {"value": self.counter.get()})
        elif path == "/":
            page = INDEX_TEMPLATE.replace("__COUNTER_VALUE__", str(self.counter.get()))
            self._send_html(200, page)
        else:
            self._send_json(404, {"error": "not found"})

    def do_POST(self):
        path = self._path()
        try:
            body = self._read_body()
        except ValueError as exc:
            self._send_json(400, {"error": str(exc)})
            return
        if path == "/counter/increment":
            try:
                amount = self._increment_amount(body)
            except ValueError as exc:
                self._send_json(400, {"error": str(exc)})
                return
            self._send_json(200, {"value": self.counter.increment(amount)})
        elif path == "/_test/reset":
            try:
                payload = json.loads(body.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                self._send_json(400, {"error": "invalid json"})
                return
            if not isinstance(payload, dict):
                self._send_json(400, {"error": "body must be an object"})
                return
            value = payload.get("value")
            if (
                not isinstance(value, int)
                or isinstance(value, bool)
                or not (0 <= value <= 1_000_000)
            ):
                self._send_json(
                    400,
                    {"error": "value must be an integer between 0 and 1000000"},
                )
                return
            self.counter.reset(value)
            self._send_empty(204)
        else:
            self._send_json(404, {"error": "not found"})

    def _method_not_allowed(self):
        self.close_connection = True
        self._send_json(405, {"error": "method not allowed"})

    do_PUT = _method_not_allowed
    do_DELETE = _method_not_allowed
    do_PATCH = _method_not_allowed
    do_OPTIONS = _method_not_allowed


def main():
    port = int(os.environ.get("PORT", "8080"))
    Handler.counter = Counter()
    server = BurstHTTPServer(("0.0.0.0", port), Handler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
