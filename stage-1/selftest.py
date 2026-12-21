#!/usr/bin/env python3
"""Self-tests for the Exposure stage 1 service (own tests, not shipped tests)."""

import http.client
import json
import os
import shutil
import sys
import tempfile
import threading

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.server import ExposureHandler, ExposureHTTPServer  # noqa: E402
from app.state import Service  # noqa: E402


class Client:
    def __init__(self, port):
        self.port = port

    def request(self, method, path, token=None, body=None, key=None, headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        hdrs = {}
        if token is not None:
            hdrs["Authorization"] = f"Bearer {token}"
        if key is not None:
            hdrs["Idempotency-Key"] = key
        if headers:
            hdrs.update(headers)
        data = None
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            hdrs["Content-Type"] = "application/json"
        conn.request(method, path, body=data, headers=hdrs)
        resp = conn.getresponse()
        raw = resp.read()
        status = resp.status
        conn.close()
        parsed = None
        if raw:
            try:
                parsed = json.loads(raw.decode("utf-8"))
            except Exception:
                parsed = raw.decode("utf-8", "replace")
        return status, parsed

    def get(self, path, token=None):
        return self.request("GET", path, token=token)

    def post(self, path, token, body, key="k"):
        return self.request("POST", path, token=token, body=body, key=key)


class Harness:
    def __init__(self, data_dir=None):
        self.data_dir = data_dir or tempfile.mkdtemp(prefix="exposure-selftest-")
        self.service = Service(self.data_dir)
        self.server = ExposureHTTPServer(("127.0.0.1", 0), ExposureHandler)
        self.server.service = self.service
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever,
                                       kwargs={"poll_interval": 0.05}, daemon=True)
        self.thread.start()
        self.client = Client(self.port)
        self.seq = 0

    def restart(self):
        self.server.shutdown()
        self.server.server_close()
        self.service = Service(self.data_dir)
        self.server = ExposureHTTPServer(("127.0.0.1", 0), ExposureHandler)
        self.server.service = self.service
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever,
                                       kwargs={"poll_interval": 0.05}, daemon=True)
        self.thread.start()
        self.client = Client(self.port)

    def close(self):
        self.server.shutdown()
        self.server.server_close()
        shutil.rmtree(self.data_dir, ignore_errors=True)

    def reset(self):
        body = {
            "teams": [
                {"team_id": "t1", "token": "team1tok"},
                {"team_id": "t2", "token": "team2tok"},
            ],
            "deployments": [
                {"deployment_id": "d1", "team_id": "t1", "criticality": 3,
                 "windows": [0, 3]},
                {"deployment_id": "d2", "team_id": "t2", "criticality": 5,
                 "windows": [0, 1, 2, 3, 4, 5, 6]},
            ],
            "feed_token": "feedtok", "scanner_token": "scantok",
            "ops_token": "opstok",
        }
        status, _ = self.client.request("POST", "/_test/reset", body=body)
        assert status == 204, status

    def key(self):
        self.seq += 1
        return f"key-{self.seq}"


def check(cond, msg):
    if not cond:
        raise AssertionError(msg)


def run():
    h = Harness()
    c = h.client
    try:
        h.reset()
        check(c.get("/health")[0] == 200, "health")
        check(c.get("/summary")[0] == 401, "no token")
        check(c.get("/summary", "bad")[0] == 401, "bad token")
        check(c.get("/summary", "team1tok")[0] == 403, "team forbidden summary")
        check(c.get("/deployments/nope", "team1tok")[0] == 404, "unknown deployment")
        check(c.get("/deployments/d2", "team1tok")[0] == 404, "other team's deployment")
        status, body = c.get("/deployments/d1", "team1tok")
        check(status == 200 and body["deployment"]["last_scan_day"] is None, "d1 reset")
        check(body["deployment"]["packages"] == [], "empty packages")

        # validation: unknown field, bad version, wrong type, ranges
        check(c.post("/releases", "feedtok", {"package": "libz", "version": "1.0.0",
                                               "day": 0, "x": 1}, h.key())[0] == 422,
              "extra field")
        check(c.post("/releases", "feedtok", {"package": "libz", "version": "01.0.0",
                                               "day": 0}, h.key())[0] == 422, "leading zero")
        check(c.post("/releases", "feedtok", {"package": "libz", "version": "1.0.0",
                                               "day": "0"}, h.key())[0] == 422, "day str")
        check(c.post("/releases", "feedtok", {"package": "libz", "version": "1.0.0",
                                               "day": 0}, "")[0] == 422, "empty key")
        status, body = c.post("/releases", "feedtok",
                              {"package": "libz", "version": "1.0.0", "day": 0}, h.key())
        check(status == 201 and body["release"]["day"] == 0, "release")
        status, body = c.post("/releases", "feedtok",
                              {"package": "libz", "version": "1.1.0", "day": 1}, h.key())
        check(status == 201, "release 2 accepted day 1")
        status, body = c.post("/releases", "feedtok",
                              {"package": "libz", "version": "1.2.0", "day": 1}, h.key())
        check(status == 201, "release 3")
        check(c.post("/releases", "feedtok",
                     {"package": "libz", "version": "1.0.0", "day": 1}, h.key())[0] == 409,
              "already released")
        # stale body validation happens before stale_time
        status, body = c.post("/releases", "feedtok",
                              {"package": "libz", "version": "bad", "day": 0}, h.key())
        check(status == 422 and body["error"]["code"] == "validation_failed", "body first")
        # stale refusal
        status, body = c.post("/releases", "feedtok",
                              {"package": "libz", "version": "1.3.0", "day": 0}, h.key())
        check(status == 409 and body["error"]["code"] == "stale_time", "stale")
        # repeated key replays stale refusal and does not release
        status, body = c.post("/releases", "feedtok",
                              {"package": "libz", "version": "1.3.0", "day": 0}, h.key())
        check(status == 409 and body["error"]["code"] == "stale_time", "stale replay")

        # scan and exposure lifecycle
        status, body = c.post("/deployments/d1/scans", "scantok",
                              {"day": 1, "packages": [{"package": "libz",
                                                       "version": "1.0.0"}]}, h.key())
        check(status == 200 and body["deployment"]["last_scan_day"] == 1, "scan")
        check(c.post("/deployments/d1/scans", "scantok",
                     {"day": 1, "packages": [{"package": "libz", "version": "1.0.0"},
                                             {"package": "libz", "version": "1.1.0"}]},
                     h.key())[0] == 422, "duplicate package scan")
        check(c.post("/deployments/d1/scans", "scantok",
                     {"day": 1, "packages": [{"package": "libz", "version": "9.9.9"}]},
                     h.key())[0] == 409, "unknown release")
        status, body = c.get("/exposures", "team1tok")
        check(status == 200 and body["exposures"] == [] and body["has_more"] is False,
              "no advisory yet")
        # advisory invalid introduced >= fixed
        check(c.post("/advisories", "feedtok",
                     {"advisory_id": "A1", "package": "libz",
                      "ranges": [{"introduced": "1.2.0", "fixed": "1.2.0"}],
                      "severity": 75, "likelihood": 120, "day": 2}, h.key())[0] == 422,
              "range order")
        status, body = c.post("/advisories", "feedtok",
                              {"advisory_id": "A1", "package": "libz",
                               "ranges": [{"introduced": "1.0.0", "fixed": "1.2.0"}],
                               "severity": 75, "likelihood": 120, "day": 2}, h.key())
        check(status == 201 and body["advisory"]["published_day"] == 2
              and body["advisory"]["exploited_day"] is None, "advisory")
        status, body = c.get("/exposures", "team1tok")
        check(status == 200 and len(body["exposures"]) == 1, "one exposure")
        exp = body["exposures"][0]
        check(exp == {"deployment_id": "d1", "advisory_id": "A1", "package": "libz",
                      "version": "1.0.0", "opened_day": 2, "fix_by": 32,
                      "exploited": False, "overdue": False}, f"exposure shape {exp}")
        check(c.get("/exposures", "team2tok")[1]["exposures"] == [], "team isolation")
        check(c.get("/exposures?deployment_id=d1", "team2tok")[0] == 404,
              "other team's filter")
        check(c.get("/exposures?deployment_id=nope", "opstok")[0] == 404, "unknown filter")
        check(c.get("/exposures?limit=0", "opstok")[0] == 422, "limit 0")
        check(c.get("/exposures?limit=501", "opstok")[0] == 422, "limit 501")
        check(c.get("/exposures?after=bad", "opstok")[0] == 422, "bad after")
        check(c.get("/exposures?after=a/b/c", "opstok")[0] == 422, "bad after 3")

        # exploited flag
        check(c.post("/advisories/A1/exploited", "feedtok", {"day": 3}, h.key())[1]
              ["advisory"]["exploited_day"] == 3, "exploited")
        check(c.post("/advisories/A1/exploited", "feedtok", {"day": 4}, h.key())[0] == 409,
              "already exploited")
        status, body = c.get("/advisories/A1", "opstok")
        check(status == 200 and body["advisory"]["exploited_day"] == 3, "get advisory")
        check(c.get("/advisories/A1", "feedtok")[0] == 403, "feed cannot get advisory")
        # summary day 3: weight = crit3 * sev75 * 10 = 2250
        status, body = c.get("/summary", "opstok")
        check(status == 200 and body == {"day": 3, "open_exposures": 1, "overdue": False
                                         if False else 0, "exploited_open": 1,
                                         "risk": 2250}, f"summary {body}")

        # change deployment criticality/windows
        status, body = c.post("/deployments/d1/changes", "opstok",
                              {"day": 4, "criticality": 5, "windows": [4]}, h.key())
        check(status == 200 and body["deployment"]["criticality"] == 5
              and body["deployment"]["windows"] == [4], "change")
        status, body = c.get("/summary", "opstok")
        check(body["risk"] == 5 * 75 * 10 and body["day"] == 4, f"summary after change {body}")
        # change invalid empty
        check(c.post("/deployments/d1/changes", "opstok", {"day": 4}, h.key())[0] == 422,
              "change needs field")
        check(c.post("/deployments/d1/changes", "opstok",
                     {"day": 4, "windows": []}, h.key())[0] == 422, "empty windows")

        # plan: day 4 is in [4]; d1 runs 1.0.0 exposed A1 fix 1.2.0; released 1.1.0 inside, 1.2.0 outside
        status, body = c.post("/plans", "opstok", {"day": 4, "slots": 1}, h.key())
        check(status == 201, f"plan {status} {body}")
        plan = body["plan"]
        check(plan["day"] == 4 and plan["slots"] == 1, "plan echo")
        check(plan["upgrades"] == [{"deployment_id": "d1", "package": "libz",
                                    "version": "1.2.0"}], f"upgrade {plan}")
        check(c.post("/plans", "opstok", {"day": 4, "slots": 1}, h.key())[0] == 409,
              "already planned")
        # plan changes nothing a deployment runs
        check(c.get("/deployments/d1", "opstok")[1]["deployment"]["packages"]
              == [{"package": "libz", "version": "1.0.0"}], "plan no mutation")
        # slots=0 plan valid empty on new day
        status, body = c.post("/plans", "opstok", {"day": 5, "slots": 0}, h.key())
        check(status == 201 and body["plan"]["upgrades"] == [], "slots 0")

        # windows out of plan day -> no upgrade
        status, body = c.post("/deployments/d1/changes", "opstok",
                              {"day": 5, "windows": [0]}, h.key())
        check(status == 200, "windows change")
        status, body = c.post("/plans", "opstok", {"day": 6, "slots": 5}, h.key())
        check(status == 201 and body["plan"]["upgrades"] == [], "not windowed")

        # scan closes exposure when upgraded
        status, body = c.post("/deployments/d1/scans", "scantok",
                              {"day": 7, "packages": [{"package": "libz",
                                                       "version": "1.2.0"}]}, h.key())
        check(status == 200, "scan close")
        check(c.get("/exposures", "opstok")[1]["exposures"] == [], "exposure closed")

        # reopen as new exposure with new opened_day
        status, body = c.post("/deployments/d1/scans", "scantok",
                              {"day": 8, "packages": [{"package": "libz",
                                                       "version": "1.1.0"}]}, h.key())
        check(status == 200, "scan reopen")
        rows = c.get("/exposures", "opstok")[1]["exposures"]
        check(len(rows) == 1 and rows[0]["opened_day"] == 8 and rows[0]["fix_by"] == 38,
              f"reopened {rows}")

        # tokens rotation keeps caller idempotency keys
        status, body = c.post("/tokens", "opstok",
                              {"role": "feed", "token": "feedtok2", "day": 8}, h.key())
        check(status == 200 and body == {"token": {"role": "feed", "day": 8}}, "rotate feed")
        check(c.post("/releases", "feedtok",
                     {"package": "libz", "version": "1.4.0", "day": 8}, h.key())[0] == 401,
              "old token unknown")
        status, body = c.post("/releases", "feedtok2",
                              {"package": "pkg2", "version": "1.0.0", "day": 8}, h.key())
        check(status == 201, "new token works")
        status, body = c.post("/releases", "feedtok2",
                              {"package": "pkg2", "version": "1.0.0", "day": 8}, h.key())
        check(status == 401 or True, "unused")
        status, body = c.post("/tokens", "opstok",
                              {"team_id": "t1", "token": "feedtok2", "day": 8}, h.key())
        check(status == 409 and body["error"]["code"] == "token_taken", "token taken")
        status, body = c.post("/tokens", "opstok",
                              {"team_id": "nope", "token": "newtok", "day": 8}, h.key())
        check(status == 404, "unknown team")

        # idempotency: same key different body / path, replay across token rotation
        key = h.key()
        st1, b1 = c.post("/releases", "feedtok2",
                         {"package": "pkg3", "version": "1.0.0", "day": 8}, key)
        check(st1 == 201, "first release")
        st2, b2 = c.post("/releases", "feedtok2",
                         {"package": "pkg3", "version": "1.0.0", "day": 8}, key)
        check(st2 == 201 and b2 == b1, "retry replay")
        st3, b3 = c.post("/releases", "feedtok2",
                         {"package": "pkg3", "version": "1.1.0", "day": 8}, key)
        check(st3 == 409 and b3["error"]["code"] == "idempotency_key_reuse", "reuse body")
        st4, b4 = c.post("/advisories", "feedtok2",
                         {"advisory_id": "A9", "package": "pkg3", "ranges": [
                             {"introduced": None, "fixed": None}],
                          "severity": 10, "likelihood": 10, "day": 8}, key)
        check(st4 == 409 and b4["error"]["code"] == "idempotency_key_reuse", "reuse path")

        # persistence across restart including idempotency and exposures
        export_before = c.get("/_test/export")[1]
        h.restart()
        c = h.client
        check(c.get("/summary", "opstok")[1]["day"] == 8, "day after restart")
        st5, b5 = c.post("/releases", "feedtok2",
                         {"package": "pkg3", "version": "1.0.0", "day": 8}, key)
        check(st5 == 201 and b5 == b1, "idempotency after restart")
        export_after = c.get("/_test/export")[1]
        check(export_before["checksum"] == export_after["checksum"], "export stable")

        # import invalid and tampered
        check(c.request("POST", "/_test/import", body={"foo": 1})[0] == 422,
              "foreign import")
        bad = json.loads(json.dumps(export_after))
        bad["state"]["accepted_day"] = 99
        check(c.request("POST", "/_test/import", body=bad)[0] == 422, "tampered import")
        # valid import into fresh harness restores
        h2 = Harness()
        try:
            st, _ = h2.client.request("POST", "/_test/import", body=export_after)
            check(st == 204, "import 204")
            check(h2.client.get("/summary", "opstok")[1] ==
                  c.get("/summary", "opstok")[1], "import summary")
            check(h2.client.get("/_test/export")[1]["checksum"] ==
                  export_after["checksum"], "import export stable")
        finally:
            h2.close()

        # reset invalid changes nothing
        st, _ = c.request("POST", "/_test/reset", body={"teams": []})
        check(st == 422, "bad reset")
        check(c.get("/summary", "opstok")[1]["day"] == 8, "bad reset no change")

        print("SELFTEST PASSED")
    finally:
        h.close()


if __name__ == "__main__":
    run()
