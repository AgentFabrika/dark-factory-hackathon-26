from __future__ import annotations

import functools
import re

_VERSION = re.compile(r"(0|[1-9][0-9]{0,8})\.(0|[1-9][0-9]{0,8})\.(0|[1-9][0-9]{0,8})")
_EXPLOITED = 10
_OVERDUE = 5
_BANDS = ((90, 7), (70, 30), (40, 90), (0, 180))


@functools.lru_cache(maxsize=None)
def _vt(text: str) -> tuple[int, int, int]:
    found = _VERSION.fullmatch(text) if isinstance(text, str) else None
    if not found:
        raise ValueError(f"not a version: {text!r}")
    return tuple(int(part) for part in found.groups())


def _fmt(version: tuple[int, int, int]) -> str:
    return f"{version[0]}.{version[1]}.{version[2]}"


def _band_days(severity: int) -> int:
    return next(days for floor, days in _BANDS if severity >= floor)


def _exposure_fix_by(exposure: dict, advisory: dict) -> int:
    fix_by = exposure.get("fix_by")
    if fix_by is not None:
        return fix_by
    return exposure["opened_day"] + _band_days(advisory["severity"])


def build_plan(view: dict) -> list[dict]:
    slots = view.get("slots", 0) or 0
    open_exposures = view.get("open_exposures") or []
    if slots <= 0 or not open_exposures:
        return []
    day = view["day"]

    deployments = {row["deployment_id"]: row for row in view.get("deployments", [])}
    advisories = {row["advisory_id"]: row for row in view.get("advisories", [])}
    releases = view.get("releases", {})

    advisories_by_package: dict[str, list[tuple[str, list[tuple], int, int]]] = {}
    for advisory_id, advisory in advisories.items():
        parsed = []
        for item in advisory.get("ranges", []):
            introduced = item.get("introduced")
            fixed = item.get("fixed")
            parsed.append((None if introduced is None else _vt(introduced),
                           None if fixed is None else _vt(fixed)))
        exploited = _EXPLOITED if advisory.get("exploited_day") is not None and \
            advisory["exploited_day"] <= day else 1
        advisories_by_package.setdefault(advisory["package"], []).append(
            (advisory_id, parsed, advisory["severity"], exploited))

    release_tuples: dict[str, list[tuple[int, int, int]]] = {}
    for package, versions in releases.items():
        release_tuples[package] = sorted({_vt(v) for v in versions})

    coverage: dict[str, dict[tuple[int, int, int], tuple[frozenset[str], int]]] = {}
    for package, versions in release_tuples.items():
        package_advisories = advisories_by_package.get(package, [])
        table = {}
        for version in versions:
            covered = set()
            new_base = 0
            for advisory_id, parsed, severity, exploited in package_advisories:
                for introduced, fixed in parsed:
                    if (introduced is None or version >= introduced) and \
                            (fixed is None or version < fixed):
                        covered.add(advisory_id)
                        new_base += severity * exploited
                        break
            table[version] = (frozenset(covered), new_base)
        coverage[package] = table

    open_by_pair: dict[tuple[str, str], list[tuple[str, dict]]] = {}
    for exposure in open_exposures:
        advisory_id = exposure["advisory_id"]
        advisory = advisories.get(advisory_id)
        if advisory is None:
            continue
        package = advisory["package"]
        open_by_pair.setdefault((exposure["deployment_id"], package), []).append(
            (advisory_id, exposure))

    candidates: list[tuple[int, str, str, str]] = []
    for (deployment_id, package), exposures_here in open_by_pair.items():
        deployment = deployments.get(deployment_id)
        if deployment is None:
            continue
        if day % 7 not in deployment.get("windows", []):
            continue
        running = None
        for item in deployment.get("packages", []):
            if item["package"] == package:
                running = item["version"]
                break
        if running is None:
            continue
        running_tuple = _vt(running)
        table = coverage.get(package)
        if not table:
            continue

        open_by_advisory = {advisory_id: exposure
                            for advisory_id, exposure in exposures_here}
        open_corrections = []
        current_base = 0
        for advisory_id, exposure in exposures_here:
            advisory = advisories[advisory_id]
            exploited = _EXPLOITED if advisory.get("exploited_day") is not None and \
                advisory["exploited_day"] <= day else 1
            late = _OVERDUE if day > _exposure_fix_by(exposure, advisory) else 1
            current_base += advisory["severity"] * exploited * late
        for advisory_id, exposure in open_by_advisory.items():
            advisory = advisories[advisory_id]
            exploited = _EXPLOITED if advisory.get("exploited_day") is not None and \
                advisory["exploited_day"] <= day else 1
            late = _OVERDUE if day > _exposure_fix_by(exposure, advisory) else 1
            if late != 1:
                open_corrections.append(
                    (advisory_id, advisory["severity"] * exploited * (late - 1)))

        open_ids = open_by_advisory.keys()
        best: tuple[int, tuple[int, int, int]] | None = None
        for version in release_tuples.get(package, []):
            if version <= running_tuple:
                continue
            covered, new_base = table[version]
            closes_open = False
            for advisory_id in open_ids:
                if advisory_id not in covered:
                    closes_open = True
                    break
            if not closes_open:
                continue
            after_base = new_base
            for advisory_id, correction in open_corrections:
                if advisory_id in covered:
                    after_base += correction
            if best is None or after_base < best[0] or \
                    (after_base == best[0] and version < best[1]):
                best = (after_base, version)
        if best is None:
            continue

        benefit = deployment["criticality"] * (current_base - best[0])
        candidates.append((benefit, deployment_id, package, _fmt(best[1])))

    candidates.sort(key=lambda row: (-row[0], row[1], row[2]))
    chosen = candidates[:slots]
    return [{"deployment_id": row[1], "package": row[2], "version": row[3]}
            for row in chosen]
