"""MLProof probes: idempotency, export/import."""
from __future__ import annotations

import json


def g_idempotency(p):
    p.reset()
    # required header on every idempotent endpoint
    p.err("no key releases", p.post("/releases", "feed0", {"package": "liba", "version": "1.0.0", "day": 0}, key=None), 422, "validation_failed")
    p.err("no key advisories", p.post("/advisories", "feed0", {"advisory_id": "A1", "package": "liba",
        "ranges": [{"introduced": "1.0.0", "fixed": "2.0.0"}], "severity": 50, "likelihood": 10, "day": 0}, key=None), 422, "validation_failed")
    p.eq("setup advisory", p.post("/advisories", "feed0", {"advisory_id": "A1", "package": "liba",
        "ranges": [{"introduced": "1.0.0", "fixed": "2.0.0"}], "severity": 50, "likelihood": 10, "day": 0}).status, 201)
    p.err("no key exploited", p.post("/advisories/A1/exploited", "feed0", {"day": 0}, key=None), 422, "validation_failed")
    p.err("no key scans", p.post("/deployments/d1/scans", "scan0", {"day": 0, "packages": []}, key=None), 422, "validation_failed")
    p.err("no key changes", p.post("/deployments/d1/changes", "ops0", {"day": 0, "criticality": 2}, key=None), 422, "validation_failed")
    p.err("no key tokens", p.post("/tokens", "ops0", {"role": "feed", "token": "tk111", "day": 0}, key=None), 422, "validation_failed")
    p.err("no key plans", p.post("/plans", "ops0", {"day": 0, "slots": 0}, key=None), 422, "validation_failed")
    # key length 1 and 200 valid
    p.eq("key len 1", p.post("/releases", "feed0", {"package": "k1", "version": "1.0.0", "day": 0}, key="a").status, 201)
    p.eq("key len 200", p.post("/releases", "feed0", {"package": "k2", "version": "1.0.0", "day": 0}, key="b" * 200).status, 201)

    # replay same key + same body
    r1 = p.post("/releases", "feed0", {"package": "libx", "version": "1.0.0", "day": 0}, key="k1")
    p.eq("idem first 201", r1.status, 201)
    r2 = p.post("/releases", "feed0", {"package": "libx", "version": "1.0.0", "day": 0}, key="k1")
    r3 = p.post("/releases", "feed0", {"package": "libx", "version": "1.0.0", "day": 0}, key="k1")
    p.eq("idem replay exact", (r2.status, r2.json), (r1.status, r1.json))
    p.eq("idem replay exact 3", (r3.status, r3.json), (r1.status, r1.json))
    p.err("new key duplicate release", p.post("/releases", "feed0", {"package": "libx", "version": "1.0.0", "day": 0}), 409, "already_released")
    p.err("key reuse different body", p.post("/releases", "feed0", {"package": "libx", "version": "1.0.1", "day": 0}, key="k1"), 409, "idempotency_key_reuse")
    p.err("key reuse different path", p.post("/advisories", "feed0", {"advisory_id": "AX", "package": "liba",
        "ranges": [{"introduced": "1.0.0", "fixed": "2.0.0"}], "severity": 50, "likelihood": 10, "day": 0}, key="k1"), 409, "idempotency_key_reuse")

    # stale refusal stored and replay before stale
    p.eq("raise day5", p.post("/releases", "feed0", {"package": "raise", "version": "1.0.0", "day": 5}).status, 201)
    stale_body = {"package": "s", "version": "1.0.0", "day": 1}
    rs = p.post("/releases", "feed0", stale_body, key="kstale")
    p.err("idem first stale", rs, 409, "stale_time")
    rs2 = p.post("/releases", "feed0", stale_body, key="kstale")
    p.eq("idem replay stale body", (rs2.status, rs2.json), (rs.status, rs.json))
    p.err("idem stale key different body -> reuse", p.post("/releases", "feed0", {"package": "s2", "version": "1.0.1", "day": 1}, key="kstale"), 409, "idempotency_key_reuse")
    # stale refused request did not apply
    p.eq("stale refusal not applied", p.post("/releases", "feed0", {"package": "s", "version": "1.0.0", "day": 5}).status, 201)

    # state-conflict refusal stored
    dup_body = {"package": "libx", "version": "1.0.0", "day": 5}
    rd = p.post("/releases", "feed0", dup_body, key="kdup")
    p.err("idem first dup 409", rd, 409, "already_released")
    rd2 = p.post("/releases", "feed0", dup_body, key="kdup")
    p.eq("idem replay dup body", (rd2.status, rd2.json), (rd.status, rd.json))
    p.err("idem dup key different body", p.post("/releases", "feed0", {"package": "libx", "version": "1.0.2", "day": 5}, key="kdup"), 409, "idempotency_key_reuse")
    # unknown-team 404 refusal stored
    tok_body = {"team_id": "zz", "token": "zzz", "day": 5}
    rt = p.post("/tokens", "ops0", tok_body, key="k404")
    p.err("idem first 404", rt, 404, "not_found")
    rt2 = p.post("/tokens", "ops0", tok_body, key="k404")
    p.eq("idem replay 404 body", (rt2.status, rt2.json), (rt.status, rt.json))
    p.err("idem 404 key different body -> reuse", p.post("/tokens", "ops0", {"team_id": "zz2", "token": "zzz2", "day": 5}, key="k404"), 409, "idempotency_key_reuse")

    # different paths/ids and scopes
    p.eq("scan d1 key", p.post("/deployments/d1/scans", "scan0", {"day": 5, "packages": []}, key="kscan").status, 200)
    p.err("scan other deployment same key reuse", p.post("/deployments/d2/scans", "scan0", {"day": 5, "packages": []}, key="kscan"), 409, "idempotency_key_reuse")
    p.eq("caller feed key", p.post("/releases", "feed0", {"package": "c1", "version": "1.0.0", "day": 5}, key="kcaller").status, 201)
    p.eq("caller scanner same key", p.post("/deployments/d1/scans", "scan0", {"day": 5, "packages": []}, key="kcaller").status, 200)
    p.eq("caller ops same key", p.post("/plans", "ops0", {"day": 6, "slots": 0}, key="kcaller").status, 201)
    p.err("ops same key other path reuse", p.post("/tokens", "ops0", {"role": "feed", "token": "tk222", "day": 6}, key="kcaller"), 409, "idempotency_key_reuse")

    # body validation happens before repeat lookup
    p.err("invalid body with used key -> 422", p.post("/releases", "feed0", {"package": "libx", "version": "1.0.0", "day": 6, "x": 1}, key="kdup"), 422, "validation_failed")
    # key order / whitespace: same JSON body (soft expectation)
    p.eq("order key release", p.post("/releases", "feed0", {"package": "ord", "version": "1.0.0", "day": 6}, key="korder").status, 201)
    rraw = p.req("POST", "/releases", token="feed0", key="korder",
                 raw=b'{"day": 6, "version": "1.0.0", "package": "ord"}')
    p.eq("same body different key order replays (soft)", rraw.status, 201, warn=True)
    # invalid body first with a key then valid body same key (body checked before key; soft)
    p.err("invalid body first", p.post("/releases", "feed0", {"package": "badfirst", "day": 6}, key="kbadfirst"), 422, "validation_failed")
    rvalid = p.post("/releases", "feed0", {"package": "badfirst", "version": "1.0.0", "day": 6}, key="kbadfirst")
    p.eq("invalid body did not reserve key (soft)", rvalid.status, 201, warn=True)
    # auth failure first with key (soft)
    p.err("auth fail first", p.post("/releases", "badtoken", {"package": "authfirst", "version": "1.0.0", "day": 6}, key="kauthfirst"), 401, "unauthenticated")
    rauth = p.post("/releases", "feed0", {"package": "authfirst", "version": "1.0.0", "day": 6}, key="kauthfirst")
    p.eq("auth failure did not reserve key (soft)", rauth.status, 201, warn=True)

    # reset clears idempotency keys
    p.reset()
    p.eq("reset clears keys", p.post("/releases", "feed0", {"package": "libx", "version": "1.0.0", "day": 0}, key="k1").status, 201)


def _tamper_variants(doc, raw):
    out = []
    out.append(("truncated", raw[:max(1, len(raw) // 2)].encode()))
    if isinstance(doc, dict):
        d = json.loads(json.dumps(doc)); d["__extra__"] = 1
        out.append(("extra top", json.dumps(d).encode()))
        d = json.loads(json.dumps(doc))
        if d:
            d.pop(next(iter(d)))
            out.append(("remove key", json.dumps(d).encode()))

        def bump(x):
            if isinstance(x, dict):
                for k in list(x):
                    if isinstance(x[k], bool):
                        x[k] = not x[k]; return True
                    if isinstance(x[k], int):
                        x[k] += 1; return True
                    if isinstance(x[k], str):
                        x[k] = x[k] + "x"; return True
                    if bump(x[k]):
                        return True
            if isinstance(x, list):
                for i in range(len(x)):
                    if isinstance(x[i], bool):
                        x[i] = not x[i]; return True
                    if isinstance(x[i], int):
                        x[i] += 1; return True
                    if isinstance(x[i], str):
                        x[i] = x[i] + "x"; return True
                    if bump(x[i]):
                        return True
            return False
        d = json.loads(json.dumps(doc)); bump(d)
        out.append(("scalar tamper", json.dumps(d).encode()))
    for a, b in [(b"libz", b"libx"), (b"A1", b"A2"), (b"tt1", b"ttX")]:
        if a in raw.encode():
            out.append((f"replace {a.decode()}", raw.encode().replace(a, b, 1)))
    return out


def g_export_import(p):
    p.reset()
    expected = {}
    p.post("/releases", "feed0", {"package": "libz", "version": "1.0.0", "day": 0})
    p.post("/releases", "feed0", {"package": "libz", "version": "1.2.0", "day": 0})
    p.post("/releases", "feed0", {"package": "liba", "version": "1.0.0", "day": 0})
    s1 = p.post("/deployments/d1/scans", "scan0", {"day": 0, "packages": [
        {"package": "libz", "version": "1.0.0"}, {"package": "liba", "version": "1.0.0"}]}, key="scankey")
    p.post("/deployments/d2/scans", "scan0", {"day": 0, "packages": [
        {"package": "libz", "version": "1.0.0"}]})
    a1 = p.post("/advisories", "feed0", {"advisory_id": "A1", "package": "libz",
        "ranges": [{"introduced": "1.0.0", "fixed": "1.2.0"}],
        "severity": 75, "likelihood": 10, "day": 1}, key="advkey")
    e1 = p.post("/advisories/A1/exploited", "feed0", {"day": 2}, key="expkey")
    c1 = p.post("/deployments/d1/changes", "ops0", {"day": 2, "criticality": 5, "windows": [0, 3, 5]}, key="chgkey")
    t1 = p.post("/tokens", "ops0", {"role": "feed", "token": "feed2", "day": 2}, key="tokkey")
    t2 = p.post("/tokens", "ops0", {"team_id": "t1", "token": "tt1b", "day": 2}, key="tokkey2")
    pl = p.post("/plans", "ops0", {"day": 2, "slots": 1}, key="plkey")
    rl = p.post("/releases", "feed2", {"package": "libz", "version": "1.0.0", "day": 0}, key="staleorig")
    # actually staleorig is day0 < 2 -> stale_time
    rl2 = p.post("/releases", "feed2", {"package": "libz", "version": "1.0.0", "day": 2}, key="dupkey")
    records = {"scan": (s1.status, s1.json), "adv": (a1.status, a1.json), "exp": (e1.status, e1.json),
               "chg": (c1.status, c1.json), "tok": (t1.status, t1.json), "tok2": (t2.status, t2.json),
               "plan": (pl.status, pl.json), "stale": (rl.status, rl.json), "dup": (rl2.status, rl2.json)}
    p.eq("setup scan 200", s1.status, 200)
    p.eq("setup stale", rl.status, 409)
    p.eq("setup dup", rl2.status, 409)
    expected["summary"] = p.summary().json
    expected["d1"] = p.get("/deployments/d1", "ops0").json
    expected["d2"] = p.get("/deployments/d2", "ops0").json
    expected["exposures"] = p.get("/exposures", "ops0").json
    expected["adv"] = p.get("/advisories/A1", "ops0").json
    ex = p.export()
    p.eq("export 200", ex.status, 200)
    raw = ex.text
    p.check("export is json object", isinstance(ex.json, dict), ex.text[:120])
    # overwrite state
    p.reset({"teams": [{"team_id": "zz", "token": "zztok"}],
             "deployments": [{"deployment_id": "dd", "team_id": "zz", "criticality": 1, "windows": [0]}],
             "feed_token": "fz", "scanner_token": "sz", "ops_token": "oz"})
    p.eq("state overwritten", p.summary("oz").json.get("day"), 0)
    r = p.import_raw(raw.encode())
    p.eq("import 204", (r.status, r.text), (204, ""))
    for key in ("summary", "d1", "d2", "exposures", "adv"):
        got = {"summary": lambda: p.summary("ops0").json,
               "d1": lambda: p.get("/deployments/d1", "ops0").json,
               "d2": lambda: p.get("/deployments/d2", "ops0").json,
               "exposures": lambda: p.get("/exposures", "ops0").json,
               "adv": lambda: p.get("/advisories/A1", "ops0").json}[key]()
        p.eq(f"import restores {key}", got, expected[key])
    p.err("import old feed 401", p.post("/releases", "feed0", {"package": "p", "version": "1.0.0", "day": 2}), 401, "unauthenticated")
    p.err("import old team 401", p.get("/deployments/d1", "tt1"), 401, "unauthenticated")
    p.eq("import new team works", p.get("/deployments/d1", "tt1b").status, 200)
    p.eq("import t2 token works", p.get("/deployments/d2", "tt2").status, 200)
    p.eq("import new feed works", p.post("/releases", "feed2", {"package": "postimp", "version": "1.0.0", "day": 2}).status, 201)
    p.err("import token taken old feed", p.post("/tokens", "ops0", {"team_id": "t2", "token": "feed0", "day": 2}), 409, "token_taken")
    p.err("import token taken old team", p.post("/tokens", "ops0", {"role": "scanner", "token": "tt1", "day": 2}), 409, "token_taken")
    p.err("import token taken current", p.post("/tokens", "ops0", {"team_id": "t2", "token": "feed2", "day": 2}), 409, "token_taken")
    # idempotency records restored
    p.check("import replay scan", (lambda r_: (r_.status, r_.json))(
        p.post("/deployments/d1/scans", "scan0", {"day": 0, "packages": [
            {"package": "libz", "version": "1.0.0"}, {"package": "liba", "version": "1.0.0"}]}, key="scankey")) == records["scan"],
        "scan replay differs")
    p.check("import replay change", (lambda r_: (r_.status, r_.json))(
        p.post("/deployments/d1/changes", "ops0", {"day": 2, "criticality": 5, "windows": [0, 3, 5]}, key="chgkey")) == records["chg"],
        "change replay differs")
    p.check("import replay stale", (lambda r_: (r_.status, r_.json))(
        p.post("/releases", "feed2", {"package": "libz", "version": "1.0.0", "day": 0}, key="staleorig")) == records["stale"],
        "stale replay differs")
    p.check("import replay dup", (lambda r_: (r_.status, r_.json))(
        p.post("/releases", "feed2", {"package": "libz", "version": "1.0.0", "day": 2}, key="dupkey")) == records["dup"],
        "dup replay differs")
    p.check("import replay plan", (lambda r_: (r_.status, r_.json))(
        p.post("/plans", "ops0", {"day": 2, "slots": 1}, key="plkey")) == records["plan"],
        "plan replay differs")
    p.check("import replay adv", (lambda r_: (r_.status, r_.json))(
        p.post("/advisories", "feed2", {"advisory_id": "A1", "package": "libz",
            "ranges": [{"introduced": "1.0.0", "fixed": "1.2.0"}],
            "severity": 75, "likelihood": 10, "day": 1}, key="advkey")) == records["adv"], "adv replay differs")
    p.err("import plan day again", p.post("/plans", "ops0", {"day": 2, "slots": 2}), 409, "already_planned")
    p.eq("import summary after replays", p.summary().json, expected["summary"])
    # new operations continue and export/import again
    p.eq("new day3 release", p.post("/releases", "feed2", {"package": "next", "version": "1.0.0", "day": 3}).status, 201)
    ex2 = p.export()
    p.eq("second export 200", ex2.status, 200)
    saved2 = {"summary": p.summary().json, "d1": p.get("/deployments/d1", "ops0").json}
    r = p.import_raw(ex2.text.encode())
    p.eq("reimport same doc 204", r.status, 204)
    p.eq("reimport summary same", p.summary().json, saved2["summary"])
    p.eq("reimport d1 same", p.get("/deployments/d1", "ops0").json, saved2["d1"])
    # invalid imports leave state unchanged
    before = p.summary().json
    before_d1 = p.get("/deployments/d1", "ops0").json
    for name, raw_bad in [("malformed", b"{"), ("array", b"[]"), ("empty obj", b"{}"),
                          ("null", b"null"), ("number", b"123"), ("string", b'"x"'),
                          ("random", b'{"foo":1}'),
                          ("handcrafted reset doc", json.dumps({
                              "teams": [], "deployments": [], "feed_token": "f",
                              "scanner_token": "s", "ops_token": "o"}).encode())]:
        p.err(f"invalid import {name}", p.import_raw(raw_bad), 422, "validation_failed")
    for name, raw_bad in _tamper_variants(json.loads(raw), raw):
        p.err(f"tampered import {name}", p.import_raw(raw_bad), 422, "validation_failed")
    p.eq("invalid import state summary", p.summary().json, before)
    p.eq("invalid import state deployment", p.get("/deployments/d1", "ops0").json, before_d1)
    p.eq("invalid import state still works", p.post("/releases", "feed2", {"package": "next2", "version": "1.0.0", "day": 3}).status, 201)
