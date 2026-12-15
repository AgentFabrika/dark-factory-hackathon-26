#!/usr/bin/env python3
"""Independent concurrent reset-vs-increment linearizability probe for toy stage 1.

A single reset(V) races a batch of N increments from a known seed S. The
observations must be consistent with exactly one split point k (increments
before the reset, then reset, then remaining increments):
  returned increment values == {S+1..S+k} U {V+1..V+N-k}
  final GET /counter == V + (N-k)
  and each value appears once.
"""
import argparse
import http.client
import json
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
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
        return r.status, {k.lower(): v for k, v in r.getheaders()}, raw, time.monotonic() - t0
    finally:
        conn.close()


def is_json_ct(headers):
    return headers.get("content-type", "").split(";")[0].strip().lower() == "application/json"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", required=True)
    ap.add_argument("--report", required=True)
    args = ap.parse_args()
    base = args.base_url.rstrip("/")
    checks = []

    def check(name, ok, detail=""):
        checks.append({"name": name, "passed": bool(ok), "detail": str(detail)})
        print(("PASS " if ok else "FAIL ") + name + ((" :: " + str(detail)) if not ok or detail else ""))

    def reset(v):
        return request(base, "POST", "/_test/reset", {"value": v})

    def read():
        return request(base, "GET", "/counter")

    def parse_counter(resp):
        st, hd, raw, el = resp
        if st != 200 or not is_json_ct(hd):
            raise ValueError("bad response %s %s %r" % (st, hd.get("content-type"), raw[:100]))
        doc = json.loads(raw.decode())
        if not isinstance(doc, dict) or set(doc) != {"value"} or type(doc["value"]) is not int:
            raise ValueError("bad doc %r" % (doc,))
        return doc["value"]

    def run_round(label, seed, target, n, stagger_s=None):
        st, hd, raw, el = reset(seed)
        if st != 204 or raw != b"" or el > 10.0:
            check(label + ": seed reset", False, "status=%s body=%r elapsed=%.3f" % (st, raw[:100], el))
            return
        check(label + ": seed reset", True)
        barrier = threading.Barrier(n + 1)

        def inc(i):
            barrier.wait(timeout=10)
            if stagger_s is not None and i >= n // 2:
                time.sleep(stagger_s)
            st, hd, raw, el = request(base, "POST", "/counter/increment", b"")
            try:
                v = None
                if st == 200 and is_json_ct(hd):
                    d = json.loads(raw.decode())
                    if isinstance(d, dict) and set(d) == {"value"} and type(d["value"]) is int:
                        v = d["value"]
            except Exception:
                v = None
            return {"status": st, "json_ct": is_json_ct(hd), "value": v, "elapsed": el, "raw": raw[:100]}

        with ThreadPoolExecutor(max_workers=n) as ex:
            futs = [ex.submit(inc, i) for i in range(n)]
            barrier.wait(timeout=10)
            if stagger_s is not None:
                time.sleep(stagger_s / 2)
            rst = request(base, "POST", "/_test/reset", {"value": target})
            out = [f.result() for f in futs]
        badresp = [x for x in out if x["status"] != 200 or not x["json_ct"] or x["value"] is None or x["elapsed"] > 5.0]
        check(label + ": all increment responses 200/json/int within 5s", not badresp, repr(badresp[:3]))
        check(label + ": racing reset returns 204 empty body within 10s",
              rst[0] == 204 and rst[2] == b"" and rst[3] <= 10.0,
              "status=%s len=%d elapsed=%.3f" % (rst[0], len(rst[2]), rst[3]))
        vals = sorted(x["value"] for x in out if x["value"] is not None)
        try:
            final = parse_counter(read())
        except Exception as e:
            check(label + ": final read valid", False, repr(e))
            return
        valid = False
        ks = []
        for k in range(n + 1):
            expected = list(range(seed + 1, seed + 1 + k)) + list(range(target + 1, target + 1 + (n - k)))
            if vals == sorted(expected) and final == target + (n - k):
                valid = True
                ks.append(k)
        check(label + ": observations linearizable as one reset vs %d increments" % n, valid,
              "valid_k=%r final=%r returned_min=%r max=%r count=%d" %
              (ks[:5], final, vals[0] if vals else None, vals[-1] if vals else None, len(vals)))
        # synchronous follow-up reset
        st, hd, raw, el = reset(777)
        check(label + ": follow-up reset 777 immediate read", st == 204 and raw == b"" and parse_counter(read()) == 777,
              "status=%s body=%r" % (st, raw[:100]))

    run_round("round1 barrier seed100 target500", 100, 500, 48)
    run_round("round2 barrier seed1000 target0", 1000, 0, 48)
    run_round("round3 barrier seed0 target1000000", 0, 1000000, 48)
    run_round("round4 staggered seed50 target900000", 50, 900000, 48, stagger_s=0.003)

    passed = sum(1 for c in checks if c["passed"])
    total = len(checks)
    with open(args.report, "w", encoding="utf-8") as f:
        json.dump({"base_url": base, "passed": passed, "total": total,
                   "ok": passed == total, "checks": checks}, f, indent=2)
    print("SUMMARY %d/%d passed -> %s" % (passed, total, args.report))
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
