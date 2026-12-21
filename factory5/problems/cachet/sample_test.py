"""Cachet stage 1 sample: the shipped smoke checks.

A sample, not the graded suite: one happy path across each surface so a service can be wired
against it. The spec is the contract. Passing everything here means the wiring is right, not
that the stage holds, and it says nothing about the objective.

Run against a started service:  CACHET_URL=http://localhost:8080 python3 sample_test.py
"""
import json
import os
import sys
import urllib.error
import urllib.request

BASE = os.environ.get("CACHET_URL", "http://localhost:8080").rstrip("/")


def call(method, path, body=None, timeout=1.0):
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(BASE + path, data=data, method=method,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
            return resp.status, (json.loads(raw) if raw else None)
    except urllib.error.HTTPError as err:
        raw = err.read()
        return err.code, (json.loads(raw) if raw else None)


OBJECTS = {"objects": [{"id": 1, "size": 4, "fetch_cost": 10}, {"id": 2, "size": 3, "fetch_cost": 5}]}


def fresh():
    assert call("POST", "/_test/reset", {}, 10.0)[0] == 204
    assert call("POST", "/objects", OBJECTS)[0] == 201


def test_health_and_reset():
    assert call("GET", "/health")[0] == 200
    assert call("POST", "/_test/reset", {}, 10.0)[0] == 204
    status, stats = call("GET", "/stats")
    assert status == 200 and stats["objects"] == 0 and stats["requests"] == 0


def test_register_objects():
    fresh()
    status, stats = call("GET", "/stats")
    assert status == 200 and stats["objects"] == 2
    status, body = call("POST", "/objects", {"objects": [{"id": 3, "size": 0, "fetch_cost": 1}]})
    assert status == 422 and body["error"]["code"] == "invalid_input"


def test_requests_and_admit():
    fresh()
    assert call("POST", "/requests", {"tick": 0, "ids": [1, 1, 2]})[0] == 200
    status, body = call("POST", "/admit", {"tick": 0, "capacity": 10})
    assert status == 200 and body["tick"] == 0
    assert isinstance(body["keep"], list) and set(body["keep"]) <= {1, 2}
    assert sum({1: 4, 2: 3}[i] for i in body["keep"]) <= 10
    status, body = call("POST", "/admit", {"tick": 0, "capacity": 10})
    assert status == 409 and body["error"]["code"] == "already_admitted"


def test_stats():
    fresh()
    call("POST", "/requests", {"tick": 0, "ids": [1, 1, 2]})
    call("POST", "/admit", {"tick": 0, "capacity": 10})
    status, stats = call("GET", "/stats")
    assert status == 200
    assert stats == {"tick": 0, "objects": 2, "requests": 3, "last_cost": 25}, stats


if __name__ == "__main__":
    failed = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print(f"ok   {name}")
            except Exception as err:  # noqa: BLE001
                failed += 1
                print(f"FAIL {name}: {err!r}")
    sys.exit(1 if failed else 0)
