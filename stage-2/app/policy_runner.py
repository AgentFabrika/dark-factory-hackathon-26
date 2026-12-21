"""Policy snapshot, stage-2 starting policy, optimized-plan validation and invocation."""

import importlib.util
import os
import sys
import threading
import time

from .versions import ECOSYSTEM_SET, in_ranges, version_order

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
    }


class PlanContext:
    """Per-request caches for ecosystem orders and the oldest closing release."""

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
    by_dep = {dep_id: {"opened": 0, "closed": 0, "open_days": 0}
              for dep_id in svc.deployments}
    opened_by_day = {}
    closed_by_day = {}
    closed_count = 0
    current_day = max(day, svc.accepted_day)
    for exp in svc.exposures_all:
        dep_id = exp["deployment_id"]
        entry = by_dep.get(dep_id)
        if entry is None:
            entry = {"opened": 0, "closed": 0, "open_days": 0}
            by_dep[dep_id] = entry
        entry["opened"] += 1
        opened_text = str(exp["opened_day"])
        opened_by_day[opened_text] = opened_by_day.get(opened_text, 0) + 1
        if exp["closed_day"] is not None:
            closed = exp["closed_day"]
            closed_count += 1
            entry["closed"] += 1
            closed_text = str(closed)
            closed_by_day[closed_text] = closed_by_day.get(closed_text, 0) + 1
            held = max(0, closed - exp["opened_day"])
        else:
            held = max(0, current_day - exp["opened_day"] + 1)
        entry["open_days"] += held
    return {
        "opened_count": len(svc.exposures_all),
        "closed_count": closed_count,
        "opened_by_day": opened_by_day,
        "closed_by_day": closed_by_day,
        "by_deployment": by_dep,
    }


def build_snapshot(svc, day, slots):
    """Fresh JSON-serialisable snapshot handed to the stage-2 policy module."""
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
        })
    releases_by_package = {}
    for key in sorted(svc.releases_sorted, key=lambda k: (k[0], k[1])):
        rows = []
        for _order, entry in svc.releases_sorted[key]:
            rows.append({"version": entry["version"], "day": entry["day"],
                         "yanked": entry["yanked_day"] is not None,
                         "yanked_day": entry["yanked_day"]})
        releases_by_package[f"{key[0]}/{key[1]}"] = rows
    yanked_releases = []
    for entry in svc.releases:
        if entry["yanked_day"] is not None:
            yanked_releases.append({"ecosystem": entry["ecosystem"],
                                    "package": entry["package"],
                                    "version": entry["version"]})
    advisories = [_advisory_view(svc.advisories[a]) for a in sorted(svc.advisories)]
    exposures = []
    for key in sorted(svc.exposures_open):
        exp = svc.exposures_open[key]
        advisory = svc.advisories[exp["advisory_id"]]
        exposures.append({
            "deployment_id": exp["deployment_id"],
            "advisory_id": exp["advisory_id"],
            "ecosystem": exp["ecosystem"],
            "package": exp["package"],
            "version": exp["version"],
            "opened_day": exp["opened_day"],
            "fix_by": exp["fix_by"],
            "exploited": advisory["exploited_day"] is not None,
            "overdue": day > exp["fix_by"],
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
    exploited = advisory["exploited_day"] is not None and advisory["exploited_day"] <= day
    overdue = day > exp["fix_by"]
    return (dep["criticality"] * advisory["severity"]
            * (10 if exploited else 1)
            * (5 if overdue else 1))


def compute_reference_plan(svc, day, slots, context=None):
    """Stage-2 starting policy: stage-1 §14 with ecosystems, shared slots, freezes, yanks."""
    if slots <= 0:
        return []
    if context is None:
        context = PlanContext(svc, day)
    frozen = svc.frozen_set(day)
    weekday = day % 7
    candidates = []
    for exp in svc.exposures_open.values():
        dep_id = exp["deployment_id"]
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
    planned_pairs = set()
    planned_groups = set()
    plain_count = 0
    upgrades = []
    for _neg_weight, dep_id, advisory_id, ecosystem, package in candidates:
        pair = (dep_id, ecosystem, package)
        if pair in planned_pairs:
            continue
        dep = svc.deployments[dep_id]
        package_key = (ecosystem, package)
        running_text = dep["packages"].get(package_key)
        if running_text is None:
            continue
        running_order = context.order(ecosystem, running_text)
        if running_order is None:
            continue
        ranges = svc.ranges_parsed[advisory_id]
        current_cost = plain_count + len(planned_groups)
        chosen = None
        for order_value, entry in svc.releases_sorted.get(package_key, ()):
            if order_value <= running_order:
                continue
            if entry["yanked_day"] is not None:
                continue
            if in_ranges(order_value, ranges):
                continue
            if ecosystem == "plain":
                added = 1
            else:
                added = 0 if (ecosystem, package, order_value) in planned_groups else 1
            if current_cost + added <= slots:
                chosen = (entry["version"], order_value)
                break
        if chosen is None:
            continue
        version_text, order_value = chosen
        planned_pairs.add(pair)
        if ecosystem == "plain":
            plain_count += 1
        else:
            planned_groups.add((ecosystem, package, order_value))
        upgrades.append({"deployment_id": dep_id, "ecosystem": ecosystem,
                         "package": package, "version": version_text})
    return upgrades


def validate_policy_result(svc, upgrades, day, slots, context=None):
    """Return True when `upgrades` satisfies stage-2 rules 3 and 4 for `day`/`slots`."""
    if type(upgrades) is not list:
        return False
    if context is None:
        context = PlanContext(svc, day)
    frozen = svc.frozen_set(day)
    weekday = day % 7
    pairs = set()
    groups = set()
    plain_count = 0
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
        if ecosystem == "plain":
            plain_count += 1
        else:
            groups.add((ecosystem, package, target_order))
    cost = plain_count + len(groups)
    if cost > slots:
        return False
    if cost < slots:
        for exp in svc.exposures_open.values():
            dep_id = exp["deployment_id"]
            if dep_id in frozen:
                continue
            dep = svc.deployments[dep_id]
            if weekday not in dep["windows"]:
                continue
            ecosystem = exp["ecosystem"]
            package = exp["package"]
            if (dep_id, ecosystem, package) in pairs:
                continue
            package_key = (ecosystem, package)
            running_text = dep["packages"].get(package_key, exp["version"])
            if context.oldest_closer(ecosystem, package, running_text,
                                     exp["advisory_id"]) is not None:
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
            spec = importlib.util.spec_from_file_location("exposure_policy_s2", POLICY_PATH)
            module = importlib.util.module_from_spec(spec)
            sys.modules["exposure_policy_s2"] = module
            spec.loader.exec_module(module)
            function = getattr(module, "build_plan", None)
            if not callable(function):
                function = getattr(module, "plan_upgrades", None)
            if not callable(function):
                self._load_error = "policy module has no build_plan or plan_upgrades"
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
