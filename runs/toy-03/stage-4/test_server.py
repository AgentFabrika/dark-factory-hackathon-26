import http.client
import json
import os
import socket
import subprocess
import sys
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser

STAGE_DIR = os.path.dirname(os.path.abspath(__file__))
SERVER = os.path.join(STAGE_DIR, "server.py")

VOID_TAGS = {
    "area",
    "base",
    "br",
    "col",
    "embed",
    "hr",
    "img",
    "input",
    "link",
    "meta",
    "param",
    "source",
    "track",
    "wbr",
}


class TestIdParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.open_records = []
        self.records = []
        self.attributes = []

    def handle_starttag(self, tag, attrs):
        attrs_dict = dict(attrs)
        self.attributes.append((tag, attrs_dict))
        record = None
        testid = attrs_dict.get("data-testid")
        if testid is not None:
            record = {"tag": tag, "testid": testid, "text": ""}
            self.records.append(record)
        if tag not in VOID_TAGS:
            self.open_records.append(record)

    def handle_startendtag(self, tag, attrs):
        self.attributes.append((tag, dict(attrs)))

    def handle_endtag(self, tag):
        if self.open_records:
            self.open_records.pop()

    def handle_data(self, data):
        for record in self.open_records:
            if record is not None:
                record["text"] += data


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

    def reset_value(self, value):
        status, _, body = self.server.request(
            "POST",
            "/_test/reset",
            body=json.dumps({"value": value}).encode(),
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(status, 204)
        self.assertEqual(body, b"")

    def get_page(self):
        status, headers, body = self.server.request("GET", "/")
        self.assertEqual(status, 200)
        self.assertTrue(
            headers.get("Content-Type", "").startswith("text/html"),
            headers.get("Content-Type"),
        )
        return headers, body.decode("utf-8")

    def parse_page(self, html):
        parser = TestIdParser()
        parser.feed(html)
        parser.close()
        return parser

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
            self.reset_value(seeded)
            self.assertEqual(self.get_json("/counter"), {"value": seeded})

    def test_reset_with_zero(self):
        self.server.request("POST", "/counter/increment")
        self.reset_value(0)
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
        self.reset_value(100)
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

    def assert_twenty_client_burst(self, seed):
        clients = 20
        self.reset_value(seed)
        barrier = threading.Barrier(clients)

        def increment_once():
            barrier.wait()
            return self.server.request("POST", "/counter/increment")

        with ThreadPoolExecutor(max_workers=clients) as pool:
            futures = [pool.submit(increment_once) for _ in range(clients)]
            results = [future.result() for future in futures]
        statuses = [status for status, _, _ in results]
        self.assertEqual(statuses, [200] * clients)
        values = sorted(json.loads(body)["value"] for _, _, body in results)
        self.assertEqual(values, list(range(seed + 1, seed + clients + 1)))
        self.assertEqual(self.get_json("/counter"), {"value": seed + clients})

    def test_twenty_client_bursts_from_zero(self):
        for _ in range(3):
            self.assert_twenty_client_burst(0)

    def test_twenty_client_bursts_from_nonzero_seed(self):
        for _ in range(3):
            self.assert_twenty_client_burst(7)

    def test_twenty_client_accumulating_bursts_from_zero(self):
        for round_index in range(3):
            self.assert_twenty_client_burst(round_index * 20)

    def test_twenty_client_accumulating_bursts_from_nonzero_seed(self):
        for round_index in range(3):
            self.assert_twenty_client_burst(7 + round_index * 20)

    def test_increment_by_amount_and_defaults(self):
        self.reset_value(7)
        status, headers, body = self.server.request(
            "POST",
            "/counter/increment",
            body=b'{"by":5}',
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(status, 200)
        self.assertEqual(headers.get("Content-Type"), "application/json")
        self.assertEqual(json.loads(body), {"value": 12})
        self.assertEqual(self.get_json("/counter"), {"value": 12})
        expected = [13, 14, 15, 16]
        for request_body in (None, b"", b"{}", b'{"by":1}'):
            status, _, body = self.server.request(
                "POST", "/counter/increment", body=request_body
            )
            self.assertEqual(status, 200)
            self.assertEqual(json.loads(body), {"value": expected.pop(0)})

    def test_invalid_by_returns_400_and_changes_nothing(self):
        self.reset_value(7)
        invalid_bodies = (
            b'{"by":0}',
            b'{"by":-1}',
            b'{"by":"5"}',
            b'{"by":1.5}',
            b'{"by":true}',
            b'{"by":null}',
            b"not json",
            b"[]",
        )
        for request_body in invalid_bodies:
            status, _, _ = self.server.request(
                "POST",
                "/counter/increment",
                body=request_body,
                headers={"Content-Type": "application/json"},
            )
            self.assertEqual(status, 400, request_body)
            self.assertEqual(self.get_json("/counter"), {"value": 7})
        status, _, body = self.server.request(
            "POST",
            "/counter/increment",
            body=b'{"by":3}',
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body), {"value": 10})

    def assert_twenty_client_amount_burst(self, seed):
        clients = 20
        self.reset_value(seed)
        barrier = threading.Barrier(clients)

        def increment_by_once(amount):
            barrier.wait()
            return amount, self.server.request(
                "POST",
                "/counter/increment",
                body=json.dumps({"by": amount}).encode(),
                headers={"Content-Type": "application/json"},
            )

        with ThreadPoolExecutor(max_workers=clients) as pool:
            futures = [
                pool.submit(increment_by_once, amount)
                for amount in range(1, clients + 1)
            ]
            results = [future.result() for future in futures]
        self.assertTrue(all(status == 200 for _, (status, _, _) in results))
        returned = sorted(
            json.loads(body)["value"] for _, (_, _, body) in results
        )
        self.assertEqual(len(set(returned)), clients)
        differences = [returned[0] - seed]
        differences.extend(
            returned[index + 1] - returned[index]
            for index in range(clients - 1)
        )
        self.assertEqual(sorted(differences), list(range(1, clients + 1)))
        self.assertEqual(
            self.get_json("/counter"), {"value": seed + clients * (clients + 1) // 2}
        )

    def test_twenty_client_amount_bursts_from_zero(self):
        for _ in range(3):
            self.assert_twenty_client_amount_burst(0)

    def test_twenty_client_amount_bursts_from_nonzero_seed(self):
        for _ in range(3):
            self.assert_twenty_client_amount_burst(7)

    def test_twenty_client_amount_bursts_accumulating(self):
        for round_index in range(3):
            self.assert_twenty_client_amount_burst(round_index * 210)

    def test_unknown_route_returns_404(self):
        status, _, _ = self.server.request("GET", "/missing")
        self.assertEqual(status, 404)

    def test_invalid_reset_does_not_change_value(self):
        self.reset_value(5)
        status, _, _ = self.server.request(
            "POST",
            "/_test/reset",
            body=b'{"value":"bad"}',
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(status, 400)
        self.assertEqual(self.get_json("/counter"), {"value": 5})

    def test_root_serves_required_testid_elements(self):
        _, html = self.get_page()
        parser = self.parse_page(html)
        value_records = [
            record for record in parser.records if record["testid"] == "counter-value"
        ]
        button_records = [
            record
            for record in parser.records
            if record["testid"] == "increment-button"
        ]
        self.assertEqual(len(value_records), 1)
        self.assertEqual(len(button_records), 1)
        self.assertEqual(button_records[0]["tag"], "button")

    def test_root_page_uses_only_local_assets(self):
        _, html = self.get_page()
        parser = self.parse_page(html)
        for tag, attrs in parser.attributes:
            for name in ("src", "href"):
                value = attrs.get(name)
                if value:
                    self.assertFalse(
                        value.startswith("http://")
                        or value.startswith("https://")
                        or value.startswith("//"),
                        f"external asset reference in <{tag} {name}={value}>",
                    )
        self.assertNotIn("http://", html)
        self.assertNotIn("https://", html)


if __name__ == "__main__":
    unittest.main(verbosity=2)
