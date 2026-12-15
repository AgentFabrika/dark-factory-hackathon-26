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
    """Rank patch choices by the expected risk avoided until the next window."""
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

        wait = min((weekday - day - 1) % 7 + 1 for weekday in deployment["windows"])
        def cost(adv, due):
            # Forecast only from facts visible on decision day.
            exploited = adv["exploited_day"] is not None and adv["exploited_day"] <= day
            severity = adv["severity"]
            age = max(0, day - adv["published_day"])
            risk = 10 if exploited else 1 + PROB * 9 * adv["likelihood"] / 1000 / (1 + age / 3)
            h = HORIZON + wait - 1
            late = min(1, max(0, (h - 1 - (due - day)) / h))
            return severity * criticality * risk * (1 + 4 * late)
        exposed = [(advisories[e["advisory_id"]],cost(advisories[e["advisory_id"]],e["fix_by"]))
                   for e in pair_exposures]
        other = [(a, cost(a, day + 7 if a["severity"] >= 90 else day + 30))
                 for a in advisories_by_package.get(package, ()) if a["advisory_id"] not in open_ids]
        best = None
        for target in versions:
            closed = [value for a, value in exposed if not _in_ranges(target, a["ranges"])]
            if not closed:
                continue
            new_cost = sum(value for a,value in other if _in_ranges(target, a["ranges"]))
            net = (sum(closed) - new_cost) * (1 + (wait - 1) * WINDOW)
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

PROB, HORIZON, WINDOW = 0.35, 7, 0.08
