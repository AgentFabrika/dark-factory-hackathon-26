"""Decision policy for POST /plans (stage 3)."""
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
        withdrawn = adv.get("withdrawn_day")
        if withdrawn is not None and withdrawn <= day:
            continue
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


def _make_plan_stage2(snapshot):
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
        withdrawn = adv.get("withdrawn_day")
        if withdrawn is not None and withdrawn <= day:
            continue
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
        if exp.get("accepted_until") is not None:
            continue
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


# --- stage 3: release requirements and dependency-aware plans -------------------------

def _collect_requirements(snapshot):
    """Return {(eco, package): {version_key: ((dep_key, lo, hi), ...)}} for non-empty needs."""
    req_lookup = {}

    def add(eco, pkg, version_text, raw_reqs):
        if not isinstance(eco, str) or eco not in ECOSYSTEMS:
            return
        if not isinstance(pkg, str) or not isinstance(version_text, str):
            return
        if not isinstance(raw_reqs, list) or not raw_reqs:
            return
        try:
            vkey = _at(eco, version_text)
        except (ValueError, TypeError):
            return
        parsed = []
        for item in raw_reqs:
            if not isinstance(item, dict):
                continue
            dep_name = item.get("package")
            rng = item.get("range")
            if not isinstance(dep_name, str) or not isinstance(rng, dict):
                continue
            try:
                intro = rng.get("introduced")
                fixed = rng.get("fixed")
                lo = _at(eco, intro) if intro is not None else None
                hi = _at(eco, fixed) if fixed is not None else None
            except (ValueError, TypeError):
                continue
            parsed.append(((eco, dep_name), lo, hi))
        if parsed:
            req_lookup.setdefault((eco, pkg), {})[vkey] = tuple(parsed)

    raw = snapshot.get("requires")
    if isinstance(raw, dict):
        for eco, val in raw.items():
            if eco in ECOSYSTEMS and isinstance(val, dict):
                for pkg, versions in val.items():
                    if isinstance(versions, dict):
                        for version_text, reqs in versions.items():
                            if isinstance(reqs, dict):
                                reqs = reqs.get("requires", reqs.get("requirements"))
                            add(eco, pkg, version_text, reqs)
                    elif isinstance(versions, list):
                        for item in versions:
                            if isinstance(item, dict) and "version" in item:
                                add(eco, pkg, item["version"], item.get("requires"))
            elif isinstance(eco, str) and "/" in eco and isinstance(val, dict):
                pkg_key = _pkg_from_key(eco)
                for version_text, reqs in val.items():
                    if isinstance(reqs, dict):
                        reqs = reqs.get("requires", reqs.get("requirements"))
                    add(pkg_key[0], pkg_key[1], version_text, reqs)
            elif isinstance(val, list):
                for item in val:
                    if isinstance(item, dict) and "package" in item and "version" in item:
                        add(item.get("ecosystem", "plain"), item["package"],
                            item["version"], item.get("requires"))
    elif isinstance(raw, list):
        for item in raw:
            if isinstance(item, dict) and "package" in item and "version" in item:
                add(item.get("ecosystem", "plain"), item["package"],
                    item["version"], item.get("requires"))
    rel_raw = snapshot.get("releases")
    if isinstance(rel_raw, dict):
        for eco, val in rel_raw.items():
            if eco in ECOSYSTEMS and isinstance(val, dict):
                for pkg, versions in val.items():
                    if isinstance(versions, list):
                        for item in versions:
                            if isinstance(item, dict) and "version" in item:
                                add(eco, pkg, item["version"], item.get("requires"))
    return req_lookup


def _holds_range(vkey, lo, hi):
    if lo is not None and vkey < lo:
        return False
    if hi is not None and vkey >= hi:
        return False
    return True


def _holds_ranges(vkey, ranges):
    for lo, hi in ranges:
        if lo is not None and vkey < lo:
            continue
        if hi is not None and vkey >= hi:
            continue
        return True
    return False


def _make_plan_stage3(snapshot, req_lookup):
    day = snapshot.get("day", 0)
    slots = snapshot.get("slots", 0)
    if not isinstance(slots, int) or slots <= 0:
        return []
    frozen = _freeze_set(snapshot, day)
    day_mod = day % 7

    # Active deployments, keyed by (ecosystem, package).
    active = {}
    for dep in snapshot.get("deployments", ()) or ():
        dep_id = dep["deployment_id"]
        if dep_id in frozen or day_mod not in dep.get("windows", ()):
            continue
        packages = _normalize_deployment_packages(dep.get("packages", {}))
        base_text = {}
        base_key = {}
        for pkg_key, text in packages.items():
            try:
                base_text[pkg_key] = text
                base_key[pkg_key] = _at(pkg_key[0], text)
            except (ValueError, TypeError):
                continue
        order = tuple(sorted(base_text))
        base_reqs_by_dep = {}
        order_pos = {}
        for pos, key in enumerate(order):
            order_pos[key] = pos
            rmap = req_lookup.get(key)
            if not rmap:
                continue
            needs = rmap.get(base_key.get(key))
            if not needs:
                continue
            for dep_key, lo, hi in needs:
                base_reqs_by_dep.setdefault(dep_key, []).append((key, lo, hi))
        active[dep_id] = {
            "criticality": dep.get("criticality", 0),
            "base_text": base_text,
            "base_key": base_key,
            "order": order,
            "order_pos": order_pos,
            "base_reqs_by_dep": base_reqs_by_dep,
        }

    releases = {}
    releases_vk = {}
    for pkg_key, versions in _normalize_releases(snapshot.get("releases", {})).items():
        parsed = []
        seen = set()
        text_vk = {}
        for text in versions:
            try:
                vk = _at(pkg_key[0], text)
            except (ValueError, TypeError):
                continue
            text_vk[text] = vk
            if vk in seen:
                continue
            seen.add(vk)
            parsed.append((vk, text))
        parsed.sort(key=lambda row: row[0])
        releases[pkg_key] = parsed
        releases_vk[pkg_key] = text_vk

    advisories = {}
    advisories_by_pkg = {}
    for adv in snapshot.get("advisories", ()) or ():
        withdrawn = adv.get("withdrawn_day")
        if withdrawn is not None and withdrawn <= day:
            continue
        adv_id = adv.get("advisory_id")
        eco = adv.get("ecosystem", "plain")
        pkg_key = (eco, adv.get("package"))
        parsed_ranges = []
        for rng in adv.get("ranges", ()) or ():
            try:
                intro = rng.get("introduced")
                fixed = rng.get("fixed")
                lo = _at(eco, intro) if intro is not None else None
                hi = _at(eco, fixed) if fixed is not None else None
            except (ValueError, TypeError):
                continue
            parsed_ranges.append((lo, hi))
        sev = adv.get("severity", 0)
        exploited = adv.get("exploited_day")
        info = {
            "advisory_id": adv_id,
            "pkg": pkg_key,
            "ranges": tuple(parsed_ranges),
            "severity": sev,
            "exploited_day": exploited,
            "open_base_weight": sev * (10 if exploited is not None and
                                       exploited <= day else 1),
        }
        advisories[adv_id] = info
        advisories_by_pkg.setdefault(pkg_key, []).append(info)

    exposures_raw = snapshot.get("exposures")
    if exposures_raw is None:
        exposures_raw = _derive_exposures(
            day, snapshot.get("deployments", ()), snapshot.get("advisories", ()))

    exp_by_dep_key = {}
    exp_map = {}
    active_get = active.get
    advisories_get = advisories.get
    pair_cache = {}
    at = _at
    _missing = object()
    for exp in exposures_raw:
        if exp.get("accepted_until") is not None:
            continue
        dep_id = exp.get("deployment_id")
        dep = active_get(dep_id)
        if dep is None:
            continue
        adv_id = exp.get("advisory_id")
        adv = advisories_get(adv_id)
        if adv is None:
            continue
        adv_pkg = adv["pkg"]
        eco = exp.get("ecosystem") or adv_pkg[0]
        pkg_name = exp.get("package") or adv_pkg[1]
        if eco == adv_pkg[0] and pkg_name == adv_pkg[1]:
            pkg_key = adv_pkg
        else:
            pkg_key = (eco, pkg_name)
        base_text = dep["base_text"]
        base_value = base_text.get(pkg_key, _missing)
        if base_value is _missing:
            continue
        text = exp.get("version") or base_value
        if text == base_value:
            vkey = dep["base_key"][pkg_key]
        else:
            try:
                vkey = at(eco, text)
            except (ValueError, TypeError):
                vkey = dep["base_key"][pkg_key]
        sev = adv["severity"]
        fix_by = exp.get("fix_by")
        if fix_by is None:
            opened = exp.get("opened_day", day)
            fix_by = opened + (7 if sev >= 90 else 30 if sev >= 70 else
                               90 if sev >= 40 else 180)
        weight = dep["criticality"] * sev
        exploited = adv["exploited_day"]
        if exploited is not None and exploited <= day:
            weight *= 10
        if day > fix_by:
            weight *= 5
        dep_pairs = pair_cache.get(dep_id)
        if dep_pairs is None:
            dep_pairs = {}
            pair_cache[dep_id] = dep_pairs
        pair_key = dep_pairs.get(pkg_key)
        if pair_key is None:
            pair_key = (dep_id, pkg_key)
            dep_pairs[pkg_key] = pair_key
        bucket = exp_by_dep_key.get(pair_key)
        if bucket is None:
            bucket = []
            exp_by_dep_key[pair_key] = bucket
            emap = {}
            exp_map[pair_key] = emap
        else:
            emap = exp_map[pair_key]
        bucket.append((weight, adv_id, vkey))
        emap[adv_id] = weight

    effect_cache = {}

    def effect(pkg_key, base_key, target_key):
        ck = (pkg_key, base_key, target_key)
        cached = effect_cache.get(ck)
        if cached is not None:
            return cached
        closed = []
        opened = []
        for adv in advisories_by_pkg.get(pkg_key, ()):
            old_in = _holds_ranges(base_key, adv["ranges"])
            new_in = _holds_ranges(target_key, adv["ranges"])
            if old_in and not new_in:
                closed.append(adv["advisory_id"])
            elif new_in and not old_in:
                opened.append(adv["advisory_id"])
        result = (tuple(closed), tuple(opened))
        effect_cache[ck] = result
        return result

    gain_cache = {}

    def net_gain(dep_id, pkg_key, target_text):
        dep = active[dep_id]
        try:
            target_key = _at(pkg_key[0], target_text)
        except (ValueError, TypeError):
            return 0, 0
        ck = (dep_id, pkg_key, target_key)
        cached = gain_cache.get(ck)
        if cached is not None:
            return cached
        base_key = dep["base_key"].get(pkg_key)
        if base_key is None:
            gain_cache[ck] = (0, 0)
            return (0, 0)
        closed_ids, opened_ids = effect(pkg_key, base_key, target_key)
        emap = exp_map.get((dep_id, pkg_key), {})
        closed_weight = 0
        for aid in closed_ids:
            row = emap.get(aid)
            if row is not None:
                closed_weight += row
        opened_weight = 0
        crit = dep["criticality"]
        for aid in opened_ids:
            adv = advisories[aid]
            weight = crit * adv["severity"]
            if adv["exploited_day"] is not None and adv["exploited_day"] <= day:
                weight *= 10
            opened_weight += weight
        result = (closed_weight - opened_weight, closed_weight)
        gain_cache[ck] = result
        return result

    selected_info = {}

    def version_key(key, text):
        vkmap = releases_vk.get(key)
        if vkmap is not None:
            vk = vkmap.get(text)
            if vk is not None:
                return vk
        try:
            return _at(key[0], text)
        except (ValueError, TypeError):
            return None

    def note_selected(dep_id, key, text):
        info = selected_info.get(dep_id)
        if info is None:
            info = {"vk": {}, "req_rev": {}}
            selected_info[dep_id] = info
        vk = version_key(key, text)
        info["vk"][key] = vk
        rmap = req_lookup.get(key)
        if rmap and vk is not None:
            needs = rmap.get(vk)
            if needs:
                rev = info["req_rev"]
                for dep_key, _lo, _hi in needs:
                    rev.setdefault(dep_key, []).append(key)

    def compat_delta(dep_id, existing, delta):
        if not existing and not delta:
            return None
        dep = active[dep_id]
        base_key = dep["base_key"]
        order_pos = dep["order_pos"]
        base_reqs_by_dep = dep["base_reqs_by_dep"]
        delta_list = list(delta.items()) if isinstance(delta, dict) else list(delta)
        delta_vk = {}
        moved_delta = set()
        bad_pos = None
        result = None
        for key, text in delta_list:
            moved_delta.add(key)
            pos = order_pos.get(key)
            if pos is None:
                continue
            vk = version_key(key, text)
            if vk is None:
                if bad_pos is None or pos < bad_pos:
                    bad_pos = pos
                    result = (key, None, None, None)
                continue
            if vk <= base_key[key]:
                if bad_pos is None or pos < bad_pos:
                    bad_pos = pos
                    result = (key, None, None, None)
                continue
            delta_vk[key] = vk
        if result is not None:
            return result
        info = selected_info.get(dep_id)
        existing_vk = info["vk"] if info is not None else {}
        reverse_reqs = info["req_rev"] if info is not None else {}
        affected = set()
        for key, vk in delta_vk.items():
            rmap = req_lookup.get(key)
            if rmap and rmap.get(vk):
                affected.add(key)
        for key in moved_delta:
            holders = reverse_reqs.get(key)
            if holders:
                affected.update(holders)
            for holder_key, _lo, _hi in base_reqs_by_dep.get(key, ()):
                if holder_key not in existing and holder_key not in moved_delta:
                    affected.add(holder_key)
        if not affected:
            return None
        for holder_key in sorted(affected, key=order_pos.__getitem__):
            if holder_key in delta_vk:
                holder_vk = delta_vk[holder_key]
                moved_holder = True
            elif holder_key in existing:
                holder_vk = existing_vk.get(holder_key)
                if holder_vk is None:
                    holder_vk = version_key(holder_key, existing[holder_key])
                moved_holder = True
            else:
                holder_vk = base_key[holder_key]
                moved_holder = False
            needs = req_lookup.get(holder_key, {}).get(holder_vk, ())
            if not needs:
                continue
            for dep_key, lo, hi in needs:
                if not moved_holder and dep_key not in moved_delta:
                    continue
                if dep_key in delta_vk:
                    dvk = delta_vk[dep_key]
                elif dep_key in existing:
                    dvk = existing_vk.get(dep_key)
                    if dvk is None:
                        dvk = version_key(dep_key, existing[dep_key])
                else:
                    dvk = base_key.get(dep_key)
                if dvk is None or not _holds_range(dvk, lo, hi):
                    return (holder_key, dep_key, lo, hi)
        return None

    def extra_slot_cost(extra, shared_keys):
        inc = 0
        for key, text in extra.items():
            if key[0] == "plain":
                inc += 1
                continue
            try:
                vk = _at(key[0], text)
            except (ValueError, TypeError):
                inc += 1
                continue
            if (key, vk) not in shared_keys:
                inc += 1
        return inc

    def find_closure(dep_id, start_key, start_text, existing, plain_count,
                     shared_keys, node_limit):
        dep = active[dep_id]
        if start_key in existing:
            return None
        base_text = dep["base_text"]
        base_key = dep["base_key"]
        if start_key not in base_text:
            return None
        try:
            start_vk = _at(start_key[0], start_text)
        except (ValueError, TypeError):
            return None
        if start_vk <= base_key[start_key]:
            return None
        current_cost = plain_count + len(shared_keys)
        locked = set(existing)
        seen = set()
        nodes = [0]

        def rec(extra):
            nodes[0] += 1
            if node_limit is not None and nodes[0] > node_limit:
                return None
            state = frozenset(extra.items())
            if state in seen:
                return None
            seen.add(state)
            if current_cost + extra_slot_cost(extra, shared_keys) > slots:
                return None
            problem = compat_delta(dep_id, existing, extra)
            if problem is None:
                return dict(extra)
            holder_key, dep_key, lo, hi = problem
            if dep_key is None:
                return None
            options = []
            if dep_key in base_text and dep_key not in locked and dep_key not in extra:
                for vk, text in releases.get(dep_key, ()):
                    if vk > base_key[dep_key] and _holds_range(vk, lo, hi):
                        options.append((dep_key, text))
            if holder_key in base_text and holder_key not in locked \
                    and holder_key not in extra:
                for vk, text in releases.get(holder_key, ()):
                    if vk > base_key[holder_key]:
                        options.append((holder_key, text))
            for key, text in options:
                new_extra = dict(extra)
                new_extra[key] = text
                found = rec(new_extra)
                if found is not None:
                    return found
            return None

        return rec({start_key: start_text})

    template_cache = {}

    def effect_template(pkg_key, base_key):
        tkey = (pkg_key, base_key)
        tpl = template_cache.get(tkey)
        if tpl is not None:
            return tpl
        advs = advisories_by_pkg.get(pkg_key, ())
        old_flags = [(adv, _holds_ranges(base_key, adv["ranges"]))
                     for adv in advs]
        tpl = {}
        for vk, _text in releases.get(pkg_key, ()):
            if vk <= base_key:
                continue
            closed = []
            opened_sum = 0
            for adv, old_in in old_flags:
                new_in = _holds_ranges(vk, adv["ranges"])
                if old_in and not new_in:
                    closed.append(adv["advisory_id"])
                elif new_in and not old_in:
                    opened_sum += adv["open_base_weight"]
            tpl[vk] = (tuple(closed), opened_sum)
        template_cache[tkey] = tpl
        return tpl

    # Candidate compatible upgrade bundles for every exposed deployment package.
    offers = {}
    if slots > 0:
        keys_by_dep = {}
        for dep_id, pkg_key in exp_by_dep_key:
            keys_by_dep.setdefault(dep_id, []).append(pkg_key)
        for dep_id in sorted(keys_by_dep):
            dep = active[dep_id]
            for pkg_key in sorted(set(keys_by_dep[dep_id])):
                base_key = dep["base_key"].get(pkg_key)
                if base_key is None:
                    continue
                emap = exp_map.get((dep_id, pkg_key), {})
                crit = dep["criticality"]
                tpl = effect_template(pkg_key, base_key)
                candidates = []
                for vk, text in releases.get(pkg_key, ()):
                    if vk <= base_key:
                        continue
                    closed_ids, opened_base_sum = tpl[vk]
                    closed_weight = 0
                    for aid in closed_ids:
                        row = emap.get(aid)
                        if row is not None:
                            closed_weight += row
                    if closed_weight > 0:
                        candidates.append((closed_weight - crit * opened_base_sum,
                                           vk, text))
                candidates.sort(key=lambda row: (-row[0], row[1]))
                for _gain0, _vk, text in candidates:
                    extra = find_closure(dep_id, pkg_key, text, {}, 0, set(),
                                         node_limit=2000)
                    if extra is None:
                        continue
                    total_gain = 0
                    for key, target in extra.items():
                        g, _cw = net_gain(dep_id, key, target)
                        total_gain += g
                    if total_gain <= 0:
                        continue
                    ident = (dep_id, frozenset(extra.items()))
                    previous = offers.get(ident)
                    if previous is None or total_gain > previous["gain"]:
                        offers[ident] = {"dep": dep_id, "upgrades": dict(extra),
                                         "gain": total_gain}
                    break

    offer_list = list(offers.values())
    n_offers = len(offer_list)
    offer_dep = []
    offer_items = []
    offers_by_key = {}
    offers_by_slot = {}
    for idx, offer in enumerate(offer_list):
        dep_id = offer["dep"]
        offer_dep.append(dep_id)
        items = []
        for key, text in offer["upgrades"].items():
            is_plain = key[0] == "plain"
            slot_key = None
            if not is_plain:
                try:
                    slot_key = (key, _at(key[0], text))
                except (ValueError, TypeError):
                    slot_key = None
            item_gain = net_gain(dep_id, key, text)[0]
            items.append((key, text, is_plain, slot_key, item_gain))
            offers_by_key.setdefault((dep_id, key), []).append(idx)
            if slot_key is not None:
                offers_by_slot.setdefault(slot_key, []).append(idx)
        offer_items.append(tuple(items))

    req_pkg_targets = {}
    req_pkg_reverse = {}
    for pkg_key, vmap in req_lookup.items():
        targets = set()
        for needs in vmap.values():
            for dep_key, _lo, _hi in needs:
                targets.add(dep_key)
        if targets:
            req_pkg_targets[pkg_key] = targets
            for dep_key in targets:
                req_pkg_reverse.setdefault(dep_key, set()).add(pkg_key)

    dep_upgrades = {}
    dep_version = {}
    plain_count = 0
    shared_keys = set()
    offer_gen = [0] * n_offers
    offer_state = [None] * n_offers
    offer_dead = [False] * n_offers
    offer_depver = [-1] * n_offers
    offer_static = [None] * n_offers
    heap = []

    def evaluate_offer(idx):
        if offer_dead[idx]:
            offer_state[idx] = None
            return
        dep_id = offer_dep[idx]
        ver = dep_version.get(dep_id, 0)
        if offer_depver[idx] != ver:
            existing = dep_upgrades.get(dep_id, {})
            new_entries = []
            new_plain = 0
            slot_candidates = []
            gain_new = 0
            for key, text, is_plain, slot_key, item_gain in offer_items[idx]:
                current = existing.get(key)
                if current is not None:
                    if current != text:
                        offer_dead[idx] = True
                        offer_state[idx] = None
                        return
                    continue
                new_entries.append((key, text))
                gain_new += item_gain
                if is_plain:
                    new_plain += 1
                elif slot_key is not None:
                    slot_candidates.append(slot_key)
            if not new_entries:
                offer_dead[idx] = True
                offer_state[idx] = None
                return
            ok = compat_delta(dep_id, existing, new_entries) is None
            if not ok or gain_new <= 0:
                offer_static[idx] = (None, None, None, gain_new, False)
                offer_depver[idx] = ver
                offer_state[idx] = None
                return
            offer_static[idx] = (new_entries, new_plain, slot_candidates,
                                 gain_new, True)
            offer_depver[idx] = ver
        static = offer_static[idx]
        if static is None or not static[4]:
            offer_state[idx] = None
            return
        new_entries, new_plain, slot_candidates, gain_new, _ok = static
        new_slot_keys = [sk for sk in slot_candidates if sk not in shared_keys]
        inc = new_plain + len(new_slot_keys)
        ratio = gain_new if inc == 0 else gain_new / inc
        zero_flag = 1 if inc == 0 else 0
        tie = (dep_id, tuple(sorted(new_entries)))
        score_key = (-zero_flag, -ratio, -gain_new, len(new_entries),
                     tie[0], tie[1], idx)
        offer_state[idx] = (score_key, inc, new_entries, new_plain,
                            tuple(new_slot_keys))
        offer_gen[idx] += 1
        heapq.heappush(heap, (score_key, offer_gen[idx], idx))

    for idx in range(n_offers):
        evaluate_offer(idx)

    # Greedy selection of positive-gain bundles by slot efficiency.
    while heap:
        while heap:
            score_key, gen, idx = heap[0]
            if gen != offer_gen[idx] or offer_state[idx] is None:
                heapq.heappop(heap)
                continue
            state = offer_state[idx]
            inc = state[1]
            if plain_count + len(shared_keys) + inc > slots:
                heapq.heappop(heap)
                continue
            heapq.heappop(heap)
            break
        else:
            break
        _score_key, inc, new_entries, new_plain, new_slot_keys = state
        dep_id = offer_dep[idx]
        target_map = dep_upgrades.setdefault(dep_id, {})
        for key, text in new_entries:
            target_map[key] = text
            note_selected(dep_id, key, text)
        plain_count += new_plain
        shared_keys.update(new_slot_keys)
        dep_version[dep_id] = dep_version.get(dep_id, 0) + 1
        dirty = set()
        for key, _text in new_entries:
            for didx in offers_by_key.get((dep_id, key), ()):
                if not offer_dead[didx]:
                    dirty.add(didx)
            for okey in req_pkg_targets.get(key, ()):
                for didx in offers_by_key.get((dep_id, okey), ()):
                    if not offer_dead[didx]:
                        dirty.add(didx)
            for hkey in req_pkg_reverse.get(key, ()):
                for didx in offers_by_key.get((dep_id, hkey), ()):
                    if not offer_dead[didx]:
                        dirty.add(didx)
        for slot_key in new_slot_keys:
            for didx in offers_by_slot.get(slot_key, ()):
                if not offer_dead[didx]:
                    dirty.add(didx)
        for didx in dirty:
            evaluate_offer(didx)

    # Rule 4: fill remaining slots with any dependency-closed upgrade set that
    # closes a still-unhandled open exposure.
    rows = None
    while plain_count + len(shared_keys) < slots:
        if rows is None:
            rows = []
            for (dep_id, pkg_key), entries in exp_by_dep_key.items():
                if pkg_key in dep_upgrades.get(dep_id, ()):
                    continue
                for entry in entries:
                    rows.append((-entry[0], dep_id, entry[1], pkg_key, entry))
            rows.sort(key=lambda row: (row[0], row[1], row[2]))
        added = False
        for _negw, dep_id, adv_id, pkg_key, entry in rows:
            existing = dep_upgrades.get(dep_id, {})
            if pkg_key in existing:
                continue
            adv = advisories.get(adv_id)
            if adv is None:
                continue
            targets = []
            for vk, text in releases.get(pkg_key, ()):
                if vk > entry[2] and not _holds_ranges(vk, adv["ranges"]):
                    targets.append((vk, text))
            if not targets:
                continue
            chosen_extra = None
            for _vk, text in targets:
                extra = find_closure(dep_id, pkg_key, text, existing, plain_count,
                                     shared_keys, None)
                if extra is not None:
                    chosen_extra = extra
                    break
            if chosen_extra is None:
                continue
            new_entries = [(k, t) for k, t in chosen_extra.items() if k not in existing]
            if not new_entries:
                continue
            inc_plain = 0
            new_sk = set()
            for key, text in new_entries:
                if key[0] == "plain":
                    inc_plain += 1
                else:
                    try:
                        vk = _at(key[0], text)
                    except (ValueError, TypeError):
                        continue
                    slot_key = (key, vk)
                    if slot_key not in shared_keys:
                        new_sk.add(slot_key)
            if plain_count + len(shared_keys) + inc_plain + len(new_sk) > slots:
                continue
            target_map = dep_upgrades.setdefault(dep_id, {})
            for key, text in new_entries:
                target_map[key] = text
                note_selected(dep_id, key, text)
            dep_version[dep_id] = dep_version.get(dep_id, 0) + 1
            plain_count += inc_plain
            shared_keys.update(new_sk)
            added = True
            break
        if not added:
            break

    result = []
    for dep_id, ups in dep_upgrades.items():
        for pkg_key, text in ups.items():
            result.append({"deployment_id": dep_id, "ecosystem": pkg_key[0],
                           "package": pkg_key[1], "version": text})
    result.sort(key=lambda row: (row["deployment_id"], row["ecosystem"], row["package"]))
    return result


def make_plan(snapshot):
    """Return the upgrades for the day's plan; see stage-3 spec."""
    req_lookup = _collect_requirements(snapshot)
    if not req_lookup:
        return _make_plan_stage2(snapshot)
    return _make_plan_stage3(snapshot, req_lookup)
