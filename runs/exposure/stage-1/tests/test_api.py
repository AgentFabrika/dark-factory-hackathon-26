import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

STAGE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class RunningServer:
    def __init__(self, data_dir=None):
        self.data_dir = data_dir or tempfile.mkdtemp(prefix="exposure-test-")
        self.owns_dir = data_dir is None
        self.port = free_port()
        self.proc = None
        self.base = f"http://127.0.0.1:{self.port}"

    def start(self):
        env = os.environ.copy()
        env["PORT"] = str(self.port)
        env["DATA_DIR"] = self.data_dir
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        self.proc = subprocess.Popen(
            [sys.executable, "app.py"], cwd=STAGE_DIR, env=env,
            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
        )
        deadline = time.time() + 10
        while time.time() < deadline:
            try:
                with urllib.request.urlopen(self.base + "/health", timeout=0.3) as resp:
                    if resp.status == 200:
                        return self
            except Exception:
                if self.proc.poll() is not None:
                    err = self.proc.stderr.read().decode()[-1000:]
                    raise RuntimeError("server exited early: " + err)
                time.sleep(0.05)
        raise RuntimeError("server did not become healthy")

    def stop(self, kill=False):
        if self.proc is None:
            return
        if self.proc.poll() is None:
            if kill:
                self.proc.kill()
            else:
                self.proc.terminate()
            try:
                self.proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait(timeout=3)
        stderr = self.proc.stderr.read().decode() if self.proc.stderr else ""
        if self.proc.stderr is not None:
            self.proc.stderr.close()
        self.proc = None
        if stderr.strip():
            raise RuntimeError("server stderr: " + stderr[-1000:])

    def cleanup(self):
        self.stop()
        if self.owns_dir:
            shutil.rmtree(self.data_dir, ignore_errors=True)

    def request(self, method, path, body=None, token=None, key=None, raw_body=None,
                headers=None):
        data = None
        hdrs = dict(headers or {})
        if raw_body is not None:
            data = raw_body
            hdrs.setdefault("Content-Type", "application/json")
        elif body is not None:
            data = json.dumps(body).encode("utf-8")
            hdrs["Content-Type"] = "application/json"
        if token is not None:
            hdrs["Authorization"] = "Bearer " + token
        if key is not None:
            hdrs["Idempotency-Key"] = key
        req = urllib.request.Request(self.base + path, data=data, headers=hdrs,
                                     method=method)
        try:
            with urllib.request.urlopen(req, timeout=5) as resp:
                raw = resp.read()
                payload = json.loads(raw.decode()) if raw else None
                return resp.status, payload
        except urllib.error.HTTPError as exc:
            raw = exc.read()
            payload = json.loads(raw.decode()) if raw else None
            return exc.code, payload

    def post(self, path, token, body, key):
        return self.request("POST", path, body=body, token=token, key=key)

    def reset(self, body):
        status, _ = self.request("POST", "/_test/reset", body=body)
        assert status == 204, status


RESET = {
    "teams": [{"team_id": "t1", "token": "team-1"},
              {"team_id": "t2", "token": "team-2"}],
    "deployments": [
        {"deployment_id": "d1", "team_id": "t1", "criticality": 3, "windows": [0, 3]},
        {"deployment_id": "d2", "team_id": "t2", "criticality": 5, "windows": [1, 2]},
    ],
    "feed_token": "feed-token",
    "scanner_token": "scanner-token",
    "ops_token": "ops-token",
}


class ExposureApiTests(unittest.TestCase):
    def setUp(self):
        self.server = RunningServer().start()
        self.server.reset(RESET)

    def tearDown(self):
        self.server.cleanup()

    def test_reset_validation_auth_and_error_shape(self):
        bad_bodies = [
            {},
            {**RESET, "extra": 1},
            {**RESET, "teams": [{"team_id": "t1"}]},
            {**RESET, "teams": [{"team_id": "t1", "token": "x"}],
             "deployments": [{"deployment_id": "d1", "team_id": "missing",
                              "criticality": 3, "windows": [0]}],
             "feed_token": "f", "scanner_token": "s", "ops_token": "o"},
            {**RESET, "feed_token": "same", "scanner_token": "same"},
            {**RESET, "teams": [], "deployments": [], "feed_token": "",
             "scanner_token": "s", "ops_token": "o"},
            {**RESET, "teams": [{"team_id": "t1", "token": "a"}],
             "deployments": [{"deployment_id": "d1", "team_id": "t1",
                              "criticality": 6, "windows": [0]}]},
            {**RESET, "teams": [{"team_id": "t1", "token": "a"}],
             "deployments": [{"deployment_id": "d1", "team_id": "t1",
                              "criticality": 3, "windows": [0, 0]}]},
        ]
        for body in bad_bodies:
            status, payload = self.server.request("POST", "/_test/reset", body=body)
            self.assertEqual(status, 422, body)
            self.assertEqual(payload["error"]["code"], "validation_failed")
        # State from setUp is untouched by the rejected resets.
        status, payload = self.server.request("GET", "/deployments/d1",
                                              token=RESET["ops_token"])
        self.assertEqual(status, 200)

        status, payload = self.server.request("GET", "/exposures")
        self.assertEqual(status, 401)
        self.assertEqual(payload["error"]["code"], "unauthenticated")
        status, payload = self.server.request("GET", "/exposures", token="nope")
        self.assertEqual(status, 401)
        status, payload = self.server.request("GET", "/deployments/d1",
                                              token=RESET["feed_token"])
        self.assertEqual(status, 403)
        self.assertEqual(payload["error"]["code"], "forbidden")
        # Another team's deployment is 404, not 403.
        status, payload = self.server.request("GET", "/deployments/d1", token="team-2")
        self.assertEqual(status, 404)
        self.assertEqual(payload["error"]["code"], "not_found")
        # Teams see only their own exposures.
        status, payload = self.server.request("GET", "/exposures", token="team-1")
        self.assertEqual(status, 200)
        self.assertEqual(payload, {"exposures": [], "has_more": False})

    def test_exposures_summary_exploit_changes_and_validation_order(self):
        feed, scanner, ops = (RESET["feed_token"], RESET["scanner_token"],
                              RESET["ops_token"])
        status, _ = self.server.post("/releases", feed,
                                     {"package": "libz", "version": "1.0.0", "day": 0}, "r1")
        self.assertEqual(status, 201)
        status, _ = self.server.post("/releases", feed,
                                     {"package": "libz", "version": "1.2.0", "day": 0}, "r2")
        self.assertEqual(status, 201)
        status, _ = self.server.post(
            "/releases", feed, {"package": "libz", "version": "1.0.0", "day": 0}, "r3")
        self.assertEqual(status, 409)
        # Unknown path id is checked before body validation.
        status, _ = self.server.post("/deployments/unknown/scans", scanner,
                                     {"day": "bad"}, "s0")
        self.assertEqual(status, 404)
        status, _ = self.server.post("/deployments/d1/scans", ops,
                                     {"day": "bad"}, "s1")
        self.assertEqual(status, 403)
        # Unknown release is checked after body validation.
        status, _ = self.server.post(
            "/deployments/d1/scans", scanner,
            {"day": 0, "packages": [{"package": "libz", "version": "9.9.9"}]}, "s2")
        self.assertEqual(status, 409)
        self.assertEqual(self.server.post(
            "/deployments/d1/scans", scanner,
            {"day": 0, "packages": [{"package": "libz", "version": "1.0.0"},
                                    {"package": "libz", "version": "1.0.0"}]}, "s3")[0], 422)
        # Advisory publication opens an exposure on its publication day.
        status, adv = self.server.post(
            "/advisories", feed,
            {"advisory_id": "A1", "package": "libz",
             "ranges": [{"introduced": "1.0.0", "fixed": "1.2.0"}],
             "severity": 75, "likelihood": 120, "day": 0}, "a1")
        self.assertEqual(status, 201)
        self.assertEqual(adv["advisory"]["published_day"], 0)
        status, dep = self.server.post(
            "/deployments/d1/scans", scanner,
            {"day": 0, "packages": [{"package": "libz", "version": "1.0.0"}]}, "s4")
        self.assertEqual(status, 200)
        self.assertEqual(dep["deployment"]["packages"][0]["package"], "libz")
        status, listing = self.server.request("GET", "/exposures", token=ops)
        self.assertEqual(status, 200)
        self.assertEqual(len(listing["exposures"]), 1)
        exp = listing["exposures"][0]
        self.assertEqual(exp["opened_day"], 0)
        self.assertEqual(exp["fix_by"], 30)
        self.assertFalse(exp["exploited"])
        self.assertFalse(exp["overdue"])
        status, summary = self.server.request("GET", "/summary", token=ops)
        self.assertEqual(summary, {"day": 0, "open_exposures": 1, "overdue": 0,
                                   "exploited_open": 0, "risk": 225})

        # Stale day changes nothing.
        status, payload = self.server.post(
            "/releases", feed, {"package": "libz", "version": "1.3.0", "day": 0}, "r4")
        self.assertEqual(status, 201)
        status, payload = self.server.post(
            "/releases", feed, {"package": "libz", "version": "1.4.0", "day": 0}, "r5")
        self.assertEqual(status, 201)
        status, _ = self.server.post(
            "/deployments/d1/scans", scanner,
            {"day": 4, "packages": [{"package": "libz", "version": "1.0.0"}]}, "s5")
        self.assertEqual(status, 200)

        # Exploited lowers nothing; it raises weight and marks open exposures.
        status, marked = self.server.post("/advisories/A1/exploited", feed,
                                          {"day": 5}, "e1")
        self.assertEqual(status, 200)
        self.assertEqual(marked["advisory"]["exploited_day"], 5)
        self.assertEqual(self.server.post("/advisories/A1/exploited", feed,
                                          {"day": 6}, "e2")[0], 409)
        # Older day refused, highest accepted day unchanged.
        status, payload = self.server.post("/deployments/d1/scans", scanner,
                                           {"day": 4, "packages": []}, "s6")
        self.assertEqual(status, 409)
        self.assertEqual(payload["error"]["code"], "stale_time")

        # Change criticality/windows; existing exposure keeps fix_by and gets new weight.
        status, changed = self.server.request(
            "POST", "/deployments/d1/changes",
            body={"day": 6, "criticality": 5, "windows": [0, 3, 4]}, token=ops, key="c1")
        self.assertEqual(status, 200)
        self.assertEqual(changed["deployment"]["criticality"], 5)
        self.assertEqual(changed["deployment"]["windows"], [0, 3, 4])
        status, listing = self.server.request("GET", "/exposures", token=ops)
        self.assertEqual(listing["exposures"][0]["fix_by"], 30)
        status, summary = self.server.request("GET", "/summary", token=ops)
        self.assertEqual(summary["day"], 6)
        self.assertEqual(summary["risk"], 5 * 75 * 10)

        # Exposure closes on scan day; a later scan reopens it as a new exposure.
        status, _ = self.server.post(
            "/deployments/d1/scans", scanner,
            {"day": 7, "packages": [{"package": "libz", "version": "1.2.0"}]}, "s7")
        self.assertEqual(status, 200)
        status, listing = self.server.request("GET", "/exposures", token=ops)
        self.assertEqual(listing["exposures"], [])
        status, _ = self.server.post(
            "/deployments/d1/scans", scanner,
            {"day": 8, "packages": [{"package": "libz", "version": "1.0.0"}]}, "s8")
        self.assertEqual(status, 200)
        status, listing = self.server.request("GET", "/exposures", token=ops)
        self.assertEqual(listing["exposures"][0]["opened_day"], 8)
        self.assertEqual(listing["exposures"][0]["fix_by"], 38)

    def test_plans_rules_changes_and_pagination(self):
        feed, scanner, ops = (RESET["feed_token"], RESET["scanner_token"],
                              RESET["ops_token"])
        for pkg, versions in (("libz", ["1.0.0", "1.2.0"]),
                              ("liba", ["1.0.0", "1.1.0"])):
            for v in versions:
                self.assertEqual(self.server.post(
                    "/releases", feed, {"package": pkg, "version": v, "day": 0},
                    f"r-{pkg}-{v}")[0], 201)
        self.assertEqual(self.server.post(
            "/advisories", feed,
            {"advisory_id": "A1", "package": "libz",
             "ranges": [{"introduced": "1.0.0", "fixed": "1.2.0"}],
             "severity": 75, "likelihood": 100, "day": 0}, "a1")[0], 201)
        self.assertEqual(self.server.post(
            "/advisories", feed,
            {"advisory_id": "A2", "package": "liba",
             "ranges": [{"introduced": "1.0.0", "fixed": "1.1.0"}],
             "severity": 50, "likelihood": 100, "day": 0}, "a2")[0], 201)
        self.assertEqual(self.server.post(
            "/deployments/d1/scans", scanner,
            {"day": 0, "packages": [{"package": "libz", "version": "1.0.0"}]}, "s1")[0], 200)
        self.assertEqual(self.server.post(
            "/deployments/d2/scans", scanner,
            {"day": 0, "packages": [{"package": "liba", "version": "1.0.0"}]}, "s2")[0], 200)
        # day 0: only d1 is windowed.
        status, plan = self.server.post("/plans", ops, {"day": 0, "slots": 5}, "p0")
        self.assertEqual(status, 201)
        self.assertEqual(plan["plan"]["upgrades"],
                         [{"deployment_id": "d1", "package": "libz", "version": "1.2.0"}])
        # The plan did not change what d1 runs.
        status, dep = self.server.request("GET", "/deployments/d1", token=ops)
        self.assertEqual(dep["deployment"]["packages"][0]["version"], "1.0.0")
        self.assertEqual(self.server.post("/plans", ops, {"day": 0, "slots": 5},
                                          "p0b")[0], 409)
        # day 1: only d2 is windowed.
        status, plan = self.server.post("/plans", ops, {"day": 1, "slots": 5}, "p1")
        self.assertEqual(status, 201)
        self.assertEqual(plan["plan"]["upgrades"],
                         [{"deployment_id": "d2", "package": "liba", "version": "1.1.0"}])
        # Empty slots yields no upgrades.
        status, plan = self.server.post("/plans", ops, {"day": 2, "slots": 0}, "p2")
        self.assertEqual(status, 201)
        self.assertEqual(plan["plan"]["upgrades"], [])
        # Change makes d1 windowed on day 4 and criticality 1.
        self.assertEqual(self.server.request(
            "POST", "/deployments/d1/changes",
            body={"day": 3, "windows": [4], "criticality": 1}, token=ops, key="c1")[0], 200)
        status, plan = self.server.post("/plans", ops, {"day": 4, "slots": 5}, "p4")
        self.assertEqual(status, 201)
        self.assertEqual(plan["plan"]["upgrades"],
                         [{"deployment_id": "d1", "package": "libz", "version": "1.2.0"}])
        # Pagination and validation of exposure queries.
        status, body = self.server.request(
            "GET", "/exposures?limit=1", token=ops)
        self.assertEqual(len(body["exposures"]), 1)
        self.assertTrue(body["has_more"])
        cursor = f"{body['exposures'][0]['deployment_id']}/{body['exposures'][0]['advisory_id']}"
        status, body2 = self.server.request(
            "GET", "/exposures?limit=1&after=" + urllib.parse.quote(cursor), token=ops)
        self.assertEqual(len(body2["exposures"]), 1)
        self.assertFalse(body2["has_more"])
        self.assertNotEqual(body["exposures"][0], body2["exposures"][0])
        for bad in ("limit=0", "limit=501", "limit=x", "after=bad", "after=a/b/c"):
            status, payload = self.server.request("GET", "/exposures?" + bad, token=ops)
            self.assertEqual(status, 422, bad)
            self.assertEqual(payload["error"]["code"], "validation_failed")
        status, _ = self.server.request("GET", "/exposures?deployment_id=missing",
                                        token=ops)
        self.assertEqual(status, 404)
        status, _ = self.server.request("GET", "/exposures?deployment_id=d1",
                                        token="team-2")
        self.assertEqual(status, 404)

    def test_idempotency_tokens_and_crash_restart(self):
        feed, scanner, ops = (RESET["feed_token"], RESET["scanner_token"],
                              RESET["ops_token"])
        status, first = self.server.post(
            "/releases", feed, {"package": "libz", "version": "1.0.0", "day": 0}, "k1")
        self.assertEqual(status, 201)
        status, again = self.server.post(
            "/releases", feed, {"package": "libz", "version": "1.0.0", "day": 0}, "k1")
        self.assertEqual((status, again), (201, first))
        status, reuse = self.server.post(
            "/releases", feed, {"package": "libz", "version": "1.1.0", "day": 0}, "k1")
        self.assertEqual(status, 409)
        self.assertEqual(reuse["error"]["code"], "idempotency_key_reuse")
        status, wrong_path = self.server.post(
            "/advisories", feed,
            {"advisory_id": "A1", "package": "libz",
             "ranges": [{"introduced": "1.0.0", "fixed": "1.2.0"}],
             "severity": 50, "likelihood": 1, "day": 0}, "k1")
        self.assertEqual(status, 409)
        self.assertEqual(wrong_path["error"]["code"], "idempotency_key_reuse")
        # Missing/overlong key.
        status, _ = self.server.request(
            "POST", "/releases", token=feed,
            body={"package": "libz", "version": "1.1.0", "day": 0})
        self.assertEqual(status, 422)
        status, _ = self.server.request(
            "POST", "/releases", token=feed,
            body={"package": "libz", "version": "1.1.0", "day": 0},
            headers={"Idempotency-Key": "x" * 201})
        self.assertEqual(status, 422)

        # A refusal is remembered too.
        status, refusal = self.server.post(
            "/releases", feed, {"package": "libz", "version": "1.0.0", "day": 0}, "k2")
        self.assertEqual(status, 409)
        self.assertEqual(refusal["error"]["code"], "already_released")
        # Advance the accepted day, then an old key still replays before stale_time.
        self.assertEqual(self.server.post(
            "/deployments/d1/scans", scanner,
            {"day": 5, "packages": [{"package": "libz", "version": "1.0.0"}]}, "s1")[0], 200)
        status, replay_old = self.server.post(
            "/releases", feed, {"package": "libz", "version": "1.0.0", "day": 0}, "k1")
        self.assertEqual((status, replay_old), (201, first))
        status, replay_refusal = self.server.post(
            "/releases", feed, {"package": "libz", "version": "1.0.0", "day": 0}, "k2")
        self.assertEqual((status, replay_refusal), (409, refusal))

        # Token rotation: old unknown, new acts as same caller, keys survive rotation.
        new_feed = "feed-token-2"
        status, tok = self.server.post("/tokens", ops,
                                       {"role": "feed", "token": new_feed, "day": 5},
                                       "t1")
        self.assertEqual(status, 200)
        self.assertNotIn(new_feed, json.dumps(tok))
        status, _ = self.server.request("GET", "/exposures", token=feed)
        self.assertEqual(status, 401)
        status, replay = self.server.post(
            "/releases", new_feed, {"package": "libz", "version": "1.0.0", "day": 0}, "k1")
        self.assertEqual((status, replay), (201, first))
        status, _ = self.server.post("/tokens", ops,
                                     {"role": "feed", "token": feed, "day": 5}, "t2")
        self.assertEqual(status, 409)
        status, _ = self.server.post("/tokens", ops,
                                     {"team_id": "missing", "token": "z", "day": 5}, "t3")
        self.assertEqual(status, 404)

        # Export before abrupt kill; then kill -9 and restart on the same data directory.
        status, exported = self.server.request("GET", "/_test/export")
        self.assertEqual(status, 200)
        status, before = self.server.request("GET", "/summary", token=ops)
        self.server.stop(kill=True)
        self.server = RunningServer(data_dir=self.server.data_dir)
        self.server.owns_dir = True
        self.server.start()
        status, after = self.server.request("GET", "/summary", token=ops)
        self.assertEqual(after, before)
        status, replay_after = self.server.post(
            "/releases", new_feed, {"package": "libz", "version": "1.0.0", "day": 0}, "k1")
        self.assertEqual((status, replay_after), (201, first))
        status, exported_after = self.server.request("GET", "/_test/export")
        self.assertEqual(exported_after, exported)

    def test_export_import_and_continuity(self):
        feed, scanner, ops = (RESET["feed_token"], RESET["scanner_token"],
                              RESET["ops_token"])
        for v in ("1.0.0", "1.2.0"):
            self.server.post("/releases", feed,
                             {"package": "libz", "version": v, "day": 0}, "r" + v)
        self.server.post("/advisories", feed,
                         {"advisory_id": "A1", "package": "libz",
                          "ranges": [{"introduced": "1.0.0", "fixed": "1.2.0"}],
                          "severity": 95, "likelihood": 500, "day": 0}, "a1")
        self.server.post("/deployments/d1/scans", scanner,
                         {"day": 0, "packages": [{"package": "libz", "version": "1.0.0"}]},
                         "s1")
        self.server.post("/advisories/A1/exploited", feed, {"day": 2}, "e1")
        self.server.post("/plans", ops, {"day": 2, "slots": 1}, "p2")
        self.server.post("/deployments/d1/scans", scanner,
                         {"day": 3, "packages": [{"package": "libz", "version": "1.2.0"}]},
                         "s2")
        self.server.post("/deployments/d1/scans", scanner,
                         {"day": 4, "packages": [{"package": "libz", "version": "1.0.0"}]},
                         "s3")
        self.server.post("/tokens", ops,
                         {"team_id": "t1", "token": "team-1-new", "day": 4}, "t1")
        status, exported = self.server.request("GET", "/_test/export")
        self.assertEqual(status, 200)
        status, before_summary = self.server.request("GET", "/summary", token=ops)
        status, before_exposures = self.server.request("GET", "/exposures", token=ops)
        other = RunningServer().start()
        try:
            status, payload = other.request("POST", "/_test/import",
                                            body={"not": "export"})
            self.assertEqual(status, 422)
            self.assertEqual(payload["error"]["code"], "validation_failed")
            # Importing a tampered export is rejected and changes nothing.
            tampered = json.loads(json.dumps(exported))
            tampered["payload"]["highest_day"] += 1
            status, _ = other.request("POST", "/_test/import", body=tampered)
            self.assertEqual(status, 422)
            status, _ = other.request("POST", "/_test/import", body=exported)
            self.assertEqual(status, 204)
            self.assertEqual(other.request("GET", "/summary", token=ops)[1],
                             before_summary)
            self.assertEqual(other.request("GET", "/exposures", token=ops)[1],
                             before_exposures)
            self.assertEqual(other.request("GET", "/exposures", token="team-1-new")[1],
                             before_exposures)
            self.assertEqual(other.request("GET", "/exposures", token="team-1")[0], 401)
            status, exported_after = other.request("GET", "/_test/export")
            self.assertEqual(exported_after, exported)
            status, payload = other.post("/plans", ops, {"day": 2, "slots": 1}, "pp")
            self.assertEqual(status, 409)
            self.assertEqual(payload["error"]["code"], "stale_time")
            self.assertEqual(other.post(
                "/advisories/A1/exploited", feed, {"day": 2}, "e1"),
                (200, {"advisory": {"advisory_id": "A1", "package": "libz",
                                    "ranges": [{"introduced": "1.0.0",
                                                "fixed": "1.2.0"}],
                                    "severity": 95, "likelihood": 500,
                                    "published_day": 0, "exploited_day": 2}}))
        finally:
            other.cleanup()

    def test_concurrent_reads_and_writes(self):
        feed, scanner, ops = (RESET["feed_token"], RESET["scanner_token"],
                              RESET["ops_token"])
        def read(_):
            return self.server.request("GET", "/exposures", token=ops)
        with ThreadPoolExecutor(max_workers=50) as pool:
            results = list(pool.map(read, range(50)))
        self.assertTrue(all(status == 200 for status, _ in results))

        def write(i):
            return self.server.post(
                "/releases", feed,
                {"package": f"pkg{i:03d}", "version": "1.0.0", "day": 0}, f"kw{i}")
        started = time.monotonic()
        with ThreadPoolExecutor(max_workers=50) as pool:
            writes = list(pool.map(write, range(50)))
        self.assertLess(time.monotonic() - started, 5.0)
        self.assertTrue(all(status == 201 for status, _ in writes))
        status, exported = self.server.request("GET", "/_test/export")
        self.assertEqual(len(exported["payload"]["releases"]), 50)


if __name__ == "__main__":
    unittest.main(verbosity=2)
