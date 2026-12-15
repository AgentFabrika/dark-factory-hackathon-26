"""The Exposure Stage 1 service: HTTP semantics, durable events and state reconstruction."""
from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import threading
import urllib.parse

from . import rules

FORMAT = "exposure-stage-1-export"
FORMAT_VERSION = 1


class ApiError(Exception):
    """An error that is serialized as the spec's error object."""

    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status, self.code, self.message = status, code, message


def error_body(code: str, message: str) -> dict:
    return {"error": {"code": code, "message": message}}


def invalid() -> None:
    raise ApiError(422, "validation_failed", "invalid request")


def canonical(value) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _bad_constant(_value):
    raise ValueError("not JSON")


def parse_json(body: bytes):
    try:
        return json.loads(body.decode("utf-8"), parse_constant=_bad_constant)
    except Exception as error:  # malformed bytes, UTF-8 or JSON
        raise ApiError(422, "validation_failed", "malformed JSON body") from error


def _is_int(value) -> bool:
    return type(value) is int


def _day(value) -> int:
    if not _is_int(value) or value < 0:
        invalid()
    return value


def _integer(value, low: int, high: int) -> int:
    if not _is_int(value) or not low <= value <= high:
        invalid()
    return value


def _text(value) -> str:
    if type(value) is not str or not value:
        invalid()
    return value


def _package(value) -> str:
    if type(value) is not str or rules.PACKAGE_RE.fullmatch(value) is None:
        invalid()
    return value


def _identifier(value) -> str:
    if type(value) is not str or rules.ID_RE.fullmatch(value) is None:
        invalid()
    return value


def _version(value) -> str:
    try:
        rules.version_key(value)
    except (TypeError, ValueError):
        invalid()
    return value


def _windows(value) -> list[int]:
    if type(value) is not list or not value:
        invalid()
    seen = set()
    for one in value:
        if not _is_int(one) or not 0 <= one <= 6 or one in seen:
            invalid()
        seen.add(one)
    return list(value)


def _ranges(value) -> list[dict]:
    if type(value) is not list or not 1 <= len(value) <= 10:
        invalid()
    result = []
    for one in value:
        if type(one) is not dict or set(one) != {"introduced", "fixed"}:
            invalid()
        introduced = None if one["introduced"] is None else _version(one["introduced"])
        fixed = None if one["fixed"] is None else _version(one["fixed"])
        if introduced is not None and fixed is not None and \
                not rules.version_key(introduced) < rules.version_key(fixed):
            invalid()
        result.append({"introduced": introduced, "fixed": fixed})
    return result


def _packages(value) -> list[dict]:
    if type(value) is not list:
        invalid()
    result, seen = [], set()
    for one in value:
        if type(one) is not dict or set(one) != {"package", "version"}:
            invalid()
        package = _package(one["package"])
        version = _version(one["version"])
        if package in seen:
            invalid()
        seen.add(package)
        result.append({"package": package, "version": version})
    result.sort(key=lambda row: row["package"])
    return result


def validate_reset(body) -> dict:
    if type(body) is not dict or set(body) != {
            "teams", "deployments", "feed_token", "scanner_token", "ops_token"}:
        invalid()
    if type(body["teams"]) is not list or type(body["deployments"]) is not list:
        invalid()
    teams, team_ids = [], set()
    for row in body["teams"]:
        if type(row) is not dict or set(row) != {"team_id", "token"}:
            invalid()
        team_id = _identifier(row["team_id"])
        token = _text(row["token"])
        if team_id in team_ids:
            invalid()
        team_ids.add(team_id)
        teams.append({"team_id": team_id, "token": token})
    deployments, deployment_ids = [], set()
    for row in body["deployments"]:
        if type(row) is not dict or \
                set(row) != {"deployment_id", "team_id", "criticality", "windows"}:
            invalid()
        deployment_id = _identifier(row["deployment_id"])
        team_id = _identifier(row["team_id"])
        if deployment_id in deployment_ids or team_id not in team_ids:
            invalid()
        deployment_ids.add(deployment_id)
        deployments.append({"deployment_id": deployment_id, "team_id": team_id,
                            "criticality": _integer(row["criticality"], 1, 5),
                            "windows": _windows(row["windows"])})
    feed_token = _text(body["feed_token"])
    scanner_token = _text(body["scanner_token"])
    ops_token = _text(body["ops_token"])
    all_tokens = [row["token"] for row in teams] + [feed_token, scanner_token, ops_token]
    if len(set(all_tokens)) != len(all_tokens):
        invalid()
    teams.sort(key=lambda row: row["team_id"])
    deployments.sort(key=lambda row: row["deployment_id"])
    return {"teams": teams, "deployments": deployments, "feed_token": feed_token,
            "scanner_token": scanner_token, "ops_token": ops_token}


def validate_release(body) -> dict:
    if type(body) is not dict or set(body) != {"package", "version", "day"}:
        invalid()
    return {"package": _package(body["package"]), "version": _version(body["version"]),
            "day": _day(body["day"])}


def validate_advisory(body) -> dict:
    if type(body) is not dict or \
            set(body) != {"advisory_id", "package", "ranges", "severity", "likelihood", "day"}:
        invalid()
    return {"advisory_id": _identifier(body["advisory_id"]),
            "package": _package(body["package"]),
            "ranges": _ranges(body["ranges"]),
            "severity": _integer(body["severity"], 0, 100),
            "likelihood": _integer(body["likelihood"], 0, 1000),
            "day": _day(body["day"])}


def validate_token(body) -> dict:
    if type(body) is not dict:
        invalid()
    if set(body) == {"role", "token", "day"}:
        role = body["role"]
        if role not in ("feed", "scanner"):
            invalid()
        return {"role": role, "token": _text(body["token"]), "day": _day(body["day"])}
    if set(body) == {"team_id", "token", "day"}:
        return {"team_id": _identifier(body["team_id"]),
                "token": _text(body["token"]), "day": _day(body["day"])}
    invalid()


def validate_exploited(body) -> dict:
    if type(body) is not dict or set(body) != {"day"}:
        invalid()
    return {"day": _day(body["day"])}


def validate_scan(body) -> dict:
    if type(body) is not dict or set(body) != {"day", "packages"}:
        invalid()
    return {"day": _day(body["day"]), "packages": _packages(body["packages"])}


def validate_change(body) -> dict:
    if type(body) is not dict or "day" not in body or \
            not set(body) <= {"day", "criticality", "windows"}:
        invalid()
    if "criticality" not in body and "windows" not in body:
        invalid()
    result = {"day": _day(body["day"])}
    if "criticality" in body:
        result["criticality"] = _integer(body["criticality"], 1, 5)
    if "windows" in body:
        result["windows"] = _windows(body["windows"])
    return result


def validate_plan_body(body) -> dict:
    if type(body) is not dict or set(body) != {"day", "slots"}:
        invalid()
    return {"day": _day(body["day"]), "slots": _integer(body["slots"], 0, 1000)}


def validate_upgrade(upgrade) -> dict:
    if type(upgrade) is not dict or \
            set(upgrade) != {"deployment_id", "package", "version"}:
        invalid()
    return {"deployment_id": _identifier(upgrade["deployment_id"]),
            "package": _package(upgrade["package"]), "version": _version(upgrade["version"])}


def validate_event(kind: str, data) -> dict:
    if kind == "reset":
        return validate_reset(data)
    if kind == "release":
        return validate_release(data)
    if kind == "advisory":
        return validate_advisory(data)
    if kind == "exploited":
        if type(data) is not dict or set(data) != {"advisory_id", "day"}:
            invalid()
        return {"advisory_id": _identifier(data["advisory_id"]), "day": _day(data["day"])}
    if kind == "scan":
        if type(data) is not dict or \
                set(data) != {"deployment_id", "day", "packages"}:
            invalid()
        return {"deployment_id": _identifier(data["deployment_id"]),
                "day": _day(data["day"]), "packages": _packages(data["packages"])}
    if kind == "change":
        if type(data) is not dict or "deployment_id" not in data or "day" not in data or \
                not set(data) <= {"deployment_id", "day", "criticality", "windows"}:
            invalid()
        if "criticality" not in data and "windows" not in data:
            invalid()
        result = {"deployment_id": _identifier(data["deployment_id"]),
                  "day": _day(data["day"])}
        if "criticality" in data:
            result["criticality"] = _integer(data["criticality"], 1, 5)
        if "windows" in data:
            result["windows"] = _windows(data["windows"])
        return result
    if kind == "token":
        if type(data) is not dict:
            invalid()
        if set(data) == {"role", "token", "day"}:
            if data["role"] not in ("feed", "scanner"):
                invalid()
            return {"role": data["role"], "token": _text(data["token"]),
                    "day": _day(data["day"])}
        if set(data) == {"team_id", "token", "day"}:
            return {"team_id": _identifier(data["team_id"]), "token": _text(data["token"]),
                    "day": _day(data["day"])}
        invalid()
    if kind == "plan":
        if type(data) is not dict or set(data) != {"day", "slots", "upgrades"}:
            invalid()
        if type(data["upgrades"]) is not list:
            invalid()
        return {"day": _day(data["day"]), "slots": _integer(data["slots"], 0, 1000),
                "upgrades": [validate_upgrade(one) for one in data["upgrades"]]}
    invalid()


class State:
    """The complete service state, rebuilt from the durable event log."""

    def __init__(self):
        self.team_tokens = {}
        self.role_tokens = {"feed": None, "scanner": None, "ops": None}
        self.active_tokens = {}
        self.used_tokens = set()
        self.deployments = {}
        self.releases = {}
        self.advisories = {}
        self.advisories_by_package = {}
        self.plans = {}
        self.exposures = {}
        self.highest_day = 0
        self.idempotency = {}

    def apply_event(self, kind: str, data: dict) -> None:
        getattr(self, "_apply_" + kind)(data)

    def _apply_reset(self, data: dict) -> None:
        self.__init__()
        for row in data["teams"]:
            self.team_tokens[row["team_id"]] = row["token"]
            self.used_tokens.add(row["token"])
            self.active_tokens[row["token"]] = ("team", row["team_id"])
        for role in ("feed", "scanner", "ops"):
            token = data[f"{role}_token"]
            self.role_tokens[role] = token
            self.used_tokens.add(token)
            self.active_tokens[token] = ("role", role)
        for row in data["deployments"]:
            self.deployments[row["deployment_id"]] = {
                "deployment_id": row["deployment_id"], "team_id": row["team_id"],
                "criticality": row["criticality"], "windows": list(row["windows"]),
                "packages": {}, "last_scan_day": None}
        self.highest_day = 0

    def _apply_release(self, data: dict) -> None:
        self.releases.setdefault(data["package"], {})[data["version"]] = data["day"]
        self.highest_day = max(self.highest_day, data["day"])

    def _apply_advisory(self, data: dict) -> None:
        advisory = {"advisory_id": data["advisory_id"], "package": data["package"],
                    "ranges": [dict(one) for one in data["ranges"]],
                    "severity": data["severity"], "likelihood": data["likelihood"],
                    "published_day": data["day"], "exploited_day": None}
        self.advisories[data["advisory_id"]] = advisory
        self.advisories_by_package.setdefault(data["package"], []).append(
            data["advisory_id"])
        self.highest_day = max(self.highest_day, data["day"])
        for deployment_id in sorted(self.deployments):
            deployment = self.deployments[deployment_id]
            version = deployment["packages"].get(data["package"])
            if version is not None and rules.in_ranges(version, advisory["ranges"]):
                self.exposures[(deployment_id, data["advisory_id"])] = {
                    "package": data["package"], "version": version,
                    "opened_day": data["day"],
                    "fix_by": rules.fix_by_day(data["day"], data["severity"])}

    def _apply_exploited(self, data: dict) -> None:
        self.advisories[data["advisory_id"]]["exploited_day"] = data["day"]
        self.highest_day = max(self.highest_day, data["day"])

    def _apply_scan(self, data: dict) -> None:
        deployment_id, day = data["deployment_id"], data["day"]
        deployment = self.deployments[deployment_id]
        deployment["packages"] = {row["package"]: row["version"] for row in data["packages"]}
        deployment["last_scan_day"] = day
        self.highest_day = max(self.highest_day, day)
        holding = {}
        for package, version in deployment["packages"].items():
            for advisory_id in self.advisories_by_package.get(package, ()):
                advisory = self.advisories[advisory_id]
                if rules.in_ranges(version, advisory["ranges"]):
                    holding[advisory_id] = (package, version)
        for pair in [pair for pair in self.exposures if pair[0] == deployment_id]:
            advisory_id = pair[1]
            if advisory_id in holding:
                self.exposures[pair]["version"] = holding[advisory_id][1]
            else:
                del self.exposures[pair]
        for advisory_id, (package, version) in holding.items():
            pair = (deployment_id, advisory_id)
            if pair not in self.exposures:
                severity = self.advisories[advisory_id]["severity"]
                self.exposures[pair] = {
                    "package": package, "version": version, "opened_day": day,
                    "fix_by": rules.fix_by_day(day, severity)}

    def _apply_change(self, data: dict) -> None:
        deployment = self.deployments[data["deployment_id"]]
        if "criticality" in data:
            deployment["criticality"] = data["criticality"]
        if "windows" in data:
            deployment["windows"] = list(data["windows"])
        self.highest_day = max(self.highest_day, data["day"])

    def _apply_token(self, data: dict) -> None:
        token = data["token"]
        if "role" in data:
            role = data["role"]
            old = self.role_tokens[role]
            self.role_tokens[role] = token
            self.active_tokens.pop(old, None)
            self.active_tokens[token] = ("role", role)
        else:
            team_id = data["team_id"]
            old = self.team_tokens[team_id]
            self.team_tokens[team_id] = token
            self.active_tokens.pop(old, None)
            self.active_tokens[token] = ("team", team_id)
        self.used_tokens.add(token)
        self.highest_day = max(self.highest_day, data["day"])

    def _apply_plan(self, data: dict) -> None:
        self.plans[data["day"]] = {
            "day": data["day"], "slots": data["slots"],
            "upgrades": [dict(one) for one in data["upgrades"]]}
        self.highest_day = max(self.highest_day, data["day"])

    def deployment_view(self, deployment_id: str, packages=None, last_scan_day=None) -> dict:
        deployment = self.deployments[deployment_id]
        if packages is None:
            packages = deployment["packages"]
        if last_scan_day is None:
            last_scan_day = deployment["last_scan_day"]
        return {"deployment_id": deployment_id, "team_id": deployment["team_id"],
                "criticality": deployment["criticality"],
                "windows": list(deployment["windows"]),
                "packages": [{"package": package, "version": version}
                             for package, version in sorted(packages.items())],
                "last_scan_day": last_scan_day}

    def advisory_view(self, advisory_id: str) -> dict:
        advisory = self.advisories[advisory_id]
        return {"advisory_id": advisory["advisory_id"], "package": advisory["package"],
                "ranges": [dict(one) for one in advisory["ranges"]],
                "severity": advisory["severity"], "likelihood": advisory["likelihood"],
                "published_day": advisory["published_day"],
                "exploited_day": advisory["exploited_day"]}

    def exposure_view(self, pair) -> dict:
        deployment_id, advisory_id = pair
        exposure = self.exposures[pair]
        advisory = self.advisories[advisory_id]
        return {"deployment_id": deployment_id, "advisory_id": advisory_id,
                "package": exposure["package"], "version": exposure["version"],
                "opened_day": exposure["opened_day"], "fix_by": exposure["fix_by"],
                "exploited": advisory["exploited_day"] is not None,
                "overdue": self.highest_day > exposure["fix_by"]}


class Store:
    """A small SQLite event log with durable commits."""

    def __init__(self, path: str):
        if path != ":memory:":
            parent = os.path.dirname(os.path.abspath(path))
            if parent:
                os.makedirs(parent, exist_ok=True)
        self.conn = sqlite3.connect(path, check_same_thread=False, isolation_level=None,
                                    timeout=10)
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.execute("PRAGMA synchronous=FULL")
        self.conn.execute("PRAGMA busy_timeout=10000")
        self.conn.execute("CREATE TABLE IF NOT EXISTS events ("
                          "id INTEGER PRIMARY KEY AUTOINCREMENT, "
                          "kind TEXT NOT NULL, data TEXT NOT NULL)")
        self.conn.execute("CREATE TABLE IF NOT EXISTS idempotency ("
                          "caller TEXT NOT NULL, key TEXT NOT NULL, path TEXT NOT NULL, "
                          "body TEXT NOT NULL, status INTEGER NOT NULL, "
                          "response TEXT NOT NULL, PRIMARY KEY (caller, key))")

    def load_events(self) -> list[tuple[str, dict]]:
        rows = self.conn.execute("SELECT kind, data FROM events ORDER BY id").fetchall()
        return [(kind, json.loads(data)) for kind, data in rows]

    def load_idempotency(self) -> list[dict]:
        rows = self.conn.execute(
            "SELECT caller, key, path, body, status, response FROM idempotency "
            "ORDER BY caller, key").fetchall()
        return [{"caller": caller, "key": key, "path": path, "body": body,
                 "status": status, "response": json.loads(response)}
                for caller, key, path, body, status, response in rows]

    def _begin(self) -> None:
        self.conn.execute("BEGIN IMMEDIATE")

    def _commit(self) -> None:
        self.conn.execute("COMMIT")

    def _rollback(self) -> None:
        try:
            self.conn.execute("ROLLBACK")
        except sqlite3.Error:
            pass

    def put_idempotency(self, row: dict) -> None:
        self._begin()
        try:
            self.conn.execute(
                "INSERT OR REPLACE INTO idempotency "
                "(caller, key, path, body, status, response) VALUES (?, ?, ?, ?, ?, ?)",
                (row["caller"], row["key"], row["path"], row["body"], row["status"],
                 canonical(row["response"])))
            self._commit()
        except Exception:
            self._rollback()
            raise

    def append_event(self, kind: str, data: dict) -> None:
        self._begin()
        try:
            self.conn.execute("INSERT INTO events (kind, data) VALUES (?, ?)",
                              (kind, canonical(data)))
            self._commit()
        except Exception:
            self._rollback()
            raise

    def append_event_and_idempotency(self, kind: str, data: dict, row: dict) -> None:
        self._begin()
        try:
            self.conn.execute("INSERT INTO events (kind, data) VALUES (?, ?)",
                              (kind, canonical(data)))
            self.conn.execute(
                "INSERT OR REPLACE INTO idempotency "
                "(caller, key, path, body, status, response) VALUES (?, ?, ?, ?, ?, ?)",
                (row["caller"], row["key"], row["path"], row["body"], row["status"],
                 canonical(row["response"])))
            self._commit()
        except Exception:
            self._rollback()
            raise

    def replace_all(self, events: list[tuple[str, dict]], rows: list[dict]) -> None:
        self._begin()
        try:
            self.conn.execute("DELETE FROM events")
            self.conn.execute("DELETE FROM idempotency")
            for kind, data in events:
                self.conn.execute("INSERT INTO events (kind, data) VALUES (?, ?)",
                                  (kind, canonical(data)))
            for row in rows:
                self.conn.execute(
                    "INSERT INTO idempotency "
                    "(caller, key, path, body, status, response) VALUES (?, ?, ?, ?, ?, ?)",
                    (row["caller"], row["key"], row["path"], row["body"], row["status"],
                     canonical(row["response"])))
            self._commit()
        except Exception:
            self._rollback()
            raise

    def close(self) -> None:
        self.conn.close()


def header_get(headers, name: str):
    value = headers.get(name)
    if value is not None:
        return value
    for key, item in headers.items():
        if key.lower() == name.lower():
            return item
    return None


class Service:
    """The service state machine, independent of the HTTP server."""

    def __init__(self, db_path: str):
        self.store = Store(db_path)
        self.lock = threading.RLock()
        self.events: list[tuple[str, dict]] = []
        self.state = State()
        self._load()

    def _load(self) -> None:
        events = self.store.load_events()
        state = State()
        for kind, data in events:
            state.apply_event(kind, data)
        for row in self.store.load_idempotency():
            state.idempotency[(row["caller"], row["key"])] = {
                "path": row["path"], "body": row["body"], "status": row["status"],
                "response": row["response"]}
        self.events, self.state = events, state

    def close(self) -> None:
        with self.lock:
            self.store.close()

    # ---- request dispatch ------------------------------------------------------------

    def handle(self, method: str, target: str, headers, body: bytes) -> tuple[int, dict | None]:
        parts = urllib.parse.urlsplit(target)
        if method == "GET" and parts.path == "/health":
            return 200, {"status": "ok"}
        with self.lock:
            try:
                return self._handle_locked(method, parts, headers, body)
            except ApiError as error:
                return error.status, error_body(error.code, error.message)
            except Exception:
                return 500, error_body("internal_error", "internal error")

    def _handle_locked(self, method: str, parts, headers, body: bytes):
        path = urllib.parse.unquote(parts.path)
        query = urllib.parse.parse_qs(parts.query, keep_blank_values=True)
        if path == "/_test/reset" and method == "POST":
            data = validate_reset(parse_json(body))
            self.store.replace_all([("reset", data)], [])
            state = State()
            state.apply_event("reset", data)
            self.state, self.events = state, [("reset", data)]
            return 204, None
        if path == "/_test/export" and method == "GET":
            return 200, self._export()
        if path == "/_test/import" and method == "POST":
            events, rows = self._validate_export(parse_json(body))
            self.store.replace_all(events, rows)
            state = State()
            for kind, data in events:
                state.apply_event(kind, data)
            for row in rows:
                state.idempotency[(row["caller"], row["key"])] = {
                    "path": row["path"], "body": row["body"], "status": row["status"],
                    "response": row["response"]}
            self.state, self.events = state, events
            return 204, None

        segments = path.split("/")[1:]
        caller = self._authenticate(headers)
        route = self._route(method, segments)
        caller_kind, caller_id = caller
        if caller_kind == "role" and caller_id not in route["roles"]:
            raise ApiError(403, "forbidden", "caller may not use this endpoint")
        if caller_kind == "team" and "team" not in route["roles"]:
            raise ApiError(403, "forbidden", "caller may not use this endpoint")
        caller_key = caller_id if caller_kind == "role" else "team:" + caller_id

        if "deployment_id" in route:
            deployment_id = route["deployment_id"]
            if deployment_id not in self.state.deployments:
                raise ApiError(404, "not_found", "deployment not found")
            if caller_kind == "team" and \
                    self.state.deployments[deployment_id]["team_id"] != caller_id:
                raise ApiError(404, "not_found", "deployment not found")
        if "advisory_id" in route and route["advisory_id"] not in self.state.advisories:
            raise ApiError(404, "not_found", "advisory not found")

        if route["name"] == "deployments":
            return 200, {"deployment": self.state.deployment_view(route["deployment_id"])}
        if route["name"] == "advisory":
            return 200, {"advisory": self.state.advisory_view(route["advisory_id"])}
        if route["name"] == "exposures":
            return self._exposures(query, caller_kind, caller_id)
        if route["name"] == "summary":
            return self._summary()

        data = parse_json(body)
        if route["name"] == "tokens":
            payload = validate_token(data)
            return self._tokens(caller_key, path, data, payload, headers)
        if route["name"] == "releases":
            payload = validate_release(data)
            return self._release(caller_key, path, data, payload, headers)
        if route["name"] == "advisories":
            payload = validate_advisory(data)
            return self._advisory(caller_key, path, data, payload, headers)
        if route["name"] == "exploited":
            payload = validate_exploited(data)
            return self._exploited(caller_key, path, data, payload, route["advisory_id"],
                                   headers)
        if route["name"] == "scan":
            payload = validate_scan(data)
            return self._scan(caller_key, path, data, payload, route["deployment_id"], headers)
        if route["name"] == "change":
            payload = validate_change(data)
            return self._change(caller_key, path, data, payload, route["deployment_id"], headers)
        if route["name"] == "plans":
            payload = validate_plan_body(data)
            return self._plan(caller_key, path, data, payload, headers)
        raise ApiError(404, "not_found", "not found")

    def _authenticate(self, headers):
        authorization = header_get(headers, "Authorization")
        if type(authorization) is not str or not authorization.startswith("Bearer "):
            raise ApiError(401, "unauthenticated", "missing or unknown token")
        caller = self.state.active_tokens.get(authorization[7:])
        if caller is None:
            raise ApiError(401, "unauthenticated", "missing or unknown token")
        return caller

    @staticmethod
    def _route(method: str, segments: list[str]) -> dict:
        if method == "POST" and segments == ["tokens"]:
            return {"name": "tokens", "roles": {"ops"}}
        if method == "POST" and segments == ["releases"]:
            return {"name": "releases", "roles": {"feed"}}
        if method == "POST" and segments == ["advisories"]:
            return {"name": "advisories", "roles": {"feed"}}
        if method == "GET" and len(segments) == 2 and segments[0] == "advisories":
            return {"name": "advisory", "roles": {"ops"}, "advisory_id": segments[1]}
        if method == "POST" and len(segments) == 3 and segments[0] == "advisories" and \
                segments[2] == "exploited":
            return {"name": "exploited", "roles": {"feed"}, "advisory_id": segments[1]}
        if method == "GET" and len(segments) == 2 and segments[0] == "deployments":
            return {"name": "deployments", "roles": {"team", "ops"},
                    "deployment_id": segments[1]}
        if method == "POST" and len(segments) == 3 and segments[0] == "deployments" and \
                segments[2] == "scans":
            return {"name": "scan", "roles": {"scanner"}, "deployment_id": segments[1]}
        if method == "POST" and len(segments) == 3 and segments[0] == "deployments" and \
                segments[2] == "changes":
            return {"name": "change", "roles": {"ops"}, "deployment_id": segments[1]}
        if method == "GET" and segments == ["exposures"]:
            return {"name": "exposures", "roles": {"team", "ops"}}
        if method == "POST" and segments == ["plans"]:
            return {"name": "plans", "roles": {"ops"}}
        if method == "GET" and segments == ["summary"]:
            return {"name": "summary", "roles": {"ops"}}
        raise ApiError(404, "not_found", "not found")

    # ---- idempotency -----------------------------------------------------------------

    @staticmethod
    def _idempotency_key(headers) -> str:
        key = header_get(headers, "Idempotency-Key")
        if type(key) is not str or not 1 <= len(key) <= 200:
            raise ApiError(422, "validation_failed", "invalid Idempotency-Key")
        return key

    def _replay(self, caller_key: str, key: str, path: str, body: str):
        record = self.state.idempotency.get((caller_key, key))
        if record is None:
            return None
        if record["path"] == path and record["body"] == body:
            return record["status"], record["response"]
        raise ApiError(409, "idempotency_key_reuse", "idempotency key reused")

    @staticmethod
    def _entry(caller_key: str, key: str, path: str, body: str, status: int,
               response: dict) -> dict:
        return {"caller": caller_key, "key": key, "path": path, "body": body,
                "status": status, "response": response}

    def _remember(self, row: dict) -> None:
        self.store.put_idempotency(row)
        self.state.idempotency[(row["caller"], row["key"])] = {
            "path": row["path"], "body": row["body"], "status": row["status"],
            "response": row["response"]}

    def _refuse(self, status: int, code: str, message: str, caller_key: str,
                key: str, path: str, body: str):
        response = error_body(code, message)
        self._remember(self._entry(caller_key, key, path, body, status, response))
        return status, response

    def _success(self, kind: str, event: dict, caller_key: str, key: str, path: str,
                 body: str, status: int, response: dict):
        row = self._entry(caller_key, key, path, body, status, response)
        self.store.append_event_and_idempotency(kind, event, row)
        self.state.apply_event(kind, event)
        self.events.append((kind, event))
        self.state.idempotency[(caller_key, key)] = {
            "path": path, "body": body, "status": status, "response": response}
        return status, response

    # ---- endpoints -------------------------------------------------------------------

    def _release(self, caller_key, path, body, payload, headers):
        key, text = self._idempotency_key(headers), canonical(body)
        again = self._replay(caller_key, key, path, text)
        if again is not None:
            return again
        if payload["day"] < self.state.highest_day:
            return self._refuse(409, "stale_time", "stale day", caller_key, key, path, text)
        package, version = payload["package"], payload["version"]
        if version in self.state.releases.get(package, {}):
            return self._refuse(409, "already_released", "release already exists",
                                caller_key, key, path, text)
        response = {"release": {"package": package, "version": version,
                                "day": payload["day"]}}
        return self._success("release", payload, caller_key, key, path, text, 201, response)

    def _advisory(self, caller_key, path, body, payload, headers):
        key, text = self._idempotency_key(headers), canonical(body)
        again = self._replay(caller_key, key, path, text)
        if again is not None:
            return again
        if payload["day"] < self.state.highest_day:
            return self._refuse(409, "stale_time", "stale day", caller_key, key, path, text)
        if payload["advisory_id"] in self.state.advisories:
            return self._refuse(409, "already_exists", "advisory already exists",
                                caller_key, key, path, text)
        response = {"advisory": {
            "advisory_id": payload["advisory_id"], "package": payload["package"],
            "ranges": [dict(one) for one in payload["ranges"]],
            "severity": payload["severity"], "likelihood": payload["likelihood"],
            "published_day": payload["day"], "exploited_day": None}}
        return self._success("advisory", payload, caller_key, key, path, text, 201, response)

    def _exploited(self, caller_key, path, body, payload, advisory_id, headers):
        key, text = self._idempotency_key(headers), canonical(body)
        again = self._replay(caller_key, key, path, text)
        if again is not None:
            return again
        day = payload["day"]
        if day < self.state.highest_day:
            return self._refuse(409, "stale_time", "stale day", caller_key, key, path, text)
        if self.state.advisories[advisory_id]["exploited_day"] is not None:
            return self._refuse(409, "already_exploited", "advisory already exploited",
                                caller_key, key, path, text)
        response = {"advisory": self.state.advisory_view(advisory_id)}
        response["advisory"]["exploited_day"] = day
        return self._success("exploited", {"advisory_id": advisory_id, "day": day},
                             caller_key, key, path, text, 200, response)

    def _tokens(self, caller_key, path, body, payload, headers):
        key, text = self._idempotency_key(headers), canonical(body)
        again = self._replay(caller_key, key, path, text)
        if again is not None:
            return again
        if payload["day"] < self.state.highest_day:
            return self._refuse(409, "stale_time", "stale day", caller_key, key, path, text)
        if "team_id" in payload and payload["team_id"] not in self.state.team_tokens:
            return self._refuse(404, "not_found", "team not found", caller_key, key, path, text)
        if payload["token"] in self.state.used_tokens:
            return self._refuse(409, "token_taken", "token already used",
                                caller_key, key, path, text)
        response = {"token": {"day": payload["day"]}}
        if "role" in payload:
            response["token"]["role"] = payload["role"]
        else:
            response["token"]["team_id"] = payload["team_id"]
        return self._success("token", payload, caller_key, key, path, text, 200, response)

    def _scan(self, caller_key, path, body, payload, deployment_id, headers):
        key, text = self._idempotency_key(headers), canonical(body)
        again = self._replay(caller_key, key, path, text)
        if again is not None:
            return again
        if payload["day"] < self.state.highest_day:
            return self._refuse(409, "stale_time", "stale day", caller_key, key, path, text)
        for row in payload["packages"]:
            if row["version"] not in self.state.releases.get(row["package"], {}):
                return self._refuse(409, "unknown_release", "unknown release",
                                    caller_key, key, path, text)
        event = {"deployment_id": deployment_id, "day": payload["day"],
                 "packages": payload["packages"]}
        running = {row["package"]: row["version"] for row in payload["packages"]}
        response = {"deployment": self.state.deployment_view(
            deployment_id, packages=running, last_scan_day=payload["day"])}
        return self._success("scan", event, caller_key, key, path, text, 200, response)

    def _change(self, caller_key, path, body, payload, deployment_id, headers):
        key, text = self._idempotency_key(headers), canonical(body)
        again = self._replay(caller_key, key, path, text)
        if again is not None:
            return again
        if payload["day"] < self.state.highest_day:
            return self._refuse(409, "stale_time", "stale day", caller_key, key, path, text)
        event = {"deployment_id": deployment_id, **payload}
        view = self.state.deployment_view(deployment_id)
        if "criticality" in payload:
            view["criticality"] = payload["criticality"]
        if "windows" in payload:
            view["windows"] = list(payload["windows"])
        return self._success("change", event, caller_key, key, path, text, 200,
                             {"deployment": view})

    def _plan(self, caller_key, path, body, payload, headers):
        key, text = self._idempotency_key(headers), canonical(body)
        again = self._replay(caller_key, key, path, text)
        if again is not None:
            return again
        day, slots = payload["day"], payload["slots"]
        if day < self.state.highest_day:
            return self._refuse(409, "stale_time", "stale day", caller_key, key, path, text)
        if day in self.state.plans:
            return self._refuse(409, "already_planned", "plan already exists",
                                caller_key, key, path, text)
        upgrades = self._choose_upgrades(day, slots)
        event = {"day": day, "slots": slots, "upgrades": upgrades}
        response = {"plan": {"day": day, "slots": slots,
                             "upgrades": [dict(one) for one in upgrades]}}
        return self._success("plan", event, caller_key, key, path, text, 201, response)

    def _choose_upgrades(self, day: int, slots: int) -> list[dict]:
        state = self._planner_state(day, slots)
        chosen = None
        try:
            from . import planner
            candidate = planner.build_plan(state)
            chosen = rules.validate_plan(state, candidate, slots)
        except Exception:
            chosen = None
        if chosen is None:
            chosen = rules.validate_plan(state, rules.starting_policy(state), slots)
        return chosen

    def _planner_state(self, day: int, slots: int) -> dict:
        deployments = {}
        for deployment_id in sorted(self.state.deployments):
            deployment = self.state.deployments[deployment_id]
            deployments[deployment_id] = {
                "criticality": deployment["criticality"],
                "windows": list(deployment["windows"]),
                "packages": {package: version for package, version in
                             sorted(deployment["packages"].items())}}
        releases = {}
        for package in sorted(self.state.releases):
            releases[package] = sorted(self.state.releases[package],
                                       key=rules.version_key)
        advisories = {}
        for advisory_id in sorted(self.state.advisories):
            advisory = self.state.advisories[advisory_id]
            advisories[advisory_id] = {
                "advisory_id": advisory_id, "package": advisory["package"],
                "ranges": [dict(one) for one in advisory["ranges"]],
                "severity": advisory["severity"], "likelihood": advisory["likelihood"],
                "published_day": advisory["published_day"],
                "exploited_day": advisory["exploited_day"]}
        exposures = []
        for pair in sorted(self.state.exposures):
            row = self.state.exposure_view(pair)
            exposures.append({"deployment_id": row["deployment_id"],
                              "advisory_id": row["advisory_id"],
                              "package": row["package"], "version": row["version"],
                              "opened_day": row["opened_day"], "fix_by": row["fix_by"],
                              "exploited": row["exploited"]})
        return {"day": day, "slots": slots, "deployments": deployments,
                "releases": releases, "advisories": advisories, "exposures": exposures}

    def _exposures(self, query, caller_kind: str, caller_id: str):
        deployment_id = None
        if "deployment_id" in query:
            deployment_id = query["deployment_id"][0]
            if deployment_id not in self.state.deployments:
                raise ApiError(404, "not_found", "deployment not found")
            if caller_kind == "team" and \
                    self.state.deployments[deployment_id]["team_id"] != caller_id:
                raise ApiError(404, "not_found", "deployment not found")
        limit = 100
        if "limit" in query:
            text = query["limit"][0]
            if not text or any(char not in "0123456789" for char in text):
                raise ApiError(422, "validation_failed", "invalid limit")
            limit = int(text)
            if not 1 <= limit <= 500:
                raise ApiError(422, "validation_failed", "invalid limit")
        after = None
        if "after" in query:
            text = query["after"][0]
            pieces = text.split("/")
            if len(pieces) != 2 or any(rules.ID_RE.fullmatch(piece) is None
                                       for piece in pieces):
                raise ApiError(422, "validation_failed", "invalid after")
            after = (pieces[0], pieces[1])
        pairs = []
        for pair in self.state.exposures:
            deployment = self.state.deployments[pair[0]]
            if caller_kind == "team" and deployment["team_id"] != caller_id:
                continue
            if deployment_id is not None and pair[0] != deployment_id:
                continue
            if after is not None and pair <= after:
                continue
            pairs.append(pair)
        pairs.sort()
        page = pairs[:limit]
        return 200, {"exposures": [self.state.exposure_view(pair) for pair in page],
                     "has_more": len(pairs) > limit}

    def _summary(self):
        shown = [self.state.exposure_view(pair) for pair in self.state.exposures]
        risk = 0
        for row in shown:
            deployment = self.state.deployments[row["deployment_id"]]
            advisory = self.state.advisories[row["advisory_id"]]
            risk += rules.exposure_weight(deployment["criticality"], advisory["severity"],
                                          advisory["exploited_day"], self.state.highest_day,
                                          row["fix_by"])
        return 200, {"day": self.state.highest_day, "open_exposures": len(shown),
                     "overdue": sum(1 for row in shown if row["overdue"]),
                     "exploited_open": sum(1 for row in shown if row["exploited"]),
                     "risk": risk}

    # ---- export / import --------------------------------------------------------------

    def _export(self) -> dict:
        rows = []
        for (caller, key), record in sorted(self.state.idempotency.items()):
            rows.append({"caller": caller, "key": key, "path": record["path"],
                         "body": record["body"], "status": record["status"],
                         "response": record["response"]})
        payload = {"events": [{"kind": kind, "data": data} for kind, data in self.events],
                   "idempotency": rows}
        body = {"format": FORMAT, "version": FORMAT_VERSION, **payload}
        body["checksum"] = hashlib.sha256(canonical(payload).encode("utf-8")).hexdigest()
        return body

    def _validate_export(self, document) -> tuple[list[tuple[str, dict]], list[dict]]:
        if type(document) is not dict or \
                set(document) != {"format", "version", "events", "idempotency", "checksum"}:
            invalid()
        if document["format"] != FORMAT or document["version"] != FORMAT_VERSION or \
                not _is_int(document["version"]):
            invalid()
        if type(document["events"]) is not list or \
                type(document["idempotency"]) is not list or \
                type(document["checksum"]) is not str:
            invalid()
        payload = {"events": document["events"], "idempotency": document["idempotency"]}
        if hashlib.sha256(canonical(payload).encode("utf-8")).hexdigest() != \
                document["checksum"]:
            invalid()
        events, normalized = [], []
        for index, row in enumerate(document["events"]):
            if type(row) is not dict or set(row) != {"kind", "data"} or \
                    type(row["kind"]) is not str:
                invalid()
            kind, data = row["kind"], row["data"]
            if kind == "reset" and index != 0:
                invalid()
            try:
                clean = validate_event(kind, data)
            except ApiError:
                invalid()
            events.append((kind, clean))
            normalized.append((kind, clean))
        if events and events[0][0] != "reset":
            invalid()
        rows, keys = [], set()
        for row in document["idempotency"]:
            if type(row) is not dict or set(row) != {
                    "caller", "key", "path", "body", "status", "response"}:
                invalid()
            if not all(type(row[name]) is str for name in ("caller", "key", "path", "body")) \
                    or not _is_int(row["status"]) or type(row["response"]) is not dict:
                invalid()
            if not 1 <= len(row["key"]) <= 200 or (row["caller"], row["key"]) in keys:
                invalid()
            keys.add((row["caller"], row["key"]))
            rows.append({"caller": row["caller"], "key": row["key"], "path": row["path"],
                         "body": row["body"], "status": row["status"],
                         "response": row["response"]})
        trial = State()
        try:
            for kind, data in normalized:
                trial.apply_event(kind, data)
        except Exception:
            invalid()
        return events, rows
