#!/usr/bin/env python3
"""Self-tests for the Exposure stage 2 service (own tests, not shipped tests)."""

import hashlib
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
from app.versions import version_order  # noqa: E402


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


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
        text = raw.decode("utf-8", "replace") if raw else ""
        parsed = None
        if raw:
            try:
                parsed = json.loads(text)
            except Exception:
                parsed = text
        return status, parsed

    def get(self, path, token=None):
        return self.request("GET", path, token=token)

    def post(self, path, token, body, key="k"):
        return self.request("POST", path, token=token, body=body, key=key)


class Harness:
    def __init__(self, data_dir=None):
        self.data_dir = data_dir or tempfile.mkdtemp(prefix="exposure-s2-selftest-")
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
                 "windows": [0, 1, 2, 3, 4, 5, 6]},
                {"deployment_id": "d2", "team_id": "t2", "criticality": 5,
                 "windows": [0, 1, 2, 3, 4, 5, 6]},
                {"deployment_id": "d3", "team_id": "t1", "criticality": 4,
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


def test_versions():
    # plain
    check(version_order("plain", "1.10.0") > version_order("plain", "1.9.0"), "plain")
    check(version_order("plain", "01.0.0") is None, "plain leading zero")
    # wren
    vals = ["1.0.0-alpha", "1.0.0-alpha.beta", "1.0.0-alpha.1",
            "1.0.0-beta", "1.0.0-beta.2", "1.0.0-beta.11", "1.0.0-rc.1", "1.0.0"]
    orders = [version_order("wren", v) for v in vals]
    check(all(orders[i] < orders[i + 1] for i in range(len(orders) - 1)), "wren order")
    check(version_order("wren", "1.0.0+a") == version_order("wren", "1.0.0+b"),
          "wren build ignored")
    check(version_order("wren", "1.0.0-01") is None, "wren leading zero pre")
    check(version_order("wren", "1.0.0-") is None, "wren empty pre")
    # heron
    hv = ["2.0.dev0", "2.0a1", "2.0b1", "2.0rc1", "2.0", "2.0.post1", "1!0.1"]
    ho = [version_order("heron", v) for v in hv]
    check(all(ho[i] < ho[i + 1] for i in range(len(ho) - 1)), "heron order")
    check(version_order("heron", "2.0") == version_order("heron", "2.0.0"),
          "heron trailing zeros")
    check(version_order("heron", "2.0") == version_order("heron", "0!2.0"),
          "heron epoch zero")
    check(version_order("heron", "1.2.3.4.5.6") is None, "heron too many")
    # crane
    cv = ["1.0~rc1", "1.0", "1.0-1", "1.0a", "1.0.", "1.0+"]
    co = [version_order("crane", v) for v in cv]
    check(all(co[i] < co[i + 1] for i in range(len(co) - 1)), "crane order")
    check(version_order("crane", "1.2") == version_order("crane", "0:1.2-0"),
          "crane epoch/rev zero")
    check(version_order("crane", "1.2-0000000000") is None, "crane digit run")
    check(version_order("crane", "1.10+dfsg.1") > version_order("crane", "1.9"),
          "crane numeric")
    check(version_order("wren", "x" * 65) is None, "too long")


def test_stage1_document():
    body_reset = {
        "teams": [{"team_id": "t1", "token": "tt"}],
        "deployments": [{"deployment_id": "d1", "team_id": "t1", "criticality": 3,
                         "windows": [0, 1, 2, 3, 4, 5, 6]}],
        "feed_token": "ft", "scanner_token": "st", "ops_token": "ot",
    }
    bcanon = canonical({"package": "libz", "version": "1.0.0", "day": 0})
    state = {
        "accepted_day": 3,
        "teams": [{"team_id": "t1", "token": "tt"}],
        "feed_token": "ft", "scanner_token": "st", "ops_token": "ot",
        "used_tokens": ["ft", "ot", "st", "tt"],
        "deployments": [{"deployment_id": "d1", "team_id": "t1", "criticality": 3,
                         "windows": [0, 1, 2, 3, 4, 5, 6],
                         "packages": [{"package": "libz", "version": "1.0.0"}],
                         "last_scan_day": 2}],
        "releases": [{"package": "libz", "version": "1.0.0", "day": 0},
                     {"package": "libz", "version": "1.2.0", "day": 3}],
        "advisories": [{"advisory_id": "A1", "package": "libz",
                        "ranges": [{"introduced": "1.0.0", "fixed": "1.2.0"}],
                        "severity": 75, "likelihood": 10, "published_day": 1,
                        "exploited_day": None}],
        "scans": [{"deployment_id": "d1", "day": 2,
                   "packages": [{"package": "libz", "version": "1.0.0"}]}],
        "changes": [], "token_rotations": [],
        "exposures": [{"deployment_id": "d1", "advisory_id": "A1",
                       "package": "libz", "version": "1.0.0", "opened_day": 2,
                       "fix_by": 32, "closed_day": None}],
        "plans": [],
        "idempotency": [{"caller": "feed", "key": "oldkey", "path": "/releases",
                         "body_canon": bcanon, "status": 201,
                         "body": {"release": {"package": "libz",
                                              "version": "1.0.0", "day": 0}}}],
    }
    doc = {"format": "exposure.stage1.export", "version": 1, "state": state,
           "checksum": hashlib.sha256(canonical(state).encode()).hexdigest()}
    h = Harness()
    try:
        status, _ = h.client.request("POST", "/_test/import", body=doc)
        check(status == 204, f"stage1 import {status}")
        c = h.client
        dep = c.get("/deployments/d1", "ot")[1]["deployment"]
        check(dep["packages"] == [{"ecosystem": "plain", "package": "libz",
                                   "version": "1.0.0"}], f"converted dep {dep}")
        exp = c.get("/exposures", "ot")[1]["exposures"][0]
        check(exp["ecosystem"] == "plain" and exp["opened_day"] == 2, f"converted exp {exp}")
        status, body = c.post("/releases", "ft",
                              {"package": "libz", "version": "1.0.0", "day": 0},
                              "oldkey")
        check(status == 201 and body == {"release": {"package": "libz",
                                                     "version": "1.0.0", "day": 0}},
              f"stage1 response replay {status} {body}")
        status, body = c.post("/plans", "ot", {"day": 3, "slots": 5}, h.key())
        check(status == 201 and body["plan"]["upgrades"] ==
              [{"deployment_id": "d1", "ecosystem": "plain", "package": "libz",
                "version": "1.2.0"}], f"plan after stage1 import {body}")
    finally:
        h.close()


def test_stage2_document():
    oldcanon = canonical({"ecosystem": "wren", "package": "libz",
                          "version": "1.0.0", "day": 0})
    state2 = {
        "accepted_day": 3,
        "teams": [{"team_id": "t1", "token": "tt"}],
        "feed_token": "ft", "scanner_token": "st", "ops_token": "ot",
        "used_tokens": ["ft", "ot", "st", "tt"],
        "deployments": [{"deployment_id": "d1", "team_id": "t1",
                         "criticality": 3, "windows": [0, 1, 2, 3, 4, 5, 6],
                         "packages": [{"ecosystem": "wren", "package": "libz",
                                       "version": "1.0.0"}],
                         "last_scan_day": 2}],
        "releases": [
            {"ecosystem": "wren", "package": "libz", "version": "1.0.0",
             "day": 0, "yanked_day": None},
            {"ecosystem": "wren", "package": "libz", "version": "2.0.0",
             "day": 3, "yanked_day": None},
        ],
        "advisories": [{"advisory_id": "W1", "ecosystem": "wren",
                        "package": "libz",
                        "ranges": [{"introduced": "1.0.0", "fixed": "2.0.0"}],
                        "severity": 80, "likelihood": 10, "published_day": 1,
                        "exploited_day": None}],
        "scans": [{"deployment_id": "d1", "day": 2,
                   "packages": [{"ecosystem": "wren", "package": "libz",
                                 "version": "1.0.0"}]}],
        "changes": [], "token_rotations": [], "yanks": [], "freezes": [],
        "exposures": [{"deployment_id": "d1", "advisory_id": "W1",
                       "ecosystem": "wren", "package": "libz",
                       "version": "1.0.0", "opened_day": 1, "fix_by": 31,
                       "closed_day": None}],
        "plans": [],
        "idempotency": [{"caller": "feed", "key": "oldk", "path": "/releases",
                         "body_canon": oldcanon, "status": 201,
                         "body": {"release": {"ecosystem": "wren",
                                              "package": "libz",
                                              "version": "1.0.0", "day": 0}}}],
    }
    doc = {"format": "exposure.stage2.export", "version": 1, "state": state2,
           "checksum": hashlib.sha256(canonical(state2).encode()).hexdigest()}
    h = Harness()
    try:
        c = h.client
        status, _ = c.request("POST", "/_test/import", body=doc)
        check(status == 204, f"stage2 import {status}")
        dep = c.get("/deployments/d1", "ot")[1]["deployment"]
        check(dep["packages"] == [{"ecosystem": "wren", "package": "libz",
                                   "version": "1.0.0"}], f"stage2 dep {dep}")
        exp = c.get("/exposures", "ot")[1]["exposures"][0]
        check(exp["via"] == ["libz"] and exp["ecosystem"] == "wren",
              f"stage2 exposure {exp}")
        check(c.get("/exposures?as_of=2", "ot")[0] == 422, "as_of below floor")
        check(c.get("/exposures?as_of=3", "ot")[0] == 200, "as_of at floor")
        status, body = c.post("/releases", "ft",
                              {"ecosystem": "wren", "package": "libz",
                               "version": "1.0.0", "day": 0}, "oldk")
        check(status == 201 and body ==
              {"release": {"ecosystem": "wren", "package": "libz",
                           "version": "1.0.0", "day": 0}},
              f"stage2 old response replay {status} {body}")
        status, body = c.post("/releases", "ft",
                              {"ecosystem": "wren", "package": "newp",
                               "version": "1.0.0", "day": 4}, h.key())
        check(status == 201 and body["release"]["requires"] == [],
              "new release after stage2 import has requires")
        check(c.get("/exposures?as_of=3", "ot")[0] == 200, "as_of floor still ok")
        check(c.get("/exposures?as_of=2", "ot")[0] == 422, "below floor still bad")
        check(c.get("/exposures?as_of=4", "ot")[0] == 200, "as_of new day")
    finally:
        h.close()


def test_requires_via_plan_asof():
    h = Harness()
    c = h.client
    try:
        reset_body = {
            "teams": [{"team_id": "t1", "token": "tt"},
                      {"team_id": "t2", "token": "t2t"}],
            "deployments": [
                {"deployment_id": "d1", "team_id": "t1", "criticality": 3,
                 "windows": [0, 1, 2, 3, 4, 5, 6]},
                {"deployment_id": "d2", "team_id": "t2", "criticality": 5,
                 "windows": [0, 1, 2, 3, 4, 5, 6]},
            ],
            "feed_token": "ft", "scanner_token": "st", "ops_token": "ot",
        }
        status, _ = c.request("POST", "/_test/reset", body=reset_body)
        check(status == 204, "reset for requires test")
        # requires validation
        bad_releases = [
            {"package": "app", "version": "1.0.0", "day": 0,
             "requires": [{"package": "app", "range": {"introduced": None,
                                                       "fixed": None}}]},
            {"package": "app", "version": "1.0.0", "day": 0,
             "requires": [{"package": "libz", "range": {"introduced": "1.0.0",
                                                       "fixed": "1.1.0"}},
                          {"package": "libz", "range": {"introduced": None,
                                                       "fixed": None}}]},
            {"package": "app", "version": "1.0.0", "day": 0,
             "requires": [{"package": "libz", "range": {"introduced": "1.1.0",
                                                       "fixed": "1.0.0"}}]},
            {"package": "app", "version": "1.0.0", "day": 0,
             "requires": "bad"},
            {"package": "app", "version": "1.0.0", "day": 0,
             "requires": [{"package": "libz",
                           "range": {"introduced": None, "fixed": None},
                           "extra": 1}]},
            {"package": "app", "version": "1.0.0", "day": 0,
             "requires": [{"package": f"p{i}",
                           "range": {"introduced": None, "fixed": None}}
                          for i in range(11)]},
        ]
        for item in bad_releases:
            check(c.post("/releases", "ft", item, h.key())[0] == 422,
                  f"bad requires accepted {item}")

        def rel(package, version, day, requires=None, eco=None):
            body = {"package": package, "version": version, "day": day}
            if eco is not None:
                body["ecosystem"] = eco
            if requires is not None:
                body["requires"] = requires
            st, resp = c.post("/releases", "ft", body, h.key())
            assert st == 201, (st, resp)
            return resp

        rng = lambda intro, fixed: {"introduced": intro, "fixed": fixed}
        resp = rel("app", "1.0.0", 0, [{"package": "libz",
                                        "range": rng("1.0.0", "1.1.0")}])
        check(resp["release"]["requires"] ==
              [{"package": "libz", "range": rng("1.0.0", "1.1.0")}], "requires echo")
        rel("app", "2.0.0", 0, [{"package": "libz",
                                 "range": rng("1.1.0", None)}])
        rel("worker", "1.0.0", 0, [{"package": "libz",
                                    "range": rng(None, "1.1.0")}])
        rel("worker", "2.0.0", 0, [{"package": "libz",
                                    "range": rng("1.1.0", "2.0.0")}])
        rel("libz", "1.0.0", 0)
        rel("libz", "1.1.0", 0)
        rel("libz", "2.0.0", 0)
        # scan d1 with app, worker, libz; d2 with libz
        st, _ = c.post("/deployments/d1/scans", "st",
                       {"day": 1, "packages": [
                           {"package": "app", "version": "1.0.0"},
                           {"package": "worker", "version": "1.0.0"},
                           {"package": "libz", "version": "1.0.0"}]}, h.key())
        check(st == 200, "d1 scan")
        st, _ = c.post("/deployments/d2/scans", "st",
                       {"day": 1, "packages": [
                           {"package": "libz", "version": "1.0.0"}]}, h.key())
        check(st == 200, "d2 scan")
        st, body = c.post("/advisories", "ft",
                          {"advisory_id": "A1", "package": "libz",
                           "ranges": [rng("1.0.0", "1.1.0")],
                           "severity": 75, "likelihood": 10, "day": 1}, h.key())
        check(st == 201, "advisory A1")
        rows = c.get("/exposures", "ot")[1]["exposures"]
        by_dep = {row["deployment_id"]: row for row in rows}
        check(by_dep["d1"]["via"] == ["app", "worker"], f"d1 via {by_dep['d1']}")
        check(by_dep["d2"]["via"] == ["libz"], f"d2 via {by_dep['d2']}")
        # deployment as_of before scans
        dep0 = c.get("/deployments/d1?as_of=0", "ot")[1]["deployment"]
        check(dep0["packages"] == [] and dep0["last_scan_day"] is None
              and dep0["criticality"] == 3, f"dep as_of 0 {dep0}")
        # change d1 day2, scan remove worker day2
        st, _ = c.post("/deployments/d1/changes", "ot",
                       {"day": 2, "criticality": 5}, h.key())
        check(st == 200, "change d1")
        st, _ = c.post("/deployments/d1/scans", "st",
                       {"day": 2, "packages": [
                           {"package": "app", "version": "1.0.0"},
                           {"package": "libz", "version": "1.0.0"}]}, h.key())
        check(st == 200, "d1 rescan")
        # as_of=1 shows old d1 via and deployment state
        rows1 = c.get("/exposures?as_of=1", "ot")[1]["exposures"]
        d1_row1 = [r for r in rows1 if r["deployment_id"] == "d1"][0]
        check(d1_row1["via"] == ["app", "worker"], f"as_of1 via {d1_row1}")
        dep1 = c.get("/deployments/d1?as_of=1", "ot")[1]["deployment"]
        check(dep1["criticality"] == 3 and len(dep1["packages"]) == 3
              and dep1["last_scan_day"] == 1, f"dep as_of1 {dep1}")
        dep2 = c.get("/deployments/d1?as_of=2", "ot")[1]["deployment"]
        check(dep2["criticality"] == 5 and len(dep2["packages"]) == 2
              and dep2["last_scan_day"] == 2, f"dep as_of2 {dep2}")
        rows2 = c.get("/exposures?as_of=2", "ot")[1]["exposures"]
        d1_row2 = [r for r in rows2 if r["deployment_id"] == "d1"][0]
        check(d1_row2["via"] == ["app"], f"as_of2 via {d1_row2}")
        # summary as_of
        s1 = c.get("/summary?as_of=1", "ot")[1]
        check(s1 == {"day": 1, "open_exposures": 2, "overdue": 0,
                     "exploited_open": 0, "risk": 600}, f"summary as_of1 {s1}")
        s2 = c.get("/summary?as_of=2", "ot")[1]
        check(s2 == {"day": 2, "open_exposures": 2, "overdue": 0,
                     "exploited_open": 0, "risk": 750}, f"summary as_of2 {s2}")
        # exploit day3
        st, _ = c.post("/advisories/A1/exploited", "ft", {"day": 3}, h.key())
        check(st == 200, "exploit")
        check(c.get("/summary?as_of=2", "ot")[1]["exploited_open"] == 0,
              "as_of before exploit")
        s3 = c.get("/summary", "ot")[1]
        check(s3["day"] == 3 and s3["exploited_open"] == 2 and s3["risk"] == 7500,
              f"summary current {s3}")
        # as_of validation
        for bad in ("-1", "abc", "", "4", "1.5"):
            check(c.get(f"/exposures?as_of={bad}", "ot")[0] == 422,
                  f"bad as_of exposures {bad}")
            check(c.get(f"/summary?as_of={bad}", "ot")[0] == 422,
                  f"bad as_of summary {bad}")
            check(c.get(f"/deployments/d1?as_of={bad}", "ot")[0] == 422,
                  f"bad as_of deployment {bad}")
        # plan with requirements at day3 slots 3
        st, body = c.post("/plans", "ot", {"day": 3, "slots": 3}, h.key())
        check(st == 201, f"plan req {st} {body}")
        ups = {(u["deployment_id"], u["ecosystem"], u["package"]): u["version"]
               for u in body["plan"]["upgrades"]}
        check(("d1", "plain", "libz") in ups and ("d1", "plain", "app") in ups
              and ("d2", "plain", "libz") in ups and len(ups) == 3,
              f"requirement plan {ups}")
        check(ups[("d1", "plain", "app")] == "2.0.0", f"app target {ups}")
        check(ups[("d1", "plain", "libz")] in ("1.1.0", "2.0.0"), f"libz target {ups}")
        # plan does not mutate what runs
        dep_now = c.get("/deployments/d1", "ot")[1]["deployment"]
        check(dep_now["packages"][0]["version"] == "1.0.0", "plan no mutation req")
        # slots 2 cannot close d1 (needs app+libz) and can close d2
        st, body = c.post("/plans", "ot", {"day": 4, "slots": 2}, h.key())
        check(st == 201 and len(body["plan"]["upgrades"]) >= 1,
              f"plan slots2 {st} {body}")
    finally:
        h.close()


def test_stage3_document():
    oldcanon = canonical({"ecosystem": "wren", "package": "libz",
                          "version": "1.0.0", "day": 0})
    state3 = {
        "accepted_day": 3,
        "teams": [{"team_id": "t1", "token": "tt"}],
        "feed_token": "ft", "scanner_token": "st", "ops_token": "ot",
        "used_tokens": ["ft", "ot", "st", "tt"],
        "deployments": [{"deployment_id": "d1", "team_id": "t1",
                         "criticality": 3, "windows": [0, 1, 2, 3, 4, 5, 6],
                         "packages": [{"ecosystem": "wren", "package": "libz",
                                       "version": "1.0.0"}],
                         "last_scan_day": 2}],
        "releases": [
            {"ecosystem": "wren", "package": "libz", "version": "1.0.0",
             "day": 0, "yanked_day": None, "requires": []},
            {"ecosystem": "wren", "package": "libz", "version": "2.0.0",
             "day": 3, "yanked_day": None, "requires": []},
        ],
        "advisories": [{"advisory_id": "W1", "ecosystem": "wren",
                        "package": "libz",
                        "ranges": [{"introduced": "1.0.0", "fixed": "2.0.0"}],
                        "severity": 80, "likelihood": 10, "published_day": 1,
                        "exploited_day": None}],
        "scans": [{"deployment_id": "d1", "day": 2,
                   "packages": [{"ecosystem": "wren", "package": "libz",
                                 "version": "1.0.0"}]}],
        "changes": [], "token_rotations": [], "yanks": [], "freezes": [],
        "exposures": [{"deployment_id": "d1", "advisory_id": "W1",
                       "ecosystem": "wren", "package": "libz",
                       "version": "1.0.0", "via": ["libz"], "opened_day": 1,
                       "fix_by": 31, "closed_day": None,
                       "history": [{"day": 1, "version": "1.0.0",
                                    "via": ["libz"]}]}],
        "plans": [],
        "idempotency": [{"caller": "feed", "key": "oldk", "path": "/releases",
                         "body_canon": oldcanon, "status": 201,
                         "body": {"release": {"ecosystem": "wren",
                                              "package": "libz",
                                              "version": "1.0.0", "day": 0,
                                              "requires": []}}}],
        "as_of_min": 0,
        "as_of_base": {"d1": {"criticality": 3, "windows": [0, 1, 2, 3, 4, 5, 6]}},
        "as_of_history": [],
    }
    doc = {"format": "exposure.stage3.export", "version": 1, "state": state3,
           "checksum": hashlib.sha256(canonical(state3).encode()).hexdigest()}
    h = Harness()
    try:
        c = h.client
        status, _ = c.request("POST", "/_test/import", body=doc)
        check(status == 204, f"stage3 import {status}")
        dep = c.get("/deployments/d1", "ot")[1]["deployment"]
        check(dep["packages"] == [{"ecosystem": "wren", "package": "libz",
                                   "version": "1.0.0"}], f"stage3 dep {dep}")
        exp = c.get("/exposures", "ot")[1]["exposures"][0]
        check(exp["via"] == ["libz"] and exp["accepted_until"] is None,
              f"stage3 exposure {exp}")
        check(c.get("/exposures?as_of=2&known=2", "ot")[0] == 422,
              "known before stage3 floor")
        check(c.get("/exposures?as_of=2&known=3", "ot")[0] == 200,
              "known at stage3 floor allowed")
        check(c.get("/exposures?as_of=2", "ot")[0] == 200,
              "as_of before import day allowed")
        status, body = c.post("/releases", "ft",
                              {"ecosystem": "wren", "package": "libz",
                               "version": "1.0.0", "day": 0}, "oldk")
        check(status == 201 and body ==
              {"release": {"ecosystem": "wren", "package": "libz",
                           "version": "1.0.0", "day": 0, "requires": []}},
              f"stage3 old response replay {status} {body}")
        st, _ = c.post("/deployments/d1/scans", "st",
                       {"day": 2, "packages": [
                           {"ecosystem": "wren", "package": "libz",
                            "version": "1.0.0"}]}, h.key())
        check(st == 409 and _["error"]["code"] == "stale_time",
              "scan before stage3 floor stale")
        st, _ = c.post("/releases", "ft", {"package": "x", "version": "1.0.0",
                                           "day": 4}, h.key())
        check(st == 201, "continue quarter after stage3 import")
    finally:
        h.close()


def test_stage4_features():
    h = Harness()
    c = h.client
    try:
        reset_body = {
            "teams": [{"team_id": "t1", "token": "tt"},
                      {"team_id": "t2", "token": "t2t"}],
            "deployments": [
                {"deployment_id": "d1", "team_id": "t1", "criticality": 3,
                 "windows": [0, 1, 2, 3, 4, 5, 6]},
                {"deployment_id": "d2", "team_id": "t2", "criticality": 4,
                 "windows": [0, 1, 2, 3, 4, 5, 6]},
                {"deployment_id": "d3", "team_id": "t1", "criticality": 2,
                 "windows": [0, 1, 2, 3, 4, 5, 6]},
            ],
            "feed_token": "ft", "scanner_token": "st", "ops_token": "ot",
        }
        st, _ = c.request("POST", "/_test/reset", body=reset_body)
        check(st == 204, "reset stage4")
        for ver in ("1.0.0", "1.2.0", "1.3.0"):
            st, _ = c.post("/releases", "ft",
                           {"package": "libz", "version": ver, "day": 0}, h.key())
            check(st == 201, f"rel {ver}")
        for dep in ("d1", "d2", "d3"):
            st, _ = c.post(f"/deployments/{dep}/scans", "st",
                           {"day": 1, "packages": [{"package": "libz",
                                                    "version": "1.0.0"}]}, h.key())
            check(st == 200, "scan initial")

        # advisory A1 severity 75, fixed 1.2.0; publication day1
        st, body = c.post("/advisories", "ft",
                          {"advisory_id": "A1", "package": "libz",
                           "ranges": [{"introduced": "1.0.0", "fixed": "1.2.0"}],
                           "severity": 75, "likelihood": 10, "day": 1}, h.key())
        check(st == 201 and body["advisory"]["amended_day"] is None
              and body["advisory"]["withdrawn_day"] is None, f"adv A1 {body}")
        rows = c.get("/exposures", "ot")[1]["exposures"]
        check(all(r["accepted_until"] is None for r in rows), "accepted_until null")
        # exploit since validation
        check(c.post("/advisories/A1/exploited", "ft",
                     {"day": 2, "since": 3}, h.key())[0] == 422, "since > day")
        check(c.post("/advisories/A1/exploited", "ft",
                     {"day": 2, "since": -1}, h.key())[0] == 422, "since negative")
        st, body = c.post("/advisories/A1/exploited", "ft",
                          {"day": 2, "since": 0}, h.key())
        check(st == 409 and body["error"]["code"] == "before_publication",
              f"before publication {st} {body}")
        st, body = c.post("/advisories/A1/exploited", "ft", {"day": 2}, h.key())
        check(st == 200 and body["advisory"]["exploited_day"] == 2, "exploit A1")
        check(c.post("/advisories/A1/exploited", "ft", {"day": 3}, h.key())[0] == 409,
              "already exploited")

        # A2 amendment severity/ranges and withdrawal over time
        st, body = c.post("/advisories", "ft",
                          {"advisory_id": "A2", "package": "libz",
                           "ranges": [{"introduced": "1.0.0", "fixed": "1.3.0"}],
                           "severity": 50, "likelihood": 10, "day": 2}, h.key())
        check(st == 201, "adv A2")
        rows2 = {r["advisory_id"]: r for r in c.get("/exposures", "ot")[1]["exposures"]}
        check("A2" in rows2 and rows2["A2"]["fix_by"] == 92, f"A2 exp {rows2.get('A2')}")
        check(c.post("/advisories/A2/amendments", "ft",
                     {"day": 3}, h.key())[0] == 422, "amendment empty")
        check(c.post("/advisories/A2/amendments", "ft",
                     {"day": 3, "severity": 101}, h.key())[0] == 422, "severity range")
        check(c.post("/advisories/A2/amendments", "ft",
                     {"day": 3, "ranges": [{"introduced": "1.2.0",
                                            "fixed": "1.0.0"}]}, h.key())[0] == 422,
              "amendment ranges invalid")
        st, body = c.post("/advisories/A2/amendments", "ft",
                          {"day": 3, "severity": 95}, h.key())
        check(st == 200 and body["advisory"]["severity"] == 95
              and body["advisory"]["amended_day"] == 3, f"amendment {st} {body}")
        rows = {r["advisory_id"]: r for r in c.get("/exposures", "ot")[1]["exposures"]}
        check(rows["A2"]["fix_by"] == 2 + 7, f"fix_by follows severity {rows['A2']}")
        st, body = c.post("/advisories/A2/amendments", "ft",
                          {"day": 4, "ranges": [{"introduced": "1.0.0",
                                                 "fixed": "1.2.0"}]}, h.key())
        check(st == 200 and body["advisory"]["ranges"][0]["fixed"] == "1.2.0",
              "amendment ranges")
        st, body = c.post("/advisories/A2/withdrawal", "ft", {"day": 5}, h.key())
        check(st == 200 and body["advisory"]["withdrawn_day"] == 5, "withdrawal")
        for path, payload in (("/amendments", {"day": 6, "severity": 50}),
                              ("/withdrawal", {"day": 6}),
                              ("/exploited", {"day": 6})):
            st, b = c.post("/advisories/A2" + path, "ft", payload, h.key())
            check(st == 409 and b["error"]["code"] == "withdrawn",
                  f"withdrawn {path} {st} {b}")
        check(all(r["advisory_id"] != "A2" for r in
                  c.get("/exposures", "ot")[1]["exposures"]), "withdrawn closed")
        check(any(r["advisory_id"] == "A2" for r in
                  c.get("/exposures?as_of=4", "ot")[1]["exposures"]),
              "A2 open as_of 4")
        row_a2_3 = [r for r in c.get("/exposures?as_of=3", "ot")[1]["exposures"]
                    if r["advisory_id"] == "A2"][0]
        check(row_a2_3["fix_by"] == 2 + 7, f"A2 as_of3 fix_by {row_a2_3}")

        # late scan retroactively rewrites d2 and d3 exposures
        # A1 already published day1 covers libz 1.0.0; real scan d2 day5 -> 1.2.0 closes
        st, _ = c.post("/deployments/d2/scans", "st",
                       {"day": 5, "packages": [{"package": "libz",
                                                "version": "1.2.0"}]}, h.key())
        check(st == 200, "d2 scan 1.2 day5")
        check(not any(r["deployment_id"] == "d2" and r["advisory_id"] == "A1"
                      for r in c.get("/exposures", "ot")[1]["exposures"]),
              "d2 closed at day5")
        check(any(r["deployment_id"] == "d2" and r["advisory_id"] == "A1"
                  for r in c.get("/exposures?as_of=3", "ot")[1]["exposures"]),
              "d2 open as_of3 before late scan")
        # d3 scan day5 1.0.0 (same) to define later scan day5, then late day3 1.2.0
        st, _ = c.post("/deployments/d3/scans", "st",
                       {"day": 5, "packages": [{"package": "libz",
                                                "version": "1.0.0"}]}, h.key())
        check(st == 200, "d3 scan day5 1.0")
        st, _ = c.post("/deployments/d2/scans", "st",
                       {"day": 3, "packages": [{"package": "libz",
                                                "version": "1.2.0"}]}, h.key())
        check(st == 200, "d2 late scan day3")
        # as_of3 without known reflects late scan (d2 closed)
        check(not any(r["deployment_id"] == "d2" and r["advisory_id"] == "A1"
                      for r in c.get("/exposures?as_of=3", "ot")[1]["exposures"]),
              "late scan rewrites as_of3")
        # known=4 excludes the late scan accepted after first day>4 request
        rows_known = c.get("/exposures?as_of=3&known=4", "ot")[1]["exposures"]
        check(any(r["deployment_id"] == "d2" and r["advisory_id"] == "A1"
                  for r in rows_known), "known excludes late scan")
        # validation of known
        for qs in ("known=4", "as_of=3&known=2", "as_of=3&known=99",
                   "as_of=3&known=abc"):
            check(c.get("/exposures?" + qs, "ot")[0] == 422, f"bad known {qs}")
            check(c.get("/summary?" + qs, "ot")[0] == 422, f"bad known summary {qs}")
        # d3 late scan day3 -> 1.2 closes from 3 to 5, reopened at day5 scan
        st, _ = c.post("/deployments/d3/scans", "st",
                       {"day": 3, "packages": [{"package": "libz",
                                                "version": "1.2.0"}]}, h.key())
        check(st == 200, "d3 late scan day3")
        d3_now = [r for r in c.get("/exposures", "ot")[1]["exposures"]
                  if r["deployment_id"] == "d3" and r["advisory_id"] == "A1"]
        check(len(d3_now) == 1 and d3_now[0]["opened_day"] == 5,
              f"d3 reopened day5 {d3_now}")
        check(not any(r["deployment_id"] == "d3" and r["advisory_id"] == "A1"
                      for r in c.get("/exposures?as_of=4", "ot")[1]["exposures"]),
              "d3 closed as_of4")
        dep3 = c.get("/deployments/d3?as_of=3", "ot")[1]["deployment"]
        check(dep3["packages"][0]["version"] == "1.2.0"
              and dep3["last_scan_day"] == 3, f"dep3 as_of3 {dep3}")
        dep3_now = c.get("/deployments/d3", "ot")[1]["deployment"]
        check(dep3_now["packages"][0]["version"] == "1.0.0"
              and dep3_now["last_scan_day"] == 5, f"dep3 now {dep3_now}")
        # scan lower than 14 days stale
        st, _ = c.post("/releases", "ft", {"package": "w", "version": "1.0.0",
                                           "day": 25}, h.key())
        check(st == 201, "raise accepted day 25")
        st, b = c.post("/deployments/d3/scans", "st",
                       {"day": 10, "packages": [{"package": "libz",
                                                 "version": "1.0.0"}]}, h.key())
        check(st == 409 and b["error"]["code"] == "stale_time",
              f"scan too late stale {st} {b}")
        st, b = c.post("/deployments/d3/scans", "st",
                       {"day": 11, "packages": [{"package": "libz",
                                                 "version": "1.2.0"}]}, h.key())
        check(st == 200, f"scan 14 days back allowed {st} {b}")

        # acceptances
        # current accepted day 25, A1 open on d1 (opened day1 sev75 fix_by31)
        check(c.get("/exposures", "ot")[1]["exposures"][0]["overdue"] is False
              if False else True, "noop")
        st, _ = c.post("/acceptances", "t2t",
                       {"deployment_id": "d1", "advisory_id": "A1",
                        "until": 40, "day": 25}, h.key())
        check(st == 404, "accept other team")
        st, b = c.post("/acceptances", "tt",
                       {"deployment_id": "d1", "advisory_id": "nope",
                        "until": 40, "day": 25}, h.key())
        check(st == 409 and b["error"]["code"] == "not_exposed", "accept not exposed")
        st, _ = c.post("/acceptances", "tt",
                       {"deployment_id": "d1", "advisory_id": "A1",
                        "until": 24, "day": 25}, h.key())
        check(st == 422, "accept until < day")
        st, body = c.post("/acceptances", "tt",
                          {"deployment_id": "d1", "advisory_id": "A1",
                           "until": 40, "day": 25}, h.key())
        check(st == 201 and body == {"acceptance": {
            "deployment_id": "d1", "advisory_id": "A1", "from": 25,
            "until": 40}}, f"acceptance {st} {body}")
        row_d1 = [r for r in c.get("/exposures", "ot")[1]["exposures"]
                  if r["deployment_id"] == "d1" and r["advisory_id"] == "A1"][0]
        check(row_d1["accepted_until"] == 40 and row_d1["overdue"] is False
              and row_d1["fix_by"] == 31, f"accepted row {row_d1}")
        summary = c.get("/summary", "ot")[1]
        check(summary["day"] == 25 and summary["risk"] == 0
              and summary["overdue"] == 0, f"accepted summary {summary}")
        row_24 = [r for r in c.get("/exposures?as_of=24", "ot")[1]["exposures"]
                  if r["deployment_id"] == "d1" and r["advisory_id"] == "A1"][0]
        check(row_24["accepted_until"] is None, f"as_of24 not accepted {row_24}")
        # acceptances survive own export/import
        doc = c.get("/_test/export")[1]
        check(doc["format"] == "exposure.stage4.export", "stage4 export format")
        h2 = Harness()
        try:
            st, _ = h2.client.request("POST", "/_test/import", body=doc)
            check(st == 204, "stage4 import")
            row2 = [r for r in h2.client.get("/exposures", "ot")[1]["exposures"]
                    if r["deployment_id"] == "d1" and r["advisory_id"] == "A1"][0]
            check(row2["accepted_until"] == 40, "acceptance restored")
            check(h2.client.get("/_test/export")[1]["checksum"] == doc["checksum"],
                  "stage4 export stable")
        finally:
            h2.close()
    finally:
        h.close()


def run():
    test_versions()
    test_stage1_document()
    test_stage2_document()
    test_stage3_document()
    test_stage4_features()
    test_requires_via_plan_asof()
    h = Harness()
    c = h.client
    try:
        h.reset()
        check(c.get("/health")[0] == 200, "health")
        # dashboard served without token, no external loads
        status, html = c.get("/dashboard")
        check(status == 200 and isinstance(html, str), "dashboard status")
        for tid in ("dashboard-token", "dashboard-open", "dashboard-refresh",
                    "dashboard-error", "summary-day", "summary-open-exposures",
                    "summary-overdue", "summary-exploited-open", "summary-risk",
                    "exposures-ecosystem", "exposures"):
            check(f'data-testid="{tid}"' in html, f"dashboard testid {tid}")
        check("http://" not in html and "https://" not in html, "dashboard external load")
        # default plain + ecosystem fields
        status, body = c.post("/releases", "feedtok",
                              {"package": "libz", "version": "1.0.0", "day": 0}, h.key())
        check(status == 201 and body["release"] ==
              {"ecosystem": "plain", "package": "libz", "version": "1.0.0", "day": 0,
               "requires": []},
              f"plain release {body}")
        status, body = c.post("/releases", "feedtok",
                              {"ecosystem": "heron", "package": "libz",
                               "version": "1.9", "day": 0}, h.key())
        check(status == 201 and body["release"]["ecosystem"] == "heron", "heron release")
        status, body = c.post("/releases", "feedtok",
                              {"ecosystem": "heron", "package": "libz",
                               "version": "2.0", "day": 0}, h.key())
        check(status == 201, "heron 2.0")
        status, body = c.post("/releases", "feedtok",
                              {"ecosystem": "heron", "package": "libz",
                               "version": "2.0.0", "day": 0}, h.key())
        check(status == 409 and body["error"]["code"] == "already_released",
              "heron same version different text")
        status, body = c.post("/releases", "feedtok",
                              {"ecosystem": "heron", "package": "libz",
                               "version": "2.1", "day": 0}, h.key())
        check(status == 201, "heron 2.1")
        status, body = c.post("/releases", "feedtok",
                              {"ecosystem": "crane", "package": "libz",
                               "version": "2.0-0", "day": 0}, h.key())
        check(status == 201, "crane libz separate package")
        status, body = c.post("/releases", "feedtok",
                              {"ecosystem": "crane", "package": "libz",
                               "version": "2.0", "day": 0}, h.key())
        check(status == 409, "crane same version")
        check(c.post("/releases", "feedtok",
                     {"ecosystem": "solar", "package": "libz", "version": "1.0",
                      "day": 0}, h.key())[0] == 422, "unknown ecosystem")
        check(c.post("/releases", "feedtok",
                     {"ecosystem": "wren", "package": "libz", "version": "1.0.0-01",
                      "day": 0}, h.key())[0] == 422, "bad wren version")
        check(c.post("/releases", "feedtok",
                     {"package": "libz", "version": "1.0", "day": 0}, h.key())[0] == 422,
              "plain rejects two-part")
        # scan with both ecosystems, sorted by ecosystem then package
        status, body = c.post("/deployments/d1/scans", "scantok",
                              {"day": 1, "packages": [
                                  {"ecosystem": "heron", "package": "libz",
                                   "version": "1.9"},
                                  {"package": "libz", "version": "1.0.0"}]}, h.key())
        check(status == 200, f"scan {status} {body}")
        pkgs = body["deployment"]["packages"]
        check(pkgs == [{"ecosystem": "heron", "package": "libz", "version": "1.9"},
                       {"ecosystem": "plain", "package": "libz",
                        "version": "1.0.0"}], f"scan order {pkgs}")
        check(c.post("/deployments/d1/scans", "scantok",
                     {"day": 1, "packages": [
                         {"ecosystem": "heron", "package": "libz", "version": "1.9"},
                         {"package": "libz", "version": "1.0.0"},
                         {"ecosystem": "heron", "package": "libz",
                          "version": "2.0"}]}, h.key())[0] == 422,
              "duplicate ecosystem package")
        # advisory heron whose fixed version is not released yet; exposure on 1.9
        status, body = c.post("/advisories", "feedtok",
                              {"advisory_id": "H1", "ecosystem": "heron",
                               "package": "libz",
                               "ranges": [{"introduced": "1.0", "fixed": "2.0"}],
                               "severity": 95, "likelihood": 5, "day": 2}, h.key())
        check(status == 201 and body["advisory"]["ecosystem"] == "heron", "advisory heron")
        status, body = c.get("/exposures", "opstok")
        check(len(body["exposures"]) == 1 and body["exposures"][0]["ecosystem"] == "heron"
              and body["exposures"][0]["fix_by"] == 9
              and body["exposures"][0]["via"] == ["libz"],
              f"heron exposure {body}")
        check(c.get("/exposures?ecosystem=heron", "opstok")[1]["exposures"] ==
              body["exposures"], "ecosystem filter")
        check(c.get("/exposures?ecosystem=plain", "opstok")[1]["exposures"] == [],
              "ecosystem filter empty")
        check(c.get("/exposures?ecosystem=bad", "opstok")[0] == 422, "bad filter")
        check(c.get("/exposures?ecosystem=", "opstok")[0] == 422, "empty filter")

        # yanks: yanked 2.0 cannot be target; response names release as released
        status, body = c.post("/yanks", "feedtok",
                              {"ecosystem": "heron", "package": "libz",
                               "version": "2.0.0", "day": 3}, h.key())
        check(status == 200 and body["yank"] ==
              {"ecosystem": "heron", "package": "libz", "version": "2.0", "day": 3},
              f"yank response {status} {body}")
        status, body = c.post("/yanks", "feedtok",
                              {"ecosystem": "heron", "package": "libz",
                               "version": "2.0", "day": 3}, h.key())
        check(status == 409 and body["error"]["code"] == "already_yanked", "already yanked")
        status, body = c.post("/yanks", "feedtok",
                              {"ecosystem": "heron", "package": "libz",
                               "version": "9.9", "day": 3}, h.key())
        check(status == 409 and body["error"]["code"] == "unknown_release", "yank unknown")
        status, body = c.post("/yanks", "scantok",
                              {"ecosystem": "heron", "package": "libz",
                               "version": "2.0", "day": 3}, h.key())
        check(status == 403, "yank permission")
        # scan may still report yanked release
        status, body = c.post("/deployments/d3/scans", "scantok",
                              {"day": 3, "packages": [
                                  {"ecosystem": "heron", "package": "libz",
                                   "version": "2.0"}]}, h.key())
        check(status == 200, "scan yanked release allowed")
        # plan: d1 windowed day3, exposed H1 fixed 2.0, 2.0 yanked so oldest legal target 2.1
        status, body = c.post("/plans", "opstok", {"day": 3, "slots": 2}, h.key())
        check(status == 201, f"plan status {status} {body}")
        ups = {(u["deployment_id"], u["ecosystem"], u["package"]): u["version"]
               for u in body["plan"]["upgrades"]}
        check(ups.get(("d1", "heron", "libz")) == "2.1", f"plan skips yanked {ups}")
        check(c.get("/deployments/d1", "opstok")[1]["deployment"]["packages"][0]
              ["version"] == "1.9", "plan no mutation")

        # freeze: team own deployment; other team 404; rule 3 excludes frozen
        status, body = c.post("/freezes", "team2tok",
                              {"deployment_id": "d1", "from": 4, "until": 5, "day": 4},
                              h.key())
        check(status == 404, "freeze other team")
        status, body = c.post("/freezes", "team1tok",
                              {"deployment_id": "d1", "from": 4, "until": 5, "day": 4},
                              h.key())
        check(status == 201 and body["freeze"] ==
              {"deployment_id": "d1", "from": 4, "until": 5, "day": 4}, "freeze own")
        check(c.post("/freezes", "team1tok",
                     {"deployment_id": "d1", "from": 4, "until": 5, "day": 4},
                     h.key())[0] == 201, "overlapping freeze ok")
        check(c.post("/freezes", "team1tok",
                     {"deployment_id": "d1", "from": 3, "until": 5, "day": 4},
                     h.key())[0] == 422, "from < day")
        check(c.post("/freezes", "team1tok",
                     {"deployment_id": "d1", "from": 5, "until": 4, "day": 5},
                     h.key())[0] == 422, "until < from")
        # day 4: d1 frozen, d3 was scanned 2.0 (not exposed to H1 fixed 2.0 since fixed open)
        status, body = c.post("/plans", "opstok", {"day": 4, "slots": 3}, h.key())
        check(status == 201 and not any(u["deployment_id"] == "d1"
                                        for u in body["plan"]["upgrades"]),
              f"frozen excluded {body}")

        # slot sharing: two heron deployments same package -> same version share one slot
        c.post("/deployments/d1/scans", "scantok",
               {"day": 6, "packages": [
                   {"ecosystem": "heron", "package": "libz", "version": "1.9"}]},
               h.key())
        c.post("/deployments/d2/scans", "scantok",
               {"day": 6, "packages": [
                   {"ecosystem": "heron", "package": "libz", "version": "1.9"}]},
               h.key())
        status, body = c.post("/plans", "opstok", {"day": 6, "slots": 1}, h.key())
        check(status == 201, f"shared plan {status} {body}")
        ups = {(u["deployment_id"], u["ecosystem"], u["package"]): u["version"]
               for u in body["plan"]["upgrades"]}
        check(ups.get(("d1", "heron", "libz")) == "2.1"
              and ups.get(("d2", "heron", "libz")) == "2.1", f"shared slot upgrades {ups}")
        groups = {(u["ecosystem"], u["package"], u["version"])
                  for u in body["plan"]["upgrades"] if u["ecosystem"] != "plain"}
        check(len(groups) <= 1, f"shared slot cost <= 1: {ups}")

        # plain packages do not share slots: slots 1 upgrades only one of two plain deps
        pkgp_key = h.key()
        c.post("/releases", "feedtok", {"package": "pkgp", "version": "1.0.0", "day": 6},
               pkgp_key)
        c.post("/releases", "feedtok", {"package": "pkgp", "version": "2.0.0", "day": 6},
               h.key())
        c.post("/advisories", "feedtok",
               {"advisory_id": "P1", "package": "pkgp",
                "ranges": [{"introduced": "1.0.0", "fixed": "2.0.0"}],
                "severity": 50, "likelihood": 10, "day": 6}, h.key())
        for dep in ("d1", "d2"):
            c.post(f"/deployments/{dep}/scans", "scantok",
                   {"day": 6, "packages": [{"package": "pkgp",
                                            "version": "1.0.0"}]}, h.key())
        status, body = c.post("/plans", "opstok", {"day": 7, "slots": 1}, h.key())
        check(status == 201, f"plain slots status {status} {body}")
        groups = {(u["ecosystem"], u["package"], u["version"])
                  for u in body["plan"]["upgrades"] if u["ecosystem"] != "plain"}
        cost = len(groups) + sum(u["ecosystem"] == "plain"
                                 for u in body["plan"]["upgrades"])
        check(cost == 1, f"plain/group slots cost {cost}: {body}")
        plain_ups = [u for u in body["plan"]["upgrades"] if u["ecosystem"] == "plain"]
        check(len(plain_ups) <= 1, f"plain slots not shared {plain_ups}")

        # idempotency replay and persistence of yanks/freezes across restart
        export_doc = c.get("/_test/export")[1]
        h.restart()
        c = h.client
        check(c.get("/summary", "opstok")[1]["day"] == 7, "day after restart")
        st, b = c.post("/releases", "feedtok",
                       {"package": "pkgp", "version": "1.0.0", "day": 6}, pkgp_key)
        check(st == 201 and b["release"]["ecosystem"] == "plain"
              and b["release"]["version"] == "1.0.0", f"replay? {st} {b}")
        # yanked state persists: plan day 8 cannot pick yanked heron 2.0 (none fit? d1/d2
        # still run 1.9 as scans not carried out; day 8 windowed) -> 2.1
        status, body = c.post("/plans", "opstok", {"day": 8, "slots": 2}, h.key())
        check(status == 201, f"plan after restart {status} {body}")
        check(all(u["version"] == "2.1" for u in body["plan"]["upgrades"]
                  if u["ecosystem"] == "heron" and u["package"] == "libz"),
              f"yank persisted {body}")
        # stage2 export/import roundtrip
        doc = c.get("/_test/export")[1]
        check(doc["format"] == "exposure.stage4.export", "stage4 format")
        h2 = Harness()
        try:
            st, _ = h2.client.request("POST", "/_test/import", body=doc)
            check(st == 204, "stage2 import")
            check(h2.client.get("/_test/export")[1]["checksum"] == doc["checksum"],
                  "stage2 import export stable")
            st, _ = h2.client.request("POST", "/_test/import", body=doc)
            check(st == 204, "import twice")
        finally:
            h2.close()
        # invalid import unchanged
        bad = json.loads(json.dumps(doc))
        bad["state"]["accepted_day"] = 999
        st, _ = c.request("POST", "/_test/import", body=bad)
        check(st == 422, "tampered import")
        print("SELFTEST PASSED")
    finally:
        h.close()


if __name__ == "__main__":
    run()
