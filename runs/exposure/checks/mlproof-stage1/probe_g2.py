"""MLProof probes: tokens, deployments/scans/changes."""
from __future__ import annotations


def g_tokens(p):
    p.reset()
    r = p.post("/tokens", "ops0", {"role": "feed", "token": "feed1", "day": 1})
    p.eq("token feed 200", r.status, 200)
    p.check("token feed not echoed", "feed1" not in r.text, r.text)
    p.err("old feed 401", p.post("/releases", "feed0", {"package": "a", "version": "1.0.0", "day": 1}), 401, "unauthenticated")
    p.eq("new feed works", p.post("/releases", "feed1", {"package": "a", "version": "1.0.0", "day": 1}).status, 201)
    r = p.post("/tokens", "ops0", {"role": "scanner", "token": "scan1", "day": 1})
    p.eq("token scanner 200", r.status, 200)
    p.check("token scanner not echoed", "scan1" not in r.text, r.text)
    p.err("old scanner 401", p.post("/deployments/d1/scans", "scan0", {"day": 1, "packages": []}), 401, "unauthenticated")
    p.eq("new scanner works", p.post("/deployments/d1/scans", "scan1", {"day": 1, "packages": []}).status, 200)
    r = p.post("/tokens", "ops0", {"team_id": "t1", "token": "tt1new", "day": 1})
    p.eq("token team 200", r.status, 200)
    p.check("token team not echoed", "tt1new" not in r.text, r.text)
    p.named_eq("token team response", r.json, {"token": {"team_id": "t1", "day": 1}})
    p.err("old team 401", p.get("/deployments/d1", "tt1"), 401, "unauthenticated")
    p.eq("new team works", p.get("/deployments/d1", "tt1new").status, 200)
    bads = [
        ("both role team", {"role": "feed", "team_id": "t1", "token": "z1", "day": 1}),
        ("neither", {"token": "z2", "day": 1}),
        ("role team", {"role": "team", "token": "z3", "day": 1}),
        ("role ops", {"role": "ops", "token": "z4", "day": 1}),
        ("role empty", {"role": "", "token": "z5", "day": 1}),
        ("role int", {"role": 5, "token": "z6", "day": 1}),
        ("team bad format", {"team_id": "bad id", "token": "z7", "day": 1}),
        ("missing token", {"role": "feed", "day": 1}),
        ("empty token", {"role": "feed", "token": "", "day": 1}),
        ("token int", {"role": "feed", "token": 5, "day": 1}),
        ("missing day", {"role": "feed", "token": "z8"}),
        ("day neg", {"role": "feed", "token": "z9", "day": -1}),
        ("day float", {"role": "feed", "token": "z10", "day": 1.0}),
        ("day bool", {"role": "feed", "token": "z11", "day": True}),
        ("extra", {"role": "feed", "token": "z12", "day": 1, "x": 1}),
    ]
    for name, body in bads:
        p.err(f"token invalid {name}", p.post("/tokens", "ops0", body), 422, "validation_failed")
    p.err("token unknown team 404", p.post("/tokens", "ops0", {"team_id": "zz", "token": "z13", "day": 1}), 404, "not_found")
    p.err("token body before unknown team", p.post("/tokens", "ops0", {"team_id": "zz", "token": "z14", "day": 1, "x": 1}), 422, "validation_failed")
    p.post("/releases", "feed1", {"package": "later3", "version": "1.0.0", "day": 2})
    p.err("token stale", p.post("/tokens", "ops0", {"role": "feed", "token": "feedstale", "day": 1}), 409, "stale_time")
    p.eq("token stale did not rotate", p.post("/releases", "feed1", {"package": "b", "version": "1.0.0", "day": 2}).status, 201)
    p.err("token taken current ops", p.post("/tokens", "ops0", {"team_id": "t1", "token": "ops0", "day": 2}), 409, "token_taken")
    p.err("token taken old feed", p.post("/tokens", "ops0", {"team_id": "t1", "token": "feed0", "day": 2}), 409, "token_taken")
    p.err("token taken current team", p.post("/tokens", "ops0", {"role": "feed", "token": "tt2", "day": 2}), 409, "token_taken")
    p.err("token taken old team", p.post("/tokens", "ops0", {"role": "scanner", "token": "tt1", "day": 2}), 409, "token_taken")
    body = {"package": "rotpkg", "version": "1.0.0", "day": 2}
    r1 = p.post("/releases", "feed1", body, key="rotkey")
    p.eq("rot feed release", r1.status, 201)
    p.eq("rot feed new token", p.post("/tokens", "ops0", {"role": "feed", "token": "feed2", "day": 2}).status, 200)
    r2 = p.post("/releases", "feed2", body, key="rotkey")
    p.eq("key survives feed rotation", (r2.status, r2.json), (r1.status, r1.json))
    p.err("rotated-out feed 401", p.post("/releases", "feed1", {"package": "q1", "version": "1.0.0", "day": 2}), 401, "unauthenticated")
    sbody = {"day": 2, "packages": []}
    s1 = p.post("/deployments/d1/scans", "scan1", sbody, key="scanrot")
    p.eq("scan before rot", s1.status, 200)
    p.eq("rotate scanner", p.post("/tokens", "ops0", {"role": "scanner", "token": "scan2", "day": 2}).status, 200)
    s2 = p.post("/deployments/d1/scans", "scan2", sbody, key="scanrot")
    p.eq("key survives scanner rotation", (s2.status, s2.json), (s1.status, s1.json))
    p.eq("same key feed", p.post("/releases", "feed2", {"package": "scopea", "version": "1.0.0", "day": 2}, key="sharedkey").status, 201)
    p.eq("same key scanner", p.post("/deployments/d1/scans", "scan2", {"day": 2, "packages": []}, key="sharedkey").status, 200)
    p.eq("same key ops plan", p.post("/plans", "ops0", {"day": 2, "slots": 0}, key="sharedkey").status, 201)
    p.eq("ops key other path reuse", p.post("/tokens", "ops0", {"role": "feed", "token": "zzz9", "day": 2}, key="sharedkey").status, 409)


def g_deployments(p):
    p.reset()
    for pkg, ver in [("libz", "1.0.0"), ("libz", "1.1.0"), ("libz", "1.2.0"),
                     ("liba", "1.0.0"), ("libb", "1.0.0")]:
        p.post("/releases", "feed0", {"package": pkg, "version": ver, "day": 0})
    r = p.get("/deployments/d1", "tt1")
    p.eq("dep initial status", r.status, 200)
    p.named_eq("dep initial shape", r.json.get("deployment") if r.json else None,
               {"deployment_id": "d1", "team_id": "t1", "criticality": 3,
                "windows": [0, 3], "packages": [], "last_scan_day": None})
    p.err("scan unknown path before body", p.post("/deployments/nope/scans", "scan0", {}), 404, "not_found")
    p.err("scan wrong role", p.post("/deployments/d1/scans", "feed0", {"day": 0, "packages": []}), 403, "forbidden")
    bads = [
        ("missing day", {"packages": []}),
        ("missing packages", {"day": 0}),
        ("extra top", {"day": 0, "packages": [], "x": 1}),
        ("packages str", {"day": 0, "packages": "x"}),
        ("item extra", {"day": 0, "packages": [{"package": "liba", "version": "1.0.0", "x": 1}]}),
        ("item missing ver", {"day": 0, "packages": [{"package": "liba"}]}),
        ("item bad pkg", {"day": 0, "packages": [{"package": "A", "version": "1.0.0"}]}),
        ("item bad ver", {"day": 0, "packages": [{"package": "liba", "version": "1.0"}]}),
        ("dup same", {"day": 0, "packages": [{"package": "liba", "version": "1.0.0"}, {"package": "liba", "version": "1.0.0"}]}),
        ("dup diff", {"day": 0, "packages": [{"package": "liba", "version": "1.0.0"}, {"package": "liba", "version": "1.1.0"}]}),
    ]
    for name, body in bads:
        p.err(f"scan invalid {name}", p.post("/deployments/d1/scans", "scan0", body), 422, "validation_failed")
    p.err("scan missing key", p.post("/deployments/d1/scans", "scan0", {"day": 0, "packages": []}, key=None), 422, "validation_failed")
    p.err("scan unknown pkg", p.post("/deployments/d1/scans", "scan0", {"day": 0, "packages": [{"package": "nope", "version": "1.0.0"}]}), 409, "unknown_release")
    p.err("scan unknown ver", p.post("/deployments/d1/scans", "scan0", {"day": 0, "packages": [{"package": "liba", "version": "9.9.9"}]}), 409, "unknown_release")
    dep = p.get("/deployments/d1", "tt1")
    p.eq("failed scan unchanged", dep.json["deployment"]["last_scan_day"] if dep.json else None, None)
    r = p.post("/deployments/d1/scans", "scan0", {"day": 0, "packages": [{"package": "libb", "version": "1.0.0"}, {"package": "liba", "version": "1.0.0"}]})
    p.eq("scan ok", r.status, 200)
    names = [x["package"] for x in r.json.get("deployment", {}).get("packages", [])] if r.json else []
    p.eq("scan sorted packages", names, ["liba", "libb"])
    p.eq("scan last_scan_day", r.json.get("deployment", {}).get("last_scan_day") if r.json else None, 0)
    p.eq("scan day5", p.post("/deployments/d1/scans", "scan0", {"day": 5, "packages": [{"package": "libz", "version": "1.0.0"}]}).status, 200)
    p.err("scan stale before unknown release", p.post("/deployments/d1/scans", "scan0", {"day": 4, "packages": [{"package": "nope", "version": "1.0.0"}]}), 409, "stale_time")
    r = p.post("/deployments/d1/scans", "scan0", {"day": 5, "packages": []})
    p.eq("scan empty clears", (r.status, r.json.get("deployment", {}).get("packages") if r.json else None), (200, []))
    p.err("change unknown path", p.post("/deployments/nope/changes", "ops0", {}), 404, "not_found")
    p.err("change wrong role", p.post("/deployments/d1/changes", "feed0", {"day": 5, "criticality": 2}), 403, "forbidden")
    p.err("change missing fields", p.post("/deployments/d1/changes", "ops0", {"day": 5}), 422, "validation_failed")
    p.err("change missing day", p.post("/deployments/d1/changes", "ops0", {"criticality": 2}), 422, "validation_failed")
    p.err("change extra", p.post("/deployments/d1/changes", "ops0", {"day": 5, "criticality": 2, "x": 1}), 422, "validation_failed")
    for name, body in [
        ("crit 0", {"day": 5, "criticality": 0}), ("crit 6", {"day": 5, "criticality": 6}),
        ("crit float", {"day": 5, "criticality": 2.0}), ("crit bool", {"day": 5, "criticality": True}),
        ("crit str", {"day": 5, "criticality": "2"}),
        ("win empty", {"day": 5, "windows": []}), ("win dup", {"day": 5, "windows": [1, 1]}),
        ("win 7", {"day": 5, "windows": [7]}), ("win -1", {"day": 5, "windows": [-1]}),
        ("win float", {"day": 5, "windows": [1.0]}), ("win bool", {"day": 5, "windows": [True]}),
        ("win str", {"day": 5, "windows": "1"}),
    ]:
        p.err(f"change invalid {name}", p.post("/deployments/d1/changes", "ops0", body), 422, "validation_failed")
    p.err("change missing key", p.post("/deployments/d1/changes", "ops0", {"day": 5, "criticality": 2}, key=None), 422, "validation_failed")
    r = p.post("/deployments/d1/changes", "ops0", {"day": 5, "criticality": 5, "windows": [1, 4]})
    p.eq("change both ok", (r.status, r.json.get("deployment", {}).get("criticality") if r.json else None,
                            r.json.get("deployment", {}).get("windows") if r.json else None), (200, 5, [1, 4]))
    r = p.post("/deployments/d1/changes", "ops0", {"day": 5, "windows": [2]})
    p.eq("change windows only", (r.status, r.json.get("deployment", {}).get("criticality") if r.json else None,
                                 r.json.get("deployment", {}).get("windows") if r.json else None), (200, 5, [2]))
    r = p.post("/deployments/d1/changes", "ops0", {"day": 5, "criticality": 4})
    p.eq("change crit only", (r.status, r.json.get("deployment", {}).get("criticality") if r.json else None,
                              r.json.get("deployment", {}).get("windows") if r.json else None), (200, 4, [2]))
    p.eq("scan raises day6", p.post("/deployments/d1/scans", "scan0", {"day": 6, "packages": []}).status, 200)
    p.err("change stale", p.post("/deployments/d1/changes", "ops0", {"day": 5, "criticality": 1}), 409, "stale_time")
    dep = p.get("/deployments/d1", "tt1")
    p.eq("stale change unchanged", dep.json["deployment"]["criticality"] if dep.json else None, 4)
    r1 = p.post("/deployments/d1/changes", "ops0", {"day": 6, "criticality": 3}, key="chgkey")
    p.eq("change replay first", r1.status, 200)
    p.post("/deployments/d1/changes", "ops0", {"day": 6, "criticality": 1})
    r2 = p.post("/deployments/d1/changes", "ops0", {"day": 6, "criticality": 3}, key="chgkey")
    p.eq("change replay exact", (r2.status, r2.json), (r1.status, r1.json))
    dep = p.get("/deployments/d1", "ops0")
    p.eq("change replay no mutation", dep.json["deployment"]["criticality"] if dep.json else None, 1)
    p.err("team other dep", p.get("/deployments/d1", "tt2"), 404, "not_found")
