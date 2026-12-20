"""Stage 4 in-memory state, temporal exposures, imports and durability."""
from __future__ import annotations

import copy
import hashlib
import json
import os
import threading
from collections import OrderedDict

from . import plan_rules
from .plan_rules import ReleaseCatalog, group_upgrades, rule4_violation
from .validation import ValidationFailed, is_int
from .versions import (
    ECOSYSTEMS,
    fix_by_days,
    in_range,
    in_ranges,
    parse_version,
    valid_ecosystem,
    valid_id,
    valid_package,
    valid_version,
)

EXPORT_FORMAT = "nxcore-exposure-state"
EXPORT_VERSION = 4

STATE_FIELDS_V4 = {
    "highest_day", "history_floor", "seq", "team_tokens", "role_tokens",
    "all_tokens", "initial_deployments", "deployments", "releases", "yanks",
    "advisories", "scans", "changes", "token_events", "freezes",
    "acceptances", "plans", "idempotency", "request_history",
    "exploited_events",
}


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
        self.history_floor = 0
        self.seq = 0
        self.team_tokens = {}
        self.role_tokens = {}
        self.all_tokens = set()
        self.active_tokens = {}
        self.initial_deployments = {}
        self.deployments = {}
        self.releases = {}
        self.release_log = []
        self.yank_events = []
        self.advisories = {}
        self.advisories_by_package = {}
        self.scans = []
        self.scans_by_deployment = {}
        self.package_deployments = {}
        self.changes = []
        self.token_events = []
        self.freezes = []
        self.acceptances = []
        self.acceptances_by_pair = {}
        self.exploited_events = []
        self.plans = {}
        self.idempotency = {}
        self.request_history = []
        self.dep_timelines = {}
        self.current_running = {}
        self.running_package_deps = {}
        self.cutoff_cache = OrderedDict()
        self.rows_cache = {}

    def _reindex_tokens(self):
        self.active_tokens = {}
        for team_id, token in self.team_tokens.items():
            self.active_tokens[token] = "team:" + team_id
        for role in ("feed", "scanner", "ops"):
            token = self.role_tokens.get(role)
            if token is not None:
                self.active_tokens[token] = "role:" + role

    def _reindex_derived(self):
        self._reindex_tokens()
        self.advisories_by_package = {}
        for advisory_id, advisory in self.advisories.items():
            self.advisories_by_package.setdefault(
                (advisory["ecosystem"], advisory["package"]), []).append(
                    advisory_id)
        self.scans_by_deployment = {}
        self.package_deployments = {}
        for scan in self.scans:
            dep = scan["deployment_id"]
            self.scans_by_deployment.setdefault(dep, []).append(scan)
            for row in scan["packages"]:
                key = (row["ecosystem"], row["package"])
                self.package_deployments.setdefault(key, set()).add(dep)
        self.acceptances_by_pair = {}
        for acc in self.acceptances:
            pair = (acc["deployment_id"], acc["advisory_id"])
            self.acceptances_by_pair.setdefault(pair, []).append(acc)
        self.dep_timelines = {}
        self.current_running = {}
        self.running_package_deps = {}
        for dep_id, dep in self.deployments.items():
            packages = dict(dep["packages"])
            self.current_running[dep_id] = packages
            for key in packages:
                self.running_package_deps.setdefault(key, set()).add(dep_id)
        self.cutoff_cache = OrderedDict()
        self.rows_cache = {}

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
            self.apply_import(self.prepare_import(record["document"]))
        elif op == "release":
            self.apply_release(record["ecosystem"], record["package"],
                               record["version"], record["day"],
                               record.get("requires", []), record["seq"])
            self._put_record_idem(record)
        elif op == "yank":
            self.apply_yank(record["ecosystem"], record["package"],
                            record["version"], record["day"], record["seq"])
            self._put_record_idem(record)
        elif op == "advisory":
            self.apply_advisory(record["advisory"], record["day"],
                                record["seq"])
            self._put_record_idem(record)
        elif op == "amendment":
            self.apply_amendment(record["advisory_id"], record["day"],
                                 record.get("ranges"),
                                 record.get("severity"), record["seq"])
            self._put_record_idem(record)
        elif op == "withdrawal":
            self.apply_withdrawal(record["advisory_id"], record["day"],
                                  record["seq"])
            self._put_record_idem(record)
        elif op == "exploited":
            self.apply_exploited(record["advisory_id"], record["day"],
                                 record.get("exploited_day", record["day"]),
                                 record["seq"])
            self._put_record_idem(record)
        elif op == "scan":
            self.apply_scan(record["deployment_id"], record["day"],
                            record["packages"], record["seq"])
            self._put_record_idem(record)
        elif op == "change":
            self.apply_change(record["deployment_id"], record["day"],
                              record.get("criticality"), record.get("windows"),
                              record["seq"])
            self._put_record_idem(record)
        elif op == "freeze":
            self.apply_freeze(record["deployment_id"], record["from"],
                              record["until"], record["day"], record["seq"])
            self._put_record_idem(record)
        elif op == "token":
            self.apply_token(record["kind"], record["name"],
                             record["new_token"], record["day"], record["seq"])
            self._put_record_idem(record)
        elif op == "plan":
            self.record_plan(record["day"], record["slots"],
                             record["upgrades"], record["seq"])
            self._put_record_idem(record)
        elif op == "acceptance":
            self.apply_acceptance(record["deployment_id"],
                                  record["advisory_id"], record["from"],
                                  record["until"], record["seq"])
            self._put_record_idem(record)
        elif op == "idem":
            self.idem_put(record["caller"], record["key"], record["entry"])
        else:
            raise ValueError("unknown log record")

    def _put_record_idem(self, record):
        if "caller" in record and "key" in record and "entry" in record:
            self.idem_put(record["caller"], record["key"], record["entry"])

    def _note_event(self, seq, day):
        if seq > self.seq:
            self.seq = seq
        self.request_history.append([seq, day])

    # ---- export / import ------------------------------------------------

    def _export_state(self):
        deployments = {}
        for dep_id, dep in self.deployments.items():
            packages = [
                {"ecosystem": eco, "package": pkg, "version": ver}
                for (eco, pkg), ver in sorted(dep["packages"].items())
            ]
            deployments[dep_id] = {
                "team_id": dep["team_id"],
                "criticality": dep["criticality"],
                "windows": list(dep["windows"]),
                "packages": packages,
                "last_scan_day": dep["last_scan_day"],
            }
        advisories = {}
        for advisory_id, adv in self.advisories.items():
            advisories[advisory_id] = {
                "advisory_id": advisory_id,
                "ecosystem": adv["ecosystem"],
                "package": adv["package"],
                "likelihood": adv["likelihood"],
                "ranges": copy.deepcopy(adv["ranges"]),
                "severity": adv["severity"],
                "published_day": adv["published_day"],
                "published_seq": adv["published_seq"],
                "exploited_day": adv["exploited_day"],
                "exploited_seq": adv["exploited_seq"],
                "amended_day": adv["amended_day"],
                "withdrawn_day": adv["withdrawn_day"],
                "withdrawn_seq": adv["withdrawn_seq"],
                "revisions": copy.deepcopy(adv["revisions"]),
            }
        return {
            "highest_day": self.highest_day,
            "history_floor": self.history_floor,
            "seq": self.seq,
            "team_tokens": dict(self.team_tokens),
            "role_tokens": {role: token for role, token in
                            self.role_tokens.items()
                            if role in ("feed", "scanner", "ops")},
            "all_tokens": sorted(self.all_tokens),
            "initial_deployments": copy.deepcopy(self.initial_deployments),
            "deployments": deployments,
            "releases": [copy.deepcopy(row) for row in self.release_log],
            "yanks": [copy.deepcopy(row) for row in self.yank_events],
            "advisories": advisories,
            "scans": [copy.deepcopy(row) for row in self.scans],
            "changes": [copy.deepcopy(row) for row in self.changes],
            "token_events": copy.deepcopy(self.token_events),
            "freezes": [copy.deepcopy(row) for row in self.freezes],
            "acceptances": [copy.deepcopy(row) for row in self.acceptances],
            "exploited_events": copy.deepcopy(self.exploited_events),
            "plans": [copy.deepcopy(self.plans[day])
                      for day in sorted(self.plans)],
            "idempotency": {
                caller: {key: copy.deepcopy(entry)
                         for key, entry in entries.items()}
                for caller, entries in self.idempotency.items()
            },
            "request_history": [list(item) for item in self.request_history],
        }

    def export_document(self):
        state = self._export_state()
        checksum = hashlib.sha256(_canonical(state).encode("utf-8")).hexdigest()
        return {"format": EXPORT_FORMAT, "version": EXPORT_VERSION,
                "checksum": checksum, "state": state}

    def prepare_import(self, document):
        from . import state as legacy
        if not isinstance(document, dict) or set(document.keys()) != {
                "format", "version", "checksum", "state"}:
            raise ValidationFailed("not an export document")
        if document["format"] != EXPORT_FORMAT or \
                not is_int(document["version"]) or \
                document["version"] not in (1, 2, 3, 4) or \
                not isinstance(document["checksum"], str):
            raise ValidationFailed("not an export document")
        state = document["state"]
        if not isinstance(state, dict):
            raise ValidationFailed("invalid state")
        checksum = hashlib.sha256(_canonical(state).encode("utf-8")).hexdigest()
        if checksum != document["checksum"]:
            raise ValidationFailed("checksum mismatch")
        if document["version"] == 4:
            try:
                return {"kind": "v4", "parsed": _parse_v4(state)}
            except ValidationFailed:
                raise
            except Exception as exc:
                raise ValidationFailed("invalid state") from exc
        try:
            parsed = legacy._parse_document(document)
        except ValidationFailed:
            raise
        except Exception as exc:
            raise ValidationFailed("invalid state") from exc
        return {"kind": "legacy", "parsed": parsed}

    def apply_import(self, parsed):
        if parsed["kind"] == "v4":
            self._load_v4(parsed["parsed"])
        else:
            self._load_legacy(parsed["parsed"])

    def _load_v4(self, data):
        self._clear()
        self.highest_day = data["highest_day"]
        self.history_floor = data["history_floor"]
        self.seq = data["seq"]
        self.team_tokens = dict(data["team_tokens"])
        self.role_tokens = dict(data["role_tokens"])
        self.all_tokens = set(data["all_tokens"])
        self.initial_deployments = copy.deepcopy(data["initial_deployments"])
        self.deployments = {}
        for dep_id, row in data["deployments"].items():
            packages = {(row["ecosystem"], row["package"]): row["version"]
                        for row in row["packages"]}
            self.deployments[dep_id] = {
                "team_id": row["team_id"],
                "criticality": row["criticality"],
                "windows": list(row["windows"]),
                "packages": packages,
                "last_scan_day": row["last_scan_day"],
            }
        self.release_log = copy.deepcopy(data["releases"])
        self.releases = {}
        for row in self.release_log:
            key = parse_version(row["version"], row["ecosystem"])
            requires = copy.deepcopy(row.get("requires", []))
            self.releases.setdefault(
                (row["ecosystem"], row["package"]), {})[key] = {
                "version": row["version"], "day": row["day"],
                "yanked": False, "requires": requires,
                "_targets": tuple(r["package"] for r in requires)}
        self.yank_events = copy.deepcopy(data["yanks"])
        for row in self.yank_events:
            key = parse_version(row["version"], row["ecosystem"])
            versions = self.releases.get((row["ecosystem"], row["package"]))
            if versions is not None and key in versions:
                versions[key]["yanked"] = True
        self.advisories = {}
        for advisory_id, row in data["advisories"].items():
            self.advisories[advisory_id] = {
                "advisory_id": advisory_id,
                "ecosystem": row["ecosystem"],
                "package": row["package"],
                "likelihood": row["likelihood"],
                "ranges": copy.deepcopy(row["ranges"]),
                "severity": row["severity"],
                "published_day": row["published_day"],
                "published_seq": row["published_seq"],
                "exploited_day": row["exploited_day"],
                "exploited_seq": row["exploited_seq"],
                "amended_day": row["amended_day"],
                "withdrawn_day": row["withdrawn_day"],
                "withdrawn_seq": row["withdrawn_seq"],
                "revisions": copy.deepcopy(row["revisions"]),
            }
        self.scans = copy.deepcopy(data["scans"])
        self.changes = copy.deepcopy(data["changes"])
        self.token_events = copy.deepcopy(data["token_events"])
        self.freezes = copy.deepcopy(data["freezes"])
        self.acceptances = copy.deepcopy(data["acceptances"])
        self.exploited_events = copy.deepcopy(data["exploited_events"])
        self.plans = {plan["day"]: copy.deepcopy(plan)
                      for plan in data["plans"]}
        self.idempotency = copy.deepcopy(data["idempotency"])
        self.request_history = [list(item) for item in data["request_history"]]
        self._reindex_derived()

    def _load_legacy(self, parsed):
        self._clear()
        self.highest_day = parsed["highest_day"]
        self.history_floor = parsed["highest_day"]
        self.team_tokens = dict(parsed["team_tokens"])
        self.role_tokens = {k: v for k, v in parsed["role_tokens"].items()
                            if k in ("feed", "scanner", "ops")}
        self.all_tokens = set(parsed["all_tokens"])
        self.deployments = {}
        self.initial_deployments = {}
        for dep_id, row in parsed["deployments"].items():
            raw_packages = row["packages"]
            if isinstance(raw_packages, dict):
                packages = dict(raw_packages)
            else:
                packages = {
                    (item["ecosystem"], item["package"]): item["version"]
                    for item in raw_packages}
            self.deployments[dep_id] = {
                "team_id": row["team_id"],
                "criticality": row["criticality"],
                "windows": list(row["windows"]),
                "packages": packages,
                "last_scan_day": row["last_scan_day"],
            }
            self.initial_deployments[dep_id] = {
                "criticality": row["criticality"],
                "windows": list(row["windows"])}
        self.release_log = [copy.deepcopy(row)
                            for row in parsed["release_log"]]
        self.releases = {}
        for row in self.release_log:
            key = parse_version(row["version"], row["ecosystem"])
            versions = self.releases.setdefault(
                (row["ecosystem"], row["package"]), {})
            if key not in versions:
                requires = copy.deepcopy(row.get("requires", []))
                versions[key] = {
                    "version": row["version"], "day": row["day"],
                    "yanked": False, "requires": requires,
                    "_targets": tuple(r["package"] for r in requires)}
        for row in parsed["yank_events"]:
            key = parse_version(row["version"], row["ecosystem"])
            versions = self.releases.get((row["ecosystem"], row["package"]))
            if versions is not None and key in versions:
                versions[key]["yanked"] = True
        self.yank_events = copy.deepcopy(parsed["yank_events"])
        counter = 0

        def synth():
            nonlocal counter
            counter += 1
            return counter

        self.advisories = {}
        for advisory_id, row in parsed["advisories"].items():
            pub_seq = synth()
            exp_seq = synth() if row.get("exploited_day") is not None else None
            self.advisories[advisory_id] = {
                "advisory_id": advisory_id,
                "ecosystem": row["ecosystem"],
                "package": row["package"],
                "likelihood": row["likelihood"],
                "ranges": copy.deepcopy(row["ranges"]),
                "severity": row["severity"],
                "published_day": row["published_day"],
                "published_seq": pub_seq,
                "exploited_day": row.get("exploited_day"),
                "exploited_seq": exp_seq,
                "amended_day": None,
                "withdrawn_day": None,
                "withdrawn_seq": None,
                "revisions": [{"day": row["published_day"], "seq": pub_seq,
                               "ranges": copy.deepcopy(row["ranges"]),
                               "severity": row["severity"]}],
            }
            if exp_seq is not None:
                self.request_history.append(
                    [exp_seq, row.get("exploited_day", row["published_day"])])
                self.exploited_events.append({
                    "advisory_id": advisory_id,
                    "day": row.get("exploited_day", row["published_day"]),
                    "exploited_day": row.get("exploited_day"),
                    "seq": exp_seq})
        self.scans = []
        for row in parsed["scans"]:
            self.scans.append({
                "deployment_id": row["deployment_id"],
                "day": row["day"],
                "seq": synth(),
                "packages": copy.deepcopy(row["packages"]),
            })
        self.changes = []
        for row in parsed["changes"]:
            if row["day"] > self.history_floor:
                item = copy.deepcopy(row)
                item["seq"] = synth()
                self.changes.append(item)
        self.token_events = copy.deepcopy(parsed["token_events"])
        self.freezes = []
        for row in parsed["freezes"]:
            item = copy.deepcopy(row)
            item["seq"] = synth()
            self.freezes.append(item)
        self.acceptances = []
        raw_plans = parsed["plans"]
        if isinstance(raw_plans, dict):
            raw_plans = raw_plans.values()
        self.plans = {plan["day"]: copy.deepcopy(plan)
                      for plan in raw_plans}
        self.idempotency = copy.deepcopy(parsed["idempotency"])
        self.seq = counter
        self.request_history.sort(key=lambda item: item[0])
        self._reindex_derived()

    # ---- idempotency ----------------------------------------------------

    def idem_get(self, caller, key):
        return self.idempotency.get(caller, {}).get(key)

    def idem_put(self, caller, key, entry):
        self.idempotency.setdefault(caller, {})[key] = entry

    # ---- mutations ------------------------------------------------------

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
        self._reindex_derived()

    def _consider_incremental(self, timeline, advisory_id, day):
        adv = self.advisories[advisory_id]
        key = (adv["ecosystem"], adv["package"])
        version = timeline["running"].get(key)
        alive = adv["withdrawn_day"] is None
        holds = bool(alive and version is not None and
                     in_ranges(version, adv["ranges"], adv["ecosystem"]))
        held = timeline["held"]
        record = held.get(advisory_id)
        if holds:
            via = timeline["via"].get(key, ())
            if record is None:
                record = {
                    "deployment_id": timeline["deployment_id"],
                    "advisory_id": advisory_id,
                    "ecosystem": adv["ecosystem"],
                    "package": adv["package"],
                    "opened_day": day,
                    "closed_day": None,
                    "changes": [[day, version, list(via)]],
                }
                timeline["records"].append(record)
                held[advisory_id] = record
            else:
                self._update_change(record, day, version, via)
        elif record is not None:
            record["closed_day"] = day
            del held[advisory_id]

    def _timeline_incremental_scan(self, deployment_id, day, packages):
        timeline = self.dep_timelines.get(deployment_id)
        if timeline is None:
            return
        old_running = timeline["running"]
        changed = {key for key in set(old_running) | set(packages)
                   if old_running.get(key) != packages.get(key)}
        timeline["running"] = packages
        via_map = self._via_sets_for_running(packages)
        timeline["via"] = via_map
        if changed:
            affected = set()
            for key in changed:
                for advisory_id in self.advisories_by_package.get(key, ()):
                    if self.advisories[advisory_id]["withdrawn_day"] is None:
                        affected.add(advisory_id)
            for advisory_id in sorted(affected):
                self._consider_incremental(timeline, advisory_id, day)
        for advisory_id, record in list(timeline["held"].items()):
            key = (record["ecosystem"], record["package"])
            version = packages.get(key)
            if version is not None:
                self._update_change(record, day, version,
                                    via_map.get(key, ()))

    def _update_timelines_advisory(self, advisory_id, day):
        adv = self.advisories[advisory_id]
        key = (adv["ecosystem"], adv["package"])
        for deployment_id in list(self.running_package_deps.get(key, ())):
            timeline = self.dep_timelines.get(deployment_id)
            if timeline is not None:
                self._consider_incremental(timeline, advisory_id, day)

    def apply_release(self, ecosystem, package, version, day, requires=None,
                      seq=0):
        key = parse_version(version, ecosystem)
        versions = self.releases.setdefault((ecosystem, package), {})
        requires = copy.deepcopy(requires or [])
        versions[key] = {"version": version, "day": day, "yanked": False,
                         "requires": requires,
                         "_targets": tuple(r["package"] for r in requires)}
        self.release_log.append({"ecosystem": ecosystem, "package": package,
                                 "version": version, "day": day,
                                 "requires": copy.deepcopy(requires)})
        self.highest_day = max(self.highest_day, day)
        if seq:
            self._note_event(seq, day)

    def apply_yank(self, ecosystem, package, version, day, seq=0):
        key = parse_version(version, ecosystem)
        record = self.releases[(ecosystem, package)][key]
        record["yanked"] = True
        self.yank_events.append({"ecosystem": ecosystem, "package": package,
                                 "version": record["version"], "day": day})
        self.highest_day = max(self.highest_day, day)
        if seq:
            self._note_event(seq, day)

    def apply_freeze(self, deployment_id, start, until, day, seq=0):
        self.freezes.append({"deployment_id": deployment_id, "from": start,
                             "until": until, "day": day, "seq": seq})
        self.highest_day = max(self.highest_day, day)
        if seq:
            self._note_event(seq, day)

    def apply_advisory(self, advisory, day, seq=0):
        advisory_id = advisory["advisory_id"]
        ecosystem = advisory["ecosystem"]
        package = advisory["package"]
        self.advisories[advisory_id] = {
            "advisory_id": advisory_id,
            "ecosystem": ecosystem,
            "package": package,
            "likelihood": advisory["likelihood"],
            "ranges": copy.deepcopy(advisory["ranges"]),
            "severity": advisory["severity"],
            "published_day": day,
            "published_seq": seq,
            "exploited_day": None,
            "exploited_seq": None,
            "amended_day": None,
            "withdrawn_day": None,
            "withdrawn_seq": None,
            "revisions": [{"day": day, "seq": seq,
                           "ranges": copy.deepcopy(advisory["ranges"]),
                           "severity": advisory["severity"]}],
        }
        self.advisories_by_package.setdefault((ecosystem, package), []).append(
            advisory_id)
        self.highest_day = max(self.highest_day, day)
        if seq:
            self._note_event(seq, day)
        self._update_timelines_advisory(advisory_id, day)

    def apply_amendment(self, advisory_id, day, ranges, severity, seq=0):
        advisory = self.advisories[advisory_id]
        if ranges is not None:
            advisory["ranges"] = copy.deepcopy(ranges)
        if severity is not None:
            advisory["severity"] = severity
        advisory["amended_day"] = day
        advisory["revisions"].append({
            "day": day, "seq": seq,
            "ranges": copy.deepcopy(advisory["ranges"]),
            "severity": advisory["severity"]})
        self.highest_day = max(self.highest_day, day)
        if seq:
            self._note_event(seq, day)
        self._update_timelines_advisory(advisory_id, day)

    def apply_withdrawal(self, advisory_id, day, seq=0):
        advisory = self.advisories[advisory_id]
        advisory["withdrawn_day"] = day
        advisory["withdrawn_seq"] = seq
        self.highest_day = max(self.highest_day, day)
        if seq:
            self._note_event(seq, day)
        self._update_timelines_advisory(advisory_id, day)

    def apply_exploited(self, advisory_id, day, exploited_day, seq=0):
        advisory = self.advisories[advisory_id]
        advisory["exploited_day"] = exploited_day
        advisory["exploited_seq"] = seq
        self.exploited_events.append({"advisory_id": advisory_id, "day": day,
                                      "exploited_day": exploited_day,
                                      "seq": seq})
        self.highest_day = max(self.highest_day, day)
        if seq:
            self._note_event(seq, day)

    def apply_scan(self, deployment_id, day, packages, seq=0):
        deployment = self.deployments[deployment_id]
        old_highest = self.highest_day
        previous_scans = self.scans_by_deployment.get(deployment_id, ())
        prev_latest = max(((s["day"], s["seq"]) for s in previous_scans),
                          default=None)
        scan = {"deployment_id": deployment_id, "day": day, "seq": seq,
                "packages": copy.deepcopy(packages)}
        self.scans.append(scan)
        self.scans_by_deployment.setdefault(deployment_id, []).append(scan)
        package_map = {
            (row["ecosystem"], row["package"]): row["version"]
            for row in packages}
        for key in package_map:
            self.package_deployments.setdefault(key, set()).add(deployment_id)
        if prev_latest is None or (day, seq) > prev_latest:
            deployment["packages"] = dict(package_map)
            old_running = self.current_running.get(deployment_id, {})
            for key in set(old_running) - set(package_map):
                self.running_package_deps.get(key, set()).discard(deployment_id)
            for key in set(package_map) - set(old_running):
                self.running_package_deps.setdefault(key, set()).add(
                    deployment_id)
            self.current_running[deployment_id] = dict(package_map)
        if deployment["last_scan_day"] is None or day > deployment["last_scan_day"]:
            deployment["last_scan_day"] = day
        self.highest_day = max(self.highest_day, day)
        if seq:
            self._note_event(seq, day)
        if day >= old_highest:
            self._timeline_incremental_scan(deployment_id, day, package_map)
        else:
            self.dep_timelines.pop(deployment_id, None)

    def apply_change(self, deployment_id, day, criticality, windows, seq=0):
        deployment = self.deployments[deployment_id]
        record = {"deployment_id": deployment_id, "day": day, "seq": seq}
        if criticality is not None:
            deployment["criticality"] = criticality
            record["criticality"] = criticality
        if windows is not None:
            deployment["windows"] = list(windows)
            record["windows"] = list(windows)
        self.changes.append(record)
        self.highest_day = max(self.highest_day, day)
        if seq:
            self._note_event(seq, day)

    def apply_acceptance(self, deployment_id, advisory_id, start, until,
                         seq=0):
        record = {"deployment_id": deployment_id, "advisory_id": advisory_id,
                  "from": start, "until": until, "seq": seq}
        self.acceptances.append(record)
        self.acceptances_by_pair.setdefault(
            (deployment_id, advisory_id), []).append(record)
        self.highest_day = max(self.highest_day, start)
        if seq:
            self._note_event(seq, start)

    def apply_token(self, kind, name, new_token, day, seq=0):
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
        if seq:
            self._note_event(seq, day)

    def record_plan(self, day, slots, upgrades, seq=0):
        self.plans[day] = {"day": day, "slots": slots,
                           "upgrades": [dict(item) for item in upgrades]}
        self.highest_day = max(self.highest_day, day)
        if seq:
            self._note_event(seq, day)

    # ---- exposure timelines --------------------------------------------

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
                versions = self.releases.get((ecosystem, package))
                if not versions:
                    continue
                try:
                    key = parse_version(version, ecosystem)
                except ValueError:
                    continue
                record = versions.get(key)
                if record is None:
                    continue
                targets = record.get("_targets")
                if targets is None:
                    targets = tuple(req["package"]
                                    for req in record.get("requires", ()))
                    record["_targets"] = targets
                for target in targets:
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

    @staticmethod
    def _update_change(record, day, version, via):
        changes = record["changes"]
        via = list(via)
        if changes and changes[-1][0] == day:
            changes[-1] = [day, version, via]
        elif not changes or changes[-1][1] != version or changes[-1][2] != via:
            changes.append([day, version, via])

    def _build_timeline(self, deployment_id, cutoff=None):
        # Replay this deployment's scan history and advisory versions in moment
        # order.  `now` may be supplied by the caller for incremental snapshots.
        scans = []
        for scan in self.scans_by_deployment.get(deployment_id, ()):
            if cutoff is not None and scan["seq"] >= cutoff:
                continue
            packages = {(row["ecosystem"], row["package"]): row["version"]
                        for row in scan["packages"]}
            scans.append((scan["day"], scan["seq"], packages))
        scans.sort(key=lambda item: (item[0], item[1]))
        all_keys = set()
        rev_events = {}
        for _day, _seq, packages in scans:
            all_keys.update(packages)
        relevant = set()
        for key in all_keys:
            for advisory_id in self.advisories_by_package.get(key, ()):
                relevant.add(advisory_id)
        # Only advisory revisions at or after the first scan can change this
        # deployment's exposure; earlier ones establish its state at scan time.
        first_day = scans[0][0] if scans else 0
        for advisory_id in relevant:
            adv = self.advisories[advisory_id]
            revs = []
            for rev in adv["revisions"]:
                if cutoff is not None and rev["seq"] >= cutoff:
                    continue
                if rev["day"] < first_day:
                    revs.append(rev)
                else:
                    revs.append(rev)
            if not revs:
                continue
            base_rev = revs[0]
            rev_events[advisory_id] = (
                base_rev["ranges"], base_rev["severity"], revs)
        events = []
        for day, seq, packages in scans:
            events.append((day, seq, 0, packages))
        for advisory_id, (_ranges0, _sev0, revs) in rev_events.items():
            for rev in revs:
                if rev["day"] < first_day:
                    continue
                events.append((rev["day"], rev["seq"], 1, advisory_id,
                               rev["ranges"], rev["severity"]))
            adv = self.advisories[advisory_id]
            if adv["withdrawn_seq"] is not None and \
                    (cutoff is None or adv["withdrawn_seq"] < cutoff):
                events.append((adv["withdrawn_day"], adv["withdrawn_seq"], 2,
                               advisory_id))
        events.sort()
        # State at the first scan: advisory versions whose day is before it.
        running = {}
        via_map = {}
        held = {}
        records = []
        adv_cur = {}
        for advisory_id, (ranges0, sev0, revs) in rev_events.items():
            before = [r for r in revs if r["day"] < first_day or
                      (r["day"] == first_day and False)]
            # Revisions strictly before first scan are folded below by the
            # event replay of any revisions at/after first_day; choose the last
            # revision whose (day, seq) precedes the first scan moment.
            snapshot_rev = None
            if scans:
                moment = (scans[0][0], scans[0][1])
                for r in revs:
                    if (r["day"], r["seq"]) <= moment:
                        snapshot_rev = r
            if snapshot_rev is not None:
                adv_cur[advisory_id] = {
                    "ranges": copy.deepcopy(snapshot_rev["ranges"]),
                    "severity": snapshot_rev["severity"], "alive": True}
            elif before:
                adv_cur[advisory_id] = {
                    "ranges": copy.deepcopy(before[-1]["ranges"]),
                    "severity": before[-1]["severity"], "alive": True}
        # Apply withdrawal before the first scan if any.
        for advisory_id, (_r, _s, revs) in rev_events.items():
            adv = self.advisories[advisory_id]
            if adv["withdrawn_seq"] is not None and scans:
                if (cutoff is None or adv["withdrawn_seq"] < cutoff) and \
                        (adv["withdrawn_day"], adv["withdrawn_seq"]) < \
                        (scans[0][0], scans[0][1]):
                    adv_cur[advisory_id]["alive"] = False

        def consider(advisory_id, day):
            adv = self.advisories[advisory_id]
            state = adv_cur.get(advisory_id)
            key = (adv["ecosystem"], adv["package"])
            version = running.get(key)
            holds = bool(state and state["alive"] and version is not None and
                         in_ranges(version, state["ranges"],
                                   adv["ecosystem"]))
            record = held.get(advisory_id)
            if holds:
                via = via_map.get(key, ())
                if record is None:
                    record = {
                        "deployment_id": deployment_id,
                        "advisory_id": advisory_id,
                        "ecosystem": adv["ecosystem"],
                        "package": adv["package"],
                        "opened_day": day,
                        "closed_day": None,
                        "changes": [[day, version, list(via)]],
                    }
                    records.append(record)
                    held[advisory_id] = record
                else:
                    self._update_change(record, day, version, via)
            elif record is not None:
                record["closed_day"] = day
                del held[advisory_id]

        for event in events:
            day, _seq, kind = event[0], event[1], event[2]
            if kind == 0:
                new_running = event[3]
                changed = {key for key in set(running) | set(new_running)
                           if running.get(key) != new_running.get(key)}
                running = new_running
                via_map = self._via_sets_for_running(running)
                if changed:
                    affected = set()
                    for key in changed:
                        for advisory_id in self.advisories_by_package.get(
                                key, ()):
                            if advisory_id in adv_cur:
                                affected.add(advisory_id)
                    for advisory_id in sorted(affected):
                        consider(advisory_id, day)
                for advisory_id, record in list(held.items()):
                    key = (record["ecosystem"], record["package"])
                    version = running.get(key)
                    if version is not None:
                        self._update_change(record, day, version,
                                            via_map.get(key, ()))
            elif kind == 1:
                advisory_id, ranges, severity = event[3], event[4], event[5]
                adv_cur[advisory_id] = {
                    "ranges": copy.deepcopy(ranges), "severity": severity,
                    "alive": True}
                consider(advisory_id, day)
            else:
                advisory_id = event[3]
                if advisory_id in adv_cur:
                    adv_cur[advisory_id]["alive"] = False
                if advisory_id in held:
                    held[advisory_id]["closed_day"] = day
                    del held[advisory_id]
        return {"deployment_id": deployment_id, "records": records,
                "held": held, "running": running, "via": via_map}

    def _incremental_cutoff_timeline(self, deployment_id, cutoff, base):
        timeline = {
            "deployment_id": deployment_id,
            "records": copy.deepcopy(base["records"]),
            "held": copy.deepcopy(base["held"]),
            "running": copy.deepcopy(base["running"]),
            "via": copy.deepcopy(base["via"]),
        }
        for scan in self.scans_by_deployment.get(deployment_id, ()):
            if scan["seq"] < cutoff:
                continue
            packages = {(row["ecosystem"], row["package"]): row["version"]
                        for row in scan["packages"]}
            day = scan["day"]
            old_running = timeline["running"]
            changed = {key for key in set(old_running) | set(packages)
                       if old_running.get(key) != packages.get(key)}
            timeline["running"] = packages
            via_map = self._via_sets_for_running(packages)
            timeline["via"] = via_map
            if changed:
                affected = set()
                for key in changed:
                    for advisory_id in self.advisories_by_package.get(key, ()):
                        affected.add(advisory_id)
                for advisory_id in sorted(affected):
                    self._consider_cutoff_incremental(
                        timeline, advisory_id, day, cutoff)
            for advisory_id, record in list(timeline["held"].items()):
                key = (record["ecosystem"], record["package"])
                version = packages.get(key)
                if version is not None:
                    self._update_change(record, day, version,
                                        via_map.get(key, ()))
        return timeline

    def _advisory_state_at(self, advisory_id, cutoff):
        adv = self.advisories[advisory_id]
        snapshot_rev = None
        for rev in adv["revisions"]:
            if rev["seq"] >= cutoff:
                break
            snapshot_rev = rev
        if snapshot_rev is None:
            return None, False
        alive = True
        if adv["withdrawn_seq"] is not None and adv["withdrawn_seq"] < cutoff:
            alive = False
        return (snapshot_rev["ranges"], snapshot_rev["severity"]), alive

    def _consider_cutoff_incremental(self, timeline, advisory_id, day, cutoff):
        adv = self.advisories[advisory_id]
        state, alive = self._advisory_state_at(advisory_id, cutoff)
        key = (adv["ecosystem"], adv["package"])
        version = timeline["running"].get(key)
        holds = bool(state is not None and alive and version is not None and
                     in_ranges(version, state[0], adv["ecosystem"]))
        held = timeline["held"]
        record = held.get(advisory_id)
        if holds:
            via = timeline["via"].get(key, ())
            if record is None:
                record = {
                    "deployment_id": timeline["deployment_id"],
                    "advisory_id": advisory_id,
                    "ecosystem": adv["ecosystem"],
                    "package": adv["package"],
                    "opened_day": day,
                    "closed_day": None,
                    "changes": [[day, version, list(via)]],
                }
                timeline["records"].append(record)
                held[advisory_id] = record
            else:
                self._update_change(record, day, version, via)
        elif record is not None:
            record["closed_day"] = day
            del held[advisory_id]

    def _cutoff_timelines(self, cutoff):
        cache_key = ("cuttls", cutoff)
        cached = self.rows_cache.get(cache_key)
        if cached is not None:
            return cached
        timelines = {}
        scans_by_dep = {}
        for dep_id in sorted(self.deployments):
            scans = []
            for scan in self.scans_by_deployment.get(dep_id, ()):
                if scan["seq"] >= cutoff:
                    continue
                packages = {(row["ecosystem"], row["package"]): row["version"]
                            for row in scan["packages"]}
                scans.append((scan["day"], scan["seq"], packages))
            scans.sort(key=lambda item: (item[0], item[1]))
            scans_by_dep[dep_id] = scans
            timelines[dep_id] = {
                "deployment_id": dep_id, "records": [], "held": {},
                "running": {}, "via": {}}
        events = []
        for dep_id, scans in scans_by_dep.items():
            for day, seq, packages in scans:
                events.append((day, seq, 0, dep_id, packages))
        for advisory_id, adv in self.advisories.items():
            for rev in adv["revisions"]:
                if rev["seq"] >= cutoff:
                    break
                events.append((rev["day"], rev["seq"], 1, advisory_id,
                               rev["ranges"], rev["severity"]))
            if adv["withdrawn_seq"] is not None and \
                    adv["withdrawn_seq"] < cutoff:
                events.append((adv["withdrawn_day"], adv["withdrawn_seq"], 2,
                               advisory_id))
        events.sort()
        adv_state = {}
        running_deps = {}
        cover_cache = {}
        for event in events:
            day, _seq, kind = event[0], event[1], event[2]
            if kind == 0:
                dep_id, packages = event[3], event[4]
                timeline = timelines[dep_id]
                old_running = timeline["running"]
                changed = {key for key in set(old_running) | set(packages)
                           if old_running.get(key) != packages.get(key)}
                if not changed:
                    continue
                for key in set(old_running) - set(packages):
                    running_deps.get(key, set()).discard(dep_id)
                for key in set(packages) - set(old_running):
                    running_deps.setdefault(key, set()).add(dep_id)
                timeline["running"] = packages
                via_map = self._via_sets_for_running(packages)
                timeline["via"] = via_map
                if changed:
                    affected = set()
                    for key in changed:
                        for advisory_id in self.advisories_by_package.get(
                                key, ()):
                            st = adv_state.get(advisory_id)
                            if st and st[2]:
                                affected.add(advisory_id)
                    for advisory_id in sorted(affected):
                        self._cutoff_consider(timeline, advisory_id, day,
                                              adv_state, cover_cache)
                for advisory_id, record in list(timeline["held"].items()):
                    key = (record["ecosystem"], record["package"])
                    version = packages.get(key)
                    if version is not None:
                        self._update_change(record, day, version,
                                            via_map.get(key, ()))
            elif kind == 1:
                advisory_id, ranges, severity = event[3], event[4], event[5]
                adv_state[advisory_id] = [ranges, severity, True, _seq]
                adv = self.advisories[advisory_id]
                key = (adv["ecosystem"], adv["package"])
                for dep_id in list(running_deps.get(key, ())):
                    self._cutoff_consider(timelines[dep_id], advisory_id,
                                          day, adv_state, cover_cache)
            else:
                advisory_id = event[3]
                if advisory_id in adv_state:
                    adv_state[advisory_id][2] = False
                adv = self.advisories[advisory_id]
                key = (adv["ecosystem"], adv["package"])
                for dep_id in list(running_deps.get(key, ())):
                    timeline = timelines[dep_id]
                    record = timeline["held"].pop(advisory_id, None)
                    if record is not None:
                        record["closed_day"] = day
        result = {}
        for dep_id, timeline in timelines.items():
            result[dep_id] = {
                "deployment_id": dep_id,
                "records": timeline["records"],
                "held": timeline["held"],
                "running": timeline["running"], "via": timeline["via"]}
        if len(self.rows_cache) > 32:
            for old_key in list(self.rows_cache)[:8]:
                if old_key[0] in ("cuttls", "cutrows"):
                    self.rows_cache.pop(old_key, None)
        self.rows_cache[cache_key] = result
        return result

    def _cutoff_consider(self, timeline, advisory_id, day, adv_state,
                         cover_cache=None):
        adv = self.advisories[advisory_id]
        state = adv_state.get(advisory_id)
        key = (adv["ecosystem"], adv["package"])
        version = timeline["running"].get(key)
        if state and state[2] and version is not None:
            if cover_cache is not None:
                ck = (advisory_id, state[3], version)
                holds = cover_cache.get(ck)
                if holds is None:
                    holds = in_ranges(version, state[0], adv["ecosystem"])
                    cover_cache[ck] = holds
            else:
                holds = in_ranges(version, state[0], adv["ecosystem"])
        else:
            holds = False
        held = timeline["held"]
        record = held.get(advisory_id)
        if holds:
            via = timeline["via"].get(key, ())
            if record is None:
                record = {
                    "deployment_id": timeline["deployment_id"],
                    "advisory_id": advisory_id,
                    "ecosystem": adv["ecosystem"],
                    "package": adv["package"],
                    "opened_day": day,
                    "closed_day": None,
                    "changes": [[day, version, list(via)]],
                }
                timeline["records"].append(record)
                held[advisory_id] = record
            else:
                self._update_change(record, day, version, via)
        elif record is not None:
            record["closed_day"] = day
            del held[advisory_id]

    def _timeline(self, deployment_id, cutoff=None):
        if cutoff is None:
            timeline = self.dep_timelines.get(deployment_id)
            if timeline is None:
                timeline = self._build_timeline(deployment_id, None)
                self.dep_timelines[deployment_id] = timeline
            return timeline
        bucket = self.cutoff_cache.get(cutoff)
        if bucket is None:
            if len(self.cutoff_cache) >= 2:
                self.cutoff_cache.popitem(last=False)
            bucket = {}
            self.cutoff_cache[cutoff] = bucket
        else:
            self.cutoff_cache.move_to_end(cutoff)
        timeline = bucket.get(deployment_id)
        if timeline is None:
            timeline = self._build_timeline(deployment_id, cutoff)
            bucket[deployment_id] = timeline
        return timeline

    def _cached_rows(self, day, cutoff):
        if cutoff is not None:
            return self._build_cutoff_rows(cutoff, day)
        key = ("now", day, self.seq)
        cached = self.rows_cache.get(key)
        if cached is not None:
            return cached
        rows = self.exposure_rows_at_uncached(day, None)
        if len(self.rows_cache) > 24:
            for old_key in list(self.rows_cache)[:8]:
                if old_key[0] == "now":
                    self.rows_cache.pop(old_key, None)
        self.rows_cache[key] = rows
        return rows

    def cutoff_for_known(self, known):
        for seq, day in self.request_history:
            if day > known:
                return seq
        return None

    def _severity_on(self, advisory_id, day, cutoff=None):
        adv = self.advisories[advisory_id]
        if cutoff is None:
            key = ("all", self.seq, day)
        else:
            key = (cutoff, day)
        cache = adv.setdefault("_sev_cache", {})
        if key in cache:
            return cache[key]
        best = None
        best_key = None
        for rev in adv["revisions"]:
            if cutoff is not None and rev["seq"] >= cutoff:
                continue
            if rev["day"] <= day:
                rkey = (rev["day"], rev["seq"])
                if best_key is None or rkey > best_key:
                    best_key = rkey
                    best = rev["severity"]
        if best is None:
            best = adv["severity"]
        cache[key] = best
        return best

    def _exploited_on(self, advisory_id, day, cutoff=None):
        adv = self.advisories[advisory_id]
        if cutoff is None:
            if adv["exploited_day"] is None:
                return False
            return adv["exploited_day"] <= day
        key = ("exp", cutoff, day)
        cache = adv.setdefault("_exp_cache", {})
        if key in cache:
            return cache[key]
        latest = None
        for row in self.exploited_events:
            if row["advisory_id"] != advisory_id or row["seq"] >= cutoff:
                continue
            if latest is None or row["seq"] > latest["seq"]:
                latest = row
        if latest is None:
            value = False
        else:
            value = latest["exploited_day"] <= day
        cache[key] = value
        return value

    def _accepted_until(self, deployment_id, advisory_id, day, cutoff=None):
        pair = (deployment_id, advisory_id)
        acceptances = self.acceptances_by_pair.get(pair)
        if not acceptances:
            return None
        if cutoff is None:
            key = ("accall", self.seq, day)
        else:
            key = ("acc", cutoff, day)
        cache = self.acceptances_by_pair.setdefault(("__cache__", pair), {})
        if key in cache:
            return cache[key]
        best = None
        for acc in acceptances:
            if cutoff is not None and acc["seq"] >= cutoff:
                continue
            if acc["from"] <= day <= acc["until"]:
                if best is None or acc["until"] > best:
                    best = acc["until"]
        cache[key] = best
        return best

    def _deployment_values_map_at(self, day, cutoff=None):
        values = {}
        for dep_id, dep in self.deployments.items():
            init = self.initial_deployments.get(dep_id)
            if init is None:
                values[dep_id] = {"criticality": dep["criticality"],
                                  "windows": list(dep["windows"])}
            else:
                values[dep_id] = {"criticality": init["criticality"],
                                  "windows": list(init["windows"])}
        for change in self.changes:
            if change["day"] > day:
                continue
            if cutoff is not None and change["seq"] >= cutoff:
                continue
            value = values.get(change["deployment_id"])
            if value is None:
                continue
            if "criticality" in change:
                value["criticality"] = change["criticality"]
            if "windows" in change:
                value["windows"] = list(change["windows"])
        return values

    def _build_cutoff_rows(self, cutoff, day):
        cache_key = ("cutrows", cutoff, day)
        cached = self.rows_cache.get(cache_key)
        if cached is not None:
            return cached
        bucket = self.cutoff_cache.get(cutoff)
        if bucket is None:
            if len(self.cutoff_cache) >= 2:
                self.cutoff_cache.popitem(last=False)
            bucket = {}
            self.cutoff_cache[cutoff] = bucket
        else:
            self.cutoff_cache.move_to_end(cutoff)
        rows = []
        timelines = self._cutoff_timelines(cutoff)
        for deployment_id in sorted(self.deployments):
            timeline = timelines[deployment_id]
            for record in timeline["records"]:
                opened = record["opened_day"]
                closed = record["closed_day"]
                if opened > day or (closed is not None and closed <= day):
                    continue
                version = None
                via = None
                for change in record["changes"]:
                    if change[0] <= day:
                        version, via = change[1], change[2]
                    else:
                        break
                if version is None:
                    continue
                advisory_id = record["advisory_id"]
                severity = self._severity_on(advisory_id, day, cutoff)
                fix_by = opened + fix_by_days(severity)
                exploited = self._exploited_on(advisory_id, day, cutoff)
                accepted_until = self._accepted_until(
                    deployment_id, advisory_id, day, cutoff)
                overdue = day > fix_by and accepted_until is None
                rows.append({
                    "deployment_id": deployment_id,
                    "advisory_id": advisory_id,
                    "ecosystem": record["ecosystem"],
                    "package": record["package"],
                    "version": version,
                    "via": list(via),
                    "opened_day": opened,
                    "fix_by": fix_by,
                    "exploited": exploited,
                    "overdue": overdue,
                    "accepted_until": accepted_until,
                })
        rows.sort(key=lambda r: (r["deployment_id"], r["advisory_id"]))
        if len(self.rows_cache) > 24:
            for old_key in list(self.rows_cache)[:8]:
                if old_key[0] == "cutrows":
                    self.rows_cache.pop(old_key, None)
        self.rows_cache[cache_key] = rows
        return rows

    def _aggregate_timelines(self, cutoff):
        if cutoff is None:
            key = ("now", self.seq)
            cached = self.rows_cache.get(key)
            if cached is not None:
                return cached
            records_by_dep = {}
            for deployment_id in sorted(self.deployments):
                timeline = self._timeline(deployment_id, None)
                records_by_dep[deployment_id] = list(timeline["records"])
            self.rows_cache[key] = records_by_dep
            return records_by_dep
        bucket = self.cutoff_cache.get(cutoff)
        aggregate = bucket.get("__aggregate__") if isinstance(bucket, dict) else None
        if aggregate is not None:
            return aggregate
        records_by_dep = {}
        for deployment_id in sorted(self.deployments):
            timeline = self._timeline(deployment_id, cutoff)
            records_by_dep[deployment_id] = list(timeline["records"])
        if isinstance(bucket, dict):
            bucket["__aggregate__"] = records_by_dep
        return records_by_dep

    def exposure_rows_at(self, day, cutoff=None):
        return self._cached_rows(day, cutoff)

    def exposure_rows_at_uncached(self, day, cutoff=None):
        rows = []
        records_by_dep = self._aggregate_timelines(cutoff)
        for deployment_id in sorted(self.deployments):
            timeline = self._timeline(deployment_id, cutoff)
            if cutoff is None and day >= self.highest_day:
                source = timeline["held"].values()
            else:
                source = records_by_dep.get(deployment_id, ())
            for record in source:
                opened = record["opened_day"]
                closed = record["closed_day"]
                if opened > day or (closed is not None and closed <= day):
                    continue
                version = None
                via = None
                for change in record["changes"]:
                    if change[0] <= day:
                        version, via = change[1], change[2]
                    else:
                        break
                if version is None:
                    continue
                advisory_id = record["advisory_id"]
                severity = self._severity_on(advisory_id, day, cutoff)
                fix_by = opened + fix_by_days(severity)
                exploited = self._exploited_on(advisory_id, day, cutoff)
                accepted_until = self._accepted_until(
                    deployment_id, advisory_id, day, cutoff)
                overdue = day > fix_by and accepted_until is None
                rows.append({
                    "deployment_id": deployment_id,
                    "advisory_id": advisory_id,
                    "ecosystem": record["ecosystem"],
                    "package": record["package"],
                    "version": version,
                    "via": list(via),
                    "opened_day": opened,
                    "fix_by": fix_by,
                    "exploited": exploited,
                    "overdue": overdue,
                    "accepted_until": accepted_until,
                })
        rows.sort(key=lambda r: (r["deployment_id"], r["advisory_id"]))
        return rows

    def summary_at(self, day, cutoff=None):
        rows = self.exposure_rows_at(day, cutoff)
        values = self._deployment_values_map_at(day, cutoff)
        risk = 0
        for row in rows:
            if row["accepted_until"] is not None:
                continue
            advisory = self.advisories[row["advisory_id"]]
            value = values.get(row["deployment_id"])
            if value is None:
                value = {"criticality":
                         self.deployments[row["deployment_id"]]["criticality"]}
            severity = self._severity_on(row["advisory_id"], day, cutoff)
            risk += value["criticality"] * severity * \
                (10 if row["exploited"] else 1) * \
                (5 if row["overdue"] else 1)
        return {
            "day": day,
            "open_exposures": len(rows),
            "overdue": sum(1 for row in rows if row["overdue"]),
            "exploited_open": sum(1 for row in rows if row["exploited"]),
            "risk": risk,
        }

    def is_currently_open(self, deployment_id, advisory_id):
        if deployment_id not in self.deployments:
            return False
        timeline = self._timeline(deployment_id, None)
        return advisory_id in timeline["held"]

    def open_exposure_rows(self):
        return self.exposure_rows_at(self.highest_day, None)

    def summary(self):
        return self.summary_at(self.highest_day, None)

    def _exposure_rows_at(self, day):
        return self.exposure_rows_at(day, None)

    def summary_as_of(self, day):
        return self.summary_at(day, None)

    def _latest_scan(self, deployment_id, max_day=None):
        latest = None
        for scan in self.scans_by_deployment.get(deployment_id, ()):
            if max_day is not None and scan["day"] > max_day:
                continue
            if latest is None or \
                    (scan["day"], scan["seq"]) > (latest["day"], latest["seq"]):
                latest = scan
        return latest

    def deployment_view(self, deployment_id):
        deployment = self.deployments[deployment_id]
        latest = self._latest_scan(deployment_id)
        return {
            "deployment_id": deployment_id,
            "team_id": deployment["team_id"],
            "criticality": deployment["criticality"],
            "windows": list(deployment["windows"]),
            "packages": [
                {"ecosystem": row["ecosystem"], "package": row["package"],
                 "version": row["version"]}
                for row in (latest["packages"] if latest else ())
            ],
            "last_scan_day": latest["day"] if latest else None,
        }

    def deployment_view_as_of(self, deployment_id, day):
        values = self._deployment_values_map_at(day, None)
        value = values.get(deployment_id)
        if value is None:
            dep = self.deployments[deployment_id]
            value = {"criticality": dep["criticality"],
                     "windows": list(dep["windows"])}
        latest = self._latest_scan(deployment_id, day)
        deployment = self.deployments[deployment_id]
        packages = [
            {"ecosystem": row["ecosystem"], "package": row["package"],
             "version": row["version"]}
            for row in (latest["packages"] if latest else ())
        ]
        return {
            "deployment_id": deployment_id,
            "team_id": deployment["team_id"],
            "criticality": value["criticality"],
            "windows": list(value["windows"]),
            "packages": packages,
            "last_scan_day": latest["day"] if latest else None,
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
            "amended_day": advisory["amended_day"],
            "withdrawn_day": advisory["withdrawn_day"],
        }

    def frozen_on(self, deployment_id, day):
        return any(freeze["deployment_id"] == deployment_id and
                   freeze["from"] <= day <= freeze["until"]
                   for freeze in self.freezes)

    def plan_snapshot(self, day, slots):
        rows = self.exposure_rows_at(day, None)
        exposures = [{
            "deployment_id": row["deployment_id"],
            "advisory_id": row["advisory_id"],
            "ecosystem": row["ecosystem"],
            "package": row["package"],
            "version": row["version"],
            "via": list(row["via"]),
            "opened_day": row["opened_day"],
            "fix_by": row["fix_by"],
            "accepted": row["accepted_until"] is not None,
            "accepted_until": row["accepted_until"],
        } for row in rows]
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
            latest = self._latest_scan(deployment_id)
            if latest is not None:
                nested = {}
                for row in latest["packages"]:
                    nested.setdefault(row["ecosystem"], {})[row["package"]] = \
                        row["version"]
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
            if advisory["withdrawn_day"] is not None:
                continue
            advisories[advisory_id] = {
                "ecosystem": advisory["ecosystem"],
                "package": advisory["package"],
                "ranges": copy.deepcopy(advisory["ranges"]),
                "severity": advisory["severity"],
                "likelihood": advisory["likelihood"],
                "published_day": advisory["published_day"],
                "exploited_day": advisory["exploited_day"],
            }
        return {"day": day, "slots": slots, "deployments": deployments,
                "running": running, "releases": releases,
                "advisories": advisories, "exposures": exposures}


# ---- v4 state validation --------------------------------------------------

def _v4_check(condition):
    if not condition:
        raise ValidationFailed("invalid export state")


def _v4_range(value, ecosystem):
    _v4_check(isinstance(value, dict) and
              set(value.keys()) == {"introduced", "fixed"})
    introduced = value["introduced"]
    fixed = value["fixed"]
    if introduced is not None:
        _v4_check(isinstance(introduced, str) and
                  valid_version(introduced, ecosystem))
    if fixed is not None:
        _v4_check(isinstance(fixed, str) and
                  valid_version(fixed, ecosystem))
    if introduced is not None and fixed is not None:
        _v4_check(parse_version(introduced, ecosystem) <
                  parse_version(fixed, ecosystem))
    return {"introduced": introduced, "fixed": fixed}


def _v4_ranges(value, ecosystem):
    _v4_check(isinstance(value, list) and 1 <= len(value) <= 10)
    return [_v4_range(one, ecosystem) for one in value]


def _v4_requires(value, ecosystem, own_package):
    _v4_check(isinstance(value, list) and len(value) <= 10)
    seen = set()
    result = []
    for item in value:
        _v4_check(isinstance(item, dict) and
                  set(item.keys()) == {"package", "range"})
        package = item["package"]
        _v4_check(isinstance(package, str) and valid_package(package))
        _v4_check(package != own_package and package not in seen)
        seen.add(package)
        result.append({"package": package,
                       "range": _v4_range(item["range"], ecosystem)})
    return result


def _parse_v4(state):
    _v4_check(isinstance(state, dict) and set(state.keys()) == STATE_FIELDS_V4)
    highest = state["highest_day"]
    floor = state["history_floor"]
    seq_max = state["seq"]
    _v4_check(is_int(highest) and highest >= 0)
    _v4_check(is_int(floor) and 0 <= floor <= highest)
    _v4_check(is_int(seq_max) and seq_max >= 0)

    team_tokens = state["team_tokens"]
    _v4_check(isinstance(team_tokens, dict) and all(
        isinstance(k, str) and valid_id(k) and isinstance(v, str) and v
        for k, v in team_tokens.items()))
    role_tokens = state["role_tokens"]
    _v4_check(isinstance(role_tokens, dict) and
              set(role_tokens.keys()) == {"feed", "scanner", "ops"} and
              all(isinstance(v, str) and v for v in role_tokens.values()))
    all_tokens = state["all_tokens"]
    _v4_check(isinstance(all_tokens, list) and
              all(isinstance(t, str) and t for t in all_tokens) and
              len(set(all_tokens)) == len(all_tokens) and
              all_tokens == sorted(all_tokens))
    all_token_set = set(all_tokens)
    active_tokens = list(team_tokens.values()) + list(role_tokens.values())
    _v4_check(len(set(active_tokens)) == len(active_tokens))
    _v4_check(set(active_tokens) <= all_token_set)

    raw_deps = state["deployments"]
    _v4_check(isinstance(raw_deps, dict))
    deployments = {}
    for dep_id, row in raw_deps.items():
        _v4_check(isinstance(dep_id, str) and valid_id(dep_id))
        _v4_check(isinstance(row, dict) and set(row.keys()) == {
            "team_id", "criticality", "windows", "packages",
            "last_scan_day"})
        _v4_check(isinstance(row["team_id"], str) and
                  row["team_id"] in team_tokens)
        _v4_check(is_int(row["criticality"]) and
                  1 <= row["criticality"] <= 5)
        _v4_check(isinstance(row["windows"], list) and row["windows"] and
                  all(is_int(w) and 0 <= w <= 6 for w in row["windows"]) and
                  len(set(row["windows"])) == len(row["windows"]))
        _v4_check(isinstance(row["packages"], list))
        seen = set()
        packages = []
        for item in row["packages"]:
            _v4_check(isinstance(item, dict) and set(item.keys()) == {
                "ecosystem", "package", "version"})
            eco = item["ecosystem"]
            pkg = item["package"]
            ver = item["version"]
            _v4_check(isinstance(eco, str) and valid_ecosystem(eco))
            _v4_check(isinstance(pkg, str) and valid_package(pkg))
            _v4_check(isinstance(ver, str) and valid_version(ver, eco))
            _v4_check((eco, pkg) not in seen)
            seen.add((eco, pkg))
            packages.append({"ecosystem": eco, "package": pkg,
                             "version": ver})
        _v4_check(row["last_scan_day"] is None or
                  (is_int(row["last_scan_day"]) and row["last_scan_day"] >= 0))
        deployments[dep_id] = {
            "team_id": row["team_id"], "criticality": row["criticality"],
            "windows": list(row["windows"]), "packages": packages,
            "last_scan_day": row["last_scan_day"]}

    raw_initial = state["initial_deployments"]
    _v4_check(isinstance(raw_initial, dict) and
              set(raw_initial.keys()) == set(deployments.keys()))
    initial = {}
    for dep_id, row in raw_initial.items():
        _v4_check(isinstance(row, dict) and set(row.keys()) == {
            "criticality", "windows"})
        _v4_check(is_int(row["criticality"]) and
                  1 <= row["criticality"] <= 5)
        _v4_check(isinstance(row["windows"], list) and row["windows"] and
                  all(is_int(w) and 0 <= w <= 6 for w in row["windows"]) and
                  len(set(row["windows"])) == len(row["windows"]))
        initial[dep_id] = {"criticality": row["criticality"],
                           "windows": list(row["windows"])}

    releases = []
    seen_rel = set()
    raw_releases = state["releases"]
    _v4_check(isinstance(raw_releases, list))
    for row in raw_releases:
        _v4_check(isinstance(row, dict) and set(row.keys()) == {
            "ecosystem", "package", "version", "day", "requires"})
        eco = row["ecosystem"]
        pkg = row["package"]
        _v4_check(isinstance(eco, str) and valid_ecosystem(eco))
        _v4_check(isinstance(pkg, str) and valid_package(pkg))
        _v4_check(isinstance(row["version"], str) and
                  valid_version(row["version"], eco))
        _v4_check(is_int(row["day"]) and row["day"] >= 0)
        key = parse_version(row["version"], eco)
        _v4_check((eco, pkg, key) not in seen_rel)
        seen_rel.add((eco, pkg, key))
        requires = _v4_requires(row["requires"], eco, pkg)
        releases.append({"ecosystem": eco, "package": pkg,
                         "version": row["version"], "day": row["day"],
                         "requires": requires})
    release_index = {
        (row["ecosystem"], row["package"],
         parse_version(row["version"], row["ecosystem"])): row
        for row in releases}
    yanks = []
    raw_yanks = state["yanks"]
    _v4_check(isinstance(raw_yanks, list))
    seen_yanks = set()
    for row in raw_yanks:
        _v4_check(isinstance(row, dict) and set(row.keys()) == {
            "ecosystem", "package", "version", "day"})
        eco = row["ecosystem"]
        pkg = row["package"]
        _v4_check(isinstance(eco, str) and valid_ecosystem(eco))
        _v4_check(isinstance(pkg, str) and valid_package(pkg))
        _v4_check(isinstance(row["version"], str) and
                  valid_version(row["version"], eco))
        _v4_check(is_int(row["day"]) and row["day"] >= 0)
        key = parse_version(row["version"], eco)
        release = release_index.get((eco, pkg, key))
        _v4_check(release is not None and
                  release["version"] == row["version"])
        _v4_check((eco, pkg, key) not in seen_yanks)
        seen_yanks.add((eco, pkg, key))
        _v4_check(row["day"] >= release["day"])
        yanks.append(copy.deepcopy(row))

    advisories = {}
    raw_advisories = state["advisories"]
    _v4_check(isinstance(raw_advisories, dict))
    for advisory_id, row in raw_advisories.items():
        _v4_check(isinstance(advisory_id, str) and valid_id(advisory_id))
        _v4_check(isinstance(row, dict) and set(row.keys()) == {
            "advisory_id", "ecosystem", "package", "likelihood", "ranges",
            "severity", "published_day", "published_seq", "exploited_day",
            "exploited_seq", "amended_day", "withdrawn_day",
            "withdrawn_seq", "revisions"})
        _v4_check(row["advisory_id"] == advisory_id)
        _v4_check(isinstance(row["ecosystem"], str) and
                  valid_ecosystem(row["ecosystem"]))
        _v4_check(isinstance(row["package"], str) and
                  valid_package(row["package"]))
        _v4_check(is_int(row["likelihood"]) and
                  0 <= row["likelihood"] <= 1000)
        _v4_check(is_int(row["severity"]) and
                  0 <= row["severity"] <= 100)
        _v4_check(is_int(row["published_day"]) and
                  row["published_day"] >= 0)
        _v4_check(is_int(row["published_seq"]) and
                  1 <= row["published_seq"] <= seq_max)
        _v4_check(isinstance(row["revisions"], list) and
                  row["revisions"])
        advisory_ranges = _v4_ranges(row["ranges"], row["ecosystem"])
        revisions = []
        previous = None
        for rev in row["revisions"]:
            _v4_check(isinstance(rev, dict) and set(rev.keys()) == {
                "day", "seq", "ranges", "severity"})
            _v4_check(is_int(rev["day"]) and rev["day"] >= 0)
            _v4_check(is_int(rev["seq"]) and 1 <= rev["seq"] <= seq_max)
            _v4_check(is_int(rev["severity"]) and
                      0 <= rev["severity"] <= 100)
            if previous is not None:
                _v4_check(rev["seq"] > previous["seq"] and
                          rev["day"] >= previous["day"])
            previous = rev
            revisions.append({
                "day": rev["day"], "seq": rev["seq"],
                "ranges": _v4_ranges(rev["ranges"], row["ecosystem"]),
                "severity": rev["severity"]})
        first_rev = revisions[0]
        last_rev = revisions[-1]
        _v4_check(first_rev["day"] == row["published_day"] and
                  first_rev["seq"] == row["published_seq"])
        _v4_check(advisory_ranges == last_rev["ranges"] and
                  row["severity"] == last_rev["severity"])
        if len(revisions) == 1:
            _v4_check(row["amended_day"] is None)
        else:
            _v4_check(is_int(row["amended_day"]) and
                      row["amended_day"] == last_rev["day"])
        if row["withdrawn_day"] is None:
            _v4_check(row["withdrawn_seq"] is None)
            withdrawn_day = None
            withdrawn_seq = None
        else:
            _v4_check(is_int(row["withdrawn_day"]) and
                      row["withdrawn_day"] >= last_rev["day"])
            _v4_check(is_int(row["withdrawn_seq"]) and
                      1 <= row["withdrawn_seq"] <= seq_max and
                      row["withdrawn_seq"] > last_rev["seq"])
            withdrawn_day = row["withdrawn_day"]
            withdrawn_seq = row["withdrawn_seq"]
        if row["exploited_day"] is None:
            _v4_check(row["exploited_seq"] is None)
            exploited_day = None
            exploited_seq = None
        else:
            _v4_check(is_int(row["exploited_day"]) and
                      row["exploited_day"] >= row["published_day"])
            _v4_check(is_int(row["exploited_seq"]) and
                      1 <= row["exploited_seq"] <= seq_max and
                      row["exploited_seq"] > row["published_seq"])
            if withdrawn_seq is not None:
                _v4_check(row["exploited_seq"] < withdrawn_seq)
            exploited_day = row["exploited_day"]
            exploited_seq = row["exploited_seq"]
        advisories[advisory_id] = {
            "advisory_id": advisory_id,
            "ecosystem": row["ecosystem"], "package": row["package"],
            "likelihood": row["likelihood"],
            "ranges": advisory_ranges,
            "severity": row["severity"],
            "published_day": row["published_day"],
            "published_seq": row["published_seq"],
            "exploited_day": exploited_day,
            "exploited_seq": exploited_seq,
            "amended_day": row["amended_day"],
            "withdrawn_day": withdrawn_day,
            "withdrawn_seq": withdrawn_seq,
            "revisions": revisions,
        }

    raw_exploits = state["exploited_events"]
    _v4_check(isinstance(raw_exploits, list))
    exploited_events = []
    exploited_by_advisory = {}
    for row in raw_exploits:
        _v4_check(isinstance(row, dict) and set(row.keys()) == {
            "advisory_id", "day", "exploited_day", "seq"})
        advisory_id = row["advisory_id"]
        _v4_check(advisory_id in advisories)
        _v4_check(advisory_id not in exploited_by_advisory)
        _v4_check(is_int(row["day"]) and row["day"] >= 0)
        _v4_check(is_int(row["exploited_day"]) and row["exploited_day"] >= 0)
        _v4_check(row["exploited_day"] <= row["day"])
        _v4_check(is_int(row["seq"]) and 1 <= row["seq"] <= seq_max)
        advisory = advisories[advisory_id]
        _v4_check(advisory["exploited_day"] == row["exploited_day"] and
                  advisory["exploited_seq"] == row["seq"])
        if advisory["withdrawn_day"] is not None:
            _v4_check(row["seq"] < advisory["withdrawn_seq"] and
                      row["day"] <= advisory["withdrawn_day"])
        exploited_by_advisory[advisory_id] = row
        exploited_events.append(copy.deepcopy(row))
    for advisory_id, advisory in advisories.items():
        if advisory["exploited_day"] is not None:
            _v4_check(advisory_id in exploited_by_advisory)

    raw_scans = state["scans"]
    _v4_check(isinstance(raw_scans, list))
    scans = []
    for row in raw_scans:
        _v4_check(isinstance(row, dict) and set(row.keys()) == {
            "deployment_id", "day", "seq", "packages"})
        _v4_check(row["deployment_id"] in deployments)
        _v4_check(is_int(row["day"]) and row["day"] >= 0)
        _v4_check(is_int(row["seq"]) and 1 <= row["seq"] <= seq_max)
        _v4_check(isinstance(row["packages"], list))
        packages = []
        seen_packages = set()
        for item in row["packages"]:
            _v4_check(isinstance(item, dict) and set(item.keys()) == {
                "ecosystem", "package", "version"})
            _v4_check(isinstance(item["ecosystem"], str) and
                      valid_ecosystem(item["ecosystem"]))
            _v4_check(isinstance(item["package"], str) and
                      valid_package(item["package"]))
            _v4_check(isinstance(item["version"], str) and
                      valid_version(item["version"], item["ecosystem"]))
            pair = (item["ecosystem"], item["package"])
            _v4_check(pair not in seen_packages)
            seen_packages.add(pair)
            packages.append(copy.deepcopy(item))
        scans.append({"deployment_id": row["deployment_id"],
                      "day": row["day"], "seq": row["seq"],
                      "packages": packages})

    raw_changes = state["changes"]
    _v4_check(isinstance(raw_changes, list))
    changes = []
    for row in raw_changes:
        _v4_check(isinstance(row, dict) and
                  set(row.keys()) <= {"deployment_id", "day", "seq",
                                      "criticality", "windows"} and
                  {"deployment_id", "day", "seq"} <= set(row.keys()))
        _v4_check(row["deployment_id"] in deployments)
        _v4_check(is_int(row["day"]) and row["day"] >= 0)
        _v4_check(is_int(row["seq"]) and 1 <= row["seq"] <= seq_max)
        if "criticality" in row:
            _v4_check(is_int(row["criticality"]) and
                      1 <= row["criticality"] <= 5)
        if "windows" in row:
            windows = row["windows"]
            _v4_check(isinstance(windows, list) and windows and
                      all(is_int(w) and 0 <= w <= 6 for w in windows) and
                      len(set(windows)) == len(windows))
        changes.append(copy.deepcopy(row))

    raw_tokens = state["token_events"]
    _v4_check(isinstance(raw_tokens, list))
    token_events = []
    for row in raw_tokens:
        _v4_check(isinstance(row, dict) and
                  set(row.keys()) in ({"day", "token", "role"},
                                      {"day", "token", "team_id"}))
        _v4_check(is_int(row["day"]) and row["day"] >= 0)
        _v4_check(isinstance(row["token"], str) and row["token"])
        if "role" in row:
            _v4_check(row["role"] in ("feed", "scanner"))
        else:
            _v4_check(isinstance(row["team_id"], str) and
                      valid_id(row["team_id"]) and
                      row["team_id"] in team_tokens)
        token_events.append(copy.deepcopy(row))

    raw_freezes = state["freezes"]
    _v4_check(isinstance(raw_freezes, list))
    freezes = []
    for row in raw_freezes:
        _v4_check(isinstance(row, dict) and set(row.keys()) == {
            "deployment_id", "from", "until", "day", "seq"})
        _v4_check(row["deployment_id"] in deployments)
        _v4_check(is_int(row["day"]) and row["day"] >= 0)
        _v4_check(is_int(row["from"]) and row["from"] >= row["day"])
        _v4_check(is_int(row["until"]) and row["until"] >= row["from"])
        _v4_check(is_int(row["seq"]) and 1 <= row["seq"] <= seq_max)
        freezes.append(copy.deepcopy(row))

    raw_acceptances = state["acceptances"]
    _v4_check(isinstance(raw_acceptances, list))
    acceptances = []
    for row in raw_acceptances:
        _v4_check(isinstance(row, dict) and set(row.keys()) == {
            "deployment_id", "advisory_id", "from", "until", "seq"})
        _v4_check(row["deployment_id"] in deployments)
        _v4_check(row["advisory_id"] in advisories)
        _v4_check(is_int(row["from"]) and row["from"] >= 0)
        _v4_check(is_int(row["until"]) and row["until"] >= row["from"])
        _v4_check(is_int(row["seq"]) and 1 <= row["seq"] <= seq_max)
        acceptances.append(copy.deepcopy(row))

    raw_plans = state["plans"]
    _v4_check(isinstance(raw_plans, list))
    plans = []
    plan_days = set()
    for plan in raw_plans:
        _v4_check(isinstance(plan, dict) and set(plan.keys()) == {
            "day", "slots", "upgrades"})
        _v4_check(is_int(plan["day"]) and plan["day"] >= 0)
        _v4_check(plan["day"] not in plan_days)
        plan_days.add(plan["day"])
        _v4_check(is_int(plan["slots"]) and 0 <= plan["slots"] <= 1000)
        _v4_check(isinstance(plan["upgrades"], list))
        upgrades = []
        for item in plan["upgrades"]:
            _v4_check(isinstance(item, dict) and set(item.keys()) == {
                "deployment_id", "ecosystem", "package", "version"})
            _v4_check(isinstance(item["deployment_id"], str) and
                      item["deployment_id"] in deployments)
            eco = item["ecosystem"]
            pkg = item["package"]
            _v4_check(isinstance(eco, str) and valid_ecosystem(eco))
            _v4_check(isinstance(pkg, str) and valid_package(pkg))
            _v4_check(isinstance(item["version"], str) and
                      valid_version(item["version"], eco))
            upgrades.append(copy.deepcopy(item))
        plans.append({"day": plan["day"], "slots": plan["slots"],
                      "upgrades": upgrades})

    idempotency = {}
    raw_idem = state["idempotency"]
    _v4_check(isinstance(raw_idem, dict))
    for caller, entries in raw_idem.items():
        _v4_check(isinstance(caller, str) and isinstance(entries, dict))
        clean_entries = {}
        for key, entry in entries.items():
            _v4_check(isinstance(key, str) and isinstance(entry, dict) and
                      set(entry.keys()) == {"path", "fingerprint", "status",
                                            "body"})
            _v4_check(isinstance(entry["path"], str) and
                      isinstance(entry["fingerprint"], str) and
                      is_int(entry["status"]) and
                      (entry["body"] is None or
                       isinstance(entry["body"], dict)))
            clean_entries[key] = copy.deepcopy(entry)
        idempotency[caller] = clean_entries

    raw_history = state["request_history"]
    _v4_check(isinstance(raw_history, list))
    history = []
    for item in raw_history:
        _v4_check(isinstance(item, list) and len(item) == 2 and
                  is_int(item[0]) and 1 <= item[0] <= seq_max and
                  is_int(item[1]) and item[1] >= 0)
        history.append([item[0], item[1]])

    # ---- cross-record invariants ----------------------------------------

    for change in changes:
        _v4_check("criticality" in change or "windows" in change)
        _v4_check(change["day"] >= floor)
    for rows_name, rows in (("changes", changes), ("scans", scans),
                            ("freezes", freezes),
                            ("acceptances", acceptances),
                            ("exploited_events", exploited_events)):
        previous_row_seq = 0
        for row in rows:
            _v4_check(row["seq"] > previous_row_seq)
            previous_row_seq = row["seq"]

    previous_day = -1
    for row in releases:
        _v4_check(row["day"] >= previous_day)
        previous_day = row["day"]
    previous_day = -1
    for row in yanks:
        _v4_check(row["day"] >= previous_day)
        previous_day = row["day"]

    for row in scans:
        for item in row["packages"]:
            key = parse_version(item["version"], item["ecosystem"])
            _v4_check((item["ecosystem"], item["package"], key) in
                      release_index)
    for dep in deployments.values():
        for item in dep["packages"]:
            key = parse_version(item["version"], item["ecosystem"])
            _v4_check((item["ecosystem"], item["package"], key) in
                      release_index)

    scans_by_dep = {}
    for row in scans:
        scans_by_dep.setdefault(row["deployment_id"], []).append(row)
    scan_keys_by_pair = {}
    for row in scans:
        for item in row["packages"]:
            key = parse_version(item["version"], item["ecosystem"])
            scan_keys_by_pair.setdefault(
                (row["deployment_id"], item["ecosystem"], item["package"]),
                []).append(key)
    for dep_id, dep in deployments.items():
        dep_scans = scans_by_dep.get(dep_id, [])
        if not dep_scans:
            _v4_check(not dep["packages"] and
                      dep["last_scan_day"] is None)
        else:
            latest = max(dep_scans, key=lambda row: (row["day"], row["seq"]))
            latest_map = {
                (item["ecosystem"], item["package"]): item["version"]
                for item in latest["packages"]}
            dep_map = {
                (item["ecosystem"], item["package"]): item["version"]
                for item in dep["packages"]}
            _v4_check(dep_map == latest_map)
            _v4_check(dep["last_scan_day"] ==
                      max(row["day"] for row in dep_scans))

    crit = {dep_id: row["criticality"] for dep_id, row in initial.items()}
    wins = {dep_id: list(row["windows"]) for dep_id, row in initial.items()}
    for change in changes:
        dep_id = change["deployment_id"]
        if "criticality" in change:
            crit[dep_id] = change["criticality"]
        if "windows" in change:
            wins[dep_id] = list(change["windows"])
    for dep_id, dep in deployments.items():
        _v4_check(dep["criticality"] == crit[dep_id])
        _v4_check(dep["windows"] == wins[dep_id])

    for row in exploited_events:
        advisory = advisories[row["advisory_id"]]
        _v4_check(row["day"] >= advisory["published_day"])

    for row in acceptances:
        advisory = advisories[row["advisory_id"]]
        _v4_check(row["seq"] > advisory["published_seq"])
        _v4_check(row["from"] >= advisory["published_day"])
        if advisory["withdrawn_day"] is not None:
            _v4_check(row["seq"] < advisory["withdrawn_seq"])

    yank_days = {}
    for row in yanks:
        key = (row["ecosystem"], row["package"],
               parse_version(row["version"], row["ecosystem"]))
        yank_days[key] = row["day"]
    for index, plan in enumerate(plans):
        if index:
            _v4_check(plan["day"] > plans[index - 1]["day"])
        seen_upgrade_pairs = set()
        used_slots = set()
        slot_count = 0
        for item in plan["upgrades"]:
            dep_id = item["deployment_id"]
            eco = item["ecosystem"]
            pkg = item["package"]
            version = item["version"]
            target_key = parse_version(version, eco)
            release = release_index.get((eco, pkg, target_key))
            _v4_check(release is not None and
                      release["version"] == version)
            _v4_check(release["day"] <= plan["day"])
            pair = (dep_id, eco, pkg)
            _v4_check(pair not in seen_upgrade_pairs)
            seen_upgrade_pairs.add(pair)
            _v4_check(any(key < target_key for key in
                          scan_keys_by_pair.get(pair, ())))
            if (eco, pkg, target_key) in yank_days:
                _v4_check(yank_days[(eco, pkg, target_key)] >=
                          plan["day"])
            if eco == "plain":
                cost = 1
            else:
                slot = (eco, pkg, target_key)
                cost = 0 if slot in used_slots else 1
                used_slots.add(slot)
            slot_count += cost
            _v4_check(slot_count <= plan["slots"])

    event_tokens = []
    last_token = {}
    previous_event_day = -1
    for event in token_events:
        _v4_check(event["day"] >= previous_event_day)
        previous_event_day = event["day"]
        token = event["token"]
        _v4_check(token in all_token_set)
        event_tokens.append(token)
        if "role" in event:
            last_token[("role", event["role"])] = token
        else:
            last_token[("team", event["team_id"])] = token
    _v4_check(len(set(event_tokens)) == len(event_tokens))
    _v4_check(len(all_tokens) ==
              len(team_tokens) + len(role_tokens) + len(token_events))
    for role, token in role_tokens.items():
        if ("role", role) in last_token:
            _v4_check(token == last_token[("role", role)])
    for team_id, token in team_tokens.items():
        if ("team", team_id) in last_token:
            _v4_check(token == last_token[("team", team_id)])

    allowed_callers = {"role:feed", "role:scanner", "role:ops"}
    allowed_callers.update("team:" + team_id for team_id in team_tokens)
    for caller, entries in idempotency.items():
        _v4_check(caller in allowed_callers)
        for key, entry in entries.items():
            _v4_check(1 <= len(key) <= 200)
            _v4_check(entry["path"].startswith("/"))
            _v4_check(entry["fingerprint"] != "")
            _v4_check(entry["status"] in (200, 201, 404, 409, 422))
            _v4_check(isinstance(entry["body"], dict))

    seq_map = {}

    def claim(seq, label, day):
        existing = seq_map.get(seq)
        if existing is not None:
            _v4_check(existing[0] == label and existing[1] == day)
        else:
            seq_map[seq] = (label, day)

    for advisory_id, advisory in advisories.items():
        claim(advisory["published_seq"],
              ("advisory", advisory_id, "publish"),
              advisory["published_day"])
        for rev_index, revision in enumerate(advisory["revisions"]):
            if rev_index == 0:
                continue
            claim(revision["seq"],
                  ("advisory", advisory_id, "revision", rev_index),
                  revision["day"])
        if advisory["withdrawn_day"] is not None:
            claim(advisory["withdrawn_seq"],
                  ("advisory", advisory_id, "withdrawal"),
                  advisory["withdrawn_day"])
        if advisory["exploited_day"] is not None:
            event = exploited_by_advisory[advisory_id]
            claim(event["seq"],
                  ("advisory", advisory_id, "exploited"),
                  event["day"])
    for index, row in enumerate(scans):
        claim(row["seq"], ("scan", index), row["day"])
    for index, row in enumerate(changes):
        claim(row["seq"], ("change", index), row["day"])
    for index, row in enumerate(freezes):
        claim(row["seq"], ("freeze", index), row["day"])
    for index, row in enumerate(acceptances):
        claim(row["seq"], ("acceptance", index), row["from"])

    previous_seq = 0
    history_seqs = set()
    unmatched_history_days = []
    for seq, day in history:
        _v4_check(seq > previous_seq)
        previous_seq = seq
        history_seqs.add(seq)
        if seq in seq_map:
            _v4_check(day == seq_map[seq][1])
        else:
            unmatched_history_days.append(day)
    for index in range(1, len(unmatched_history_days)):
        _v4_check(unmatched_history_days[index] >=
                  unmatched_history_days[index - 1])
    row_day_counts = {}
    for rows in (releases, yanks, token_events, plans):
        for row in rows:
            day = row["day"]
            row_day_counts[day] = row_day_counts.get(day, 0) + 1
    unmatched_day_counts = {}
    for day in unmatched_history_days:
        unmatched_day_counts[day] = unmatched_day_counts.get(day, 0) + 1
    for day, count in unmatched_day_counts.items():
        _v4_check(day >= floor)
        if day > floor:
            _v4_check(count == row_day_counts.get(day, 0))
    for day, count in row_day_counts.items():
        if day > floor:
            _v4_check(unmatched_day_counts.get(day, 0) == count)
    _v4_check(unmatched_day_counts.get(floor, 0) <=
              row_day_counts.get(floor, 0))
    all_seqs = set(seq_map) | history_seqs
    _v4_check(len(all_seqs) == seq_max)

    all_days = []
    for row in releases:
        all_days.append(row["day"])
    for row in yanks:
        all_days.append(row["day"])
    for advisory in advisories.values():
        all_days.append(advisory["published_day"])
        for revision in advisory["revisions"]:
            all_days.append(revision["day"])
        if advisory["amended_day"] is not None:
            all_days.append(advisory["amended_day"])
        if advisory["withdrawn_day"] is not None:
            all_days.append(advisory["withdrawn_day"])
        if advisory["exploited_day"] is not None:
            all_days.append(advisory["exploited_day"])
    for row in exploited_events:
        all_days.append(row["day"])
        all_days.append(row["exploited_day"])
    for row in scans:
        all_days.append(row["day"])
    for row in changes:
        all_days.append(row["day"])
    for row in token_events:
        all_days.append(row["day"])
    for row in freezes:
        all_days.append(row["day"])
    for row in acceptances:
        all_days.append(row["from"])
    for row in plans:
        all_days.append(row["day"])
    for _seq, day in history:
        all_days.append(day)
    max_day = max(all_days, default=0)
    _v4_check(max_day <= highest)
    if highest > floor:
        _v4_check(max_day == highest)

    return {
        "highest_day": highest, "history_floor": floor, "seq": seq_max,
        "team_tokens": dict(team_tokens), "role_tokens": dict(role_tokens),
        "all_tokens": list(all_tokens), "initial_deployments": initial,
        "deployments": deployments, "releases": releases, "yanks": yanks,
        "advisories": advisories, "scans": scans, "changes": changes,
        "token_events": token_events, "freezes": freezes,
        "acceptances": acceptances, "plans": plans,
        "idempotency": idempotency, "request_history": history,
        "exploited_events": exploited_events,
    }
