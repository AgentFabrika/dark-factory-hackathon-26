"""MLProof probes: exposures, summary/risk, pagination."""
from __future__ import annotations


def g_exposures(p):
    p.reset({"teams": [{"team_id": "t1", "token": "tt1"}, {"team_id": "t2", "token": "tt2"}],
             "deployments": [
                 {"deployment_id": "d1", "team_id": "t1", "criticality": 3, "windows": [0, 3]},
                 {"deployment_id": "d2", "team_id": "t2", "criticality": 2, "windows": [1, 4]},
                 {"deployment_id": "d3", "team_id": "t1", "criticality": 5, "windows": [2]}],
             "feed_token": "feed0", "scanner_token": "scan0", "ops_token": "ops0"})
    for pkg, ver in [("libz", "1.0.0"), ("libz", "1.1.0"), ("libz", "1.2.0"),
                     ("liby", "1.9.0"), ("liby", "2.0.0"), ("libq", "0.0.0")]:
        p.post("/releases", "feed0", {"package": pkg, "version": ver, "day": 0})
    for dep, pkgs in [("d1", [("libz", "1.0.0"), ("libq", "0.0.0")]),
                      ("d2", [("libz", "1.0.0")]), ("d3", [("libz", "1.0.0")])]:
        p.post(f"/deployments/{dep}/scans", "scan0",
               {"day": 0, "packages": [{"package": a, "version": b} for a, b in pkgs]})
    p.named_eq("no exposures yet", p.get("/exposures", "ops0").json, {"exposures": [], "has_more": False})
    p.named_eq("no exposures summary", p.summary().json,
               {"day": 0, "open_exposures": 0, "overdue": 0, "exploited_open": 0, "risk": 0})
    r = p.post("/advisories", "feed0", {
        "advisory_id": "A1", "package": "libz",
        "ranges": [{"introduced": "1.0.0", "fixed": "1.2.0"}],
        "severity": 75, "likelihood": 100, "day": 1})
    p.eq("advisory opens", r.status, 201)
    ex = p.get("/exposures", "ops0")
    rows = ex.json.get("exposures", []) if ex.json else []
    want = [
        {"deployment_id": "d1", "advisory_id": "A1", "package": "libz", "version": "1.0.0",
         "opened_day": 1, "fix_by": 31, "exploited": False, "overdue": False},
        {"deployment_id": "d2", "advisory_id": "A1", "package": "libz", "version": "1.0.0",
         "opened_day": 1, "fix_by": 31, "exploited": False, "overdue": False},
        {"deployment_id": "d3", "advisory_id": "A1", "package": "libz", "version": "1.0.0",
         "opened_day": 1, "fix_by": 31, "exploited": False, "overdue": False},
    ]
    p.eq("advisory publication opens rows",
         [{k: r_.get(k) for k in want[0]} for r_ in rows], want)
    p.eq("team t1 exposures", [r_["deployment_id"] for r_ in p.get("/exposures", "tt1").json.get("exposures", [])], ["d1", "d3"])
    p.eq("team t2 exposures", [r_["deployment_id"] for r_ in p.get("/exposures", "tt2").json.get("exposures", [])], ["d2"])
    p.named_eq("summary day1", p.summary().json,
               {"day": 1, "open_exposures": 3, "overdue": 0, "exploited_open": 0, "risk": 750})
    p.post("/deployments/d1/scans", "scan0", {"day": 2, "packages": [
        {"package": "libz", "version": "1.1.0"}, {"package": "libq", "version": "0.0.0"}]})
    rows = p.get("/exposures", "ops0", params={"deployment_id": "d1"}).json.get("exposures", [])
    p.eq("in-range change kept opened_day", [(r_["opened_day"], r_["fix_by"], r_["version"]) for r_ in rows], [(1, 31, "1.1.0")])
    p.post("/deployments/d1/scans", "scan0", {"day": 3, "packages": [
        {"package": "libz", "version": "1.2.0"}, {"package": "libq", "version": "0.0.0"}]})
    p.eq("out-range closes", [r_["deployment_id"] for r_ in p.get("/exposures", "ops0").json.get("exposures", [])], ["d2", "d3"])
    p.named_eq("summary after close", p.summary().json,
               {"day": 3, "open_exposures": 2, "overdue": 0, "exploited_open": 0, "risk": 525})
    p.post("/deployments/d1/scans", "scan0", {"day": 4, "packages": [
        {"package": "libz", "version": "1.0.0"}, {"package": "libq", "version": "0.0.0"}]})
    rows = p.get("/exposures", "ops0", params={"deployment_id": "d1"}).json.get("exposures", [])
    p.eq("reopen new opened_day", [(r_["opened_day"], r_["fix_by"]) for r_ in rows], [(4, 34)])
    p.named_eq("summary reopen", p.summary().json,
               {"day": 4, "open_exposures": 3, "overdue": 0, "exploited_open": 0, "risk": 750})
    p.post("/deployments/d2/scans", "scan0", {"day": 5, "packages": [{"package": "liby", "version": "1.9.0"}]})
    p.post("/advisories", "feed0", {"advisory_id": "A2", "package": "liby",
                                    "ranges": [{"introduced": None, "fixed": "2.0.0"}],
                                    "severity": 89, "likelihood": 50, "day": 5})
    rows = p.get("/exposures", "ops0", params={"deployment_id": "d2"}).json.get("exposures", [])
    p.eq("d2 exposures", sorted([(r_["advisory_id"], r_["opened_day"], r_["fix_by"], r_["version"]) for r_ in rows]),
         [("A2", 5, 35, "1.9.0")])
    r = p.post("/advisories/A1/exploited", "feed0", {"day": 6})
    p.eq("exploit flag", r.status, 200)
    rows = p.get("/exposures", "ops0").json.get("exposures", [])
    p.eq("exploited flags", [(r_["deployment_id"], r_["advisory_id"], r_["exploited"]) for r_ in rows],
         [("d1", "A1", True), ("d2", "A2", False), ("d3", "A1", True)])
    p.named_eq("summary exploited", p.summary().json,
               {"day": 6, "open_exposures": 3, "overdue": 0, "exploited_open": 2, "risk": 6178})

    # overdue boundary and fix_by stability under a criticality change
    p.reset({"teams": [{"team_id": "t1", "token": "tt1"}],
             "deployments": [{"deployment_id": "d1", "team_id": "t1", "criticality": 3, "windows": [0, 3]}],
             "feed_token": "feed0", "scanner_token": "scan0", "ops_token": "ops0"})
    p.post("/releases", "feed0", {"package": "libz", "version": "1.0.0", "day": 0})
    p.post("/deployments/d1/scans", "scan0", {"day": 0, "packages": [{"package": "libz", "version": "1.0.0"}]})
    p.post("/advisories", "feed0", {"advisory_id": "A", "package": "libz",
                                    "ranges": [{"introduced": "1.0.0", "fixed": "2.0.0"}],
                                    "severity": 90, "likelihood": 10, "day": 5})
    row = p.get("/exposures", "ops0").json.get("exposures", [])[0]
    p.eq("sev90 fix_by +7", (row["opened_day"], row["fix_by"]), (5, 12))
    p.post("/deployments/d1/changes", "ops0", {"day": 7, "criticality": 5})
    row = p.get("/exposures", "ops0").json.get("exposures", [])[0]
    p.eq("change keeps fix_by", (row["fix_by"], row["overdue"]), (12, False))
    p.named_eq("summary day7 risk", p.summary().json,
               {"day": 7, "open_exposures": 1, "overdue": 0, "exploited_open": 0, "risk": 450})
    p.post("/releases", "feed0", {"package": "fill", "version": "1.0.0", "day": 12})
    p.named_eq("day12 not overdue", p.summary().json,
               {"day": 12, "open_exposures": 1, "overdue": 0, "exploited_open": 0, "risk": 450})
    p.post("/releases", "feed0", {"package": "fill", "version": "1.0.1", "day": 13})
    p.named_eq("day13 overdue", p.summary().json,
               {"day": 13, "open_exposures": 1, "overdue": 1, "exploited_open": 0, "risk": 2250})
    p.eq("exposure overdue true", p.get("/exposures", "ops0").json.get("exposures", [])[0].get("overdue"), True)

    # severity thresholds
    for sev, delta in [(90, 7), (89, 30), (70, 30), (69, 90), (40, 90), (39, 180), (0, 180)]:
        p.reset({"teams": [{"team_id": "t1", "token": "tt1"}],
                 "deployments": [{"deployment_id": "d1", "team_id": "t1", "criticality": 3, "windows": [0]}],
                 "feed_token": "feed0", "scanner_token": "scan0", "ops_token": "ops0"})
        p.post("/releases", "feed0", {"package": "libz", "version": "1.0.0", "day": 0})
        p.post("/deployments/d1/scans", "scan0", {"day": 0, "packages": [{"package": "libz", "version": "1.0.0"}]})
        p.post("/advisories", "feed0", {"advisory_id": "A", "package": "libz",
                                        "ranges": [{"introduced": "1.0.0", "fixed": "2.0.0"}],
                                        "severity": sev, "likelihood": 0, "day": 4})
        rows = p.get("/exposures", "ops0").json.get("exposures", [])
        p.eq(f"fix_by sev {sev}", [(r_["opened_day"], r_["fix_by"]) for r_ in rows], [(4, 4 + delta)])

    # multi-range and exploited-before-open
    p.reset({"teams": [{"team_id": "t1", "token": "tt1"}],
             "deployments": [{"deployment_id": "d1", "team_id": "t1", "criticality": 2, "windows": [0]}],
             "feed_token": "feed0", "scanner_token": "scan0", "ops_token": "ops0"})
    for ver in ["1.0.0", "1.1.0", "1.3.0", "2.2.0", "2.5.0"]:
        p.post("/releases", "feed0", {"package": "libm", "version": ver, "day": 0})
    p.post("/advisories", "feed0", {"advisory_id": "M", "package": "libm",
                                    "ranges": [{"introduced": "1.0.0", "fixed": "1.2.0"},
                                               {"introduced": "2.0.0", "fixed": "2.5.0"}],
                                    "severity": 50, "likelihood": 0, "day": 0})
    for i, (ver, exposed) in enumerate([("1.1.0", True), ("1.3.0", False), ("2.2.0", True), ("2.5.0", False)]):
        p.post("/deployments/d1/scans", "scan0", {"day": i, "packages": [{"package": "libm", "version": ver}]})
        rows = p.get("/exposures", "ops0").json.get("exposures", [])
        p.eq(f"multi-range {ver} exposed={exposed}", len(rows), 1 if exposed else 0)
    p.post("/advisories/M/exploited", "feed0", {"day": 4})
    p.post("/deployments/d1/scans", "scan0", {"day": 5, "packages": [{"package": "libm", "version": "1.0.0"}]})
    rows = p.get("/exposures", "ops0").json.get("exposures", [])
    p.eq("exploited before open flag", [(r_["opened_day"], r_["exploited"], r_["fix_by"]) for r_ in rows],
         [(5, True, 95)])
    p.eq("exploited-before-open risk", p.summary().json.get("risk"), 2 * 50 * 10)


def g_pagination(p):
    teams = [{"team_id": f"t{i}", "token": f"tt{i}"} for i in range(1, 7)]
    deployments = [{"deployment_id": f"d{i:02}", "team_id": f"t{i}", "criticality": 1, "windows": [0]} for i in range(1, 7)]
    p.reset({"teams": teams, "deployments": deployments,
             "feed_token": "feed0", "scanner_token": "scan0", "ops_token": "ops0"})
    p.post("/releases", "feed0", {"package": "libz", "version": "1.0.0", "day": 0})
    for i in range(1, 7):
        p.post(f"/deployments/d{i:02}/scans", "scan0", {"day": 0, "packages": [{"package": "libz", "version": "1.0.0"}]})
    for n in range(1, 5):
        p.post("/advisories", "feed0", {"advisory_id": f"A{n}", "package": "libz",
                                        "ranges": [{"introduced": "1.0.0", "fixed": None}],
                                        "severity": 10 * n, "likelihood": 0, "day": 1})
    allr = p.get("/exposures", "ops0")
    all_rows = allr.json.get("exposures", []) if allr.json else []
    p.eq("pagination total 24", len(all_rows), 24)
    p.eq("pagination sorted", [(r["deployment_id"], r["advisory_id"]) for r in all_rows],
         sorted((r["deployment_id"], r["advisory_id"]) for r in all_rows))
    p.eq("pagination no more", allr.json.get("has_more") if allr.json else None, False)
    got, after = [], None
    while True:
        params = {"limit": 5}
        if after:
            params["after"] = after
        r = p.get("/exposures", "ops0", params=params)
        body = r.json if r.json else {}
        page = body.get("exposures", [])
        got += page
        if not body.get("has_more"):
            break
        after = f"{page[-1]['deployment_id']}/{page[-1]['advisory_id']}"
    p.eq("pagination walk", len(got), 24)
    p.eq("pagination walk unique", len({(r['deployment_id'], r['advisory_id']) for r in got}), 24)
    r = p.get("/exposures", "ops0", params={"limit": 1, "after": "d02/A1"})
    p.eq("after continues", [(x["deployment_id"], x["advisory_id"]) for x in r.json.get("exposures", [])] if r.json else None,
         [("d02", "A2")])
    p.eq("after d02/A1 has_more", r.json.get("has_more") if r.json else None, True)
    r = p.get("/exposures", "ops0", params={"after": "zzz/zzz"})
    p.eq("after past end", (r.json.get("exposures"), r.json.get("has_more")) if r.json else None, ([], False))
    r = p.get("/exposures", "ops0", params={"after": "d00/A0"})
    p.eq("after before start returns all", len(r.json.get("exposures", [])) if r.json else 0, 24)
    for bad in [0, 501, -1, "abc", "", "1.0"]:
        p.err(f"limit invalid {bad!r}", p.get("/exposures", "ops0", params={"limit": bad}), 422, "validation_failed")
    for bad in ["noslash", "a/b/c", "/", "a/", "/b", "bad!id/A1", "a/b c"]:
        p.err(f"after invalid {bad!r}", p.get("/exposures", "ops0", params={"after": bad}), 422, "validation_failed")
    r = p.get("/exposures", "ops0", params={"deployment_id": "d03"})
    p.eq("filter one deployment", len(r.json.get("exposures", [])) if r.json else 0, 4)
    p.eq("filter has_more false", r.json.get("has_more") if r.json else None, False)
    p.eq("team filter own", len(p.get("/exposures", "tt3", params={"deployment_id": "d03"}).json.get("exposures", [])), 4)
    p.err("team filter foreign", p.get("/exposures", "tt2", params={"deployment_id": "d03"}), 404, "not_found")
    p.err("filter unknown", p.get("/exposures", "ops0", params={"deployment_id": "zz"}), 404, "not_found")
    p.err("bad limit before unknown filter", p.get("/exposures", "ops0", params={"deployment_id": "zz", "limit": 0}), 422, "validation_failed")
    team_rows = p.get("/exposures", "tt2").json.get("exposures", [])
    p.eq("team sees own only", {r["deployment_id"] for r in team_rows}, {"d02"})
