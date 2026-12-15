"""Daily planning policy for Exposure.

Pure decision component: given a read-only snapshot of the service's state as of decision
time, return the upgrades for a plan. All validation and persistence stay in the service.

Snapshot shape:
  {
    "day": int, "slots": int, "highest_day": int,
    "releases": {package: [versions]},
    "advisories": [{"advisory_id", "package", "ranges", "severity", "likelihood",
                    "published_day", "exploited_day"}],
    "deployments": [{"deployment_id", "team_id", "criticality", "windows",
                     "packages": {package: version}, "last_scan_day"}],
    "open_exposures": [{"deployment_id", "advisory_id", "package", "version",
                        "opened_day", "fix_by", "exploited", "weight"}],
  }
"""
from __future__ import annotations

from versions import in_ranges as _in_ranges
from versions import parse_version as _parse_version

policy_name = "weighted-net-target"


def _weight(criticality, severity, exploited, day, fix_by):
    return (criticality * severity * (10 if exploited else 1)
            * (5 if day > fix_by else 1))


def _index(snapshot):
    advisories = {a["advisory_id"]: a for a in snapshot["advisories"]}
    deployments = {d["deployment_id"]: d for d in snapshot["deployments"]}
    return advisories, deployments


def _exposure_weight(advisories, deployments, exposure, day):
    advisory = advisories[exposure["advisory_id"]]
    deployment = deployments[exposure["deployment_id"]]
    exploited = (advisory["exploited_day"] is not None
                 and advisory["exploited_day"] <= day)
    return _weight(deployment["criticality"], advisory["severity"], exploited,
                   day, exposure["fix_by"])


def plan_starting(snapshot):
    """Faithful implementation of the starting policy in spec section 14."""
    day = snapshot["day"]
    slots = snapshot["slots"]
    advisories, deployments = _index(snapshot)
    releases = snapshot["releases"]

    rows = []
    for exposure in snapshot["open_exposures"]:
        deployment = deployments.get(exposure["deployment_id"])
        advisory = advisories.get(exposure["advisory_id"])
        if deployment is None or advisory is None:
            continue
        if day % 7 not in deployment["windows"]:
            continue
        running = exposure["version"]
        running_key = _parse_version(running)
        targets = [v for v in releases.get(exposure["package"], ())
                   if _parse_version(v) > running_key
                   and not _in_ranges(v, advisory["ranges"])]
        if not targets:
            continue
        weight = _exposure_weight(advisories, deployments, exposure, day)
        rows.append((-weight, exposure["deployment_id"], exposure["advisory_id"],
                     exposure, advisory))
    rows.sort(key=lambda row: (row[0], row[1], row[2]))

    upgrades = []
    taken = set()
    for _, deployment_id, _, exposure, advisory in rows:
        if len(upgrades) >= slots:
            break
        pair = (deployment_id, exposure["package"])
        if pair in taken:
            continue
        running_key = _parse_version(exposure["version"])
        candidates = [v for v in releases.get(exposure["package"], ())
                      if _parse_version(v) > running_key
                      and not _in_ranges(v, advisory["ranges"])]
        if not candidates:
            continue
        target = min(candidates, key=_parse_version)
        upgrades.append({"deployment_id": deployment_id,
                         "package": exposure["package"],
                         "version": target})
        taken.add(pair)
    return upgrades


def plan_day(snapshot):
    """Select upgrades maximizing net current-day weight closed per slot.

    For each eligible (deployment, package) pair, choose the released version newer than
    the running one that maximizes the current-day weight of open exposures it closes,
    minus the current-day weight of known exposures for that package that it would newly
    open on the deployment. Rank pairs by that net value and take them in order until
    slots run out. Every pair that could close an open exposure is included while slots
    remain, so rule 4 holds.
    """
    day = snapshot["day"]
    slots = snapshot["slots"]
    advisories, deployments = _index(snapshot)
    releases = snapshot["releases"]

    pairs = {}
    for exposure in snapshot["open_exposures"]:
        deployment = deployments.get(exposure["deployment_id"])
        advisory = advisories.get(exposure["advisory_id"])
        if deployment is None or advisory is None:
            continue
        if day % 7 not in deployment["windows"]:
            continue
        running_key = _parse_version(exposure["version"])
        if not any(_parse_version(v) > running_key
                   for v in releases.get(exposure["package"], ())):
            continue
        pair = (exposure["deployment_id"], exposure["package"])
        pairs.setdefault(pair, []).append(exposure)

    advisories_by_package = {}
    for advisory in snapshot["advisories"]:
        advisories_by_package.setdefault(advisory["package"], []).append(advisory)

    options = []
    for (deployment_id, package), pair_exposures in pairs.items():
        deployment = deployments[deployment_id]
        criticality = deployment["criticality"]
        running_key = _parse_version(pair_exposures[0]["version"])
        versions = [v for v in releases.get(package, ())
                    if _parse_version(v) > running_key]
        open_ids = {e["advisory_id"] for e in pair_exposures}

        other = []
        for advisory in advisories_by_package.get(package, ()):
            if advisory["advisory_id"] in open_ids:
                continue
            exploited = (advisory["exploited_day"] is not None
                         and advisory["exploited_day"] <= day)
            cost = _weight(criticality, advisory["severity"], exploited,
                           day, day)
            other.append((advisory, cost))

        best = None
        for target in versions:
            closed = [e for e in pair_exposures
                      if not _in_ranges(target,
                                        advisories[e["advisory_id"]]["ranges"])]
            if not closed:
                continue
            gain = sum(
                _weight(criticality,
                        advisories[e["advisory_id"]]["severity"],
                        advisories[e["advisory_id"]]["exploited_day"] is not None
                        and advisories[e["advisory_id"]]["exploited_day"] <= day,
                        day, e["fix_by"])
                for e in closed)
            new_cost = sum(cost for advisory, cost in other
                           if _in_ranges(target, advisory["ranges"]))
            net = gain - new_cost
            key = (net, _parse_version(target))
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
