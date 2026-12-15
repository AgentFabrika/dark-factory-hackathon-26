"""Pure rules for Exposure: versions, ranges, weights and the starting policy."""
from __future__ import annotations

import functools
import re

VERSION_RE = re.compile(r"(0|[1-9][0-9]{0,8})\.(0|[1-9][0-9]{0,8})\.(0|[1-9][0-9]{0,8})")
PACKAGE_RE = re.compile(r"[a-z0-9][a-z0-9-]{0,63}")
ID_RE = re.compile(r"[A-Za-z0-9_.:-]{1,64}")

BANDS = ((90, 7), (70, 30), (40, 90), (0, 180))


@functools.lru_cache(maxsize=None)
def version_key(text: str) -> tuple[int, int, int]:
    """The comparable key of a version, or ValueError when `text` is not a version."""
    if not isinstance(text, str):
        raise ValueError("not a version")
    found = VERSION_RE.fullmatch(text)
    if not found:
        raise ValueError("not a version")
    return tuple(int(part) for part in found.groups())


def in_ranges(version: str, ranges: list[dict]) -> bool:
    """Whether `version` lies inside any of the advisory `ranges`."""
    at = version_key(version)
    for one in ranges:
        introduced = one["introduced"]
        fixed = one["fixed"]
        if (introduced is None or at >= version_key(introduced)) and \
                (fixed is None or at < version_key(fixed)):
            return True
    return False


def fix_by_day(opened_day: int, severity: int) -> int:
    """Spec §9: the fix-by day of an exposure opened on `opened_day`."""
    return opened_day + next(days for floor, days in BANDS if severity >= floor)


def exposure_weight(criticality: int, severity: int, exploited_day: int | None,
                    day: int, fix_by: int) -> int:
    """Spec §11: an open exposure's weight on `day`."""
    exploited = exploited_day is not None and exploited_day <= day
    late = day > fix_by
    return criticality * severity * (10 if exploited else 1) * (5 if late else 1)


def _released_versions(state: dict, package: str, cache: dict | None = None) -> list[str]:
    if cache is not None and package in cache:
        return cache[package]
    versions = sorted(state.get("releases", {}).get(package, ()), key=version_key)
    if cache is not None:
        cache[package] = versions
    return versions


def _closer(state: dict, exposure: dict, advisory: dict,
            cache: dict | None = None) -> str | None:
    """The oldest released version newer than the running one that closes `advisory`."""
    running = version_key(exposure["version"])
    for version in _released_versions(state, exposure["package"], cache):
        if version_key(version) > running and not in_ranges(version, advisory["ranges"]):
            return version
    return None


def starting_policy(state: dict) -> list[dict]:
    """Spec §14: a correct starting policy, used as a safety fallback."""
    if state["slots"] <= 0:
        return []
    day = state["day"]
    deployments = state.get("deployments", {})
    advisories = state.get("advisories", {})
    releases_cache = {}
    ranked = []
    for exposure in state.get("exposures", ()):
        deployment = deployments.get(exposure["deployment_id"])
        advisory = advisories.get(exposure["advisory_id"])
        if deployment is None or advisory is None:
            continue
        if day % 7 not in deployment["windows"]:
            continue
        target = _closer(state, exposure, advisory, releases_cache)
        if target is None:
            continue
        weight = exposure_weight(deployment["criticality"], advisory["severity"],
                                 advisory.get("exploited_day"), day, exposure["fix_by"])
        ranked.append((-weight, exposure["deployment_id"], exposure["advisory_id"],
                       exposure, target))
    ranked.sort(key=lambda row: (row[0], row[1], row[2]))

    upgrades, done = [], set()
    for _, deployment_id, _, exposure, target in ranked:
        pair = (deployment_id, exposure["package"])
        if pair in done:
            continue
        done.add(pair)
        upgrades.append({"deployment_id": deployment_id,
                         "package": exposure["package"], "version": target})
        if len(upgrades) == state["slots"]:
            break
    return upgrades


def validate_plan(state: dict, upgrades, slots: int) -> list[dict]:
    """Return a canonical copy of a rule-3/rule-4 plan, or raise ValueError."""
    if type(upgrades) is not list or len(upgrades) > slots:
        raise ValueError("not a plan")
    days = state["day"]
    deployments = state["deployments"]
    advisories = state["advisories"]
    canonical, done = [], set()
    for upgrade in upgrades:
        if type(upgrade) is not dict or set(upgrade) != {"deployment_id", "package", "version"}:
            raise ValueError("not an upgrade")
        deployment_id, package, version = (upgrade["deployment_id"], upgrade["package"],
                                           upgrade["version"])
        if not all(type(one) is str for one in (deployment_id, package, version)):
            raise ValueError("not an upgrade")
        deployment = deployments.get(deployment_id)
        if deployment is None or days % 7 not in deployment["windows"]:
            raise ValueError("deployment is not windowed")
        running = deployment["packages"].get(package)
        if running is None or package not in state["releases"]:
            raise ValueError("package is not running")
        try:
            newer = version_key(version) > version_key(running)
        except ValueError as error:
            raise ValueError("bad version") from error
        if not newer or version not in state["releases"][package]:
            raise ValueError("target is not a newer release")
        pair = (deployment_id, package)
        if pair in done:
            raise ValueError("duplicate upgrade")
        done.add(pair)
        canonical.append({"deployment_id": deployment_id, "package": package,
                          "version": version})

    if len(canonical) < slots:
        releases_cache = {}
        for exposure in state.get("exposures", ()):
            deployment = deployments.get(exposure["deployment_id"])
            advisory = advisories.get(exposure["advisory_id"])
            if deployment is None or advisory is None:
                continue
            if days % 7 not in deployment["windows"]:
                continue
            package = exposure["package"]
            if (exposure["deployment_id"], package) in done:
                continue
            running = deployment["packages"].get(package)
            if running is None:
                continue
            at = version_key(running)
            for version in _released_versions(state, package, releases_cache):
                if version_key(version) > at and not in_ranges(version, advisory["ranges"]):
                    raise ValueError("plan leaves a closing upgrade out")
    return canonical
