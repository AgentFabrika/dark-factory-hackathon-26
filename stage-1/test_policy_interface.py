#!/usr/bin/env python3
"""Interface tests for stage-1/policy.py (Optimizer-owned, stdlib only).

Run from the repository root with:
    python3 stage-1/test_policy_interface.py
"""

from __future__ import annotations

import copy
import importlib.util
import pathlib
import random
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("policy", HERE / "policy.py")
POLICY = importlib.util.module_from_spec(SPEC)
sys.modules["policy"] = POLICY
SPEC.loader.exec_module(POLICY)


def version(text):
    return tuple(int(x) for x in text.split("."))


def inside(v, ranges):
    for r in ranges:
        intro = r.get("introduced")
        fixed = r.get("fixed")
        if intro is not None and v < version(intro):
            continue
        if fixed is not None and v >= version(fixed):
            continue
        return True
    return False


def dep(dep_id, criticality=3, windows=(0, 1, 2, 3, 4, 5, 6), packages=()):
    return {"deployment_id": dep_id, "team_id": "t1", "criticality": criticality,
            "windows": list(windows),
            "packages": [{"package": p, "version": v} for p, v in packages],
            "last_scan_day": 0}


def adv(adv_id, package, ranges, severity=50, likelihood=100, day=0,
        exploited_day=None):
    return {"advisory_id": adv_id, "package": package, "ranges": ranges,
            "severity": severity, "likelihood": likelihood,
            "published_day": day, "exploited_day": exploited_day}


def exp(dep_id, adv_id, package, version, fix_by=100, opened_day=0, exploited=False,
        overdue=False):
    return {"deployment_id": dep_id, "advisory_id": adv_id, "package": package,
            "version": version, "opened_day": opened_day, "fix_by": fix_by,
            "exploited": exploited, "overdue": overdue}


def base_snapshot(**overrides):
    snap = {
        "day": 0, "slots": 10, "highest_day": 0, "budget_ms": 400,
        "deployments": [dep("d1", packages=[("libz", "1.0.0")])],
        "releases": {"libz": ["1.0.0", "1.2.0"]},
        "advisories": [adv("A1", "libz", [{"introduced": "1.0.0",
                                          "fixed": "1.2.0"}], severity=75)],
        "open_exposures": [exp("d1", "A1", "libz", "1.0.0", fix_by=30)],
    }
    snap.update(overrides)
    return snap


def check_plan(snap, plan):
    """Independent check of the shape, rule 3 and rule 4 for a returned plan."""
    assert isinstance(plan, list), "plan is not a list"
    day, slots = snap["day"], snap["slots"]
    deps = {d["deployment_id"]: d for d in snap["deployments"]}
    rel = {}
    raw = snap.get("releases")
    if isinstance(raw, dict):
        for p, vs in raw.items():
            rel[p] = [v if isinstance(v, str) else v["version"] for v in vs]
    elif isinstance(raw, list):
        for r in raw:
            rel.setdefault(r["package"], []).append(r["version"])
    else:
        for p, vs in snap.get("releases_by_package", {}).items():
            rel[p] = [v if isinstance(v, str) else v["version"] for v in vs]
    advisories = snap.get("advisories")
    if not isinstance(advisories, list):
        advisories = [a for rows in snap.get("advisories_by_package", {}).values()
                      for a in rows]
    advs = {a["advisory_id"]: a for a in advisories}
    assert len(plan) <= slots, "too many upgrades"
    pairs = set()
    for u in plan:
        assert isinstance(u, dict) and set(u) == {"deployment_id", "package", "version"}, \
            f"bad upgrade shape {u!r}"
        assert all(isinstance(u[k], str) for k in ("deployment_id", "package", "version"))
        d = deps[u["deployment_id"]]
        assert day % 7 in d["windows"], "upgrade outside windows"
        running = {p["package"]: p["version"] for p in d["packages"]}.get(u["package"])
        assert running is not None, "upgrade for package not run"
        assert u["version"] in rel.get(u["package"], []), "unreleased target"
        assert version(u["version"]) > version(running), "target not newer"
        pair = (u["deployment_id"], u["package"])
        assert pair not in pairs, "duplicate pair"
        pairs.add(pair)
    if len(plan) < slots:
        # Rule 4: no further legal upgrade closing an open exposure may remain.
        for e in snap.get("open_exposures", []):
            d = deps[e["deployment_id"]]
            if day % 7 not in d["windows"]:
                continue
            if (e["deployment_id"], e["package"]) in pairs:
                continue
            running = {p["package"]: p["version"] for p in d["packages"]}.get(
                e["package"], e["version"])
            ranges = advs[e["advisory_id"]]["ranges"]
            closers = [v for v in rel.get(e["package"], [])
                       if version(v) > version(running) and not inside(version(v), ranges)]
            assert not closers, f"rule 4 violated for {e['deployment_id']}/{e['advisory_id']}"


TESTS = []


def test(fn):
    TESTS.append(fn)
    return fn


@test
def test_callable_interface():
    assert callable(POLICY.build_plan)
    assert POLICY.plan_upgrades is POLICY.build_plan


@test
def test_empty_and_zero_slots():
    snap = {"day": 0, "slots": 10, "deployments": [], "releases": {},
            "advisories": [], "open_exposures": []}
    assert POLICY.build_plan(snap) == []
    snap = base_snapshot(slots=0)
    assert POLICY.build_plan(snap) == []


@test
def test_basic_closing_upgrade():
    snap = base_snapshot()
    plan = POLICY.build_plan(snap)
    assert plan == [{"deployment_id": "d1", "package": "libz", "version": "1.2.0"}]
    check_plan(snap, plan)


@test
def test_window_gate():
    snap = base_snapshot(day=1, highest_day=1,
                         deployments=[dep("d1", windows=[0], packages=[("libz", "1.0.0")])])
    plan = POLICY.build_plan(snap)
    assert plan == []
    check_plan(snap, plan)


@test
def test_newest_version_wins_tie():
    snap = base_snapshot(
        releases={"libz": ["1.0.0", "1.2.0", "1.3.0", "2.0.0"]},
        advisories=[adv("A1", "libz", [{"introduced": "1.0.0", "fixed": "1.2.0"}])])
    plan = POLICY.build_plan(snap)
    assert plan == [{"deployment_id": "d1", "package": "libz", "version": "2.0.0"}]


@test
def test_numeric_version_order():
    snap = base_snapshot(
        releases={"libz": ["1.0.0", "1.9.0", "1.10.0"]},
        advisories=[adv("A1", "libz", [{"introduced": "1.0.0", "fixed": "1.9.0"}])])
    plan = POLICY.build_plan(snap)
    assert plan[0]["version"] == "1.10.0", plan


@test
def test_multiple_exposures_one_unit_choose_version_closing_all():
    snap = base_snapshot(
        releases={"libz": ["1.0.0", "1.5.0", "2.2.0", "3.0.0"]},
        advisories=[
            adv("A1", "libz", [{"introduced": "1.0.0", "fixed": "1.5.0"}], severity=80),
            adv("A2", "libz", [{"introduced": "2.0.0", "fixed": "3.0.0"}], severity=90),
        ])
    # version 1.5.0 closes A1 but opens A2; 3.0.0 closes both
    plan = POLICY.build_plan(snap)
    assert plan == [{"deployment_id": "d1", "package": "libz", "version": "3.0.0"}]
    check_plan(snap, plan)


@test
def test_avoids_opening_worse_exposure():
    snap = base_snapshot(
        releases={"libz": ["1.0.0", "1.2.0", "1.3.0"]},
        advisories=[
            adv("A1", "libz", [{"introduced": "1.0.0", "fixed": "1.2.0"}], severity=20),
            adv("A2", "libz", [{"introduced": "1.2.0", "fixed": "1.3.0"}],
                severity=100, exploited_day=0),
        ])
    plan = POLICY.build_plan(snap)
    assert plan[0]["version"] == "1.3.0", plan


@test
def test_slot_capacity_picks_highest_value_and_orders_output():
    snap = base_snapshot(
        slots=2,
        deployments=[
            dep("d3", criticality=2, packages=[("libz", "1.0.0")]),
            dep("d1", criticality=5, packages=[("libz", "1.0.0")]),
            dep("d2", criticality=4, packages=[("libz", "1.0.0")]),
        ],
        open_exposures=[
            exp("d3", "A1", "libz", "1.0.0"), exp("d1", "A1", "libz", "1.0.0"),
            exp("d2", "A1", "libz", "1.0.0")])
    plan = POLICY.build_plan(snap)
    assert [u["deployment_id"] for u in plan] == ["d1", "d2"], plan
    check_plan(snap, plan)


@test
def test_rule4_keeps_all_closable_units_when_slots_remain():
    snap = base_snapshot(
        slots=10,
        deployments=[dep("d1", packages=[("libz", "1.0.0")]),
                     dep("d2", windows=[1], packages=[("libz", "1.0.0")]),
                     dep("d3", packages=[("libz", "1.0.0")])],
        open_exposures=[exp("d1", "A1", "libz", "1.0.0"),
                        exp("d2", "A1", "libz", "1.0.0"),
                        exp("d3", "A1", "libz", "1.0.0")])
    plan = POLICY.build_plan(snap)
    check_plan(snap, plan)
    # rule 4 requires every windowed closable unit (d1 and d3) to be handled
    assert {"d1", "d3"} <= {u["deployment_id"] for u in plan}


@test
def test_unclosable_exposure_and_partial_slots_valid():
    snap = base_snapshot(
        slots=3,
        releases={"libz": ["1.0.0", "1.1.0"]},
        advisories=[adv("A1", "libz", [{"introduced": "1.0.0", "fixed": "2.0.0"}])])
    plan = POLICY.build_plan(snap)
    assert plan == []
    check_plan(snap, plan)


@test
def test_deterministic_and_no_mutation():
    snap = base_snapshot()
    frozen = copy.deepcopy(snap)
    first = POLICY.build_plan(snap)
    second = POLICY.build_plan(snap)
    assert first == second
    assert snap == frozen


@test
def test_accepts_minimum_mapping_snapshot():
    minimal = {
        "day": 0, "slots": 5, "highest_day": 0, "budget_ms": 400,
        "deployments": [{"deployment_id": "d1", "team_id": "t1", "criticality": 3,
                         "windows": [0], "packages": [{"package": "libz",
                                                      "version": "1.0.0"}],
                         "last_scan_day": None}],
        "releases": {"libz": ["1.0.0", "1.2.0"]},
        "advisories": [adv("A1", "libz", [{"introduced": "1.0.0",
                                           "fixed": "1.2.0"}])],
        "open_exposures": [exp("d1", "A1", "libz", "1.0.0")],
    }
    plan = POLICY.build_plan(minimal)
    assert plan == [{"deployment_id": "d1", "package": "libz", "version": "1.2.0"}]
    check_plan(minimal, plan)


@test
def test_accepts_full_list_and_grouped_summary_equivalently():
    a = base_snapshot(
        releases=[{"package": "libz", "version": "1.0.0", "day": 0},
                  {"package": "libz", "version": "1.2.0", "day": 1}],
        releases_by_package={"libz": [{"version": "1.0.0", "day": 0},
                                      {"version": "1.2.0", "day": 1}]})
    b = base_snapshot()
    b.pop("releases")
    b["releases_by_package"] = {"libz": [{"version": "1.0.0", "day": 0},
                                         {"version": "1.2.0", "day": 1}]}
    c = base_snapshot(advisories_by_package={"libz": [
        adv("A1", "libz", [{"introduced": "1.0.0", "fixed": "1.2.0"}])]})
    c.pop("advisories")
    pa, pb, pc = POLICY.build_plan(a), POLICY.build_plan(b), POLICY.build_plan(c)
    assert pa == pb == pc == [{"deployment_id": "d1", "package": "libz",
                               "version": "1.2.0"}]


@test
def test_random_synthetic_instances_are_valid():
    rng = random.Random(424242)
    for _ in range(25):
        day = rng.randrange(0, 30)
        slots = rng.choice([0, 1, 3, 8, 20])
        packages = [f"pkg{i}" for i in range(3)]
        releases = {}
        for p in packages:
            vs = ["1.0.0"]
            for k in range(rng.randint(1, 4)):
                vs.append(f"1.{k + 1}.0")
            releases[p] = vs
        deployments = []
        open_exposures = []
        advisories = []
        for d in range(rng.randint(1, 6)):
            dep_id = f"d{d}"
            windows = sorted(rng.sample(range(7), rng.randint(1, 7)))
            chosen = rng.sample(packages, rng.randint(1, len(packages)))
            pkgs = []
            for p in chosen:
                v = rng.choice(releases[p])
                pkgs.append({"package": p, "version": v})
            deployments.append({"deployment_id": dep_id, "team_id": "t1",
                                "criticality": rng.randint(1, 5), "windows": windows,
                                "packages": pkgs, "last_scan_day": 0})
        for k in range(rng.randint(0, 6)):
            p = rng.choice(packages)
            fixed = rng.choice(releases[p])
            advisories.append(adv(f"A{k}", p,
                                  [{"introduced": "1.0.0", "fixed": fixed}],
                                  severity=rng.randint(0, 100),
                                  day=rng.randrange(0, day + 1),
                                  exploited_day=(day if rng.random() < 0.2 else None)))
        for a in advisories:
            for d in deployments:
                running = {p["package"]: p["version"] for p in d["packages"]}.get(a["package"])
                if running and inside(version(running), a["ranges"]):
                    open_exposures.append(exp(
                        d["deployment_id"], a["advisory_id"], a["package"], running,
                        fix_by=day + rng.choice([7, 30, 90, 180]), opened_day=0))
        snap = {"day": day, "slots": slots, "highest_day": day, "budget_ms": 400,
                "deployments": deployments, "releases": releases,
                "advisories": advisories, "open_exposures": open_exposures}
        plan = POLICY.build_plan(snap)
        check_plan(snap, plan)


@test
def test_bounded_decision_time_on_largest_shape():
    rng = random.Random(99)
    packages = [f"pkg{i:03d}" for i in range(100)]
    releases = {}
    for p in packages:
        releases[p] = [f"1.{k}.0" for k in range(30)]
    deployments = []
    for i in range(300):
        pkgs = [{"package": p, "version": releases[p][rng.randrange(5)]}
                for p in sorted(rng.sample(packages, 30))]
        deployments.append({"deployment_id": f"d{i:04d}", "team_id": "t1",
                            "criticality": rng.randint(1, 5),
                            "windows": list(range(7)),
                            "packages": pkgs, "last_scan_day": 0})
    advisories = []
    for k in range(600):
        p = rng.choice(packages)
        advisories.append(adv(f"A{k:04d}", p, [{"introduced": "1.0.0",
                                                "fixed": "1.10.0"}],
                              severity=rng.randint(1, 100), likelihood=rng.randint(1, 500)))
    open_exposures = []
    for d in deployments:
        for pkg in d["packages"][:5]:
            if pkg["version"] == "1.0.0":
                for a in advisories:
                    if a["package"] == pkg["package"]:
                        open_exposures.append(exp(d["deployment_id"], a["advisory_id"],
                                                  a["package"], pkg["version"],
                                                  fix_by=30))
                        break
    snap = {"day": 120, "slots": 1000, "highest_day": 120, "budget_ms": 400,
            "deployments": deployments, "releases": releases,
            "advisories": advisories, "open_exposures": open_exposures}
    t0 = time.perf_counter()
    plan = POLICY.build_plan(snap)
    elapsed_ms = (time.perf_counter() - t0) * 1000
    check_plan(snap, plan)
    assert elapsed_ms < 400.0, f"decision took {elapsed_ms:.1f} ms"


def main():
    passed = 0
    for fn in TESTS:
        try:
            fn()
        except Exception as exc:  # noqa: BLE001
            print(f"FAIL {fn.__name__}: {exc}")
        else:
            passed += 1
            print(f"ok   {fn.__name__}")
    print(f"passed {passed}/{len(TESTS)}")
    return 0 if passed == len(TESTS) else 1


if __name__ == "__main__":
    raise SystemExit(main())
