#!/usr/bin/env python3
"""Durability/restart probe for a portable Stage 1 container.

Kill the container with SIGKILL immediately after committed responses, restart the
same container (disk kept), and verify every earlier response stays true: state,
highest day, tokens, idempotency replays, plans, exposures, and health latency.

Usage: probe_restart.py --base-url URL --container NAME --out report.json
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time

import httpx


def docker(*args, check=True):
    return subprocess.run(["docker", *args], capture_output=True, text=True, check=check)


def wait_healthy(base, timeout=60.0):
    started = time.time()
    while time.time() - started < timeout:
        try:
            r = httpx.get(base.rstrip("/") + "/health", timeout=1.0)
            if r.status_code == 200:
                return round(time.time() - started, 3)
        except Exception:
            pass
        time.sleep(0.05)
    raise RuntimeError("not healthy within timeout")


class C:
    def __init__(self, base):
        self.base = base.rstrip("/")
        self.c = httpx.Client(base_url=self.base, timeout=10.0)

    def req(self, method, path, token=None, body=None, key=None, timeout=10.0):
        h = {}
        if token is not None:
            h["Authorization"] = f"Bearer {token}"
        if key is not None:
            h["Idempotency-Key"] = key
        r = self.c.request(method, path, headers=h, json=body, timeout=timeout)
        try:
            j = r.json()
        except Exception:
            j = None
        return r.status_code, j, r.text

    def reconnect(self):
        self.c.close()
        self.c = httpx.Client(base_url=self.base, timeout=10.0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", required=True)
    ap.add_argument("--container", required=True)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    c = C(args.base_url)
    checks = []

    def chk(name, cond, detail=""):
        checks.append({"name": name, "ok": bool(cond), "detail": str(detail)[:400]})
        if not cond:
            print(f"FAIL: {name} :: {detail}", flush=True)

    reset = {
        "teams": [{"team_id": "t1", "token": "tt1"}, {"team_id": "t2", "token": "tt2"}],
        "deployments": [
            {"deployment_id": "d1", "team_id": "t1", "criticality": 3, "windows": [0, 3]},
            {"deployment_id": "d2", "team_id": "t2", "criticality": 2, "windows": [1, 4]},
        ],
        "feed_token": "feed0", "scanner_token": "scan0", "ops_token": "ops0",
    }
    st, _, txt = c.req("POST", "/_test/reset", body=reset)
    chk("reset 204", st == 204, f"{st} {txt}")
    # build durable state with committed (200/201) responses
    s1 = c.req("POST", "/releases", "feed0", {"package": "libz", "version": "1.0.0", "day": 0}, "r1")
    s2 = c.req("POST", "/releases", "feed0", {"package": "libz", "version": "1.2.0", "day": 0}, "r2")
    s3 = c.req("POST", "/deployments/d1/scans", "scan0",
               {"day": 0, "packages": [{"package": "libz", "version": "1.0.0"}]}, "s1")
    s4 = c.req("POST", "/advisories", "feed0",
               {"advisory_id": "A1", "package": "libz",
                "ranges": [{"introduced": "1.0.0", "fixed": "1.2.0"}],
                "severity": 75, "likelihood": 10, "day": 1}, "a1")
    s5 = c.req("POST", "/advisories/A1/exploited", "feed0", {"day": 2}, "e1")
    s6 = c.req("POST", "/deployments/d1/changes", "ops0",
               {"day": 2, "criticality": 5, "windows": [0, 3, 5]}, "c1")
    s7 = c.req("POST", "/tokens", "ops0", {"role": "feed", "token": "feed2", "day": 2}, "t1")
    s8 = c.req("POST", "/plans", "ops0", {"day": 2, "slots": 1}, "p1")
    # a stale refusal and a duplicate refusal must also persist
    st9 = c.req("POST", "/releases", "feed2", {"package": "stale", "version": "1.0.0", "day": 0}, "st1")
    for name, s, want in [("release1", s1, 201), ("release2", s2, 201), ("scan", s3, 200),
                          ("advisory", s4, 201), ("exploited", s5, 200),
                          ("change", s6, 200), ("token", s7, 200), ("plan", s8, 201),
                          ("stale", st9, 409)]:
        chk(f"pre-kill {name}", s[0] == want, f"{s[0]} {s[2][:160]}")
    summary_before = c.req("GET", "/summary", "ops0")
    dep_before = c.req("GET", "/deployments/d1", "ops0")
    exp_before = c.req("GET", "/exposures", "ops0")
    adv_before = c.req("GET", "/advisories/A1", "ops0")
    chk("pre-kill summary", summary_before[0] == 200, summary_before[2][:160])

    # SIGKILL, then restart the same container (disk retained)
    docker("kill", "--signal=SIGKILL", args.container)
    started = time.time()
    docker("start", args.container)
    up = wait_healthy(args.base_url, 60.0)
    print(f"restart healthy in {up}s after kill (total {time.time() - started:.2f}s)", flush=True)
    chk("healthy within 60s", up <= 60.0, up)
    c.reconnect()

    chk("summary survives kill", c.req("GET", "/summary", "ops0") == summary_before,
        f"after={c.req('GET', '/summary', 'ops0')} before={summary_before}")
    chk("deployment survives kill", c.req("GET", "/deployments/d1", "ops0") == dep_before,
        "deployment differs")
    chk("exposures survive kill", c.req("GET", "/exposures", "ops0") == exp_before,
        "exposures differ")
    chk("advisory survives kill", c.req("GET", "/advisories/A1", "ops0") == adv_before,
        "advisory differs")
    chk("old feed still 401", c.req("POST", "/releases", "feed0",
        {"package": "x", "version": "1.0.0", "day": 2}, "x1")[0] == 401, "old token works")
    chk("rotated feed works", c.req("POST", "/releases", "feed2",
        {"package": "x", "version": "1.0.0", "day": 2}, "x2")[0] == 201, "new token fails")
    # idempotent replays across restart return exact first responses
    for name, path, tok, body, key, first in [
        ("release1", "/releases", "feed2", {"package": "libz", "version": "1.0.0", "day": 0}, "r1", s1),
        ("scan", "/deployments/d1/scans", "scan0",
         {"day": 0, "packages": [{"package": "libz", "version": "1.0.0"}]}, "s1", s3),
        ("change", "/deployments/d1/changes", "ops0",
         {"day": 2, "criticality": 5, "windows": [0, 3, 5]}, "c1", s6),
        ("plan", "/plans", "ops0", {"day": 2, "slots": 1}, "p1", s8),
        ("stale", "/releases", "feed2", {"package": "stale", "version": "1.0.0", "day": 0}, "st1", st9),
    ]:
        got = c.req("POST", path, tok, body, key)
        chk(f"idem replay survives kill {name}", (got[0], got[1]) == (first[0], first[1]),
            f"got={got[0]} first={first[0]}")
    chk("plans not duplicated after kill", c.req("POST", "/plans", "ops0", {"day": 2, "slots": 2}, "p2")[0] == 409,
        "expected already_planned")
    chk("stale still enforced after kill", c.req("POST", "/releases", "feed2",
        {"package": "y", "version": "1.0.0", "day": 1}, "y1")[0] == 409, "expected stale_time")
    chk("day survived kill", c.req("GET", "/summary", "ops0")[1].get("day") == 2, "day changed")

    # second abrupt kill immediately after another committed response
    n1 = c.req("POST", "/releases", "feed2", {"package": "post1", "version": "1.0.0", "day": 3}, "post1")
    chk("post-restart release", n1[0] == 201, n1[2][:160])
    docker("kill", "--signal=SIGKILL", args.container)
    docker("start", args.container)
    up2 = wait_healthy(args.base_url, 60.0)
    chk("healthy second restart", up2 <= 60.0, up2)
    c.reconnect()
    chk("second kill kept release", c.req("POST", "/releases", "feed2",
        {"package": "post1", "version": "1.0.0", "day": 3}, "otherkey")[0] == 409,
        "release lost after second kill")
    chk("second kill kept day", c.req("GET", "/summary", "ops0")[1].get("day") == 3, "day lost")
    chk("second kill replay", c.req("POST", "/releases", "feed2",
        {"package": "post1", "version": "1.0.0", "day": 3}, "post1") == n1, "replay differs")

    failed = sum(1 for x in checks if not x["ok"])
    report = {"container": args.container, "base_url": args.base_url,
              "restart_healthy_seconds": up, "failed": failed, "checks": checks}
    if args.out:
        with open(args.out, "w") as fh:
            json.dump(report, fh, indent=1)
    print(f"RESTART TOTAL {len(checks)} FAILED {failed}")
    for x in checks:
        if not x["ok"]:
            print(f"FAIL: {x['name']} :: {x['detail']}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
