#!/usr/bin/env python3
"""Interface tests for stage-4/policy.py (Optimizer-owned, stdlib only).

Run from the repository root with:
    python3 stage-4/test_policy_interface.py
"""

from __future__ import annotations

import copy
import importlib.util
import pathlib
import random
import re
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("policy", HERE / "policy.py")
POLICY = importlib.util.module_from_spec(SPEC)
sys.modules["policy"] = POLICY
SPEC.loader.exec_module(POLICY)

# Independent stage-2 version order used only by these tests.
_N = r"(?:0|[1-9][0-9]{0,8})"
_PLAIN_RE = re.compile(rf"({_N})\.({_N})\.({_N})")
_WREN_RE = re.compile(rf"({_N})\.({_N})\.({_N})(?:-([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?"
                      r"(?:\+[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?")
_HERON_RE = re.compile(rf"(?:({_N})!)?({_N}(?:\.{_N}){{0,4}})"
                       rf"(?:(a|b|rc)({_N})|\.(post|dev)({_N}))?")
_CRANE_RE = re.compile(rf"(?:({_N}):)?([0-9][0-9A-Za-z.+~]*)(?:-([0-9A-Za-z.+~]+))?")


def _crane_part(text):
    runs = []
    for letters, digits in re.findall(r"([^0-9]*)([0-9]*)", text):
        if not letters and not digits:
            continue
        weights = []
        for ch in letters:
            weights.append({"~": -1, ".": 300, "+": 301}.get(ch, ord(ch)))
        runs.append((tuple(weights) + (0,), int(digits or 0)))
    runs.append(((0,), 0))
    return tuple(runs)


def vorder(eco, text):
    if eco == "plain":
        m = _PLAIN_RE.fullmatch(text)
        assert m, text
        return tuple(int(x) for x in m.groups())
    if eco == "wren":
        m = _WREN_RE.fullmatch(text)
        assert m, text
        core = tuple(int(x) for x in m.groups()[:3])
        if m.group(4) is None:
            return core, 1, ()
        ids = []
        for ident in m.group(4).split("."):
            if ident.isdigit():
                assert re.fullmatch(_N, ident), text
                ids.append((1, int(ident)))
            else:
                ids.append((0, ident))
        return core, 0, tuple(ids)
    if eco == "heron":
        m = _HERON_RE.fullmatch(text)
        assert m, text
        epoch, rel, pre, pre_n, other, other_n = m.groups()
        nums = [int(x) for x in rel.split(".")]
        while nums and nums[-1] == 0:
            nums.pop()
        kind, num = (pre, pre_n) if pre else (other, other_n)
        rank = {"dev": 0, "a": 1, "b": 2, "rc": 3, None: 4, "post": 5}[kind]
        return int(epoch or 0), tuple(nums), rank, int(num or 0)
    if eco == "crane":
        m = _CRANE_RE.fullmatch(text)
        assert m and not re.search(r"[0-9]{10}", text), text
        epoch, up, rev = m.groups()
        return int(epoch or 0), _crane_part(up), _crane_part(rev or "0")
    raise AssertionError(eco)


def same_version(eco, a, b):
    return vorder(eco, a) == vorder(eco, b)


def inside(eco, v, ranges):
    at = vorder(eco, v)
    for r in ranges:
        intro, fixed = r.get("introduced"), r.get("fixed")
        if (intro is None or at >= vorder(eco, intro)) and \
                (fixed is None or at < vorder(eco, fixed)):
            return True
    return False


def dep(dep_id, packages, criticality=3, windows=(0, 1, 2, 3, 4, 5, 6),
        frozen=False):
    return {"deployment_id": dep_id, "team_id": "t1", "criticality": criticality,
            "windows": list(windows),
            "packages": [{"ecosystem": e, "package": p, "version": v}
                         for e, p, v in packages],
            "last_scan_day": 0, "frozen": frozen}


def rel(eco, package, version, day=0, yanked=False, yanked_day=None):
    return {"ecosystem": eco, "package": package, "version": version,
            "day": day, "yanked": yanked, "yanked_day": yanked_day}


def adv(adv_id, eco, package, ranges, severity=50, likelihood=100,
        published_day=0, exploited_day=None):
    return {"advisory_id": adv_id, "ecosystem": eco, "package": package,
            "ranges": ranges, "severity": severity, "likelihood": likelihood,
            "published_day": published_day, "exploited_day": exploited_day}


def exp(dep_id, adv_id, eco, package, version, fix_by=100, opened_day=0,
        exploited=False, overdue=False):
    return {"deployment_id": dep_id, "advisory_id": adv_id, "ecosystem": eco,
            "package": package, "version": version, "opened_day": opened_day,
            "fix_by": fix_by, "exploited": exploited, "overdue": overdue}


def base_plain_snapshot(**overrides):
    snap = {
        "day": 0, "slots": 5, "last_day": 0, "highest_day": 0, "budget_ms": 400,
        "teams": ["t1"],
        "deployments": [dep("d1", [("plain", "libz", "1.0.0")])],
        "releases": [rel("plain", "libz", "1.0.0", 0),
                     rel("plain", "libz", "1.2.0", 0)],
        "releases_by_package": {"plain": {"libz": [
            {"version": "1.0.0", "day": 0, "yanked": False, "yanked_day": None},
            {"version": "1.2.0", "day": 0, "yanked": False, "yanked_day": None}]}},
        "yanks": [], "freezes": [],
        "advisories": [adv("A1", "plain", "libz",
                           [{"introduced": "1.0.0", "fixed": "1.2.0"}], severity=75)],
        "open_exposures": [exp("d1", "A1", "plain", "libz", "1.0.0", fix_by=30)],
        "scan_summary": {"scan_count": 1, "by_deployment": {}},
        "changes": [], "change_summary": {"count": 0, "last_day": None,
                                          "by_deployment": {}},
        "plans": [], "plan_summary": {"count": 0, "days": [], "slots_by_day": {},
                                      "upgrades_by_day": {},
                                      "upgrades_by_deployment": {}},
        "exposure_summary": {"opened_count": 1, "closed_count": 0,
                             "opened_by_day": {"0": 1}, "closed_by_day": {},
                             "by_deployment": {}},
    }
    snap.update(overrides)
    return snap


def snapshot_releases(snap):
    """Read releases from a snapshot shape for the checker."""
    out = {}
    raw = snap.get("releases")
    yanked_markers = {}

    def add(eco, pkg, version, yanked=False):
        key = (eco, pkg)
        out.setdefault(key, [])
        if not any(same_version(eco, v, version) for v in out[key]):
            out[key].append(version)
        if yanked:
            yanked_markers.setdefault(key, []).append(version)

    if isinstance(raw, list) and raw:
        for r in raw:
            add(r.get("ecosystem", "plain"), r["package"], r["version"],
                bool(r.get("yanked")) or r.get("yanked_day") is not None)
    else:
        grouped = snap.get("releases_by_package")
        if isinstance(grouped, dict):
            for k, rows in grouped.items():
                if isinstance(rows, list):
                    if "/" in k:
                        eco, package = k.split("/", 1)
                    else:
                        eco, package = "plain", k
                    for r in rows:
                        if isinstance(r, dict):
                            add(eco, package, r["version"],
                                bool(r.get("yanked")) or r.get("yanked_day") is not None)
                        else:
                            add(eco, package, r)
                elif isinstance(rows, dict):
                    if any("/" in p for p in rows):
                        for flat, vals in rows.items():
                            eco, package = flat.split("/", 1)
                            for r in vals:
                                if isinstance(r, dict):
                                    add(eco, package, r["version"],
                                        bool(r.get("yanked")) or
                                        r.get("yanked_day") is not None)
                                else:
                                    add(eco, package, r)
                    else:
                        for package, vals in rows.items():
                            for r in vals:
                                if isinstance(r, dict):
                                    add(k, package, r["version"],
                                        bool(r.get("yanked")) or
                                        r.get("yanked_day") is not None)
                                else:
                                    add(k, package, r)
    assert isinstance(raw, (list, dict, type(None))), type(raw)
    if isinstance(raw, dict):
        for package, vals in raw.items():
            for v in vals:
                add("plain", package, v if isinstance(v, str) else v["version"])
    for y in snap.get("yanks") or ():
        yanked_markers.setdefault((y.get("ecosystem", "plain"), y["package"]),
                                  []).append(y["version"])
    for y in snap.get("yanked_releases") or ():
        yanked_markers.setdefault((y.get("ecosystem", "plain"), y["package"]),
                                  []).append(y["version"])
    targets = {}
    for (eco, pkg), vals in out.items():
        targets[(eco, pkg)] = sorted(
            [v for v in vals if not any(same_version(eco, v, y)
                                        for y in yanked_markers.get((eco, pkg), ()))],
            key=lambda v: vorder(eco, v))
    return targets


def check_plan(snap, plan):
    assert isinstance(plan, list), "plan is not a list"
    day, slots = snap["day"], snap["slots"]
    deps = {d["deployment_id"]: d for d in snap["deployments"]}
    frozen_summary = set(snap.get("frozen_deployments") or ())
    freezes = snap.get("freezes") or ()

    def frozen_at(dep_id):
        d = deps[dep_id]
        if d.get("frozen") or dep_id in frozen_summary:
            return True
        return any(f["deployment_id"] == dep_id and f["from"] <= day <= f["until"]
                   for f in freezes)

    targets = snapshot_releases(snap)
    advisories = snap.get("advisories")
    if not isinstance(advisories, list):
        advisories = []
        for k, rows in (snap.get("advisories_by_package") or {}).items():
            if isinstance(rows, dict):
                for package, vals in rows.items():
                    advisories += [{**a, "ecosystem": k, "package": package}
                                   for a in vals]
            else:
                for a in rows:
                    b = dict(a)
                    if "/" in k:
                        b.setdefault("ecosystem", k.split("/", 1)[0])
                        b.setdefault("package", k.split("/", 1)[1])
                    advisories.append(b)
    advs = {a["advisory_id"]: a for a in advisories
            if a.get("withdrawn_day") is None}
    pairs = set()
    groups = set()
    cost = 0
    for u in plan:
        assert isinstance(u, dict) and set(u) == {
            "deployment_id", "ecosystem", "package", "version"}, u
        assert all(isinstance(u[k], str) for k in u)
        dep_id, eco, pkg, version = (u["deployment_id"], u["ecosystem"],
                                     u["package"], u["version"])
        d = deps[dep_id]
        assert not frozen_at(dep_id), "frozen deployment upgraded"
        assert day % 7 in d["windows"], "outside window"
        running = {(p.get("ecosystem", "plain"), p["package"]): p["version"]
                   for p in d["packages"]}.get((eco, pkg))
        assert running is not None, "package not installed"
        assert eco in ("plain", "wren", "heron", "crane")
        assert any(same_version(eco, version, t) for t in targets.get((eco, pkg), ())), \
            f"target not a non-yanked release: {u}"
        assert vorder(eco, version) > vorder(eco, running), "not newer"
        pair = (dep_id, eco, pkg)
        assert pair not in pairs, "duplicate deployment+package"
        pairs.add(pair)
    groups = {(u["ecosystem"], u["package"], vorder(u["ecosystem"], u["version"]))
              for u in plan if u["ecosystem"] != "plain"}
    cost = len(groups) + sum(1 for u in plan if u["ecosystem"] == "plain")
    assert cost <= slots, f"slot cost {cost} > {slots}"
    # Stage-3 rule 3: requirements incident to upgraded packages must hold after
    # all of a deployment's upgrades are carried out together.
    req_index = {}
    raw_rel = snap.get("releases")
    rel_rows = []
    if isinstance(raw_rel, list) and raw_rel:
        rel_rows = raw_rel
    else:
        grouped = snap.get("releases_by_package") or {}
        if isinstance(grouped, dict):
            for k, rows in grouped.items():
                if isinstance(rows, list):
                    eco = k.split("/", 1)[0] if "/" in k else "plain"
                    pkg = k.split("/", 1)[1] if "/" in k else k
                    for r in rows:
                        if isinstance(r, dict):
                            rel_rows.append({"ecosystem": eco, "package": pkg, **r})
                elif isinstance(rows, dict):
                    for pkg, vals in rows.items():
                        for r in vals:
                            if isinstance(r, dict):
                                rel_rows.append({"ecosystem": k, "package": pkg, **r})
            if isinstance(raw_rel, dict):
                for pkg, vals in raw_rel.items():
                    for r in vals:
                        if isinstance(r, dict):
                            rel_rows.append({"ecosystem": "plain", "package": pkg, **r})
    for r in rel_rows:
        eco = r.get("ecosystem", "plain")
        pkg = r["package"]
        reqs = r.get("requires") or []
        if reqs:
            req_index[(eco, pkg, vorder(eco, r["version"]))] = [
                (f"{eco}/{rq['package']}", rq["range"]) for rq in reqs]
    upgrades_by_dep = {}
    for u in plan:
        upgrades_by_dep.setdefault(u["deployment_id"], {})[
            f"{u['ecosystem']}/{u['package']}"] = u["version"]
    for dep_id, upmap in upgrades_by_dep.items():
        d = deps[dep_id]
        running = {(p.get("ecosystem", "plain"), p["package"]): p["version"]
                   for p in d["packages"]}
        final = {f"{e}/{p}": v for (e, p), v in running.items()}
        final.update(upmap)
        moved = set(upmap)
        for key, ver in final.items():
            eco_k, pkg_k = key.split("/", 1)
            for dep_key, rng in req_index.get(
                    (eco_k, pkg_k, vorder(eco_k, ver)), ()):
                if key in moved or dep_key in moved:
                    dep_eco, _ = dep_key.split("/", 1)
                    dep_ver = final.get(dep_key)
                    assert dep_ver is not None and inside(
                        dep_eco, dep_ver, [rng]), \
                        f"stage-3 requirement broken on {dep_id}: {key} {ver} needs {dep_key}"
    if cost < slots:
        done = {(u["deployment_id"], u["ecosystem"], u["package"]) for u in plan}
        for e in snap.get("open_exposures") or ():
            au = e.get("accepted_until")
            if isinstance(au, int) and au >= day:
                continue
            dep_id = e["deployment_id"]
            d = deps[dep_id]
            if frozen_at(dep_id) or day % 7 not in d["windows"]:
                continue
            eco, pkg = e.get("ecosystem", "plain"), e["package"]
            if (dep_id, eco, pkg) in done:
                continue
            running = {(p.get("ecosystem", "plain"), p["package"]): p["version"]
                       for p in d["packages"]}.get((eco, pkg), e["version"])
            a = advs[e["advisory_id"]]
            closers = [v for v in targets.get((eco, pkg), ())
                       if vorder(eco, v) > vorder(eco, running)
                       and not inside(eco, v, a["ranges"])]
            assert not closers, f"rule 4: {dep_id}/{eco}/pkg/{e['advisory_id']} closable"
    return cost


TESTS = []


def test(fn):
    TESTS.append(fn)
    return fn


@test
def test_callable_interface():
    assert callable(POLICY.build_plan)
    assert callable(POLICY.plan_upgrades)
    assert POLICY.plan_upgrades is POLICY.build_plan


@test
def test_empty_and_zero_slots():
    assert POLICY.build_plan({"day": 0, "slots": 5, "deployments": [],
                              "open_exposures": []}) == []
    snap = base_plain_snapshot(slots=0)
    assert POLICY.build_plan(snap) == []


@test
def test_basic_plain_upgrade_shape():
    snap = base_plain_snapshot()
    plan = POLICY.build_plan(snap)
    assert plan == [{"deployment_id": "d1", "ecosystem": "plain",
                     "package": "libz", "version": "1.2.0"}], plan
    check_plan(snap, plan)


@test
def test_shared_nonplain_slot_one_slot_for_many_deployments():
    snap = {
        "day": 0, "slots": 1,
        "deployments": [
            dep("d1", [("heron", "libz", "1.0")]),
            dep("d2", [("heron", "libz", "1.0")]),
        ],
        "releases": [rel("heron", "libz", "1.0"), rel("heron", "libz", "2.0"),
                     rel("heron", "libz", "2.1")],
        "advisories": [adv("A1", "heron", "libz",
                           [{"introduced": "1.0", "fixed": "2.0"}], severity=80)],
        "open_exposures": [
            exp("d1", "A1", "heron", "libz", "1.0", fix_by=30),
            exp("d2", "A1", "heron", "libz", "1.0", fix_by=30),
        ],
    }
    plan = POLICY.build_plan(snap)
    assert len(plan) == 2, plan
    assert {(u["deployment_id"], u["version"]) for u in plan} == {
        ("d1", "2.1"), ("d2", "2.1")}, plan
    assert {u["ecosystem"] for u in plan} == {"heron"}
    assert check_plan(snap, plan) == 1


@test
def test_plain_slots_are_per_upgrade():
    snap = {
        "day": 0, "slots": 1,
        "deployments": [
            dep("d1", [("plain", "libz", "1.0.0")], criticality=5),
            dep("d2", [("plain", "libz", "1.0.0")], criticality=3),
        ],
        "releases": [rel("plain", "libz", "1.0.0"), rel("plain", "libz", "2.0.0")],
        "advisories": [adv("A1", "plain", "libz",
                           [{"introduced": "1.0.0", "fixed": "2.0.0"}], severity=90)],
        "open_exposures": [
            exp("d1", "A1", "plain", "libz", "1.0.0", fix_by=7),
            exp("d2", "A1", "plain", "libz", "1.0.0", fix_by=7),
        ],
    }
    plan = POLICY.build_plan(snap)
    assert len(plan) == 1 and plan[0]["deployment_id"] == "d1", plan
    assert check_plan(snap, plan) == 1
    snap2 = dict(snap, slots=2)
    plan2 = POLICY.build_plan(snap2)
    assert len(plan2) == 2 and check_plan(snap2, plan2) == 2


@test
def test_ecosystems_are_distinct_packages():
    snap = {
        "day": 0, "slots": 5,
        "deployments": [dep("d1", [("plain", "libz", "1.0.0"),
                                   ("crane", "libz", "1.0-1")])],
        "releases": [rel("plain", "libz", "1.0.0"), rel("plain", "libz", "1.2.0"),
                     rel("crane", "libz", "1.0-1"), rel("crane", "libz", "2.0-1")],
        "advisories": [
            adv("A1", "plain", "libz", [{"introduced": "1.0.0", "fixed": "1.2.0"}]),
            adv("A2", "crane", "libz", [{"introduced": "1.0", "fixed": "2.0"}]),
        ],
        "open_exposures": [
            exp("d1", "A1", "plain", "libz", "1.0.0"),
            exp("d1", "A2", "crane", "libz", "1.0-1"),
        ],
    }
    plan = POLICY.build_plan(snap)
    assert {(u["ecosystem"], u["version"]) for u in plan} == {
        ("plain", "1.2.0"), ("crane", "2.0-1")}, plan
    check_plan(snap, plan)


@test
def test_yanked_release_excluded_even_by_equivalent_spelling():
    snap = {
        "day": 0, "slots": 3,
        "deployments": [dep("d1", [("wren", "libz", "1.0.0-alpha")])],
        "releases": [rel("wren", "libz", "1.0.0-alpha"),
                     rel("wren", "libz", "1.0.0-beta"),
                     rel("wren", "libz", "1.0.0+b", yanked=True)],
        "yanks": [{"ecosystem": "wren", "package": "libz",
                   "version": "1.0.0+other", "day": 0}],
        "advisories": [adv("A1", "wren", "libz",
                           [{"introduced": "1.0.0-alpha", "fixed": "1.0.0-beta"}])],
        "open_exposures": [exp("d1", "A1", "wren", "libz", "1.0.0-alpha")],
    }
    # 1.0.0+b and 1.0.0+other are the same version (build metadata ignored)
    plan = POLICY.build_plan(snap)
    assert plan == [{"deployment_id": "d1", "ecosystem": "wren",
                     "package": "libz", "version": "1.0.0-beta"}], plan
    check_plan(snap, plan)


@test
def test_scan_running_yanked_release_can_upgrade_to_newer():
    snap = base_plain_snapshot(
        deployments=[dep("d1", [("plain", "libz", "1.0.0")])],
        releases=[rel("plain", "libz", "1.0.0", yanked=True, yanked_day=0),
                  rel("plain", "libz", "1.2.0")],
        yanks=[{"ecosystem": "plain", "package": "libz", "version": "1.0.0", "day": 0}])
    snap.pop("releases_by_package", None)
    plan = POLICY.build_plan(snap)
    assert plan == [{"deployment_id": "d1", "ecosystem": "plain",
                     "package": "libz", "version": "1.2.0"}], plan
    assert check_plan(snap, plan) == 1


@test
def test_freezes_block_all_sources_of_state():
    def make(i, **kw):
        snap = {
            "day": 3, "slots": 5,
            "deployments": [
                dep("d1", [("plain", "libz", "1.0.0")], criticality=5, **kw.get("d1", {})),
                dep("d2", [("plain", "libz", "1.0.0")], criticality=1),
            ],
            "releases": [rel("plain", "libz", "1.0.0"),
                         rel("plain", "libz", "2.0.0")],
            "advisories": [adv("A1", "plain", "libz",
                               [{"introduced": "1.0.0", "fixed": "2.0.0"}])],
            "open_exposures": [
                exp("d1", "A1", "plain", "libz", "1.0.0"),
                exp("d2", "A1", "plain", "libz", "1.0.0"),
            ],
        }
        snap.update(kw.get("extra", {}))
        return snap

    for snap in [
        make(0, d1={"frozen": True}),
        make(0, extra={"freezes": [{"deployment_id": "d1", "from": 2,
                                    "until": 4, "day": 0}]}),
        make(0, extra={"frozen_deployments": ["d1"]}),
    ]:
        plan = POLICY.build_plan(snap)
        assert all(u["deployment_id"] != "d1" for u in plan), plan
        assert any(u["deployment_id"] == "d2" for u in plan), plan
        check_plan(snap, plan)

    # a freeze that starts after the plan day does not block today
    snap = make(0, extra={"freezes": [{"deployment_id": "d1", "from": 4,
                                       "until": 6, "day": 0}]})
    plan = POLICY.build_plan(snap)
    assert any(u["deployment_id"] == "d1" for u in plan), plan
    check_plan(snap, plan)


@test
def test_ecosystem_version_orders_select_newest():
    cases = [
        ("wren", "1.0.0-alpha", ["1.0.0-alpha", "1.0.0-alpha.1", "1.0.0-alpha.beta",
                                 "1.0.0-beta.2", "1.0.0-beta.11", "1.0.0"],
         {"introduced": "1.0.0-alpha", "fixed": "1.0.0-alpha.1"},
         "1.0.0"),
        ("heron", "0.9", ["0.9", "1.0", "1.0a1", "1.0b1", "1.0rc1",
                          "1.0.post1", "1!0.1"], {"introduced": "0.0", "fixed": "1.0"},
         "1!0.1"),
        ("heron", "1.0rc1", ["1.0rc1", "1.0", "1.0.post1"],
         {"introduced": "1.0.dev0", "fixed": "1.0"}, "1.0.post1"),
        ("crane", "1.0", ["1.0", "1.0-1", "1.0~rc1", "1.0+dfsg", "1.1",
                          "1:0.1-1"], {"introduced": "1.0", "fixed": "1.1"},
         "1:0.1-1"),
        ("crane", "1.0", ["1.0", "1.0-1", "1.0-2", "1.0~rc1"],
         {"introduced": "1.0", "fixed": "1.0-1"}, "1.0-2"),
    ]
    for eco, running, releases, rng, expected in cases:
        snap = {
            "day": 0, "slots": 3,
            "deployments": [dep("d1", [(eco, "libz", running)])],
            "releases": [rel(eco, "libz", v) for v in releases],
            "advisories": [adv("A1", eco, "libz", [rng], severity=70)],
            "open_exposures": [exp("d1", "A1", eco, "libz", running)],
        }
        plan = POLICY.build_plan(snap)
        assert plan and plan[0]["version"] == expected, (eco, releases, plan)
        check_plan(snap, plan)


@test
def test_release_spelling_is_preserved():
    snap = {
        "day": 0, "slots": 2,
        "deployments": [dep("d1", [("wren", "libz", "1.0.0-rc.1")])],
        "releases": [rel("wren", "libz", "1.0.0-rc.1"),
                     rel("wren", "libz", "1.0.0+build.7")],
        "advisories": [adv("A1", "wren", "libz",
                           [{"introduced": "1.0.0-rc.1", "fixed": "1.0.0-rc.2"}])],
        "open_exposures": [exp("d1", "A1", "wren", "libz", "1.0.0-rc.1")],
    }
    plan = POLICY.build_plan(snap)
    assert plan[0]["version"] == "1.0.0+build.7", plan


@test
def test_rule4_and_spare_slots_valid():
    snap = {
        "day": 0, "slots": 10,
        "deployments": [
            dep("d1", [("plain", "a", "1.0.0")]),
            dep("d2", [("heron", "b", "1.0")]),
            dep("d3", [("plain", "c", "1.0.0")], windows=[1]),
            dep("d4", [("heron", "b", "1.0")], frozen=True),
        ],
        "releases": [rel("plain", "a", "1.0.0"), rel("plain", "a", "2.0.0"),
                     rel("heron", "b", "1.0"), rel("heron", "b", "2.0"),
                     rel("plain", "c", "1.0.0"), rel("plain", "c", "2.0.0")],
        "advisories": [
            adv("A1", "plain", "a", [{"introduced": "1.0.0", "fixed": "2.0.0"}]),
            adv("A2", "heron", "b", [{"introduced": "1.0", "fixed": "2.0"}]),
            adv("A3", "plain", "c", [{"introduced": "1.0.0", "fixed": "2.0.0"}]),
        ],
        "open_exposures": [
            exp("d1", "A1", "plain", "a", "1.0.0"),
            exp("d2", "A2", "heron", "b", "1.0"),
            exp("d3", "A3", "plain", "c", "1.0.0"),
            exp("d4", "A2", "heron", "b", "1.0"),
        ],
    }
    plan = POLICY.build_plan(snap)
    check_plan(snap, plan)
    assert {u["deployment_id"] for u in plan} >= {"d1", "d2"}


@test
def test_deterministic_and_no_mutation():
    snap = base_plain_snapshot()
    frozen = copy.deepcopy(snap)
    first = POLICY.build_plan(snap)
    second = POLICY.build_plan(snap)
    assert first == second
    assert snap == frozen


@test
def test_snapshot_forms_equivalent():
    full = base_plain_snapshot()
    minimal = {
        "day": 0, "slots": 5,
        "deployments": [{"deployment_id": "d1", "team_id": "t1",
                         "criticality": 3, "windows": [0],
                         "packages": [{"package": "libz", "version": "1.0.0"}],
                         "last_scan_day": 0}],
        "releases": {"libz": ["1.0.0", "1.2.0"]},
        "advisories": [{"advisory_id": "A1", "package": "libz",
                        "ranges": [{"introduced": "1.0.0", "fixed": "1.2.0"}],
                        "severity": 75, "likelihood": 100, "published_day": 0,
                        "exploited_day": None}],
        "open_exposures": [{"deployment_id": "d1", "advisory_id": "A1",
                            "package": "libz", "version": "1.0.0",
                            "opened_day": 0, "fix_by": 30,
                            "exploited": False, "overdue": False}],
    }
    a = POLICY.build_plan(full)
    b = POLICY.build_plan(minimal)
    assert a == b == [{"deployment_id": "d1", "ecosystem": "plain",
                       "package": "libz", "version": "1.2.0"}]

    nested = copy.deepcopy(full)
    nested.pop("releases")
    c = POLICY.build_plan(nested)
    flat = copy.deepcopy(full)
    flat.pop("releases")
    flat["releases_by_package"] = {
        "plain/libz": [{"version": "1.0.0", "day": 0},
                       {"version": "1.2.0", "day": 0}]}
    d = POLICY.build_plan(flat)
    assert a == c == d
    adv_grouped = copy.deepcopy(full)
    adv_grouped.pop("advisories")
    adv_grouped["advisories_by_package"] = {"plain/libz": [{
        "advisory_id": "A1", "package": "libz",
        "ranges": [{"introduced": "1.0.0", "fixed": "1.2.0"}],
        "severity": 75, "likelihood": 100, "published_day": 0,
        "exploited_day": None}]}
    e = POLICY.build_plan(adv_grouped)
    assert e == a


@test
def test_yanks_freeze_and_advisory_summary_forms():
    snap = {
        "day": 2, "slots": 4,
        "deployments": [
            dep("d1", [("plain", "libz", "1.0.0")], frozen=False),
            dep("d2", [("plain", "libz", "1.0.0")]),
        ],
        "releases_by_package": {"plain": {"libz": [
            {"version": "1.0.0", "day": 0, "yanked": False},
            {"version": "1.1.0", "day": 0, "yanked": True},
            {"version": "1.2.0", "day": 0, "yanked": False}]}},
        "yanks": [{"ecosystem": "plain", "package": "libz",
                   "version": "1.1.0", "day": 1}],
        "freezes": [{"deployment_id": "d1", "from": 1, "until": 3, "day": 0}],
        "advisories_by_package": {"plain/libz": [{
            "advisory_id": "A1", "ecosystem": "plain", "package": "libz",
            "ranges": [{"introduced": "1.0.0", "fixed": "1.2.0"}],
            "severity": 60, "likelihood": 50, "published_day": 0,
            "exploited_day": None}]},
        "open_exposures": [
            exp("d1", "A1", "plain", "libz", "1.0.0"),
            exp("d2", "A1", "plain", "libz", "1.0.0"),
        ],
    }
    plan = POLICY.build_plan(snap)
    assert [u["deployment_id"] for u in plan] == ["d2"], plan
    assert plan[0]["version"] == "1.2.0"
    check_plan(snap, plan)


@test
def test_random_synthetic_instances_are_valid():
    rng = random.Random(20261221)
    versions = {
        "plain": ["1.0.0", "1.1.0", "1.2.0", "2.0.0"],
        "wren": ["1.0.0-alpha", "1.0.0-alpha.1", "1.0.0-beta", "1.0.0",
                 "1.0.0+build.1"],
        "heron": ["1.0.dev0", "1.0a1", "1.0b1", "1.0rc1", "1.0", "1.0.post1",
                  "1!0.1"],
        "crane": ["1.0~rc1-1", "1.0-1", "1.0-2", "1.0+dfsg-1", "1.1-1",
                  "1:0.1-1"],
    }
    ecos = list(versions)
    for _ in range(18):
        day = rng.randrange(0, 20)
        slots = rng.choice([0, 1, 2, 5, 12])
        deployments, exposures, advisories, releases = [], [], [], []
        for eco in ecos:
            for k in range(2):
                pkg = f"pkg{k}"
                for v in versions[eco]:
                    releases.append(rel(eco, pkg, v, 0))
                rng.shuffle(releases)
        for i in range(rng.randint(1, 6)):
            dep_id = f"d{i}"
            chosen = []
            for eco in ecos:
                pkg = f"pkg{rng.randrange(2)}"
                running = rng.choice(versions[eco][:-1])
                chosen.append((eco, pkg, running))
            windows = sorted(rng.sample(range(7), rng.randint(1, 7)))
            deployments.append(dep(dep_id, chosen, criticality=rng.randint(1, 5),
                                   windows=windows, frozen=rng.random() < 0.15))
        ai = 0
        for eco in ecos:
            for pkg in ("pkg0", "pkg1"):
                vs = versions[eco]
                intro = vs[0]
                fixed = rng.choice(vs[1:])
                advisories.append(adv(f"A{ai}", eco, pkg,
                                      [{"introduced": intro, "fixed": fixed}],
                                      severity=rng.randint(0, 100),
                                      likelihood=rng.randint(1, 800),
                                      exploited_day=day if rng.random() < 0.15 else None))
                ai += 1
        for d in deployments:
            for eco, pkg, running in d["packages"]:
                for a in advisories:
                    if a["ecosystem"] == eco and a["package"] == pkg and \
                            inside(eco, running, a["ranges"]):
                        exposures.append(exp(d["deployment_id"], a["advisory_id"],
                                             eco, pkg, running,
                                             fix_by=day + rng.choice([7, 30, 90, 180]),
                                             exploited=a["exploited_day"] is not None))
        snap = {"day": day, "slots": slots, "deployments": deployments,
                "releases": releases, "advisories": advisories,
                "open_exposures": exposures}
        plan = POLICY.build_plan(snap)
        check_plan(snap, plan)


@test
def test_bounded_decision_time_at_max_shape():
    rng = random.Random(77)
    ecos = ["plain", "wren", "heron", "crane"]
    packages = []
    releases = []
    versions = {
        "plain": [f"1.{k}.0" for k in range(28)],
        "wren": [f"1.{k}.0-rc.{j}" for k in range(12) for j in range(2)] + ["2.0.0"],
        "heron": [f"1.{k}" for k in range(25)] + ["1.0.post1"],
        "crane": [f"1.{k}-1" for k in range(25)] + ["1.0~rc1-1"],
    }
    for i in range(100):
        eco = ecos[i % 4]
        pkg = f"pkg{i:03d}"
        packages.append((eco, pkg))
        for v in versions[eco]:
            releases.append(rel(eco, pkg, v, 0))
    deployments = []
    open_exposures = []
    for i in range(300):
        chosen = rng.sample(packages, 30)
        d = dep(f"d{i:04d}", [(e, p, versions[e][0]) for e, p in chosen],
                criticality=rng.randint(1, 5),
                windows=sorted(rng.sample(range(7), rng.randint(1, 7))),
                frozen=rng.random() < 0.05)
        deployments.append(d)
    advisories = []
    for k in range(600):
        eco, pkg = rng.choice(packages)
        advisories.append(adv(f"A{k:04d}", eco, pkg,
                              [{"introduced": versions[eco][0],
                                "fixed": versions[eco][min(len(versions[eco]) - 1,
                                                           rng.randint(1, 8))]}],
                              severity=rng.randint(1, 100),
                              likelihood=rng.randint(1, 900)))
    for d in deployments[:200]:
        eco, pkg, running = d["packages"][0]["ecosystem"], \
            d["packages"][0]["package"], d["packages"][0]["version"]
        for a in advisories:
            if a["ecosystem"] == eco and a["package"] == pkg:
                open_exposures.append(exp(d["deployment_id"], a["advisory_id"],
                                          eco, pkg, running, fix_by=30))
                break
    snap = {"day": 120, "slots": 18, "budget_ms": 400,
            "deployments": deployments, "releases": releases,
            "advisories": advisories, "open_exposures": open_exposures}
    t0 = time.perf_counter()
    plan = POLICY.build_plan(snap)
    elapsed_ms = (time.perf_counter() - t0) * 1000
    check_plan(snap, plan)
    assert elapsed_ms < 400.0, f"decision took {elapsed_ms:.1f} ms"


@test
def test_upgraded_package_requirement_forces_dependency_upgrade():
    snap = {
        "day": 0, "slots": 2,
        "deployments": [dep("d1", [("wren", "liba", "1.0.0"),
                                   ("wren", "libb", "1.0.0")])],
        "releases": [
            {"ecosystem": "wren", "package": "liba", "version": "1.0.0",
             "day": 0, "yanked": False, "requires": [
                 {"package": "libb", "range": {"introduced": "1.0.0",
                                               "fixed": "2.0.0"}}]},
            {"ecosystem": "wren", "package": "liba", "version": "2.0.0",
             "day": 0, "yanked": False, "requires": [
                 {"package": "libb", "range": {"introduced": "2.0.0",
                                               "fixed": None}}]},
            {"ecosystem": "wren", "package": "libb", "version": "1.0.0",
             "day": 0, "yanked": False, "requires": []},
            {"ecosystem": "wren", "package": "libb", "version": "2.0.0",
             "day": 0, "yanked": False, "requires": []},
        ],
        "advisories": [adv("A1", "wren", "liba",
                           [{"introduced": "1.0.0", "fixed": "2.0.0"}])],
        "open_exposures": [exp("d1", "A1", "wren", "liba", "1.0.0")],
    }
    plan = POLICY.build_plan(snap)
    by_pkg = {u["package"]: u["version"] for u in plan}
    assert by_pkg.get("liba") == "2.0.0" and by_pkg.get("libb") == "2.0.0", plan
    assert check_plan(snap, plan) == 2


@test
def test_requirement_on_upgraded_package_forces_client_upgrade():
    snap = {
        "day": 0, "slots": 2,
        "deployments": [dep("d1", [("wren", "liba", "1.0.0"),
                                   ("wren", "libc", "1.0.0")])],
        "releases": [
            {"ecosystem": "wren", "package": "liba", "version": "1.0.0",
             "day": 0, "yanked": False, "requires": []},
            {"ecosystem": "wren", "package": "liba", "version": "2.0.0",
             "day": 0, "yanked": False, "requires": []},
            {"ecosystem": "wren", "package": "libc", "version": "1.0.0",
             "day": 0, "yanked": False, "requires": [
                 {"package": "liba", "range": {"introduced": "1.0.0",
                                               "fixed": "2.0.0"}}]},
            {"ecosystem": "wren", "package": "libc", "version": "2.0.0",
             "day": 0, "yanked": False, "requires": [
                 {"package": "liba", "range": {"introduced": "2.0.0",
                                               "fixed": None}}]},
        ],
        "advisories": [adv("A1", "wren", "liba",
                           [{"introduced": "1.0.0", "fixed": "2.0.0"}])],
        "open_exposures": [exp("d1", "A1", "wren", "liba", "1.0.0")],
    }
    plan = POLICY.build_plan(snap)
    by_pkg = {u["package"]: u["version"] for u in plan}
    assert by_pkg.get("liba") == "2.0.0" and by_pkg.get("libc") == "2.0.0", plan
    assert check_plan(snap, plan) == 2


@test
def test_requirements_from_grouped_release_summary():
    snap = {
        "day": 0, "slots": 2,
        "deployments": [dep("d1", [("wren", "liba", "1.0.0"),
                                   ("wren", "libb", "1.0.0")])],
        "releases_by_package": {
            "wren/liba": [
                {"version": "1.0.0", "day": 0, "yanked": False, "requires": [
                    {"package": "libb", "range": {"introduced": "1.0.0",
                                                  "fixed": "2.0.0"}}]},
                {"version": "2.0.0", "day": 0, "yanked": False, "requires": [
                    {"package": "libb", "range": {"introduced": "2.0.0",
                                                  "fixed": None}}]},
            ],
            "wren/libb": [
                {"version": "1.0.0", "day": 0, "yanked": False, "requires": []},
                {"version": "2.0.0", "day": 0, "yanked": False, "requires": []},
            ],
        },
        "advisories": [adv("A1", "wren", "liba",
                           [{"introduced": "1.0.0", "fixed": "2.0.0"}])],
        "open_exposures": [exp("d1", "A1", "wren", "liba", "1.0.0")],
    }
    plan = POLICY.build_plan(snap)
    assert {u["package"]: u["version"] for u in plan} == {
        "liba": "2.0.0", "libb": "2.0.0"}, plan
    assert check_plan(snap, plan) == 2


@test
def test_accepted_exposure_is_not_prioritised_on_plan_day():
    snap = {
        "day": 10, "slots": 1,
        "deployments": [
            dep("d1", [("plain", "liba", "1.0.0")], criticality=5),
            dep("d2", [("plain", "libb", "1.0.0")], criticality=1),
        ],
        "releases": [rel("plain", "liba", "1.0.0"), rel("plain", "liba", "2.0.0"),
                     rel("plain", "libb", "1.0.0"), rel("plain", "libb", "2.0.0")],
        "advisories": [
            adv("A1", "plain", "liba", [{"introduced": "1.0.0", "fixed": "2.0.0"}],
                severity=100),
            adv("A2", "plain", "libb", [{"introduced": "1.0.0", "fixed": "2.0.0"}],
                severity=20),
        ],
        "open_exposures": [
            {**exp("d1", "A1", "plain", "liba", "1.0.0", fix_by=40),
             "accepted_until": 40},
            exp("d2", "A2", "plain", "libb", "1.0.0", fix_by=40),
        ],
        "acceptances": [{"deployment_id": "d1", "advisory_id": "A1",
                         "from": 10, "until": 40}],
    }
    plan = POLICY.build_plan(snap)
    assert plan == [{"deployment_id": "d2", "ecosystem": "plain",
                     "package": "libb", "version": "2.0.0"}], plan
    check_plan(snap, plan)


@test
def test_acceptances_list_without_exposure_field_is_used():
    snap = {
        "day": 10, "slots": 1,
        "deployments": [
            dep("d1", [("plain", "liba", "1.0.0")], criticality=5),
            dep("d2", [("plain", "libb", "1.0.0")], criticality=1),
        ],
        "releases": [rel("plain", "liba", "1.0.0"), rel("plain", "liba", "2.0.0"),
                     rel("plain", "libb", "1.0.0"), rel("plain", "libb", "2.0.0")],
        "advisories": [
            adv("A1", "plain", "liba", [{"introduced": "1.0.0", "fixed": "2.0.0"}],
                severity=100),
            adv("A2", "plain", "libb", [{"introduced": "1.0.0", "fixed": "2.0.0"}],
                severity=20),
        ],
        "open_exposures": [
            exp("d1", "A1", "plain", "liba", "1.0.0", fix_by=40),
            exp("d2", "A2", "plain", "libb", "1.0.0", fix_by=40),
        ],
        "acceptances": [{"deployment_id": "d1", "advisory_id": "A1",
                         "from": 10, "until": 40}],
    }
    plan = POLICY.build_plan(snap)
    assert [u["deployment_id"] for u in plan] == ["d2"], plan


@test
def test_accepted_only_exposure_does_not_trigger_rule4():
    snap = base_plain_snapshot(
        day=5, slots=3,
        open_exposures=[{**exp("d1", "A1", "plain", "libz", "1.0.0", fix_by=30),
                         "accepted_until": 35}],
        acceptances=[{"deployment_id": "d1", "advisory_id": "A1",
                      "from": 5, "until": 35}])
    plan = POLICY.build_plan(snap)
    assert plan == [], plan
    check_plan(snap, plan)


@test
def test_withdrawn_advisory_is_not_considered():
    snap = {
        "day": 3, "slots": 2,
        "deployments": [dep("d1", [("plain", "liba", "1.0.0"),
                                   ("plain", "libb", "1.0.0")])],
        "releases": [rel("plain", "liba", "1.0.0"), rel("plain", "liba", "2.0.0"),
                     rel("plain", "libb", "1.0.0"), rel("plain", "libb", "2.0.0")],
        "advisories": [
            {**adv("A1", "plain", "liba",
                   [{"introduced": "1.0.0", "fixed": "2.0.0"}], severity=100),
             "withdrawn_day": 2},
            adv("A2", "plain", "libb", [{"introduced": "1.0.0", "fixed": "2.0.0"}],
                severity=30),
        ],
        "open_exposures": [exp("d1", "A2", "plain", "libb", "1.0.0", fix_by=30)],
    }
    plan = POLICY.build_plan(snap)
    assert plan == [{"deployment_id": "d1", "ecosystem": "plain",
                     "package": "libb", "version": "2.0.0"}], plan
    check_plan(snap, plan)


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
