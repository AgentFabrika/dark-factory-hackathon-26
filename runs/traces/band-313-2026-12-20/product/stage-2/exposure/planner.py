"""Candidate patch-plan decision component for Exposure (stage 2).

Contract agreed with NXCore:

    plan(snapshot: dict) -> list[dict]

Pure, deterministic, no I/O. Returns only the upgrades, each a dict with
exactly the string fields deployment_id, ecosystem, package, version.

Snapshot keys:
  day: int, slots: int
  deployments: {dep_id: {team_id, criticality, windows, frozen, freezes}}
  running: {dep_id: {ecosystem: {package: version}}}
  releases: {ecosystem: {package: [{version, yanked}, ...]}}
  advisories: {advisory_id: {ecosystem, package, ranges, severity,
                             likelihood, published_day, exploited_day}}
  exposures: [{deployment_id, advisory_id, ecosystem, package, version,
               opened_day, fix_by}]

Decision rule: for every deployment windowed on the plan day (not frozen)
and every package it runs with an open exposure closable by a newer
released, non-yanked version in that ecosystem's order, evaluate the
upgrade's net saving over the days until the deployment's next eligible
window (counting frozen days). Plain upgrades take one slot apiece;
upgrades of a wren/heron/crane package to the same released version share
one slot across deployments. Rules 3 and 4 of the specification are
enforced by construction (and the server validates them).
"""

from __future__ import annotations

from bisect import bisect_left, bisect_right
from typing import Any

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


class _PackageData:
    __slots__ = ("ecosystem", "package", "keys", "texts", "n", "usable",
                 "advisories", "adv_index", "masks", "toggles",
                 "toggle_indices")

    def __init__(self, ecosystem: str, package: str, releases, advisory_items):
        raw_releases = (releases.get(ecosystem) or {}).get(package) or []
        all_keys = {}
        usable = {}
        for record in raw_releases:
            if not isinstance(record, dict):
                continue
            text = record.get("version")
            try:
                key = parse_version(text, ecosystem)
            except Exception:
                continue
            if key not in all_keys:
                all_keys[key] = text
            if not record.get("yanked") and key not in usable:
                usable[key] = text
        ordered = sorted(all_keys.items(), key=lambda item: item[0])
        self.ecosystem = ecosystem
        self.package = package
        self.keys = [key for key, _ in ordered]
        self.texts = [text for _, text in ordered]
        self.n = len(self.keys)
        self.usable = usable
        self.advisories = []
        for advisory_id, raw in advisory_items:
            self.advisories.append({
                "id": advisory_id,
                "severity": int(raw.get("severity", 0)),
                "exploited_day": raw.get("exploited_day"),
                "ranges": raw.get("ranges") or (),
            })
        self.adv_index = {item["id"]: index
                          for index, item in enumerate(self.advisories)}
        n = self.n
        keys = self.keys
        toggles = {}
        for j, advisory in enumerate(self.advisories):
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
                if lo < 0:
                    lo = 0
                if hi > n:
                    hi = n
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
        self.toggle_indices = sorted(idx for idx in toggles if idx > 0)


def _collect_pairs(snapshot: dict[str, Any], day: int):
    deployments = snapshot.get("deployments") or {}
    running = snapshot.get("running") or {}
    releases = snapshot.get("releases") or {}
    advisories_raw = snapshot.get("advisories") or {}
    exposures_raw = snapshot.get("exposures") or []

    by_package = {}
    for advisory_id in sorted(advisories_raw):
        raw = advisories_raw[advisory_id]
        ecosystem = raw.get("ecosystem") or "plain"
        package = raw.get("package")
        if package is None:
            continue
        by_package.setdefault((ecosystem, package), []).append(
            (advisory_id, raw))

    open_by_pair = {}
    for exposure in exposures_raw:
        ecosystem = exposure.get("ecosystem") or "plain"
        package = exposure.get("package")
        deployment_id = exposure.get("deployment_id")
        if package is None or deployment_id is None:
            continue
        open_by_pair.setdefault(
            (deployment_id, ecosystem, package), []).append(exposure)

    if not open_by_pair:
        return []

    package_cache = {}

    def package_data(ecosystem, package):
        key = (ecosystem, package)
        data = package_cache.get(key)
        if data is None:
            data = _PackageData(ecosystem, package, releases,
                                by_package.get(key, ()))
            package_cache[key] = data
        return data

    pairs = []
    for (deployment_id, ecosystem, package) in sorted(open_by_pair):
        deployment = deployments.get(deployment_id)
        if not isinstance(deployment, dict):
            continue
        windows = deployment.get("windows") or ()
        if not windows or day % 7 not in {int(w) for w in windows}:
            continue
        if deployment.get("frozen"):
            continue
        dep_running = running.get(deployment_id)
        if not isinstance(dep_running, dict):
            continue
        eco_running = dep_running.get(ecosystem)
        if not isinstance(eco_running, dict):
            continue
        current_text = eco_running.get(package)
        if current_text is None:
            continue
        try:
            current_key = parse_version(current_text, ecosystem)
        except Exception:
            continue
        data = package_data(ecosystem, package)
        if data.n == 0:
            continue
        i0 = bisect_right(data.keys, current_key)
        if i0 >= data.n:
            continue

        criticality = int(deployment.get("criticality", 1))
        next_day = _next_eligible_day(
            day, windows, deployment.get("freezes") or ())

        open_weight = {}
        for exposure in open_by_pair[(deployment_id, ecosystem, package)]:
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
                criticality, advisory["severity"],
                advisory["exploited_day"], fix_by, day, next_day)
            open_weight[j] = open_weight.get(j, 0) + weight
        if not open_weight:
            continue
        open_count = len(open_weight)
        total_open_weight = sum(open_weight.values())

        latent_cost = {}
        for j, advisory in enumerate(data.advisories):
            if j in open_weight:
                continue
            ranges = advisory["ranges"]
            try:
                currently_inside = bool(ranges) and bool(
                    in_ranges(current_text, ranges, ecosystem))
            except Exception:
                currently_inside = False
            if currently_inside:
                # The exposure is open and was not in `open_weight` only
                # because its count is already carried by the mask; it is not
                # a latent exposure.
                continue
            new_fix_by = day + fix_window(advisory["severity"])
            latent_cost[j] = _weight_sum(
                criticality, advisory["severity"],
                advisory["exploited_day"], new_fix_by, day, next_day)

        mask = data.masks[i0]
        open_contained_count = 0
        open_contained_weight = 0
        latent_contained_count = 0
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
                latent_contained_count += 1
                latent_contained_weight += latent_cost.get(j, 0)

        options = []
        usable = data.usable

        pos = bisect_right(data.toggle_indices, i0)
        segment_start = i0
        for idx in data.toggle_indices[pos:]:
            ep = idx - 1
            if ep >= segment_start and open_count - open_contained_count > 0:
                chosen_ep = None
                for candidate_ep in range(segment_start, ep + 1):
                    if data.keys[candidate_ep] in usable and \
                            data.keys[candidate_ep] > current_key:
                        chosen_ep = candidate_ep
                        break
                if chosen_ep is not None:
                    closed_saved = total_open_weight - open_contained_weight
                    net = closed_saved - latent_contained_weight
                    options.append((chosen_ep, net, latent_contained_count,
                                    closed_saved,
                                    usable[data.keys[chosen_ep]]))
            toggled = data.toggles[idx]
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
                        latent_contained_count -= 1
                        latent_contained_weight -= weight
                    else:
                        latent_contained_count += 1
                        latent_contained_weight += weight
            mask ^= data.toggles[idx]
            segment_start = idx
        ep = data.n - 1
        if ep >= segment_start and open_count - open_contained_count > 0:
            chosen_ep = None
            for candidate_ep in range(segment_start, ep + 1):
                if data.keys[candidate_ep] in usable and \
                        data.keys[candidate_ep] > current_key:
                    chosen_ep = candidate_ep
                    break
            if chosen_ep is not None:
                closed_saved = total_open_weight - open_contained_weight
                net = closed_saved - latent_contained_weight
                options.append((chosen_ep, net, latent_contained_count,
                                closed_saved,
                                usable[data.keys[chosen_ep]]))
        if not options:
            continue

        best_index = 0
        best_key = None
        for index, option in enumerate(options):
            key = (option[1], -option[2], option[3], option[0])
            if best_key is None or key > best_key:
                best_key = key
                best_index = index
        pairs.append({
            "deployment_id": deployment_id,
            "ecosystem": ecosystem,
            "package": package,
            "plain": ecosystem == "plain",
            "options": options,
            "best": best_index,
        })
    return pairs


def _solve(pairs, slots: int):
    count = len(pairs)
    if count == 0:
        return {}

    def option_key(pair_index, option_index):
        pair = pairs[pair_index]
        if pair["plain"]:
            return ("P", pair_index)
        return ("G", pair["ecosystem"], pair["package"],
                pair["options"][option_index][0])

    def move_delta(state, pair_index, new_option):
        assigned, key_counts, used = state
        old_option = assigned[pair_index]
        if old_option == new_option:
            return 0, 0
        old_key = None
        old_net = 0
        if old_option >= 0:
            old_key = option_key(pair_index, old_option)
            old_net = pairs[pair_index]["options"][old_option][1]
        new_key = None
        new_net = 0
        if new_option >= 0:
            new_key = option_key(pair_index, new_option)
            new_net = pairs[pair_index]["options"][new_option][1]
        delta_net = new_net - old_net
        delta_slots = 0
        if old_key is not None and old_key != new_key:
            if key_counts.get(old_key, 0) == 1:
                delta_slots -= 1
        if new_key is not None and new_key != old_key:
            if key_counts.get(new_key, 0) == 0:
                delta_slots += 1
        return delta_net, delta_slots

    def apply_move(state, pair_index, new_option):
        assigned, key_counts, used = state
        old_option = assigned[pair_index]
        if old_option == new_option:
            return
        if old_option >= 0:
            old_key = option_key(pair_index, old_option)
            left = key_counts[old_key] - 1
            if left:
                key_counts[old_key] = left
            else:
                del key_counts[old_key]
                used -= 1
        if new_option >= 0:
            new_key = option_key(pair_index, new_option)
            if new_key in key_counts:
                key_counts[new_key] += 1
            else:
                key_counts[new_key] = 1
                used += 1
        assigned[pair_index] = new_option
        state[2] = used

    def copy_state(state):
        return [state[0][:], state[1].copy(), state[2]]

    def all_assigned(assigned):
        for chosen in assigned:
            if chosen < 0:
                return False
        return True

    def is_valid(state):
        assigned, _key_counts, used = state
        if used > slots:
            return False
        if used == slots:
            return True
        return all_assigned(assigned)

    def total_net(state):
        assigned = state[0]
        total = 0
        for pair_index, chosen in enumerate(assigned):
            if chosen >= 0:
                total += pairs[pair_index]["options"][chosen][1]
        return total

    def drop_shared_negatives(state):
        assigned, key_counts, used = state
        if used != slots:
            return
        changed = True
        while changed:
            changed = False
            for pair_index, chosen in enumerate(assigned):
                if chosen < 0:
                    continue
                if pairs[pair_index]["options"][chosen][1] >= 0:
                    continue
                key = option_key(pair_index, chosen)
                if key_counts.get(key, 0) > 1:
                    apply_move(state, pair_index, -1)
                    changed = True

    state = [[-1] * count, {}, 0]

    # Phase 1: greedily take any improving move that fits the slot budget.
    while True:
        assigned, _kc, used = state
        best = None
        for pair_index in range(count):
            options = pairs[pair_index]["options"]
            old_option = assigned[pair_index]
            for option_index in range(len(options)):
                if option_index == old_option:
                    continue
                delta_net, delta_slots = move_delta(
                    state, pair_index, option_index)
                if delta_net <= 0 or used + delta_slots > slots:
                    continue
                priority = (delta_net, -delta_slots, -pair_index,
                            -option_index)
                if best is None or priority > best[0]:
                    best = (priority, pair_index, option_index)
            if old_option >= 0 and options[old_option][1] < 0:
                delta_net, delta_slots = move_delta(state, pair_index, -1)
                if delta_net > 0 and used + delta_slots <= slots:
                    priority = (delta_net, -delta_slots, -pair_index, 1)
                    if best is None or priority > best[0]:
                        best = (priority, pair_index, -1)
        if best is None:
            break
        _, pair_index, option_index = best
        apply_move(state, pair_index, option_index)

    candidates = []
    if is_valid(state):
        candidates.append(copy_state(state))

    # Phase 2a: spend remaining slots on distinct keys.
    def try_fill(base):
        trial = copy_state(base)
        while trial[2] < slots:
            assigned, key_counts, used = trial
            best = None
            for pair_index in range(count):
                options = pairs[pair_index]["options"]
                old_option = assigned[pair_index]
                for option_index in range(len(options)):
                    if option_index == old_option:
                        continue
                    delta_net, delta_slots = move_delta(
                        trial, pair_index, option_index)
                    if delta_slots != 1 or used + 1 > slots:
                        continue
                    priority = (delta_net, -pair_index, -option_index)
                    if best is None or priority > best[0]:
                        best = (priority, pair_index, option_index)
            if best is None:
                break
            _, pair_index, option_index = best
            apply_move(trial, pair_index, option_index)
        if is_valid(trial):
            return trial
        return None

    filled = try_fill(state)
    if filled is not None:
        candidates.append(filled)

    # Phase 2b: cover every closable pair within the slot budget.
    def try_cover(base, prefer_shared):
        trial = copy_state(base)
        while not all_assigned(trial[0]):
            if trial[2] == slots:
                return trial
            assigned, key_counts, used = trial
            best = None
            for pair_index in range(count):
                if assigned[pair_index] >= 0:
                    continue
                options = pairs[pair_index]["options"]
                for option_index in range(len(options)):
                    new_key = option_key(pair_index, option_index)
                    delta_slots = 0 if key_counts.get(new_key, 0) > 0 else 1
                    if used + delta_slots > slots:
                        continue
                    net = options[option_index][1]
                    if prefer_shared:
                        priority = (-delta_slots, net, -pair_index,
                                    -option_index)
                    else:
                        priority = (net, -delta_slots, -pair_index,
                                    -option_index)
                    if best is None or priority > best[0]:
                        best = (priority, pair_index, option_index)
            if best is None:
                break
            _, pair_index, option_index = best
            apply_move(trial, pair_index, option_index)
        if is_valid(trial):
            return trial
        return None

    for prefer_shared in (True, False):
        covered = try_cover(state, prefer_shared)
        if covered is not None:
            candidates.append(covered)

    if not candidates:
        # Last-resort greedy fill.
        trial = copy_state(state)
        while trial[2] < slots and not all_assigned(trial[0]):
            assigned, key_counts, used = trial
            best = None
            for pair_index in range(count):
                if assigned[pair_index] >= 0:
                    continue
                options = pairs[pair_index]["options"]
                for option_index in range(len(options)):
                    new_key = option_key(pair_index, option_index)
                    delta_slots = 0 if key_counts.get(new_key, 0) > 0 else 1
                    if used + delta_slots > slots:
                        continue
                    priority = (options[option_index][1], -delta_slots,
                                -pair_index, -option_index)
                    if best is None or priority > best[0]:
                        best = (priority, pair_index, option_index)
            if best is None:
                break
            _, pair_index, option_index = best
            apply_move(trial, pair_index, option_index)
        candidates.append(trial)

    # Bundle-aware greedy alternative: select whole shared-slot groups at once,
    # which captures sharing value that single-pair greedy can miss.
    def bundle_candidate():
        trial = [[-1] * count, {}, 0]
        while trial[2] < slots:
            used_keys = set(trial[1].keys())
            best = None
            # each option key is an action; assign every unassigned pair that
            # gains positive net from that key
            action_pairs = {}
            for pair_index in range(count):
                if trial[0][pair_index] >= 0:
                    continue
                assigned, key_counts, used = trial
                for option_index in range(len(pairs[pair_index]["options"])):
                    net = pairs[pair_index]["options"][option_index][1]
                    if net <= 0:
                        continue
                    key = option_key(pair_index, option_index)
                    action_pairs.setdefault(key, []).append(
                        (pair_index, option_index, net))
            for key, entries in action_pairs.items():
                cost = 0 if key in used_keys else 1
                if trial[2] + cost > slots:
                    continue
                gain = sum(net for _, _, net in entries)
                priority = (gain, -cost, tuple(-e[0] for e in entries))
                if best is None or priority > best[0]:
                    best = (priority, entries)
            if best is None:
                break
            for pair_index, option_index, _net in best[1]:
                apply_move(trial, pair_index, option_index)
        # if spare slots remain and some closable pairs are unassigned, fill
        # using the same fallback logic as try_fill/cover
        if trial[2] < slots and not all_assigned(trial[0]):
            while trial[2] < slots:
                assigned, key_counts, used = trial
                move = None
                for pair_index in range(count):
                    if assigned[pair_index] >= 0:
                        continue
                    for option_index, option in enumerate(
                            pairs[pair_index]["options"]):
                        key = option_key(pair_index, option_index)
                        cost = 0 if key_counts.get(key, 0) > 0 else 1
                        if used + cost > slots:
                            continue
                        priority = (option[1], -cost, -pair_index,
                                    -option_index)
                        if move is None or priority > move[0]:
                            move = (priority, pair_index, option_index)
                if move is None:
                    break
                _, pair_index, option_index = move
                apply_move(trial, pair_index, option_index)
        return trial if is_valid(trial) else None

    bundled = bundle_candidate()
    if bundled is not None:
        candidates.append(bundled)

    best_state = None
    best_value = None
    for candidate in candidates:
        drop_shared_negatives(candidate)
        if not is_valid(candidate):
            continue
        value = total_net(candidate)
        if best_value is None or value > best_value:
            best_value = value
            best_state = candidate
    if best_state is None:
        return {}

    state = best_state

    # Local improvement of the valid assignment.
    while True:
        assigned, key_counts, used = state
        assigned_count = sum(1 for chosen in assigned if chosen >= 0)
        best_move = None
        for pair_index in range(count):
            options = pairs[pair_index]["options"]
            old_option = assigned[pair_index]
            candidates_new = list(range(len(options)))
            if old_option >= 0:
                candidates_new.append(-1)
            for new_option in candidates_new:
                if new_option == old_option:
                    continue
                delta_net, delta_slots = move_delta(
                    state, pair_index, new_option)
                if delta_net <= 0:
                    continue
                new_used = used + delta_slots
                if new_used > slots or new_used < 0:
                    continue
                if new_used == slots:
                    valid = True
                else:
                    if new_option < 0:
                        valid = False
                    elif old_option < 0:
                        valid = assigned_count + 1 == count
                    else:
                        valid = assigned_count == count
                if not valid:
                    continue
                priority = (delta_net, -delta_slots, -pair_index,
                            -new_option)
                if best_move is None or priority > best_move[0]:
                    best_move = (priority, pair_index, new_option)
        if best_move is not None:
            _, pair_index, new_option = best_move
            apply_move(state, pair_index, new_option)
            continue

        # Swap an assigned pair for an unassigned one when that improves the
        # objective and keeps the plan valid.
        neg_assigned = [i for i in range(count)
                        if assigned[i] >= 0
                        and pairs[i]["options"][assigned[i]][1] < 0]
        pos_unassigned = []
        for i in range(count):
            if assigned[i] >= 0:
                continue
            for option_index, option in enumerate(pairs[i]["options"]):
                if option[1] > 0:
                    pos_unassigned.append((i, option_index))
        swap_done = False
        for p_neg in neg_assigned:
            if assigned[p_neg] < 0:
                continue
            old_net = pairs[p_neg]["options"][assigned[p_neg]][1]
            for p_pos, o_pos in pos_unassigned:
                if assigned[p_pos] >= 0:
                    continue
                new_net = pairs[p_pos]["options"][o_pos][1]
                if new_net <= old_net:
                    continue
                trial = copy_state(state)
                apply_move(trial, p_neg, -1)
                apply_move(trial, p_pos, o_pos)
                if is_valid(trial) and total_net(trial) > total_net(state):
                    state = trial
                    swap_done = True
                    break
            if swap_done:
                break
        if not swap_done:
            break

    result = []
    assigned = state[0]
    for pair_index, chosen in enumerate(assigned):
        if chosen < 0:
            continue
        pair = pairs[pair_index]
        option = pair["options"][chosen]
        result.append({
            "deployment_id": pair["deployment_id"],
            "ecosystem": pair["ecosystem"],
            "package": pair["package"],
            "version": option[4],
        })
    result.sort(key=lambda row: (
        row["deployment_id"], row["ecosystem"], row["package"]))
    return result


def plan(snapshot: dict[str, Any]) -> list[dict[str, str]]:
    """Return a valid plan of at most `slots` slots, selected for lower loss."""
    day = int(snapshot.get("day", 0))
    slots = int(snapshot.get("slots", 0))
    if slots <= 0:
        return []
    pairs = _collect_pairs(snapshot, day)
    if not pairs:
        return []
    return _solve(pairs, slots)
