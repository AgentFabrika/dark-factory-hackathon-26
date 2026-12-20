"""Durable state for the Stage 1 Exposure service."""
from __future__ import annotations

import copy
import hashlib
import json
import os
import threading

from .validation import ValidationFailed, is_int
from .versions import fix_by_days, in_ranges, parse_version, valid_id, valid_package, valid_version

EXPORT_FORMAT = "nxcore-exposure-state"
EXPORT_VERSION = 1

STATE_FIELDS = {
    "highest_day", "team_tokens", "role_tokens", "all_tokens", "deployments",
    "releases", "advisories", "scans", "changes", "token_events", "exposures",
    "plans", "idempotency",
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
        self.team_tokens = {}
        self.role_tokens = {}
        self.all_tokens = set()
        self.active_tokens = {}
        self.deployments = {}
        self.releases = {}
        self.release_log = []
        self.advisories = {}
        self.advisories_by_package = {}
        self.scans = []
        self.changes = []
        self.token_events = []
        self.exposure_records = []
        self.open_exposures = {}
        self.plans = {}
        self.idempotency = {}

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
            parsed = parse_export_state(record["document"]["state"])
            self._set_parsed(parsed)
        elif op == "release":
            self.apply_release(record["package"], record["version"], record["day"])
            self._put_record_idem(record)
        elif op == "advisory":
            self.apply_advisory(record["advisory"], record["day"])
            self._put_record_idem(record)
        elif op == "exploited":
            self.apply_exploited(record["advisory_id"], record["day"])
            self._put_record_idem(record)
        elif op == "scan":
            self.apply_scan(record["deployment_id"], record["day"], record["packages"])
            self._put_record_idem(record)
        elif op == "change":
            self.apply_change(record["deployment_id"], record["day"],
                              record.get("criticality"), record.get("windows"))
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
        self._reindex_tokens()
        self.highest_day = 0

    def _export_state(self):
        state = {
            "highest_day": self.highest_day,
            "team_tokens": dict(self.team_tokens),
            "role_tokens": {role: token
                            for role, token in self.role_tokens.items()
                            if role in ("feed", "scanner", "ops")},
            "all_tokens": sorted(self.all_tokens),
            "deployments": {
                dep_id: {
                    "team_id": dep["team_id"],
                    "criticality": dep["criticality"],
                    "windows": list(dep["windows"]),
                    "packages": dict(dep["packages"]),
                    "last_scan_day": dep["last_scan_day"],
                }
                for dep_id, dep in self.deployments.items()
            },
            "releases": [dict(row) for row in self.release_log],
            "advisories": {aid: copy.deepcopy(adv)
                           for aid, adv in self.advisories.items()},
            "scans": copy.deepcopy(self.scans),
            "changes": copy.deepcopy(self.changes),
            "token_events": copy.deepcopy(self.token_events),
            "exposures": [dict(row) for row in self.exposure_records],
            "plans": [copy.deepcopy(self.plans[day]) for day in sorted(self.plans)],
            "idempotency": {
                caller: {key: copy.deepcopy(entry)
                         for key, entry in entries.items()}
                for caller, entries in self.idempotency.items()
            },
        }
        return state

    def export_document(self):
        state = self._export_state()
        checksum = hashlib.sha256(_canonical(state).encode("utf-8")).hexdigest()
        return {"format": EXPORT_FORMAT, "version": EXPORT_VERSION,
                "checksum": checksum, "state": state}

    def prepare_import(self, document):
        if not isinstance(document, dict) or set(document.keys()) != {
                "format", "version", "checksum", "state"}:
            raise ValidationFailed("not an export document")
        if document["format"] != EXPORT_FORMAT or \
                document["version"] != EXPORT_VERSION or \
                not isinstance(document["checksum"], str):
            raise ValidationFailed("not an export document")
        state = document["state"]
        if not isinstance(state, dict):
            raise ValidationFailed("invalid state")
        checksum = hashlib.sha256(_canonical(state).encode("utf-8")).hexdigest()
        if checksum != document["checksum"]:
            raise ValidationFailed("checksum mismatch")
        try:
            return parse_export_state(state)
        except ValidationFailed:
            raise
        except Exception as exc:
            raise ValidationFailed("invalid state") from exc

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

    def _open_exposure(self, deployment_id, advisory_id, package, version, day):
        key = (deployment_id, advisory_id)
        if key in self.open_exposures:
            return
        advisory = self.advisories[advisory_id]
        record = {
            "deployment_id": deployment_id,
            "advisory_id": advisory_id,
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
        holding = set()
        for package, version in running.items():
            for advisory_id in self.advisories_by_package.get(package, ()):
                advisory = self.advisories[advisory_id]
                if in_ranges(version, advisory["ranges"]):
                    holding.add(advisory_id)
        for dep_id, advisory_id in sorted(self.open_exposures):
            if dep_id != deployment_id:
                continue
            if advisory_id not in holding:
                record = self.open_exposures.pop((dep_id, advisory_id))
                record["closed_day"] = day
        for advisory_id in sorted(holding):
            key = (deployment_id, advisory_id)
            advisory = self.advisories[advisory_id]
            package = advisory["package"]
            record = self.open_exposures.get(key)
            if record is not None:
                record["version"] = running[package]
            else:
                self._open_exposure(deployment_id, advisory_id, package,
                                    running[package], day)

    # ---- mutations ------------------------------------------------------

    def apply_release(self, package, version, day):
        self.releases.setdefault(package, {})[version] = day
        self.release_log.append({"package": package, "version": version, "day": day})
        self.highest_day = max(self.highest_day, day)

    def apply_advisory(self, advisory, day):
        advisory_id = advisory["advisory_id"]
        self.advisories[advisory_id] = advisory
        self.advisories_by_package.setdefault(advisory["package"], []).append(
            advisory_id)
        self.highest_day = max(self.highest_day, day)
        package = advisory["package"]
        for deployment_id in sorted(self.deployments):
            packages = self.deployments[deployment_id]["packages"]
            if package in packages and in_ranges(packages[package],
                                                 advisory["ranges"]):
                self._open_exposure(deployment_id, advisory_id, package,
                                    packages[package], day)

    def apply_exploited(self, advisory_id, day):
        self.advisories[advisory_id]["exploited_day"] = day
        self.highest_day = max(self.highest_day, day)

    def apply_scan(self, deployment_id, day, packages):
        deployment = self.deployments[deployment_id]
        new_packages = {row["package"]: row["version"] for row in packages}
        deployment["packages"] = new_packages
        deployment["last_scan_day"] = day
        self.scans.append({
            "deployment_id": deployment_id,
            "day": day,
            "packages": [{"package": package,
                          "version": new_packages[package]}
                         for package in sorted(new_packages)],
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
            "packages": [{"package": package,
                          "version": deployment["packages"][package]}
                         for package in sorted(deployment["packages"])],
            "last_scan_day": deployment["last_scan_day"],
        }

    def advisory_view(self, advisory_id):
        advisory = self.advisories[advisory_id]
        return {
            "advisory_id": advisory_id,
            "package": advisory["package"],
            "ranges": copy.deepcopy(advisory["ranges"]),
            "severity": advisory["severity"],
            "likelihood": advisory["likelihood"],
            "published_day": advisory["published_day"],
            "exploited_day": advisory["exploited_day"],
        }

    def open_exposure_rows(self):
        rows = []
        for record in sorted(self.open_exposures.values(),
                             key=lambda r: (r["deployment_id"],
                                            r["advisory_id"])):
            advisory = self.advisories[record["advisory_id"]]
            rows.append({
                "deployment_id": record["deployment_id"],
                "advisory_id": record["advisory_id"],
                "package": record["package"],
                "version": record["version"],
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

    # ---- planning -------------------------------------------------------

    def plan_snapshot(self, day, slots):
        deployments = {}
        running = {}
        for deployment_id, deployment in self.deployments.items():
            deployments[deployment_id] = {
                "team_id": deployment["team_id"],
                "criticality": deployment["criticality"],
                "windows": list(deployment["windows"]),
            }
            if deployment["last_scan_day"] is not None:
                running[deployment_id] = dict(deployment["packages"])
        releases = {package: sorted(versions.keys(), key=parse_version)
                    for package, versions in self.releases.items()}
        advisories = {}
        for advisory_id, advisory in self.advisories.items():
            advisories[advisory_id] = {
                "package": advisory["package"],
                "ranges": copy.deepcopy(advisory["ranges"]),
                "severity": advisory["severity"],
                "likelihood": advisory["likelihood"],
                "published_day": advisory["published_day"],
                "exploited_day": advisory["exploited_day"],
            }
        exposures = [{
            "deployment_id": record["deployment_id"],
            "advisory_id": record["advisory_id"],
            "package": record["package"],
            "version": record["version"],
            "opened_day": record["opened_day"],
            "fix_by": record["fix_by"],
        } for record in sorted(self.open_exposures.values(),
                               key=lambda r: (r["deployment_id"],
                                              r["advisory_id"]))]
        return {"day": day, "slots": slots, "deployments": deployments,
                "running": running, "releases": releases,
                "advisories": advisories, "exposures": exposures}


def validate_plan(snapshot, candidate):
    day = snapshot["day"]
    slots = snapshot["slots"]
    if not isinstance(candidate, list):
        raise ValueError("plan must be a list")
    deployments = snapshot["deployments"]
    running = snapshot["running"]
    releases = snapshot["releases"]
    advisories = snapshot["advisories"]
    expected = {"deployment_id", "package", "version"}
    upgrades = []
    done = set()
    if len(candidate) > slots:
        raise ValueError("too many upgrades")
    for item in candidate:
        if not isinstance(item, dict) or set(item.keys()) != expected:
            raise ValueError("bad upgrade")
        if not all(isinstance(item[key], str) for key in expected):
            raise ValueError("bad upgrade")
        deployment_id = item["deployment_id"]
        package = item["package"]
        target = item["version"]
        deployment = deployments.get(deployment_id)
        if deployment is None or day % 7 not in deployment["windows"]:
            raise ValueError("deployment not windowed")
        packages = running.get(deployment_id)
        if packages is None or package not in packages:
            raise ValueError("package not running")
        current = packages[package]
        target_at = parse_version(target)
        if target_at <= parse_version(current):
            raise ValueError("target not newer")
        if target not in releases.get(package, ()):
            raise ValueError("target not released")
        pair = (deployment_id, package)
        if pair in done:
            raise ValueError("duplicate pair")
        done.add(pair)
        upgrades.append({"deployment_id": deployment_id, "package": package,
                         "version": target})
    if len(upgrades) < slots:
        for exposure in snapshot["exposures"]:
            deployment_id = exposure["deployment_id"]
            package = exposure["package"]
            advisory_id = exposure["advisory_id"]
            if (deployment_id, package) in done:
                continue
            deployment = deployments.get(deployment_id)
            if deployment is None or day % 7 not in deployment["windows"]:
                continue
            packages = running.get(deployment_id)
            if not packages or package not in packages:
                continue
            current_at = parse_version(packages[package])
            advisory = advisories.get(advisory_id)
            if advisory is None:
                continue
            for version in releases.get(package, ()):
                if parse_version(version) > current_at and \
                        not in_ranges(version, advisory["ranges"]):
                    raise ValueError("rule 4 violated")
    return upgrades


def choose_plan(snapshot):
    try:
        from . import planner as candidate
        result = candidate.plan(snapshot)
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


def _valid_version_text(value):
    return isinstance(value, str) and valid_version(value)


def parse_export_state(state):
    _check(isinstance(state, dict) and set(state.keys()) == STATE_FIELDS)

    def valid_str_map(value):
        return isinstance(value, dict) and all(
            isinstance(k, str) and isinstance(v, str) for k, v in value.items())

    def valid_id_map(value):
        return isinstance(value, dict) and all(
            isinstance(k, str) and valid_id(k) and isinstance(v, str)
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
           all(isinstance(t, str) for t in all_tokens))
    current_tokens = list(team_tokens.values()) + list(role_tokens.values())
    _check(len(set(current_tokens)) == len(current_tokens))
    _check(set(current_tokens) <= set(all_tokens))

    deployments = {}
    raw_deployments = state["deployments"]
    _check(isinstance(raw_deployments, dict))
    for deployment_id, row in raw_deployments.items():
        _check(isinstance(deployment_id, str) and valid_id(deployment_id))
        _check(isinstance(row, dict) and set(row.keys()) == {
            "team_id", "criticality", "windows", "packages", "last_scan_day"})
        _check(isinstance(row["team_id"], str) and row["team_id"] in team_tokens)
        _check(is_int(row["criticality"]) and 1 <= row["criticality"] <= 5)
        _check(isinstance(row["windows"], list) and row["windows"] and
               all(is_int(w) and 0 <= w <= 6 for w in row["windows"]) and
               len(set(row["windows"])) == len(row["windows"]))
        _check(isinstance(row["packages"], dict) and all(
            isinstance(k, str) and valid_package(k) and isinstance(v, str) and
            valid_version(v) for k, v in row["packages"].items()))
        _check(row["last_scan_day"] is None or
               (is_int(row["last_scan_day"]) and row["last_scan_day"] >= 0))
        deployments[deployment_id] = {
            "team_id": row["team_id"],
            "criticality": row["criticality"],
            "windows": list(row["windows"]),
            "packages": dict(row["packages"]),
            "last_scan_day": row["last_scan_day"],
        }

    releases = {}
    release_log = []
    _check(isinstance(state["releases"], list))
    for row in state["releases"]:
        _check(isinstance(row, dict) and set(row.keys()) == {
            "package", "version", "day"})
        _check(isinstance(row["package"], str) and valid_package(row["package"]))
        _check(_valid_version_text(row["version"]))
        _check(is_int(row["day"]) and row["day"] >= 0)
        releases.setdefault(row["package"], {})[row["version"]] = row["day"]
        release_log.append({"package": row["package"],
                            "version": row["version"], "day": row["day"]})

    advisories = {}
    advisories_by_package = {}
    _check(isinstance(state["advisories"], dict))
    for advisory_id, row in state["advisories"].items():
        _check(isinstance(advisory_id, str) and valid_id(advisory_id))
        _check(isinstance(row, dict) and set(row.keys()) == {
            "advisory_id", "package", "ranges", "severity", "likelihood",
            "published_day", "exploited_day"})
        _check(row["advisory_id"] == advisory_id)
        _check(isinstance(row["package"], str) and valid_package(row["package"]))
        ranges = row["ranges"]
        _check(isinstance(ranges, list) and 1 <= len(ranges) <= 10)
        clean_ranges = []
        for one in ranges:
            _check(isinstance(one, dict) and
                   set(one.keys()) == {"introduced", "fixed"})
            _check(one["introduced"] is None or
                   _valid_version_text(one["introduced"]))
            _check(one["fixed"] is None or _valid_version_text(one["fixed"]))
            if one["introduced"] is not None and one["fixed"] is not None:
                _check(parse_version(one["introduced"]) <
                       parse_version(one["fixed"]))
            clean_ranges.append({"introduced": one["introduced"],
                                 "fixed": one["fixed"]})
        _check(is_int(row["severity"]) and 0 <= row["severity"] <= 100)
        _check(is_int(row["likelihood"]) and 0 <= row["likelihood"] <= 1000)
        _check(is_int(row["published_day"]) and row["published_day"] >= 0)
        _check(row["exploited_day"] is None or
               (is_int(row["exploited_day"]) and row["exploited_day"] >= 0))
        advisories[advisory_id] = {
            "advisory_id": advisory_id,
            "package": row["package"],
            "ranges": clean_ranges,
            "severity": row["severity"],
            "likelihood": row["likelihood"],
            "published_day": row["published_day"],
            "exploited_day": row["exploited_day"],
        }
        advisories_by_package.setdefault(row["package"], []).append(advisory_id)

    scans = []
    _check(isinstance(state["scans"], list))
    for row in state["scans"]:
        _check(isinstance(row, dict) and set(row.keys()) == {
            "deployment_id", "day", "packages"})
        _check(row["deployment_id"] in deployments)
        _check(is_int(row["day"]) and row["day"] >= 0)
        _check(isinstance(row["packages"], list))
        clean = []
        for item in row["packages"]:
            _check(isinstance(item, dict) and set(item.keys()) == {
                "package", "version"})
            _check(isinstance(item["package"], str) and
                   valid_package(item["package"]))
            _check(_valid_version_text(item["version"]))
            clean.append({"package": item["package"],
                          "version": item["version"]})
        scans.append({"deployment_id": row["deployment_id"], "day": row["day"],
                      "packages": clean})

    changes = []
    _check(isinstance(state["changes"], list))
    for row in state["changes"]:
        _check(isinstance(row, dict) and
               set(row.keys()) <= {"deployment_id", "day", "criticality", "windows"} and
               {"deployment_id", "day"} <= set(row.keys()))
        _check(row["deployment_id"] in deployments)
        _check(is_int(row["day"]) and row["day"] >= 0)
        clean = {"deployment_id": row["deployment_id"], "day": row["day"]}
        if "criticality" in row:
            _check(is_int(row["criticality"]) and 1 <= row["criticality"] <= 5)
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
               set(row.keys()) == {"day", "token"} | (set(row.keys()) & {"role", "team_id"}) and
               (("role" in row) != ("team_id" in row)))
        _check(is_int(row["day"]) and row["day"] >= 0)
        _check(isinstance(row["token"], str) and row["token"])
        if "role" in row:
            _check(row["role"] in ("feed", "scanner"))
        else:
            _check(row["team_id"] in team_tokens)
        token_events.append(copy.deepcopy(row))

    exposure_records = []
    open_exposures = {}
    _check(isinstance(state["exposures"], list))
    for row in state["exposures"]:
        _check(isinstance(row, dict) and set(row.keys()) == {
            "deployment_id", "advisory_id", "package", "version",
            "opened_day", "fix_by", "closed_day"})
        _check(row["deployment_id"] in deployments)
        _check(row["advisory_id"] in advisories)
        _check(isinstance(row["package"], str) and
               valid_package(row["package"]))
        _check(_valid_version_text(row["version"]))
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
        _check(isinstance(plan["upgrades"], list))
        upgrades = []
        for item in plan["upgrades"]:
            _check(isinstance(item, dict) and set(item.keys()) == {
                "deployment_id", "package", "version"})
            _check(isinstance(item["deployment_id"], str) and
                   isinstance(item["package"], str) and
                   isinstance(item["version"], str))
            upgrades.append({"deployment_id": item["deployment_id"],
                             "package": item["package"],
                             "version": item["version"]})
        plans[plan["day"]] = {"day": plan["day"], "slots": plan["slots"],
                              "upgrades": upgrades}

    idempotency = {}
    _check(isinstance(state["idempotency"], dict))
    for caller, entries in state["idempotency"].items():
        _check(isinstance(caller, str) and isinstance(entries, dict))
        clean_entries = {}
        for key, entry in entries.items():
            _check(isinstance(key, str) and isinstance(entry, dict) and
                   set(entry.keys()) == {"path", "fingerprint", "status", "body"})
            _check(isinstance(entry["path"], str) and
                   isinstance(entry["fingerprint"], str) and
                   is_int(entry["status"]))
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
        "advisories": advisories,
        "advisories_by_package": advisories_by_package,
        "scans": scans,
        "changes": changes,
        "token_events": token_events,
        "exposure_records": exposure_records,
        "open_exposures": open_exposures,
        "plans": plans,
        "idempotency": idempotency,
    }
