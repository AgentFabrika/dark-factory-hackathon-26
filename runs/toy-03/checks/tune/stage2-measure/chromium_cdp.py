import base64
import json
import os
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import time
import urllib.request
from urllib.parse import urlparse

CHROME = "/home/lab/.cache/ms-playwright/chromium-1243/chrome-linux64/chrome"


def free_port():
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    return port


class WebSocketConnection:
    def __init__(self, url):
        parsed = urlparse(url)
        host = parsed.hostname or "127.0.0.1"
        port = parsed.port or 80
        path = parsed.path or "/"
        if parsed.query:
            path += "?" + parsed.query
        self.sock = socket.create_connection((host, port), timeout=20)
        self.buffer = b""
        key = base64.b64encode(os.urandom(16)).decode("ascii")
        request = (
            f"GET {path} HTTP/1.1\r\n"
            f"Host: {host}:{port}\r\n"
            "Upgrade: websocket\r\n"
            "Connection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {key}\r\n"
            "Sec-WebSocket-Version: 13\r\n"
            "\r\n"
        )
        self.sock.sendall(request.encode("ascii"))
        header = b""
        while b"\r\n\r\n" not in header:
            chunk = self.sock.recv(4096)
            if not chunk:
                raise RuntimeError("websocket handshake closed")
            header += chunk
        head, rest = header.split(b"\r\n\r\n", 1)
        if b"101" not in head.split(b"\r\n", 1)[0]:
            raise RuntimeError("websocket handshake failed: " + head.decode("utf-8", "replace"))
        self.buffer = rest

    def _read_exact(self, count):
        while len(self.buffer) < count:
            chunk = self.sock.recv(max(4096, count - len(self.buffer)))
            if not chunk:
                raise ConnectionError("websocket closed")
            self.buffer += chunk
        data = self.buffer[:count]
        self.buffer = self.buffer[count:]
        return data

    def _send_frame(self, opcode, payload):
        first = 0x80 | (opcode & 0x0F)
        length = len(payload)
        header = bytearray([first])
        if length < 126:
            header.append(0x80 | length)
        elif length < 65536:
            header.append(0x80 | 126)
            header.extend(struct.pack("!H", length))
        else:
            header.append(0x80 | 127)
            header.extend(struct.pack("!Q", length))
        mask = os.urandom(4)
        header.extend(mask)
        masked = bytes(byte ^ mask[index % 4] for index, byte in enumerate(payload))
        self.sock.sendall(bytes(header) + masked)

    def send_text(self, text):
        self._send_frame(1, text.encode("utf-8"))

    def recv_message(self):
        fragments = []
        message_opcode = None
        while True:
            header = self._read_exact(2)
            finalized = bool(header[0] & 0x80)
            opcode = header[0] & 0x0F
            masked = bool(header[1] & 0x80)
            length = header[1] & 0x7F
            if length == 126:
                length = struct.unpack("!H", self._read_exact(2))[0]
            elif length == 127:
                length = struct.unpack("!Q", self._read_exact(8))[0]
            mask = self._read_exact(4) if masked else None
            payload = self._read_exact(length)
            if mask:
                payload = bytes(
                    byte ^ mask[index % 4] for index, byte in enumerate(payload)
                )
            if opcode == 9:
                self._send_frame(10, payload)
                continue
            if opcode == 10:
                continue
            if opcode == 8:
                raise ConnectionError("websocket close frame")
            if opcode in (1, 2):
                fragments = [payload]
                message_opcode = opcode
            elif opcode == 0:
                fragments.append(payload)
            if finalized:
                return message_opcode or 1, b"".join(fragments)

    def close(self):
        try:
            self.sock.close()
        except Exception:
            pass


class CDP:
    def __init__(self, ws_url):
        self.ws = WebSocketConnection(ws_url)
        self.next_id = 0
        self.events = []

    def _read_message(self, timeout):
        self.ws.sock.settimeout(timeout)
        opcode, data = self.ws.recv_message()
        return json.loads(data.decode("utf-8"))

    def call(self, method, params=None, timeout=20):
        self.next_id += 1
        message_id = self.next_id
        payload = {"id": message_id, "method": method, "params": params or {}}
        self.ws.send_text(json.dumps(payload))
        deadline = time.time() + timeout
        while time.time() < deadline:
            remaining = max(0.05, deadline - time.time())
            message = self._read_message(remaining)
            if message.get("id") == message_id:
                if "error" in message:
                    raise RuntimeError(f"{method} failed: {message['error']}")
                return message.get("result", {})
            if "method" in message:
                self.events.append(message)
        raise TimeoutError(f"{method} timed out")

    def wait_event(self, method, timeout=20):
        for index, event in enumerate(self.events):
            if event.get("method") == method:
                self.events.pop(index)
                return event.get("params", {})
        deadline = time.time() + timeout
        while time.time() < deadline:
            remaining = max(0.05, deadline - time.time())
            message = self._read_message(remaining)
            if message.get("method") == method:
                return message.get("params", {})
            if "method" in message:
                self.events.append(message)
        raise TimeoutError(f"event {method} timed out")

    def evaluate(self, expression, await_promise=True, timeout=15):
        result = self.call(
            "Runtime.evaluate",
            {
                "expression": expression,
                "awaitPromise": await_promise,
                "returnByValue": True,
                "userGesture": True,
            },
            timeout=timeout,
        )
        if "exceptionDetails" in result:
            raise RuntimeError(
                "JS exception: " + json.dumps(result["exceptionDetails"])
            )
        return result.get("result", {}).get("value")


class Browser:
    def __init__(self):
        self.port = free_port()
        self.profile = tempfile.mkdtemp(prefix="r3tune-chrome-")
        arguments = [
            CHROME,
            "--headless=new",
            "--no-sandbox",
            "--disable-gpu",
            "--disable-dev-shm-usage",
            "--hide-scrollbars",
            "--remote-allow-origins=*",
            f"--remote-debugging-port={self.port}",
            f"--user-data-dir={self.profile}",
            "about:blank",
        ]
        environment = dict(os.environ)
        environment["HOME"] = self.profile
        self.process = subprocess.Popen(
            arguments,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            env=environment,
        )
        ws_url = None
        deadline = time.time() + 20
        while time.time() < deadline:
            try:
                with urllib.request.urlopen(
                    f"http://127.0.0.1:{self.port}/json/list", timeout=1
                ) as response:
                    targets = json.load(response)
                for target in targets:
                    if target.get("type") == "page" and target.get(
                        "webSocketDebuggerUrl"
                    ):
                        ws_url = target["webSocketDebuggerUrl"]
                        break
                if ws_url:
                    break
            except Exception:
                pass
            time.sleep(0.05)
        if not ws_url:
            self.close()
            raise RuntimeError("Chrome page target did not start")
        self.cdp = CDP(ws_url)
        self.cdp.call("Page.enable")
        self.cdp.call("Runtime.enable")

    def goto(self, url, timeout=20):
        self.cdp.events = []
        self.cdp.call("Page.navigate", {"url": url}, timeout=timeout)
        self.cdp.wait_event("Page.loadEventFired", timeout=timeout)

    def close(self):
        try:
            if hasattr(self, "cdp"):
                self.cdp.ws.close()
        except Exception:
            pass
        try:
            if hasattr(self, "process") and self.process.poll() is None:
                self.process.terminate()
                try:
                    self.process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    self.process.kill()
                    self.process.wait(timeout=5)
        except Exception:
            pass
        try:
            shutil.rmtree(self.profile, ignore_errors=True)
        except Exception:
            pass


if __name__ == "__main__":
    browser = Browser()
    try:
        browser.goto(
            "data:text/html,<button id='b' onclick=\"document.title='clicked'\">go</button>"
        )
        print("title_before", browser.cdp.evaluate("document.title"))
        browser.cdp.evaluate("document.querySelector('#b').click()")
        print("title_after", browser.cdp.evaluate("document.title"))
    finally:
        browser.close()
