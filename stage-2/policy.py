"""Exposure plan decision policy (stage 1).

Pure, deterministic, standard-library only.  `build_plan(snapshot)` receives the
JSON-serialisable snapshot described in stage-1/INTERFACE.md and returns a list of
upgrades, each {"deployment_id", "package", "version"}, valid under spec §1
rules 3-4 and §10.
"""

from __future__ import annotations

from functools import lru_cache

# Value of an exposure over the maintenance cycle plus one day of carry-out/report lag.
HORIZON_DAYS = 8
# Sparse-window urgency: multiply a unit's value by 1 + 0.5 * (gap - 1) / 6,
# kept as an exact integer factor (gap + 11), since 1/12 is common to all units.
GAP_SCALE_OFFSET = 11


@lru_cache(maxsize=None)
def _ver(text: str) -> tuple[int, int, int]:
    parts = text.split(".")
    return int(parts[0]), int(parts[1]), int(parts[2])


def _inside(v: tuple[int, int, int], ranges) -> bool:
    for introduced, fixed in ranges:
        if introduced is not None and v < introduced:
            continue
        if fixed is not None and v >= fixed:
            continue
        return True
    return False


def _fix_by(opened_day: int, severity: int) -> int:
    if severity >= 90:
        days = 7
    elif severity >= 70:
        days = 30
    elif severity >= 40:
        days = 90
    else:
        days = 180
    return opened_day + days


def _released_versions(snapshot: dict) -> dict[str, list[str]]:
    """Accept releases as a version map, a full record list, or its grouped summary."""
    raw = snapshot.get("releases")
    by_package: dict[str, set[str]] = {}

    def add(package, value):
        if isinstance(value, dict):
            value = value.get("version")
        if isinstance(package, str) and isinstance(value, str):
            by_package.setdefault(package, set()).add(value)

    if isinstance(raw, dict):
        for package, values in raw.items():
            if isinstance(values, list):
                for value in values:
                    add(package, value)
    elif isinstance(raw, list):
        for row in raw:
            if isinstance(row, dict):
                add(row.get("package"), row.get("version"))
    if not by_package:
        grouped = snapshot.get("releases_by_package")
        if isinstance(grouped, dict):
            for package, values in grouped.items():
                if isinstance(values, list):
                    for value in values:
                        add(package, value)
    return {package: sorted(values, key=_ver) for package, values in by_package.items()}


def _advisories(snapshot: dict) -> dict[str, list[dict]]:
    rows = snapshot.get("advisories")
    if not isinstance(rows, list):
        rows = []
        grouped = snapshot.get("advisories_by_package")
        if isinstance(grouped, dict):
            for values in grouped.values():
                if isinstance(values, list):
                    rows.extend(values)
    by_package: dict[str, list[dict]] = {}
    for row in rows:
        if not isinstance(row, dict):
            continue
        ranges = []
        for rng in row.get("ranges", ()):
            intro = rng.get("introduced")
            fixed = rng.get("fixed")
            ranges.append((_ver(intro) if isinstance(intro, str) else None,
                           _ver(fixed) if isinstance(fixed, str) else None))
        rec = {
            "id": row["advisory_id"],
            "ranges": tuple(ranges),
            "severity": row["severity"],
            "exploited_day": row.get("exploited_day"),
        }
        by_package.setdefault(row["package"], []).append(rec)
    for values in by_package.values():
        values.sort(key=lambda r: r["id"])
    return by_package


def _deployments(snapshot: dict) -> dict[str, dict]:
    out = {}
    for dep in snapshot.get("deployments", ()):
        packages = {}
        for row in dep.get("packages", ()):
            packages[row["package"]] = row["version"]
        out[dep["deployment_id"]] = {
            "criticality": dep["criticality"],
            "windows": list(dep["windows"]),
            "packages": packages,
        }
    return out


def _exposure_value(criticality: int, severity: int, day: int, fix_by: int,
                    exploited_day, horizon: int = HORIZON_DAYS) -> int:
    total = 0
    for t in range(day, day + horizon):
        multiplier = 10 if exploited_day is not None and exploited_day <= t else 1
        if t > fix_by:
            multiplier *= 5
        total += criticality * severity * multiplier
    return total


def build_plan(snapshot: dict) -> list[dict]:
    day = snapshot["day"]
    slots = snapshot["slots"]
    if slots <= 0:
        return []
    weekday = day % 7
    deployments = _deployments(snapshot)
    released = _released_versions(snapshot)
    advisories = _advisories(snapshot)
    open_by_unit: dict[tuple[str, str], list[dict]] = {}
    for exp in snapshot.get("open_exposures", ()):
        dep = deployments.get(exp["deployment_id"])
        if dep is None or weekday not in dep["windows"]:
            continue
        key = (exp["deployment_id"], exp["package"])
        open_by_unit.setdefault(key, []).append(exp)

    steps = []
    for (dep_id, package), exposures in open_by_unit.items():
        dep = deployments[dep_id]
        running = dep["packages"].get(package)
        if running is None:
            continue
        cur = _ver(running)
        targets = [(_ver(v), v) for v in released.get(package, ()) if _ver(v) > cur]
        if not targets:
            continue
        # Days until this deployment can next be upgraded after today (1..7).
        gap = 1
        while gap < 7 and ((day + gap) % 7) not in dep["windows"]:
            gap += 1
        criticality = dep["criticality"]
        exposure_by_advisory = {e["advisory_id"]: e for e in exposures}
        advs = advisories.get(package, ())
        info = []
        closable = False
        for adv in advs:
            cur_in = _inside(cur, adv["ranges"])
            if cur_in:
                exp = exposure_by_advisory.get(adv["id"])
                due = exp["fix_by"] if exp is not None else _fix_by(day, adv["severity"])
                value = _exposure_value(criticality, adv["severity"], day, due,
                                        adv["exploited_day"])
                closer = any(not _inside(v, adv["ranges"]) for v, _ in targets)
                if closer:
                    closable = True
                info.append((adv["ranges"], True, value))
            else:
                due = _fix_by(day, adv["severity"])
                value = _exposure_value(criticality, adv["severity"], day, due,
                                        adv["exploited_day"])
                info.append((adv["ranges"], False, value))
        if not closable:
            continue

        best_value = None
        best_version = None
        best_key = None
        for v, version_text in targets:  # ascending; newest wins exact ties
            value = 0
            for ranges, cur_in, weight in info:
                v_in = _inside(v, ranges)
                if cur_in and not v_in:
                    value += weight
                elif not cur_in and v_in:
                    value -= weight
            if best_value is None or value > best_value or (
                    value == best_value and v > best_key):
                best_value = value
                best_version = version_text
                best_key = v

        # Tie-break among equal unit values: sparse windows and change count.
        changed = 0
        for ranges, cur_in, _weight in info:
            v_in = _inside(best_key, ranges)
            if cur_in != v_in:
                changed += 1 if cur_in else -1
        score = best_value * (gap + GAP_SCALE_OFFSET)
        secondary = gap * changed
        steps.append((-score, -secondary, dep_id, package, best_version))

    if not steps:
        return []
    steps.sort()
    picked = steps[:slots]
    if len(picked) < slots:
        _fill_spare_slots(snapshot, day, slots, deployments, released, advisories, picked)
    picked.sort(key=lambda row: (row[2], row[3]))
    return [{"deployment_id": dep_id, "package": package, "version": version}
            for _, _, dep_id, package, version in picked]


def _fill_spare_slots(snapshot: dict, day: int, slots: int,
                      deployments: dict[str, dict], released: dict[str, list[str]],
                      advisories: dict[str, list[dict]], picked: list) -> None:
    """Use otherwise-unused slots to move eligible packages to their newest release
    when that opens no known exposure.  These are legal upgrades under rule 3."""
    used = {(row[2], row[3]) for row in picked}
    weekday = day % 7
    for dep_id in sorted(deployments):
        dep = deployments[dep_id]
        if weekday not in dep["windows"]:
            continue
        for package in sorted(dep["packages"]):
            if len(picked) >= slots:
                return
            if (dep_id, package) in used:
                continue
            cur = _ver(dep["packages"][package])
            targets = [(_ver(v), v) for v in released.get(package, ()) if _ver(v) > cur]
            if not targets:
                continue
            advs = advisories.get(package, ())
            chosen = None
            for v, version_text in reversed(targets):
                if all(_inside(cur, adv["ranges"]) or not _inside(v, adv["ranges"])
                       for adv in advs):
                    chosen = version_text
                    break
            if chosen is not None:
                picked.append((0, 0, dep_id, package, chosen))
                used.add((dep_id, package))


# Name used in the Optimizer's CONTRACT; kept as an alias for callers that chose it.
plan_upgrades = build_plan
