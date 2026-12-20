"""Stage 2 starting-policy planner (NXCore reference path)."""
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
        ecosystem = exposure["ecosystem"]
        package = exposure["package"]
        deployment = deployments.get(deployment_id)
        if deployment is None or deployment.get("frozen") or \
                day % 7 not in deployment["windows"]:
            continue
        packages = running.get(deployment_id)
        if not packages:
            continue
        current = packages.get(ecosystem, {}).get(package)
        if current is None:
            continue
        advisory = advisories.get(advisory_id)
        if advisory is None:
            continue
        try:
            current_key = parse_version(current, ecosystem)
        except ValueError:
            continue
        closers = []
        for record in releases.get(ecosystem, {}).get(package, ()):
            if record.get("yanked"):
                continue
            version = record["version"]
            try:
                version_key = parse_version(version, ecosystem)
                if version_key <= current_key:
                    continue
                if not in_ranges(version, advisory["ranges"], ecosystem):
                    closers.append((version_key, version))
            except ValueError:
                continue
        if not closers:
            continue
        closers.sort(key=lambda item: item[0])
        exploited = advisory["exploited_day"] is not None and \
            advisory["exploited_day"] <= day
        overdue = day > exposure["fix_by"]
        weight = deployment["criticality"] * advisory["severity"] * \
            (10 if exploited else 1) * (5 if overdue else 1)
        ranked.append((-weight, deployment_id, advisory_id, ecosystem,
                       package, closers))

    ranked.sort(key=lambda row: (row[0], row[1], row[2], row[3], row[4]))
    upgrades = []
    used_pairs = set()
    used_slots = set()
    slot_count = 0
    for _, deployment_id, _advisory_id, ecosystem, package, closers in ranked:
        pair = (deployment_id, ecosystem, package)
        if pair in used_pairs:
            continue
        chosen = None
        chosen_key = None
        added = 0
        for version_key, version in closers:
            if ecosystem == "plain":
                cost = 1
            else:
                slot = (ecosystem, package, version_key)
                cost = 0 if slot in used_slots else 1
            if slot_count + cost <= slots:
                chosen = version
                chosen_key = version_key
                added = cost
                break
        if chosen is None:
            continue
        used_pairs.add(pair)
        slot_count += added
        if ecosystem != "plain":
            used_slots.add((ecosystem, package, chosen_key))
        upgrades.append({"deployment_id": deployment_id,
                         "ecosystem": ecosystem,
                         "package": package,
                         "version": chosen})
    return upgrades
