#!/usr/bin/env python3
"""Self-test for amount-aware bursts: locked reference passes, racy reference fails."""
import argparse
import json
import os
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probe_burst  # noqa: E402


class LockedCounter:
    def __init__(self):
        self._value = 0
        self._lock = threading.Lock()

    def get(self):
        with self._lock:
            return self._value

    def increment(self, by=1):
        with self._lock:
            self._value += by
            return self._value

    def reset(self, value):
        with self._lock:
            self._value = value


class RacyCounter:
    def __init__(self):
        self._value = 0

    def get(self):
        return self._value

    def increment(self, by=1):
        value = self._value
        time.sleep(0.003)
        self._value = value + by
        return self._value

    def reset(self, value):
        self._value = value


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
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _send_empty(self, status):
        self.send_response(status)
        self.send_header("Content-Length", "0")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()

    def _read_body(self):
        length = self.headers.get("Content-Length")
        if not length:
            return b""
        return self.rfile.read(int(length))

    def _by(self):
        raw = self._read_body()
        if not raw:
            return 1
        try:
            payload = json.loads(raw.decode("utf-8"))
        except Exception:
            return None
        if not isinstance(payload, dict):
            return None
        by = payload.get("by", 1)
        if type(by) is not int or by < 1:
            return None
        return by

    def do_GET(self):
        if self.path == "/health":
            self._send_json(200, {"status": "ok"})
        elif self.path == "/counter":
            self._send_json(200, {"value": self.counter.get()})
        else:
            self._send_json(404, {"error": "not found"})

    def do_POST(self):
        if self.path == "/counter/increment":
            by = self._by()
            if by is None:
                self._send_json(400, {"error": "invalid by"})
                return
            self._send_json(200, {"value": self.counter.increment(by)})
        elif self.path == "/_test/reset":
            raw = self._read_body()
            try:
                payload = json.loads(raw.decode("utf-8"))
                value = payload["value"]
                if type(value) is not int:
                    raise ValueError("invalid")
            except Exception:
                self._send_json(400, {"error": "invalid"})
                return
            self.counter.reset(value)
            self._send_empty(204)
        else:
            self._send_json(404, {"error": "not found"})


def start_server(counter):
    Handler.counter = counter
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.daemon_threads = True
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, "http://127.0.0.1:%d" % server.server_address[1]


def summarize(result):
    return {"passed": result["passed"], "total": result["total"], "ok": result["ok"],
            "failed_checks": [c for c in result["checks"] if not c["passed"]]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--report", required=True)
    args = ap.parse_args()
    seeds = [0, 7]
    modes = ["reset", "back-to-back"]
    bursts = 3
    clients = 20
    amounts = list(range(1, clients + 1))

    locked_server, locked_base = start_server(LockedCounter())
    try:
        locked = probe_burst.run_suite(locked_base, seeds, bursts, modes, clients, amounts=amounts)
    finally:
        locked_server.shutdown()
        locked_server.server_close()

    racy_server, racy_base = start_server(RacyCounter())
    try:
        racy = probe_burst.run_suite(racy_base, seeds, bursts, modes, clients, amounts=amounts)
    finally:
        racy_server.shutdown()
        racy_server.server_close()

    racy_failure = any(
        ("distinct" in c["name"] or "differ" in c["name"] or "final GET" in c["name"])
        and not c["passed"] for c in racy["checks"])
    out = {
        "amounts": amounts,
        "locked_reference": summarize(locked),
        "racy_reference": summarize(racy),
        "racy_showed_duplicate_or_lost_amount": racy_failure,
        "expected": "locked passes all amount-burst checks; racy fails duplicate or amount-difference checks",
        "ok": bool(locked["ok"] and not racy["ok"] and racy_failure),
    }
    with open(args.report, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
    print("locked: %d/%d ok=%s" % (locked["passed"], locked["total"], locked["ok"]))
    print("racy:   %d/%d ok=%s" % (racy["passed"], racy["total"], racy["ok"]))
    print("SELFTEST %s -> %s" % ("PASS" if out["ok"] else "FAIL", args.report))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
