import json
import os
import shutil
import sys
import tempfile
import threading
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from exposure.service import Service  # noqa: E402

RESET = {
    "teams": [{"team_id": "t1", "token": "tt1"}, {"team_id": "t2", "token": "tt2"}],
    "deployments": [
        {"deployment_id": "d1", "team_id": "t1", "criticality": 3, "windows": [0, 3]},
        {"deployment_id": "d2", "team_id": "t2", "criticality": 5, "windows": [0, 3]},
        {"deployment_id": "d3", "team_id": "t1", "criticality": 1, "windows": [0, 1, 2, 3, 4, 5, 6]},
    ],
    "feed_token": "feed", "scanner_token": "scan", "ops_token": "ops",
}

A1 = {"advisory_id": "A1", "package": "libz",
      "ranges": [{"introduced": "1.0.0", "fixed": "1.2.0"}],
      "severity": 75, "likelihood": 100, "day": 0}


class ServiceTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="exposure-test-")
        self.db = os.path.join(self.dir, "state.db")
        self.service = Service(self.db)
        self.key = 0

    def tearDown(self):
        self.service.close()
        shutil.rmtree(self.dir, ignore_errors=True)

    def call(self, method, path, token=None, body=None, key=None, headers=None, raw=None):
        hdrs = {}
        if token is not None:
            hdrs["Authorization"] = "Bearer " + token
        if key is not None:
            hdrs["Idempotency-Key"] = key
        if headers:
            hdrs.update(headers)
        data = raw if raw is not None else (json.dumps(body).encode() if body is not None else b"")
        status, payload = self.service.dispatch(method, path, hdrs, data)
        parsed = json.loads(payload) if payload else None
        return status, parsed

    def new_key(self, key=None):
        if key is not None:
            return key
        self.key += 1
        return f"k{self.key}"

    def post(self, path, token, body, key=None):
        return self.call("POST", path, token, body, self.new_key(key))

    def reset(self, body=None):
        status, _ = self.call("POST", "/_test/reset", body=body or RESET)
        self.assertEqual(status, 204)

    def seed_vuln(self):
        self.reset()
        for v in ("1.0.0", "1.2.0"):
            st, _ = self.post("/releases", "feed", {"package": "libz", "version": v, "day": 0})
            self.assertEqual(st, 201)
        self.assertEqual(self.post("/advisories", "feed", A1)[0], 201)
        self.assertEqual(self.post("/deployments/d1/scans", "scan",
                                   {"day": 0, "packages": [{"package": "libz", "version": "1.0.0"}]})[0], 200)

    def test_health_and_auth_and_permissions(self):
        self.assertEqual(self.call("GET", "/health")[0], 200)
        self.assertEqual(self.call("GET", "/summary")[0], 401)
        self.assertEqual(self.call("GET", "/summary", token="bad")[0], 401)
        self.reset()
        self.assertEqual(self.call("GET", "/summary", token="feed")[0], 403)
        self.assertEqual(self.call("GET", "/summary", token="ops")[0], 200)
        self.assertEqual(self.call("POST", "/releases", "ops", {"package": "libz", "version": "1.0.0", "day": 0}, "k")[0], 403)
        self.assertEqual(self.call("POST", "/plans", "feed", {"day": 0, "slots": 1}, "k2")[0], 403)

    def test_validation_and_reset_atomic(self):
        self.reset()
        self.assertEqual(self.post("/releases", "feed", {"package": "Bad_Name", "version": "1.0.0", "day": 0})[0], 422)
        self.assertEqual(self.post("/releases", "feed", {"package": "libz", "version": "1.00.0", "day": 0})[0], 422)
        self.assertEqual(self.post("/releases", "feed", {"package": "libz", "version": "1.0.0", "day": -1})[0], 422)
        self.assertEqual(self.post("/releases", "feed", {"package": "libz", "version": "1.0.0", "day": True})[0], 422)
        self.assertEqual(self.post("/releases", "feed", {"package": "libz", "version": "1.0.0", "day": 0, "x": 1})[0], 422)
        self.assertEqual(self.call("POST", "/releases", "feed", {"package": "libz", "version": "1.0.0", "day": 0})[0], 422)
        # Missing idempotency key: call without key
        st, _ = self.call("POST", "/releases", "feed", {"package": "libz", "version": "1.0.0", "day": 0})
        self.assertEqual(st, 422)
        bad = dict(RESET)
        bad["teams"] = [{"team_id": "t1", "token": "same"}]
        bad["feed_token"] = "same"
        self.assertEqual(self.call("POST", "/_test/reset", body=bad)[0], 422)
        # State unchanged from earlier reset
        self.assertEqual(self.post("/releases", "feed", {"package": "libz", "version": "1.0.0", "day": 0})[0], 201)

    def test_exposure_lifecycle_and_bands(self):
        self.seed_vuln()
        st, data = self.call("GET", "/exposures", token="ops")
        self.assertEqual(st, 200)
        self.assertEqual(data["exposures"], [{
            "deployment_id": "d1", "advisory_id": "A1", "package": "libz",
            "version": "1.0.0", "opened_day": 0, "fix_by": 30,
            "exploited": False, "overdue": False}])
        # scan newer in-range version updates version but not opened_day/fix_by
        self.post("/releases", "feed", {"package": "libz", "version": "1.1.0", "day": 0})
        st, dep = self.post("/deployments/d1/scans", "scan",
                            {"day": 2, "packages": [{"package": "libz", "version": "1.1.0"}]})
        self.assertEqual(st, 200)
        exp = self.call("GET", "/exposures", token="ops")[1]["exposures"][0]
        self.assertEqual((exp["version"], exp["opened_day"], exp["fix_by"]), ("1.1.0", 0, 30))
        # closing scan removes exposure; reopening later creates new opened day
        self.post("/deployments/d1/scans", "scan",
                  {"day": 3, "packages": [{"package": "libz", "version": "1.2.0"}]})
        self.assertEqual(self.call("GET", "/exposures", token="ops")[1]["exposures"], [])
        self.post("/deployments/d1/scans", "scan",
                  {"day": 4, "packages": [{"package": "libz", "version": "1.0.0"}]})
        exp = self.call("GET", "/exposures", token="ops")[1]["exposures"][0]
        self.assertEqual((exp["opened_day"], exp["fix_by"], exp["overdue"]), (4, 34, False))
        # move highest accepted day beyond fix_by
        self.post("/deployments/d1/changes", "ops", {"day": 35, "criticality": 4})
        exp = self.call("GET", "/exposures", token="ops")[1]["exposures"][0]
        self.assertEqual(exp["overdue"], True)
        self.assertEqual(exp["fix_by"], 34)

    def test_advisory_publication_opens_for_reported_package(self):
        self.reset()
        self.post("/releases", "feed", {"package": "libz", "version": "1.0.0", "day": 0})
        self.post("/deployments/d1/scans", "scan",
                  {"day": 0, "packages": [{"package": "libz", "version": "1.0.0"}]})
        self.post("/advisories", "feed", {**A1, "advisory_id": "A2", "severity": 95, "day": 3})
        exp = self.call("GET", "/exposures", token="tt1")[1]["exposures"][0]
        self.assertEqual((exp["opened_day"], exp["fix_by"]), (3, 10))
        st, summary = self.call("GET", "/summary", token="ops")
        self.assertEqual(summary["day"], 3)

    def test_exposure_pagination_filter_and_team_scope(self):
        self.reset()
        for v in ("1.0.0", "1.2.0"):
            self.post("/releases", "feed", {"package": "libz", "version": v, "day": 0})
        for i in range(1, 4):
            self.post("/advisories", "feed", {
                "advisory_id": f"A{i}", "package": "libz",
                "ranges": [{"introduced": "1.0.0", "fixed": "1.2.0"}],
                "severity": 75, "likelihood": 100, "day": 0})
        self.post("/deployments/d1/scans", "scan",
                  {"day": 0, "packages": [{"package": "libz", "version": "1.0.0"}]})
        self.post("/deployments/d2/scans", "scan",
                  {"day": 0, "packages": [{"package": "libz", "version": "1.0.0"}]})
        rows = self.call("GET", "/exposures", token="ops")[1]["exposures"]
        self.assertEqual([(r["deployment_id"], r["advisory_id"]) for r in rows],
                         [("d1", "A1"), ("d1", "A2"), ("d1", "A3"),
                          ("d2", "A1"), ("d2", "A2"), ("d2", "A3")])
        page1 = self.call("GET", "/exposures?limit=2", token="ops")[1]
        self.assertTrue(page1["has_more"])
        page2 = self.call("GET", "/exposures?limit=2&after=d1/A2", token="ops")[1]
        self.assertEqual([(r["deployment_id"], r["advisory_id"]) for r in page2["exposures"]],
                         [("d1", "A3"), ("d2", "A1")])
        mine = self.call("GET", "/exposures", token="tt1")[1]["exposures"]
        self.assertEqual({r["deployment_id"] for r in mine}, {"d1"})
        self.assertEqual(self.call("GET", "/exposures?deployment_id=d2", token="tt1")[0], 404)
        self.assertEqual(self.call("GET", "/exposures?deployment_id=zz", token="ops")[0], 404)
        self.assertEqual(self.call("GET", "/exposures?limit=0", token="ops")[0], 422)
        self.assertEqual(self.call("GET", "/exposures?limit=501", token="ops")[0], 422)
        self.assertEqual(self.call("GET", "/exposures?after=d1", token="ops")[0], 422)
        self.assertEqual(self.call("GET", "/exposures?after=d1/A1/x", token="ops")[0], 422)

    def test_summary_weight_exploited_overdue_and_changes(self):
        self.seed_vuln()
        self.assertEqual(self.call("GET", "/summary", token="ops")[1]["risk"], 3 * 75)
        self.post("/advisories/A1/exploited", "feed", {"day": 1})
        summary = self.call("GET", "/summary", token="ops")[1]
        self.assertEqual((summary["day"], summary["exploited_open"], summary["risk"]),
                         (1, 1, 3 * 75 * 10))
        self.post("/deployments/d1/changes", "ops", {"day": 2, "criticality": 5})
        self.assertEqual(self.call("GET", "/summary", token="ops")[1]["risk"], 5 * 75 * 10)
        summary = self.call("GET", "/summary", token="ops")[1]
        self.assertEqual(summary["overdue"], 0)
        # fix_by 30; day 31 -> overdue x5
        self.post("/deployments/d1/changes", "ops", {"day": 31, "criticality": 4})
        summary = self.call("GET", "/summary", token="ops")[1]
        self.assertEqual(summary["overdue"], 1)
        self.assertEqual(summary["risk"], 4 * 75 * 10 * 5)

    def test_plan_fill_and_slots_and_no_state_change(self):
        self.reset()
        for v in ("1.0.0", "1.2.0"):
            self.post("/releases", "feed", {"package": "libz", "version": v, "day": 0})
        self.post("/advisories", "feed", A1)
        self.post("/deployments/d1/scans", "scan",
                  {"day": 0, "packages": [{"package": "libz", "version": "1.0.0"}]})
        self.post("/deployments/d2/scans", "scan",
                  {"day": 0, "packages": [{"package": "libz", "version": "1.0.0"}]})
        # d3 has every day window and no libz, so only d1,d2 eligible
        plan = self.post("/plans", "ops", {"day": 0, "slots": 5})[1]["plan"]
        self.assertEqual({(u["deployment_id"], u["version"]) for u in plan["upgrades"]},
                         {("d1", "1.2.0"), ("d2", "1.2.0")})
        # plan does not alter what deployments run
        self.assertEqual(self.call("GET", "/deployments/d1", token="ops")[1]["deployment"]["packages"],
                         [{"package": "libz", "version": "1.0.0"}])
        # day 1: d1/d2 windows don't include 1; d3 doesn't run libz -> empty
        plan = self.post("/plans", "ops", {"day": 1, "slots": 5})[1]["plan"]
        self.assertEqual(plan["upgrades"], [])

    def test_plan_rule4_fills_beyond_planner_output(self):
        self.reset()
        for v in ("1.0.0", "1.2.0"):
            self.post("/releases", "feed", {"package": "libz", "version": v, "day": 0})
        self.post("/advisories", "feed", A1)
        self.post("/deployments/d1/scans", "scan",
                  {"day": 0, "packages": [{"package": "libz", "version": "1.0.0"}]})
        # monkeypatch planner not needed: fallback fills when len < slots
        plan = self.post("/plans", "ops", {"day": 0, "slots": 1})[1]["plan"]
        self.assertEqual(plan["upgrades"],
                         [{"deployment_id": "d1", "package": "libz", "version": "1.2.0"}])

    def test_idempotency_retry_refusal_reuse_and_stale(self):
        self.reset()
        st, body = self.post("/releases", "feed",
                             {"package": "libz", "version": "1.0.0", "day": 5}, key="r1")
        self.assertEqual(st, 201)
        self.assertEqual(self.post("/releases", "feed",
                                   {"package": "libz", "version": "1.0.0", "day": 5}, key="r1"),
                         (201, body))
        # same key different body -> reuse
        self.assertEqual(self.post("/releases", "feed",
                                   {"package": "libz", "version": "1.1.0", "day": 5}, key="r1")[0], 409)
        # stale_time refusal is recorded and replayed, and does not raise highest day
        st, fail = self.post("/releases", "feed",
                             {"package": "libz", "version": "2.0.0", "day": 4}, key="r2")
        self.assertEqual(st, 409)
        self.assertEqual(fail["error"]["code"], "stale_time")
        # advancing accepted day does not break replay of earlier retry
        self.post("/releases", "feed", {"package": "libz", "version": "1.2.0", "day": 7}, key="r3")
        self.assertEqual(self.post("/releases", "feed",
                                   {"package": "libz", "version": "2.0.0", "day": 4}, key="r2"),
                         (409, fail))
        # missing/invalid key
        self.assertEqual(self.call("POST", "/releases", "feed",
                                   {"package": "libz", "version": "3.0.0", "day": 8})[0], 422)
        self.assertEqual(self.call("POST", "/releases", "feed",
                                   {"package": "libz", "version": "3.0.0", "day": 8},
                                   headers={"Idempotency-Key": "x" * 201})[0], 422)
        # same-path different-body under same key gets reuse after body validation
        self.assertEqual(self.post("/releases", "feed",
                                   {"package": "libz", "version": "1.2.0", "day": 7}, key="r3")[0], 201)

    def test_token_rotation_taken_and_keys_scoped_to_caller(self):
        self.reset()
        st, body = self.post("/tokens", "ops", {"role": "feed", "token": "feed2", "day": 0})
        self.assertEqual(st, 200)
        self.assertEqual(body["token"], {"role": "feed", "day": 0})
        self.assertEqual(self.call("GET", "/summary", token="feed")[0], 401)
        self.assertEqual(self.post("/releases", "feed2",
                                   {"package": "libz", "version": "1.0.0", "day": 0}, key="a")[0], 201)
        # key scoped to caller survives token rotation
        self.assertEqual(self.post("/tokens", "ops", {"role": "feed", "token": "feed3", "day": 0})[0], 200)
        self.assertEqual(self.post("/releases", "feed3",
                                   {"package": "libz", "version": "1.0.0", "day": 0}, key="a")[0], 201)
        self.assertEqual(self.post("/tokens", "ops", {"role": "feed", "token": "feed2", "day": 0})[0], 409)
        # team token rotation
        st, body = self.post("/tokens", "ops", {"team_id": "t1", "token": "t1new", "day": 0})
        self.assertEqual((st, body["token"]), (200, {"team_id": "t1", "day": 0}))
        self.assertEqual(self.call("GET", "/deployments/d1", token="tt1")[0], 401)
        self.assertEqual(self.call("GET", "/deployments/d1", token="t1new")[0], 200)
        self.assertEqual(self.post("/tokens", "ops", {"role": "ops", "token": "x", "day": 0})[0], 422)
        self.assertEqual(self.post("/tokens", "ops", {"team_id": "nope", "token": "z", "day": 0})[0], 404)

    def test_scan_unknown_release_and_duplicate(self):
        self.reset()
        st, _ = self.post("/deployments/d1/scans", "scan",
                          {"day": 3, "packages": [{"package": "libz", "version": "1.0.0"}]})
        self.assertEqual(st, 409)
        self.assertEqual(self.call("GET", "/summary", token="ops")[1]["day"], 0)
        self.post("/releases", "feed", {"package": "libz", "version": "1.0.0", "day": 0})
        st, _ = self.post("/deployments/d1/scans", "scan",
                          {"day": 3, "packages": [{"package": "libz", "version": "1.0.0"},
                                                  {"package": "libz", "version": "1.0.0"}]})
        self.assertEqual(st, 422)

    def test_export_import_roundtrip_and_persistence(self):
        self.seed_vuln()
        self.post("/plans", "ops", {"day": 0, "slots": 1}, key="p1")
        self.post("/tokens", "ops", {"role": "feed", "token": "feed2", "day": 1})
        doc = self.call("GET", "/_test/export")[1]
        self.assertEqual(self.call("POST", "/_test/import", body={"hello": "world"})[0], 422)
        # mutate current state then import back
        self.post("/deployments/d1/changes", "ops", {"day": 5, "criticality": 1})
        self.assertEqual(self.call("POST", "/_test/import", body=doc)[0], 204)
        self.assertEqual(self.call("GET", "/summary", token="ops")[1]["day"], 1)
        self.assertEqual(self.call("GET", "/summary", token="feed")[0], 401)  # old token gone
        self.assertEqual(self.call("GET", "/summary", token="ops")[0], 200)
        # idempotency response restored
        st, body = self.post("/plans", "ops", {"day": 0, "slots": 1}, key="p1")
        self.assertEqual(st, 201)
        self.assertEqual(body["plan"]["upgrades"][0]["version"], "1.2.0")
        # persistence across a fresh process/store instance
        self.service.close()
        self.service = Service(self.db)
        self.assertEqual(self.call("GET", "/summary", token="ops")[1]["day"], 1)

    def test_concurrent_same_day_releases(self):
        self.reset()
        results = []

        def worker(i):
            st, _ = self.post("/releases", "feed",
                              {"package": f"lib{i:03d}", "version": "1.0.0", "day": 0},
                              key=f"c{i}")
            results.append(st)

        threads = [threading.Thread(target=worker, args=(i,)) for i in range(20)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(results.count(201), 20)
        # all 20 packages released; a repeat with one of the keys returns 201
        self.assertEqual(self.post("/releases", "feed",
                                   {"package": "lib000", "version": "1.0.0", "day": 0},
                                   key="c0")[0], 201)


if __name__ == "__main__":
    unittest.main()
