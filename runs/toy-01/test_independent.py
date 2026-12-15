import json
import sys
import threading
import urllib.error
import urllib.request

BASE = sys.argv[1]
failures = []


def req(method, path, body=None, raw=False, headers=None):
    data = body if raw else (None if body is None else json.dumps(body).encode())
    r = urllib.request.Request(BASE + path, data=data, method=method)
    if headers:
        for k, v in headers.items():
            r.add_header(k, v)
    try:
        with urllib.request.urlopen(r, timeout=5) as resp:
            return resp.status, dict(resp.headers), resp.read()
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read()


def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + ((" :: " + str(detail)) if detail else ""))
    if not cond:
        failures.append(name)


def expect_json(method, path, body, status, payload, name):
    st, hd, bd = req(method, path, body)
    ct = hd.get("Content-Type", "")
    ok = st == status and ct.split(";")[0].strip() == "application/json" and json.loads(bd) == payload
    check(name, ok, f"status={st} ct={ct!r} body={bd!r}")


# health
expect_json("GET", "/health", None, 200, {"status": "ok"}, "health 200 json ok")

# fresh counter
expect_json("GET", "/counter", None, 200, {"value": 0}, "fresh counter 0")
expect_json("GET", "/counter", None, 200, {"value": 0}, "read does not mutate")

# increment empty body and {}
st, hd, bd = req("POST", "/counter/increment", b"", raw=True)
check("increment empty body", st == 200 and hd.get("Content-Type", "").split(";")[0] == "application/json" and json.loads(bd) == {"value": 1}, (st, hd.get("Content-Type"), bd))
expect_json("POST", "/counter/increment", {}, 200, {"value": 2}, "increment {} -> 2")
expect_json("GET", "/counter", None, 200, {"value": 2}, "read after increments = 2")

# reset 7
st, hd, bd = req("POST", "/_test/reset", {"value": 7})
check("reset 7 -> 204 empty", st == 204 and bd == b"", (st, bd, dict(hd)))
expect_json("GET", "/counter", None, 200, {"value": 7}, "synchronous read after reset = 7")
expect_json("POST", "/counter/increment", None, 200, {"value": 8}, "increment from 7 -> 8")
expect_json("POST", "/counter/increment", None, 200, {"value": 9}, "increment from 8 -> 9")
expect_json("GET", "/counter", None, 200, {"value": 9}, "next read = 9")

# repeated resets leave no earlier state
req("POST", "/_test/reset", {"value": 100})
expect_json("POST", "/counter/increment", None, 200, {"value": 101}, "reset 100 then increment -> 101")
req("POST", "/_test/reset", {"value": 5})
expect_json("GET", "/counter", None, 200, {"value": 5}, "repeated reset 5 -> read 5")
req("POST", "/_test/reset", {"value": 0})
expect_json("GET", "/counter", None, 200, {"value": 0}, "reset 0 -> read 0, no stale state")

# boundary
st, hd, bd = req("POST", "/_test/reset", {"value": 1000000})
check("reset max 1000000 -> 204 empty", st == 204 and bd == b"", (st, bd))
expect_json("POST", "/counter/increment", None, 200, {"value": 1000001}, "boundary increment 1000000 -> 1000001")
expect_json("GET", "/counter", None, 200, {"value": 1000001}, "boundary read 1000001")
req("POST", "/_test/reset", {"value": 0})
expect_json("GET", "/counter", None, 200, {"value": 0}, "boundary reset back to 0 -> read 0")

# shared counter concurrency
req("POST", "/_test/reset", {"value": 0})
results = []
lock = threading.Lock()


def inc():
    r = req("POST", "/counter/increment", None)
    with lock:
        results.append((r[0], json.loads(r[2])["value"]))


threads = [threading.Thread(target=inc) for _ in range(40)]
for t in threads:
    t.start()
for t in threads:
    t.join()
vals = sorted(v for s, v in results if s == 200)
ok = len(vals) == 40 and vals == list(range(1, 41)) and all(s == 200 for s, _ in results)
check("40 concurrent increments shared, unique 1..40", ok, results[:5])
expect_json("GET", "/counter", None, 200, {"value": 40}, "read after 40 concurrent = 40")

# reset synchronous under repeated resets
for n in (3, 42, 888, 17):
    st, hd, bd = req("POST", "/_test/reset", {"value": n})
    expect_json("GET", "/counter", None, 200, {"value": n}, f"synchronous reset {n}")

print("RESULT:", "PASS" if not failures else "FAIL " + ",".join(failures))
sys.exit(1 if failures else 0)
