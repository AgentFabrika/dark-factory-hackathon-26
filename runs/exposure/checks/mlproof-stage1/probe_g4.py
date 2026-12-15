"""MLProof probes: plans (rules 3/4, windows, idempotency, version/ranges)."""
from __future__ import annotations

from probe_lib import inside, pv


def g_plans(p):
    p.reset({"teams": [{"team_id": "t1", "token": "tt1"}, {"team_id": "t2", "token": "tt2"}],
             "deployments": [
                 {"deployment_id": "d1", "team_id": "t1", "criticality": 3, "windows": [0]},
                 {"deployment_id": "d2", "team_id": "t2", "criticality": 2, "windows": [0]},
                 {"deployment_id": "d3", "team_id": "t1", "criticality": 5, "windows": [1]}],
             "feed_token": "feed0", "scanner_token": "scan0", "ops_token": "ops0"})
    releases = [("libz", "1.0.0"), ("libz", "1.1.0"), ("libz", "1.2.0"), ("libz", "2.0.0"),
                ("liba", "1.0.0"), ("liba", "2.0.0"), ("libv", "1.9.0"), ("libv", "1.10.0"),
                ("libc", "1.0.0")]
    for pkg, ver in releases:
        p.post("/releases", "feed0", {"package": pkg, "version": ver, "day": 0})
    p.post("/deployments/d1/scans", "scan0", {"day": 0, "packages": [
        {"package": "libz", "version": "1.0.0"}, {"package": "liba", "version": "1.0.0"},
        {"package": "libv", "version": "1.9.0"}, {"package": "libc", "version": "1.0.0"}]})
    p.post("/deployments/d2/scans", "scan0", {"day": 0, "packages": [{"package": "libz", "version": "1.0.0"}]})
    p.post("/deployments/d3/scans", "scan0", {"day": 0, "packages": [
        {"package": "libz", "version": "1.0.0"}, {"package": "liba", "version": "1.0.0"},
        {"package": "libc", "version": "1.0.0"}]})
    advs = {
        "A1": {"package": "libz", "ranges": [{"introduced": "1.0.0", "fixed": "1.2.0"}], "severity": 75},
        "A2": {"package": "liba", "ranges": [{"introduced": "1.0.0", "fixed": "2.0.0"}], "severity": 50},
        "A3": {"package": "libv", "ranges": [{"introduced": "1.9.0", "fixed": "1.10.0"}], "severity": 80},
        "A4": {"package": "libc", "ranges": [{"introduced": "1.0.0", "fixed": "2.0.0"}], "severity": 60},
    }
    for aid, a in advs.items():
        p.post("/advisories", "feed0", {"advisory_id": aid, "package": a["package"],
                                        "ranges": a["ranges"], "severity": a["severity"],
                                        "likelihood": 0, "day": 0})
    relset = {}
    for pkg, ver in releases:
        relset.setdefault(pkg, []).append(ver)

    def validate_plan(day, slots, resp, label, deps=("d1", "d2", "d3")):
        if resp.status != 201 or not isinstance(resp.json, dict) or not isinstance(resp.json.get("plan"), dict):
            p.check(f"{label}: plan 201 shape", False, f"status={resp.status} {resp.text[:200]}")
            return None
        plan = resp.json["plan"]
        ok = plan.get("day") == day and plan.get("slots") == slots and isinstance(plan.get("upgrades"), list)
        p.check(f"{label}: plan echoes day/slots", ok, resp.text[:300])
        ups = plan.get("upgrades") if isinstance(plan.get("upgrades"), list) else []
        p.check(f"{label}: <= slots", len(ups) <= slots, f"{len(ups)} > {slots}")
        dep_rows = {}
        for did in deps:
            rr = p.get(f"/deployments/{did}", "ops0")
            dep_rows[did] = rr.json["deployment"] if rr.status == 200 and rr.json else None
        ex_rows = p.get("/exposures", "ops0", params={"limit": 500}).json.get("exposures", [])
        pairs = set()
        all_allowed = True
        for u in ups:
            if not isinstance(u, dict) or not all(k in u for k in ("deployment_id", "package", "version")):
                p.check(f"{label}: upgrade shape", False, repr(u))
                all_allowed = False
                continue
            did, pkg, ver = u["deployment_id"], u["package"], u["version"]
            row = dep_rows.get(did)
            if row is None or not (day % 7 in row["windows"]):
                p.check(f"{label}: upgrade windowed", False, repr(u))
                all_allowed = False
            running = {x["package"]: x["version"] for x in (row["packages"] if row else [])}
            if pkg not in running:
                p.check(f"{label}: upgrade running package", False, repr(u))
                all_allowed = False
            elif ver not in relset.get(pkg, []) or pv(ver) is None or pv(running[pkg]) is None or not (pv(ver) > pv(running[pkg])):
                p.check(f"{label}: upgrade newer released", False, f"{u} running={running.get(pkg)}")
                all_allowed = False
            if (did, pkg) in pairs:
                p.check(f"{label}: upgrade unique pair", False, repr(u))
                all_allowed = False
            pairs.add((did, pkg))
        p.check(f"{label}: upgrades rule 3", all_allowed, repr(ups))
        if len(ups) < slots:
            for e in ex_rows:
                did, pkg, ver = e["deployment_id"], e["package"], e["version"]
                if (did, pkg) in pairs:
                    continue
                row = dep_rows.get(did)
                if row is None or not (day % 7 in row["windows"]):
                    continue
                adv = advs[e["advisory_id"]]
                closers = [v for v in relset.get(pkg, []) if pv(v) > pv(ver) and not inside(v, adv["ranges"])]
                if closers:
                    p.check(f"{label}: rule 4 maximality", False,
                            f"slots {len(ups)}/{slots}; {did} {pkg} {e['advisory_id']} closable by {closers}")
        return plan

    # validation and idempotency key
    p.err("plan wrong role", p.post("/plans", "feed0", {"day": 1, "slots": 0}), 403, "forbidden")
    p.err("plan missing key", p.post("/plans", "ops0", {"day": 1, "slots": 0}, key=None), 422, "validation_failed")
    for name, body in [
        ("slots -1", {"day": 1, "slots": -1}), ("slots 1001", {"day": 1, "slots": 1001}),
        ("slots float", {"day": 1, "slots": 1.0}), ("slots bool", {"day": 1, "slots": True}),
        ("slots str", {"day": 1, "slots": "1"}), ("missing slots", {"day": 1}),
        ("day -1", {"day": -1, "slots": 0}), ("day float", {"day": 1.0, "slots": 0}),
        ("day bool", {"day": True, "slots": 0}), ("missing day", {"slots": 0}),
        ("extra", {"day": 1, "slots": 0, "x": 1}),
    ]:
        p.err(f"plan invalid {name}", p.post("/plans", "ops0", body), 422, "validation_failed")

    r = p.post("/plans", "ops0", {"day": 7, "slots": 1}, key="plan7")
    r7 = r
    plan7 = validate_plan(7, 1, r, "day7 slots1")
    dep = p.get("/deployments/d1", "ops0").json["deployment"]
    p.eq("plan no deployment mutation", next(x["version"] for x in dep["packages"] if x["package"] == "libz"), "1.0.0")
    p.eq("plan raises day", p.summary().json.get("day"), 7)
    p.eq("plan leaves exposures", p.summary().json.get("open_exposures"), 8)
    p.err("plan same day again", p.post("/plans", "ops0", {"day": 7, "slots": 2}), 409, "already_planned")
    p.err("plan same day same slots", p.post("/plans", "ops0", {"day": 7, "slots": 1}), 409, "already_planned")
    r = p.post("/plans", "ops0", {"day": 8, "slots": 2})
    plan8 = validate_plan(8, 2, r, "day8 slots2")
    if plan8:
        p.eq("day8 pairs d3", {(u["deployment_id"], u["package"]) for u in plan8["upgrades"]},
             {("d3", "libz"), ("d3", "liba")})
    r = p.post("/plans", "ops0", {"day": 9, "slots": 0})
    p.eq("plan slots0", (r.status, r.json.get("plan", {}).get("upgrades") if r.json else None), (201, []))
    r = p.post("/plans", "ops0", {"day": 10, "slots": 1000})
    p.eq("plan no windows", (r.status, r.json.get("plan", {}).get("upgrades") if r.json else None), (201, []))
    r = p.post("/plans", "ops0", {"day": 14, "slots": 5})
    plan14 = validate_plan(14, 5, r, "day14 slots5")
    if plan14:
        p.eq("day14 pairs", {(u["deployment_id"], u["package"]) for u in plan14["upgrades"]},
             {("d1", "libz"), ("d1", "liba"), ("d1", "libv"), ("d2", "libz")})
    # day now 14; duplicate day before stale test
    p.err("plan day14 dup", p.post("/plans", "ops0", {"day": 14, "slots": 1}), 409, "already_planned")
    p.post("/releases", "feed0", {"package": "day20", "version": "1.0.0", "day": 20})
    p.err("plan stale before already", p.post("/plans", "ops0", {"day": 14, "slots": 1}), 409, "stale_time")
    p.err("plan stale", p.post("/plans", "ops0", {"day": 15, "slots": 1}), 409, "stale_time")
    # replay first plan response after day advanced
    r1 = p.post("/plans", "ops0", {"day": 7, "slots": 1}, key="plan7")
    p.eq("plan replay after stale", (r1.status, r1.json), (r7.status, r7.json))
    # Check exact replay by doing a fresh plan day20 with key plan20 and repeating later
    r20 = p.post("/plans", "ops0", {"day": 20, "slots": 0}, key="plan20")
    p.eq("plan day20 first", r20.status, 201)
    p.eq("plan day20 raises", p.summary().json.get("day"), 20)
    p.post("/releases", "feed0", {"package": "day21", "version": "1.0.0", "day": 21})
    r20b = p.post("/plans", "ops0", {"day": 20, "slots": 0}, key="plan20")
    p.eq("plan replay exact later", (r20b.status, r20b.json), (r20.status, r20.json))
    p.err("plan key reuse different body", p.post("/plans", "ops0", {"day": 20, "slots": 2}, key="plan20"), 409, "idempotency_key_reuse")
    p.err("plan key reuse other path", p.post("/tokens", "ops0", {
        "role": "feed", "token": "reusex", "day": 21}, key="plan20"), 409, "idempotency_key_reuse")

    # plan raises day and updates overdue/risk at plan day
    p.reset({"teams": [{"team_id": "t1", "token": "tt1"}],
             "deployments": [{"deployment_id": "d1", "team_id": "t1", "criticality": 3, "windows": [0]}],
             "feed_token": "feed0", "scanner_token": "scan0", "ops_token": "ops0"})
    p.post("/releases", "feed0", {"package": "libz", "version": "1.0.0", "day": 0})
    p.post("/deployments/d1/scans", "scan0", {"day": 0, "packages": [{"package": "libz", "version": "1.0.0"}]})
    p.post("/advisories", "feed0", {"advisory_id": "A", "package": "libz",
                                    "ranges": [{"introduced": "1.0.0", "fixed": "2.0.0"}],
                                    "severity": 90, "likelihood": 0, "day": 0})
    r = p.post("/plans", "ops0", {"day": 8, "slots": 0})
    p.eq("plan day8 status", r.status, 201)
    p.named_eq("plan day8 raises day", p.summary().json,
               {"day": 8, "open_exposures": 1, "overdue": 1, "exploited_open": 0, "risk": 1350})
    p.eq("plan day8 exposure still open", p.get("/exposures", "ops0").json.get("exposures", [])[0].get("version"), "1.0.0")

    # numeric version comparison 1.10.0 > 1.9.0
    p.reset({"teams": [{"team_id": "t1", "token": "tt1"}],
             "deployments": [{"deployment_id": "d1", "team_id": "t1", "criticality": 3, "windows": [0]}],
             "feed_token": "feed0", "scanner_token": "scan0", "ops_token": "ops0"})
    for ver in ("1.9.0", "1.10.0"):
        p.post("/releases", "feed0", {"package": "libv", "version": ver, "day": 0})
    p.post("/deployments/d1/scans", "scan0", {"day": 0, "packages": [{"package": "libv", "version": "1.9.0"}]})
    p.post("/advisories", "feed0", {"advisory_id": "V", "package": "libv",
                                    "ranges": [{"introduced": "1.9.0", "fixed": "1.10.0"}],
                                    "severity": 80, "likelihood": 0, "day": 0})
    r = p.post("/plans", "ops0", {"day": 7, "slots": 10})
    if r.status == 201 and r.json:
        ups = r.json.get("plan", {}).get("upgrades", [])
        p.eq("numeric version plan pair", [(u.get("deployment_id"), u.get("package"), u.get("version")) for u in ups],
             [("d1", "libv", "1.10.0")])
    else:
        p.check("numeric version plan 201", False, f"{r.status} {r.text[:200]}")

    # multi-range closure
    p.reset({"teams": [{"team_id": "t1", "token": "tt1"}],
             "deployments": [{"deployment_id": "d1", "team_id": "t1", "criticality": 3, "windows": [0]}],
             "feed_token": "feed0", "scanner_token": "scan0", "ops_token": "ops0"})
    for ver in ("1.0.0", "1.4.0", "2.0.0", "2.5.0"):
        p.post("/releases", "feed0", {"package": "libm", "version": ver, "day": 0})
    p.post("/deployments/d1/scans", "scan0", {"day": 0, "packages": [{"package": "libm", "version": "1.0.0"}]})
    ranges = [{"introduced": "1.0.0", "fixed": "1.5.0"}, {"introduced": "2.0.0", "fixed": "2.5.0"}]
    p.post("/advisories", "feed0", {"advisory_id": "M", "package": "libm", "ranges": ranges,
                                    "severity": 50, "likelihood": 0, "day": 0})
    r = p.post("/plans", "ops0", {"day": 7, "slots": 3})
    if r.status == 201 and r.json:
        ups = r.json.get("plan", {}).get("upgrades", [])
        p.eq("multi-range plan has pair", [(u.get("deployment_id"), u.get("package")) for u in ups], [("d1", "libm")])
        vers = [u.get("version") for u in ups]
        p.check("multi-range warns non-closing (soft)", bool(vers) and all(not inside(v, ranges) for v in vers),
                f"upgrade versions {vers}", warn=True)
    else:
        p.check("multi-range plan 201", False, f"{r.status} {r.text[:200]}")
