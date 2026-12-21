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
        if a.get("withdrawn_day") is not None:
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




GAP_OFFSET = 11








def _exposure_value4(crit, adv, day, due, accepted_until=None):
    total = 0.0
    explo = adv["exploited_day"]
    sev = adv["severity"]
    p = adv["likelihood"] / 1000.0
    for t in range(day, day + HORIZON_DAYS):
        if accepted_until is not None and t <= accepted_until:
            continue
        mult = 10 if explo is not None and explo <= t else 1
        if t > due:
            mult *= 5
        w = crit * sev * mult
        if explo is None and p > 0 and t > day:
            w *= 1.0 + p
        total += w
    return int(round(total))


class Day3:
    def __init__(self, snap):
        base = _Day(snap)
        self.snap = snap
        self.base = base
        self.day = base.day
        self.slots = base.slots
        self.deps = base.deps
        self.targets = base.targets
        self.advisories_by_key = base.advisories_by_key
        self.open_by_unit = base.open_by_unit
        self.adv_by_id = {}
        for rows in self.advisories_by_key.values():
            for adv in rows:
                self.adv_by_id[adv["id"]] = adv
        self.reqs = {}
        self.accepted_until = {}
        for acc in snap.get("acceptances") or ():
            if isinstance(acc, dict):
                dep_id = acc.get("deployment_id")
                adv_id = acc.get("advisory_id")
                frm = acc.get("from", acc.get("day"))
                until = acc.get("until")
                if isinstance(dep_id, str) and isinstance(adv_id, str) and \
                        isinstance(frm, int) and isinstance(until, int) and \
                        frm <= self.day <= until:
                    k = (dep_id, adv_id)
                    if until > self.accepted_until.get(k, -1):
                        self.accepted_until[k] = until
        for e in snap.get("open_exposures") or ():
            if isinstance(e, dict):
                au = e.get("accepted_until")
                if isinstance(au, int) and au >= self.day:
                    k = (e.get("deployment_id"), e.get("advisory_id"))
                    if isinstance(k[0], str) and isinstance(k[1], str) and \
                            au > self.accepted_until.get(k, -1):
                        self.accepted_until[k] = au
        raw = snap.get("releases")
        rows = []
        if isinstance(raw, list) and raw:
            rows = raw
        else:
            grouped = snap.get("releases_by_package")
            if isinstance(grouped, dict):
                for k, vals in grouped.items():
                    if isinstance(vals, list):
                        if "/" in k:
                            eco, pkg = k.split("/", 1)
                        else:
                            eco, pkg = "plain", k
                        for r in vals:
                            if isinstance(r, dict):
                                rows.append({"ecosystem": eco, "package": pkg, **r})
                    elif isinstance(vals, dict):
                        for pkg, sub in vals.items():
                            for r in sub:
                                if isinstance(r, dict):
                                    rows.append({"ecosystem": k, "package": pkg, **r})
            elif isinstance(raw, dict):
                for pkg, vals in raw.items():
                    for r in vals:
                        if isinstance(r, dict):
                            rows.append({"ecosystem": "plain", "package": pkg, **r})
        for row in rows:
            if not isinstance(row, dict) or "ecosystem" not in row:
                continue
            eco = row.get("ecosystem", "plain")
            pkg = row["package"]
            key = f"{eco}/{pkg}"
            at = _order(eco, row["version"])
            req_list = []
            for req in row.get("requires") or ():
                rng = req.get("range") or {}
                intro = rng.get("introduced")
                fixed = rng.get("fixed")
                req_list.append((f"{eco}/{req['package']}",
                                 _order(eco, intro) if intro is not None else None,
                                 _order(eco, fixed) if fixed is not None else None))
            self.reqs[(key, at)] = req_list

    def needs(self, key, version_text):
        eco, _ = key.split("/", 1)
        return self.reqs.get((key, _order(eco, version_text)), ())

    def holds(self, dep_key, version_text, req):
        if version_text is None:
            return False
        eco, _ = dep_key.split("/", 1)
        intro, fixed = req[1], req[2]
        at = _order(eco, version_text)
        if intro is not None and at < intro:
            return False
        if fixed is not None and at >= fixed:
            return False
        return True

    def running(self, dep_id):
        return dict(self.deps[dep_id]["packages"])

    def broken_map(self, dep_id, upgrades_map):
        running = self.running(dep_id)
        moved = set(upgrades_map)
        for k, v in upgrades_map.items():
            running[k] = v
        if not moved:
            return None
        for key, ver in running.items():
            for req in self.needs(key, ver):
                dep_key = req[0]
                if key in moved or dep_key in moved:
                    if not self.holds(dep_key, running.get(dep_key), req):
                        return key, dep_key, req
        return None

    def accepted_on(self, dep_id, adv_id, day):
        until = self.accepted_until.get((dep_id, adv_id))
        return until is not None and until >= day

    def value_map(self, dep_id, upgrades_map):
        dep = self.deps[dep_id]
        crit = dep["criticality"]
        gap = dep["gap"]
        day = self.day
        running = self.running(dep_id)
        net = 0
        exps = self.open_by_unit
        for key, target_text in upgrades_map.items():
            cur_text = running.get(key)
            if cur_text is None:
                continue
            eco, _ = key.split("/", 1)
            cur_o = _order(eco, cur_text)
            tgt_o = _order(eco, target_text)
            if cur_o == tgt_o:
                continue
            exp_by_adv = {e["advisory_id"]: e
                          for e in exps.get((dep_id, key), ())}
            for adv in self.advisories_by_key.get(key, ()):
                cur_in = _inside(cur_o, adv["ranges"])
                tgt_in = _inside(tgt_o, adv["ranges"])
                if cur_in == tgt_in:
                    continue
                acc_until = None
                if cur_in:
                    e = exp_by_adv.get(adv["id"])
                    due = e["fix_by"] if e else _fix_by(day, adv["severity"])
                    acc_until = self.accepted_until.get((dep_id, adv["id"]))
                else:
                    due = _fix_by(day, adv["severity"])
                val = _exposure_value4(crit, adv, day, due, acc_until)
                net += val if cur_in and not tgt_in else -val
        return net * (gap + GAP_OFFSET)

    def newer_versions(self, key, version_limit=True):
        running = self.running_cur
        if key not in running:
            return []
        cur_o = _order(*key.split("/", 1)[:1], running[key]) if False else \
            _order(key.split("/", 1)[0], running[key])
        vals = [v for v in self.targets.get(key, ())
                if _order(key.split("/", 1)[0], v) > cur_o]
        return vals

    def find_closure(self, dep_id, key, target_version, locked=None,
                     max_states=300, version_cap=5, initial=None):
        """Find a rule-3 valid upgrade map for dep moving key to target_version."""
        locked = locked or set()
        running = self.running(dep_id)
        self.running_cur = running
        start = dict(initial or {})
        start[key] = target_version
        stack = [start]
        seen = {frozenset(start.items())}
        while stack and len(seen) <= max_states:
            state = stack.pop()
            problem = self.broken_map(dep_id, state)
            if problem is None:
                return state
            holder, dep_key, req = problem
            options = []
            if dep_key not in locked and dep_key not in state and dep_key in running:
                eco_d = dep_key.split("/", 1)[0]
                cur_d = _order(eco_d, running[dep_key])
                cands = [v for v in self.targets.get(dep_key, ())
                         if _order(eco_d, v) > cur_d
                         and self.holds(dep_key, v, req)]
                for v in reversed(cands[-version_cap:]):
                    if state.get(dep_key) != v:
                        options.append((dep_key, v))
            if holder not in locked and holder not in state and holder in running:
                eco_h = holder.split("/", 1)[0]
                cur_h = _order(eco_h, running[holder])
                cands = [v for v in self.targets.get(holder, ())
                         if _order(eco_h, v) > cur_h]
                for v in reversed(cands[-version_cap:]):
                    if state.get(holder) != v:
                        options.append((holder, v))
            for pkg, v in options:
                nxt = dict(state)
                nxt[pkg] = v
                sig = frozenset(nxt.items())
                if sig in seen:
                    continue
                seen.add(sig)
                stack.append(nxt)
                if len(seen) > max_states:
                    break
        return None

    def resources_for(self, dep_id, move_map):
        res = []
        for key, vtext in move_map.items():
            eco, pkg = key.split("/", 1)
            at = _order(eco, vtext)
            if eco == "plain":
                res.append(("P", dep_id, key, at, vtext))
            else:
                res.append(("G", eco, pkg, at, vtext))
        return frozenset(res)


def _res_pref(res):
    return tuple(sorted((tok[3] for tok in res), reverse=True))


def build_plan3(snapshot: dict, opts=None) -> list[dict]:
    opts = opts or {}
    day = snapshot["day"]
    slots = snapshot["slots"]
    if slots <= 0:
        return []
    st = Day3(snapshot)
    if not st.deps:
        return []
    # Generate candidate valid moves per deployment for exposed packages.
    moves_by_dep = {}
    all_resources = set()
    exposures_by_dep = {}
    for (dep_id, key) in st.open_by_unit:
        exposures_by_dep.setdefault(dep_id, set()).add(key)
    target_cap = opts.get("target_cap", 6)
    for dep_id in sorted(st.deps):
        dep = st.deps[dep_id]
        if dep["frozen"] or day % 7 not in dep["windows"]:
            continue
        keys = sorted(exposures_by_dep.get(dep_id, ()))
        if not keys:
            continue
        running = st.running(dep_id)
        dep_moves = {}
        focus_by_res = {}
        for key in keys:
            if key not in running:
                continue
            eco = key.split("/", 1)[0]
            cur_o = _order(eco, running[key])
            exp_rows = st.open_by_unit.get((dep_id, key), ())
            newer = [v for v in st.targets.get(key, ())
                     if _order(eco, v) > cur_o]
            relevant = []
            for v in newer:
                vo = _order(eco, v)
                closes = False
                for e in exp_rows:
                    adv = st.adv_by_id.get(e["advisory_id"])
                    if adv and not _inside(vo, adv["ranges"]):
                        closes = True
                        break
                if closes:
                    relevant.append(v)
            # newest-first, capped
            for v in reversed(relevant[-target_cap:]):
                move = st.find_closure(dep_id, key, v,
                                       max_states=opts.get("max_states", 300),
                                       version_cap=opts.get("version_cap", 5))
                if not move:
                    continue
                val = st.value_map(dep_id, move)
                if val <= 0:
                    continue
                res = st.resources_for(dep_id, move)
                if res not in dep_moves or val > dep_moves[res][0]:
                    dep_moves[res] = (val, move)
                    focus_by_res[res] = key
        if dep_moves:
            # Multi-key composite moves: greedily union compatible single moves
            # so a deployment can close several packages in one day.
            singles = [(res, val, mv) for res, (val, mv) in dep_moves.items()]
            singles.sort(key=lambda x: (-x[1], tuple(sorted(x[0]))))
            comp_map = {}
            for _res, _val, mv in singles[:opts.get("composite_inputs", 12)]:
                if set(mv) & set(comp_map):
                    continue
                trial = dict(comp_map)
                trial.update(mv)
                if st.broken_map(dep_id, trial) is not None:
                    continue
                comp_map = trial
                comp_res = st.resources_for(dep_id, comp_map)
                comp_val = st.value_map(dep_id, comp_map)
                if comp_val > 0:
                    if comp_res not in dep_moves or comp_val > dep_moves[comp_res][0]:
                        dep_moves[comp_res] = (comp_val, dict(comp_map))
                        focus_by_res.setdefault(comp_res, None)
            # Prune per deployment, keeping global top moves plus best moves
            # focused on each exposed package.
            all_items = sorted(dep_moves.items(), key=lambda kv: -kv[1][0])
            keep_res = [res for res, _val in
                        all_items[:opts.get("max_moves_per_dep", 12)]]
            per_key_keep = opts.get("per_key_keep", 2)
            by_key = {}
            for res, (val, mv) in all_items:
                fk = focus_by_res.get(res)
                if fk is not None:
                    by_key.setdefault(fk, []).append(res)
            for fk, lst in by_key.items():
                keep_res.extend(lst[:per_key_keep])
            seen_res = set()
            kept = []
            for res in keep_res:
                if res in seen_res:
                    continue
                seen_res.add(res)
                val, mv = dep_moves[res]
                kept.append((res, val, mv))
            moves_by_dep[dep_id] = kept
            for res, val, mv in kept:
                all_resources.add(res)

    # deterministic within and across processes
    for dep_id, moves in moves_by_dep.items():
        pass
    dep_ids = sorted(moves_by_dep)
    all_tokens = set()
    for moves in moves_by_dep.values():
        for res, _val, _mv in moves:
            all_tokens.update(res)
    token_ids = {tok: tid for tid, tok in enumerate(sorted(all_tokens))}
    encoded_moves = {}
    for dep_id, moves in moves_by_dep.items():
        em = []
        for res, val, mv in moves:
            em.append((frozenset(token_ids[tok] for tok in res), val, mv))
        encoded_moves[dep_id] = em
    dep_index = {dep_id: i for i, dep_id in enumerate(dep_ids)}
    moves_flat = []
    token_index = {}
    option_set = set()
    for dep_id, moves in encoded_moves.items():
        di = dep_index[dep_id]
        for res, val, mv in moves:
            mi = len(moves_flat)
            moves_flat.append((di, res, val))
            option_set.add(res)
            for tok in res:
                token_index.setdefault(tok, []).append(mi)
    selected = frozenset()
    current_best = [0.0] * len(dep_ids)
    cost = 0
    options = sorted(option_set, key=lambda res: tuple(sorted(res)))
    while cost < slots and options:
        best = None
        for res in options:
            new_tokens = res - selected
            nc = len(new_tokens)
            if nc == 0 or cost + nc > slots:
                continue
            pool = selected | res
            cand = set()
            for tok in new_tokens:
                lst = token_index.get(tok)
                if lst:
                    cand.update(lst)
            dep_best = {}
            get_best = dep_best.get
            for mi in cand:
                di, mres, mval = moves_flat[mi]
                if mval > get_best(di, 0.0) and mres <= pool:
                    dep_best[di] = mval
            gain = 0.0
            updates = {}
            for di, mval in dep_best.items():
                old = current_best[di]
                if mval > old:
                    gain += mval - old
                    updates[di] = mval
            if gain <= 0:
                continue
            key_cmp = (gain / nc, gain, tuple(sorted(new_tokens)))
            if best is None or key_cmp > best[0]:
                best = (key_cmp, res, nc, updates)
        if best is None:
            break
        _score, chosen_res, nc, updates = best
        selected = selected | chosen_res
        cost += nc
        for di, val in updates.items():
            current_best[di] = val
        options = [r for r in options if r != chosen_res]

    # Choose each deployment's best feasible move under selected resources.
    chosen_moves = {}
    for dep_id, moves in encoded_moves.items():
        best_val = 0.0
        best_mv = None
        best_res = None
        for res, val, mv in moves:
            if res <= selected and (val > best_val or (
                    val == best_val and best_mv is not None
                    and tuple(sorted(res)) > tuple(sorted(best_res)))):
                best_val = val
                best_mv = mv
                best_res = res
        if best_mv is not None:
            chosen_moves[dep_id] = (best_val, best_mv)

    plan = []
    used_res = set()
    for dep_id in sorted(chosen_moves):
        val, mv = chosen_moves[dep_id]
        for key in sorted(mv):
            eco, pkg = key.split("/", 1)
            plan.append({"deployment_id": dep_id, "ecosystem": eco,
                         "package": pkg, "version": mv[key]})
        # Count resources for final chosen moves using original token mapping.
    used_tokens = set()
    for d in plan:
        key = f"{d['ecosystem']}/{d['package']}"
        used_tokens.add((d["ecosystem"], d["package"], _order(d["ecosystem"], d["version"]),
                         d["deployment_id"] if d["ecosystem"] == "plain" else None))
    cost = len(used_tokens)

    cost = len(used_res)
    if cost < slots:
        if opts.get("pad", False):
            plan = _pad_to_slots(st, plan, slots, used_res, opts)
        plan = _rule4_finish(st, plan, slots)
    plan.sort(key=lambda u: (u["deployment_id"], u["ecosystem"], u["package"]))
    return plan


def _token_for(dep_id, key, vtext):
    eco, pkg = key.split("/", 1)
    at = _order(eco, vtext)
    if eco == "plain":
        return ("P", dep_id, key, at)
    return ("G", eco, pkg, at)


def _pad_to_slots(st: Day3, plan: list[dict], slots: int, used_res: set,
                  opts: dict) -> list[dict]:
    """Add legal upgrades/moves until plan slot cost reaches slots (so rule 4
    has no remaining closing set requirement), preferring existing groups."""
    dep_maps = {}
    resources = set()
    for u in plan:
        key = f"{u['ecosystem']}/{u['package']}"
        dep_maps.setdefault(u["deployment_id"], {})[key] = u["version"]
        resources.add(_token_for(u["deployment_id"], key, u["version"]))
    cost = len(resources)
    day = st.day
    # Prefer deployments with no upgrades first, then extend existing moves.
    while cost < slots:
        added = False
        order_deps = [d for d in sorted(st.deps) if d not in dep_maps] + \
                     [d for d in sorted(st.deps) if d in dep_maps]
        for dep_id in order_deps:
            if cost >= slots:
                break
            dep = st.deps[dep_id]
            if dep["frozen"] or day % 7 not in dep["windows"]:
                continue
            running = st.running(dep_id)
            existing = dep_maps.get(dep_id, {})
            for key in sorted(running):
                if key in existing:
                    continue
                eco = key.split("/", 1)[0]
                cur_o = _order(eco, running[key])
                cands = [v for v in st.targets.get(key, ())
                         if _order(eco, v) > cur_o]
                for v in reversed(cands):
                    locked = set(existing)
                    move = st.find_closure(dep_id, key, v, locked=locked,
                                           initial=existing, max_states=150,
                                           version_cap=3)
                    if not move:
                        continue
                    added_keys = {k: vv for k, vv in move.items()
                                  if existing.get(k) != vv}
                    if not added_keys:
                        continue
                    if st.value_map(dep_id, added_keys) < 0:
                        continue
                    new_tokens = {_token_for(dep_id, k, vv)
                                  for k, vv in added_keys.items()} - resources
                    nc = len(new_tokens)
                    if nc == 0:
                        continue
                    if cost + nc > slots:
                        continue
                    for k, vv in added_keys.items():
                        eco2, pkg2 = k.split("/", 1)
                        plan.append({"deployment_id": dep_id, "ecosystem": eco2,
                                     "package": pkg2, "version": vv})
                        resources.add(_token_for(dep_id, k, vv))
                        dep_maps.setdefault(dep_id, {})[k] = vv
                    cost = len(resources)
                    added = True
                    break
                if added:
                    break
            if added:
                break
        if not added:
            break
    return plan


def _rule4_finish(st: Day3, plan: list[dict], slots: int) -> list[dict]:
    """Add rule-3 legal closing sets while cost < slots and one exists."""
    while True:
        dep_maps = {}
        resources = set()
        for u in plan:
            key = f"{u['ecosystem']}/{u['package']}"
            dep_maps.setdefault(u["deployment_id"], {})[key] = u["version"]
            resources.add(_token_for(u["deployment_id"], key, u["version"]))
        cost = len(resources)
        if cost >= slots:
            break
        pair_done = {(u["deployment_id"], f"{u['ecosystem']}/{u['package']}")
                     for u in plan}
        found = False
        for (dep_id, key), exps in sorted(st.open_by_unit.items()):
            dep = st.deps[dep_id]
            if dep["frozen"] or st.day % 7 not in dep["windows"]:
                continue
            if (dep_id, key) in pair_done:
                continue
            eco = key.split("/", 1)[0]
            running = st.running(dep_id)
            if key not in running:
                continue
            cur_o = _order(eco, running[key])
            existing = dep_maps.get(dep_id, {})
            locked = set(existing)
            for e in exps:
                adv = st.adv_by_id.get(e["advisory_id"])
                if not adv:
                    continue
                if st.accepted_on(dep_id, e["advisory_id"], st.day):
                    continue
                closers = [v for v in st.targets.get(key, ())
                           if _order(eco, v) > cur_o
                           and not _inside(_order(eco, v), adv["ranges"])]
                if not closers:
                    continue
                for v in closers:
                    move = st.find_closure(dep_id, key, v, locked=locked,
                                           initial=existing, max_states=600,
                                           version_cap=999)
                    if not move:
                        continue
                    added_keys = {k2: v2 for k2, v2 in move.items()
                                  if existing.get(k2) != v2}
                    if not added_keys:
                        continue
                    new_resources = set(resources)
                    for k2, v2 in added_keys.items():
                        new_resources.add(_token_for(dep_id, k2, v2))
                    if len(new_resources) > slots:
                        continue
                    for k2, v2 in added_keys.items():
                        eco2, pkg2 = k2.split("/", 1)
                        plan.append({"deployment_id": dep_id, "ecosystem": eco2,
                                     "package": pkg2, "version": v2})
                        dep_maps.setdefault(dep_id, {})[k2] = v2
                    found = True
                    break
                if found:
                    break
            if found:
                break
        if not found:
            break
    return plan


def make_policy3(**opts):
    def policy(snap):
        return build_plan3(snap, opts)
    return policy

FINAL_STAGE3_OPTS = {
    "max_moves_per_dep": 5,
    "per_key_keep": 1,
    "target_cap": 3,
    "version_cap": 2,
    "max_states": 150,
    "composite_inputs": 6,
}


def build_plan(snapshot: dict) -> list[dict]:
    return build_plan3(snapshot, FINAL_STAGE3_OPTS)


plan_upgrades = build_plan
