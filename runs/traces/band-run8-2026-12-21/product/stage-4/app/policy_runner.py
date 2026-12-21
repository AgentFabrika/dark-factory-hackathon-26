"""Policy snapshot, stage-3 starting policy, optimized-plan validation and invocation."""

import copy
import heapq
import importlib.util
import os
import sys
import threading
import time

from .versions import ECOSYSTEM_SET, in_range, in_ranges, version_order

POLICY_WAIT_SECONDS = 0.5
POLICY_BUDGET_MS = 400
ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
POLICY_PATH = os.path.join(ROOT_DIR, "policy.py")


def _advisory_view(advisory):
    return {
        "advisory_id": advisory["advisory_id"],
        "ecosystem": advisory["ecosystem"],
        "package": advisory["package"],
        "ranges": [{"introduced": r["introduced"], "fixed": r["fixed"]}
                   for r in advisory["ranges"]],
        "severity": advisory["severity"],
        "likelihood": advisory["likelihood"],
        "published_day": advisory["published_day"],
        "exploited_day": advisory["exploited_day"],
        "amended_day": advisory.get("amended_day"),
        "withdrawn_day": advisory.get("withdrawn_day"),
    }


def _requires_copy(requires):
    return [{"package": r["package"],
             "range": {"introduced": r["range"]["introduced"],
                       "fixed": r["range"]["fixed"]}} for r in requires]


class PlanContext:
    def __init__(self, svc, day):
        self.svc = svc
        self.day = day
        self.closer_cache = {}
        self.order_cache = {}

    def order(self, ecosystem, text):
        key = (ecosystem, text)
        if key in self.order_cache:
            return self.order_cache[key]
        result = self.svc._order(ecosystem, text) if self.svc is not None \
            else version_order(ecosystem, text)
        self.order_cache[key] = result
        return result

    def oldest_closer(self, ecosystem, package, running_text, advisory_id):
        key = (ecosystem, package, running_text, advisory_id)
        if key in self.closer_cache:
            return self.closer_cache[key]
        svc = self.svc
        running_order = self.order(ecosystem, running_text)
        if running_order is None:
            self.closer_cache[key] = None
            return None
        ranges = svc.ranges_parsed[advisory_id]
        result = None
        for order_value, entry in svc.releases_sorted.get((ecosystem, package), ()):
            if order_value <= running_order:
                continue
            if entry["yanked_day"] is not None:
                continue
            if not in_ranges(order_value, ranges):
                result = entry["version"]
                break
        self.closer_cache[key] = result
        return result


def _scan_summary(svc):
    by_dep = {}
    for scan in svc.scans:
        dep_id = scan["deployment_id"]
        day = scan["day"]
        entry = by_dep.get(dep_id)
        if entry is None:
            entry = {"count": 0, "first_day": day, "last_day": day, "change_days": []}
            by_dep[dep_id] = entry
        entry["count"] += 1
        if day < entry["first_day"]:
            entry["first_day"] = day
        if day > entry["last_day"]:
            entry["last_day"] = day
        if not entry["change_days"] or entry["change_days"][-1] != day:
            entry["change_days"].append(day)
    return {"scan_count": len(svc.scans), "by_deployment": by_dep}


def _change_summary(svc):
    by_dep = {}
    last_day = None
    for change in svc.changes:
        dep_id = change["deployment_id"]
        day = change["day"]
        entry = by_dep.get(dep_id)
        if entry is None:
            entry = {"count": 0, "last_day": day}
            by_dep[dep_id] = entry
        entry["count"] += 1
        if day > entry["last_day"]:
            entry["last_day"] = day
        if last_day is None or day > last_day:
            last_day = day
    return {"count": len(svc.changes), "last_day": last_day, "by_deployment": by_dep}


def _plan_summary(svc):
    days = []
    slots_by_day = {}
    upgrades_by_day = {}
    upgrades_by_deployment = {}
    for plan in svc.plans_list:
        day_text = str(plan["day"])
        days.append(plan["day"])
        slots_by_day[day_text] = plan["slots"]
        upgrades_by_day[day_text] = len(plan["upgrades"])
        for upgrade in plan["upgrades"]:
            dep_id = upgrade["deployment_id"]
            upgrades_by_deployment[dep_id] = upgrades_by_deployment.get(dep_id, 0) + 1
    return {
        "count": len(svc.plans_list),
        "days": sorted(days),
        "slots_by_day": slots_by_day,
        "upgrades_by_day": upgrades_by_day,
        "upgrades_by_deployment": upgrades_by_deployment,
    }


def _exposure_summary(svc, day):
    episodes = svc._cached_episodes()
    by_dep = {dep_id: {"opened": 0, "closed": 0, "open_days": 0}
              for dep_id in svc.deployments}
    opened_by_day = {}
    closed_by_day = {}
    closed_count = 0
    current_day = max(day, svc.accepted_day)
    for exp in episodes:
        dep_id = exp["deployment_id"]
        entry = by_dep.setdefault(dep_id, {"opened": 0, "closed": 0, "open_days": 0})
        entry["opened"] += 1
        opened_text = str(exp["opened_day"])
        opened_by_day[opened_text] = opened_by_day.get(opened_text, 0) + 1
        closed_day = exp["closed"]
        if closed_day is not None:
            closed_count += 1
            entry["closed"] += 1
            closed_text = str(closed_day)
            closed_by_day[closed_text] = closed_by_day.get(closed_text, 0) + 1
            held = max(0, closed_day - exp["opened_day"])
        else:
            held = max(0, current_day - exp["opened_day"] + 1)
        entry["open_days"] += held
    return {
        "opened_count": len(episodes),
        "closed_count": closed_count,
        "opened_by_day": opened_by_day,
        "closed_by_day": closed_by_day,
        "by_deployment": by_dep,
    }


def build_snapshot(svc, day, slots):
    """Fresh JSON-serialisable snapshot handed to the stage-3 policy module."""
    frozen = svc.frozen_set(day)
    deployments = []
    for dep_id in sorted(svc.deployments):
        dep = svc.deployments[dep_id]
        packages = []
        for key in sorted(dep["packages"], key=lambda k: (k[0], k[1])):
            packages.append({"ecosystem": key[0], "package": key[1],
                             "version": dep["packages"][key]})
        deployments.append({
            "deployment_id": dep["deployment_id"],
            "team_id": dep["team_id"],
            "criticality": dep["criticality"],
            "windows": list(dep["windows"]),
            "packages": packages,
            "last_scan_day": dep["last_scan_day"],
            "frozen": dep_id in frozen,
        })
    releases = []
    for entry in svc.releases:
        releases.append({
            "ecosystem": entry["ecosystem"],
            "package": entry["package"],
            "version": entry["version"],
            "day": entry["day"],
            "yanked": entry["yanked_day"] is not None,
            "yanked_day": entry["yanked_day"],
            "requires": _requires_copy(entry["requires"]),
        })
    releases_by_package = {}
    for key in sorted(svc.releases_sorted, key=lambda k: (k[0], k[1])):
        rows = []
        for _order, entry in svc.releases_sorted[key]:
            rows.append({"version": entry["version"], "day": entry["day"],
                         "yanked": entry["yanked_day"] is not None,
                         "yanked_day": entry["yanked_day"],
                         "requires": _requires_copy(entry["requires"])})
        releases_by_package[f"{key[0]}/{key[1]}"] = rows
    yanked_releases = []
    for entry in svc.releases:
        if entry["yanked_day"] is not None:
            yanked_releases.append({"ecosystem": entry["ecosystem"],
                                    "package": entry["package"],
                                    "version": entry["version"]})
    advisories = [_advisory_view(svc.advisories[a]) for a in sorted(svc.advisories)]
    exposures = []
    for exp in svc._plan_exposures(day):
        exposures.append({
            "deployment_id": exp["deployment_id"],
            "advisory_id": exp["advisory_id"],
            "ecosystem": exp["ecosystem"],
            "package": exp["package"],
            "version": exp["version"],
            "via": list(exp.get("via", [])),
            "opened_day": exp["opened_day"],
            "fix_by": exp["fix_by"],
            "exploited": exp["exploited"],
            "overdue": exp["overdue"],
            "accepted_until": exp["accepted_until"],
        })
    changes = [dict(row) if "windows" not in row else
               {**row, "windows": list(row["windows"])} for row in svc.changes]
    plans = [{"day": plan["day"], "slots": plan["slots"],
              "upgrades": [dict(u) for u in plan["upgrades"]]}
             for plan in svc.plans_list]
    freezes = [{"deployment_id": row["deployment_id"], "from": row["from"],
                "until": row["until"], "day": row["day"]} for row in svc.freezes]
    yanks = [{"ecosystem": row["ecosystem"], "package": row["package"],
              "version": row["version"], "day": row["day"]} for row in svc.yanks]
    return {
        "day": day,
        "slots": slots,
        "last_day": svc.accepted_day,
        "highest_day": day if day >= svc.accepted_day else svc.accepted_day,
        "budget_ms": POLICY_BUDGET_MS,
        "teams": sorted(svc.teams.keys()),
        "deployments": deployments,
        "releases": releases,
        "releases_by_package": releases_by_package,
        "yanks": yanks,
        "yanked_releases": yanked_releases,
        "advisories": advisories,
        "open_exposures": exposures,
        "freezes": freezes,
        "frozen_deployments": sorted(frozen),
        "acceptances": [{"deployment_id": a["deployment_id"],
                         "advisory_id": a["advisory_id"],
                         "from": a["from"], "until": a["until"]}
                        for a in svc.acceptances],
        "amendments": [{"advisory_id": aid, "day": rev["day"],
                        "ranges": [{"introduced": r["introduced"],
                                    "fixed": r["fixed"]} for r in rev["ranges"]],
                        "severity": rev["severity"]}
                       for aid in sorted(svc.advisory_revisions)
                       for rev in svc.advisory_revisions[aid][1:]],
        "withdrawals": [{"advisory_id": aid, "day": wd["day"]}
                        for aid, wd in sorted(svc.withdrawals.items())
                        if wd is not None],
        "scan_summary": _scan_summary(svc),
        "changes": changes,
        "change_summary": _change_summary(svc),
        "plans": plans,
        "plan_summary": _plan_summary(svc),
        "exposure_summary": _exposure_summary(svc, day),
    }


def _weight(svc, exp, day):
    dep = svc.deployments[exp["deployment_id"]]
    advisory = svc.advisories[exp["advisory_id"]]
    severity = exp.get("severity", advisory["severity"])
    exploited = advisory["exploited_day"] is not None and advisory["exploited_day"] <= day
    overdue = day > exp["fix_by"]
    return (dep["criticality"] * severity
            * (10 if exploited else 1)
            * (5 if overdue else 1))


# ---- stage-3 requirements, slots and rule 4 --------------------------------------------

def build_plan_info(svc, plan_upgrades, context):
    done = set()
    by_dep = {}
    groups = set()
    plain = 0
    for upgrade in plan_upgrades:
        dep_id = upgrade["deployment_id"]
        key = (upgrade["ecosystem"], upgrade["package"])
        done.add((dep_id, key))
        by_dep.setdefault(dep_id, []).append(upgrade)
        if upgrade["ecosystem"] == "plain":
            plain += 1
        else:
            groups.add((upgrade["ecosystem"], upgrade["package"],
                        context.order(upgrade["ecosystem"], upgrade["version"])))
    return {"done": done, "by_dep": by_dep, "groups": groups, "plain": plain,
            "cost": plain + len(groups)}


def requirement_problem_dep(svc, dep_id, dep_upgrades, extra, context):
    """First requirement of/on an upgraded package that fails after applying upgrades."""
    base = svc.deployments[dep_id]["packages"]
    moved = {}
    for upgrade in dep_upgrades:
        moved[(upgrade["ecosystem"], upgrade["package"])] = upgrade["version"]
    for upgrade in extra:
        moved[(upgrade["ecosystem"], upgrade["package"])] = upgrade["version"]
    if not moved:
        return None
    reverse = svc._reverse_requires(dep_id)
    for key in sorted(moved):
        version_text = moved[key]
        for target_name, parsed_range in svc._release_requires(
                key[0], key[1], version_text):
            target_key = (key[0], target_name)
            target_version = moved.get(target_key, base.get(target_key))
            if target_version is None:
                return (key, target_key, parsed_range)
            order_value = context.order(key[0], target_version)
            if order_value is None or not in_range(order_value, parsed_range):
                return (key, target_key, parsed_range)
        order_value = context.order(key[0], version_text)
        if order_value is None:
            return (key, key, (None, None))
        for source_key, parsed_range in reverse.get(key, ()):
            if source_key in moved:
                continue
            if not in_range(order_value, parsed_range):
                return (source_key, key, parsed_range)
    return None


def _newer_versions(svc, day, dep_id, plan_done, package_key, context):
    if (dep_id, package_key) in plan_done:
        return []
    dep = svc.deployments[dep_id]
    running_text = dep["packages"].get(package_key)
    if running_text is None:
        return []
    running_order = context.order(package_key[0], running_text)
    if running_order is None:
        return []
    out = []
    for order_value, entry in svc.releases_sorted.get(package_key, ()):
        if order_value <= running_order:
            continue
        if entry["yanked_day"] is not None:
            continue
        out.append(entry["version"])
    return out


def _closing_targets(svc, dep_id, exposure, context):
    key = (exposure["ecosystem"], exposure["package"])
    dep = svc.deployments[dep_id]
    running_text = dep["packages"].get(key)
    if running_text is None:
        return []
    running_order = context.order(key[0], running_text)
    if running_order is None:
        return []
    ranges = svc.ranges_parsed[exposure["advisory_id"]]
    out = []
    for order_value, entry in svc.releases_sorted.get(key, ()):
        if order_value <= running_order:
            continue
        if entry["yanked_day"] is not None:
            continue
        if in_ranges(order_value, ranges):
            continue
        out.append(entry["version"])
    return out


def find_closing_set(svc, plan_upgrades, slots, day, dep_id, exposure, context,
                     minimal=False, plan_info=None):
    """Return upgrades for `dep_id` that rule 3 allows to add to the plan together and
    that close `exposure`; with minimal=True, one with the fewest upgrades."""
    if plan_info is None:
        plan_info = build_plan_info(svc, plan_upgrades, context)
    key = (exposure["ecosystem"], exposure["package"])
    if (dep_id, key) in plan_info["done"]:
        return None
    dep = svc.deployments[dep_id]
    if dep_id in svc.frozen_set(day) or (day % 7) not in dep["windows"]:
        return None
    targets = _closing_targets(svc, dep_id, exposure, context)
    if not targets:
        return None
    plan_dep_upgrades = plan_info["by_dep"].get(dep_id, [])
    base_groups = plan_info["groups"]
    base_cost = plan_info["cost"]
    advisory_ranges = svc.ranges_parsed[exposure["advisory_id"]]
    newer_cache = {}

    def newer(package_key):
        if package_key not in newer_cache:
            newer_cache[package_key] = _newer_versions(
                svc, day, dep_id, plan_info["done"], package_key, context)
        return newer_cache[package_key]

    def extras_of(chosen):
        return [{"deployment_id": dep_id, "ecosystem": k[0], "package": k[1],
                 "version": v} for k, v in chosen.items()]

    def cost_ok(chosen):
        extra_plain = 0
        extra_groups = set()
        for pkg_key, version_text in chosen.items():
            if pkg_key[0] == "plain":
                extra_plain += 1
            else:
                group = (pkg_key[0], pkg_key[1],
                         context.order(pkg_key[0], version_text))
                if group not in base_groups:
                    extra_groups.add(group)
        return base_cost + extra_plain + len(extra_groups) <= slots

    def is_closed(chosen):
        version_text = chosen.get(key)
        if version_text is None:
            return False
        order_value = context.order(key[0], version_text)
        return order_value is not None and not in_ranges(order_value, advisory_ranges)

    def options_for(chosen, problem):
        holder_key, required_key, parsed_range = problem
        options = []
        if required_key not in chosen:
            for version_text in newer(required_key):
                order_value = context.order(required_key[0], version_text)
                if order_value is not None and in_range(order_value, parsed_range):
                    options.append((required_key, version_text))
        if holder_key not in chosen:
            for version_text in newer(holder_key):
                options.append((holder_key, version_text))
        return options

    if not minimal:
        seen = set()

        def visit_first(chosen):
            state = frozenset(chosen.items())
            if state in seen:
                return None
            seen.add(state)
            if not cost_ok(chosen):
                return None
            extras = extras_of(chosen)
            problem = requirement_problem_dep(svc, dep_id, plan_dep_upgrades, extras,
                                              context)
            if problem is None:
                return extras if is_closed(chosen) else None
            for pkg_key, version_text in options_for(chosen, problem):
                found = visit_first({**chosen, pkg_key: version_text})
                if found is not None:
                    return found
            return None

        for target in targets:
            found = visit_first({key: target})
            if found is not None:
                return found
        return None

    best = None
    seen_min = set()

    def visit_min(chosen):
        nonlocal best
        if best is not None and len(chosen) >= len(best):
            return
        state = frozenset(chosen.items())
        if state in seen_min:
            return
        seen_min.add(state)
        if not cost_ok(chosen):
            return
        extras = extras_of(chosen)
        problem = requirement_problem_dep(svc, dep_id, plan_dep_upgrades, extras, context)
        if problem is None:
            if is_closed(chosen):
                if best is None or len(chosen) < len(best):
                    best = extras
            return
        for pkg_key, version_text in options_for(chosen, problem):
            visit_min({**chosen, pkg_key: version_text})

    for target in targets:
        visit_min({key: target})
    return best


class _PlanState:
    def __init__(self, svc, slots, context, plan_upgrades=None):
        self.svc = svc
        self.slots = slots
        self.context = context
        self.upgrades = []
        self.done = set()
        self.by_dep = {}
        self.groups = set()
        self.plain = 0
        for upgrade in plan_upgrades or []:
            self.add(upgrade)

    def cost(self):
        return self.plain + len(self.groups)

    def can_add_cost(self, upgrade):
        if upgrade["ecosystem"] == "plain":
            return self.cost() + 1
        group = (upgrade["ecosystem"], upgrade["package"],
                 self.context.order(upgrade["ecosystem"], upgrade["version"]))
        return self.cost() + (0 if group in self.groups else 1)

    def add(self, upgrade):
        self.upgrades.append(upgrade)
        key = (upgrade["ecosystem"], upgrade["package"])
        self.done.add((upgrade["deployment_id"], key))
        self.by_dep.setdefault(upgrade["deployment_id"], []).append(upgrade)
        if upgrade["ecosystem"] == "plain":
            self.plain += 1
        else:
            self.groups.add((upgrade["ecosystem"], upgrade["package"],
                             self.context.order(upgrade["ecosystem"],
                                                upgrade["version"])))

    def info(self):
        return {"done": set(self.done), "by_dep": self.by_dep,
                "groups": self.groups, "plain": self.plain,
                "cost": self.plain + len(self.groups)}


def compute_reference_plan(svc, day, slots, context=None):
    """Stage-3 starting policy."""
    if slots <= 0:
        return []
    if context is None:
        context = PlanContext(svc, day)
    frozen = svc.frozen_set(day)
    weekday = day % 7
    candidates = []
    exposure_by_key = {}
    for exp in svc._plan_exposures(day):
        dep_id = exp["deployment_id"]
        exposure_by_key[(dep_id, exp["advisory_id"])] = exp
        if exp.get("accepted_until") is not None:
            continue
        if dep_id in frozen:
            continue
        dep = svc.deployments[dep_id]
        if weekday not in dep["windows"]:
            continue
        ecosystem = exp["ecosystem"]
        package = exp["package"]
        closer = context.oldest_closer(ecosystem, package, exp["version"],
                                       exp["advisory_id"])
        if closer is None:
            continue
        weight = _weight(svc, exp, day)
        candidates.append((-weight, dep_id, exp["advisory_id"], ecosystem, package))
    candidates.sort(key=lambda item: (item[0], item[1], item[2]))
    state = _PlanState(svc, slots, context)

    meta = []
    candidates_by_dep = {}
    group_candidates = {}
    for _neg_weight, dep_id, advisory_id, ecosystem, package in candidates:
        key = (ecosystem, package)
        dep = svc.deployments[dep_id]
        running_text = dep["packages"].get(key)
        if running_text is None:
            continue
        running_order = context.order(ecosystem, running_text)
        if running_order is None:
            continue
        ranges = svc.ranges_parsed[advisory_id]
        closing = []
        for order_value, entry in svc.releases_sorted.get(key, ()):
            if order_value <= running_order:
                continue
            if entry["yanked_day"] is not None:
                continue
            if in_ranges(order_value, ranges):
                continue
            closing.append((order_value, entry["version"]))
        if not closing:
            continue
        index = len(meta)
        info = {"dep_id": dep_id, "advisory_id": advisory_id,
                "ecosystem": ecosystem, "package": package, "key": key,
                "pair": (dep_id, key), "closing": closing}
        meta.append(info)
        candidates_by_dep.setdefault(dep_id, []).append(index)
        if ecosystem != "plain":
            for order_value, _version_text in closing:
                group_candidates.setdefault(
                    (ecosystem, package, order_value), []).append(index)
    total = len(meta)
    dirty = [True] * total
    heap = list(range(total))
    heapq.heapify(heap)

    def mark_dirty(indices):
        for index in indices:
            if index < total and not dirty[index]:
                dirty[index] = True
                heapq.heappush(heap, index)

    def add_and_mark(upgrade):
        ecosystem = upgrade["ecosystem"]
        package = upgrade["package"]
        version_text = upgrade["version"]
        dep_id = upgrade["deployment_id"]
        new_group = False
        group = None
        if ecosystem != "plain":
            group = (ecosystem, package,
                     context.order(ecosystem, version_text))
            new_group = group not in state.groups
        state.add(upgrade)
        mark_dirty(candidates_by_dep.get(dep_id, ()))
        if new_group:
            mark_dirty(group_candidates.get(group, ()))

    def try_candidate(info):
        dep_id = info["dep_id"]
        key = info["key"]
        if (dep_id, key) in state.done:
            return None
        dep_upgrades = state.by_dep.get(dep_id, [])
        for _order_value, version_text in info["closing"]:
            upgrade = {"deployment_id": dep_id, "ecosystem": info["ecosystem"],
                       "package": info["package"], "version": version_text}
            if state.can_add_cost(upgrade) > slots:
                continue
            if requirement_problem_dep(svc, dep_id, dep_upgrades, [upgrade],
                                       context) is not None:
                continue
            return upgrade
        return None

    def single_walk():
        while heap:
            index = heapq.heappop(heap)
            if not dirty[index]:
                continue
            dirty[index] = False
            info = meta[index]
            if info["pair"] in state.done:
                continue
            upgrade = try_candidate(info)
            if upgrade is not None:
                add_and_mark(upgrade)
                return True
        return False

    while True:
        while single_walk():
            pass
        added_set = False
        info_plan = state.info()
        for info in meta:
            dep_id = info["dep_id"]
            if info["pair"] in state.done:
                continue
            exposure = exposure_by_key.get((dep_id, info["advisory_id"]))
            if exposure is None:
                continue
            extras = find_closing_set(svc, state.upgrades, slots, day, dep_id,
                                      exposure, context, minimal=True,
                                      plan_info=info_plan)
            if extras:
                for upgrade in extras:
                    add_and_mark(upgrade)
                added_set = True
                break
        if not added_set:
            break
    return state.upgrades


def validate_policy_result(svc, upgrades, day, slots, context=None):
    """Return True when `upgrades` satisfies stage-3 rule 3 and rule 4."""
    if type(upgrades) is not list:
        return False
    if context is None:
        context = PlanContext(svc, day)
    frozen = svc.frozen_set(day)
    weekday = day % 7
    pairs = set()
    groups = set()
    plain_count = 0
    by_dep = {}
    for upgrade in upgrades:
        if type(upgrade) is not dict:
            return False
        if set(upgrade.keys()) != {"deployment_id", "ecosystem", "package", "version"}:
            return False
        if not all(type(upgrade[k]) is str
                   for k in ("deployment_id", "ecosystem", "package", "version")):
            return False
        dep_id = upgrade["deployment_id"]
        ecosystem = upgrade["ecosystem"]
        package = upgrade["package"]
        version_text = upgrade["version"]
        if ecosystem not in ECOSYSTEM_SET:
            return False
        dep = svc.deployments.get(dep_id)
        if dep is None:
            return False
        if dep_id in frozen:
            return False
        if weekday not in dep["windows"]:
            return False
        package_key = (ecosystem, package)
        running_text = dep["packages"].get(package_key)
        if running_text is None:
            return False
        pair = (dep_id, ecosystem, package)
        if pair in pairs:
            return False
        target_order = context.order(ecosystem, version_text)
        if target_order is None:
            return False
        lookup = svc.release_lookup.get(package_key)
        if lookup is None or target_order not in lookup:
            return False
        entry = lookup[target_order]
        if entry["yanked_day"] is not None:
            return False
        running_order = context.order(ecosystem, running_text)
        if running_order is None or not (running_order < target_order):
            return False
        pairs.add(pair)
        by_dep.setdefault(dep_id, []).append(upgrade)
        if ecosystem == "plain":
            plain_count += 1
        else:
            groups.add((ecosystem, package, target_order))
    cost = plain_count + len(groups)
    if cost > slots:
        return False
    for dep_id, dep_upgrades in by_dep.items():
        if requirement_problem_dep(svc, dep_id, dep_upgrades, [], context) is not None:
            return False
    if cost < slots:
        plan_info = build_plan_info(svc, upgrades, context)
        for exp in svc._plan_exposures(day):
            if exp.get("accepted_until") is not None:
                continue
            dep_id = exp["deployment_id"]
            if dep_id in frozen:
                continue
            dep = svc.deployments[dep_id]
            if weekday not in dep["windows"]:
                continue
            key = (exp["ecosystem"], exp["package"])
            if (dep_id, exp["ecosystem"], exp["package"]) in pairs:
                continue
            if find_closing_set(svc, upgrades, slots, day, dep_id, exp, context,
                                minimal=False, plan_info=plan_info) is not None:
                return False
    return True


class PolicyRunner:
    def __init__(self):
        self._module = None
        self._function = None
        self._load_error = None
        self._tried = False

    def _load(self):
        if self._tried:
            return
        self._tried = True
        try:
            if not os.path.exists(POLICY_PATH):
                self._load_error = "policy module not found"
                return
            spec = importlib.util.spec_from_file_location("exposure_policy_s3", POLICY_PATH)
            module = importlib.util.module_from_spec(spec)
            sys.modules["exposure_policy_s3"] = module
            spec.loader.exec_module(module)
            function = getattr(module, "plan_upgrades", None)
            if not callable(function):
                function = getattr(module, "build_plan", None)
            if not callable(function):
                self._load_error = "policy module has no plan_upgrades or build_plan"
                return
            self._module = module
            self._function = function
        except Exception as exc:  # noqa: BLE001
            self._load_error = str(exc)

    def call(self, snapshot):
        self._load()
        if self._module is None or self._function is None:
            raise RuntimeError(self._load_error or "policy module unavailable")
        function = self._function
        holder = {}

        def run():
            try:
                holder["value"] = function(snapshot)
            except BaseException as exc:  # noqa: BLE001
                holder["error"] = exc

        started = time.monotonic()
        thread = threading.Thread(target=run, name="policy-call", daemon=True)
        thread.start()
        thread.join(POLICY_WAIT_SECONDS)
        if thread.is_alive():
            raise TimeoutError("policy module exceeded the wait limit")
        if "error" in holder:
            raise RuntimeError(str(holder["error"]))
        if time.monotonic() - started > POLICY_WAIT_SECONDS:
            raise TimeoutError("policy module exceeded the wait limit")
        return holder.get("value")
