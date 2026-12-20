"""NXCore integration and specification tests for the Stage 2 Exposure service."""
from __future__ import annotations

import json
import os
import shutil
import tempfile
import threading
import unittest
import urllib.error
import urllib.request

from exposure.server import Handler, Server, _fingerprint
from exposure.state import _canonical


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
                if raw and "json" in response.headers.get("Content-Type", ""):
                    return response.status, json.loads(raw)
                return response.status, raw.decode("utf-8") if raw else None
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
        # dashboard has no token requirement and needs no external origin
        status, html = self.client.call("GET", "/dashboard")
        self.assertEqual(status, 200)
        self.assertIn('data-testid="dashboard-token"', html)
        self.assertIn('data-testid="exposures-ecosystem"', html)
        self.assertNotIn("http://", html)
        self.assertNotIn("https://", html)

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
        self.assertEqual((row["ecosystem"], row["package"], row["version"],
                          row["opened_day"], row["fix_by"]),
                         ("plain", "p", "1.9.0", 1, 31))
        self.assertFalse(row["exploited"])
        self.assertFalse(row["overdue"])
        # team only sees own
        self.assertEqual(len(self.client.call(
            "GET", "/exposures", token="tt2")[1]["exposures"]), 0)
        # scan to still-covered version keeps opened_day and updates version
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
        self.assertEqual({(u["deployment_id"], u["ecosystem"], u["package"],
                           u["version"]) for u in upgrades},
                         {("d1", "plain", "p", "1.2.0"),
                          ("d1", "plain", "q", "2.0.0")})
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
        self.assertEqual(export1["version"], 3)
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

    # ---- stage 2 additions --------------------------------------------

    def test_ecosystems_versions_and_ordering(self):
        self.client.reset()
        cases = [
            ("plain", "libz", ["1.9.0", "1.10.0"]),
            ("wren", "libz", ["1.0.0-rc.2", "1.0.0-rc.10", "1.0.0"]),
            ("heron", "libz", ["2.0.dev0", "2.0a1", "2.0", "2.0.post1"]),
            ("crane", "libz", ["1.2~rc1", "1.2", "1.2-3", "1.10+dfsg.1"]),
        ]
        key = 0
        for ecosystem, package, versions in cases:
            for version in versions:
                key += 1
                status, body = self.client.call(
                    "POST", "/releases",
                    {"ecosystem": ecosystem, "package": package,
                     "version": version, "day": 0},
                    token="ft", key=f"rel{key}")
                self.assertEqual(status, 201, (version, body))
                self.assertEqual(body["release"]["ecosystem"], ecosystem)
        # semantic duplicate in wren (build metadata ignored)
        dup = self.client.call(
            "POST", "/releases",
            {"ecosystem": "wren", "package": "libz",
             "version": "1.0.0+build.9", "day": 0},
            token="ft", key="rel-dup")
        self.assertEqual(dup[0], 409)
        self.assertEqual(dup[1]["error"]["code"], "already_released")
        # semantic duplicate heron (2.0 and 2.0.0 same)
        dup = self.client.call(
            "POST", "/releases",
            {"ecosystem": "heron", "package": "libz",
             "version": "2.0.0", "day": 0},
            token="ft", key="rel-dup2")
        self.assertEqual(dup[0], 409)
        # invalid ecosystem and per-ecosystem version text
        self.assertEqual(self.client.call(
            "POST", "/releases",
            {"ecosystem": "rust", "package": "libz", "version": "1.0.0",
             "day": 0}, token="ft", key="bad-eco")[0], 422)
        self.assertEqual(self.client.call(
            "POST", "/releases",
            {"ecosystem": "wren", "package": "libz", "version": "1.0.0-01",
             "day": 0}, token="ft", key="bad-wren")[0], 422)
        self.assertEqual(self.client.call(
            "POST", "/releases",
            {"ecosystem": "heron", "package": "libz", "version": "2.0a",
             "day": 0}, token="ft", key="bad-heron")[0], 422)
        self.assertEqual(self.client.call(
            "POST", "/releases",
            {"ecosystem": "crane", "package": "libz", "version": "a1.2",
             "day": 0}, token="ft", key="bad-crane")[0], 422)
        self.assertEqual(self.client.call(
            "POST", "/releases",
            {"ecosystem": "crane", "package": "libz",
             "version": "1.1234567890", "day": 0},
            token="ft", key="bad-crane2")[0], 422)
        # scan order: ecosystem name, then package name
        self.assertEqual(self.client.call(
            "POST", "/releases",
            {"ecosystem": "crane", "package": "alpha", "version": "1.2",
             "day": 0}, token="ft", key="rel-alpha")[0], 201)
        status, scan = self.client.call(
            "POST", "/deployments/d3/scans",
            {"day": 0, "packages": [
                {"ecosystem": "wren", "package": "libz", "version": "1.0.0"},
                {"ecosystem": "crane", "package": "libz", "version": "1.2"},
                {"ecosystem": "heron", "package": "libz", "version": "2.0"},
                {"ecosystem": "plain", "package": "libz", "version": "1.9.0"},
                {"ecosystem": "crane", "package": "alpha", "version": "1.2"},
            ]}, token="st", key="scan-order")
        self.assertEqual(status, 200, scan)
        self.assertEqual(
            [(p["ecosystem"], p["package"])
             for p in scan["deployment"]["packages"]],
            [("crane", "alpha"), ("crane", "libz"), ("heron", "libz"),
             ("plain", "libz"), ("wren", "libz")])
        # duplicate package is per ecosystem: same name in two ecosystems ok,
        # duplicate within one ecosystem rejected
        self.assertEqual(self.client.call(
            "POST", "/deployments/d1/scans",
            {"day": 0, "packages": [
                {"ecosystem": "heron", "package": "libz", "version": "2.0"},
                {"ecosystem": "plain", "package": "libz", "version": "1.9.0"}]},
            token="st", key="scan-dup-ok")[0], 200)
        self.assertEqual(self.client.call(
            "POST", "/deployments/d1/scans",
            {"day": 0, "packages": [
                {"ecosystem": "heron", "package": "libz", "version": "2.0"},
                {"ecosystem": "heron", "package": "libz", "version": "2.0.0"}]},
            token="st", key="scan-dup-bad")[0], 422)
        # advisory ranges use advisory ecosystem order; invalid bounds 422
        self.assertEqual(self.client.call(
            "POST", "/advisories",
            {"advisory_id": "AH", "ecosystem": "heron", "package": "libz",
             "ranges": [{"introduced": "2.0a1", "fixed": "2.0.post1"}],
             "severity": 80, "likelihood": 10, "day": 0},
            token="ft", key="adv-heron")[0], 201)
        self.assertEqual(self.client.call(
            "POST", "/advisories",
            {"advisory_id": "AB", "ecosystem": "heron", "package": "libz",
             "ranges": [{"introduced": "2.0", "fixed": "1.0"}],
             "severity": 80, "likelihood": 10, "day": 0},
            token="ft", key="adv-bad")[0], 422)
        # exposures ecosystem query
        status, rows = self.client.call(
            "GET", "/exposures?ecosystem=heron", token="ot")
        self.assertEqual(status, 200)
        self.assertTrue(rows["exposures"])
        self.assertTrue(all(r["ecosystem"] == "heron"
                            for r in rows["exposures"]))
        self.assertEqual(self.client.call(
            "GET", "/exposures?ecosystem=nope", token="ot")[0], 422)
        self.assertEqual(self.client.call(
            "GET", "/exposures?ecosystem=", token="ot")[0], 422)

    def test_yanks_and_freezes(self):
        self.client.reset()
        self.client.call(
            "POST", "/releases",
            {"ecosystem": "heron", "package": "p", "version": "1.0",
             "day": 0}, token="ft", key="r1")
        self.client.call(
            "POST", "/releases",
            {"ecosystem": "heron", "package": "p", "version": "2.0",
             "day": 0}, token="ft", key="r2")
        self.client.call(
            "POST", "/releases",
            {"ecosystem": "heron", "package": "p", "version": "2.1",
             "day": 0}, token="ft", key="r2b")
        self.client.call(
            "POST", "/deployments/d3/scans",
            {"day": 0, "packages": [
                {"ecosystem": "heron", "package": "p", "version": "1.0"}]},
            token="st", key="s1")
        self.client.call(
            "POST", "/advisories",
            {"advisory_id": "A1", "ecosystem": "heron", "package": "p",
             "ranges": [{"introduced": "1.0", "fixed": "2.0"}],
             "severity": 90, "likelihood": 10, "day": 0},
            token="ft", key="a1")
        # unknown yank, permission, validation
        self.assertEqual(self.client.call(
            "POST", "/yanks",
            {"ecosystem": "heron", "package": "p", "version": "9.9",
             "day": 1}, token="ft", key="y0")[1]["error"]["code"],
            "unknown_release")
        self.assertEqual(self.client.call(
            "POST", "/yanks",
            {"ecosystem": "heron", "package": "p", "version": "2.0",
             "day": 1}, token="ot", key="y-perm")[0], 403)
        self.assertEqual(self.client.call(
            "POST", "/yanks",
            {"ecosystem": "heron", "package": "p", "version": "2.0",
             "day": 1}, token="ft")[0], 422)
        # yank by equivalent text names release as released
        status, yank = self.client.call(
            "POST", "/yanks",
            {"ecosystem": "heron", "package": "p", "version": "2.0.0",
             "day": 1}, token="ft", key="y1")
        self.assertEqual(status, 200, yank)
        self.assertEqual(yank, {"yank": {"ecosystem": "heron",
                                         "package": "p", "version": "2.0",
                                         "day": 1}})
        # retry returns first response; duplicate refused under new key
        self.assertEqual(self.client.call(
            "POST", "/yanks",
            {"ecosystem": "heron", "package": "p", "version": "2.0.0",
             "day": 1}, token="ft", key="y1"), (200, yank))
        dup = self.client.call(
            "POST", "/yanks",
            {"ecosystem": "heron", "package": "p", "version": "2.0",
             "day": 1}, token="ft", key="y2")
        self.assertEqual(dup[1]["error"]["code"], "already_yanked")
        # a plan cannot upgrade to the yanked release; it uses the next one
        status, plan1 = self.client.call(
            "POST", "/plans", {"day": 1, "slots": 5}, token="ot", key="p-yank")
        self.assertEqual(status, 201, plan1)
        self.assertEqual(
            plan1["plan"]["upgrades"],
            [{"deployment_id": "d3", "ecosystem": "heron", "package": "p",
              "version": "2.1"}])
        # scan may still report yanked release
        self.assertEqual(self.client.call(
            "POST", "/deployments/d2/scans",
            {"day": 1, "packages": [
                {"ecosystem": "heron", "package": "p", "version": "2.0"}]},
            token="st", key="s2")[0], 200)
        # d1 has an exposure and is unfrozen on day 2 but frozen on day 3
        self.assertEqual(self.client.call(
            "POST", "/deployments/d1/scans",
            {"day": 1, "packages": [
                {"ecosystem": "heron", "package": "p", "version": "1.0"}]},
            token="st", key="s3")[0], 200)
        # frozen plan excludes deployment
        self.assertEqual(self.client.call(
            "POST", "/freezes",
            {"deployment_id": "d1", "from": 2, "until": 4, "day": 1},
            token="tt2", key="f-other")[0], 404)
        self.assertEqual(self.client.call(
            "POST", "/freezes",
            {"deployment_id": "d1", "from": 2, "until": 4, "day": 1},
            token="ft", key="f-perm")[0], 403)
        self.assertEqual(self.client.call(
            "POST", "/freezes",
            {"deployment_id": "d1", "from": 0, "until": 4, "day": 1},
            token="tt1", key="f-bad")[0], 422)
        self.assertEqual(self.client.call(
            "POST", "/freezes",
            {"deployment_id": "d1", "from": 4, "until": 2, "day": 1},
            token="tt1", key="f-bad2")[0], 422)
        status, freeze = self.client.call(
            "POST", "/freezes",
            {"deployment_id": "d1", "from": 2, "until": 4, "day": 1},
            token="tt1", key="f1")
        self.assertEqual(status, 201, freeze)
        self.assertEqual(freeze, {"freeze": {"deployment_id": "d1",
                                             "from": 2, "until": 4,
                                             "day": 1}})
        self.assertEqual(self.client.call(
            "POST", "/freezes",
            {"deployment_id": "d1", "from": 2, "until": 4, "day": 1},
            token="tt1", key="f1"), (201, freeze))
        # day 3 is in d1's windows but frozen; d1 gets no upgrade, d3 does
        status, plan = self.client.call(
            "POST", "/plans", {"day": 3, "slots": 5}, token="ot", key="p3")
        self.assertEqual(status, 201, plan)
        upgraded = {(u["deployment_id"], u["version"])
                    for u in plan["plan"]["upgrades"]}
        self.assertNotIn("d1", {u["deployment_id"]
                                for u in plan["plan"]["upgrades"]})
        self.assertIn(("d3", "2.1"), upgraded)
        # day 1 plan was also allowed to reuse nothing frozen (d1 from day 2)
        self.assertEqual(self.client.call(
            "GET", "/summary", token="ot")[1]["day"], 3)

    def test_slot_sharing_and_rule4_validation(self):
        self.client.reset()
        # d3 runs heron and crane; d1/d2 plain; all window on day 0 except d2
        for key, eco, ver in (("h1", "heron", "1.0"), ("h2", "heron", "2.0"),
                              ("h3", "heron", "2.1"),
                              ("c1", "crane", "1.0"), ("c2", "crane", "2.0")):
            self.client.call(
                "POST", "/releases",
                {"ecosystem": eco, "package": "p", "version": ver, "day": 0},
                token="ft", key=key)
        for key, dep, packages in (
                ("s1", "d1", [{"ecosystem": "heron", "package": "p",
                               "version": "1.0"}]),
                ("s2", "d3", [{"ecosystem": "heron", "package": "p",
                               "version": "1.0"},
                              {"ecosystem": "crane", "package": "p",
                               "version": "1.0"}])):
            self.client.call("POST", f"/deployments/{dep}/scans",
                             {"day": 0, "packages": packages},
                             token="st", key=key)
        for key, eco, severity in (("a1", "heron", 80), ("a2", "crane", 70)):
            self.client.call(
                "POST", "/advisories",
                {"advisory_id": "A-" + eco, "ecosystem": eco, "package": "p",
                 "ranges": [{"introduced": "1.0", "fixed": "2.0"}],
                 "severity": severity, "likelihood": 10, "day": 0},
                token="ft", key=key)
        # slots=1: shared heron 2.0 slot covers d1 and d3; crane excluded
        status, plan = self.client.call(
            "POST", "/plans", {"day": 0, "slots": 1}, token="ot", key="p1")
        self.assertEqual(status, 201, plan)
        upgrades = plan["plan"]["upgrades"]
        self.assertEqual(len(upgrades), 2, upgrades)
        self.assertEqual({(u["deployment_id"], u["ecosystem"],
                           u["version"]) for u in upgrades},
                         {("d1", "heron", "2.0"), ("d3", "heron", "2.0")})
        # slots=2 allows one more slot: crane upgrade
        status, plan2 = self.client.call(
            "POST", "/plans", {"day": 1, "slots": 2}, token="ot", key="p2")
        self.assertEqual(status, 201, plan2)
        # day 1 window is d2,d3 (d1 window 0,3); d3 can get crane
        self.assertIn("d3", {u["deployment_id"] for u in plan2["plan"]["upgrades"]})

    def test_stage1_export_import(self):
        self.client.reset()
        # Build a stage-1 format export document directly from stage-1 state
        # produced through this service's stage-1-compatible plain calls is not
        # enough: the v1 schema is the frozen stage-1 service's format.
        state = {
            "highest_day": 1,
            "team_tokens": {"t1": "tt1", "t2": "tt2"},
            "role_tokens": {"feed": "ft", "scanner": "st", "ops": "ot"},
            "all_tokens": ["ft", "ot", "st", "tt1", "tt2"],
            "deployments": {
                "d1": {"team_id": "t1", "criticality": 3,
                       "windows": [0, 3], "packages": {"p": "1.0.0"},
                       "last_scan_day": 1},
                "d2": {"team_id": "t1", "criticality": 2,
                       "windows": [1, 4], "packages": {},
                       "last_scan_day": None},
                "d3": {"team_id": "t2", "criticality": 5,
                       "windows": [0, 1, 2, 3, 4, 5, 6], "packages": {},
                       "last_scan_day": None},
            },
            "releases": [{"package": "p", "version": "1.0.0", "day": 0},
                         {"package": "p", "version": "2.0.0", "day": 0}],
            "advisories": {
                "A1": {"advisory_id": "A1", "package": "p",
                       "ranges": [{"introduced": "1.0.0", "fixed": "2.0.0"}],
                       "severity": 75, "likelihood": 100,
                       "published_day": 1, "exploited_day": None},
            },
            "scans": [{"deployment_id": "d1", "day": 1,
                       "packages": [{"package": "p", "version": "1.0.0"}]}],
            "changes": [],
            "token_events": [],
            "exposures": [{"deployment_id": "d1", "advisory_id": "A1",
                           "package": "p", "version": "1.0.0",
                           "opened_day": 1, "fix_by": 31,
                           "closed_day": None}],
            "plans": [{"day": 1, "slots": 5,
                       "upgrades": [{"deployment_id": "d1", "package": "p",
                                     "version": "2.0.0"}]}],
            "idempotency": {
                "role:feed": {
                    "r1": {"path": "/releases",
                           "fingerprint": _fingerprint(
                               True, {"package": "p", "version": "1.0.0",
                                      "day": 0}, b""),
                           "status": 201,
                           "body": {"release": {"package": "p",
                                                "version": "1.0.0",
                                                "day": 0}}}
                }
            },
        }
        checksum = __import__("hashlib").sha256(
            _canonical(state).encode("utf-8")).hexdigest()
        document = {"format": "nxcore-exposure-state", "version": 1,
                    "checksum": checksum, "state": state}
        # tampered checksum refused
        bad = dict(document)
        bad["checksum"] = "0" * 64
        self.assertEqual(self.client.call("POST", "/_test/import", bad)[0], 422)
        self.assertEqual(self.client.call("POST", "/_test/import", document)[0], 204)
        summary = self.client.call("GET", "/summary", token="ot")[1]
        self.assertEqual(summary["day"], 1)
        self.assertEqual(summary["open_exposures"], 1)
        rows = self.client.call("GET", "/exposures", token="ot")[1]["exposures"]
        self.assertEqual((rows[0]["ecosystem"], rows[0]["package"]),
                         ("plain", "p"))
        # cached stage-1 response body repeated exactly
        cached = self.client.call(
            "POST", "/releases",
            {"package": "p", "version": "1.0.0", "day": 0},
            token="ft", key="r1")
        self.assertEqual(cached[0], 201)
        self.assertNotIn("ecosystem", cached[1]["release"])

    # ---- stage 3 additions --------------------------------------------

    def test_requirements_and_via(self):
        self.client.reset()
        releases = [
            ("wren", "libz", "1.0.0", []),
            ("wren", "api", "1.0.0",
             [{"package": "libz",
               "range": {"introduced": None, "fixed": None}}]),
            ("wren", "app", "1.0.0",
             [{"package": "api",
               "range": {"introduced": "1.0.0", "fixed": "2.0.0"}}]),
            ("wren", "orphan", "1.0.0",
             [{"package": "libz",
               "range": {"introduced": None, "fixed": "2.0.0"}}]),
            ("wren", "cyca", "1.0.0",
             [{"package": "cycb",
               "range": {"introduced": None, "fixed": None}}]),
            ("wren", "cycb", "1.0.0",
             [{"package": "cyca",
               "range": {"introduced": None, "fixed": None}}]),
        ]
        for index, (ecosystem, package, version, requires) in enumerate(releases):
            status, body = self.client.call(
                "POST", "/releases",
                {"ecosystem": ecosystem, "package": package,
                 "version": version, "day": 0, "requires": requires},
                token="ft", key=f"vr{index}")
            self.assertEqual(status, 201, body)
            self.assertEqual(body["release"]["requires"], requires)
        # absent requires is [] in record
        status, body = self.client.call(
            "POST", "/releases",
            {"ecosystem": "wren", "package": "plainpkg", "version": "1.0.0",
             "day": 0}, token="ft", key="vr-absent")
        self.assertEqual(status, 201, body)
        self.assertEqual(body["release"]["requires"], [])
        # validation of requires
        bad_requires = [
            [{"package": "api", "range": {"introduced": None,
                                          "fixed": None}}],
            [{"package": "libz", "range": {"introduced": None,
                                           "fixed": None}},
             {"package": "libz", "range": {"introduced": None,
                                           "fixed": None}}],
            [{"package": "libz", "range": {"introduced": "2.0.0",
                                           "fixed": "2.0.0"}}],
            [{"package": "libz", "range": {"introduced": None,
                                           "fixed": None}, "extra": 1}],
            [{"package": "libz", "range": {"introduced": None,
                                           "fixed": None}}] * 11,
            [{"package": "Bad_Name", "range": {"introduced": None,
                                               "fixed": None}}],
            [{"package": "libz", "range": {"introduced": "1.0.0"}}],
        ]
        for index, requires in enumerate(bad_requires):
            self.assertEqual(self.client.call(
                "POST", "/releases",
                {"ecosystem": "wren", "package": "api", "version": "9.0.0",
                 "day": 0, "requires": requires},
                token="ft", key=f"badreq{index}")[0], 422)
        # invalid required package in other ecosystem range bound
        self.assertEqual(self.client.call(
            "POST", "/releases",
            {"ecosystem": "plain", "package": "p", "version": "1.0.0",
             "day": 0, "requires": [
                 {"package": "q",
                  "range": {"introduced": "1.0", "fixed": None}}]},
            token="ft", key="badreq-native")[0], 422)
        # scan d3 with all packages
        packages = [{"ecosystem": ecosystem, "package": package,
                     "version": version}
                    for ecosystem, package, version, _ in releases]
        self.assertEqual(self.client.call(
            "POST", "/deployments/d3/scans",
            {"day": 0, "packages": packages}, token="st", key="vs1")[0], 200)
        # advisories for libz, api, cycA
        for index, (aid, package) in enumerate(
                (("V-libz", "libz"), ("V-api", "api"),
                 ("V-cyc", "cyca"))):
            self.assertEqual(self.client.call(
                "POST", "/advisories",
                {"advisory_id": aid, "ecosystem": "wren", "package": package,
                 "ranges": [{"introduced": None, "fixed": None}],
                 "severity": 10, "likelihood": 10, "day": 0},
                token="ft", key=f"va{index}")[0], 201)
        rows = self.client.call("GET", "/exposures", token="ot")[1]["exposures"]
        by_id = {row["advisory_id"]: row for row in rows}
        self.assertEqual(by_id["V-libz"]["via"], ["app", "orphan"])
        self.assertEqual(by_id["V-api"]["via"], ["app"])
        self.assertEqual(by_id["V-cyc"]["via"], [])

    def test_plan_rule3_requirements_and_rule4_bundle(self):
        from exposure.state import validate_plan
        self.client.reset()
        releases = [
            ("wren", "libz", "1.0.0", []),
            ("wren", "libz", "1.1.0", []),
            ("wren", "libz", "2.0.0", []),
            ("wren", "api", "1.0.0",
             [{"package": "libz",
               "range": {"introduced": None, "fixed": "1.1.0"}}]),
            ("wren", "api", "2.0.0",
             [{"package": "libz",
               "range": {"introduced": "1.1.0", "fixed": None}}]),
            ("wren", "worker", "1.0.0",
             [{"package": "libz",
               "range": {"introduced": None, "fixed": "1.1.0"}}]),
            ("wren", "worker", "2.0.0",
             [{"package": "libz",
               "range": {"introduced": "1.1.0", "fixed": "2.0.0"}}]),
        ]
        for index, (ecosystem, package, version, requires) in enumerate(releases):
            self.assertEqual(self.client.call(
                "POST", "/releases",
                {"ecosystem": ecosystem, "package": package,
                 "version": version, "day": 0, "requires": requires},
                token="ft", key=f"pr{index}")[0], 201)
        packages = [{"ecosystem": "wren", "package": p, "version": "1.0.0"}
                    for p in ("libz", "api", "worker")]
        self.assertEqual(self.client.call(
            "POST", "/deployments/d3/scans",
            {"day": 0, "packages": packages}, token="st", key="ps1")[0], 200)
        self.assertEqual(self.client.call(
            "POST", "/advisories",
            {"advisory_id": "P1", "ecosystem": "wren", "package": "libz",
             "ranges": [{"introduced": None, "fixed": "1.1.0"}],
             "severity": 80, "likelihood": 10, "day": 0},
            token="ft", key="pa1")[0], 201)
        # two slots cannot fit a rule-3 set, so day 0 plan is empty
        status, plan2 = self.client.call(
            "POST", "/plans", {"day": 0, "slots": 2}, token="ot", key="pp1")
        self.assertEqual(status, 201, plan2)
        self.assertEqual(plan2["plan"]["upgrades"], [])
        # three slots must close it with the api+worker+libz bundle
        status, plan3 = self.client.call(
            "POST", "/plans", {"day": 1, "slots": 3}, token="ot", key="pp2")
        self.assertEqual(status, 201, plan3)
        upgrades = plan3["plan"]["upgrades"]
        self.assertEqual({(u["package"], u["version"]) for u in upgrades},
                         {("api", "2.0.0"), ("worker", "2.0.0"),
                          ("libz", "1.1.0")})
        # direct validator checks on the same state
        state = self.servers[-1].app.state
        snapshot3 = state.plan_snapshot(2, 3)
        valid = [{"deployment_id": "d3", "ecosystem": "wren",
                  "package": "api", "version": "2.0.0"},
                 {"deployment_id": "d3", "ecosystem": "wren",
                  "package": "worker", "version": "2.0.0"},
                 {"deployment_id": "d3", "ecosystem": "wren",
                  "package": "libz", "version": "1.1.0"}]
        self.assertEqual(len(validate_plan(snapshot3, valid)), 3)
        # rule 4 rejects empty plan when a 3-slot bundle can close it
        with self.assertRaises(ValueError):
            validate_plan(snapshot3, [])
        # rule 3 rejects upgrading libz alone since clients require <1.1.0
        with self.assertRaises(ValueError):
            validate_plan(snapshot3, [{
                "deployment_id": "d3", "ecosystem": "wren",
                "package": "libz", "version": "2.0.0"}])
        # libz 2.0 breaks worker's <2.0.0 requirement
        with self.assertRaises(ValueError):
            validate_plan(snapshot3, [
                {"deployment_id": "d3", "ecosystem": "wren",
                 "package": "api", "version": "2.0.0"},
                {"deployment_id": "d3", "ecosystem": "wren",
                 "package": "worker", "version": "2.0.0"},
                {"deployment_id": "d3", "ecosystem": "wren",
                 "package": "libz", "version": "2.0.0"}])

    def test_as_of_history(self):
        self.client.reset()
        # reset body d1 windows [0,3], d3 all days; use d3 for daily scans
        for key, version in (("ar1", "1.0.0"), ("ar2", "1.5.0"),
                             ("ar3", "2.0.0")):
            self.assertEqual(self.client.call(
                "POST", "/releases",
                {"ecosystem": "heron", "package": "p", "version": version,
                 "day": 0}, token="ft", key=key)[0], 201)
        self.assertEqual(self.client.call(
            "POST", "/deployments/d3/scans",
            {"day": 1, "packages": [{"ecosystem": "heron", "package": "p",
                                     "version": "1.0.0"}]},
            token="st", key="as1")[0], 200)
        self.assertEqual(self.client.call(
            "POST", "/advisories",
            {"advisory_id": "H1", "ecosystem": "heron", "package": "p",
             "ranges": [{"introduced": "1.0.0", "fixed": "2.0.0"}],
             "severity": 80, "likelihood": 10, "day": 1},
            token="ft", key="aa1")[0], 201)
        # change criticality and windows on day 2
        self.assertEqual(self.client.call(
            "POST", "/deployments/d3/changes",
            {"day": 2, "criticality": 5, "windows": [0, 1, 2]},
            token="ot", key="ac1")[0], 200)
        # exploit on day 3
        self.assertEqual(self.client.call(
            "POST", "/advisories/H1/exploited", {"day": 3},
            token="ft", key="ae1")[0], 200)
        # scan to fixed version on day 4 closes; reopen day 5
        self.assertEqual(self.client.call(
            "POST", "/deployments/d3/scans",
            {"day": 4, "packages": [{"ecosystem": "heron", "package": "p",
                                     "version": "2.0.0"}]},
            token="st", key="as2")[0], 200)
        self.assertEqual(self.client.call(
            "POST", "/deployments/d3/scans",
            {"day": 5, "packages": [{"ecosystem": "heron", "package": "p",
                                     "version": "1.0.0"}]},
            token="st", key="as3")[0], 200)
        # scan still-covered update to 1.5.0 day 6 (version changes, open remains)
        self.assertEqual(self.client.call(
            "POST", "/deployments/d3/scans",
            {"day": 6, "packages": [{"ecosystem": "heron", "package": "p",
                                     "version": "1.5.0"}]},
            token="st", key="as4")[0], 200)

        def exps(as_of):
            status, body = self.client.call(
                "GET", f"/exposures?as_of={as_of}", token="ot")
            self.assertEqual(status, 200, body)
            return body["exposures"]

        def summary(as_of):
            status, body = self.client.call(
                "GET", f"/summary?as_of={as_of}", token="ot")
            self.assertEqual(status, 200, body)
            return body

        row1 = exps(1)[0]
        self.assertEqual((row1["version"], row1["via"], row1["opened_day"],
                          row1["fix_by"], row1["exploited"],
                          row1["overdue"]),
                         ("1.0.0", ["p"], 1, 31, False, False))
        self.assertEqual(summary(1)["risk"], 5 * 80)
        row2 = exps(2)[0]
        self.assertEqual(row2["exploited"], False)
        self.assertEqual(summary(2)["risk"], 5 * 80)
        row3 = exps(3)[0]
        self.assertTrue(row3["exploited"])
        self.assertEqual(summary(3)["risk"], 5 * 80 * 10)
        self.assertEqual(exps(4), [])
        self.assertEqual(summary(4)["risk"], 0)
        row5 = exps(5)[0]
        self.assertEqual((row5["opened_day"], row5["fix_by"],
                          row5["version"]), (5, 35, "1.0.0"))
        self.assertEqual(summary(5)["risk"], 5 * 80 * 10)
        row6 = exps(6)[0]
        self.assertEqual(row6["version"], "1.5.0")
        # deployment view historical criticality/windows and latest scan
        status, dep1 = self.client.call(
            "GET", "/deployments/d3?as_of=1", token="ot")
        self.assertEqual(status, 200, dep1)
        dep = dep1["deployment"]
        self.assertEqual((dep["criticality"], dep["windows"],
                          dep["last_scan_day"]),
                         (5, list(range(7)), 1))
        status, dep2 = self.client.call(
            "GET", "/deployments/d3?as_of=2", token="ot")
        self.assertEqual(status, 200, dep2)
        self.assertEqual((dep2["deployment"]["criticality"],
                          dep2["deployment"]["windows"]),
                         (5, [0, 1, 2]))
        # query errors
        for bad in ("-1", "abc", "", "7", "1.5"):
            self.assertEqual(self.client.call(
                "GET", f"/exposures?as_of={bad}", token="ot")[0], 422)
        self.assertEqual(self.client.call(
            "GET", "/summary?as_of=7", token="ot")[0], 422)
        self.assertEqual(self.client.call(
            "GET", "/deployments/d3?as_of=abc", token="ot")[0], 422)
        # filters still apply with as_of
        status, filtered = self.client.call(
            "GET", "/exposures?as_of=3&ecosystem=heron&limit=1", token="ot")
        self.assertEqual(status, 200, filtered)
        self.assertEqual(len(filtered["exposures"]), 1)

    def test_import_stage2_document(self):
        state = {
            "highest_day": 2,
            "team_tokens": {"t1": "tt1", "t2": "tt2"},
            "role_tokens": {"feed": "ft", "scanner": "st", "ops": "ot"},
            "all_tokens": ["ft", "ot", "st", "tt1", "tt2"],
            "deployments": {
                "d1": {"team_id": "t1", "criticality": 5,
                       "windows": [0, 3],
                       "packages": [{"ecosystem": "heron", "package": "p",
                                     "version": "1.0"}],
                       "last_scan_day": 1},
                "d2": {"team_id": "t1", "criticality": 2,
                       "windows": [1, 4], "packages": [],
                       "last_scan_day": None},
                "d3": {"team_id": "t2", "criticality": 5,
                       "windows": [0, 1, 2, 3, 4, 5, 6], "packages": [],
                       "last_scan_day": None},
            },
            "releases": [
                {"ecosystem": "heron", "package": "p", "version": "1.0",
                 "day": 0},
                {"ecosystem": "heron", "package": "p", "version": "2.0",
                 "day": 0},
            ],
            "yanks": [],
            "advisories": {
                "A1": {"advisory_id": "A1", "ecosystem": "heron",
                       "package": "p",
                       "ranges": [{"introduced": "1.0", "fixed": "2.0"}],
                       "severity": 75, "likelihood": 10,
                       "published_day": 1, "exploited_day": None},
            },
            "scans": [{"deployment_id": "d1", "day": 1,
                       "packages": [{"ecosystem": "heron", "package": "p",
                                     "version": "1.0"}]}],
            "changes": [{"deployment_id": "d1", "day": 2,
                         "criticality": 5}],
            "token_events": [],
            "freezes": [],
            "exposures": [{"deployment_id": "d1", "advisory_id": "A1",
                           "ecosystem": "heron", "package": "p",
                           "version": "1.0", "opened_day": 1,
                           "fix_by": 31, "closed_day": None}],
            "plans": [],
            "idempotency": {
                "role:feed": {
                    "r1": {"path": "/releases", "fingerprint": "f" * 64,
                           "status": 201,
                           "body": {"release": {
                               "ecosystem": "heron", "package": "p",
                               "version": "1.0", "day": 0}}}
                }
            },
        }
        checksum = __import__("hashlib").sha256(
            _canonical(state).encode("utf-8")).hexdigest()
        document = {"format": "nxcore-exposure-state", "version": 2,
                    "checksum": checksum, "state": state}
        self.assertEqual(self.client.call("POST", "/_test/import", document)[0], 204)
        # as_of before imported highest day is refused
        self.assertEqual(self.client.call(
            "GET", "/exposures?as_of=1", token="ot")[0], 422)
        self.assertEqual(self.client.call(
            "GET", "/summary?as_of=1", token="ot")[0], 422)
        self.assertEqual(self.client.call(
            "GET", "/deployments/d1?as_of=1", token="ot")[0], 422)
        # as_of at floor shows current imported state
        rows = self.client.call(
            "GET", "/exposures?as_of=2", token="ot")[1]["exposures"]
        self.assertEqual(len(rows), 1)
        self.assertEqual((rows[0]["via"], rows[0]["version"]),
                         (["p"], "1.0"))
        status, view = self.client.call(
            "GET", "/deployments/d1?as_of=2", token="ot")
        self.assertEqual(status, 200, view)
        self.assertEqual(view["deployment"]["criticality"], 5)
        self.assertEqual(view["deployment"]["last_scan_day"], 1)
        # release export v3 carries requires and history floor
        export3 = self.client.call("GET", "/_test/export")[1]
        self.assertEqual(export3["version"], 3)
        self.assertEqual(export3["state"]["history_floor"], 2)
        self.assertEqual(export3["state"]["releases"][0]["requires"], [])
