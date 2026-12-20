"""Durable state for the Stage 3 Exposure service."""
from __future__ import annotations

import copy
import hashlib
import json
import os
import threading

from . import plan_rules
from .plan_rules import ReleaseCatalog, group_upgrades, rule4_violation
from .validation import ValidationFailed, is_int
from .versions import (
    ECOSYSTEMS,
    fix_by_days,
    in_ranges,
    parse_version,
    valid_ecosystem,
    valid_id,
    valid_package,
    valid_version,
)

EXPORT_FORMAT = "nxcore-exposure-state"
EXPORT_VERSION = 3

STATE_FIELDS_V1 = {
    "highest_day", "team_tokens", "role_tokens", "all_tokens", "deployments",
    "releases", "advisories", "scans", "changes", "token_events", "exposures",
    "plans", "idempotency",
}

STATE_FIELDS_V2 = {
    "highest_day", "team_tokens", "role_tokens", "all_tokens", "deployments",
    "releases", "yanks", "advisories", "scans", "changes", "token_events",
    "freezes", "exposures", "plans", "idempotency",
}

STATE_FIELDS_V3 = STATE_FIELDS_V2 | {"history_floor", "initial_deployments"}


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False)


class State:
    def __init__(self, data_dir):
        self.data_dir = data_dir
        self.lock = threading.RLock()
        os.makedirs(data_dir, exist_ok=True)
        self.log_path = os.path.join(data_dir, "state.log")
        self._clear()
        self._replay()
        self._fd = os.open(self.log_path,
                           os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)

    # ---- base state -----------------------------------------------------

    def _clear(self):
        self.highest_day = 0
        self.team_tokens = {}
        self.role_tokens = {}
        self.all_tokens = set()
        self.active_tokens = {}
        self.deployments = {}
        self.releases = {}
        self.release_log = []
        self.yank_events = []
        self.advisories = {}
        self.advisories_by_package = {}
        self.scans = []
        self.changes = []
        self.token_events = []
        self.freezes = []
        self.exposure_records = []
        self.open_exposures = {}
        self.plans = {}
        self.idempotency = {}
        self.history_floor = 0
        self.initial_deployments = {}

    def _reindex_tokens(self):
        self.active_tokens = {}
        for team_id, token in self.team_tokens.items():
            self.active_tokens[token] = "team:" + team_id
        for role in ("feed", "scanner", "ops"):
            token = self.role_tokens.get(role)
            if token is not None:
                self.active_tokens[token] = "role:" + role

    # ---- persistence ----------------------------------------------------

    def _write_all(self, data):
        view = memoryview(data)
        while view:
            written = os.write(self._fd, view)
            view = view[written:]

    def log(self, record):
        line = json.dumps(record, ensure_ascii=False,
                          separators=(",", ":")).encode("utf-8") + b"\n"
        self._write_all(line)

    def _replay(self):
        if not os.path.exists(self.log_path):
            return
        with open(self.log_path, "rb") as handle:
            data = handle.read()
        offset = 0
        valid_end = 0
        while offset < len(data):
            newline = data.find(b"\n", offset)
            if newline < 0:
                break
            try:
                record = json.loads(data[offset:newline].decode("utf-8"))
            except Exception:
                break
            self._apply_record(record)
            valid_end = newline + 1
            offset = newline + 1
        if valid_end < len(data):
            with open(self.log_path, "r+b") as handle:
                handle.truncate(valid_end)
                handle.flush()
                os.fsync(handle.fileno())

    def _apply_record(self, record):
        op = record.get("op")
        if op == "reset":
            self.apply_reset(record["body"])
        elif op == "import":
            parsed = _parse_document(record["document"])
            self._set_parsed(parsed)
        elif op == "release":
            self.apply_release(record["ecosystem"], record["package"],
                               record["version"], record["day"],
                               record.get("requires", []))
            self._put_record_idem(record)
        elif op == "yank":
            self.apply_yank(record["ecosystem"], record["package"],
                            record["version"], record["day"])
            self._put_record_idem(record)
        elif op == "advisory":
            self.apply_advisory(record["advisory"], record["day"])
            self._put_record_idem(record)
        elif op == "exploited":
            self.apply_exploited(record["advisory_id"], record["day"])
            self._put_record_idem(record)
        elif op == "scan":
            self.apply_scan(record["deployment_id"], record["day"],
                            record["packages"])
            self._put_record_idem(record)
        elif op == "change":
            self.apply_change(record["deployment_id"], record["day"],
                              record.get("criticality"), record.get("windows"))
            self._put_record_idem(record)
        elif op == "freeze":
            self.apply_freeze(record["deployment_id"], record["from"],
                              record["until"], record["day"])
            self._put_record_idem(record)
        elif op == "token":
            self.apply_token(record["kind"], record["name"], record["new_token"],
                             record["day"])
            self._put_record_idem(record)
        elif op == "plan":
            self.record_plan(record["day"], record["slots"], record["upgrades"])
            self._put_record_idem(record)
        elif op == "idem":
            self.idem_put(record["caller"], record["key"], record["entry"])
        else:
            raise ValueError("unknown log record")

    def _put_record_idem(self, record):
        if "caller" in record and "key" in record and "entry" in record:
            self.idem_put(record["caller"], record["key"], record["entry"])

    # ---- reset and import ----------------------------------------------

    def apply_reset(self, body):
        self._clear()
        for team in body["teams"]:
            self.team_tokens[team["team_id"]] = team["token"]
            self.all_tokens.add(team["token"])
        for role, key in (("feed", "feed_token"), ("scanner", "scanner_token"),
                          ("ops", "ops_token")):
            token = body[key]
            self.role_tokens[role] = token
            self.all_tokens.add(token)
        for deployment in body["deployments"]:
            self.deployments[deployment["deployment_id"]] = {
                "team_id": deployment["team_id"],
                "criticality": deployment["criticality"],
                "windows": list(deployment["windows"]),
                "packages": {},
                "last_scan_day": None,
            }
        self.initial_deployments = {
            deployment_id: {"criticality": dep["criticality"],
                            "windows": list(dep["windows"])}
            for deployment_id, dep in self.deployments.items()
        }
        self.history_floor = 0
        self._reindex_tokens()
        self.highest_day = 0

    def _export_state(self):
        deployments = {}
        for dep_id, dep in self.deployments.items():
            packages = [
                {"ecosystem": ecosystem, "package": package,
                 "version": dep["packages"][(ecosystem, package)]}
                for ecosystem, package in sorted(dep["packages"])
            ]
            deployments[dep_id] = {
                "team_id": dep["team_id"],
                "criticality": dep["criticality"],
                "windows": list(dep["windows"]),
                "packages": packages,
                "last_scan_day": dep["last_scan_day"],
            }
        return {
            "highest_day": self.highest_day,
            "team_tokens": dict(self.team_tokens),
            "role_tokens": {role: token
                            for role, token in self.role_tokens.items()
                            if role in ("feed", "scanner", "ops")},
            "all_tokens": sorted(self.all_tokens),
            "deployments": deployments,
            "releases": [copy.deepcopy(row) for row in self.release_log],
            "yanks": [copy.deepcopy(row) for row in self.yank_events],
            "history_floor": self.history_floor,
            "initial_deployments": copy.deepcopy(self.initial_deployments),
            "advisories": {aid: copy.deepcopy(adv)
                           for aid, adv in self.advisories.items()},
            "scans": copy.deepcopy(self.scans),
            "changes": copy.deepcopy(self.changes),
            "token_events": copy.deepcopy(self.token_events),
            "freezes": copy.deepcopy(self.freezes),
            "exposures": [copy.deepcopy(row)
                          for row in self.exposure_records],
            "plans": [copy.deepcopy(self.plans[day])
                      for day in sorted(self.plans)],
            "idempotency": {
                caller: {key: copy.deepcopy(entry)
                         for key, entry in entries.items()}
                for caller, entries in self.idempotency.items()
            },
        }

    def export_document(self):
        state = self._export_state()
        checksum = hashlib.sha256(_canonical(state).encode("utf-8")).hexdigest()
        return {"format": EXPORT_FORMAT, "version": EXPORT_VERSION,
                "checksum": checksum, "state": state}

    def prepare_import(self, document):
        return _parse_document(document)

    def apply_import(self, parsed):
        self._set_parsed(parsed)

    def _set_parsed(self, parsed):
        for key, value in parsed.items():
            setattr(self, key, value)

    # ---- idempotency ----------------------------------------------------

    def idem_get(self, caller, key):
        return self.idempotency.get(caller, {}).get(key)

    def idem_put(self, caller, key, entry):
        self.idempotency.setdefault(caller, {})[key] = entry

    # ---- exposures ------------------------------------------------------

    def _open_exposure(self, deployment_id, advisory_id, ecosystem, package,
                       version, day):
        key = (deployment_id, advisory_id)
        if key in self.open_exposures:
            return
        advisory = self.advisories[advisory_id]
        record = {
            "deployment_id": deployment_id,
            "advisory_id": advisory_id,
            "ecosystem": ecosystem,
            "package": package,
            "version": version,
            "opened_day": day,
            "fix_by": day + fix_by_days(advisory["severity"]),
            "closed_day": None,
        }
        self.exposure_records.append(record)
        self.open_exposures[key] = record

    def _recompute_exposures(self, deployment_id, day):
        running = self.deployments[deployment_id]["packages"]
        holding = {}
        for (ecosystem, package), version in running.items():
            for advisory_id in self.advisories_by_package.get(
                    (ecosystem, package), ()):
                advisory = self.advisories[advisory_id]
                if in_ranges(version, advisory["ranges"], ecosystem):
                    holding[advisory_id] = (ecosystem, package, version)
        for dep_id, advisory_id in sorted(list(self.open_exposures)):
            if dep_id != deployment_id:
                continue
            if advisory_id not in holding:
                record = self.open_exposures.pop((dep_id, advisory_id))
                record["closed_day"] = day
        for advisory_id in sorted(holding):
            key = (deployment_id, advisory_id)
            advisory = self.advisories[advisory_id]
            ecosystem = advisory["ecosystem"]
            package = advisory["package"]
            version = running[(ecosystem, package)]
            record = self.open_exposures.get(key)
            if record is not None:
                record["version"] = version
            else:
                self._open_exposure(deployment_id, advisory_id, ecosystem,
                                    package, version, day)

    # ---- mutations ------------------------------------------------------

    def apply_release(self, ecosystem, package, version, day, requires=None):
        key = parse_version(version, ecosystem)
        versions = self.releases.setdefault((ecosystem, package), {})
        requires = copy.deepcopy(requires or [])
        versions[key] = {"version": version, "day": day, "yanked": False,
                         "requires": requires}
        self.release_log.append({"ecosystem": ecosystem, "package": package,
                                 "version": version, "day": day,
                                 "requires": copy.deepcopy(requires)})
        self.highest_day = max(self.highest_day, day)

    def apply_yank(self, ecosystem, package, version, day):
        key = parse_version(version, ecosystem)
        record = self.releases[(ecosystem, package)][key]
        record["yanked"] = True
        self.yank_events.append({"ecosystem": ecosystem, "package": package,
                                 "version": record["version"], "day": day})
        self.highest_day = max(self.highest_day, day)

    def apply_freeze(self, deployment_id, start, until, day):
        self.freezes.append({"deployment_id": deployment_id, "from": start,
                             "until": until, "day": day})
        self.highest_day = max(self.highest_day, day)

    def apply_advisory(self, advisory, day):
        advisory_id = advisory["advisory_id"]
        self.advisories[advisory_id] = advisory
        key = (advisory["ecosystem"], advisory["package"])
        self.advisories_by_package.setdefault(key, []).append(advisory_id)
        self.highest_day = max(self.highest_day, day)
        ecosystem = advisory["ecosystem"]
        package = advisory["package"]
        for deployment_id in sorted(self.deployments):
            packages = self.deployments[deployment_id]["packages"]
            version = packages.get((ecosystem, package))
            if version is not None and \
                    in_ranges(version, advisory["ranges"], ecosystem):
                self._open_exposure(deployment_id, advisory_id, ecosystem,
                                    package, version, day)

    def apply_exploited(self, advisory_id, day):
        self.advisories[advisory_id]["exploited_day"] = day
        self.highest_day = max(self.highest_day, day)

    def apply_scan(self, deployment_id, day, packages):
        deployment = self.deployments[deployment_id]
        new_packages = {(row["ecosystem"], row["package"]): row["version"]
                        for row in packages}
        deployment["packages"] = new_packages
        deployment["last_scan_day"] = day
        self.scans.append({
            "deployment_id": deployment_id,
            "day": day,
            "packages": [{"ecosystem": row["ecosystem"],
                          "package": row["package"],
                          "version": row["version"]} for row in packages],
        })
        self.highest_day = max(self.highest_day, day)
        self._recompute_exposures(deployment_id, day)

    def apply_change(self, deployment_id, day, criticality, windows):
        deployment = self.deployments[deployment_id]
        record = {"deployment_id": deployment_id, "day": day}
        if criticality is not None:
            deployment["criticality"] = criticality
            record["criticality"] = criticality
        if windows is not None:
            deployment["windows"] = list(windows)
            record["windows"] = list(windows)
        self.changes.append(record)
        self.highest_day = max(self.highest_day, day)

    def apply_token(self, kind, name, new_token, day):
        if kind == "role":
            old = self.role_tokens[name]
            del self.active_tokens[old]
            self.role_tokens[name] = new_token
            self.active_tokens[new_token] = "role:" + name
            event = {"day": day, "token": new_token, "role": name}
        else:
            old = self.team_tokens[name]
            del self.active_tokens[old]
            self.team_tokens[name] = new_token
            self.active_tokens[new_token] = "team:" + name
            event = {"day": day, "token": new_token, "team_id": name}
        self.all_tokens.add(new_token)
        self.token_events.append(event)
        self.highest_day = max(self.highest_day, day)

    def record_plan(self, day, slots, upgrades):
        self.plans[day] = {"day": day, "slots": slots,
                           "upgrades": [dict(item) for item in upgrades]}
        self.highest_day = max(self.highest_day, day)

    # ---- views ----------------------------------------------------------

    def deployment_view(self, deployment_id):
        deployment = self.deployments[deployment_id]
        return {
            "deployment_id": deployment_id,
            "team_id": deployment["team_id"],
            "criticality": deployment["criticality"],
            "windows": list(deployment["windows"]),
            "packages": [
                {"ecosystem": ecosystem, "package": package,
                 "version": deployment["packages"][(ecosystem, package)]}
                for ecosystem, package in sorted(deployment["packages"])
            ],
            "last_scan_day": deployment["last_scan_day"],
        }

    def advisory_view(self, advisory_id):
        advisory = self.advisories[advisory_id]
        return {
            "advisory_id": advisory_id,
            "ecosystem": advisory["ecosystem"],
            "package": advisory["package"],
            "ranges": copy.deepcopy(advisory["ranges"]),
            "severity": advisory["severity"],
            "likelihood": advisory["likelihood"],
            "published_day": advisory["published_day"],
            "exploited_day": advisory["exploited_day"],
        }

    def _release_requires(self, ecosystem, package, version_text):
        versions = self.releases.get((ecosystem, package))
        if not versions:
            return ()
        try:
            key = parse_version(version_text, ecosystem)
        except ValueError:
            return ()
        record = versions.get(key)
        if record is None:
            return ()
        return record.get("requires", ())

    def _via_sets_for_running(self, running):
        by_eco = {}
        for ecosystem, package in running:
            by_eco.setdefault(ecosystem, []).append(package)
        result = {}
        for ecosystem, packages in by_eco.items():
            nodes = sorted(packages)
            node_set = set(nodes)
            edges = {package: set() for package in nodes}
            indegree = {package: 0 for package in nodes}
            for package in nodes:
                version = running[(ecosystem, package)]
                for req in self._release_requires(ecosystem, package,
                                                  version):
                    target = req["package"]
                    if target in node_set and target != package:
                        edges[package].add(target)
            for package in nodes:
                for target in edges[package]:
                    indegree[target] += 1
            via = {package: set() for package in nodes}
            for top in [package for package in nodes
                        if indegree.get(package, 0) == 0]:
                stack = [top]
                seen = set()
                while stack:
                    current = stack.pop()
                    if current in seen:
                        continue
                    seen.add(current)
                    via[current].add(top)
                    stack.extend(edges.get(current, ()))
            for package in nodes:
                result[(ecosystem, package)] = sorted(via[package])
        return result

    def open_exposure_rows(self):
        rows = []
        via_cache = {}
        for record in sorted(self.open_exposures.values(),
                             key=lambda r: (r["deployment_id"],
                                            r["advisory_id"])):
            advisory = self.advisories[record["advisory_id"]]
            deployment_id = record["deployment_id"]
            via_map = via_cache.get(deployment_id)
            if via_map is None:
                running = dict(self.deployments[deployment_id]["packages"])
                via_map = self._via_sets_for_running(running)
                via_cache[deployment_id] = via_map
            rows.append({
                "deployment_id": deployment_id,
                "advisory_id": record["advisory_id"],
                "ecosystem": record["ecosystem"],
                "package": record["package"],
                "version": record["version"],
                "via": list(via_map.get(
                    (record["ecosystem"], record["package"]), [])),
                "opened_day": record["opened_day"],
                "fix_by": record["fix_by"],
                "exploited": advisory["exploited_day"] is not None,
                "overdue": self.highest_day > record["fix_by"],
            })
        return rows

    def summary(self):
        rows = self.open_exposure_rows()
        risk = 0
        for record in self.open_exposures.values():
            advisory = self.advisories[record["advisory_id"]]
            deployment = self.deployments[record["deployment_id"]]
            exploited = advisory["exploited_day"] is not None and \
                advisory["exploited_day"] <= self.highest_day
            overdue = self.highest_day > record["fix_by"]
            risk += deployment["criticality"] * advisory["severity"] * \
                (10 if exploited else 1) * (5 if overdue else 1)
        return {
            "day": self.highest_day,
            "open_exposures": len(rows),
            "overdue": sum(1 for row in rows if row["overdue"]),
            "exploited_open": sum(1 for row in rows if row["exploited"]),
            "risk": risk,
        }

    def _deployment_values_map_at(self, day):
        values = {}
        for dep_id, dep in self.deployments.items():
            init = self.initial_deployments.get(dep_id)
            if init is None:
                values[dep_id] = {
                    "criticality": dep["criticality"],
                    "windows": list(dep["windows"])}
            else:
                values[dep_id] = {
                    "criticality": init["criticality"],
                    "windows": list(init["windows"])}
        for change in self.changes:
            if change["day"] > day:
                continue
            value = values.get(change["deployment_id"])
            if value is None:
                continue
            if "criticality" in change:
                value["criticality"] = change["criticality"]
            if "windows" in change:
                value["windows"] = list(change["windows"])
        return values

    def deployment_view_as_of(self, deployment_id, day):
        values = self._deployment_values_map_at(day)
        value = values.get(deployment_id)
        if value is None:
            deployment = self.deployments[deployment_id]
            value = {"criticality": deployment["criticality"],
                     "windows": list(deployment["windows"])}
        latest_scan = None
        for scan in self.scans:
            if scan["deployment_id"] == deployment_id and \
                    scan["day"] <= day:
                latest_scan = scan
        packages = []
        last_scan_day = None
        if latest_scan is not None:
            last_scan_day = latest_scan["day"]
            packages = [
                {"ecosystem": row["ecosystem"],
                 "package": row["package"], "version": row["version"]}
                for row in sorted(latest_scan["packages"],
                                  key=lambda r: (r["ecosystem"],
                                                 r["package"]))
            ]
        deployment = self.deployments[deployment_id]
        return {
            "deployment_id": deployment_id,
            "team_id": deployment["team_id"],
            "criticality": value["criticality"],
            "windows": list(value["windows"]),
            "packages": packages,
            "last_scan_day": last_scan_day,
        }

    def _exposure_rows_at(self, day):
        running_by_dep = {}
        for scan in self.scans:
            if scan["day"] <= day:
                running_by_dep[scan["deployment_id"]] = {
                    (row["ecosystem"], row["package"]): row["version"]
                    for row in scan["packages"]}
        active = {}
        for record in self.exposure_records:
            opened = record["opened_day"]
            closed = record.get("closed_day")
            if opened <= day and (closed is None or closed > day):
                advisory = self.advisories.get(record["advisory_id"])
                if advisory is None or \
                        advisory.get("published_day", 0) > day:
                    continue
                active[(record["deployment_id"],
                        record["advisory_id"])] = (record, advisory)
        via_cache = {}
        rows = []
        for key in sorted(active):
            record, advisory = active[key]
            deployment_id = record["deployment_id"]
            ecosystem = record["ecosystem"]
            package = record["package"]
            running = running_by_dep.get(deployment_id, {})
            version = running.get((ecosystem, package), record["version"])
            via_map = via_cache.get(deployment_id)
            if via_map is None:
                via_map = self._via_sets_for_running(running)
                via_cache[deployment_id] = via_map
            exploited = advisory["exploited_day"] is not None and \
                advisory["exploited_day"] <= day
            rows.append({
                "deployment_id": deployment_id,
                "advisory_id": record["advisory_id"],
                "ecosystem": ecosystem,
                "package": package,
                "version": version,
                "via": list(via_map.get((ecosystem, package), [])),
                "opened_day": record["opened_day"],
                "fix_by": record["fix_by"],
                "exploited": exploited,
                "overdue": day > record["fix_by"],
            })
        return rows

    def summary_as_of(self, day):
        rows = self._exposure_rows_at(day)
        values = self._deployment_values_map_at(day)
        risk = 0
        for row in rows:
            advisory = self.advisories[row["advisory_id"]]
            value = values.get(row["deployment_id"])
            criticality = value["criticality"] if value is not None else \
                self.deployments[row["deployment_id"]]["criticality"]
            risk += criticality * advisory["severity"] * \
                (10 if row["exploited"] else 1) * \
                (5 if row["overdue"] else 1)
        return {
            "day": day,
            "open_exposures": len(rows),
            "overdue": sum(1 for row in rows if row["overdue"]),
            "exploited_open": sum(1 for row in rows if row["exploited"]),
            "risk": risk,
        }

    def frozen_on(self, deployment_id, day):
        return any(freeze["deployment_id"] == deployment_id and
                   freeze["from"] <= day <= freeze["until"]
                   for freeze in self.freezes)

    # ---- planning -------------------------------------------------------

    def plan_snapshot(self, day, slots):
        deployments = {}
        running = {}
        for deployment_id, deployment in self.deployments.items():
            ranges = [[freeze["from"], freeze["until"]]
                      for freeze in self.freezes
                      if freeze["deployment_id"] == deployment_id]
            deployments[deployment_id] = {
                "team_id": deployment["team_id"],
                "criticality": deployment["criticality"],
                "windows": list(deployment["windows"]),
                "frozen": self.frozen_on(deployment_id, day),
                "freezes": ranges,
            }
            if deployment["last_scan_day"] is not None:
                nested = {}
                for (ecosystem, package), version in \
                        deployment["packages"].items():
                    nested.setdefault(ecosystem, {})[package] = version
                running[deployment_id] = nested
        releases = {}
        for (ecosystem, package), versions in self.releases.items():
            ordered = sorted(versions.items(), key=lambda item: item[0])
            releases.setdefault(ecosystem, {})[package] = [
                {"version": record["version"],
                 "yanked": bool(record.get("yanked")),
                 "requires": copy.deepcopy(record.get("requires", []))}
                for _key, record in ordered
            ]
        advisories = {}
        for advisory_id, advisory in self.advisories.items():
            advisories[advisory_id] = {
                "ecosystem": advisory["ecosystem"],
                "package": advisory["package"],
                "ranges": copy.deepcopy(advisory["ranges"]),
                "severity": advisory["severity"],
                "likelihood": advisory["likelihood"],
                "published_day": advisory["published_day"],
                "exploited_day": advisory["exploited_day"],
            }
        via_by_dep = {}
        for dep_id, dep in self.deployments.items():
            via_by_dep[dep_id] = self._via_sets_for_running(dep["packages"])
        exposures = [{
            "deployment_id": record["deployment_id"],
            "advisory_id": record["advisory_id"],
            "ecosystem": record["ecosystem"],
            "package": record["package"],
            "version": record["version"],
            "via": list(via_by_dep.get(record["deployment_id"], {}).get(
                (record["ecosystem"], record["package"]), [])),
            "opened_day": record["opened_day"],
            "fix_by": record["fix_by"],
        } for record in sorted(self.open_exposures.values(),
                               key=lambda r: (r["deployment_id"],
                                              r["advisory_id"]))]
        return {"day": day, "slots": slots, "deployments": deployments,
                "running": running, "releases": releases,
                "advisories": advisories, "exposures": exposures}


def _outside_ranges(version_key, ranges, ecosystem):
    for one in ranges:
        introduced = one["introduced"]
        fixed = one["fixed"]
        if introduced is not None and \
                version_key < parse_version(introduced, ecosystem):
            continue
        if fixed is not None and \
                not version_key < parse_version(fixed, ecosystem):
            continue
        return False
    return True


def validate_plan(snapshot, candidate):
    day = snapshot["day"]
    slots = snapshot["slots"]
    if not isinstance(candidate, list):
        raise ValueError("plan must be a list")
    deployments = snapshot["deployments"]
    running = snapshot["running"]
    releases = snapshot["releases"]
    advisories = snapshot["advisories"]
    expected = {"deployment_id", "ecosystem", "package", "version"}

    release_lists = {}
    for ecosystem, packages in releases.items():
        for package, rows in packages.items():
            parsed_rows = []
            for row in rows:
                try:
                    key = parse_version(row["version"], ecosystem)
                except Exception:
                    continue
                parsed_rows.append((key, row))
            release_lists[(ecosystem, package)] = parsed_rows

    upgrades = []
    done_pairs = set()
    used_slots = set()
    slot_count = 0
    for item in candidate:
        if not isinstance(item, dict) or set(item.keys()) != expected:
            raise ValueError("bad upgrade")
        if not all(isinstance(item[key], str) for key in expected):
            raise ValueError("bad upgrade")
        deployment_id = item["deployment_id"]
        ecosystem = item["ecosystem"]
        package = item["package"]
        target = item["version"]
        if ecosystem not in ECOSYSTEMS:
            raise ValueError("bad ecosystem")
        deployment = deployments.get(deployment_id)
        if deployment is None or deployment.get("frozen") or \
                day % 7 not in deployment["windows"]:
            raise ValueError("deployment not eligible")
        packages = running.get(deployment_id)
        current = None if not packages else \
            packages.get(ecosystem, {}).get(package)
        if current is None:
            raise ValueError("package not running")
        try:
            current_key = parse_version(current, ecosystem)
            target_key = parse_version(target, ecosystem)
        except Exception as exc:
            raise ValueError("bad version") from exc
        if target_key <= current_key:
            raise ValueError("target not newer")
        found = False
        for release_key, row in release_lists.get((ecosystem, package), ()):
            if release_key == target_key and not row.get("yanked"):
                found = True
                break
        if not found:
            raise ValueError("target not released")
        pair = (deployment_id, ecosystem, package)
        if pair in done_pairs:
            raise ValueError("duplicate pair")
        done_pairs.add(pair)
        if ecosystem == "plain":
            cost = 1
        else:
            slot = (ecosystem, package, target_key)
            if slot in used_slots:
                cost = 0
            else:
                used_slots.add(slot)
                cost = 1
        slot_count += cost
        if slot_count > slots:
            raise ValueError("too many slots")
        upgrades.append({"deployment_id": deployment_id,
                         "ecosystem": ecosystem, "package": package,
                         "version": target})

    catalog = ReleaseCatalog(releases)
    grouped = group_upgrades(upgrades)
    if plan_rules.check_rule3(snapshot, catalog, grouped) is not None:
        raise ValueError("rule 3 requirements violated")
    if slot_count < slots and rule4_violation(
            snapshot, catalog, upgrades, used_slots, slot_count, grouped):
        raise ValueError("rule 4 violated")
    return upgrades


def choose_plan(snapshot):
    try:
        from . import planner as candidate
        result = candidate.plan(copy.deepcopy(snapshot))
        return validate_plan(snapshot, result)
    except Exception:
        pass
    from . import planner_ref
    result = planner_ref.plan(snapshot)
    return validate_plan(snapshot, result)


# ---- export-state parsing --------------------------------------------------

def _check(condition):
    if not condition:
        raise ValidationFailed("invalid export state")


def _version_key_or_fail(text, ecosystem):
    _check(isinstance(ecosystem, str) and valid_ecosystem(ecosystem))
    _check(isinstance(text, str) and valid_version(text, ecosystem))
    return parse_version(text, ecosystem)


def _parse_document(document):
    if not isinstance(document, dict) or set(document.keys()) != {
            "format", "version", "checksum", "state"}:
        raise ValidationFailed("not an export document")
    if document["format"] != EXPORT_FORMAT or \
            not is_int(document["version"]) or \
            document["version"] not in (1, 2, EXPORT_VERSION) or \
            not isinstance(document["checksum"], str):
        raise ValidationFailed("not an export document")
    state = document["state"]
    if not isinstance(state, dict):
        raise ValidationFailed("invalid state")
    checksum = hashlib.sha256(_canonical(state).encode("utf-8")).hexdigest()
    if checksum != document["checksum"]:
        raise ValidationFailed("checksum mismatch")
    try:
        if document["version"] == 1:
            parsed = _parse_export_state_v1(state)
            return _prepare_imported_history(parsed)
        if document["version"] == 2:
            parsed = _parse_export_state_v2(state)
            return _prepare_imported_history(parsed)
        return _parse_export_state_v3(state)
    except ValidationFailed:
        raise
    except Exception as exc:
        raise ValidationFailed("invalid state") from exc


def _parse_export_state_v1(state):
    _check(isinstance(state, dict) and set(state.keys()) == STATE_FIELDS_V1)
    raw_deployments = state["deployments"]
    _check(isinstance(raw_deployments, dict))
    deployments = {}
    for deployment_id, row in raw_deployments.items():
        _check(isinstance(deployment_id, str) and valid_id(deployment_id))
        _check(isinstance(row, dict) and set(row.keys()) == {
            "team_id", "criticality", "windows", "packages",
            "last_scan_day"})
        _check(isinstance(row["packages"], dict))
        packages = []
        for package, version in row["packages"].items():
            _check(isinstance(package, str) and isinstance(version, str))
            packages.append({"ecosystem": "plain", "package": package,
                             "version": version})
        deployments[deployment_id] = {
            "team_id": row["team_id"],
            "criticality": row["criticality"],
            "windows": row["windows"],
            "packages": packages,
            "last_scan_day": row["last_scan_day"],
        }

    _check(isinstance(state["releases"], list))
    releases = []
    for row in state["releases"]:
        _check(isinstance(row, dict) and set(row.keys()) == {
            "package", "version", "day"})
        releases.append({"ecosystem": "plain", "package": row["package"],
                         "version": row["version"], "day": row["day"]})

    _check(isinstance(state["advisories"], dict))
    advisories = {}
    for advisory_id, row in state["advisories"].items():
        _check(isinstance(advisory_id, str) and isinstance(row, dict) and
               set(row.keys()) == {
                   "advisory_id", "package", "ranges", "severity",
                   "likelihood", "published_day", "exploited_day"})
        clean = copy.deepcopy(row)
        clean["ecosystem"] = "plain"
        advisories[advisory_id] = clean

    _check(isinstance(state["scans"], list))
    scans = []
    for row in state["scans"]:
        _check(isinstance(row, dict) and set(row.keys()) == {
            "deployment_id", "day", "packages"})
        _check(isinstance(row["packages"], list))
        packages = []
        for item in row["packages"]:
            _check(isinstance(item, dict) and set(item.keys()) == {
                "package", "version"})
            packages.append({"ecosystem": "plain",
                             "package": item["package"],
                             "version": item["version"]})
        scans.append({"deployment_id": row["deployment_id"],
                      "day": row["day"], "packages": packages})

    _check(isinstance(state["exposures"], list))
    exposures = []
    for row in state["exposures"]:
        _check(isinstance(row, dict) and set(row.keys()) == {
            "deployment_id", "advisory_id", "package", "version",
            "opened_day", "fix_by", "closed_day"})
        clean = dict(row)
        clean["ecosystem"] = "plain"
        exposures.append(clean)

    _check(isinstance(state["plans"], list))
    plans = []
    for plan in state["plans"]:
        _check(isinstance(plan, dict) and set(plan.keys()) == {
            "day", "slots", "upgrades"})
        _check(isinstance(plan["upgrades"], list))
        upgrades = []
        for item in plan["upgrades"]:
            _check(isinstance(item, dict) and set(item.keys()) == {
                "deployment_id", "package", "version"})
            upgrades.append({"deployment_id": item["deployment_id"],
                             "ecosystem": "plain",
                             "package": item["package"],
                             "version": item["version"]})
        plans.append({"day": plan["day"], "slots": plan["slots"],
                      "upgrades": upgrades})

    converted = {
        "highest_day": state["highest_day"],
        "team_tokens": state["team_tokens"],
        "role_tokens": state["role_tokens"],
        "all_tokens": state["all_tokens"],
        "deployments": deployments,
        "releases": releases,
        "yanks": [],
        "advisories": advisories,
        "scans": scans,
        "changes": state["changes"],
        "token_events": state["token_events"],
        "freezes": [],
        "exposures": exposures,
        "plans": plans,
        "idempotency": state["idempotency"],
    }
    return _parse_export_state_v2(converted)


def _parse_export_state_v2(state):
    _check(isinstance(state, dict) and set(state.keys()) == STATE_FIELDS_V2)

    def valid_str_map(value):
        return isinstance(value, dict) and all(
            isinstance(k, str) and isinstance(v, str) for k, v in value.items())

    def valid_id_map(value):
        return isinstance(value, dict) and all(
            isinstance(k, str) and valid_id(k) and isinstance(v, str) and v
            for k, v in value.items())

    highest_day = state["highest_day"]
    _check(is_int(highest_day) and highest_day >= 0)
    team_tokens = state["team_tokens"]
    _check(valid_id_map(team_tokens))
    role_tokens = state["role_tokens"]
    _check(isinstance(role_tokens, dict) and
           set(role_tokens.keys()) <= {"feed", "scanner", "ops"} and
           all(isinstance(v, str) and v for v in role_tokens.values()))
    all_tokens = state["all_tokens"]
    _check(isinstance(all_tokens, list) and
           all(isinstance(t, str) for t in all_tokens) and
           len(set(all_tokens)) == len(all_tokens))
    current_tokens = list(team_tokens.values()) + list(role_tokens.values())
    _check(len(set(current_tokens)) == len(current_tokens))
    _check(set(current_tokens) <= set(all_tokens))

    deployments = {}
    raw_deployments = state["deployments"]
    _check(isinstance(raw_deployments, dict))
    for deployment_id, row in raw_deployments.items():
        _check(isinstance(deployment_id, str) and valid_id(deployment_id))
        _check(isinstance(row, dict) and set(row.keys()) == {
            "team_id", "criticality", "windows", "packages",
            "last_scan_day"})
        _check(isinstance(row["team_id"], str) and
               row["team_id"] in team_tokens)
        _check(is_int(row["criticality"]) and 1 <= row["criticality"] <= 5)
        _check(isinstance(row["windows"], list) and row["windows"] and
               all(is_int(w) and 0 <= w <= 6 for w in row["windows"]) and
               len(set(row["windows"])) == len(row["windows"]))
        _check(isinstance(row["packages"], list))
        packages = {}
        for item in row["packages"]:
            _check(isinstance(item, dict) and set(item.keys()) == {
                "ecosystem", "package", "version"})
            ecosystem = item["ecosystem"]
            package = item["package"]
            version = item["version"]
            _check(isinstance(ecosystem, str) and
                   valid_ecosystem(ecosystem))
            _check(isinstance(package, str) and valid_package(package))
            _check(isinstance(version, str) and
                   valid_version(version, ecosystem))
            _check((ecosystem, package) not in packages)
            packages[(ecosystem, package)] = version
        _check(row["last_scan_day"] is None or
               (is_int(row["last_scan_day"]) and
                row["last_scan_day"] >= 0))
        deployments[deployment_id] = {
            "team_id": row["team_id"],
            "criticality": row["criticality"],
            "windows": list(row["windows"]),
            "packages": packages,
            "last_scan_day": row["last_scan_day"],
        }

    releases = {}
    release_log = []
    _check(isinstance(state["releases"], list))
    for row in state["releases"]:
        _check(isinstance(row, dict) and set(row.keys()) == {
            "ecosystem", "package", "version", "day"})
        ecosystem = row["ecosystem"]
        package = row["package"]
        _check(isinstance(ecosystem, str) and valid_ecosystem(ecosystem))
        _check(isinstance(package, str) and valid_package(package))
        key = _version_key_or_fail(row["version"], ecosystem)
        _check(is_int(row["day"]) and row["day"] >= 0)
        versions = releases.setdefault((ecosystem, package), {})
        _check(key not in versions)
        versions[key] = {"version": row["version"], "day": row["day"],
                         "yanked": False, "requires": []}
        release_log.append({"ecosystem": ecosystem, "package": package,
                            "version": row["version"], "day": row["day"],
                            "requires": []})

    yank_events = []
    seen_yanks = set()
    _check(isinstance(state["yanks"], list))
    for row in state["yanks"]:
        _check(isinstance(row, dict) and set(row.keys()) == {
            "ecosystem", "package", "version", "day"})
        ecosystem = row["ecosystem"]
        package = row["package"]
        _check(isinstance(ecosystem, str) and valid_ecosystem(ecosystem))
        _check(isinstance(package, str) and valid_package(package))
        key = _version_key_or_fail(row["version"], ecosystem)
        _check(is_int(row["day"]) and row["day"] >= 0)
        versions = releases.get((ecosystem, package))
        _check(versions is not None and key in versions)
        _check(((ecosystem, package), key) not in seen_yanks)
        seen_yanks.add(((ecosystem, package), key))
        record = versions[key]
        _check(not record["yanked"])
        record["yanked"] = True
        yank_events.append({"ecosystem": ecosystem, "package": package,
                            "version": record["version"], "day": row["day"]})

    advisories = {}
    advisories_by_package = {}
    _check(isinstance(state["advisories"], dict))
    for advisory_id, row in state["advisories"].items():
        _check(isinstance(advisory_id, str) and valid_id(advisory_id))
        _check(isinstance(row, dict) and set(row.keys()) == {
            "advisory_id", "ecosystem", "package", "ranges", "severity",
            "likelihood", "published_day", "exploited_day"})
        _check(row["advisory_id"] == advisory_id)
        ecosystem = row["ecosystem"]
        _check(isinstance(ecosystem, str) and valid_ecosystem(ecosystem))
        package = row["package"]
        _check(isinstance(package, str) and valid_package(package))
        ranges = row["ranges"]
        _check(isinstance(ranges, list) and 1 <= len(ranges) <= 10)
        clean_ranges = []
        for one in ranges:
            _check(isinstance(one, dict) and
                   set(one.keys()) == {"introduced", "fixed"})
            introduced = one["introduced"]
            fixed = one["fixed"]
            intro_key = None if introduced is None else \
                _version_key_or_fail(introduced, ecosystem)
            fixed_key = None if fixed is None else \
                _version_key_or_fail(fixed, ecosystem)
            if intro_key is not None and fixed_key is not None:
                _check(intro_key < fixed_key)
            clean_ranges.append({"introduced": introduced, "fixed": fixed})
        _check(is_int(row["severity"]) and 0 <= row["severity"] <= 100)
        _check(is_int(row["likelihood"]) and 0 <= row["likelihood"] <= 1000)
        _check(is_int(row["published_day"]) and row["published_day"] >= 0)
        _check(row["exploited_day"] is None or
               (is_int(row["exploited_day"]) and row["exploited_day"] >= 0))
        advisories[advisory_id] = {
            "advisory_id": advisory_id,
            "ecosystem": ecosystem,
            "package": package,
            "ranges": clean_ranges,
            "severity": row["severity"],
            "likelihood": row["likelihood"],
            "published_day": row["published_day"],
            "exploited_day": row["exploited_day"],
        }
        advisories_by_package.setdefault((ecosystem, package),
                                         []).append(advisory_id)

    scans = []
    _check(isinstance(state["scans"], list))
    for row in state["scans"]:
        _check(isinstance(row, dict) and set(row.keys()) == {
            "deployment_id", "day", "packages"})
        _check(row["deployment_id"] in deployments)
        _check(is_int(row["day"]) and row["day"] >= 0)
        _check(isinstance(row["packages"], list))
        clean = []
        seen = set()
        for item in row["packages"]:
            _check(isinstance(item, dict) and set(item.keys()) == {
                "ecosystem", "package", "version"})
            ecosystem = item["ecosystem"]
            package = item["package"]
            _check(isinstance(ecosystem, str) and
                   valid_ecosystem(ecosystem))
            _check(isinstance(package, str) and valid_package(package))
            _check(isinstance(item["version"], str) and
                   valid_version(item["version"], ecosystem))
            _check((ecosystem, package) not in seen)
            seen.add((ecosystem, package))
            clean.append({"ecosystem": ecosystem, "package": package,
                          "version": item["version"]})
        scans.append({"deployment_id": row["deployment_id"],
                      "day": row["day"], "packages": clean})

    changes = []
    _check(isinstance(state["changes"], list))
    for row in state["changes"]:
        _check(isinstance(row, dict) and
               set(row.keys()) <= {
                   "deployment_id", "day", "criticality", "windows"} and
               {"deployment_id", "day"} <= set(row.keys()))
        _check(row["deployment_id"] in deployments)
        _check(is_int(row["day"]) and row["day"] >= 0)
        clean = {"deployment_id": row["deployment_id"], "day": row["day"]}
        if "criticality" in row:
            _check(is_int(row["criticality"]) and
                   1 <= row["criticality"] <= 5)
            clean["criticality"] = row["criticality"]
        if "windows" in row:
            windows = row["windows"]
            _check(isinstance(windows, list) and windows and all(
                is_int(w) and 0 <= w <= 6 for w in windows) and
                len(set(windows)) == len(windows))
            clean["windows"] = list(windows)
        changes.append(clean)

    token_events = []
    _check(isinstance(state["token_events"], list))
    for row in state["token_events"]:
        _check(isinstance(row, dict) and
               set(row.keys()) in ({"day", "token", "role"},
                                   {"day", "token", "team_id"}))
        _check(is_int(row["day"]) and row["day"] >= 0)
        _check(isinstance(row["token"], str) and row["token"])
        if "role" in row:
            _check(row["role"] in ("feed", "scanner"))
        else:
            _check(row["team_id"] in team_tokens)
        token_events.append(copy.deepcopy(row))

    freezes = []
    _check(isinstance(state["freezes"], list))
    for row in state["freezes"]:
        _check(isinstance(row, dict) and set(row.keys()) == {
            "deployment_id", "from", "until", "day"})
        _check(row["deployment_id"] in deployments)
        _check(is_int(row["day"]) and row["day"] >= 0)
        _check(is_int(row["from"]) and row["from"] >= row["day"])
        _check(is_int(row["until"]) and row["until"] >= row["from"])
        freezes.append({"deployment_id": row["deployment_id"],
                        "from": row["from"], "until": row["until"],
                        "day": row["day"]})

    exposure_records = []
    open_exposures = {}
    _check(isinstance(state["exposures"], list))
    for row in state["exposures"]:
        _check(isinstance(row, dict) and set(row.keys()) == {
            "deployment_id", "advisory_id", "ecosystem", "package",
            "version", "opened_day", "fix_by", "closed_day"})
        _check(row["deployment_id"] in deployments)
        _check(row["advisory_id"] in advisories)
        ecosystem = row["ecosystem"]
        package = row["package"]
        _check(isinstance(ecosystem, str) and valid_ecosystem(ecosystem))
        _check(isinstance(package, str) and valid_package(package))
        advisory = advisories[row["advisory_id"]]
        _check(ecosystem == advisory["ecosystem"] and
               package == advisory["package"])
        _check(isinstance(row["version"], str) and
               valid_version(row["version"], ecosystem))
        _check(is_int(row["opened_day"]) and row["opened_day"] >= 0)
        _check(is_int(row["fix_by"]) and row["fix_by"] >= 0)
        _check(row["closed_day"] is None or
               (is_int(row["closed_day"]) and row["closed_day"] >= 0))
        record = copy.deepcopy(row)
        exposure_records.append(record)
        if record["closed_day"] is None:
            key = (record["deployment_id"], record["advisory_id"])
            _check(key not in open_exposures)
            open_exposures[key] = record

    plans = {}
    _check(isinstance(state["plans"], list))
    for plan in state["plans"]:
        _check(isinstance(plan, dict) and set(plan.keys()) == {
            "day", "slots", "upgrades"})
        _check(is_int(plan["day"]) and plan["day"] >= 0 and
               is_int(plan["slots"]) and 0 <= plan["slots"] <= 1000)
        _check(plan["day"] not in plans)
        _check(isinstance(plan["upgrades"], list))
        upgrades = []
        for item in plan["upgrades"]:
            _check(isinstance(item, dict) and set(item.keys()) == {
                "deployment_id", "ecosystem", "package", "version"})
            _check(isinstance(item["deployment_id"], str) and
                   item["deployment_id"] in deployments)
            ecosystem = item["ecosystem"]
            package = item["package"]
            _check(isinstance(ecosystem, str) and
                   valid_ecosystem(ecosystem))
            _check(isinstance(package, str) and valid_package(package))
            _check(isinstance(item["version"], str) and
                   valid_version(item["version"], ecosystem))
            upgrades.append({"deployment_id": item["deployment_id"],
                             "ecosystem": ecosystem,
                             "package": package,
                             "version": item["version"]})
        plans[plan["day"]] = {"day": plan["day"],
                              "slots": plan["slots"],
                              "upgrades": upgrades}

    idempotency = {}
    _check(isinstance(state["idempotency"], dict))
    for caller, entries in state["idempotency"].items():
        _check(isinstance(caller, str) and isinstance(entries, dict))
        clean_entries = {}
        for key, entry in entries.items():
            _check(isinstance(key, str) and isinstance(entry, dict) and
                   set(entry.keys()) == {"path", "fingerprint", "status",
                                         "body"})
            _check(isinstance(entry["path"], str) and
                   isinstance(entry["fingerprint"], str) and
                   is_int(entry["status"]) and
                   (entry["body"] is None or
                    isinstance(entry["body"], dict)))
            clean_entries[key] = copy.deepcopy(entry)
        idempotency[caller] = clean_entries

    active_tokens = {}
    for team_id, token in team_tokens.items():
        active_tokens[token] = "team:" + team_id
    for role, token in role_tokens.items():
        active_tokens[token] = "role:" + role

    return {
        "highest_day": highest_day,
        "team_tokens": dict(team_tokens),
        "role_tokens": dict(role_tokens),
        "all_tokens": set(all_tokens),
        "active_tokens": active_tokens,
        "deployments": deployments,
        "releases": releases,
        "release_log": release_log,
        "yank_events": yank_events,
        "advisories": advisories,
        "advisories_by_package": advisories_by_package,
        "scans": scans,
        "changes": changes,
        "token_events": token_events,
        "freezes": freezes,
        "exposure_records": exposure_records,
        "open_exposures": open_exposures,
        "plans": plans,
        "idempotency": idempotency,
    }


def _validated_requires_v3(ecosystem, own_package, raw):
    _check(isinstance(raw, list) and len(raw) <= 10)
    result = []
    seen = set()
    for item in raw:
        _check(isinstance(item, dict) and
               set(item.keys()) == {"package", "range"})
        package = item["package"]
        _check(isinstance(package, str) and valid_package(package))
        _check(package != own_package and package not in seen)
        seen.add(package)
        rng = item["range"]
        _check(isinstance(rng, dict) and
               set(rng.keys()) == {"introduced", "fixed"})
        introduced = rng["introduced"]
        fixed = rng["fixed"]
        intro_key = None if introduced is None else \
            _version_key_or_fail(introduced, ecosystem)
        fixed_key = None if fixed is None else \
            _version_key_or_fail(fixed, ecosystem)
        if intro_key is not None and fixed_key is not None:
            _check(intro_key < fixed_key)
        result.append({"package": package,
                       "range": {"introduced": introduced, "fixed": fixed}})
    return result


def _prepare_imported_history(parsed):
    floor = parsed["highest_day"]
    initial = {
        dep_id: {"criticality": dep["criticality"],
                 "windows": list(dep["windows"])}
        for dep_id, dep in parsed["deployments"].items()
    }
    parsed["history_floor"] = floor
    parsed["initial_deployments"] = initial
    parsed["changes"] = [
        row for row in parsed["changes"] if row["day"] > floor
    ]
    return parsed


def _parse_export_state_v3(state):
    _check(isinstance(state, dict) and set(state.keys()) == STATE_FIELDS_V3)
    raw_releases = state["releases"]
    _check(isinstance(raw_releases, list))
    requires_by_index = []
    releases_v2 = []
    for row in raw_releases:
        _check(isinstance(row, dict) and set(row.keys()) == {
            "ecosystem", "package", "version", "day", "requires"})
        ecosystem = row["ecosystem"]
        package = row["package"]
        _check(isinstance(ecosystem, str) and valid_ecosystem(ecosystem))
        _check(isinstance(package, str) and valid_package(package))
        requires_by_index.append(_validated_requires_v3(
            ecosystem, package, row["requires"]))
        releases_v2.append({"ecosystem": ecosystem, "package": package,
                            "version": row["version"], "day": row["day"]})

    floor = state["history_floor"]
    _check(is_int(floor) and floor >= 0)
    raw_initial = state["initial_deployments"]
    raw_deps = state["deployments"]
    _check(isinstance(raw_initial, dict) and isinstance(raw_deps, dict) and
           set(raw_initial.keys()) == set(raw_deps.keys()))
    initial = {}
    for dep_id, row in raw_initial.items():
        _check(isinstance(dep_id, str) and valid_id(dep_id))
        _check(isinstance(row, dict) and
               set(row.keys()) == {"criticality", "windows"})
        _check(is_int(row["criticality"]) and
               1 <= row["criticality"] <= 5)
        windows = row["windows"]
        _check(isinstance(windows, list) and windows and all(
            is_int(w) and 0 <= w <= 6 for w in windows) and
            len(set(windows)) == len(windows))
        initial[dep_id] = {"criticality": row["criticality"],
                           "windows": list(windows)}

    state_v2 = {key: value for key, value in state.items()
                if key not in ("history_floor", "initial_deployments")}
    state_v2["releases"] = releases_v2
    parsed = _parse_export_state_v2(state_v2)
    _check(floor <= parsed["highest_day"])
    for index, row in enumerate(parsed["release_log"]):
        requires = requires_by_index[index]
        row["requires"] = copy.deepcopy(requires)
        ecosystem = row["ecosystem"]
        package = row["package"]
        key = parse_version(row["version"], ecosystem)
        parsed["releases"][(ecosystem, package)][key]["requires"] = \
            copy.deepcopy(requires)
    for change in parsed["changes"]:
        _check(change["day"] >= floor)
    parsed["history_floor"] = floor
    parsed["initial_deployments"] = initial
    return parsed


from .engine import State as State  # noqa: E402,F811
