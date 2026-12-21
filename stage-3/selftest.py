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


def run():
    test_versions()
    test_stage1_document()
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
              {"ecosystem": "plain", "package": "libz", "version": "1.0.0", "day": 0},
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
              and body["exposures"][0]["fix_by"] == 9, f"heron exposure {body}")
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
        check(doc["format"] == "exposure.stage2.export", "stage2 format")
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
