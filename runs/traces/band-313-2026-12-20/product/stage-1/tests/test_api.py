"""NXCore integration and spec tests for the Stage 1 Exposure service."""
from __future__ import annotations

import json
import os
import shutil
import tempfile
import threading
import unittest
import urllib.error
import urllib.request

from exposure.server import Handler, Server


def _reset_body():
    return {
        "teams": [
            {"team_id": "t1", "token": "tt1"},
            {"team_id": "t2", "token": "tt2"},
        ],
        "deployments": [
            {"deployment_id": "d1", "team_id": "t1", "criticality": 3,
             "windows": [0, 3]},
            {"deployment_id": "d2", "team_id": "t1", "criticality": 2,
             "windows": [1, 4]},
            {"deployment_id": "d3", "team_id": "t2", "criticality": 5,
             "windows": list(range(7))},
        ],
        "feed_token": "ft",
        "scanner_token": "st",
        "ops_token": "ot",
    }


class Client:
    def __init__(self, port):
        self.base = f"http://127.0.0.1:{port}"

    def call(self, method, path, body=None, token=None, key=None,
             extra_headers=None):
        data = None if body is None else json.dumps(body).encode("utf-8")
        request = urllib.request.Request(self.base + path, data=data,
                                         method=method)
        if body is not None:
            request.add_header("Content-Type", "application/json")
        if token is not None:
            request.add_header("Authorization", "Bearer " + token)
        if key is not None:
            request.add_header("Idempotency-Key", key)
        for name, value in (extra_headers or {}).items():
            request.add_header(name, value)
        try:
            with urllib.request.urlopen(request, timeout=5) as response:
                raw = response.read()
                return response.status, json.loads(raw) if raw else None
        except urllib.error.HTTPError as exc:
            raw = exc.read()
            return exc.code, json.loads(raw) if raw else None

    def reset(self):
        return self.call("POST", "/_test/reset", _reset_body())


class ServiceTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="exposure-test-")
        self.servers = []
        self.start_server()

    def tearDown(self):
        for server in self.servers:
            server.shutdown()
            server.server_close()
        shutil.rmtree(self.dir, ignore_errors=True)

    def start_server(self):
        from exposure.server import App
        app = App(self.dir)
        server = Server(("127.0.0.1", 0), Handler)
        server.app = app
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.servers.append(server)
        self.client = Client(server.server_address[1])
        return server

    def ok(self, status, result, expected):
        self.assertEqual(status, expected, result)
        return result

    def test_health_reset_auth_and_permissions(self):
        status, body = self.client.call("GET", "/health")
        self.assertEqual(status, 200)
        bad = _reset_body()
        bad["deployments"].append(dict(bad["deployments"][0]))
        self.assertEqual(self.client.call("POST", "/_test/reset", bad)[0], 422)
        self.assertEqual(self.client.reset()[0], 204)
        self.assertEqual(self.client.call("GET", "/summary")[0], 401)
        self.assertEqual(
            self.client.call("GET", "/summary", token="nope")[0], 401)
        self.assertEqual(
            self.client.call("GET", "/summary", token="ft")[0], 403)
        self.assertEqual(
            self.client.call("GET", "/deployments/d1", token="tt1")[0], 200)
        self.assertEqual(
            self.client.call("GET", "/deployments/d1", token="tt2")[0], 404)
        self.assertEqual(
            self.client.call("GET", "/deployments/d1", token="st")[0], 403)
        self.assertEqual(
            self.client.call("POST", "/releases",
                             {"package": "p", "version": "1.0.0", "day": 0},
                             token="ot", key="a")[0], 403)

    def test_releases_advisories_and_exposure_lifecycle(self):
        self.client.reset()
        # strict validation and version order
        self.assertEqual(self.client.call(
            "POST", "/releases",
            {"package": "bad_name", "version": "1.0.0", "day": 0},
            token="ft", key="v1")[0], 422)
        self.assertEqual(self.client.call(
            "POST", "/releases",
            {"package": "p", "version": "1.02.0", "day": 0},
            token="ft", key="v2")[0], 422)
        self.assertEqual(self.client.call(
            "POST", "/releases",
            {"package": "p", "version": "1.9.0", "day": 0},
            token="ft", key="r1")[0], 201)
        self.assertEqual(self.client.call(
            "POST", "/releases",
            {"package": "p", "version": "1.10.0", "day": 0},
            token="ft", key="r2")[0], 201)
        # duplicate release refused, and refused response is retried
        dup = self.client.call("POST", "/releases",
                               {"package": "p", "version": "1.9.0", "day": 0},
                               token="ft", key="r3")
        self.assertEqual(dup[0], 409)
        self.assertEqual(dup[1]["error"]["code"], "already_released")
        self.assertEqual(
            self.client.call("POST", "/releases",
                             {"package": "p", "version": "1.9.0", "day": 0},
                             token="ft", key="r3"), dup)
        # advisory published after scan opens exposure; fix_by +30 for 70..89
        self.client.reset()
        self.client.call("POST", "/releases",
                         {"package": "p", "version": "1.9.0", "day": 0},
                         token="ft", key="r1")
        self.client.call("POST", "/releases",
                         {"package": "p", "version": "1.10.0", "day": 0},
                         token="ft", key="r2")
        self.client.call("POST", "/releases",
                         {"package": "p", "version": "2.0.0", "day": 0},
                         token="ft", key="r4")
        self.assertEqual(self.client.call(
            "POST", "/deployments/d1/scans",
            {"day": 1, "packages": [{"package": "p", "version": "1.9.0"}]},
            token="st", key="s1")[0], 200)
        self.assertEqual(self.client.call(
            "POST", "/advisories",
            {"advisory_id": "A1", "package": "p",
             "ranges": [{"introduced": "1.0.0", "fixed": "1.10.0"}],
             "severity": 75, "likelihood": 100, "day": 1},
            token="ft", key="a1")[0], 201)
        rows = self.client.call("GET", "/exposures", token="ot")[1]
        self.assertEqual(len(rows["exposures"]), 1)
        row = rows["exposures"][0]
        self.assertEqual((row["version"], row["opened_day"], row["fix_by"]),
                         ("1.9.0", 1, 31))
        self.assertFalse(row["exploited"])
        self.assertFalse(row["overdue"])
        # team only sees own
        self.assertEqual(len(self.client.call(
            "GET", "/exposures", token="tt2")[1]["exposures"]), 0)
        # scan to still-covered version keeps opened_day and updater version
        self.client.call(
            "POST", "/deployments/d1/scans",
            {"day": 2, "packages": [{"package": "p", "version": "1.9.0"}]},
            token="st", key="s2")
        # scan to fixed version closes it
        self.client.call(
            "POST", "/deployments/d1/scans",
            {"day": 3, "packages": [{"package": "p", "version": "1.10.0"}]},
            token="st", key="s3")
        self.assertEqual(len(self.client.call(
            "GET", "/exposures", token="ot")[1]["exposures"]), 0)
        # scan back into covered version opens a new exposure
        self.client.call(
            "POST", "/deployments/d1/scans",
            {"day": 4, "packages": [{"package": "p", "version": "1.9.0"}]},
            token="st", key="s4")
        rows = self.client.call("GET", "/exposures", token="ot")[1]["exposures"]
        self.assertEqual(rows[0]["opened_day"], 4)
        self.assertEqual(rows[0]["fix_by"], 34)
        # exploited flag and overdue are visible in exposure and summary
        self.assertEqual(self.client.call(
            "POST", "/advisories/A1/exploited", {"day": 5}, token="ft",
            key="e1")[0], 200)
        self.assertEqual(self.client.call(
            "POST", "/advisories/A1/exploited", {"day": 6}, token="ft",
            key="e2")[0], 409)
        self.client.call(
            "POST", "/deployments/d1/scans",
            {"day": 35, "packages": [{"package": "p", "version": "1.9.0"}]},
            token="st", key="s5")
        rows = self.client.call("GET", "/exposures", token="ot")[1]["exposures"]
        self.assertTrue(rows[0]["exploited"])
        self.assertTrue(rows[0]["overdue"])
        summary = self.client.call("GET", "/summary", token="ot")[1]
        self.assertEqual(summary["day"], 35)
        self.assertEqual(summary["exploited_open"], 1)
        self.assertEqual(summary["overdue"], 1)
        # weight = 3 * 75 * 10 * 5
        self.assertEqual(summary["risk"], 11250)

    def test_plan_policy_summary_and_change(self):
        self.client.reset()
        for key, package, version in (
                ("r1", "p", "1.0.0"), ("r2", "p", "1.1.0"),
                ("r3", "p", "1.2.0"), ("r4", "q", "1.0.0"),
                ("r5", "q", "2.0.0")):
            self.client.call("POST", "/releases",
                             {"package": package, "version": version, "day": 0},
                             token="ft", key=key)
        self.client.call(
            "POST", "/deployments/d1/scans",
            {"day": 0, "packages": [
                {"package": "p", "version": "1.0.0"},
                {"package": "q", "version": "1.0.0"}]},
            token="st", key="s1")
        self.client.call(
            "POST", "/deployments/d2/scans",
            {"day": 0, "packages": [{"package": "p", "version": "1.0.0"}]},
            token="st", key="s2")
        # d2 window is [1,4], so day 0 only d1 is windowed
        self.client.call(
            "POST", "/advisories",
            {"advisory_id": "A2", "package": "q",
             "ranges": [{"introduced": "1.0.0", "fixed": "2.0.0"}],
             "severity": 95, "likelihood": 500, "day": 0},
            token="ft", key="a2")
        self.client.call(
            "POST", "/advisories",
            {"advisory_id": "A1", "package": "p",
             "ranges": [{"introduced": "1.0.0", "fixed": "1.2.0"}],
             "severity": 80, "likelihood": 500, "day": 0},
            token="ft", key="a1")
        plan = self.client.call("POST", "/plans", {"day": 0, "slots": 10},
                                token="ot", key="p1")
        self.assertEqual(plan[0], 201)
        upgrades = plan[1]["plan"]["upgrades"]
        self.assertEqual({(u["deployment_id"], u["package"], u["version"])
                          for u in upgrades},
                         {("d1", "p", "1.2.0"), ("d1", "q", "2.0.0")})
        self.assertEqual(self.client.call("POST", "/plans",
                                          {"day": 0, "slots": 1},
                                          token="ot", key="p2")[0], 409)
        # plan changed nothing a deployment runs
        deployment = self.client.call(
            "GET", "/deployments/d1", token="ot")[1]["deployment"]
        self.assertEqual(deployment["packages"][0]["version"], "1.0.0")
        # change criticality/windows and summary weighting
        changed = self.client.call(
            "POST", "/deployments/d1/changes",
            {"day": 0, "criticality": 5, "windows": [0, 6]},
            token="ot", key="c1")
        self.assertEqual(changed[0], 200)
        self.assertEqual(changed[1]["deployment"]["criticality"], 5)
        self.assertEqual(changed[1]["deployment"]["windows"], [0, 6])
        summary = self.client.call("GET", "/summary", token="ot")[1]
        self.assertEqual(summary["open_exposures"], 3)
        # exposures: d1 A1 5*80=400; d1 A2 5*95=475; d2 A1 2*80=160 => 1035
        self.assertEqual(summary["risk"], 1035)

    def test_stale_time_idempotency_and_token_rotation(self):
        self.client.reset()
        # day 5 accepted, then day 4 stale
        self.assertEqual(self.client.call(
            "POST", "/releases", {"package": "p", "version": "1.0.0", "day": 5},
            token="ft", key="r1")[0], 201)
        stale = self.client.call(
            "POST", "/releases", {"package": "p", "version": "1.1.0", "day": 4},
            token="ft", key="r2")
        self.assertEqual(stale[0], 409)
        self.assertEqual(stale[1]["error"]["code"], "stale_time")
        # retry of stale request still returns its first refusal
        self.assertEqual(self.client.call(
            "POST", "/releases", {"package": "p", "version": "1.1.0", "day": 4},
            token="ft", key="r2"), stale)
        # same key different body or path
        self.assertEqual(self.client.call(
            "POST", "/releases", {"package": "p", "version": "1.2.0", "day": 5},
            token="ft", key="r1")[1]["error"]["code"],
            "idempotency_key_reuse")
        self.assertEqual(self.client.call(
            "POST", "/advisories",
            {"advisory_id": "A1", "package": "p",
             "ranges": [{"introduced": "1.0.0", "fixed": "2.0.0"}],
             "severity": 10, "likelihood": 0, "day": 5},
            token="ft", key="r1")[1]["error"]["code"],
            "idempotency_key_reuse")
        # missing/invalid key
        self.assertEqual(self.client.call(
            "POST", "/releases", {"package": "p", "version": "1.2.0", "day": 5},
            token="ft")[0], 422)
        self.assertEqual(self.client.call(
            "POST", "/releases", {"package": "p", "version": "1.2.0", "day": 5},
            token="ft", key="x" * 201)[0], 422)
        # token rotation: old token unknown, new token acts as same caller and
        # keeps its idempotency keys
        new_feed = "ft-new"
        rotated = self.client.call(
            "POST", "/tokens",
            {"role": "feed", "token": new_feed, "day": 5},
            token="ot", key="t1")
        self.assertEqual(rotated, (200, {"token": {"role": "feed", "day": 5}}))
        self.assertEqual(self.client.call(
            "GET", "/summary", token="ft")[0], 401)
        again = self.client.call(
            "POST", "/releases", {"package": "p", "version": "1.0.0", "day": 5},
            token=new_feed, key="r1")
        self.assertEqual(again[0], 201)
        # token taken by any held token
        self.assertEqual(self.client.call(
            "POST", "/tokens", {"role": "feed", "token": "ft", "day": 5},
            token="ot", key="t2")[1]["error"]["code"], "token_taken")
        # team token rotation and old key scoping
        self.assertEqual(self.client.call(
            "POST", "/tokens", {"team_id": "t1", "token": "tt1-new", "day": 5},
            token="ot", key="t3")[0], 200)
        self.assertEqual(self.client.call(
            "GET", "/deployments/d1", token="tt1")[0], 401)
        # unknown team after stale check
        self.assertEqual(self.client.call(
            "POST", "/tokens", {"team_id": "nope", "token": "zz", "day": 5},
            token="ot", key="t4")[0], 404)

    def test_export_import_and_restart_durability(self):
        self.client.reset()
        self.client.call("POST", "/releases",
                         {"package": "p", "version": "1.0.0", "day": 0},
                         token="ft", key="r1")
        self.client.call("POST", "/releases",
                         {"package": "p", "version": "2.0.0", "day": 0},
                         token="ft", key="r2")
        self.client.call(
            "POST", "/deployments/d1/scans",
            {"day": 1, "packages": [{"package": "p", "version": "1.0.0"}]},
            token="st", key="s1")
        self.client.call(
            "POST", "/advisories",
            {"advisory_id": "A1", "package": "p",
             "ranges": [{"introduced": "1.0.0", "fixed": "2.0.0"}],
             "severity": 50, "likelihood": 10, "day": 1},
            token="ft", key="a1")
        export1 = self.client.call("GET", "/_test/export")[1]
        self.assertEqual(export1["format"], "nxcore-exposure-state")
        # change state by deleting deployment exposure via new scan
        self.client.call(
            "POST", "/deployments/d1/scans",
            {"day": 2, "packages": [{"package": "p", "version": "2.0.0"}]},
            token="st", key="s2")
        self.assertEqual(len(self.client.call(
            "GET", "/exposures", token="ot")[1]["exposures"]), 0)
        # invalid import changes nothing
        self.assertEqual(self.client.call(
            "POST", "/_test/import", {"bogus": True})[0], 422)
        self.assertEqual(len(self.client.call(
            "GET", "/exposures", token="ot")[1]["exposures"]), 0)
        # valid import restores the exported state
        self.assertEqual(self.client.call(
            "POST", "/_test/import", export1)[0], 204)
        self.assertEqual(len(self.client.call(
            "GET", "/exposures", token="ot")[1]["exposures"]), 1)
        # idempotency after import: earlier key returns first 201 again
        self.assertEqual(self.client.call(
            "POST", "/releases", {"package": "p", "version": "1.0.0", "day": 0},
            token="ft", key="r1")[0], 201)
        # restart from the same data directory
        self.client.call(
            "POST", "/deployments/d1/scans",
            {"day": 2, "packages": [{"package": "p", "version": "2.0.0"}]},
            token="st", key="s3")
        self.start_server()
        self.assertEqual(len(self.client.call(
            "GET", "/exposures", token="ot")[1]["exposures"]), 0)
        # old success retry and old stale refusal survive the restart
        self.assertEqual(self.client.call(
            "POST", "/releases", {"package": "p", "version": "1.0.0", "day": 0},
            token="ft", key="r1")[0], 201)
        self.assertEqual(self.client.call(
            "GET", "/summary", token="ot")[1]["day"], 2)


if __name__ == "__main__":
    unittest.main()
