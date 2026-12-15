#!/usr/bin/env python3
"""Independent latency sampling for the stage-2 service (observational evidence)."""
import argparse
import http.client
import json
import statistics
import sys
import threading
import time
from urllib.parse import urlparse


def request(base, method, path, body=None, timeout=15.0):
    u = urlparse(base)
    conn = http.client.HTTPConnection(u.hostname, u.port or 80, timeout=timeout)
    headers = {}
    if isinstance(body, (dict, list)):
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    elif isinstance(body, str):
        data = body.encode("utf-8")
    else:
        data = body
    t0 = time.monotonic()
    try:
        conn.request(method, path, body=data, headers=headers)
        r = conn.getresponse()
        raw = r.read()
        return r.status, raw, time.monotonic() - t0
    finally:
        conn.close()


def stats(values):
    values = sorted(values)
    def pct(p):
        if not values:
            return None
        idx = min(len(values) - 1, int(round((p / 100.0) * (len(values) - 1))))
        return values[idx]
    return {"count": len(values), "p50_ms": round(statistics.median(values) * 1000, 3) if values else None,
            "p95_ms": round(pct(95) * 1000, 3) if values else None,
            "p99_ms": round(pct(99) * 1000, 3) if values else None,
            "max_ms": round(max(values) * 1000, 3) if values else None}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", required=True)
    ap.add_argument("--report", required=True)
    args = ap.parse_args()
    base = args.base_url.rstrip("/")
    out = {"base_url": base, "samples": {}, "checks": []}

    def check(name, ok, detail=""):
        out["checks"].append({"name": name, "passed": bool(ok), "detail": str(detail)})
        print(("PASS " if ok else "FAIL ") + name + ((" :: " + str(detail)) if detail and not ok else ""))

    def reset(v):
        st, raw, el = request(base, "POST", "/_test/reset", {"value": v})
        if st != 204 or raw != b"":
            raise RuntimeError("reset %r failed status=%s body=%r" % (v, st, raw[:100]))
        return el

    # health
    hs = []
    for _ in range(5):
        st, raw, el = request(base, "GET", "/health")
        if st != 200 or json.loads(raw) != {"status": "ok"}:
            raise RuntimeError("health failed")
        hs.append(el)
    out["samples"]["health"] = stats(hs)

    reset(0)
    gs = []
    for _ in range(100):
        st, raw, el = request(base, "GET", "/counter")
        if st != 200:
            raise RuntimeError("GET /counter failed")
        gs.append(el)
    out["samples"]["get_counter"] = stats(gs)

    ps = []
    for _ in range(30):
        st, raw, el = request(base, "GET", "/")
        if st != 200:
            raise RuntimeError("GET / failed")
        ps.append(el)
    out["samples"]["get_page"] = stats(ps)

    reset(0)
    incs = []
    values = []
    for _ in range(100):
        st, raw, el = request(base, "POST", "/counter/increment")
        if st != 200:
            raise RuntimeError("increment failed")
        values.append(json.loads(raw)["value"])
        incs.append(el)
    out["samples"]["increment_sequential"] = stats(incs)
    check("100 sequential increments return 1..100", values == list(range(1, 101)),
          "min=%r max=%r count=%d" % (values[0] if values else None, values[-1] if values else None, len(values)))

    rs = []
    for v in [0, 7, 123456, 1000000, 3, 50, 999999, 1, 500000, 42]:
        rs.append(reset(v))
    out["samples"]["reset"] = stats(rs)

    reset(100)
    conc = []
    lock = threading.Lock()

    def worker():
        for _ in range(5):
            st, raw, el = request(base, "POST", "/counter/increment")
            if st != 200:
                raise RuntimeError("concurrent increment failed")
            with lock:
                conc.append(el)

    threads = [threading.Thread(target=worker) for _ in range(20)]
    t0 = time.monotonic()
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    wall = time.monotonic() - t0
    out["samples"]["increment_concurrent_20x5"] = stats(conc)
    out["samples"]["increment_concurrent_wall_s"] = round(wall, 3)
    st, raw, el = request(base, "GET", "/counter")
    final = json.loads(raw)["value"]
    check("100 concurrent increments from 100 end at server 200", final == 200, "final=%r" % final)
    check("all normal requests within 5s", all(v <= 5.0 for v in gs + ps + incs + conc),
          "max_normal_ms=%r" % (max(gs + ps + incs + conc) * 1000,))
    check("all resets within 10s", all(v <= 10.0 for v in rs),
          "max_reset_ms=%r" % (max(rs) * 1000,))

    reset(0)
    out["passed"] = sum(1 for c in out["checks"] if c["passed"])
    out["total"] = len(out["checks"])
    out["ok"] = out["passed"] == out["total"]
    with open(args.report, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
    print(json.dumps(out["samples"], indent=2))
    print("SUMMARY %d/%d -> %s" % (out["passed"], out["total"], args.report))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
