#!/usr/bin/env python3
"""Sequential stage-4 by-semantics probe for POST /counter/increment."""
import argparse
import http.client
import json
import sys
from urllib.parse import urlparse


def request(base, method, path, body=None, raw_body=None, timeout=10.0):
    u = urlparse(base)
    conn = http.client.HTTPConnection(u.hostname, u.port or 80, timeout=timeout)
    headers = {}
    data = None
    if raw_body is not None:
        data = raw_body
    elif isinstance(body, (dict, list)):
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    elif isinstance(body, str):
        data = body.encode("utf-8")
    elif body is not None:
        data = body
    try:
        conn.request(method, path, body=data, headers=headers)
        r = conn.getresponse()
        raw = r.read()
        return r.status, {k.lower(): v for k, v in r.getheaders()}, raw
    finally:
        conn.close()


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

    def reset(v):
        st, hd, raw = request(base, "POST", "/_test/reset", {"value": v})
        if st != 204 or raw != b"":
            raise RuntimeError("reset %r failed status=%s body=%r" % (v, st, raw[:100]))

    def read():
        st, hd, raw = request(base, "GET", "/counter")
        if st != 200:
            raise RuntimeError("GET /counter failed %s %r" % (st, raw[:100]))
        d = json.loads(raw.decode())
        if not isinstance(d, dict) or set(d) != {"value"} or type(d["value"]) is not int:
            raise RuntimeError("bad counter body %r" % (raw[:100],))
        return d["value"]

    def increment(body=None):
        st, hd, raw = request(base, "POST", "/counter/increment", body)
        ct = (hd.get("content-type") or "").split(";")[0].strip().lower()
        val = None
        if st == 200 and ct == "application/json":
            try:
                doc = json.loads(raw.decode())
                if isinstance(doc, dict) and set(doc) == {"value"} and type(doc["value"]) is int:
                    val = doc["value"]
            except Exception:
                val = None
        return st, ct, raw, val

    # explicit by
    reset(7)
    st, ct, raw, val = increment({"by": 5})
    check("reset 7 then {\"by\":5} returns 200 json value 12",
          st == 200 and ct == "application/json" and val == 12,
          "status=%s ct=%r body=%r" % (st, ct, raw[:120]))
    check("server reads 12 after {\"by\":5} from 7", read() == 12, "server=%r" % (read(),))

    # absent, {}, {"by":1}
    reset(7)
    st, ct, raw, val = increment(None)
    check("no body still adds 1", st == 200 and val == 8, "status=%s body=%r" % (st, raw[:120]))
    st, ct, raw, val = increment({})
    check("{} still adds 1", st == 200 and val == 9, "status=%s body=%r" % (st, raw[:120]))
    st, ct, raw, val = increment({"by": 1})
    check("{\"by\":1} adds 1", st == 200 and val == 10, "status=%s body=%r" % (st, raw[:120]))
    check("server reads 10 after absent/{}/by1 sequence", read() == 10, "server=%r" % (read(),))

    # required invalid cases
    required_invalid = [{"by": 0}, {"by": -1}, {"by": "5"}, {"by": 1.5}]
    for payload in required_invalid:
        reset(20)
        st, ct, raw, val = increment(payload)
        check("%r returns 400 and changes nothing" % (payload,),
              st == 400 and read() == 20,
              "status=%s body=%r server=%r" % (st, raw[:120], read()))
        st, ct, raw, val = increment({"by": 2})
        check("valid increment after rejected %r works from unchanged 20 -> 22" % (payload,),
              st == 200 and val == 22 and read() == 22,
              "status=%s body=%r server=%r" % (st, raw[:120], read()))

    # non-integer JSON types / integer-valued float, reported separately
    extra_invalid = [{"by": 1.0}, {"by": None}, {"by": True}]
    for payload in extra_invalid:
        reset(20)
        st, ct, raw, val = increment(payload)
        check("non-integer type %r returns 400 and changes nothing" % (payload,),
              st == 400 and read() == 20,
              "status=%s body=%r server=%r" % (st, raw[:120], read()))

    # large positive amounts and boundary
    reset(0)
    st, ct, raw, val = increment({"by": 1000000})
    check("{\"by\":1000000} from 0 adds exactly 1000000",
          st == 200 and val == 1000000 and read() == 1000000,
          "status=%s body=%r server=%r" % (st, raw[:120], read()))
    st, ct, raw, val = increment({"by": 1})
    check("normal increment after large by returns 1000001",
          st == 200 and val == 1000001 and read() == 1000001,
          "status=%s body=%r server=%r" % (st, raw[:120], read()))

    reset(7)
    st, ct, raw, val = increment({"by": 210})
    check("{\"by\":210} from 7 returns 217", st == 200 and val == 217 and read() == 217,
          "status=%s body=%r server=%r" % (st, raw[:120], read()))

    reset(0)
    report = {"base_url": base, "passed": sum(1 for c in checks if c["passed"]),
              "total": len(checks), "ok": all(c["passed"] for c in checks), "checks": checks}
    with open(args.report, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    print("SUMMARY %d/%d passed -> %s" % (report["passed"], report["total"], args.report))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
