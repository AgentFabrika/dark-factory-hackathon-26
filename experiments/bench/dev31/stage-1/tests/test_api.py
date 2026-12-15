import concurrent.futures
import copy
import os
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from exposure.service import Service, canonical


def fleet():
    return {
        "teams": [{"team_id": "t1", "token": "tt1"},
                  {"team_id": "t2", "token": "tt2"}],
        "deployments": [
            {"deployment_id": "d1", "team_id": "t1", "criticality": 3, "windows": [0, 3]},
            {"deployment_id": "d2", "team_id": "t2", "criticality": 5, "windows": [0]},
            {"deployment_id": "d3", "team_id": "t1", "criticality": 1,
             "windows": [0, 1, 2, 3, 4, 5, 6]},
        ],
        "feed_token": "feed", "scanner_token": "scan", "ops_token": "ops",
    }


def advisory(advisory_id="A1", package="libz", introduced="1.0.0", fixed="1.2.0",
             severity=75, likelihood=100, day=0):
    return {"advisory_id": advisory_id, "package": package,
            "ranges": [{"introduced": introduced, "fixed": fixed}],
            "severity": severity, "likelihood": likelihood, "day": day}


class ServiceBase(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db = os.path.join(self.temp.name, "state.db")
        self.svc = Service(self.db)

    def tearDown(self):
        try:
            self.svc.close()
        except Exception:
            pass
        self.temp.cleanup()

    def call(self, method, path, token=None, body=None, key=None, headers=None):
        head = dict(headers or {})
        if token is not None:
            head["Authorization"] = "Bearer " + token
        if key is not None:
            head["Idempotency-Key"] = key
        raw = b"" if body is None else canonical(body).encode("utf-8")
        return self.svc.handle(method, path, head, raw)

    def reset(self):
        status, _ = self.call("POST", "/_test/reset", body=fleet())
        self.assertEqual(status, 204)
        self.assertEqual(self.call("GET", "/summary", "ops")[0], 200)

    def release(self, package, version, day=0, key=None, token="feed"):
        return self.call("POST", "/releases", token,
                         {"package": package, "version": version, "day": day},
                         key or f"rel-{package}-{version}-{day}")

    def scan(self, deployment, day, packages, key=None, token="scan"):
        rows = [{"package": package, "version": version}
                for package, version in sorted(packages.items())]
        return self.call("POST", f"/deployments/{deployment}/scans", token,
                         {"day": day, "packages": rows},
                         key or f"scan-{deployment}-{day}-{len(packages)}-{hash(str(packages))}")


class ValidationAndAuthTest(ServiceBase):
    def test_reset_validation_is_atomic(self):
        self.reset()
        bad = fleet()
        bad["extra"] = 1
        self.assertEqual(self.call("POST", "/_test/reset", body=bad)[0], 422)
        bad = copy.deepcopy(fleet())
        bad["ops_token"] = "feed"
        self.assertEqual(self.call("POST", "/_test/reset", body=bad)[0], 422)
        bad = copy.deepcopy(fleet())
        bad["deployments"][0]["team_id"] = "missing"
        self.assertEqual(self.call("POST", "/_test/reset", body=bad)[0], 422)
        bad = copy.deepcopy(fleet())
        bad["deployments"][0]["windows"] = [0, 0]
        self.assertEqual(self.call("POST", "/_test/reset", body=bad)[0], 422)
        bad = copy.deepcopy(fleet())
        bad["deployments"][0]["criticality"] = True
        self.assertEqual(self.call("POST", "/_test/reset", body=bad)[0], 422)
        bad = copy.deepcopy(fleet())
        bad["teams"][1]["team_id"] = "t1"
        self.assertEqual(self.call("POST", "/_test/reset", body=bad)[0], 422)
        self.assertEqual(self.call("GET", "/deployments/d1", "tt1")[0], 200)

    def test_body_validation(self):
        self.reset()
        cases = [
            ("/releases", {"package": "libz", "version": "01.0.0", "day": 0}),
            ("/releases", {"package": "Libz", "version": "1.0.0", "day": 0}),
            ("/releases", {"package": "libz", "version": "1.0.0", "day": -1}),
            ("/releases", {"package": "libz", "version": "1.0.0", "day": True}),
            ("/releases", {"package": "libz", "version": "1.0.0", "day": 0, "x": 1}),
            ("/advisories", {**advisory(), "ranges": []}),
            ("/advisories", {**advisory(), "ranges": [{"introduced": "1.2.0",
                                                       "fixed": "1.2.0"}]}),
            ("/advisories", {**advisory(), "severity": 101}),
            ("/advisories", {**advisory(), "likelihood": 1001}),
            ("/deployments/d1/changes", {"day": 0}),
            ("/plans", {"day": 0, "slots": 1001}),
            ("/tokens", {"role": "ops", "token": "x", "day": 0}),
        ]
        for index, (path, body) in enumerate(cases):
            token = "feed" if path.startswith(("/releases", "/advisories")) else "ops"
            self.assertEqual(self.call("POST", path, token, body, f"bad-{index}")[0],
                             422, (path, body))
        self.assertEqual(self.call(
            "POST", "/deployments/d1/scans", "scan",
            {"day": 0, "packages": [{"package": "libz", "version": "1.0.0"},
                                    {"package": "libz", "version": "1.0.0"}]}, "dup-scan")[0],
            422)

    def test_auth_permission_and_path_order(self):
        self.reset()
        self.assertEqual(self.call("GET", "/exposures")[0], 401)
        self.assertEqual(self.call("GET", "/exposures", "nope")[0], 401)
        self.assertEqual(self.call("POST", "/releases", "tt1", {"bad": 1}, "a1")[0], 403)
        self.assertEqual(self.call("GET", "/deployments/unknown", "ops")[0], 404)
        self.assertEqual(self.call("GET", "/deployments/d2", "tt1")[0], 404)
        self.assertEqual(self.call("GET", "/deployments/d2", "ops")[0], 200)
        self.assertEqual(self.call("GET", "/advisories/unknown", "feed")[0], 403)
        self.assertEqual(self.call("POST", "/deployments/unknown/scans", "ops",
                                   {"day": 0, "packages": []}, "a2")[0], 403)
        self.assertEqual(self.call("POST", "/deployments/unknown/scans", "scan",
                                   {"day": 0}, "a3")[0], 404)
        self.assertEqual(self.call("POST", "/advisories/unknown/exploited", "feed",
                                   {"day": 0}, "a4")[0], 404)
        self.assertEqual(self.call("GET", "/deployments/d1", "tt1")[0], 200)
        self.assertEqual(self.call("GET", "/nope", "ops")[0], 404)


class ExposureTest(ServiceBase):
    def test_exposure_lifecycle(self):
        self.reset()
        for version in ("1.0.0", "1.1.0", "1.2.0"):
            self.assertEqual(self.release("libz", version)[0], 201)
        self.assertEqual(self.scan("d1", 0, {"libz": "1.0.0"})[0], 200)
        self.assertEqual(self.call("GET", "/exposures", "ops")[1]["exposures"], [])
        self.assertEqual(self.call("POST", "/advisories", "feed",
                                   advisory(day=1), "adv-a1")[0], 201)
        exposures = self.call("GET", "/exposures", "ops")[1]["exposures"]
        self.assertEqual(exposures, [{
            "deployment_id": "d1", "advisory_id": "A1", "package": "libz",
            "version": "1.0.0", "opened_day": 1, "fix_by": 31,
            "exploited": False, "overdue": False}])
        self.assertEqual(self.scan("d1", 2, {"libz": "1.1.0"})[0], 200)
        row = self.call("GET", "/exposures", "ops")[1]["exposures"][0]
        self.assertEqual((row["version"], row["opened_day"], row["fix_by"]),
                         ("1.1.0", 1, 31))
        self.assertEqual(self.scan("d1", 3, {"libz": "1.2.0"})[0], 200)
        self.assertEqual(self.call("GET", "/exposures", "ops")[1]["exposures"], [])
        self.assertEqual(self.scan("d1", 4, {"libz": "1.0.0"})[0], 200)
        row = self.call("GET", "/exposures", "ops")[1]["exposures"][0]
        self.assertEqual((row["version"], row["opened_day"], row["fix_by"]),
                         ("1.0.0", 4, 34))
        self.assertEqual(self.scan("d1", 5, {})[0], 200)
        self.assertEqual(self.call("GET", "/exposures", "ops")[1]["exposures"], [])
        deployment = self.call("GET", "/deployments/d1", "tt1")[1]["deployment"]
        self.assertEqual((deployment["packages"], deployment["last_scan_day"]),
                         ([], 5))
        self.assertEqual(self.call("GET", "/exposures", "ops")[0], 200)

    def test_fix_by_bands_exploit_overdue_and_summary(self):
        self.reset()
        self.assertEqual(self.release("libz", "1.0.0")[0], 201)
        self.assertEqual(self.release("libz", "1.2.0")[0], 201)
        self.assertEqual(self.scan("d1", 0, {"libz": "1.0.0"})[0], 200)
        for name, severity in (("A90", 90), ("A70", 70), ("A40", 40), ("A10", 10)):
            self.assertEqual(self.call("POST", "/advisories", "feed",
                                       advisory(name, severity=severity), "adv-" + name)[0],
                             201)
        rows = self.call("GET", "/exposures", "ops")[1]["exposures"]
        self.assertEqual([row["advisory_id"] for row in rows],
                         ["A10", "A40", "A70", "A90"])
        due = {row["advisory_id"]: row["fix_by"] for row in rows}
        self.assertEqual(due, {"A90": 7, "A70": 30, "A40": 90, "A10": 180})
        self.assertEqual(self.call("POST", "/tokens", "ops",
                                   {"role": "scanner", "token": "scan2", "day": 8},
                                   "tok-scan")[0], 200)
        summary = self.call("GET", "/summary", "ops")[1]
        self.assertEqual(summary, {
            "day": 8, "open_exposures": 4, "overdue": 1, "exploited_open": 0,
            "risk": 30 + 120 + 210 + 3 * 90 * 5})
        overdue = {row["advisory_id"]: row["overdue"]
                   for row in self.call("GET", "/exposures", "ops")[1]["exposures"]}
        self.assertEqual(overdue, {"A90": True, "A70": False, "A40": False,
                                   "A10": False})
        self.assertEqual(self.call("POST", "/advisories/A90/exploited", "feed",
                                   {"day": 9}, "exp-a90")[0], 200)
        summary = self.call("GET", "/summary", "ops")[1]
        self.assertEqual(summary["day"], 9)
        self.assertEqual(summary["exploited_open"], 1)
        self.assertEqual(summary["risk"], 30 + 120 + 210 + 3 * 90 * 10 * 5)
        self.assertEqual(self.call("GET", "/advisories/A90", "ops")[1]["advisory"][
            "exploited_day"], 9)
        self.assertEqual(self.call("POST", "/advisories/A90/exploited", "feed",
                                   {"day": 9}, "exp-a90-again")[0], 409)


class PlanAndChangeTest(ServiceBase):
    def setUp(self):
        super().setUp()
        self.reset()
        for version in ("1.0.0", "1.2.0"):
            self.assertEqual(self.release("libz", version)[0], 201)
        self.assertEqual(self.call("POST", "/advisories", "feed", advisory(day=0),
                                   "adv")[0], 201)
        self.assertEqual(self.scan("d1", 0, {"libz": "1.0.0"})[0], 200)

    def test_plan_windows_and_changes(self):
        plan = self.call("POST", "/plans", "ops", {"day": 0, "slots": 1}, "p0")[1]["plan"]
        self.assertEqual(plan["upgrades"], [
            {"deployment_id": "d1", "package": "libz", "version": "1.2.0"}])
        self.assertEqual(self.call("POST", "/plans", "ops", {"day": 0, "slots": 1},
                                   "p0-again")[0], 409)
        day1 = self.call("POST", "/plans", "ops", {"day": 1, "slots": 1}, "p1")[1]["plan"]
        self.assertEqual(day1["upgrades"], [])
        changed = self.call("POST", "/deployments/d1/changes", "ops",
                            {"day": 2, "criticality": 5, "windows": [2]}, "c2")[1][
                                "deployment"]
        self.assertEqual((changed["criticality"], changed["windows"], changed["packages"]),
                         (5, [2], [{"package": "libz", "version": "1.0.0"}]))
        self.assertEqual(self.call("GET", "/summary", "ops")[1]["risk"], 5 * 75)
        row = self.call("GET", "/exposures", "ops")[1]["exposures"][0]
        self.assertEqual(row["fix_by"], 30)
        plan2 = self.call("POST", "/plans", "ops", {"day": 2, "slots": 1}, "p2")[1]["plan"]
        self.assertEqual(plan2["upgrades"], [
            {"deployment_id": "d1", "package": "libz", "version": "1.2.0"}])
        self.assertEqual(self.call("GET", "/summary", "ops")[1]["open_exposures"], 1)
        changed = self.call("POST", "/deployments/d1/changes", "ops",
                            {"day": 3, "criticality": 1}, "c3")[1]["deployment"]
        self.assertEqual((changed["criticality"], changed["windows"]), (1, [2]))

    def test_slots_zero_and_stale_plan(self):
        self.assertEqual(self.call("POST", "/plans", "ops", {"day": 0, "slots": 0},
                                   "zero")[1]["plan"]["upgrades"], [])
        self.assertEqual(self.call("POST", "/tokens", "ops",
                                   {"role": "scanner", "token": "scan-day5", "day": 5},
                                   "advance")[0], 200)
        self.assertEqual(self.call("POST", "/plans", "ops", {"day": 4, "slots": 1},
                                   "stale-plan")[1]["error"]["code"], "stale_time")


class TokenAndIdempotencyTest(ServiceBase):
    def setUp(self):
        super().setUp()
        self.reset()

    def test_token_rotation_and_caller_scoped_idempotency(self):
        got = self.call("POST", "/tokens", "ops",
                        {"role": "feed", "token": "feed2", "day": 0}, "t1")
        self.assertEqual(got, (200, {"token": {"role": "feed", "day": 0}}))
        self.assertEqual(self.release("libz", "1.0.0", 0, "old-token")[0], 401)
        body = {"package": "libz", "version": "1.0.0", "day": 0}
        self.assertEqual(self.call("POST", "/releases", "feed2", body, "K")[0], 201)
        self.assertEqual(self.call("POST", "/tokens", "ops",
                                   {"role": "feed", "token": "feed3", "day": 1},
                                   "t2")[0], 200)
        self.assertEqual(self.call("POST", "/releases", "feed2", body, "K")[0], 401)
        self.assertEqual(self.call("POST", "/releases", "feed3", body, "K"),
                         (201, {"release": {"package": "libz", "version": "1.0.0",
                                            "day": 0}}))
        self.assertEqual(self.call("POST", "/releases", "feed3", body, "K2")[0], 409)
        changed = {"package": "libz", "version": "1.2.0", "day": 0}
        self.assertEqual(self.call("POST", "/releases", "feed3", changed, "K")[1][
            "error"]["code"], "idempotency_key_reuse")
        other_path = {"advisory_id": "A1", "package": "libz",
                      "ranges": [{"introduced": "1.0.0", "fixed": "1.2.0"}],
                      "severity": 50, "likelihood": 100, "day": 0}
        self.assertEqual(self.call("POST", "/advisories", "feed3", other_path, "K")[1][
            "error"]["code"], "idempotency_key_reuse")
        for token in ("feed", "feed2"):
            self.assertEqual(self.call("POST", "/tokens", "ops",
                                       {"role": "feed", "token": token, "day": 1},
                                       "reuse-" + token)[1]["error"]["code"],
                             "token_taken")
        self.assertEqual(self.call("POST", "/tokens", "ops",
                                   {"team_id": "missing", "token": "new", "day": 1},
                                   "missing")[0], 404)
        got = self.call("POST", "/tokens", "ops",
                        {"team_id": "t1", "token": "tt1new", "day": 1}, "team-token")
        self.assertEqual(got, (200, {"token": {"team_id": "t1", "day": 1}}))
        self.assertEqual(self.call("GET", "/deployments/d1", "tt1")[0], 401)
        self.assertEqual(self.call("GET", "/deployments/d1", "tt1new")[0], 200)
        self.assertEqual(self.call("POST", "/tokens", "ops",
                                   {"team_id": "t1", "token": "tt1", "day": 1},
                                   "reuse-team")[1]["error"]["code"], "token_taken")

    def test_idempotency_key_validation_and_refusals(self):
        body = {"package": "libz", "version": "1.0.0", "day": 0}
        self.assertEqual(self.call("POST", "/releases", "feed", body)[0], 422)
        self.assertEqual(self.call("POST", "/releases", "feed", body, "x" * 201)[0], 422)
        self.assertEqual(self.call("POST", "/releases", "feed", body, "first")[0], 201)
        refusal = self.call("POST", "/releases", "feed", body, "dup")
        self.assertEqual(refusal[0], 409)
        self.assertEqual(self.call("POST", "/releases", "feed", body, "dup"), refusal)
        self.assertEqual(self.call("POST", "/tokens", "ops",
                                   {"role": "scanner", "token": "scan5", "day": 5},
                                   "advance")[0], 200)
        stale_body = {"package": "libz", "version": "1.2.0", "day": 1}
        stale = self.call("POST", "/releases", "feed", stale_body, "stale-key")
        self.assertEqual(stale[1]["error"]["code"], "stale_time")
        self.assertEqual(self.call("POST", "/releases", "feed", stale_body, "stale-key"),
                         stale)
        different = {"package": "libx", "version": "1.0.0", "day": 1}
        self.assertEqual(self.call("POST", "/releases", "feed", different,
                                   "stale-key")[1]["error"]["code"],
                         "idempotency_key_reuse")

    def test_thread_safety(self):
        def one(index):
            body = {"package": "libz",
                    "version": f"1.0.{index}", "day": 0}
            return self.call("POST", "/releases", "feed", body, f"thread-{index}")

        with concurrent.futures.ThreadPoolExecutor(max_workers=16) as pool:
            results = list(pool.map(one, range(40)))
        self.assertTrue(all(status == 201 for status, _ in results))
        for index in range(40):
            body = {"package": "libz", "version": f"1.0.{index}", "day": 0}
            self.assertEqual(self.call("POST", "/releases", "feed", body,
                                       f"again-{index}")[0], 409)


class ExposuresPageTest(ServiceBase):
    def setUp(self):
        super().setUp()
        self.reset()
        for package in ("libz", "libq"):
            for version in ("1.0.0", "1.1.0"):
                self.assertEqual(self.release(package, version)[0], 201)
        self.assertEqual(self.scan("d1", 0, {"libz": "1.0.0", "libq": "1.0.0"})[0], 200)
        self.assertEqual(self.scan("d2", 0, {"libz": "1.0.0"})[0], 200)
        self.assertEqual(self.scan("d3", 0, {"libz": "1.0.0"})[0], 200)
        self.assertEqual(self.call("POST", "/advisories", "feed",
                                   advisory("A1", day=0), "adv1")[0], 201)
        self.assertEqual(self.call("POST", "/advisories", "feed",
                                   advisory("A2", package="libq", fixed="1.1.0",
                                            day=0), "adv2")[0], 201)

    def test_ordering_after_limit_and_team_visibility(self):
        rows = self.call("GET", "/exposures", "ops")[1]["exposures"]
        self.assertEqual([(row["deployment_id"], row["advisory_id"]) for row in rows],
                         [("d1", "A1"), ("d1", "A2"), ("d2", "A1"), ("d3", "A1")])
        page = self.call("GET", "/exposures?limit=2", "ops")[1]
        self.assertEqual([(row["deployment_id"], row["advisory_id"])
                          for row in page["exposures"]], [("d1", "A1"), ("d1", "A2")])
        self.assertTrue(page["has_more"])
        page = self.call("GET", "/exposures?limit=2&after=d1/A2", "ops")[1]
        self.assertEqual([(row["deployment_id"], row["advisory_id"])
                          for row in page["exposures"]], [("d2", "A1"), ("d3", "A1")])
        self.assertFalse(page["has_more"])
        page = self.call("GET", "/exposures?limit=1&after=d1/A1", "ops")[1]
        self.assertEqual([(row["deployment_id"], row["advisory_id"])
                          for row in page["exposures"]], [("d1", "A2")])
        self.assertTrue(page["has_more"])
        page = self.call("GET", "/exposures?deployment_id=d1", "ops")[1]
        self.assertEqual(len(page["exposures"]), 2)
        self.assertEqual(len(self.call("GET", "/exposures", "tt1")[1]["exposures"]), 3)
        self.assertEqual(len(self.call("GET", "/exposures", "tt2")[1]["exposures"]), 1)
        self.assertEqual(self.call("GET", "/exposures?deployment_id=d2", "tt1")[0], 404)
        self.assertEqual(self.call("GET", "/exposures?deployment_id=missing", "ops")[0], 404)
        for query in ("limit=0", "limit=501", "limit=abc", "after=bad",
                      "after=d1/A1/extra", "after=/A1"):
            self.assertEqual(self.call("GET", "/exposures?" + query, "ops")[0], 422)


class TransferAndRestartTest(ServiceBase):
    def build_state(self):
        self.reset()
        for version in ("1.0.0", "1.2.0"):
            self.assertEqual(self.release("libz", version)[0], 201)
        self.assertEqual(self.call("POST", "/advisories", "feed", advisory("A1", day=0),
                                   "adv1")[0], 201)
        self.assertEqual(self.call("POST", "/advisories", "feed",
                                   advisory("A2", severity=95, fixed="1.3.0", day=0),
                                   "adv2")[0], 201)
        self.assertEqual(self.scan("d1", 0, {"libz": "1.0.0"})[0], 200)
        self.assertEqual(self.call("POST", "/advisories/A1/exploited", "feed",
                                   {"day": 1}, "exp-key")[0], 200)
        self.assertEqual(self.call("POST", "/deployments/d2/changes", "ops",
                                   {"day": 2, "criticality": 4}, "change-key")[0], 200)
        self.assertEqual(self.call("POST", "/tokens", "ops",
                                   {"role": "scanner", "token": "scan2", "day": 2},
                                   "token-key")[0], 200)
        self.assertEqual(self.call("POST", "/plans", "ops", {"day": 2, "slots": 1},
                                   "plan-key")[0], 201)

    def test_export_import_roundtrip_and_invalid_import(self):
        self.build_state()
        refusal = self.call("POST", "/releases", "feed",
                            {"package": "libz", "version": "1.0.0", "day": 0},
                            "dup-key")
        self.assertEqual(refusal[0], 409)
        status, document = self.call("GET", "/_test/export")
        self.assertEqual(status, 200)
        original_summary = self.call("GET", "/summary", "ops")
        original_exposures = self.call("GET", "/exposures", "ops")
        original_deployment = self.call("GET", "/deployments/d1", "ops")

        other = Service(os.path.join(self.temp.name, "other.db"))
        try:
            self.assertEqual(other.handle("POST", "/_test/import", {},
                                          canonical(document).encode())[0], 204)
            self.assertEqual(other.handle("GET", "/summary",
                                          {"Authorization": "Bearer ops"}, b""),
                             original_summary)
            self.assertEqual(other.handle("GET", "/exposures",
                                          {"Authorization": "Bearer ops"}, b""),
                             original_exposures)
            self.assertEqual(other.handle("GET", "/deployments/d1",
                                          {"Authorization": "Bearer ops"}, b""),
                             original_deployment)
            exported_again = other.handle("GET", "/_test/export", {}, b"")[1]
            self.assertEqual(canonical(exported_again), canonical(document))
            replay = other.handle(
                "POST", "/releases",
                {"Authorization": "Bearer feed", "Idempotency-Key": "dup-key"},
                canonical({"package": "libz", "version": "1.0.0", "day": 0}).encode())
            self.assertEqual(replay, refusal)
            self.assertEqual(other.handle(
                "POST", "/deployments/d1/scans",
                {"Authorization": "Bearer scan"}, b"{}")[0], 401)
            already = other.handle(
                "POST", "/plans",
                {"Authorization": "Bearer ops", "Idempotency-Key": "new-plan"},
                canonical({"day": 2, "slots": 1}).encode())
            self.assertEqual(already[1]["error"]["code"], "already_planned")
            used = other.handle(
                "POST", "/tokens",
                {"Authorization": "Bearer ops", "Idempotency-Key": "used-token"},
                canonical({"role": "feed", "token": "scan", "day": 2}).encode())
            self.assertEqual(used[1]["error"]["code"], "token_taken")
            bad = copy.deepcopy(document)
            bad["checksum"] = "0" * 64
            self.assertEqual(other.handle("POST", "/_test/import", {},
                                          canonical(bad).encode())[0], 422)
            self.assertEqual(other.handle("GET", "/summary",
                                          {"Authorization": "Bearer ops"}, b""),
                             original_summary)
            self.assertEqual(other.handle("POST", "/_test/import", {},
                                          canonical({"x": 1}).encode())[0], 422)
        finally:
            other.close()

    def test_restart_restores_state_and_responses(self):
        self.build_state()
        refusal = self.call("POST", "/releases", "feed",
                            {"package": "libz", "version": "1.0.0", "day": 0}, "dup")
        summary = self.call("GET", "/summary", "ops")
        self.svc.close()
        self.svc = Service(self.db)
        self.assertEqual(self.call("GET", "/summary", "ops"), summary)
        body = {"package": "libz", "version": "1.0.0", "day": 0}
        self.assertEqual(self.call("POST", "/releases", "feed", body, "dup"), refusal)
        self.assertEqual(self.call("POST", "/plans", "ops", {"day": 2, "slots": 1},
                                   "plan-key")[0], 201)
        self.assertEqual(self.call("GET", "/deployments/d2", "ops")[1]["deployment"][
            "criticality"], 4)
        self.assertEqual(self.call("POST", "/releases", "feed",
                                   {"package": "libz", "version": "1.2.0", "day": 0},
                                   "new-key")[0], 409)


if __name__ == "__main__":
    unittest.main()
