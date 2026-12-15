"""MLProof probes: concurrency (50 in flight, linearizable races)."""
from __future__ import annotations

import concurrent.futures as cf
import time

import httpx


def g_concurrency(p):
    base = p.base
    p.reset()
    p.post("/releases", "feed0", {"package": "libz", "version": "1.0.0", "day": 0})
    p.post("/releases", "feed0", {"package": "liba", "version": "1.0.0", "day": 0})

    def call(method, path, token=None, body=None, key=None, raw=None):
        h = {}
        if token is not None:
            h["Authorization"] = f"Bearer {token}"
        if key is not None:
            h["Idempotency-Key"] = key
        started = time.monotonic()
        try:
            with httpx.Client(base_url=base, timeout=10.0) as c:
                if raw is not None:
                    r = c.request(method, path, content=raw, headers=h)
                elif body is not None:
                    r = c.request(method, path, json=body, headers=h)
                else:
                    r = c.request(method, path, headers=h)
            try:
                j = r.json()
            except Exception:
                j = None
            return r.status_code, j, r.text, time.monotonic() - started
        except Exception as e:
            return -1, None, repr(e), time.monotonic() - started

    # 50 concurrent reads
    with cf.ThreadPoolExecutor(max_workers=50) as ex:
        futs = [ex.submit(call, "GET", "/summary", "ops0") for _ in range(50)]
        res = [f.result() for f in futs]
    p.eq("50 concurrent summary all 200", sorted({r[0] for r in res}), [200])
    p.eq("50 concurrent summary same body", len({r[2] for r in res}), 1)
    p.check("50 concurrent summary max < 2s", max(r[3] for r in res) < 2.0, f"max={max(r[3] for r in res):.3f}")

    # concurrent same idempotency key and body
    body = {"package": "racepkg", "version": "1.0.0", "day": 0}
    with cf.ThreadPoolExecutor(max_workers=20) as ex:
        futs = [ex.submit(call, "POST", "/releases", "feed0", body, "racekey") for _ in range(20)]
        res = [f.result() for f in futs]
    p.eq("concurrent same key all 201", sorted({r[0] for r in res}), [201])
    p.eq("concurrent same key same body", len({r[2] for r in res}), 1)
    # after race, single release exists
    again = call("POST", "/releases", "feed0", body, "racekey")
    p.eq("concurrent same key replay after", (again[0], again[2]), (res[0][0], res[0][2]))
    dup = call("POST", "/releases", "feed0", body, "racekey-other")
    p.eq("concurrent same key one effect", dup[0], 409)

    # concurrent plans same day -> one 201 rest 409 already_planned
    with cf.ThreadPoolExecutor(max_workers=10) as ex:
        futs = [ex.submit(call, "POST", "/plans", "ops0", {"day": 1, "slots": 0}, f"planrace-{i}")
                for i in range(10)]
        res = [f.result() for f in futs]
    p.eq("concurrent plans one 201", sorted(r[0] for r in res), [201] + [409] * 9)
    losers = [r for r in res if r[0] == 409]
    p.check("concurrent plans losers already_planned",
            all(isinstance(r[1], dict) and r[1].get("error", {}).get("code") == "already_planned" for r in losers),
            str([r[1] for r in losers[:2]]))
    p.eq("concurrent plans day raised", call("GET", "/summary", "ops0")[1].get("day"), 1)

    # concurrent scans same deployment
    with cf.ThreadPoolExecutor(max_workers=10) as ex:
        futs = [ex.submit(call, "POST", "/deployments/d1/scans", "scan0",
                          {"day": 1, "packages": [{"package": "libz", "version": "1.0.0"}]}, f"scanrace-{i}")
                for i in range(10)]
        res = [f.result() for f in futs]
    p.eq("concurrent scans all 200", sorted({r[0] for r in res}), [200])

    # token race: same new token to two callers
    with cf.ThreadPoolExecutor(max_workers=2) as ex:
        futs = [ex.submit(call, "POST", "/tokens", "ops0", {"role": "feed", "token": "racetok", "day": 1}, "tokrace-f"),
                ex.submit(call, "POST", "/tokens", "ops0", {"role": "scanner", "token": "racetok", "day": 1}, "tokrace-s")]
        res = [f.result() for f in futs]
    p.eq("token race one 200 one 409", sorted(r[0] for r in res), [200, 409])
    loser = next(r for r in res if r[0] == 409)
    p.check("token race loser token_taken", isinstance(loser[1], dict) and loser[1].get("error", {}).get("code") == "token_taken", str(loser[1]))
    feed_ok = call("POST", "/releases", "racetok", {"package": "rt1", "version": "1.0.0", "day": 1}, "rt1")
    scan_ok = call("POST", "/deployments/d1/scans", "racetok", {"day": 1, "packages": []}, "rt2")
    p.check("token race winner acts for exactly one role",
            (feed_ok[0] == 201) != (scan_ok[0] == 200), f"feed={feed_ok[0]} scan={scan_ok[0]}")
    # token race between two teams
    with cf.ThreadPoolExecutor(max_workers=2) as ex:
        futs = [ex.submit(call, "POST", "/tokens", "ops0", {"team_id": "t1", "token": "raceteam", "day": 1}, "teamrace-1"),
                ex.submit(call, "POST", "/tokens", "ops0", {"team_id": "t2", "token": "raceteam", "day": 1}, "teamrace-2")]
        res = [f.result() for f in futs]
    p.eq("team token race one 200 one 409", sorted(r[0] for r in res), [200, 409])
    d1_ok = call("GET", "/deployments/d1", "raceteam")
    d2_ok = call("GET", "/deployments/d2", "raceteam")
    p.check("team token race winner exactly one team", (d1_ok[0] == 200) != (d2_ok[0] == 200),
            f"d1={d1_ok[0]} d2={d2_ok[0]}")

    # 50 concurrent mixed reads
    paths = ["/summary", "/exposures", "/deployments/d1", "/advisories/A1"]
    with cf.ThreadPoolExecutor(max_workers=50) as ex:
        futs = [ex.submit(call, "GET", paths[i % len(paths)], "ops0") for i in range(50)]
        res = [f.result() for f in futs]
    p.check("50 concurrent mixed no errors", all(r[0] in (200, 404) for r in res),
            str(sorted({r[0] for r in res})))
    p.check("50 concurrent mixed max < 2s", max(r[3] for r in res) < 2.0, f"max={max(r[3] for r in res):.3f}")
