"""Exposure stage-2 plan decision policy.

Pure, deterministic, standard-library only.  `build_plan(snapshot)` receives the
JSON-serialisable snapshot of stage-2/INTERFACE.md and returns the upgrade list for
the day's plan, valid under stage 2's rules (ecosystem versions, shared slots for
non-plain package+version groups, yanked releases, freezes).
"""

from __future__ import annotations

import re
from functools import lru_cache

HORIZON_DAYS = 7
GAP_OFFSET = 11

_N = r"(?:0|[1-9][0-9]{0,8})"
_PLAIN = re.compile(rf"({_N})\.({_N})\.({_N})")
_WREN = re.compile(rf"({_N})\.({_N})\.({_N})(?:-([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?"
                   r"(?:\+[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?")
_HERON = re.compile(rf"(?:({_N})!)?({_N}(?:\.{_N}){{0,4}})"
                    rf"(?:(a|b|rc)({_N})|\.(post|dev)({_N}))?")
_CRANE = re.compile(rf"(?:({_N}):)?([0-9][0-9A-Za-z.+~]*)(?:-([0-9A-Za-z.+~]+))?")
_HERON_RANK = {"dev": 0, "a": 1, "b": 2, "rc": 3, None: 4, "post": 5}


@lru_cache(maxsize=None)
def _order(ecosystem: str, text: str):
    if ecosystem == "plain":
        found = _PLAIN.fullmatch(text)
        if not found:
            raise ValueError(text)
        return tuple(int(x) for x in found.groups())
    if ecosystem == "wren":
        found = _WREN.fullmatch(text)
        if not found:
            raise ValueError(text)
        core = tuple(int(x) for x in found.groups()[:3])
        pre = found[4]
        if pre is None:
            return core, 1, ()
        ids = []
        for ident in pre.split("."):
            if ident.isdigit():
                if not re.fullmatch(_N, ident):
                    raise ValueError(text)
                ids.append((1, int(ident)))
            else:
                ids.append((0, ident))
        return core, 0, tuple(ids)
    if ecosystem == "heron":
        found = _HERON.fullmatch(text)
        if not found:
            raise ValueError(text)
        epoch, release, pre, pre_n, other, other_n = found.groups()
        nums = [int(x) for x in release.split(".")]
        while nums and nums[-1] == 0:
            nums.pop()
        kind, num = (pre, pre_n) if pre else (other, other_n)
        return int(epoch or 0), tuple(nums), _HERON_RANK[kind], int(num or 0)
    if ecosystem == "crane":
        found = _CRANE.fullmatch(text)
        if not found or re.search(r"[0-9]{10}", text):
            raise ValueError(text)
        epoch, upstream, revision = found.groups()
        return int(epoch or 0), _crane_part(upstream), _crane_part(revision or "0")
    raise ValueError(ecosystem)


def _char_weight(ch: str) -> int:
    if ch == "~":
        return -1
    if ch == ".":
        return 300
    if ch == "+":
        return 301
    return ord(ch)


def _crane_part(text: str):
    runs = []
    for letters, digits in re.findall(r"([^0-9]*)([0-9]*)", text):
        if not letters and not digits:
            continue
        runs.append((tuple(_char_weight(c) for c in letters) + (0,),
                     int(digits) if digits else 0))
    runs.append(((0,), 0))
    return tuple(runs)


def _inside(tv, ranges) -> bool:
    for intro, fixed in ranges:
        if intro is not None and tv < intro:
            continue
        if fixed is not None and tv >= fixed:
            continue
        return True
    return False


def _fix_by(opened_day: int, severity: int) -> int:
    if severity >= 90:
        return opened_day + 7
    if severity >= 70:
        return opened_day + 30
    if severity >= 40:
        return opened_day + 90
    return opened_day + 180


def _key_of(ecosystem: str, package: str) -> str:
    return f"{ecosystem}/{package}"


def _split_key(key: str):
    eco, pkg = key.split("/", 1)
    return eco, pkg


def _exposure_value(crit: int, adv: dict, day: int, due: int) -> int:
    """Exposure weight summed over the maintenance horizon, with future exploit
    likelihood counted as a small expected premium on later days."""
    total = 0.0
    explo = adv["exploited_day"]
    sev = adv["severity"]
    p = adv["likelihood"] / 1000.0
    for t in range(day, day + HORIZON_DAYS):
        mult = 10 if explo is not None and explo <= t else 1
        if t > due:
            mult *= 5
        w = crit * sev * mult
        if explo is None and p > 0 and t > day:
            w *= 1.0 + p
        total += w
    return int(round(total))


def _normalize(snapshot: dict):
    day = snapshot["day"]
    slots = snapshot["slots"]
    frozen_summary = set(snapshot.get("frozen_deployments") or ())
    freezes = snapshot.get("freezes") or ()
    freeze_intervals: dict[str, list] = {}
    for f in freezes:
        if isinstance(f, dict) and "deployment_id" in f:
            freeze_intervals.setdefault(f["deployment_id"], []).append(
                (f.get("from", f.get("from_day", 0)), f.get("until", 0)))

    dep_rows = snapshot.get("deployments") or ()
    deps = {}
    for d in sorted(dep_rows, key=lambda row: row["deployment_id"]):
        dep_id = d["deployment_id"]
        frozen = bool(d.get("frozen")) or dep_id in frozen_summary or any(
            frm <= day <= until for frm, until in freeze_intervals.get(dep_id, ()))
        packages = {}
        for row in d.get("packages") or ():
            eco = row.get("ecosystem", "plain")
            packages[_key_of(eco, row["package"])] = row["version"]
        windows = set(d["windows"])
        gap = 1
        if day % 7 in windows:
            while gap < 7 and ((day + gap) % 7) not in windows:
                gap += 1
        deps[dep_id] = {
            "deployment_id": dep_id, "team_id": d.get("team_id"),
            "criticality": d["criticality"], "windows": windows,
            "packages": packages, "frozen": frozen, "gap": gap,
        }

    # releases / yanks
    released: dict[str, list[str]] = {}
    yanked_markers: dict[str, list[str]] = {}

    def add_release(eco, package, version, yanked=False):
        key = _key_of(eco, package)
        values = released.setdefault(key, [])
        ov = _order(eco, version)
        if not any(_order(eco, v) == ov for v in values):
            values.append(version)
        if yanked:
            yanked_markers.setdefault(key, []).append(version)

    raw = snapshot.get("releases")
    if isinstance(raw, list) and raw:
        for row in raw:
            if not isinstance(row, dict):
                continue
            eco = row.get("ecosystem", "plain")
            version = row["version"]
            yanked = bool(row.get("yanked")) or row.get("yanked_day") is not None
            add_release(eco, row["package"], version, yanked)
    elif isinstance(raw, dict):
        for package, vals in raw.items():
            if not isinstance(vals, list):
                continue
            for row in vals:
                if isinstance(row, dict):
                    add_release("plain", package, row["version"], False)
                else:
                    add_release("plain", package, row, False)
    if not released:
        grouped = snapshot.get("releases_by_package")
        if isinstance(grouped, dict):
            for k, rows in grouped.items():
                if isinstance(rows, list):
                    if "/" in k:
                        eco, package = _split_key(k)
                        entries = [(eco, package, rows)]
                    else:
                        entries = [("plain", k, rows)]
                    for eco, package, vals in entries:
                        for row in vals:
                            if isinstance(row, dict):
                                v = row["version"]
                                yanked = bool(row.get("yanked")) or \
                                    row.get("yanked_day") is not None
                                add_release(eco, package, v, yanked)
                            else:
                                add_release(eco, package, row, False)
                elif isinstance(rows, dict):
                    eco = k
                    if "/" in k and any("/" in p for p in rows):
                        for flat_key, vals in rows.items():
                            if not isinstance(vals, list):
                                continue
                            flat_eco, package = _split_key(flat_key)
                            for row in vals:
                                if isinstance(row, dict):
                                    v = row["version"]
                                    yanked = bool(row.get("yanked")) or \
                                        row.get("yanked_day") is not None
                                    add_release(flat_eco, package, v, yanked)
                                else:
                                    add_release(flat_eco, package, row, False)
                    else:
                        for package, vals in rows.items():
                            if not isinstance(vals, list):
                                continue
                            for row in vals:
                                if isinstance(row, dict):
                                    v = row["version"]
                                    yanked = bool(row.get("yanked")) or \
                                        row.get("yanked_day") is not None
                                    add_release(eco, package, v, yanked)
                                else:
                                    add_release(eco, package, row, False)
    for y in snapshot.get("yanks") or ():
        if isinstance(y, dict):
            eco = y.get("ecosystem", "plain")
            yanked_markers.setdefault(_key_of(eco, y["package"]), []).append(y["version"])
    for y in snapshot.get("yanked_releases") or ():
        if isinstance(y, dict):
            eco = y.get("ecosystem", "plain")
            yanked_markers.setdefault(_key_of(eco, y["package"]), []).append(y["version"])
    targets = {}
    for key, values in released.items():
        eco, _ = _split_key(key)
        yorders = {_order(eco, y) for y in yanked_markers.get(key, ())}
        clean = []
        seen = set()
        for v in values:
            ov = _order(eco, v)
            if ov in yorders or ov in seen:
                continue
            seen.add(ov)
            clean.append(v)
        clean.sort(key=lambda v: _order(eco, v))
        targets[key] = clean

    # advisories
    adv_rows = snapshot.get("advisories")
    if not isinstance(adv_rows, list):
        adv_rows = []
        grouped = snapshot.get("advisories_by_package")
        if isinstance(grouped, dict):
            for k, rows in grouped.items():
                if isinstance(rows, dict):
                    for package, vals in rows.items():
                        for a in vals or ():
                            b = dict(a)
                            b.setdefault("ecosystem", k)
                            b.setdefault("package", package)
                            adv_rows.append(b)
                elif isinstance(rows, list):
                    for a in rows:
                        b = dict(a)
                        if "/" in k:
                            eco, package = _split_key(k)
                            b.setdefault("ecosystem", eco)
                            b.setdefault("package", package)
                        adv_rows.append(b)
    advisories_by_key: dict[str, list[dict]] = {}
    for a in adv_rows:
        if not isinstance(a, dict):
            continue
        eco = a.get("ecosystem", "plain")
        key = _key_of(eco, a["package"])
        ranges = []
        for r in a.get("ranges") or ():
            intro = r.get("introduced")
            fixed = r.get("fixed")
            ranges.append((_order(eco, intro) if intro is not None else None,
                           _order(eco, fixed) if fixed is not None else None))
        advisories_by_key.setdefault(key, []).append({
            "id": a["advisory_id"], "ranges": tuple(ranges),
            "severity": a["severity"], "likelihood": a["likelihood"],
            "exploited_day": a.get("exploited_day"),
            "published_day": a.get("published_day", day),
        })
    for rows in advisories_by_key.values():
        rows.sort(key=lambda r: r["id"])

    open_by_unit: dict[tuple[str, str], list[dict]] = {}
    for e in snapshot.get("open_exposures") or ():
        dep = deps.get(e["deployment_id"])
        if dep is None or dep["frozen"] or day % 7 not in dep["windows"]:
            continue
        eco = e.get("ecosystem", "plain")
        key = _key_of(eco, e["package"])
        open_by_unit.setdefault((e["deployment_id"], key), []).append(e)
    return day, slots, deps, targets, advisories_by_key, open_by_unit


class _Day:
    def __init__(self, snapshot: dict):
        (self.day, self.slots, self.deps, self.targets, self.advisories_by_key,
         self.open_by_unit) = _normalize(snapshot)
        self.unit_cache = {}

    def unit(self, dep_id: str, key: str):
        cached = self.unit_cache.get((dep_id, key))
        if cached is not None or (dep_id, key) in self.unit_cache:
            return cached
        dep = self.deps[dep_id]
        eco, package = _split_key(key)
        running = dep["packages"].get(key)
        if running is None:
            self.unit_cache[(dep_id, key)] = None
            return None
        cur_o = _order(eco, running)
        cand = [(_order(eco, v), v) for v in self.targets.get(key, ())
                if _order(eco, v) > cur_o]
        if not cand:
            self.unit_cache[(dep_id, key)] = None
            return None
        exps = self.open_by_unit.get((dep_id, key), ())
        exp_by_adv = {e["advisory_id"]: e for e in exps}
        crit = dep["criticality"]
        info = []
        closable = False
        for adv in self.advisories_by_key.get(key, ()):
            cur_in = _inside(cur_o, adv["ranges"])
            if cur_in:
                exp = exp_by_adv.get(adv["id"])
                due = exp["fix_by"] if exp else _fix_by(self.day, adv["severity"])
                if any(not _inside(tv, adv["ranges"]) for tv, _ in cand):
                    closable = True
            else:
                due = _fix_by(self.day, adv["severity"])
            val = _exposure_value(crit, adv, self.day, due)
            info.append((adv["ranges"], cur_in, val))
        net_cache = {}

        def net_for(tv):
            if tv in net_cache:
                return net_cache[tv]
            val = 0
            for ranges, cur_in, weight in info:
                v_in = _inside(tv, ranges)
                if cur_in and not v_in:
                    val += weight
                elif not cur_in and v_in:
                    val -= weight
            net_cache[tv] = val
            return val

        best_net = None
        best = None
        for tv, text in cand:
            val = net_for(tv)
            if best_net is None or val > best_net or (val == best_net and tv > best[0]):
                best_net = val
                best = (tv, text)
        changed = 0
        for ranges, cur_in, _weight in info:
            v_in = _inside(best[0], ranges)
            if cur_in != v_in:
                changed += 1 if cur_in else -1
        gap = dep["gap"]
        rec = {
            "dep_id": dep_id, "key": key, "eco": eco, "pkg": package,
            "running": running, "cur_o": cur_o, "cand": cand,
            "net_for": net_for, "closable": closable,
            "best_net": best_net, "best_o": best[0], "best_version": best[1],
            "gap": gap, "changed": changed,
            "score": best_net * (gap + GAP_OFFSET),
            "secondary": gap * changed,
        }
        self.unit_cache[(dep_id, key)] = rec
        return rec


def build_plan(snapshot: dict) -> list[dict]:
    day = snapshot["day"]
    slots = snapshot["slots"]
    if slots <= 0:
        return []
    st = _Day(snapshot)
    plain_units = []
    nonplain_units_by_key: dict[str, list] = {}
    for dep_id, key in sorted(st.open_by_unit, key=lambda t: (t[0], t[1])):
        unit = st.unit(dep_id, key)
        if unit is None:
            continue
        if unit["eco"] == "plain":
            plain_units.append(unit)
        else:
            nonplain_units_by_key.setdefault(key, []).append(unit)

    chosen_units = {}
    chosen_groups_list: dict[str, list[tuple]] = {}
    claimed = set()
    cost = 0

    def add_upgrade(u, text):
        chosen_units[(u["dep_id"], u["key"])] = {
            "deployment_id": u["dep_id"], "ecosystem": u["eco"],
            "package": u["pkg"], "version": text}
        claimed.add((u["dep_id"], u["key"]))

    def best_group(key, units):
        cand_versions = {}
        for u in units:
            for tv, text in u["cand"]:
                cand_versions.setdefault(tv, text)
        best_profit = None
        best_choice = None
        for tv, text in sorted(cand_versions.items()):
            profit = 0
            joining = []
            for u in units:
                if (u["dep_id"], u["key"]) in claimed or tv <= u["cur_o"]:
                    continue
                net = u["net_for"](tv)
                if net > 0:
                    profit += net * (u["gap"] + GAP_OFFSET)
                    joining.append((u, text))
            if best_profit is None or profit > best_profit or (
                    profit == best_profit and best_choice is not None
                    and tv > best_choice[0]):
                best_profit = profit
                best_choice = (tv, text, joining)
        if best_choice is None:
            return None
        tv, text, joining = best_choice
        return {"kind": "group", "profit": best_profit, "key": key, "tv": tv,
                "version": text, "units": joining, "tie": (1, key, tv)}

    plain_sorted = sorted(
        [u for u in plain_units if u["score"] > 0
         and (u["dep_id"], u["key"]) not in claimed],
        key=lambda u: (-u["score"], -u["secondary"], u["dep_id"], u["pkg"]))
    plain_ptr = 0

    while cost < slots:
        while plain_ptr < len(plain_sorted) and (
                plain_sorted[plain_ptr]["dep_id"],
                plain_sorted[plain_ptr]["key"]) in chosen_units:
            plain_ptr += 1
        plain_opt = None
        if plain_ptr < len(plain_sorted):
            u = plain_sorted[plain_ptr]
            plain_opt = {"kind": "plain", "profit": u["score"], "unit": u,
                         "tie": (0, u["dep_id"], u["eco"], u["pkg"])}
        best_group_opt = None
        for key in sorted(nonplain_units_by_key):
            if chosen_groups_list.get(key):
                continue
            units = [u for u in nonplain_units_by_key[key]
                     if (u["dep_id"], u["key"]) not in chosen_units]
            if not units:
                continue
            go = best_group(key, units)
            if go is None:
                continue
            if best_group_opt is None or go["profit"] > best_group_opt["profit"] or (
                    go["profit"] == best_group_opt["profit"]
                    and (go["key"], go["tv"]) > (best_group_opt["key"],
                                                 best_group_opt["tv"])):
                best_group_opt = go
        option = None
        if plain_opt is not None and (best_group_opt is None or
                                      plain_opt["profit"] >= best_group_opt["profit"]):
            option = plain_opt
        elif best_group_opt is not None:
            option = best_group_opt
        if option is None or option["profit"] <= 0:
            break
        if option["kind"] == "plain":
            u = option["unit"]
            add_upgrade(u, u["best_version"])
            cost += 1
            plain_ptr += 1
        else:
            key = option["key"]
            chosen_groups_list.setdefault(key, []).append(
                (option["tv"], option["version"]))
            for u, text in option["units"]:
                add_upgrade(u, text)
            cost += 1
            # Free zero-cost joins: move other eligible deployments of the same
            # package to the group version when that opens no known exposure.
            for dep_id in sorted(st.deps):
                dep = st.deps[dep_id]
                if dep["frozen"] or day % 7 not in dep["windows"]:
                    continue
                if key not in dep["packages"] or (dep_id, key) in chosen_units:
                    continue
                u = st.unit(dep_id, key)
                if u is None or option["tv"] <= u["cur_o"]:
                    continue
                if u["net_for"](option["tv"]) >= 0:
                    add_upgrade(u, option["version"])

    # Rule 4 and spare-slot handling for cases with fewer positive options than slots.
    if cost < slots:
        all_units = list(plain_units)
        for key in sorted(nonplain_units_by_key):
            all_units.extend(nonplain_units_by_key[key])
        closable_units = [u for u in all_units
                          if u["closable"] and (u["dep_id"], u["key"]) not in chosen_units]
        remaining = []
        for u in closable_units:
            groups = chosen_groups_list.get(u["key"], ())
            valid = [(tv, text) for tv, text in groups if tv > u["cur_o"]]
            if valid:
                tv, text = max(valid, key=lambda g: (u["net_for"](g[0]), g[0]))
                add_upgrade(u, text)
            else:
                remaining.append(u)
        remaining.sort(key=lambda u: (-u["score"], -u["secondary"],
                                      u["dep_id"], u["eco"], u["pkg"]))
        for u in remaining:
            if cost >= slots:
                break
            if (u["dep_id"], u["key"]) in chosen_units:
                continue
            if u["eco"] == "plain":
                add_upgrade(u, u["best_version"])
                cost += 1
            else:
                groups = chosen_groups_list.get(u["key"], ())
                valid = [(tv, text) for tv, text in groups if tv > u["cur_o"]]
                if valid:
                    tv, text = max(valid, key=lambda g: (u["net_for"](g[0]), g[0]))
                    add_upgrade(u, text)
                    continue
                chosen_groups_list.setdefault(u["key"], []).append(
                    (u["best_o"], u["best_version"]))
                add_upgrade(u, u["best_version"])
                cost += 1
                for other in remaining:
                    if cost >= slots:
                        break
                    if other is u or (other["dep_id"], other["key"]) in chosen_units:
                        continue
                    if other["key"] == u["key"] and u["best_o"] > other["cur_o"]:
                        add_upgrade(other, u["best_version"])
        if cost < slots:
            chosen_groups = {}
            for key, groups in chosen_groups_list.items():
                if groups:
                    chosen_groups[key] = groups[-1]
            _fill_spare(st, chosen_units, chosen_groups, cost, slots)

    return sorted(chosen_units.values(),
                  key=lambda u: (u["deployment_id"], u["ecosystem"], u["package"]))


def _fill_spare(st: _Day, chosen_units, chosen_groups, cost, slots):
    day = st.day
    for dep_id in sorted(st.deps):
        dep = st.deps[dep_id]
        if dep["frozen"] or day % 7 not in dep["windows"]:
            continue
        for key in sorted(dep["packages"]):
            if cost >= slots:
                return
            if (dep_id, key) in chosen_units:
                continue
            eco, package = _split_key(key)
            cur_o = _order(eco, dep["packages"][key])
            cand = [(_order(eco, v), v) for v in st.targets.get(key, ())
                    if _order(eco, v) > cur_o]
            if not cand:
                continue
            advs = st.advisories_by_key.get(key, ())
            chosen = None
            for tv, text in reversed(cand):
                if all(_inside(cur_o, adv["ranges"])
                       or not _inside(tv, adv["ranges"]) for adv in advs):
                    chosen = (tv, text)
                    break
            if chosen is None:
                continue
            tv, text = chosen
            if eco != "plain" and key in chosen_groups:
                gtv, gtext = chosen_groups[key]
                if gtv > cur_o and all(
                        _inside(cur_o, adv["ranges"])
                        or not _inside(gtv, adv["ranges"]) for adv in advs):
                    chosen_units[(dep_id, key)] = {
                        "deployment_id": dep_id, "ecosystem": eco,
                        "package": package, "version": gtext}
                    continue
            chosen_units[(dep_id, key)] = {
                "deployment_id": dep_id, "ecosystem": eco,
                "package": package, "version": text}
            if eco != "plain":
                chosen_groups[key] = (tv, text)
            cost += 1


plan_upgrades = build_plan
