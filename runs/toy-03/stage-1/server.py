import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

from counter import Counter


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    counter = None

    def log_message(self, format, *args):
        pass

    def _send_json(self, status, payload):
        body = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_empty(self, status):
        self.send_response(status)
        self.send_header("Content-Length", "0")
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

    def do_GET(self):
        path = self._path()
        if path == "/health":
            self._send_json(200, {"status": "ok"})
        elif path == "/counter":
            self._send_json(200, {"value": self.counter.get()})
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
            self._send_json(200, {"value": self.counter.increment()})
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
    server = ThreadingHTTPServer(("0.0.0.0", port), Handler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
