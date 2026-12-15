#!/usr/bin/env python3
"""Independent black-box probes for the toy stage-1 shared counter service.

Derived only from the task brief. Does not read product source.
"""
import argparse
import http.client
import json
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlparse


class Resp:
    def __init__(self, status, headers, raw, elapsed):
        self.status = status
        self.headers = headers
        self.raw = raw
        self.elapsed = elapsed


def request(base, method, path, body=None, headers=None, timeout=15.0):
    u = urlparse(base)
    conn = http.client.HTTPConnection(u.hostname, u.port or 80, timeout=timeout)
    hdrs = dict(headers or {})
    if isinstance(body, (dict, list)):
        data = json.dumps(body).encode("utf-8")
        hdrs.setdefault("Content-Type", "application/json")
    elif isinstance(body, str):
        data = body.encode("utf-8")
    else:
        data = body
    t0 = time.monotonic()
    try:
        conn.request(method, path, body=data, headers=hdrs)
        r = conn.getresponse()
        raw = r.read()
        elapsed = time.monotonic() - t0
        h = {k.lower(): v for k, v in r.getheaders()}
        return Resp(r.status, h, raw, elapsed)
    finally:
        conn.close()


def is_json_ct(r):
    ct = r.headers.get("content-type", "")
    return ct.split(";")[0].strip().lower() == "application/json"


def parse_json(r):
    return json.loads(r.raw.decode("utf-8"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", required=True)
    ap.add_argument("--report", required=True)
    args = ap.parse_args()
    base = args.base_url.rstrip("/")
    checks = []

    def check(name, ok, detail=""):
        checks.append({"name": name, "passed": bool(ok), "detail": str(detail)})
        print(("PASS " if ok else "FAIL ") + name + ((" :: " + str(detail)) if detail and not ok else ""))

    def get_counter(expect_value=None, label="get_counter"):
        r = request(base, "GET", "/counter")
        ok = r.status == 200 and is_json_ct(r) and r.elapsed <= 5.0
        val = None
        if ok:
            try:
                doc = parse_json(r)
                ok = isinstance(doc, dict) and set(doc.keys()) == {"value"} and type(doc["value"]) is int
                if ok:
                    val = doc["value"]
                if ok and expect_value is not None:
                    ok = val == expect_value
            except Exception as e:
                ok = False
                doc = repr(e)
        if not ok:
            detail = "status=%s ct=%s elapsed=%.3f body=%r" % (
                r.status, r.headers.get("content-type"), r.elapsed, r.raw[:200]
            )
            if expect_value is not None:
                detail += " expected=%r" % (expect_value,)
            check(label, False, detail)
        else:
            check(label, True)
        return val

    # --- health ---
    r = request(base, "GET", "/health")
    ok = r.status == 200 and is_json_ct(r) and r.elapsed <= 5.0
    if ok:
        try:
            ok = parse_json(r) == {"status": "ok"}
        except Exception:
            ok = False
    check("GET /health 200 application/json {\"status\":\"ok\"}",
          ok, "status=%s ct=%s elapsed=%.3f body=%r" % (r.status, r.headers.get("content-type"), r.elapsed, r.raw[:200]))

    # --- initial state and read non-mutation ---
    get_counter(0, "initial counter is 0")
    get_counter(0, "GET /counter does not mutate")

    # --- increments: empty body and {} ---
    r = request(base, "POST", "/counter/increment", body=b"")
    ok = r.status == 200 and is_json_ct(r) and r.elapsed <= 5.0
    if ok:
        try:
            ok = parse_json(r) == {"value": 1}
        except Exception:
            ok = False
    check("increment empty body returns 1", ok,
          "status=%s ct=%s elapsed=%.3f body=%r" % (r.status, r.headers.get("content-type"), r.elapsed, r.raw[:200]))

    r = request(base, "POST", "/counter/increment", body={})
    ok = r.status == 200 and is_json_ct(r) and r.elapsed <= 5.0
    if ok:
        try:
            ok = parse_json(r) == {"value": 2}
        except Exception:
            ok = False
    check("increment {} returns 2", ok,
          "status=%s ct=%s elapsed=%.3f body=%r" % (r.status, r.headers.get("content-type"), r.elapsed, r.raw[:200]))

    get_counter(2, "GET /counter returns 2 unchanged")

    # --- reset 7, 204 empty, synchronous ---
    r = request(base, "POST", "/_test/reset", body={"value": 7})
    ok = r.status == 204 and r.raw == b"" and r.elapsed <= 10.0
    check("reset 7 -> 204 empty body", ok,
          "status=%s elapsed=%.3f len=%d body=%r" % (r.status, r.elapsed, len(r.raw), r.raw[:100]))
    get_counter(7, "read immediately after reset 7 sees 7")

    r = request(base, "POST", "/counter/increment", body=b"")
    ok = r.status == 200 and is_json_ct(r)
    if ok:
        try:
            ok = parse_json(r) == {"value": 8}
        except Exception:
            ok = False
    check("increment from 7 returns 8", ok, "status=%s body=%r" % (r.status, r.raw[:200]))

    r = request(base, "POST", "/counter/increment", body=b"{}", headers={"Content-Type": "application/json"})
    ok = r.status == 200 and is_json_ct(r)
    if ok:
        try:
            ok = parse_json(r) == {"value": 9}
        except Exception:
            ok = False
    check("increment from 8 returns 9", ok, "status=%s body=%r" % (r.status, r.raw[:200]))
    get_counter(9, "read after two increments from 7 sees 9")

    # --- repeated resets and boundary seeds ---
    r = request(base, "POST", "/_test/reset", body={"value": 0})
    check("reset 0 -> 204", r.status == 204 and r.raw == b"" and r.elapsed <= 10.0,
          "status=%s body=%r" % (r.status, r.raw[:100]))
    get_counter(0, "read after reset 0 sees 0")

    r = request(base, "POST", "/_test/reset", body={"value": 1000000})
    check("reset 1000000 -> 204", r.status == 204 and r.raw == b"" and r.elapsed <= 10.0,
          "status=%s body=%r" % (r.status, r.raw[:100]))
    get_counter(1000000, "read after reset 1000000 sees 1000000")

    r = request(base, "POST", "/counter/increment", body=b"")
    ok = r.status == 200 and is_json_ct(r)
    if ok:
        try:
            ok = parse_json(r) == {"value": 1000001}
        except Exception:
            ok = False
    check("increment from reset boundary 1000000 -> 1000001", ok,
          "status=%s body=%r" % (r.status, r.raw[:200]))

    r = request(base, "POST", "/_test/reset", body={"value": 123456})
    check("repeated reset 123456 -> 204", r.status == 204 and r.raw == b"", "status=%s body=%r" % (r.status, r.raw[:100]))
    get_counter(123456, "read after repeated reset sees 123456 without stale state")

    # --- concurrent increments ---
    r = request(base, "POST", "/_test/reset", body={"value": 100})
    check("reset 100 before concurrency", r.status == 204 and r.raw == b"", "status=%s body=%r" % (r.status, r.raw[:100]))
    n = 64
    barrier = threading.Barrier(n)

    def increment_once():
        rr = request(base, "POST", "/counter/increment", body=b"")
        ct_ok = is_json_ct(rr)
        val = None
        doc_ok = False
        if rr.status == 200 and ct_ok:
            try:
                doc = parse_json(rr)
                if isinstance(doc, dict) and set(doc.keys()) == {"value"} and type(doc["value"]) is int:
                    doc_ok = True
                    val = doc["value"]
            except Exception:
                pass
        return (rr.status, ct_ok, doc_ok, val, rr.elapsed, rr.raw[:120])

    def one_increment_barrier(_):
        barrier.wait(timeout=10)
        return increment_once()

    with ThreadPoolExecutor(max_workers=n) as ex:
        out = list(ex.map(one_increment_barrier, range(n)))
    bad = [x for x in out if x[0] != 200 or not x[1] or not x[2] or x[4] > 5.0]
    vals = sorted(x[3] for x in out if x[3] is not None)
    expected = list(range(101, 101 + n))
    check("64 concurrent increments all 200 json within 5s", not bad, repr(bad[:3]))
    check("64 concurrent increments return distinct contiguous 101..164", vals == expected,
          "got count=%d min=%r max=%r dups=%r" % (len(vals), vals[0] if vals else None, vals[-1] if vals else None,
                                                   sorted({v for v in vals if vals.count(v) > 1})[:10]))
    get_counter(100 + n, "final value after 64 concurrent increments is 164")

    # --- reset synchrony after concurrent increments ---
    r = request(base, "POST", "/_test/reset", body={"value": 5})
    check("reset 5 after concurrency -> 204", r.status == 204 and r.raw == b"", "status=%s body=%r" % (r.status, r.raw[:120]))
    n2 = 20
    with ThreadPoolExecutor(max_workers=n2) as ex:
        out2 = list(ex.map(lambda _: increment_once(), range(n2)))
    vals2 = sorted(x[3] for x in out2 if x[3] is not None)
    check("20 increments after reset 5 return 6..25", vals2 == list(range(6, 26)), "got=%r" % (vals2,))
    get_counter(25, "final value after reset5 + 20 increments is 25")
    r = request(base, "POST", "/_test/reset", body={"value": 777})
    check("reset 777 -> 204", r.status == 204 and r.raw == b"", "status=%s body=%r" % (r.status, r.raw[:120]))
    get_counter(777, "read immediately after reset 777 sees 777")

    # --- final reset leaves no old state ---
    r = request(base, "POST", "/_test/reset", body={"value": 0})
    check("final reset 0 -> 204", r.status == 204 and r.raw == b"", "status=%s body=%r" % (r.status, r.raw[:120]))
    get_counter(0, "final read after reset 0 sees 0")

    passed = sum(1 for c in checks if c["passed"])
    total = len(checks)
    report = {"base_url": base, "passed": passed, "total": total,
              "ok": passed == total, "checks": checks}
    with open(args.report, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    print("SUMMARY %d/%d passed -> %s" % (passed, total, args.report))
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
