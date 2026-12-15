#!/usr/bin/env python3
"""Shared helpers for MLProof's independent Stage 1 probes (stdlib + httpx)."""
from __future__ import annotations

import re

import httpx

VERSION_RE = re.compile(r"(0|[1-9][0-9]{0,8})\.(0|[1-9][0-9]{0,8})\.(0|[1-9][0-9]{0,8})")
PACKAGE_RE = re.compile(r"[a-z0-9][a-z0-9-]{0,63}")
ID_RE = re.compile(r"[A-Za-z0-9_.:-]{1,64}")


def pv(s):
    m = VERSION_RE.fullmatch(s) if isinstance(s, str) else None
    return tuple(int(x) for x in m.groups()) if m else None


def inside(ver, ranges):
    at = pv(ver)
    for r in ranges:
        i, f = r["introduced"], r["fixed"]
        if (i is None or at >= pv(i)) and (f is None or at < pv(f)):
            return True
    return False


class Resp:
    def __init__(self, r):
        self.status = r.status_code
        self.text = r.text
        self.elapsed = r.elapsed.total_seconds()
        try:
            self.json = r.json()
        except Exception:
            self.json = None


class Fail:
    status = -1
    text = ""
    json = None
    elapsed = 0.0


class Probe:
    def __init__(self, base_url):
        self.base = base_url.rstrip("/")
        self.client = httpx.Client(base_url=self.base, timeout=15.0)
        self.results = []
        self.key_n = 0

    def key(self, prefix="k"):
        self.key_n += 1
        return f"{prefix}-{self.key_n}"

    def req(self, method, path, token=None, body=None, key=None, raw=None,
            headers=None, timeout=5.0, params=None):
        h = dict(headers or {})
        if token is not None:
            h["Authorization"] = f"Bearer {token}"
        if key is not None:
            h["Idempotency-Key"] = key
        try:
            if raw is not None:
                h.setdefault("Content-Type", "application/json")
                r = self.client.request(method, path, content=raw, headers=h,
                                        timeout=timeout, params=params)
            elif body is not None:
                r = self.client.request(method, path, json=body, headers=h,
                                        timeout=timeout, params=params)
            else:
                r = self.client.request(method, path, headers=h, timeout=timeout,
                                        params=params)
            return Resp(r)
        except Exception as e:
            f = Fail()
            f.text = repr(e)
            return f

    def get(self, path, token=None, **kw):
        return self.req("GET", path, token=token, **kw)

    def post(self, path, token, body, key="AUTO", **kw):
        if key == "AUTO":
            key = self.key()
        return self.req("POST", path, token=token, body=body, key=key, **kw)

    def check(self, name, cond, detail="", warn=False):
        self.results.append({"name": name, "ok": bool(cond),
                             "detail": str(detail)[:500], "warn": warn})
        if not cond:
            print(("WARN" if warn else "FAIL") + f": {name} :: {detail}", flush=True)
        return bool(cond)

    def eq(self, name, got, want, warn=False):
        return self.check(name, got == want, f"got={got!r} want={want!r}", warn=warn)

    def named_eq(self, name, got, want, warn=False):
        return self.check(name, named(got, want) == want,
                          f"got={named(got, want)!r} want={want!r}", warn=warn)

    def err(self, name, resp, status, code, warn=False):
        ok = (resp.status == status and isinstance(resp.json, dict)
              and isinstance(resp.json.get("error"), dict)
              and resp.json["error"].get("code") == code
              and isinstance(resp.json["error"].get("message"), str))
        return self.check(name, ok, f"status={resp.status} body={resp.text[:220]}", warn=warn)

    def reset(self, body=None):
        if body is None:
            body = default_reset()
        return self.req("POST", "/_test/reset", body=body, timeout=12.0)

    def export(self):
        return self.get("/_test/export")

    def import_raw(self, raw):
        return self.req("POST", "/_test/import", raw=raw, timeout=12.0)

    def import_obj(self, obj):
        return self.req("POST", "/_test/import", body=obj, timeout=12.0)

    def summary(self, token="ops0"):
        return self.get("/summary", token)

    def close(self):
        self.client.close()


def named(got, want):
    if isinstance(want, dict) and isinstance(got, dict):
        return {k: named(got.get(k), v) for k, v in want.items()}
    if isinstance(want, list) and isinstance(got, list) and len(got) == len(want):
        return [named(g, w) for g, w in zip(got, want)]
    return got


def default_reset():
    return {
        "teams": [
            {"team_id": "t1", "token": "tt1"},
            {"team_id": "t2", "token": "tt2"},
        ],
        "deployments": [
            {"deployment_id": "d1", "team_id": "t1", "criticality": 3, "windows": [0, 3]},
            {"deployment_id": "d2", "team_id": "t2", "criticality": 2, "windows": [1, 4]},
        ],
        "feed_token": "feed0", "scanner_token": "scan0", "ops_token": "ops0",
    }


def simple_reset(teams=("t1",), deployments=None, **tokens):
    default_deps = [{"deployment_id": "d1", "team_id": "t1", "criticality": 3, "windows": [0]}]
    return {
        "teams": [{"team_id": t, "token": f"tt{t[1:] or t}"} for t in teams],
        "deployments": deployments if deployments is not None else default_deps,
        "feed_token": tokens.get("feed_token", "feed0"),
        "scanner_token": tokens.get("scanner_token", "scan0"),
        "ops_token": tokens.get("ops_token", "ops0"),
    }
