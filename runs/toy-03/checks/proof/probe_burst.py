#!/usr/bin/env python3
"""Independent stage-3 concurrent increment burst probe.

Derived only from the stage-3 brief. Starts N separate clients that pre-connect,
synchronize on a barrier, then POST /counter/increment together. Every burst must
return exactly the contiguous window of values and leave the server at the
expected final value; a duplicate or missing value is a lost increment.
"""
import argparse
import http.client
import json
import sys
import threading
import time
from urllib.parse import urlparse


def make_connection(base, timeout=15.0):
    u = urlparse(base)
    return http.client.HTTPConnection(u.hostname, u.port or 80, timeout=timeout)


def request(base, method, path, body=None, timeout=10.0):
    conn = make_connection(base, timeout)
    headers = {}
    data = None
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


def reset(base, value):
    st, hd, raw, el = request(base, "POST", "/_test/reset", {"value": value})
    if st != 204 or raw != b"":
        raise RuntimeError("reset %r failed status=%s body=%r" % (value, st, raw[:120]))
    return el


def get_counter(base):
    st, hd, raw, el = request(base, "GET", "/counter")
    if st != 200:
        raise RuntimeError("GET /counter failed status=%s body=%r" % (st, raw[:120]))
    d = json.loads(raw.decode())
    if not isinstance(d, dict) or set(d) != {"value"} or type(d["value"]) is not int:
        raise RuntimeError("bad counter body %r" % (raw[:120],))
    return d["value"]


def burst_once(base, clients, timeout=15.0):
    results = []
    lock = threading.Lock()
    barrier = threading.Barrier(clients + 1)
    started = []

    def worker(index):
        rec = {"index": index}
        conn = None
        try:
            conn = make_connection(base, timeout)
            conn.connect()
            barrier.wait(timeout=10)
            t0 = time.monotonic()
            conn.request("POST", "/counter/increment", body=b"")
            r = conn.getresponse()
            raw = r.read()
            rec.update({
                "status": r.status,
                "content_type": r.getheader("Content-Type"),
                "raw": raw[:300].decode("utf-8", "replace"),
                "elapsed": time.monotonic() - t0,
            })
        except Exception as e:
            rec["error"] = repr(e)
        finally:
            if conn is not None:
                try:
                    conn.close()
                except Exception:
                    pass
        with lock:
            results.append(rec)

    threads = [threading.Thread(target=worker, args=(i,), daemon=True) for i in range(clients)]
    for t in threads:
        t.start()
    started.append(True)
    try:
        barrier.wait(timeout=10)
    except threading.BrokenBarrierError:
        pass
    for t in threads:
        t.join(timeout=timeout + 15)
    return results


def evaluate_burst(base, results, expected_start, clients, label, checks):
    def check(name, ok, detail=""):
        checks.append({"name": name, "passed": bool(ok), "detail": str(detail)})
        print(("PASS " if ok else "FAIL ") + name + ((" :: " + str(detail)) if detail and not ok else ""))

    errors = [r for r in results if "error" in r]
    statuses = [r.get("status") for r in results]
    bad_status = [r for r in results if r.get("status") != 200]
    check(label + ": no transport/connection errors", not errors,
          "errors=%r" % (errors[:3],))
    check(label + ": all %d responses are 200 (no 5xx)" % clients,
          not bad_status and len(results) == clients,
          "statuses=%r results=%d" % (statuses, len(results)))
    values = []
    bad_json = []
    for r in results:
        if "raw" not in r:
            continue
        ct = (r.get("content_type") or "").split(";")[0].strip().lower()
        try:
            doc = json.loads(r["raw"])
            ok = (ct == "application/json" and isinstance(doc, dict) and
                  set(doc) == {"value"} and type(doc["value"]) is int)
            if ok:
                values.append(doc["value"])
            else:
                bad_json.append(r)
        except Exception:
            bad_json.append(r)
    check(label + ": all responses are JSON objects with integer value", not bad_json,
          "bad=%r" % (bad_json[:3],))
    expected = list(range(expected_start + 1, expected_start + clients + 1))
    check(label + ": returned values are exactly %d..%d each once" %
          (expected_start + 1, expected_start + clients),
          sorted(values) == expected,
          "got_count=%d unique=%d min=%r max=%r duplicates=%r missing=%r" % (
              len(values), len(set(values)),
              min(values) if values else None, max(values) if values else None,
              sorted({v for v in values if values.count(v) > 1})[:10],
              sorted(set(expected) - set(values))[:10]))
    check(label + ": no duplicate returned values", len(values) == len(set(values)),
          "duplicates=%r" % (sorted({v for v in values if values.count(v) > 1})[:10],))
    try:
        final = get_counter(base)
    except Exception as e:
        check(label + ": final GET /counter valid", False, repr(e))
        return
    check(label + ": final GET /counter is %d" % (expected_start + clients),
          final == expected_start + clients,
          "final=%r expected=%r" % (final, expected_start + clients))
    elapsed = [r.get("elapsed") for r in results if r.get("elapsed") is not None]
    print("INFO " + label + ": max_response_seconds=%.3f" % (max(elapsed) if elapsed else -1))


def safe_values(results):
    values = []
    for r in results:
        if "raw" not in r:
            continue
        try:
            doc = json.loads(r["raw"])
            if isinstance(doc, dict) and type(doc.get("value")) is int:
                values.append(doc["value"])
        except Exception:
            pass
    return sorted(values)


def run_suite(base, seeds, bursts, modes, clients):
    out = {"base_url": base, "clients": clients, "bursts_per_seed": bursts,
           "seeds": seeds, "modes": modes, "bursts": [], "checks": []}
    checks = out["checks"]

    def check(name, ok, detail=""):
        checks.append({"name": name, "passed": bool(ok), "detail": str(detail)})
        print(("PASS " if ok else "FAIL ") + name + ((" :: " + str(detail)) if detail and not ok else ""))

    for mode in modes:
        for seed in seeds:
            if mode == "reset":
                start = seed
                for b in range(bursts):
                    reset(base, seed)
                    start = seed
                    results = burst_once(base, clients)
                    label = "%s seed=%d burst=%d" % (mode, seed, b + 1)
                    evaluate_burst(base, results, start, clients, label, checks)
                    out["bursts"].append({"mode": mode, "seed": seed, "burst": b + 1,
                                          "expected_start": start,
                                          "values": safe_values(results)})
            elif mode == "back-to-back":
                reset(base, seed)
                current = seed
                for b in range(bursts):
                    results = burst_once(base, clients)
                    label = "%s seed=%d burst=%d" % (mode, seed, b + 1)
                    evaluate_burst(base, results, current, clients, label, checks)
                    out["bursts"].append({"mode": mode, "seed": seed, "burst": b + 1,
                                          "expected_start": current,
                                          "values": safe_values(results)})
                    current += clients
            else:
                raise ValueError("unknown mode %r" % (mode,))
    try:
        reset(base, 0)
    except Exception:
        pass
    out["passed"] = sum(1 for c in checks if c["passed"])
    out["total"] = len(checks)
    out["ok"] = out["passed"] == out["total"]
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", required=True)
    ap.add_argument("--report", required=True)
    ap.add_argument("--seeds", default="0,7,123456,1000000")
    ap.add_argument("--bursts", type=int, default=3)
    ap.add_argument("--clients", type=int, default=20)
    ap.add_argument("--modes", default="reset,back-to-back")
    args = ap.parse_args()
    seeds = [int(x) for x in args.seeds.split(",") if x.strip()]
    modes = [x.strip() for x in args.modes.split(",") if x.strip()]
    out = run_suite(args.base_url.rstrip("/"), seeds, args.bursts, modes, args.clients)
    with open(args.report, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
    print("SUMMARY %d/%d passed -> %s" % (out["passed"], out["total"], args.report))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
