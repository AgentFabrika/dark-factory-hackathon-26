"""MLProof probes: health/auth/errors, reset, validation."""
from __future__ import annotations

import json


def g_health_auth(p):
    p.reset()
    p.eq("health 200", p.get("/health").status, 200)
    p.err("no auth summary 401", p.get("/summary"), 401, "unauthenticated")
    p.err("unknown token 401", p.get("/summary", "nope"), 401, "unauthenticated")
    p.err("feed summary 403", p.get("/summary", "feed0"), 403, "forbidden")
    p.err("team summary 403", p.get("/summary", "tt1"), 403, "forbidden")
    got = p.get("/summary", "ops0")
    p.eq("baseline summary status", got.status, 200)
    p.named_eq("baseline summary", got.json, {"day": 0, "open_exposures": 0, "overdue": 0,
                                              "exploited_open": 0, "risk": 0})
    p.err("release no auth", p.req("POST", "/releases", body={
        "package": "a", "version": "1.0.0", "day": 0}, key=p.key()), 401, "unauthenticated")
    p.err("release scanner 403", p.post("/releases", "scan0", {
        "package": "a", "version": "1.0.0", "day": 0}), 403, "forbidden")
    p.err("release ops 403", p.post("/releases", "ops0", {
        "package": "a", "version": "1.0.0", "day": 0}), 403, "forbidden")
    p.eq("release feed 201", p.post("/releases", "feed0", {
        "package": "libz", "version": "1.0.0", "day": 0}).status, 201)
    dep = p.get("/deployments/d1", "tt1")
    p.eq("team own deployment", (dep.status,
         dep.json["deployment"]["deployment_id"] if dep.json else None), (200, "d1"))
    p.err("team foreign deployment 404", p.get("/deployments/d2", "tt1"), 404, "not_found")
    p.err("team unknown deployment 404", p.get("/deployments/zzz", "tt1"), 404, "not_found")
    p.eq("ops deployment", p.get("/deployments/d1", "ops0").status, 200)
    p.err("feed exposures 403", p.get("/exposures", "feed0"), 403, "forbidden")
    p.eq("team exposures", p.get("/exposures", "tt1").status, 200)
    p.err("team foreign filter 404", p.get("/exposures", "tt1", params={"deployment_id": "d2"}), 404, "not_found")
    p.err("team unknown filter 404", p.get("/exposures", "tt1", params={"deployment_id": "zzz"}), 404, "not_found")
    p.eq("ops own filter", p.get("/exposures", "ops0", params={"deployment_id": "d1"}).status, 200)
    p.err("advisory unknown ops 404", p.get("/advisories/A0", "ops0"), 404, "not_found")
    p.err("advisory feed 403", p.get("/advisories/A0", "feed0"), 403, "forbidden")
    p.err("tokens feed 403", p.post("/tokens", "feed0", {"role": "feed", "token": "zz", "day": 0}), 403, "forbidden")
    p.err("scan feed 403", p.post("/deployments/d1/scans", "feed0", {"day": 0, "packages": []}), 403, "forbidden")
    p.err("plan scanner 403", p.post("/plans", "scan0", {"day": 0, "slots": 0}), 403, "forbidden")
    p.err("change team 403", p.post("/deployments/d1/changes", "tt1", {"day": 0, "criticality": 2}), 403, "forbidden")
    p.err("authz before path", p.get("/advisories/unknown", "feed0"), 403, "forbidden")
    p.err("unknown token before path", p.get("/advisories/unknown", "bogus"), 401, "unauthenticated")
    p.err("path id before body", p.post("/deployments/unknown/scans", "scan0", {}), 404, "not_found")
    p.err("path advisory before body", p.post("/advisories/unknown/exploited", "feed0", {}), 404, "not_found")
    for h in ("Bearer", "Basic abc"):
        p.err(f"auth header {h!r} 401", p.req("GET", "/summary", headers={"Authorization": h}), 401, "unauthenticated")


def g_reset(p):
    p.reset()
    p.post("/releases", "feed0", {"package": "libz", "version": "1.0.0", "day": 1})
    p.post("/advisories", "feed0", {"advisory_id": "A1", "package": "libz",
                                    "ranges": [{"introduced": "1.0.0", "fixed": "2.0.0"}],
                                    "severity": 50, "likelihood": 10, "day": 1})
    p.post("/deployments/d1/scans", "scan0", {"day": 1, "packages": [{"package": "libz", "version": "1.0.0"}]})
    p.post("/plans", "ops0", {"day": 1, "slots": 0})
    base = {
        "teams": [{"team_id": "t1", "token": "tt1"}, {"team_id": "t2", "token": "tt2"}],
        "deployments": [
            {"deployment_id": "d1", "team_id": "t1", "criticality": 3, "windows": [0, 3]},
            {"deployment_id": "d2", "team_id": "t2", "criticality": 2, "windows": [1, 4]},
        ],
        "feed_token": "feed0", "scanner_token": "scan0", "ops_token": "ops0",
    }
    p.err("reset malformed", p.import_raw(b"{"), 422, "validation_failed")
    p.err("reset array", p.import_raw(b"[]"), 422, "validation_failed")
    p.err("reset null", p.import_raw(b"null"), 422, "validation_failed")
    muts = [
        ("missing ops", lambda b: b.pop("ops_token")),
        ("extra top", lambda b: b.update({"extra": 1})),
        ("dup team id", lambda b: b["teams"].append({"team_id": "t1", "token": "other"})),
        ("dup token", lambda b: b.__setitem__("feed_token", "tt1")),
        ("dup team token", lambda b: b["teams"].append({"team_id": "t3", "token": "tt1"})),
        ("empty feed token", lambda b: b.__setitem__("feed_token", "")),
        ("nonstring scanner token", lambda b: b.__setitem__("scanner_token", 5)),
        ("unknown team dep", lambda b: b["deployments"][0].__setitem__("team_id", "zz")),
        ("crit 0", lambda b: b["deployments"][0].__setitem__("criticality", 0)),
        ("crit 6", lambda b: b["deployments"][0].__setitem__("criticality", 6)),
        ("crit float", lambda b: b["deployments"][0].__setitem__("criticality", 2.0)),
        ("crit bool", lambda b: b["deployments"][0].__setitem__("criticality", True)),
        ("crit str", lambda b: b["deployments"][0].__setitem__("criticality", "3")),
        ("windows empty", lambda b: b["deployments"][0].__setitem__("windows", [])),
        ("windows dup", lambda b: b["deployments"][0].__setitem__("windows", [0, 0])),
        ("windows 7", lambda b: b["deployments"][0].__setitem__("windows", [7])),
        ("windows -1", lambda b: b["deployments"][0].__setitem__("windows", [-1])),
        ("windows float", lambda b: b["deployments"][0].__setitem__("windows", [1.0])),
        ("windows bool", lambda b: b["deployments"][0].__setitem__("windows", [True])),
        ("windows str", lambda b: b["deployments"][0].__setitem__("windows", "0")),
        ("team missing token", lambda b: b["teams"][0].pop("token")),
        ("team extra", lambda b: b["teams"][0].update({"x": 1})),
        ("team empty id", lambda b: b["teams"][0].__setitem__("team_id", "")),
        ("team empty token", lambda b: b["teams"][0].__setitem__("token", "")),
        ("dep extra", lambda b: b["deployments"][0].update({"x": 1})),
        ("dep dup id", lambda b: b["deployments"][1].__setitem__("deployment_id", "d1")),
        ("teams missing", lambda b: b.pop("teams")),
        ("deployments missing", lambda b: b.pop("deployments")),
    ]
    for name, mut in muts:
        b = json.loads(json.dumps(base))
        mut(b)
        p.err(f"reset invalid {name}", p.reset(b), 422, "validation_failed")
    s = p.summary()
    p.eq("reset invalid state day", s.json.get("day") if s.json else None, 1)
    dep = p.get("/deployments/d1", "ops0")
    p.eq("reset invalid scan state", dep.json["deployment"]["last_scan_day"] if dep.json else None, 1)
    p.err("reset invalid state plan kept", p.post("/plans", "ops0", {"day": 1, "slots": 0}), 409, "already_planned")
    p.err("reset invalid state advisory kept", p.post("/advisories", "feed0", {
        "advisory_id": "A1", "package": "libz",
        "ranges": [{"introduced": "1.0.0", "fixed": "2.0.0"}],
        "severity": 50, "likelihood": 10, "day": 1}), 409, "already_exists")
    fresh = json.loads(json.dumps(base))
    fresh["teams"][0]["token"] = "newteam1"
    fresh["feed_token"] = "newfeed"
    fresh["scanner_token"] = "newscan"
    fresh["ops_token"] = "newops"
    r = p.reset(fresh)
    p.eq("valid reset 204", (r.status, r.text), (204, ""))
    p.named_eq("reset zeros", p.summary("newops").json,
               {"day": 0, "open_exposures": 0, "overdue": 0, "exploited_open": 0, "risk": 0})
    dep = p.get("/deployments/d1", "newops")
    p.eq("reset dep cleared", (dep.json["deployment"]["packages"],
         dep.json["deployment"]["last_scan_day"]) if dep.json else None, ([], None))
    p.eq("reset release history cleared", p.post("/releases", "newfeed", {
        "package": "libz", "version": "1.0.0", "day": 0}).status, 201)
    p.eq("reset advisory history cleared", p.post("/advisories", "newfeed", {
        "advisory_id": "A1", "package": "libz",
        "ranges": [{"introduced": "1.0.0", "fixed": "2.0.0"}],
        "severity": 50, "likelihood": 10, "day": 0}).status, 201)
    p.eq("reset plan history cleared", p.post("/plans", "newops", {"day": 0, "slots": 0}).status, 201)
    p.err("old token unknown after reset", p.get("/summary", "ops0"), 401, "unauthenticated")
    r = p.post("/tokens", "newops", {"team_id": "t1", "token": "feed0", "day": 0})
    p.eq("reset token history cleared", r.status, 200)


def g_validation(p):
    p.reset()
    bads = [
        ("missing package", {"version": "1.0.0", "day": 0}),
        ("missing version", {"package": "a", "day": 0}),
        ("missing day", {"package": "a", "version": "1.0.0"}),
        ("extra field", {"package": "a", "version": "1.0.0", "day": 0, "x": 1}),
        ("pkg empty", {"package": "", "version": "1.0.0", "day": 0}),
        ("pkg upper", {"package": "A", "version": "1.0.0", "day": 0}),
        ("pkg leading hyphen", {"package": "-a", "version": "1.0.0", "day": 0}),
        ("pkg underscore", {"package": "a_b", "version": "1.0.0", "day": 0}),
        ("pkg space", {"package": "a b", "version": "1.0.0", "day": 0}),
        ("pkg 65", {"package": "a" * 65, "version": "1.0.0", "day": 0}),
        ("pkg int", {"package": 5, "version": "1.0.0", "day": 0}),
        ("ver 2 comps", {"package": "a", "version": "1.2", "day": 0}),
        ("ver 4 comps", {"package": "a", "version": "1.2.3.4", "day": 0}),
        ("ver leading major", {"package": "a", "version": "01.2.3", "day": 0}),
        ("ver leading minor", {"package": "a", "version": "1.02.3", "day": 0}),
        ("ver leading patch", {"package": "a", "version": "1.2.03", "day": 0}),
        ("ver trailing space", {"package": "a", "version": "1.2.3 ", "day": 0}),
        ("ver v prefix", {"package": "a", "version": "v1.2.3", "day": 0}),
        ("ver negative", {"package": "a", "version": "1.2.-1", "day": 0}),
        ("ver 10 digits", {"package": "a", "version": "1234567890.0.0", "day": 0}),
        ("ver int", {"package": "a", "version": 123, "day": 0}),
        ("day negative", {"package": "a", "version": "1.0.0", "day": -1}),
        ("day float", {"package": "a", "version": "1.0.0", "day": 1.0}),
        ("day bool", {"package": "a", "version": "1.0.0", "day": True}),
        ("day str", {"package": "a", "version": "1.0.0", "day": "1"}),
    ]
    for name, body in bads:
        p.err(f"release invalid {name}", p.post("/releases", "feed0", body), 422, "validation_failed")
    p.err("release missing key", p.post("/releases", "feed0", {
        "package": "a", "version": "1.0.0", "day": 0}, key=None), 422, "validation_failed")
    p.err("release empty key", p.post("/releases", "feed0", {
        "package": "a", "version": "1.0.0", "day": 0}, key=""), 422, "validation_failed")
    p.err("release 201 key", p.post("/releases", "feed0", {
        "package": "a", "version": "1.0.0", "day": 0}, key="x" * 201), 422, "validation_failed")
    good = [("a", "0.0.0"), ("a" * 64, "1.0.0"), ("0-", "0.1.0"),
            ("a--b", "1.2.3"), ("pkgv", "999999999.999999999.999999999"),
            ("pkgw", "1.10.0")]
    for pkg, ver in good:
        use_key = "x" * 200 if pkg == "a" * 64 else "AUTO"
        r = p.post("/releases", "feed0", {"package": pkg, "version": ver, "day": 0}, key=use_key)
        p.eq(f"release valid {pkg[:6]} {ver}", r.status, 201)
        if r.status == 201 and r.json:
            rel = r.json.get("release", {})
            p.eq(f"release echo {pkg[:6]} {ver}", (rel.get("package"), rel.get("version"), rel.get("day")),
                 (pkg, ver, 0))
    p.err("release duplicate", p.post("/releases", "feed0", {
        "package": "a", "version": "0.0.0", "day": 0}), 409, "already_released")
    p.eq("release day5", p.post("/releases", "feed0", {
        "package": "late", "version": "1.0.0", "day": 5}).status, 201)
    p.err("release stale", p.post("/releases", "feed0", {
        "package": "late2", "version": "1.0.0", "day": 4}), 409, "stale_time")
    p.err("release stale before dup", p.post("/releases", "feed0", {
        "package": "late", "version": "1.0.0", "day": 4}), 409, "stale_time")
    p.eq("release stale not applied", p.post("/releases", "feed0", {
        "package": "late2", "version": "1.0.0", "day": 5}).status, 201)

    base_adv = {"advisory_id": "B", "package": "a",
                "ranges": [{"introduced": None, "fixed": None}],
                "severity": 1, "likelihood": 1, "day": 5}
    adv_bad = []
    for name, mut in [
        ("missing field", lambda b: b.pop("likelihood")),
        ("extra top", lambda b: b.update({"x": 1})),
        ("id empty", lambda b: b.__setitem__("advisory_id", "")),
        ("id 65", lambda b: b.__setitem__("advisory_id", "a" * 65)),
        ("id space", lambda b: b.__setitem__("advisory_id", "A B")),
        ("pkg bad", lambda b: b.__setitem__("package", "A")),
        ("ranges empty", lambda b: b.__setitem__("ranges", [])),
        ("ranges 11", lambda b: b.__setitem__("ranges", [{"introduced": None, "fixed": None}] * 11)),
        ("range not obj", lambda b: b.__setitem__("ranges", [5])),
        ("range extra", lambda b: b.__setitem__("ranges", [{"introduced": None, "fixed": None, "x": 1}])),
        ("range missing fixed", lambda b: b.__setitem__("ranges", [{"introduced": None}])),
        ("range intro bad", lambda b: b.__setitem__("ranges", [{"introduced": "1.2", "fixed": None}])),
        ("range fixed bad", lambda b: b.__setitem__("ranges", [{"introduced": None, "fixed": "1.2.3.4"}])),
        ("range equal", lambda b: b.__setitem__("ranges", [{"introduced": "1.0.0", "fixed": "1.0.0"}])),
        ("range inverted", lambda b: b.__setitem__("ranges", [{"introduced": "2.0.0", "fixed": "1.0.0"}])),
        ("sev -1", lambda b: b.__setitem__("severity", -1)),
        ("sev 101", lambda b: b.__setitem__("severity", 101)),
        ("sev float", lambda b: b.__setitem__("severity", 1.0)),
        ("sev bool", lambda b: b.__setitem__("severity", True)),
        ("sev str", lambda b: b.__setitem__("severity", "1")),
        ("like -1", lambda b: b.__setitem__("likelihood", -1)),
        ("like 1001", lambda b: b.__setitem__("likelihood", 1001)),
        ("like float", lambda b: b.__setitem__("likelihood", 1.0)),
        ("like bool", lambda b: b.__setitem__("likelihood", True)),
        ("day negative", lambda b: b.__setitem__("day", -1)),
        ("day float", lambda b: b.__setitem__("day", 5.0)),
        ("day bool", lambda b: b.__setitem__("day", True)),
    ]:
        b = json.loads(json.dumps(base_adv))
        mut(b)
        adv_bad.append((name, b))
    for name, body in adv_bad:
        p.err(f"advisory invalid {name}", p.post("/advisories", "feed0", body), 422, "validation_failed")
    body = {"advisory_id": "Adv._:-1", "package": "never-released",
            "ranges": [{"introduced": "0.0.0", "fixed": "999999999.999999999.999999999"},
                       {"introduced": None, "fixed": None}],
            "severity": 0, "likelihood": 0, "day": 5}
    r = p.post("/advisories", "feed0", body)
    p.eq("advisory valid null-bound", r.status, 201)
    if r.status == 201 and r.json:
        a = r.json.get("advisory", {})
        p.eq("advisory response fields", {k: a.get(k) for k in (
            "advisory_id", "package", "ranges", "severity", "likelihood",
            "published_day", "exploited_day")},
            {"advisory_id": "Adv._:-1", "package": "never-released", "ranges": body["ranges"],
             "severity": 0, "likelihood": 0, "published_day": 5, "exploited_day": None})
    p.err("advisory duplicate", p.post("/advisories", "feed0", {
        "advisory_id": "Adv._:-1", "package": "other",
        "ranges": [{"introduced": None, "fixed": None}],
        "severity": 90, "likelihood": 1000, "day": 5}), 409, "already_exists")
    p.post("/releases", "feed0", {"package": "later", "version": "1.0.0", "day": 6})
    p.err("advisory stale", p.post("/advisories", "feed0", {
        "advisory_id": "New", "package": "a",
        "ranges": [{"introduced": None, "fixed": None}],
        "severity": 1, "likelihood": 1, "day": 5}), 409, "stale_time")
    p.err("advisory stale before dup", p.post("/advisories", "feed0", {
        "advisory_id": "Adv._:-1", "package": "a",
        "ranges": [{"introduced": None, "fixed": None}],
        "severity": 1, "likelihood": 1, "day": 5}), 409, "stale_time")
    p.err("exploited unknown 404", p.post("/advisories/Nope/exploited", "feed0", {"day": 6}), 404, "not_found")
    p.err("exploited missing day", p.post("/advisories/Adv._:-1/exploited", "feed0", {}), 422, "validation_failed")
    p.err("exploited extra", p.post("/advisories/Adv._:-1/exploited", "feed0", {"day": 6, "x": 1}), 422, "validation_failed")
    p.err("exploited stale", p.post("/advisories/Adv._:-1/exploited", "feed0", {"day": 5}), 409, "stale_time")
    r = p.post("/advisories/Adv._:-1/exploited", "feed0", {"day": 6})
    p.eq("exploited ok", r.status, 200)
    p.eq("exploited day echo", r.json.get("advisory", {}).get("exploited_day") if r.json else None, 6)
    p.err("exploited repeat", p.post("/advisories/Adv._:-1/exploited", "feed0", {"day": 6}), 409, "already_exploited")
    p.post("/releases", "feed0", {"package": "later2", "version": "1.0.0", "day": 7})
    p.err("exploited stale before already", p.post("/advisories/Adv._:-1/exploited", "feed0", {"day": 6}), 409, "stale_time")
    g = p.get("/advisories/Adv._:-1", "ops0")
    p.eq("get advisory ok", g.status, 200)
    p.eq("get advisory exploited", g.json.get("advisory", {}).get("exploited_day") if g.json else None, 6)
    p.err("get advisory team 403", p.get("/advisories/Adv._:-1", "tt1"), 403, "forbidden")
    for path, tok in [("/releases", "feed0"), ("/advisories", "feed0"),
                      ("/advisories/Adv._:-1/exploited", "feed0"),
                      ("/deployments/d1/scans", "scan0"),
                      ("/deployments/d1/changes", "ops0"),
                      ("/tokens", "ops0"), ("/plans", "ops0")]:
        p.err(f"malformed json {path}", p.req("POST", path, token=tok, raw=b"{", key=p.key()), 422, "validation_failed")
        p.err(f"json array {path}", p.req("POST", path, token=tok, raw=b"[]", key=p.key()), 422, "validation_failed")
