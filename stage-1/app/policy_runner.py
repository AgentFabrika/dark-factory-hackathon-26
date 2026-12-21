"""Policy snapshot, reference plan (spec §14), optimized-plan validation and invocation.

The service talks to the Optimizer's module through `build_plan(snapshot) -> list[dict]`,
runs it with a bounded wait, validates the returned plan against spec §1 rules 3 and 4, and
falls back to the starting policy of §14 on any failure.
"""

import copy
import importlib.util
import os
import sys
import threading
import time

from .versions import in_ranges, parse_version

POLICY_WAIT_SECONDS = 0.5
POLICY_BUDGET_MS = 400
ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
POLICY_PATH = os.path.join(ROOT_DIR, "policy.py")


class PlanContext:
    """Per-request caches for finding the oldest closing release."""

    def __init__(self, svc, day):
        self.svc = svc
        self.day = day
        self.closer_cache = {}
        self.parsed_cache = {}

    def parsed(self, version_text):
        result = self.parsed_cache.get(version_text)
        if result is None:
            result = parse_version(version_text)
            self.parsed_cache[version_text] = result
        return result

    def oldest_closer(self, package, running_text, advisory_id):
        key = (package, running_text, advisory_id)
        if key in self.closer_cache:
            return self.closer_cache[key]
        running = self.parsed(running_text)
        if running is None:
            self.closer_cache[key] = None
            return None
        ranges = self.svc.ranges_parsed[advisory_id]
        result = None
        for version_tuple, version_text in self.svc.versions_sorted.get(package, ()):
            if version_tuple > running and not in_ranges(version_tuple, ranges):
                result = version_text
                break
        self.closer_cache[key] = result
        return result


def _advisory_view(advisory):
    return {
        "advisory_id": advisory["advisory_id"],
        "package": advisory["package"],
        "ranges": [{"introduced": r["introduced"], "fixed": r["fixed"]}
                   for r in advisory["ranges"]],
        "severity": advisory["severity"],
        "likelihood": advisory["likelihood"],
        "published_day": advisory["published_day"],
        "exploited_day": advisory["exploited_day"],
    }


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
    """Deep-copied JSON-serialisable snapshot handed to the policy module.

    Includes the full histories of releases, advisories, changes and plans and bounded
    summaries for scans and exposure lifetimes, matching the Optimizer's CONTRACT.
    """
    deployments = []
    for dep_id in sorted(svc.deployments):
        dep = svc.deployments[dep_id]
        deployments.append({
            "deployment_id": dep["deployment_id"],
            "team_id": dep["team_id"],
            "criticality": dep["criticality"],
            "windows": list(dep["windows"]),
            "packages": [{"package": p, "version": dep["packages"][p]}
                         for p in sorted(dep["packages"])],
            "last_scan_day": dep["last_scan_day"],
        })
    releases = [{"package": row["package"], "version": row["version"], "day": row["day"]}
                for row in svc.releases]
    releases_by_package = {}
    for row in svc.releases:
        releases_by_package.setdefault(row["package"], []).append(
            {"version": row["version"], "day": row["day"]})
    advisories = [_advisory_view(svc.advisories[a]) for a in sorted(svc.advisories)]
    exposures = []
    for key in sorted(svc.exposures_open):
        exp = svc.exposures_open[key]
        adv = svc.advisories[exp["advisory_id"]]
        exposures.append({
            "deployment_id": exp["deployment_id"],
            "advisory_id": exp["advisory_id"],
            "package": exp["package"],
            "version": exp["version"],
            "opened_day": exp["opened_day"],
            "fix_by": exp["fix_by"],
            "exploited": adv["exploited_day"] is not None,
            "overdue": day > exp["fix_by"],
        })
    changes = [copy.deepcopy(row) for row in svc.changes]
    plans = [{"day": plan["day"], "slots": plan["slots"],
              "upgrades": [dict(u) for u in plan["upgrades"]]}
             for plan in svc.plans_list]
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
        "advisories": advisories,
        "open_exposures": exposures,
        "scan_summary": _scan_summary(svc),
        "changes": changes,
        "change_summary": _change_summary(svc),
        "plans": plans,
        "plan_summary": _plan_summary(svc),
        "exposure_summary": _exposure_summary(svc, day),
    }


def _weight(svc, exp, day):
    dep = svc.deployments[exp["deployment_id"]]
    adv = svc.advisories[exp["advisory_id"]]
    exploited = adv["exploited_day"] is not None and adv["exploited_day"] <= day
    overdue = day > exp["fix_by"]
    return (dep["criticality"] * adv["severity"]
            * (10 if exploited else 1)
            * (5 if overdue else 1))


def compute_reference_plan(svc, day, slots, context=None):
    """Starting policy of spec §14."""
    if slots <= 0:
        return []
    if context is None:
        context = PlanContext(svc, day)
    weekday = day % 7
    candidates = []
    for exp in svc.exposures_open.values():
        dep = svc.deployments[exp["deployment_id"]]
        if weekday not in dep["windows"]:
            continue
        package = exp["package"]
        closer = context.oldest_closer(package, exp["version"], exp["advisory_id"])
        if closer is None:
            continue
        weight = _weight(svc, exp, day)
        candidates.append((-weight, exp["deployment_id"], exp["advisory_id"],
                           package, closer))
    candidates.sort(key=lambda item: (item[0], item[1], item[2]))
    planned = set()
    upgrades = []
    for _neg_weight, dep_id, _adv_id, package, closer in candidates:
        if len(upgrades) >= slots:
            break
        pair = (dep_id, package)
        if pair in planned:
            continue
        planned.add(pair)
        upgrades.append({"deployment_id": dep_id, "package": package, "version": closer})
    return upgrades


def validate_policy_result(svc, upgrades, day, slots, context=None):
    """Return True when `upgrades` satisfies spec §1 rules 3 and 4 for `day`/`slots`."""
    if type(upgrades) is not list:
        return False
    if len(upgrades) > slots:
        return False
    if context is None:
        context = PlanContext(svc, day)
    weekday = day % 7
    pairs = set()
    for upgrade in upgrades:
        if type(upgrade) is not dict:
            return False
        if set(upgrade.keys()) != {"deployment_id", "package", "version"}:
            return False
        if not all(type(upgrade[k]) is str for k in ("deployment_id", "package", "version")):
            return False
        dep_id = upgrade["deployment_id"]
        package = upgrade["package"]
        version_text = upgrade["version"]
        dep = svc.deployments.get(dep_id)
        if dep is None:
            return False
        if weekday not in dep["windows"]:
            return False
        running_text = dep["packages"].get(package)
        if running_text is None:
            return False
        pair = (dep_id, package)
        if pair in pairs:
            return False
        version_tuple = parse_version(version_text)
        if version_tuple is None:
            return False
        if (package, version_text) not in svc.release_set:
            return False
        running_tuple = context.parsed(running_text)
        if running_tuple is None or not (running_tuple < version_tuple):
            return False
        pairs.add(pair)
    if len(upgrades) < slots:
        for exp in svc.exposures_open.values():
            dep = svc.deployments[exp["deployment_id"]]
            if weekday not in dep["windows"]:
                continue
            package = exp["package"]
            if (exp["deployment_id"], package) in pairs:
                continue
            running_text = dep["packages"].get(package, exp["version"])
            if context.oldest_closer(package, running_text, exp["advisory_id"]) is not None:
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
            spec = importlib.util.spec_from_file_location("exposure_policy", POLICY_PATH)
            module = importlib.util.module_from_spec(spec)
            sys.modules["exposure_policy"] = module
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
        """Call the module with a bounded wait.  Returns its result or raises."""
        self._load()
        if self._module is None or self._function is None:
            raise RuntimeError(self._load_error or "policy module unavailable")
        function = self._function
        holder = {}

        def run():
            try:
                # `snapshot` is a fresh copy owned by this call; the module may keep or
                # mutate it without touching service state.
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
