"""Candidate patch-plan decision component for Exposure (stage 1).

Contract agreed with NXCore:

    plan(snapshot: dict) -> list[dict]

Pure, deterministic, no I/O. Returns only the upgrades, each a dict with
exactly the string fields deployment_id, package, version.

snapshot keys:
  day: int, slots: int
  deployments: {dep_id: {team_id, criticality, windows}}
  running: {dep_id: {package: version}}   # deployments with a scan
  releases: {package: [version, ...]}
  advisories: {advisory_id: {package, ranges, severity, likelihood,
                             published_day, exploited_day}}
  exposures: [{deployment_id, advisory_id, package, version,
               opened_day, fix_by}]         # currently open exposures

Decision rule: for each deployment windowed on the plan day and each running
package with an open exposure closable by some released version newer than the
one it runs, pick the newer version that minimises the loss attributable to
that deployment and package over the days until the deployment's next window,
counting saved open exposures and any currently published latent exposure the
upgrade would open. Rank these deployment/package pairs by net saving, take up
to `slots`, and fill the plan. Correctness (spec section 1 rules 3 and 4) is
preserved by the server's validation.
"""

from __future__ import annotations

import re
from bisect import bisect_left, bisect_right
from typing import Any

_VERSION_RE = re.compile(
    r"(0|[1-9][0-9]{0,8})\.(0|[1-9][0-9]{0,8})\.(0|[1-9][0-9]{0,8})"
)


def parse_version(text: str) -> tuple[int, int, int]:
    found = _VERSION_RE.fullmatch(text) if isinstance(text, str) else None
    if found is None:
        raise ValueError("invalid version: %r" % (text,))
    return (int(found.group(1)), int(found.group(2)), int(found.group(3)))


def fix_window(severity: int) -> int:
    if severity >= 90:
        return 7
    if severity >= 70:
        return 30
    if severity >= 40:
        return 90
    return 180


class _Advisory:
    __slots__ = ("advisory_id", "package", "ranges", "severity", "exploited_day")

    def __init__(
        self,
        advisory_id: str,
        raw: dict[str, Any],
        parse_cache: dict[str, tuple[int, int, int]],
    ):
        self.advisory_id = advisory_id
        self.package = raw["package"]
        self.severity = int(raw["severity"])
        exploited = raw.get("exploited_day")
        self.exploited_day = None if exploited is None else int(exploited)
        ranges = []
        for item in raw.get("ranges", []):
            intro = item.get("introduced")
            fixed = item.get("fixed")
            intro_v = _parse_cached(intro, parse_cache) if intro is not None else None
            fixed_v = _parse_cached(fixed, parse_cache) if fixed is not None else None
            ranges.append((intro_v, fixed_v))
        self.ranges = tuple(ranges)

    def contains(self, version: tuple[int, int, int]) -> bool:
        for intro, fixed in self.ranges:
            if intro is not None and version < intro:
                continue
            if fixed is not None and version >= fixed:
                continue
            return True
        return False


def _parse_cached(text: str, cache: dict[str, tuple[int, int, int]]) -> tuple[int, int, int]:
    value = cache.get(text)
    if value is None:
        value = parse_version(text)
        cache[text] = value
    return value


def _next_eligible_day(day: int, windows: tuple[int, ...]) -> int:
    for delta in range(1, 8):
        if (day + delta) % 7 in windows:
            return day + delta
    return day + 7


def _weight(crit: int, severity: int, exploited_day: Any, fix_by: int, t: int) -> int:
    mult = 10 if (exploited_day is not None and exploited_day <= t) else 1
    if t > fix_by:
        mult *= 5
    return crit * severity * mult


def _weight_sum(
    crit: int, severity: int, exploited_day: Any, fix_by: int, start: int, end: int
) -> int:
    total = 0
    for t in range(start, end):
        total += _weight(crit, severity, exploited_day, fix_by, t)
    return total


class _PackageData:
    __slots__ = (
        "versions",
        "texts",
        "advisories",
        "adv_index",
        "masks",
        "toggle_indices",
        "toggles",
    )

    def __init__(self, releases, advisory_items, parse_cache):
        ordered = sorted({_parse_cached(v, parse_cache) for v in releases})
        self.versions = ordered
        self.texts = ["%d.%d.%d" % v for v in ordered]
        self.advisories = [_Advisory(aid, raw, parse_cache) for aid, raw in advisory_items]
        self.adv_index = {adv.advisory_id: i for i, adv in enumerate(self.advisories)}
        n = len(ordered)
        toggles: dict[int, int] = {}
        for j, adv in enumerate(self.advisories):
            intervals = []
            for intro, fixed in adv.ranges:
                lo = bisect_left(ordered, intro) if intro is not None else 0
                hi = bisect_left(ordered, fixed) if fixed is not None else n
                if lo < hi:
                    intervals.append((lo, hi))
            if not intervals:
                continue
            intervals.sort()
            merged = []
            for lo, hi in intervals:
                if merged and lo <= merged[-1][1]:
                    if hi > merged[-1][1]:
                        merged[-1] = (merged[-1][0], hi)
                else:
                    merged.append((lo, hi))
            bit = 1 << j
            for lo, hi in merged:
                toggles[lo] = toggles.get(lo, 0) ^ bit
                if hi < n:
                    toggles[hi] = toggles.get(hi, 0) ^ bit
            # remove zero entries (only if same advisory toggled the same bit twice)
        toggles = {idx: mask for idx, mask in toggles.items() if mask}
        masks = [0] * n
        current = 0
        for idx in range(n):
            current ^= toggles.get(idx, 0)
            masks[idx] = current
        self.masks = masks
        self.toggles = toggles
        self.toggle_indices = sorted(idx for idx in toggles if idx > 0)


def plan(snapshot: dict[str, Any]) -> list[dict[str, str]]:
    """Return a valid plan of at most `slots` upgrades, selected for lower loss."""
    day = int(snapshot.get("day", 0))
    slots = int(snapshot.get("slots", 0))
    if slots <= 0:
        return []

    deployments = snapshot.get("deployments", {})
    running = snapshot.get("running", {})
    releases = snapshot.get("releases", {})
    advisories_raw = snapshot.get("advisories", {})
    exposures_raw = snapshot.get("exposures", [])

    parse_cache: dict[str, tuple[int, int, int]] = {}

    # Advisories grouped by package, in stable advisory_id order.
    by_package: dict[str, list[tuple[str, dict[str, Any]]]] = {}
    for advisory_id in sorted(advisories_raw):
        raw = advisories_raw[advisory_id]
        by_package.setdefault(raw.get("package"), []).append((advisory_id, raw))

    # Open exposures grouped by (deployment, package).
    open_by_pair: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for raw in exposures_raw:
        open_by_pair.setdefault(
            (raw["deployment_id"], raw["package"]), []
        ).append(raw)

    if not open_by_pair:
        return []

    package_cache: dict[str, _PackageData] = {}

    def package_data(package: str) -> _PackageData:
        data = package_cache.get(package)
        if data is None:
            data = _PackageData(
                releases.get(package, ()), by_package.get(package, ()), parse_cache
            )
            package_cache[package] = data
        return data

    candidates: list[tuple[int, str, str, str]] = []

    for deployment_id in sorted(deployments):
        deployment = deployments[deployment_id]
        windows = tuple(sorted({int(w) for w in deployment.get("windows", [])}))
        if not windows or day % 7 not in windows:
            continue
        dep_running = running.get(deployment_id)
        if not dep_running:
            continue
        crit = int(deployment["criticality"])
        next_day = _next_eligible_day(day, windows)

        for package in sorted(dep_running):
            exps = open_by_pair.get((deployment_id, package))
            if not exps:
                continue
            current = _parse_cached(dep_running[package], parse_cache)
            data = package_data(package)
            versions = data.versions
            n = len(versions)
            i0 = bisect_right(versions, current)
            if i0 >= n:
                continue
            texts = data.texts

            # Which advisories are open for this pair, with saved weight, and
            # which are latent (published but not open) with opening cost.
            open_weight: dict[int, int] = {}
            for exp in exps:
                adv_idx = data.adv_index.get(exp["advisory_id"])
                if adv_idx is None:
                    continue
                adv = data.advisories[adv_idx]
                fix_by = int(exp["fix_by"])
                w = _weight_sum(
                    crit, adv.severity, adv.exploited_day, fix_by, day, next_day
                )
                open_weight[adv_idx] = open_weight.get(adv_idx, 0) + w
            if not open_weight:
                continue

            open_count = len(open_weight)
            total_open_w = sum(open_weight.values())
            latent_cost: dict[int, int] = {}
            for adv_idx, adv in enumerate(data.advisories):
                if adv_idx in open_weight:
                    continue
                new_fix_by = day + fix_window(adv.severity)
                latent_cost[adv_idx] = _weight_sum(
                    crit, adv.severity, adv.exploited_day, new_fix_by, day, next_day
                )

            open_contained_w = 0
            open_contained_count = 0
            latent_contained_w = 0
            latent_contained_count = 0

            def apply_mask(mask: int, add: bool) -> None:
                nonlocal open_contained_w, open_contained_count
                nonlocal latent_contained_w, latent_contained_count
                while mask:
                    low = mask & -mask
                    idx = low.bit_length() - 1
                    mask ^= low
                    w = open_weight.get(idx)
                    if w is not None:
                        if add:
                            open_contained_w += w
                            open_contained_count += 1
                        else:
                            open_contained_w -= w
                            open_contained_count -= 1
                    else:
                        cost = latent_cost.get(idx, 0)
                        if add:
                            latent_contained_w += cost
                            latent_contained_count += 1
                        else:
                            latent_contained_w -= cost
                            latent_contained_count -= 1

            current_mask = data.masks[i0]
            apply_mask(current_mask, True)

            best_key = None
            best_version_text = None
            best_net = None

            toggle_indices = data.toggle_indices
            pos = bisect_right(toggle_indices, i0)
            segment_start = i0

            def consider(version_idx: int) -> None:
                nonlocal best_key, best_version_text, best_net
                if open_count - open_contained_count <= 0:
                    return
                closed_saved = total_open_w - open_contained_w
                net = closed_saved - latent_contained_w
                key = (
                    net,
                    -latent_contained_count,
                    closed_saved,
                    versions[version_idx],
                )
                if best_key is None or key > best_key:
                    best_key = key
                    best_version_text = texts[version_idx]
                    best_net = net

            for idx in toggle_indices[pos:]:
                # State before this toggle covers releases [segment_start, idx-1].
                if idx - 1 >= segment_start:
                    consider(idx - 1)
                toggled = data.toggles[idx]
                # Update accumulators for the flipped bits.
                flip = toggled
                while flip:
                    low = flip & -flip
                    adv_idx = low.bit_length() - 1
                    flip ^= low
                    was_contained = bool(current_mask & low)
                    w = open_weight.get(adv_idx)
                    if w is not None:
                        if was_contained:
                            open_contained_w -= w
                            open_contained_count -= 1
                        else:
                            open_contained_w += w
                            open_contained_count += 1
                    else:
                        cost = latent_cost.get(adv_idx, 0)
                        if was_contained:
                            latent_contained_w -= cost
                            latent_contained_count -= 1
                        else:
                            latent_contained_w += cost
                            latent_contained_count += 1
                current_mask ^= toggled
                segment_start = idx
            consider(n - 1)

            if best_key is None:
                continue
            candidates.append(
                (best_net, deployment_id, package, best_version_text)
            )

    if not candidates:
        return []

    candidates.sort(key=lambda row: (-row[0], row[1], row[2]))
    chosen = candidates[:slots]
    chosen.sort(key=lambda row: (row[1], row[2]))
    return [
        {"deployment_id": deployment_id, "package": package, "version": version}
        for _, deployment_id, package, version in chosen
    ]
