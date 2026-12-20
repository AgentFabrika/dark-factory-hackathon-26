"""Starting policy planner from spec section 14 (NXCore reference path)."""
from __future__ import annotations

from .versions import in_ranges, parse_version


def plan(snapshot):
    day = snapshot["day"]
    slots = snapshot["slots"]
    if slots <= 0:
        return []
    deployments = snapshot["deployments"]
    running = snapshot["running"]
    releases = snapshot["releases"]
    advisories = snapshot["advisories"]

    ranked = []
    for exposure in snapshot["exposures"]:
        deployment_id = exposure["deployment_id"]
        advisory_id = exposure["advisory_id"]
        deployment = deployments.get(deployment_id)
        if deployment is None or day % 7 not in deployment["windows"]:
            continue
        packages = running.get(deployment_id)
        if not packages:
            continue
        package = exposure["package"]
        current = packages.get(package)
        if current is None:
            continue
        advisory = advisories.get(advisory_id)
        if advisory is None:
            continue
        try:
            current_at = parse_version(current)
        except ValueError:
            continue
        closers = []
        for version in releases.get(package, ()):
            try:
                if parse_version(version) > current_at and \
                        not in_ranges(version, advisory["ranges"]):
                    closers.append(version)
            except ValueError:
                continue
        if not closers:
            continue
        target = min(closers, key=parse_version)
        exploited = advisory["exploited_day"] is not None and \
            advisory["exploited_day"] <= day
        overdue = day > exposure["fix_by"]
        weight = deployment["criticality"] * advisory["severity"] * \
            (10 if exploited else 1) * (5 if overdue else 1)
        ranked.append((-weight, deployment_id, advisory_id, package, target))

    ranked.sort(key=lambda row: (row[0], row[1], row[2]))
    upgrades = []
    used = set()
    for _, deployment_id, _advisory_id, package, target in ranked:
        if len(upgrades) >= slots:
            break
        pair = (deployment_id, package)
        if pair in used:
            continue
        used.add(pair)
        upgrades.append({"deployment_id": deployment_id,
                         "package": package,
                         "version": target})
    return upgrades
