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
    advisories = {a["advisory_id"]: a for a in snapshot.get("advisories", ())}
    releases = _released_sorted(snapshot.get("releases", {}))
    exposures = snapshot.get("exposures")
    if exposures is None:
        exposures = _derive_exposures(day, snapshot.get("deployments", ()),
                                      snapshot.get("advisories", ()))

    grouped = {}
    for exp in exposures:
        dep = deployments.get(exp.get("deployment_id"))
        if dep is None or day % 7 not in dep.get("windows", ()):
            continue
        package = exp.get("package")
        if package not in dep.get("packages", {}):
            continue
        adv = advisories.get(exp.get("advisory_id"))
        if adv is None:
            continue
        grouped.setdefault((dep["deployment_id"], package), []).append((exp, adv))

    ranges_cache = {}
    ranked = []
    for (dep_id, package), items in grouped.items():
        dep = deployments[dep_id]
        running = dep["packages"].get(package)
        if running is None:
            continue
        run_at = _at(running)
        candidates, candidate_keys = releases.get(package, ((), ()))
        start = bisect_right(candidate_keys, run_at)
        if start >= len(candidates):
            continue
        crit = dep["criticality"]
        events = {}
        active_w = 0
        active_c = 0
        total_w = 0
        total_c = 0
        for exp, adv in items:
            sev = adv["severity"]
            exploited = adv.get("exploited_day") is not None and \
                adv["exploited_day"] <= day
            fix_by = exp.get("fix_by")
            if fix_by is None:
                fix_by = _fix_by(exp.get("opened_day", day), sev)
            overdue = day > fix_by
            weight = crit * sev * (10 if exploited else 1) * (5 if overdue else 1)
            total_w += weight
            total_c += 1
            adv_id = adv["advisory_id"]
            union = ranges_cache.get(adv_id)
            if union is None:
                union = _union_ranges(adv["ranges"])
                ranges_cache[adv_id] = union
            for lo, hi in union:
                if lo is None:
                    active_w += weight
                    active_c += 1
                else:
                    cell = events.get(lo)
                    if cell is None:
                        events[lo] = [weight, 1]
                    else:
                        cell[0] += weight
                        cell[1] += 1
                if hi is not None:
                    cell = events.get(hi)
                    if cell is None:
                        events[hi] = [-weight, -1]
                    else:
                        cell[0] -= weight
                        cell[1] -= 1
        ordered_events = sorted(events.items(), key=lambda item: item[0])
        ev_at = 0
        best = None
        best_closed_w = 0
        total_events = len(ordered_events)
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
