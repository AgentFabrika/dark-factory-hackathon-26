"""Decision policy for POST /plans (spec sections 1, 10 and 14).

Pure and deterministic: given the service's planner snapshot, return the upgrades to put on
that day's plan. It never mutates the snapshot.

The policy improves on the starting policy in two independent ways:
- it values an upgrade by the combined weight of every open exposure it closes on that
  deployment and package, not by one exposure at a time;
- it picks, among released versions newer than the running one, the version that closes the
  most weight (newest on a tie) and satisfies rule 4 of section 1.
"""
from __future__ import annotations

from bisect import bisect_right
from functools import lru_cache

from .versions import parse_version

BANDS = ((90, 7), (70, 30), (40, 90), (0, 180))


@lru_cache(maxsize=65536)
def _at(text):
    return parse_version(text)


def _fix_by(opened_day, severity):
    for floor, days in BANDS:
        if severity >= floor:
            return opened_day + days
    return opened_day + 180


def _union_ranges(ranges):
    """Union of half-open version intervals as a list of (lo, hi), None meaning open."""
    intervals = []
    for rng in ranges:
        lo = _at(rng["introduced"]) if rng.get("introduced") is not None else None
        hi = _at(rng["fixed"]) if rng.get("fixed") is not None else None
        if lo is not None and hi is not None and lo >= hi:
            continue
        intervals.append((lo, hi))
    intervals.sort(key=lambda iv: (iv[0] is not None, iv[0] or ()))
    merged = []
    for lo, hi in intervals:
        if not merged:
            merged.append([lo, hi])
            continue
        prev_lo, prev_hi = merged[-1]
        overlaps = (prev_hi is None) or (lo is None) or (lo <= prev_hi)
        if overlaps:
            if prev_hi is None:
                continue
            if hi is None or hi > prev_hi:
                merged[-1][1] = hi
        else:
            merged.append([lo, hi])
    return merged


def _in_union(at, union):
    for lo, hi in union:
        if lo is not None and at < lo:
            continue
        if hi is not None and at >= hi:
            continue
        return True
    return False


def _derive_exposures(day, deployments, advisories):
    """Fallback when a snapshot omits the open-exposure list."""
    by_package = {}
    for adv in advisories:
        by_package.setdefault(adv["package"], []).append(adv)
    derived = []
    for dep in deployments:
        for package, running in sorted(dep["packages"].items()):
            at = _at(running)
            for adv in by_package.get(package, ()):
                if not _in_union(at, _union_ranges(adv["ranges"])):
                    continue
                derived.append({
                    "deployment_id": dep["deployment_id"],
                    "advisory_id": adv["advisory_id"],
                    "package": package,
                    "version": running,
                    "opened_day": day,
                    "fix_by": _fix_by(day, adv["severity"]),
                })
    return derived


def _released_sorted(releases):
    ordered = {}
    for package, versions in releases.items():
        parsed = sorted(((_at(v), v) for v in versions), key=lambda row: row[0])
        ordered[package] = (parsed, [row[0] for row in parsed])
    return ordered


def make_plan(snapshot):
    """Return the upgrade dicts for the plan in `snapshot`; see spec sections 1 and 10."""
    day = snapshot.get("day", 0)
    slots = snapshot.get("slots", 0)
    if not isinstance(slots, int) or slots <= 0:
        return []
    deployments = {d["deployment_id"]: d for d in snapshot.get("deployments", ())}
    day_mod = day % 7
    active = {}
    for dep_id, dep in deployments.items():
        if day_mod in dep["windows"]:
            active[dep_id] = dep
    advisories = {a["advisory_id"]: a for a in snapshot.get("advisories", ())}
    releases = _released_sorted(snapshot.get("releases", {}))
    exposures = snapshot.get("exposures")
    if exposures is None:
        exposures = _derive_exposures(day, snapshot.get("deployments", ()),
                                      snapshot.get("advisories", ()))

    # Precompute each advisory's union ranges once and give identical unions a shared id.
    union_ids = {}
    union_by_id = []
    adv_info = {}
    for adv_id, adv in advisories.items():
        union = tuple((lo, hi) for lo, hi in _union_ranges(adv["ranges"]))
        uid = union_ids.get(union)
        if uid is None:
            uid = len(union_by_id)
            union_ids[union] = uid
            union_by_id.append(union)
        exploited_day = adv.get("exploited_day")
        explo = 10 if (exploited_day is not None and exploited_day <= day) else 1
        adv_info[adv_id] = (adv["severity"], explo, uid)

    # Group exposures by (deployment, package). Contributions with the same range union
    # and weight are interchangeable, so count them and expand each distinct contribution
    # once. state = [crit, combos, candidates, start]
    groups = {}
    active_get = active.get
    adv_get = adv_info.get
    releases_get = releases.get
    at = _at
    for exp in exposures:
        dep_id = exp["deployment_id"]
        dep = active_get(dep_id)
        if dep is None:
            continue
        package = exp["package"]
        packages = dep["packages"]
        if package not in packages:
            continue
        info = adv_get(exp["advisory_id"])
        if info is None:
            continue
        key = (dep_id, package)
        state = groups.get(key)
        if state is None:
            cands = releases_get(package)
            if cands is None:
                groups[key] = False
                continue
            candidates, keys = cands
            start = bisect_right(keys, at(packages[package]))
            if start >= len(candidates):
                groups[key] = False
                continue
            state = [dep["criticality"], {}, candidates, start]
            groups[key] = state
        elif state is False:
            continue
        sev, explo, uid = info
        weight = state[0] * sev * explo
        try:
            fix_by = exp["fix_by"]
        except KeyError:
            fix_by = None
        if fix_by is None:
            fix_by = _fix_by(exp["opened_day"], sev)
        if day > fix_by:
            weight *= 5
        combos = state[1]
        ckey = (uid, weight)
        combos[ckey] = combos.get(ckey, 0) + 1

    ranked = []
    for (dep_id, package), state in groups.items():
        if state is False:
            continue
        combos = state[1]
        events = {}
        events_get = events.get
        active_w = 0
        active_c = 0
        total_w = 0
        total_c = 0
        for (uid, weight), count in combos.items():
            total_w += weight * count
            total_c += count
            for lo, hi in union_by_id[uid]:
                if lo is None:
                    active_w += weight * count
                    active_c += count
                else:
                    cell = events_get(lo)
                    if cell is None:
                        events[lo] = [weight * count, count]
                    else:
                        cell[0] += weight * count
                        cell[1] += count
                if hi is not None:
                    cell = events_get(hi)
                    if cell is None:
                        events[hi] = [-weight * count, -count]
                    else:
                        cell[0] -= weight * count
                        cell[1] -= count
        if not events and active_c == 0:
            continue
        ordered_events = sorted(events.items(), key=lambda item: item[0])
        ev_at = 0
        best = None
        best_closed_w = 0
        total_events = len(ordered_events)
        candidates, start = state[2], state[3]
        for cand_at, cand_text in candidates[start:]:
            while ev_at < total_events and ordered_events[ev_at][0] <= cand_at:
                delta = ordered_events[ev_at][1]
                active_w += delta[0]
                active_c += delta[1]
                ev_at += 1
            closed_w = total_w - active_w
            closed_c = total_c - active_c
            if closed_c <= 0:
                continue
            # Released versions arrive oldest first, so `>=` keeps the newest on a tie.
            if best is None or closed_w >= best_closed_w:
                best_closed_w = closed_w
                best = (cand_text, closed_w)
        if best is not None:
            ranked.append((-best[1], dep_id, package, best[0]))

    ranked.sort(key=lambda row: (row[0], row[1], row[2]))
    return [{"deployment_id": dep_id, "package": package, "version": version}
            for _, dep_id, package, version in ranked[:slots]]
