"""Decision policy for POST /plans (stage-2)."""
from __future__ import annotations

import heapq
from functools import lru_cache

from .versions import ECOSYSTEMS, parse_version, version_in_ranges

BANDS = ((90, 7), (70, 30), (40, 90), (0, 180))


def _fix_by(opened_day, severity):
    for floor, days in BANDS:
        if severity >= floor:
            return opened_day + days
    return opened_day + 180


@lru_cache(maxsize=65536)
def _at(ecosystem, text):
    return parse_version(ecosystem, text)


def _canon_pkg(ecosystem, package):
    if ecosystem is None:
        ecosystem = "plain"
    return (ecosystem, package)


def _pkg_from_key(key):
    if isinstance(key, tuple) and len(key) == 2:
        return (key[0], key[1])
    if isinstance(key, dict):
        return (key.get("ecosystem", "plain"), key["package"])
    if isinstance(key, str):
        if "/" in key:
            eco, name = key.split("/", 1)
            if eco in ECOSYSTEMS:
                return (eco, name)
        return ("plain", key)
    raise ValueError("bad package key")


def _normalize_deployment_packages(raw):
    result = {}
    if isinstance(raw, dict):
        # Could be mapping ecosystem -> {package: version} or package key -> version.
        eco_nested = raw and all(
            isinstance(k, str) and k in ECOSYSTEMS and isinstance(v, dict)
            for k, v in raw.items())
        if eco_nested:
            for eco, packages in raw.items():
                for name, version in packages.items():
                    result[(eco, name)] = version
            return result
        for key, value in raw.items():
            pkg = _pkg_from_key(key)
            if isinstance(value, dict) and "version" in value:
                if "ecosystem" in value:
                    pkg = (value["ecosystem"], value.get("package", pkg[1]))
                value = value["version"]
            result[pkg] = value
        return result
    for item in raw or ():
        if isinstance(item, dict):
            result[(item.get("ecosystem", "plain"), item["package"])] = item["version"]
    return result


def _normalize_releases(raw):
    result = {}
    if isinstance(raw, dict):
        eco_nested = raw and all(
            isinstance(k, str) and k in ECOSYSTEMS and isinstance(v, dict)
            for k, v in raw.items())
        if eco_nested:
            for eco, packages in raw.items():
                for name, versions in packages.items():
                    if isinstance(versions, dict):
                        versions = versions.get("versions", ())
                    result[(eco, name)] = list(versions)
            return result
        for key, value in raw.items():
            pkg = _pkg_from_key(key)
            if isinstance(value, dict):
                value = value.get("versions", ())
            if isinstance(value, list) and value and isinstance(value[0], dict):
                value = [item.get("version") for item in value]
            result[pkg] = list(value)
        return result
    for item in raw or ():
        if isinstance(item, dict):
            pkg = (item.get("ecosystem", "plain"), item["package"])
            result.setdefault(pkg, []).append(item["version"])
    return result


def _normalize_yanks(raw):
    """Return set of ((ecosystem, package), version_key)."""
    result = set()
    for item in raw or ():
        if isinstance(item, dict):
            eco = item.get("ecosystem", "plain")
            pkg = (eco, item.get("package"))
            version = item.get("version")
        elif isinstance(item, tuple) and len(item) == 3:
            pkg = (item[0], item[1])
            eco = pkg[0]
            version = item[2]
        elif isinstance(item, tuple) and len(item) == 2:
            pkg = _pkg_from_key(item[0])
            eco, _ = pkg
            version = item[1]
        else:
            continue
        if version is None:
            continue
        try:
            key = _at(eco, version)
        except ValueError:
            continue
        result.add((pkg, key))
    return result


def _freeze_set(snapshot, day):
    frozen = set()
    for dep_id in snapshot.get("frozen_deployments", ()) or ():
        if isinstance(dep_id, str):
            frozen.add(dep_id)
    for item in snapshot.get("freezes", ()) or ():
        try:
            dep_id = item["deployment_id"]
            start = item.get("from", day)
            until = item.get("until", day)
        except (TypeError, KeyError):
            continue
        if start <= day <= until:
            frozen.add(dep_id)
    return frozen


def _union_ranges(ecosystem, ranges):
    intervals = []
    for rng in ranges:
        lo = _at(ecosystem, rng["introduced"]) if rng.get("introduced") is not None else None
        hi = _at(ecosystem, rng["fixed"]) if rng.get("fixed") is not None else None
        if lo is not None and hi is not None and lo >= hi:
            continue
        intervals.append((lo, hi))
    intervals.sort(key=lambda iv: (iv[0] is not None, iv[0] or ()))
    merged = []
    for lo, hi in intervals:
        if not merged:
            merged.append([lo, hi])
            continue
        prev_lo, prev_hi = merged[-1]
        if prev_hi is None or lo is None or lo <= prev_hi:
            if prev_hi is None:
                continue
            if hi is None or hi > prev_hi:
                merged[-1][1] = hi
        else:
            merged.append([lo, hi])
    return tuple((lo, hi) for lo, hi in merged)


def _derive_exposures(day, deployments, advisories):
    derived = []
    by_pkg = {}
    for adv in advisories:
        eco = adv.get("ecosystem", "plain")
        by_pkg.setdefault((eco, adv["package"]), []).append(adv)
    for dep in deployments:
        packages = _normalize_deployment_packages(dep.get("packages", {}))
        for pkg, ver in packages.items():
            eco = pkg[0]
            for adv in by_pkg.get(pkg, ()):
                if not version_in_ranges(eco, ver, adv["ranges"]):
                    continue
                derived.append({
                    "deployment_id": dep["deployment_id"],
                    "advisory_id": adv["advisory_id"],
                    "ecosystem": eco,
                    "package": pkg[1],
                    "version": ver,
                    "opened_day": day,
                    "fix_by": _fix_by(day, adv["severity"]),
                })
    return derived


def make_plan(snapshot):
    """Return the upgrades for the day's plan; see stage-2 spec."""
    day = snapshot.get("day", 0)
    slots = snapshot.get("slots", 0)
    if not isinstance(slots, int) or slots <= 0:
        return []

    deployments_raw = snapshot.get("deployments", ())
    active = {}
    frozen = _freeze_set(snapshot, day)
    day_mod = day % 7
    for dep in deployments_raw:
        dep_id = dep["deployment_id"]
        if dep_id in frozen or day_mod not in dep["windows"]:
            continue
        packages = _normalize_deployment_packages(dep.get("packages", {}))
        active[dep_id] = {
            "criticality": dep["criticality"],
            "packages": packages,
        }

    advisories_raw = snapshot.get("advisories", ())
    advisories = {}
    union_ids = {}
    union_by_id = []
    for adv in advisories_raw:
        eco = adv.get("ecosystem", "plain")
        union = _union_ranges(eco, adv["ranges"])
        uid = union_ids.get((eco, union))
        if uid is None:
            uid = len(union_by_id)
            union_ids[(eco, union)] = uid
            union_by_id.append(union)
        advisories[adv["advisory_id"]] = {
            "ecosystem": eco,
            "package": (eco, adv["package"]),
            "uid": uid,
            "severity": adv["severity"],
            "exploited_day": adv.get("exploited_day"),
        }

    releases = {}
    for pkg, versions in _normalize_releases(snapshot.get("releases", {})).items():
        eco = pkg[0]
        parsed = sorted((_at(eco, v), v) for v in versions)
        deduped = []
        seen = set()
        for key, text in parsed:
            if key in seen:
                continue
            seen.add(key)
            deduped.append((key, text))
        releases[pkg] = deduped
    yanked = _normalize_yanks(snapshot.get("yanks", ()))
    for pkg in list(releases):
        if any(y_pkg == pkg for y_pkg, _ in yanked):
            releases[pkg] = [(key, text) for key, text in releases[pkg]
                             if (pkg, key) not in yanked]

    exposures = snapshot.get("exposures")
    if exposures is None:
        exposures = _derive_exposures(day, deployments_raw, advisories_raw)

    # Collect weighted open exposures by (deployment, package).
    pair_exposures = {}
    for exp in exposures:
        dep_id = exp.get("deployment_id")
        dep = active.get(dep_id)
        if dep is None:
            continue
        adv_id = exp.get("advisory_id")
        adv = advisories.get(adv_id)
        if adv is None:
            continue
        eco = exp.get("ecosystem") or adv["ecosystem"]
        name = exp.get("package") or adv["package"][1]
        pkg = (eco, name)
        if adv["package"] != pkg:
            continue
        if pkg not in dep["packages"]:
            continue
        weight = dep["criticality"] * adv["severity"]
        exploited_day = adv["exploited_day"]
        if exploited_day is not None and exploited_day <= day:
            weight *= 10
        try:
            fix_by = exp["fix_by"]
        except KeyError:
            fix_by = _fix_by(exp["opened_day"], adv["severity"])
        if day > fix_by:
            weight *= 5
        adv_uid = adv["uid"]
        combo = (adv_uid, weight)
        combos = pair_exposures.setdefault((dep_id, pkg), {})
        combos[combo] = combos.get(combo, 0) + 1

    # For each pair, compute the closed weight/count for every newer, non-yanked
    # released version. Exposures with identical advisory range unions and weights
    # are interchangeable and are processed once as a counted contribution.
    best_by_pair = {}
    pkg_version_entries = {}  # pkg -> version_text -> {dep_id: (weight, count)}
    for (dep_id, pkg), combos in pair_exposures.items():
        dep = active[dep_id]
        eco = pkg[0]
        candidates = releases.get(pkg, ())
        running_text = dep["packages"][pkg]
        running_key = _at(eco, running_text)
        newer = [(key, text) for key, text in candidates if key > running_key]
        if not newer:
            continue
        total_w = 0
        total_c = 0
        active_in_w = 0
        active_in_c = 0
        events = {}
        for (uid, weight), count in combos.items():
            total_w += weight * count
            total_c += count
            for lo, hi in union_by_id[uid]:
                if lo is None:
                    active_in_w += weight * count
                    active_in_c += count
                else:
                    cell = events.get(lo)
                    if cell is None:
                        events[lo] = [weight * count, count]
                    else:
                        cell[0] += weight * count
                        cell[1] += count
                if hi is not None:
                    cell = events.get(hi)
                    if cell is None:
                        events[hi] = [-weight * count, -count]
                    else:
                        cell[0] -= weight * count
                        cell[1] -= count
        ordered_events = sorted(events.items(), key=lambda item: item[0])
        ev_at = 0
        n_events = len(ordered_events)
        for cand_key, cand_text in newer:
            while ev_at < n_events and ordered_events[ev_at][0] <= cand_key:
                delta = ordered_events[ev_at][1]
                active_in_w += delta[0]
                active_in_c += delta[1]
                ev_at += 1
            closed_w = total_w - active_in_w
            closed_c = total_c - active_in_c
            if closed_c <= 0:
                continue
            score = (closed_w, closed_c, cand_key, cand_text)
            prev = best_by_pair.get((dep_id, pkg))
            if prev is None or score > prev[0]:
                best_by_pair[(dep_id, pkg)] = (score, cand_text)
            if eco != "plain":
                pkg_version_entries.setdefault(pkg, {}).setdefault(cand_text, {})[dep_id] = (closed_w, closed_c)

    # Heap of positive-weight slot choices.
    heap = []
    seq = 0
    plain_units = []
    for (dep_id, pkg), entry in best_by_pair.items():
        if pkg[0] != "plain":
            continue
        closed_w, closed_c, _key, text = entry[0]
        plain_units.append((dep_id, pkg, text, closed_w, closed_c))
        if closed_w > 0:
            seq += 1
            heapq.heappush(heap, (-closed_w, 0, dep_id, pkg[0], pkg[1], text,
                                  "p", (dep_id, pkg, text)))
    for pkg, versions in pkg_version_entries.items():
        for text, entries in versions.items():
            gain = sum(w for w, _ in entries.values())
            if gain > 0:
                seq += 1
                heapq.heappush(heap, (-gain, 1, "", pkg[0], pkg[1], text,
                                      "n", (pkg, text)))

    best_w = {}
    selected_versions = {}
    plain_selected = {}
    used_units = 0
    while heap and used_units < slots:
        item = heapq.heappop(heap)
        neg_gain, kind_code, _, _, _, _, _, payload = item[:8]
        kind = kind_code
        if kind == 0:
            dep_id, pkg, text = payload
            if (dep_id, pkg) in plain_selected:
                continue
            plain_selected[(dep_id, pkg)] = text
            used_units += 1
            continue
        pkg, text = payload
        entries = pkg_version_entries.get(pkg, {}).get(text)
        if not entries:
            continue
        cur_best = best_w.get(pkg, {})
        gain = 0
        for dep_id, (w, _c) in entries.items():
            if w > cur_best.get(dep_id, 0):
                gain += w - cur_best.get(dep_id, 0)
        if gain <= 0:
            continue
        if gain != -neg_gain:
            seq += 1
            heapq.heappush(heap, (-gain, 1, "", pkg[0], pkg[1], text,
                                  "n", (pkg, text)))
            continue
        # Select version for this package (one slot).
        selected_versions.setdefault(pkg, set()).add(text)
        used_units += 1
        for dep_id, (w, _c) in entries.items():
            if w > cur_best.get(dep_id, 0):
                cur_best[dep_id] = w
        best_w[pkg] = cur_best

    # Emit upgrades: plain directly; non-plain each deployment picks its best
    # selected version (if it closes an exposure).
    upgrades = {}
    for (dep_id, pkg), text in plain_selected.items():
        upgrades[(dep_id, pkg)] = text
    for pkg, versions in selected_versions.items():
        for dep_id in active:
            if (dep_id, pkg) in upgrades:
                continue
            best = None
            for text in versions:
                pair_entry = pkg_version_entries.get(pkg, {}).get(text, {}).get(dep_id)
                if not pair_entry or pair_entry[1] <= 0:
                    continue
                score = (pair_entry[0], pair_entry[1], _at(pkg[0], text), text)
                if best is None or score > best[0]:
                    best = (score, text)
            if best is not None:
                upgrades[(dep_id, pkg)] = best[1]

    def actual_slot_cost():
        plain_count = sum(1 for (_, pkg) in upgrades if pkg[0] == "plain")
        shared = set()
        for (_, pkg), text in upgrades.items():
            if pkg[0] != "plain":
                shared.add((pkg, text))
        return plain_count + len(shared)

    # Fill unused slots when further allowed upgrades would close open exposures.
    guard = 0
    while actual_slot_cost() < slots and guard <= len(best_by_pair) + slots:
        guard += 1
        best_candidate = None
        for (dep_id, pkg), entry in best_by_pair.items():
            if (dep_id, pkg) in upgrades:
                continue
            eco = pkg[0]
            text = entry[1]
            if eco == "plain":
                inc = 1
            else:
                emitted = any((d, p) in upgrades and t == text for (d, p), t in upgrades.items()
                              if p == pkg)
                inc = 0 if emitted else 1
            if actual_slot_cost() + inc > slots:
                continue
            score = (-inc, entry[0][0], entry[0][1], dep_id, pkg[0], pkg[1])
            if best_candidate is None or score > best_candidate[0]:
                best_candidate = (score, pkg, text, entry)
        if best_candidate is None:
            break
        _, pkg, text, entry = best_candidate
        if pkg[0] == "plain":
            ups = []
            for (d, p), e in best_by_pair.items():
                if p == pkg and (d, p) not in upgrades and e[1] == text:
                    ups.append((d, p, text))
            # pick best eligible pair for this version
            eligible = sorted(ups, key=lambda row: (-best_by_pair[(row[0], row[1])][0][0], row[0]))
            if not eligible:
                break
            d, p, t = eligible[0]
            upgrades[(d, p)] = t
        else:
            # Add this version for all un-upgraded deployments where it closes exposure.
            added = False
            for d, (w, c) in pkg_version_entries.get(pkg, {}).get(text, {}).items():
                if c > 0 and (d, pkg) not in upgrades:
                    upgrades[(d, pkg)] = text
                    added = True
            if not added:
                break

    result = []
    for (dep_id, pkg), text in upgrades.items():
        result.append({"deployment_id": dep_id, "ecosystem": pkg[0],
                       "package": pkg[1], "version": text})
    result.sort(key=lambda row: (row["deployment_id"], row["ecosystem"], row["package"]))
    return result
