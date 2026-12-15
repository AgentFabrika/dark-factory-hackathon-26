"""Decision component for Exposure stage 1."""

from __future__ import annotations

from bisect import bisect_right

from .rules import fix_by_day, version_key

HORIZON_DAYS = 90
RANK_MODE = "gap"
EXPECTED_EXPLOIT = False


def _parse_ranges(ranges):
    parsed = []
    for one in ranges:
        introduced = one.get("introduced")
        fixed = one.get("fixed")
        parsed.append((
            version_key(introduced) if introduced is not None else None,
            version_key(fixed) if fixed is not None else None,
        ))
    return parsed


def _inside_tuple(version, ranges):
    for introduced, fixed in ranges:
        if (introduced is None or version >= introduced) and \
                (fixed is None or version < fixed):
            return True
    return False


def _sum_base(severity, exploited_day, likelihood, fix_by, start, end, expected):
    if end < start:
        return 0
    scale = 1000 if expected else 1
    cuts = {start, end + 1}
    if exploited_day is not None and start < exploited_day <= end:
        cuts.add(exploited_day)
    overdue_start = fix_by + 1
    if start < overdue_start <= end:
        cuts.add(overdue_start)
    points = sorted(cuts)
    total = 0
    for a, b in zip(points, points[1:]):
        if exploited_day is not None and exploited_day <= a:
            exploit_multiplier = 10 * scale
        elif exploited_day is None and expected:
            exploit_multiplier = 1000 + 9 * likelihood
        else:
            exploit_multiplier = scale
        overdue_multiplier = 5 if a > fix_by else 1
        total += (b - a) * exploit_multiplier * overdue_multiplier
    return total * severity


def plan_state(state, *, horizon=HORIZON_DAYS, mode=RANK_MODE,
               expected_exploit=EXPECTED_EXPLOIT):
    day = state["day"]
    slots = state["slots"]
    if slots <= 0:
        return []

    deployments = state.get("deployments", {})
    advisories = state.get("advisories", {})

    advisories_by_package = {}
    for advisory_id in sorted(advisories):
        advisory = advisories[advisory_id]
        record = {
            "advisory_id": advisory_id,
            "severity": advisory["severity"],
            "exploited_day": advisory.get("exploited_day"),
            "likelihood": advisory.get("likelihood", 0),
            "ranges": _parse_ranges(advisory["ranges"]),
        }
        advisories_by_package.setdefault(advisory["package"], []).append(record)

    releases_by_package = {}
    for package in sorted(state.get("releases", {})):
        versions = sorted(state["releases"][package], key=version_key)
        pairs = [(version_key(text), text) for text in versions]
        releases_by_package[package] = (
            [item[0] for item in pairs],
            [item[1] for item in pairs],
        )

    events_by_package = {}
    for package, advs in advisories_by_package.items():
        events = []
        for advisory in advs:
            advisory_id = advisory["advisory_id"]
            for introduced, fixed in advisory["ranges"]:
                if introduced is not None:
                    events.append((introduced, 1, advisory_id))
                if fixed is not None:
                    events.append((fixed, -1, advisory_id))
        events.sort(key=lambda item: item[0])
        events_by_package[package] = (
            events,
            [item[0] for item in events],
        )

    exposures_by_pair = {}
    for exposure in state.get("exposures", ()):
        key = (exposure["deployment_id"], exposure["package"])
        exposures_by_pair.setdefault(key, []).append(exposure)

    ranked = []
    for deployment_id in sorted(deployments):
        deployment = deployments[deployment_id]
        windows = deployment["windows"]
        if day % 7 not in windows:
            continue
        gap = 1
        for offset in range(1, 8):
            if (day + offset) % 7 in windows:
                gap = offset
                break
        rank_horizon = gap if mode == "gap" else horizon
        criticality = deployment["criticality"]
        for package in sorted(deployment["packages"]):
            pair = (deployment_id, package)
            pair_exposures = exposures_by_pair.get(pair)
            if not pair_exposures:
                continue
            versions, version_texts = releases_by_package.get(package, ([], []))
            if not versions:
                continue
            current_version = version_key(deployment["packages"][package])
            advs = advisories_by_package.get(package)
            if not advs:
                continue

            open_by_advisory = {e["advisory_id"]: e for e in pair_exposures}
            open_count = len(open_by_advisory)

            term_full = {}
            term_rank = {}
            for advisory in advs:
                advisory_id = advisory["advisory_id"]
                severity = advisory["severity"]
                exploited_day = advisory["exploited_day"]
                likelihood = advisory["likelihood"]
                exposure = open_by_advisory.get(advisory_id)
                if exposure is not None:
                    fix_by = exposure["fix_by"]
                else:
                    fix_by = fix_by_day(day, severity)
                term_full[advisory_id] = _sum_base(
                    severity, exploited_day, likelihood, fix_by,
                    day, day + horizon - 1, expected_exploit)
                term_rank[advisory_id] = _sum_base(
                    severity, exploited_day, likelihood, fix_by,
                    day, day + rank_horizon - 1, expected_exploit)

            base_full = sum(term_full[aid] for aid in open_by_advisory)
            base_rank = sum(term_rank[aid] for aid in open_by_advisory)

            first_newer = bisect_right(versions, current_version)
            if first_newer >= len(versions):
                continue

            counts = {}
            active_full = 0
            active_rank = 0
            active_open = 0
            for advisory in advs:
                advisory_id = advisory["advisory_id"]
                count = sum(1 for introduced, fixed in advisory["ranges"]
                            if (introduced is None or current_version >= introduced)
                            and (fixed is None or current_version < fixed))
                counts[advisory_id] = count
                if count > 0:
                    active_full += term_full[advisory_id]
                    active_rank += term_rank[advisory_id]
                    if advisory_id in open_by_advisory:
                        active_open += 1

            events, event_versions = events_by_package[package]
            event_index = bisect_right(event_versions, current_version) if events else 0

            best_full = None
            best_rank = None
            best_version = None
            for index in range(first_newer, len(versions)):
                version = versions[index]
                while event_index < len(events) and events[event_index][0] <= version:
                    _, delta, advisory_id = events[event_index]
                    old = counts[advisory_id]
                    new = old + delta
                    counts[advisory_id] = new
                    if old == 0 and new > 0:
                        active_full += term_full[advisory_id]
                        active_rank += term_rank[advisory_id]
                        if advisory_id in open_by_advisory:
                            active_open += 1
                    elif old > 0 and new == 0:
                        active_full -= term_full[advisory_id]
                        active_rank -= term_rank[advisory_id]
                        if advisory_id in open_by_advisory:
                            active_open -= 1
                    event_index += 1
                if active_open < open_count:
                    if best_full is None or active_full < best_full:
                        best_full = active_full
                        best_rank = active_rank
                        best_version = version_texts[index]
            if best_version is None:
                continue
            score = criticality * (base_rank - best_rank)
            ranked.append((score, deployment_id, package, best_version))

    ranked.sort(key=lambda item: (-item[0], item[1], item[2]))
    selected = ranked[:slots]
    upgrades = [{"deployment_id": deployment_id, "package": package, "version": version}
                for _, deployment_id, package, version in selected]
    upgrades.sort(key=lambda item: (item["deployment_id"], item["package"]))
    return upgrades


def build_plan(state):
    return plan_state(state)
