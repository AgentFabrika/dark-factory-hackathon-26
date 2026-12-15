import http.client
import json
import os
import socket
import subprocess
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor

STAGE_DIR = os.path.dirname(os.path.abspath(__file__))
SERVER = os.path.join(STAGE_DIR, "server.py")


def free_port():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class ServerProcess:
    def __init__(self):
        self.port = free_port()
        env = dict(os.environ)
        env["PORT"] = str(self.port)
        self.proc = subprocess.Popen(
            [sys.executable, SERVER],
            cwd=STAGE_DIR,
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
        )
        self._wait_ready()

    def _wait_ready(self):
        deadline = 10.0
        import time

        start = time.monotonic()
        while time.monotonic() - start < deadline:
            if self.proc.poll() is not None:
                stderr = self.proc.stderr.read().decode("utf-8", "replace")
                raise RuntimeError(f"server exited early: {stderr}")
            try:
                status, _, body = self.request("GET", "/health")
                if status == 200 and json.loads(body) == {"status": "ok"}:
                    return
            except OSError:
                pass
            time.sleep(0.05)
        raise RuntimeError("server did not become healthy")

    def request(self, method, path, body=None, headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        try:
            conn.request(method, path, body=body, headers=headers or {})
            resp = conn.getresponse()
            data = resp.read()
            return resp.status, dict(resp.getheaders()), data
        finally:
            conn.close()

    def close(self):
        if self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait(timeout=5)
        if self.proc.stderr is not None:
            self.proc.stderr.close()


class ServerTests(unittest.TestCase):
    def setUp(self):
        self.server = ServerProcess()

    def tearDown(self):
        self.server.close()

    def get_json(self, path):
        status, headers, body = self.server.request("GET", path)
        self.assertEqual(status, 200)
        self.assertEqual(headers.get("Content-Type"), "application/json")
        return json.loads(body)

    def test_health_and_initial_counter(self):
        self.assertEqual(self.get_json("/health"), {"status": "ok"})
        self.assertEqual(self.get_json("/counter"), {"value": 0})

    def test_counter_read_does_not_change_value(self):
        self.assertEqual(self.get_json("/counter"), {"value": 0})
        self.assertEqual(self.get_json("/counter"), {"value": 0})

    def test_increment_with_empty_and_object_bodies(self):
        status, headers, body = self.server.request("POST", "/counter/increment")
        self.assertEqual(status, 200)
        self.assertEqual(headers.get("Content-Type"), "application/json")
        self.assertEqual(json.loads(body), {"value": 1})

        status, headers, body = self.server.request(
            "POST",
            "/counter/increment",
            body=b"{}",
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(status, 200)
        self.assertEqual(headers.get("Content-Type"), "application/json")
        self.assertEqual(json.loads(body), {"value": 2})

        self.assertEqual(self.get_json("/counter"), {"value": 2})

    def test_reset_is_synchronous_and_replaces_state(self):
        status, headers, body = self.server.request(
            "POST",
            "/_test/reset",
            body=b'{"value":7}',
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(status, 204)
        self.assertEqual(body, b"")

        self.assertEqual(self.get_json("/counter"), {"value": 7})

        status, _, body = self.server.request("POST", "/counter/increment")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body), {"value": 8})

        status, _, body = self.server.request("POST", "/counter/increment")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body), {"value": 9})

        self.assertEqual(self.get_json("/counter"), {"value": 9})

    def test_repeated_resets_leave_no_earlier_state(self):
        for seeded in (0, 1_000_000, 42, 0):
            status, _, body = self.server.request(
                "POST",
                "/_test/reset",
                body=json.dumps({"value": seeded}).encode(),
                headers={"Content-Type": "application/json"},
            )
            self.assertEqual(status, 204)
            self.assertEqual(body, b"")
            self.assertEqual(self.get_json("/counter"), {"value": seeded})

    def test_reset_with_zero(self):
        self.server.request("POST", "/counter/increment")
        status, _, body = self.server.request(
            "POST",
            "/_test/reset",
            body=b'{"value":0}',
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(status, 204)
        self.assertEqual(body, b"")
        self.assertEqual(self.get_json("/counter"), {"value": 0})

    def test_concurrent_increments_are_atomic(self):
        total = 200
        with ThreadPoolExecutor(max_workers=20) as pool:
            futures = [
                pool.submit(self.server.request, "POST", "/counter/increment")
                for _ in range(total)
            ]
            results = [future.result() for future in futures]
        values = sorted(json.loads(body)["value"] for status, _, body in results)
        self.assertTrue(all(status == 200 for status, _, _ in results))
        self.assertEqual(values, list(range(1, total + 1)))
        self.assertEqual(self.get_json("/counter"), {"value": total})

    def test_reset_waits_for_in_flight_increments(self):
        self.server.request(
            "POST",
            "/_test/reset",
            body=b'{"value":100}',
            headers={"Content-Type": "application/json"},
        )
        with ThreadPoolExecutor(max_workers=10) as pool:
            increments = [
                pool.submit(self.server.request, "POST", "/counter/increment")
                for _ in range(50)
            ]
            results = [future.result() for future in increments]
        final = self.get_json("/counter")["value"]
        self.assertEqual(final, 150)
        self.assertEqual(
            sorted(json.loads(body)["value"] for _, _, body in results),
            list(range(101, 151)),
        )

    def test_unknown_route_returns_404(self):
        status, _, _ = self.server.request("GET", "/missing")
        self.assertEqual(status, 404)

    def test_invalid_reset_does_not_change_value(self):
        self.server.request(
            "POST",
            "/_test/reset",
            body=b'{"value":5}',
            headers={"Content-Type": "application/json"},
        )
        status, _, _ = self.server.request(
            "POST",
            "/_test/reset",
            body=b'{"value":"bad"}',
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(status, 400)
        self.assertEqual(self.get_json("/counter"), {"value": 5})


if __name__ == "__main__":
    unittest.main(verbosity=2)
