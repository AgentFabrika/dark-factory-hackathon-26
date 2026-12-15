"""Planning policy for Exposure stage 1.

Pure function `select_upgrades(state, day, slots)` selects at most `slots` upgrades that
satisfy rules 3 and 4 of the contract. `reference_plan_upgrades` is the starting policy of
spec section 14, kept for comparative measurements.

State shape (JSON-like, values already validated by the service):
  state["deployments"] = {
      deployment_id: {"criticality": int, "windows": [int, ...],
                      "packages": {package: version}}
  }
  state["releases"] = {package: [version, ...]}
  state["advisories"] = {
      advisory_id: {"package": str,
                    "ranges": [{"introduced": version|None, "fixed": version|None}, ...],
                    "severity": int, "likelihood": int,
                    "published_day": int, "exploited_day": int|None}
  }
  state["exposures"] = [
      {"deployment_id": str, "advisory_id": str, "package": str, "version": str,
       "opened_day": int, "fix_by": int, "exploited": bool, "overdue": bool}, ...
  ]
"""
from __future__ import annotations

import re

VERSION = re.compile(r"(0|[1-9][0-9]{0,8})\.(0|[1-9][0-9]{0,8})\.(0|[1-9][0-9]{0,8})")


def _vtuple(text):
    match = VERSION.fullmatch(text)
    if not match:
        raise ValueError(text)
    return tuple(int(part) for part in match.groups())


def _inside(version, ranges):
    at = _vtuple(version)
    return any((r["introduced"] is None or at >= _vtuple(r["introduced"]))
               and (r["fixed"] is None or at < _vtuple(r["fixed"]))
               for r in ranges)


def _weight(criticality, severity, exploited, day, due):
    return (criticality * severity * (10 if exploited else 1)
            * (5 if day > due else 1))


def reference_plan_upgrades(state, day, slots):
    """The starting policy of spec section 14."""
    advisories = state["advisories"]
    releases = state["releases"]
    deployments = state["deployments"]
    rows = []
    for exposure in state["exposures"]:
        deployment = deployments[exposure["deployment_id"]]
        if day % 7 not in deployment["windows"]:
            continue
        advisory = advisories[exposure["advisory_id"]]
        running = _vtuple(exposure["version"])
        targets = [v for v in releases.get(exposure["package"], ())
                   if _vtuple(v) > running and not _inside(v, advisory["ranges"])]
        if not targets:
            continue
        w = _weight(deployment["criticality"], advisory["severity"],
                    advisory["exploited_day"] is not None, day, exposure["fix_by"])
        rows.append((-w, exposure["deployment_id"], exposure["advisory_id"],
                     exposure, advisory))
    rows.sort(key=lambda row: (row[0], row[1], row[2]))
    upgrades, taken = [], set()
    for _, deployment_id, _, exposure, advisory in rows:
        if len(upgrades) >= slots:
            break
        pair = (deployment_id, exposure["package"])
        if pair in taken:
            continue
        running = _vtuple(exposure["version"])
        candidates = [v for v in releases.get(exposure["package"], ())
                      if _vtuple(v) > running and not _inside(v, advisory["ranges"])]
        if not candidates:
            continue
        upgrades.append({"deployment_id": deployment_id,
                         "package": exposure["package"],
                         "version": min(candidates, key=_vtuple)})
        taken.add(pair)
    return upgrades


def select_upgrades(state, day, slots):
    """Select upgrades by expected current-day weight reduction per slot.

    For every eligible (deployment, package) pair, choose the released newer version that
    maximizes the current-day weight of open exposures it closes minus the current-day
    weight of known exposures for that package that it would newly open. Pairs are ranked
    by that net value, with a deterministic tie-break. Every eligible pair is included
    while slots remain, so rule 4 holds.
    """
    advisories = state["advisories"]
    releases = state["releases"]
    deployments = state["deployments"]
    exposures = state["exposures"]

    pairs = {}
    for exposure in exposures:
        deployment = deployments[exposure["deployment_id"]]
        if day % 7 not in deployment["windows"]:
            continue
        running = _vtuple(exposure["version"])
        if not any(_vtuple(v) > running
                   for v in releases.get(exposure["package"], ())):
            continue
        pairs.setdefault((exposure["deployment_id"], exposure["package"]),
                         []).append(exposure)

    options = []
    for (deployment_id, package), pair_exposures in pairs.items():
        deployment = deployments[deployment_id]
        criticality = deployment["criticality"]
        running = _vtuple(pair_exposures[0]["version"])
        versions = [v for v in releases.get(package, ()) if _vtuple(v) > running]
        open_ids = {e["advisory_id"] for e in pair_exposures}
        other = []
        for advisory_id, advisory in advisories.items():
            if advisory["package"] == package and advisory_id not in open_ids:
                other.append((advisory,
                              _weight(criticality, advisory["severity"],
                                      advisory["exploited_day"] is not None,
                                      day, day)))
        best = None
        for target in versions:
            closed = [e for e in pair_exposures
                      if not _inside(target, advisories[e["advisory_id"]]["ranges"])]
            if not closed:
                continue
            gain = sum(_weight(criticality, advisories[e["advisory_id"]]["severity"],
                               advisories[e["advisory_id"]]["exploited_day"] is not None,
                               day, e["fix_by"]) for e in closed)
            new_cost = sum(cost for advisory, cost in other
                           if _inside(target, advisory["ranges"]))
            net = gain - new_cost
            key = (net, _vtuple(target))
            if best is None or key > best[0]:
                best = (key, target, net)
        if best is None:
            continue
        _, target, net = best
        options.append((-net, deployment_id, package, target))

    options.sort(key=lambda option: (option[0], option[1], option[2]))
    upgrades = []
    for _, deployment_id, package, target in options:
        if len(upgrades) >= slots:
            break
        upgrades.append({"deployment_id": deployment_id, "package": package,
                         "version": target})
    return upgrades
