#!/usr/bin/env python3
"""Entry point for the Exposure stage-4 HTTP service."""
from __future__ import annotations

import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from exposure.service import Service, _error_obj, response_json


class ExposureServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True
    request_queue_size = 128


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "Exposure/1.0"
    sys_version = ""

    def log_message(self, format, *args):  # noqa: A002
        return

    def _read_body(self):
        transfer = self.headers.get("Transfer-Encoding", "")
        if "chunked" in transfer.lower():
            chunks = []
            try:
                while True:
                    line = self.rfile.readline()
                    if not line:
                        break
                    size = int(line.split(b";", 1)[0].strip(), 16)
                    if size == 0:
                        while True:
                            trailer = self.rfile.readline()
                            if trailer in (b"\r\n", b"\n", b""):
                                break
                        break
                    chunks.append(self.rfile.read(size))
                    self.rfile.read(2)
            except (ValueError, OSError):
                return b""
            return b"".join(chunks)
        length = self.headers.get("Content-Length")
        if length is None:
            return b""
        try:
            count = int(length)
        except ValueError:
            return b""
        if count <= 0:
            return b""
        return self.rfile.read(count)

    def _serve(self):
        try:
            body = self._read_body()
            try:
                status, payload = self.server.service.dispatch(
                    self.command, self.path, self.headers, body)
            except Exception:
                status, payload = 500, response_json(
                    _error_obj("internal_error", "internal error")).encode("utf-8")
        except (BrokenPipeError, ConnectionResetError):
            return
        try:
            if status == 204:
                self.send_response(204)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            content_type = ("text/html; charset=utf-8"
                            if self.path.split("?", 1)[0] == "/dashboard" and status == 200
                            else "application/json; charset=utf-8")
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
        except (BrokenPipeError, ConnectionResetError):
            return

    do_GET = _serve
    do_POST = _serve
    do_PUT = _serve
    do_DELETE = _serve
    do_PATCH = _serve

    def do_HEAD(self):
        try:
            body = b""
            status, payload = self.server.service.dispatch(
                "GET", self.path, self.headers, body)
        except Exception:
            status, payload = 500, response_json(
                _error_obj("internal_error", "internal error")).encode("utf-8")
        if status == 204:
            self.send_response(204)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        content_type = ("text/html; charset=utf-8"
                        if self.path.split("?", 1)[0] == "/dashboard" and status == 200
                        else "application/json; charset=utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()


class _Server(ExposureServer):
    def __init__(self, address, handler, service):
        self.service = service
        super().__init__(address, handler)


def main():
    port = int(os.environ.get("PORT", "8080"))
    data_dir = os.environ.get("DATA_DIR")
    if not data_dir:
        data_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
    os.makedirs(data_dir, exist_ok=True)
    db_path = os.path.join(data_dir, "exposure.db")
    service = Service(db_path)
    server = _Server(("0.0.0.0", port), Handler, service)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        service.close()


if __name__ == "__main__":
    main()
