"""Candidate patch-plan decision component for Exposure (stage 3).

Contract agreed with NXCore:

    plan(snapshot: dict) -> list[dict]

Pure, deterministic, no I/O. Returns only the upgrades, each a dict with
exactly the string fields deployment_id, ecosystem, package, version.

Snapshot: stage-2 shape with releases[ecosystem][package] records carrying
`requires` (list of {"package", "range"}) and exposures carrying "via".

Decision rule: over the days until each deployment's next eligible window,
value every newer non-yanked release of every running package by the open
exposure weight it saves minus the latent exposure weight it opens. Group
running packages of one deployment and ecosystem by potential requirement
edges, enumerate the rule-3-compatible final-version assignments of each
component, and choose compatible assignments across all deployments under
the stage-2 slot budget (shared non-plain version slots, per-upgrade plain
slots). Rule 4 is checked with the shared plan rules and repaired with
compatible closing bundles when fewer than `slots` slots are used.
"""

from __future__ import annotations

from bisect import bisect_left, bisect_right
from typing import Any

from .plan_rules import (
    DeploymentEcoContext,
    ReleaseCatalog,
    check_rule3,
    group_upgrades,
    ranges_keys,
    rule4_violation,
    slot_usage,
)
from .versions import in_ranges, parse_version


def fix_window(severity: int) -> int:
    if severity >= 90:
        return 7
    if severity >= 70:
        return 30
    if severity >= 40:
        return 90
    return 180


def _weight_at(crit: int, severity: int, exploited_day, fix_by: int, t: int) -> int:
    mult = 10 if (exploited_day is not None and exploited_day <= t) else 1
    if t > fix_by:
        mult *= 5
    return crit * severity * mult


def _weight_sum(crit: int, severity: int, exploited_day, fix_by: int,
                start: int, end: int) -> int:
    if end <= start:
        return 0
    points = [start, end]
    if exploited_day is not None and start < exploited_day < end:
        points.append(exploited_day)
    threshold = fix_by + 1
    if start < threshold < end:
        points.append(threshold)
    points.sort()
    total = 0
    prev = points[0]
    for point in points[1:]:
        if point <= prev:
            continue
        total += (point - prev) * _weight_at(
            crit, severity, exploited_day, fix_by, prev)
        prev = point
    return total


def _is_frozen_on(t: int, freezes) -> bool:
    if not freezes:
        return False
    for item in freezes:
        try:
            start = int(item[0])
            until = int(item[1])
        except (TypeError, ValueError, IndexError):
            continue
        if start <= t <= until:
            return True
    return False


def _next_eligible_day(day: int, windows, freezes) -> int:
    window_set = set()
    for item in windows or ():
        try:
            window_set.add(int(item) % 7)
        except (TypeError, ValueError):
            continue
    if not window_set:
        return day + 7
    last_end = day
    for item in freezes or ():
        try:
            until = int(item[1])
        except (TypeError, ValueError, IndexError):
            continue
        if until > last_end:
            last_end = until
    limit = max(day + 7, last_end + 8)
    for t in range(day + 1, limit + 1):
        if t % 7 in window_set and not _is_frozen_on(t, freezes):
            return t
    t = limit + 1
    while t % 7 not in window_set:
        t += 1
    return t


def _in_key_range(key, introduced, fixed) -> bool:
    if introduced is not None and key < introduced:
        return False
    if fixed is not None and not key < fixed:
        return False
    return True


def _outside_key_ranges(key, ranges_keys_tuple) -> bool:
    for introduced, fixed in ranges_keys_tuple:
        if _in_key_range(key, introduced, fixed):
            return False
    return True


class _PkgNetData:
    __slots__ = ("keys", "n", "advisories", "adv_index", "masks", "toggles")

    def __init__(self, ecosystem: str, package: str, catalog, advisories_raw):
        records = catalog.releases(ecosystem, package)
        self.keys = [rel.version_key for rel in records]
        self.n = len(self.keys)
        advisories = []
        for advisory_id in sorted(advisories_raw):
            raw = advisories_raw[advisory_id]
            if (raw.get("ecosystem") or "plain") != ecosystem or \
                    raw.get("package") != package:
                continue
            advisories.append({
                "id": advisory_id,
                "severity": int(raw.get("severity", 0)),
                "exploited_day": raw.get("exploited_day"),
                "ranges": raw.get("ranges") or (),
            })
        self.advisories = advisories
        self.adv_index = {item["id"]: index
                          for index, item in enumerate(advisories)}
        keys = self.keys
        n = self.n
        toggles = {}
        for j, advisory in enumerate(advisories):
            intervals = []
            for one in advisory["ranges"]:
                introduced = one.get("introduced")
                fixed = one.get("fixed")
                try:
                    lo = 0 if introduced is None else bisect_left(
                        keys, parse_version(introduced, ecosystem))
                    hi = n if fixed is None else bisect_left(
                        keys, parse_version(fixed, ecosystem))
                except Exception:
                    continue
                lo = max(0, lo)
                hi = min(n, hi)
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
        toggles = {idx: mask for idx, mask in toggles.items() if mask}
        masks = [0] * n
        current = 0
        for idx in range(n):
            current ^= toggles.get(idx, 0)
            masks[idx] = current
        self.masks = masks
        self.toggles = toggles


def _net_values(data: _PkgNetData, ecosystem: str, current_key, current_text,
                open_exposures, day: int, next_day: int, criticality: int):
    """net saving of each release key > current_key over [day, next_day)."""
    if not data.advisories:
        return {}
    i0 = bisect_right(data.keys, current_key)
    if i0 >= data.n:
        return {}
    open_weight = {}
    for exposure in open_exposures:
        advisory_id = exposure.get("advisory_id")
        j = data.adv_index.get(advisory_id)
        if j is None:
            continue
        advisory = data.advisories[j]
        try:
            fix_by = int(exposure.get("fix_by", day))
        except (TypeError, ValueError):
            fix_by = day
        weight = _weight_sum(
            criticality, advisory["severity"], advisory["exploited_day"],
            fix_by, day, next_day)
        open_weight[j] = open_weight.get(j, 0) + weight
    open_count = len(open_weight)
    total_open_weight = sum(open_weight.values())

    latent_cost = {}
    for j, advisory in enumerate(data.advisories):
        if j in open_weight:
            continue
        ranges = advisory["ranges"]
        try:
            if ranges and in_ranges(current_text, ranges, ecosystem):
                continue
        except Exception:
            pass
        new_fix_by = day + fix_window(advisory["severity"])
        latent_cost[j] = _weight_sum(
            criticality, advisory["severity"], advisory["exploited_day"],
            new_fix_by, day, next_day)

    mask = data.masks[i0]
    open_contained_count = 0
    open_contained_weight = 0
    latent_contained_weight = 0
    bits = mask
    while bits:
        low = bits & -bits
        j = low.bit_length() - 1
        bits ^= low
        weight = open_weight.get(j)
        if weight is not None:
            open_contained_count += 1
            open_contained_weight += weight
        else:
            latent_contained_weight += latent_cost.get(j, 0)

    nets = {}
    keys = data.keys
    toggles = data.toggles
    for idx in range(i0, data.n):
        if idx > i0:
            toggled = toggles.get(idx, 0)
            while toggled:
                low = toggled & -toggled
                j = low.bit_length() - 1
                toggled ^= low
                was = bool(mask & low)
                weight = open_weight.get(j)
                if weight is not None:
                    if was:
                        open_contained_count -= 1
                        open_contained_weight -= weight
                    else:
                        open_contained_count += 1
                        open_contained_weight += weight
                else:
                    weight = latent_cost.get(j, 0)
                    if was:
                        latent_contained_weight -= weight
                    else:
                        latent_contained_weight += weight
            mask ^= toggles.get(idx, 0)
        closed_saved = total_open_weight - open_contained_weight
        nets[keys[idx]] = closed_saved - latent_contained_weight
    return nets


class _State:
    __slots__ = ("key", "text", "requires", "upgraded", "value", "slotkey")

    def __init__(self, key, text, requires, upgraded, value, slotkey):
        self.key = key
        self.text = text
        self.requires = requires
        self.upgraded = upgraded
        self.value = value
        self.slotkey = slotkey


def _unary_ok(requires, running_names) -> bool:
    for target, _introduced, _fixed in requires:
        if target not in running_names:
            return False
    return True


def _pair_ok(name_a, state_a, name_b, state_b) -> bool:
    if state_a.upgraded or state_b.upgraded:
        for target, introduced, fixed in state_a.requires:
            if target == name_b and not _in_key_range(
                    state_b.key, introduced, fixed):
                return False
        for target, introduced, fixed in state_b.requires:
            if target == name_a and not _in_key_range(
                    state_a.key, introduced, fixed):
                return False
    return True


MAX_OPTIONS_PER_COMPONENT = 8
MAX_COMPONENT_STATES = 320
MAX_DFS_PER_COMPONENT_OPTIONS = 12


def _component_options_by_exposure(dep_id, ecosystem, members, states_by_pkg,
                                   adj, open_advisories):
    """Return non-dominated positive compatible assignments for a component."""
    # Only packages that can matter for this component: exposure packages and
    # all packages reachable from them through requirement adjacency.
    relevant = set()
    for pkg in members:
        if open_advisories.get(pkg):
            relevant.add(pkg)
            stack = [pkg]
            while stack:
                node = stack.pop()
                for other in adj.get(node, ()):
                    if other not in relevant:
                        relevant.add(other)
                        stack.append(other)
    if not relevant:
        return []
    relevant = sorted(relevant)
    relevant_set = set(relevant)
    neighbors = {p: set(adj.get(p, ())) & relevant_set for p in relevant}

    # Precompute which open exposures each target state closes.
    closed_by_state = {}
    for pkg in relevant:
        advisories = open_advisories.get(pkg, {})
        if not advisories:
            continue
        for st in states_by_pkg[pkg]:
            if not st.upgraded:
                continue
            closed = frozenset(aid for aid, rngs in advisories.items()
                               if _outside_key_ranges(st.key, rngs))
            if closed:
                closed_by_state[(pkg, st.key)] = closed

    # Prune domains: target states that close no exposure and either carry
    # no requirements nor are required by any reachable state cannot improve
    # value or satisfy a requirement; states below are sorted best-first.
    needed_as_target = set()
    for pkg in relevant:
        for st in states_by_pkg[pkg]:
            for target, _i, _f in st.requires:
                if target in relevant:
                    needed_as_target.add(target)
    ordered_states = {}
    for pkg in relevant:
        states = states_by_pkg[pkg]
        current = states[0]
        targets = sorted(states[1:], key=lambda st: (-st.value, st.key))
        if pkg not in needed_as_target:
            kept_targets = []
            for st in targets:
                if st.value > 0 or st.requires or \
                        closed_by_state.get((pkg, st.key)):
                    kept_targets.append(st)
            targets = kept_targets
        ordered_states[pkg] = [current] + targets

    # Variables ordered by smallest domain, exposure packages first so prune
    # occurs early with pairwise compatibility.
    order = sorted(relevant, key=lambda p: (
        0 if open_advisories.get(p) else 1,
        len(ordered_states[p]), p))
    # Choose a witness package for each path: enumerate compatible
    # assignments by fixing one witness package's state at a time, so the
    # branching factor stays small even for wide star components.
    found = {}
    chosen = {}
    state_budget = [MAX_COMPONENT_STATES]

    def valid_against_chosen(pkg, state):
        for other in neighbors[pkg]:
            other_state = chosen.get(other)
            if other_state is not None and not _pair_ok(
                    pkg, state, other, other_state):
                return False
        return True

    def record():
        upgrades = []
        keys = []
        value = 0
        closed = set()
        for pkg, state in chosen.items():
            if state.upgraded:
                upgrades.append((pkg, state.text, state.key, state.slotkey))
                keys.append(state.slotkey)
                value += state.value
                closed.update(closed_by_state.get(
                    (pkg, state.key), ()))
        if not upgrades or value <= 0:
            return
        upgrades.sort()
        if len(keys) > 1:
            keys.sort()
        signature = tuple(keys)
        previous = found.get(signature)
        if previous is None or value > previous["value"]:
            found[signature] = {
                "value": value,
                "keys": frozenset(keys),
                "items": tuple(upgrades),
                "closed": frozenset(closed),
            }

    def complete_with_fixed(fixed_pkg, fixed_state):
        chosen.clear()
        chosen[fixed_pkg] = fixed_state
        ordered_rest = [p for p in order if p != fixed_pkg]

        def dfs_rest(index):
            if state_budget[0] <= 0:
                return
            state_budget[0] -= 1
            if index == len(ordered_rest):
                record()
                return
            pkg = ordered_rest[index]
            for state in ordered_states[pkg]:
                if not valid_against_chosen(pkg, state):
                    continue
                chosen[pkg] = state
                dfs_rest(index + 1)
                del chosen[pkg]
                if state_budget[0] <= 0:
                    return

        dfs_rest(0)

    # Witnesses: every exposure package's target states.  Assignments are
    # generated around each positive closing target of an exposed package;
    # this captures dependency bundles without enumerating the Cartesian
    # product of unrelated apps that share a dependency.
    witnesses = []
    for pkg in sorted(open_advisories):
        if pkg not in ordered_states:
            continue
        for st in ordered_states[pkg][1:]:
            if closed_by_state.get((pkg, st.key)) and st.value > 0:
                witnesses.append((pkg, st))
    witnesses.sort(key=lambda item: (-item[1].value, item[0], item[1].key))
    for pkg, st in witnesses:
        if state_budget[0] <= 0:
            break
        complete_with_fixed(pkg, st)

    options = list(found.values())
    options.sort(key=lambda opt: (-opt["value"], len(opt["keys"]),
                                  tuple(sorted(opt["keys"]))))
    kept = []
    for option in options:
        dominated = False
        for other in kept:
            if other["value"] >= option["value"] and \
                    other["keys"] <= option["keys"] and \
                    other["closed"] >= option["closed"]:
                dominated = True
                break
        if not dominated:
            kept.append(option)
        if len(kept) >= MAX_OPTIONS_PER_COMPONENT:
            break
    return kept


def _collect_variables(snapshot, catalog, day):
    deployments = snapshot.get("deployments") or {}
    running = snapshot.get("running") or {}
    advisories_raw = snapshot.get("advisories") or {}
    exposures_raw = snapshot.get("exposures") or []

    open_by_pair = {}
    all_open_by_pair = {}
    for exposure in exposures_raw:
        ecosystem = exposure.get("ecosystem") or "plain"
        package = exposure.get("package")
        dep_id = exposure.get("deployment_id")
        if package is None or dep_id is None:
            continue
        pair = (dep_id, ecosystem, package)
        all_open_by_pair.setdefault(pair, []).append(exposure)
        if exposure.get("accepted"):
            continue
        open_by_pair.setdefault(pair, []).append(exposure)

    pkg_net_cache = {}

    def pkg_net(ecosystem, package):
        key = (ecosystem, package)
        data = pkg_net_cache.get(key)
        if data is None:
            data = _PkgNetData(ecosystem, package, catalog, advisories_raw)
            pkg_net_cache[key] = data
        return data

    variables = []
    for dep_id in sorted(deployments):
        deployment = deployments.get(dep_id)
        if not isinstance(deployment, dict):
            continue
        windows = deployment.get("windows") or ()
        if not windows or day % 7 not in {int(w) for w in windows}:
            continue
        if deployment.get("frozen"):
            continue
        dep_running = running.get(dep_id)
        if not isinstance(dep_running, dict):
            continue
        next_day = _next_eligible_day(
            day, windows, deployment.get("freezes") or ())
        criticality = int(deployment.get("criticality", 1))
        for ecosystem in sorted(dep_running):
            eco_running = dep_running.get(ecosystem)
            if not isinstance(eco_running, dict) or not eco_running:
                continue
            if not any((dep_id, ecosystem, package) in open_by_pair
                       for package in eco_running):
                continue
            running_names = set(eco_running)
            states_by_pkg = {}
            for package in sorted(eco_running):
                current_text = eco_running[package]
                try:
                    current_key = parse_version(current_text, ecosystem)
                except Exception:
                    continue
                try:
                    current_rel = catalog.release(
                        ecosystem, package, current_key)
                except Exception:
                    current_rel = None
                current_requires = current_rel.requires if current_rel else ()
                states = [_State(current_key, current_text, current_requires,
                                 False, 0, None)]
                data = pkg_net(ecosystem, package)
                nets = _net_values(
                    data, ecosystem, current_key, current_text,
                    open_by_pair.get((dep_id, ecosystem, package), ()),
                    day, next_day, criticality)
                for rel in catalog.releases(ecosystem, package):
                    if rel.yanked or rel.version_key <= current_key:
                        continue
                    if not _unary_ok(rel.requires, running_names):
                        continue
                    if ecosystem == "plain":
                        slotkey = ("P", dep_id, ecosystem, package,
                                   rel.version_key)
                    else:
                        slotkey = ("G", ecosystem, package,
                                   rel.version_key)
                    states.append(_State(
                        rel.version_key, rel.version_text, rel.requires,
                        True, nets.get(rel.version_key, 0), slotkey))
                states_by_pkg[package] = states
            if not states_by_pkg:
                continue
            names = sorted(states_by_pkg)
            adj = {name: set() for name in names}
            for package, states in states_by_pkg.items():
                for state in states:
                    for target, _introduced, _fixed in state.requires:
                        if target in running_names and target != package:
                            adj[package].add(target)
                            adj[target].add(package)
            visited = set()
            for start in names:
                if start in visited:
                    continue
                component = []
                stack = [start]
                visited.add(start)
                while stack:
                    node = stack.pop()
                    component.append(node)
                    for other in adj.get(node, ()):
                        if other not in visited:
                            visited.add(other)
                            stack.append(other)
                if not any((dep_id, ecosystem, package) in open_by_pair
                           for package in component):
                    continue
                open_advisories = {}
                for package in component:
                    exposures = open_by_pair.get(
                        (dep_id, ecosystem, package)) or ()
                    if not exposures:
                        continue
                    by_adv = {}
                    for exposure in exposures:
                        adv_id = exposure.get("advisory_id")
                        raw = advisories_raw.get(adv_id)
                        if raw is None:
                            continue
                        try:
                            by_adv[adv_id] = ranges_keys(
                                raw.get("ranges") or (), ecosystem)
                        except Exception:
                            continue
                    if by_adv:
                        open_advisories[package] = by_adv
                if not open_advisories:
                    continue
                options = _component_options_by_exposure(
                    dep_id, ecosystem, component, states_by_pkg, adj,
                    open_advisories)
                if options:
                    variables.append({
                        "deployment_id": dep_id,
                        "ecosystem": ecosystem,
                        "members": tuple(sorted(component)),
                        "options": options,
                    })
    return variables


def _keys_delta(key_counts, old_keys, new_keys):
    if old_keys == new_keys:
        return 0
    added = 0
    removed = 0
    for key in new_keys:
        if key not in old_keys and key_counts.get(key, 0) == 0:
            added += 1
    for key in old_keys:
        if key not in new_keys and key_counts.get(key, 0) == 1:
            removed += 1
    return added - removed


def _apply_option(key_counts, old_keys, new_keys):
    if old_keys == new_keys:
        return
    for key in old_keys:
        if key in new_keys:
            continue
        left = key_counts[key] - 1
        if left:
            key_counts[key] = left
        else:
            del key_counts[key]
    for key in new_keys:
        if key in old_keys:
            continue
        key_counts[key] = key_counts.get(key, 0) + 1


def _greedy_select(variables, slots, mode):
    count = len(variables)
    prepared = []
    for var in variables:
        entries = [(0, frozenset())]
        for opt in var["options"]:
            entries.append((opt["value"], opt["keys"]))
        prepared.append(entries)
    chosen = [0] * count
    key_counts = {}
    used = 0
    total_value = 0
    key_bonus = {}
    if mode == "bundle":
        for entries in prepared:
            for value, keys in entries:
                if value <= 0:
                    continue
                for key in keys:
                    if key[0] == "G":
                        key_bonus[key] = key_bonus.get(key, 0) + value

    while True:
        best = None
        getk = key_counts.get
        for vi in range(count):
            entries = prepared[vi]
            old_index = chosen[vi]
            old_value, old_keys = entries[old_index]
            last = len(entries) if old_index == 0 else old_index
            if last <= 1:
                continue
            if old_index == 0:
                for ni in range(1, last):
                    option_value, new_keys = entries[ni]
                    delta_value = option_value
                    if delta_value <= 0:
                        continue
                    delta_slots = 0
                    for key in new_keys:
                        if getk(key, 0) == 0:
                            delta_slots += 1
                    if used + delta_slots > slots:
                        continue
                    if mode == "ratio":
                        cost = delta_slots if delta_slots > 0 else 0.5
                        score = (delta_value / cost, delta_value,
                                 -delta_slots, -vi, -ni)
                    elif mode == "bundle":
                        bonus = 0
                        if delta_slots > 0:
                            for key in new_keys:
                                if not getk(key):
                                    bonus += key_bonus.get(key, 0)
                        effective = delta_value + 0.5 * bonus
                        score = (effective, -delta_slots, delta_value,
                                 -vi, -ni)
                    else:
                        score = (delta_value, -delta_slots, -vi, -ni)
                    if best is None or score > best[0]:
                        best = (score, vi, ni, delta_value, delta_slots)
            else:
                for ni in range(1, old_index):
                    option_value, new_keys = entries[ni]
                    delta_value = option_value - old_value
                    if delta_value <= 0:
                        continue
                    if new_keys == old_keys:
                        delta_slots = 0
                    else:
                        delta_slots = 0
                        for key in new_keys:
                            if key not in old_keys and getk(key, 0) == 0:
                                delta_slots += 1
                        for key in old_keys:
                            if key not in new_keys and getk(key, 0) == 1:
                                delta_slots -= 1
                    if used + delta_slots > slots:
                        continue
                    if mode == "ratio":
                        cost = delta_slots if delta_slots > 0 else 0.5
                        score = (delta_value / cost, delta_value,
                                 -delta_slots, -vi, -ni)
                    elif mode == "bundle":
                        bonus = 0
                        if delta_slots > 0:
                            for key in new_keys:
                                if key not in old_keys and not getk(key):
                                    bonus += key_bonus.get(key, 0)
                        effective = delta_value + 0.5 * bonus
                        score = (effective, -delta_slots, delta_value,
                                 -vi, -ni)
                    else:
                        score = (delta_value, -delta_slots, -vi, -ni)
                    if best is None or score > best[0]:
                        best = (score, vi, ni, delta_value, delta_slots)
        if best is None:
            break
        _, vi, ni, delta_value, delta_slots = best
        old_keys = prepared[vi][chosen[vi]][1]
        new_keys = prepared[vi][ni][1]
        _apply_option(key_counts, old_keys, new_keys)
        used += delta_slots
        total_value += delta_value
        chosen[vi] = ni
    return chosen, key_counts, used, total_value


def _upgrades_from_choice(variables, chosen):
    upgrades = []
    for index, variable in enumerate(variables):
        option_index = chosen[index]
        if option_index == 0:
            continue
        option = variable["options"][option_index - 1]
        for package, text, _key, _slotkey in option["items"]:
            upgrades.append({
                "deployment_id": variable["deployment_id"],
                "ecosystem": variable["ecosystem"],
                "package": package,
                "version": text,
            })
    upgrades.sort(key=lambda row: (
        row["deployment_id"], row["ecosystem"], row["package"]))
    return upgrades


def _valid_plan(snapshot, catalog, upgrades, save_filter=True):
    if check_rule3(snapshot, catalog, group_upgrades(upgrades)) is not None:
        return False
    used_slots, slot_count = slot_usage(upgrades)
    if slot_count < snapshot["slots"] and rule4_violation(
            snapshot, catalog, upgrades, used_slots, slot_count):
        return False
    return True


def _repair_rule4(snapshot, catalog, upgrades, used_slots, slot_count,
                  grouped):
    """Add closed-compatible bundles until rule 4 holds or slots are full."""
    if slot_count >= snapshot["slots"]:
        return upgrades
    day = snapshot["day"]
    deployments = snapshot["deployments"]
    running_all = snapshot["running"]
    advisories = snapshot["advisories"]
    range_cache = {}
    contexts = {}
    while slot_count < snapshot["slots"]:
        budget = snapshot["slots"] - slot_count
        violating = None
        result_cache = {}
        for exposure in snapshot["exposures"]:
            if exposure.get("accepted"):
                continue
            dep_id = exposure["deployment_id"]
            advisory_id = exposure["advisory_id"]
            ecosystem = exposure["ecosystem"]
            package = exposure["package"]
            deployment = deployments.get(dep_id)
            if deployment is None or deployment.get("frozen") or \
                    day % 7 not in deployment["windows"]:
                continue
            running = (running_all.get(dep_id) or {}).get(ecosystem) or {}
            if package not in running:
                continue
            dep_map = grouped.get(dep_id, {})
            if (ecosystem, package) in dep_map:
                continue
            advisory = advisories.get(advisory_id)
            if advisory is None:
                continue
            ranges_k = range_cache.get(advisory_id)
            if ranges_k is None:
                ranges_k = ranges_keys(advisory["ranges"], ecosystem)
                range_cache[advisory_id] = ranges_k
            cache_key = (dep_id, ecosystem, package, ranges_k)
            cached = result_cache.get(cache_key)
            if cached is not None:
                if cached:
                    violating = (dep_id, ecosystem, package, ranges_k)
                    break
                continue
            ctx_key = (dep_id, ecosystem)
            context = contexts.get(ctx_key)
            if context is None:
                context = DeploymentEcoContext(
                    snapshot, catalog, dep_id, ecosystem, grouped,
                    used_slots, budget)
                contexts[ctx_key] = context
            bundle = context.find_bundle(package, ranges_k, minimize=True)
            result_cache[cache_key] = bundle is not None
            if bundle is not None:
                violating = (dep_id, ecosystem, package, ranges_k, bundle)
                break
        if violating is None:
            break
        if len(violating) == 4:
            # cached hit without bundle; rebuild a fresh context to get one.
            dep_id, ecosystem, package, ranges_k = violating
            context = DeploymentEcoContext(
                snapshot, catalog, dep_id, ecosystem, grouped,
                used_slots, budget)
            bundle = context.find_bundle(package, ranges_k, minimize=True)
            if bundle is None:
                break
        else:
            dep_id, ecosystem, package, ranges_k, bundle = violating
        added = False
        for item in bundle:
            upgrade = {
                "deployment_id": item["deployment_id"],
                "ecosystem": item["ecosystem"],
                "package": item["package"],
                "version": item["version"],
            }
            key = (upgrade["deployment_id"], upgrade["ecosystem"],
                   upgrade["package"])
            if any((u["deployment_id"], u["ecosystem"], u["package"]) == key
                   for u in upgrades):
                continue
            upgrades.append(upgrade)
            added = True
        if not added:
            break
        upgrades.sort(key=lambda row: (
            row["deployment_id"], row["ecosystem"], row["package"]))
        grouped = group_upgrades(upgrades)
        used_slots, slot_count = slot_usage(upgrades)
        contexts = {}
    return upgrades


def plan(snapshot: dict[str, Any]) -> list[dict[str, str]]:
    """Return a valid plan of at most `slots` slots, selected for lower loss."""
    day = int(snapshot.get("day", 0))
    slots = int(snapshot.get("slots", 0))
    if slots <= 0:
        return []
    raw_releases = snapshot.get("releases") or {}
    releases_clean = {}
    for ecosystem, packages in raw_releases.items():
        for package, rows in packages.items():
            clean_rows = []
            for row in rows:
                item = dict(row)
                if "requires" not in item:
                    item["requires"] = []
                clean_rows.append(item)
            releases_clean.setdefault(ecosystem, {})[package] = clean_rows
    catalog = ReleaseCatalog(releases_clean)
    variables = _collect_variables(snapshot, catalog, day)

    candidates = []
    if variables:
        for mode in ("value", "ratio", "bundle"):
            chosen, _kc, _used, _total = _greedy_select(
                variables, slots, mode)
            candidates.append(_upgrades_from_choice(variables, chosen))
    else:
        candidates.append([])

    best = None
    for upgrades in candidates:
        repairs = 0
        while True:
            grouped = group_upgrades(upgrades)
            used_slots, slot_count = slot_usage(upgrades)
            if check_rule3(snapshot, catalog, grouped) is not None:
                upgrades = None
                break
            if slot_count >= slots:
                break
            updated = _repair_rule4(
                snapshot, catalog, upgrades, used_slots, slot_count, grouped)
            if updated == upgrades:
                break
            upgrades = updated
            repairs += 1
            if repairs > 200:
                break
        if upgrades is None:
            continue
        grouped = group_upgrades(upgrades)
        used_slots, slot_count = slot_usage(upgrades)
        if check_rule3(snapshot, catalog, grouped) is not None:
            continue
        if slot_count < slots and rule4_violation(
                snapshot, catalog, upgrades, used_slots, slot_count, grouped):
            continue
        plan_score = _plan_value(snapshot, catalog, upgrades, day)
        if best is None or plan_score > best[0]:
            best = (plan_score, upgrades)
    if best is None:
        # Last-resort valid construction: starting policy reference path.
        from . import planner_ref
        return planner_ref.plan(snapshot)
    return best[1]


def _plan_value(snapshot, catalog, upgrades, day):
    if not upgrades:
        return 0
    deployments = snapshot.get("deployments") or {}
    running = snapshot.get("running") or {}
    advisories_raw = snapshot.get("advisories") or {}
    open_exposures = snapshot.get("exposures") or []
    by_pair = {}
    for exposure in open_exposures:
        if exposure.get("accepted"):
            continue
        pair = (exposure["deployment_id"],
                exposure.get("ecosystem") or "plain",
                exposure.get("package"))
        by_pair.setdefault(pair, []).append(exposure)
    by_dep = {}
    for upgrade in upgrades:
        by_dep.setdefault(upgrade["deployment_id"], []).append(upgrade)
    data_cache = {}
    total = 0
    for dep_id, items in by_dep.items():
        deployment = deployments.get(dep_id) or {}
        windows = deployment.get("windows") or ()
        next_day = _next_eligible_day(
            day, windows, deployment.get("freezes") or ())
        crit = int(deployment.get("criticality", 1))
        dep_running = running.get(dep_id) or {}
        for upgrade in items:
            ecosystem = upgrade["ecosystem"]
            package = upgrade["package"]
            current_text = dep_running.get(ecosystem, {}).get(package)
            target_text = upgrade["version"]
            try:
                current_key = parse_version(current_text, ecosystem)
                target_key = parse_version(target_text, ecosystem)
            except Exception:
                continue
            key = (ecosystem, package)
            data = data_cache.get(key)
            if data is None:
                data = _PkgNetData(
                    ecosystem, package, catalog, advisories_raw)
                data_cache[key] = data
            nets = _net_values(
                data, ecosystem, current_key, current_text,
                by_pair.get((dep_id, ecosystem, package), ()),
                day, next_day, crit)
            total += nets.get(target_key, 0)
    return total
