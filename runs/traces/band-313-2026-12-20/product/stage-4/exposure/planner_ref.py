"""Stage 3 starting-policy planner (NXCore reference path)."""
from __future__ import annotations

from .plan_rules import (
    DeploymentEcoContext,
    ReleaseCatalog,
    group_upgrades,
    ranges_keys,
    single_upgrade_allowed,
)
from .versions import in_ranges, parse_version


def _ranked_exposures(snapshot, catalog):
    day = snapshot["day"]
    deployments = snapshot["deployments"]
    running = snapshot["running"]
    advisories = snapshot["advisories"]
    ranked = []
    for exposure in snapshot["exposures"]:
        if exposure.get("accepted"):
            continue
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
        for rel in catalog.releases(ecosystem, package):
            if rel.yanked or rel.version_key <= current_key:
                continue
            if in_ranges(rel.version_text, advisory["ranges"], ecosystem):
                continue
            closers.append(rel)
        if not closers:
            continue
        exploited = advisory["exploited_day"] is not None and \
            advisory["exploited_day"] <= day
        overdue = day > exposure["fix_by"]
        weight = deployment["criticality"] * advisory["severity"] * \
            (10 if exploited else 1) * (5 if overdue else 1)
        ranked.append((-weight, deployment_id, advisory_id, ecosystem,
                       package, closers))
    ranked.sort(key=lambda row: (row[0], row[1], row[2], row[3], row[4]))
    return ranked


def plan(snapshot):
    day = snapshot["day"]
    slots = snapshot["slots"]
    if slots <= 0:
        return []
    catalog = ReleaseCatalog(snapshot["releases"])
    ranked = _ranked_exposures(snapshot, catalog)
    if not ranked:
        return []
    planned = []
    grouped = {}
    used_slots = set()
    slot_count = 0
    range_cache = {}

    def add_upgrade(item):
        nonlocal slot_count
        ecosystem = item["ecosystem"]
        package = item["package"]
        key = parse_version(item["version"], ecosystem)
        deployment_id = item["deployment_id"]
        planned.append(item)
        grouped.setdefault(deployment_id, {})[
            (ecosystem, package)] = (key, item["version"])
        if ecosystem == "plain":
            slot_count += 1
        else:
            slot = (ecosystem, package, key)
            if slot not in used_slots:
                used_slots.add(slot)
                slot_count += 1

    while True:
        added = False
        for entry in ranked:
            _neg, deployment_id, advisory_id, ecosystem, package, closers = \
                entry
            if (ecosystem, package) in grouped.get(deployment_id, {}):
                continue
            for rel in closers:
                if single_upgrade_allowed(
                        snapshot, catalog, grouped, used_slots, slot_count,
                        deployment_id, ecosystem, package, rel):
                    add_upgrade({"deployment_id": deployment_id,
                                 "ecosystem": ecosystem,
                                 "package": package,
                                 "version": rel.version_text})
                    added = True
                    break
            if added:
                break
        if added:
            continue
        bundle_added = False
        contexts = {}
        budget = slots - slot_count
        for entry in ranked:
            _neg, deployment_id, advisory_id, ecosystem, package, _closers = \
                entry
            if (ecosystem, package) in grouped.get(deployment_id, {}):
                continue
            ranges_k = range_cache.get(advisory_id)
            if ranges_k is None:
                ranges_k = ranges_keys(
                    snapshot["advisories"][advisory_id]["ranges"], ecosystem)
                range_cache[advisory_id] = ranges_k
            key = (deployment_id, ecosystem)
            context = contexts.get(key)
            if context is None:
                context = DeploymentEcoContext(
                    snapshot, catalog, deployment_id, ecosystem, grouped,
                    used_slots, budget)
                contexts[key] = context
            bundle = context.find_bundle(package, ranges_k, minimize=True)
            if bundle:
                for item in bundle:
                    add_upgrade(item)
                bundle_added = True
                break
        if bundle_added:
            continue
        break
    return planned
