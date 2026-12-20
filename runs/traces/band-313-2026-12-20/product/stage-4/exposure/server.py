"""HTTP layer and per-request rules for the Stage 2 Exposure service."""
from __future__ import annotations

import copy
import hashlib
import http.server
import json
import os
import sys
import traceback
import urllib.parse

from .dashboard import DASHBOARD_HTML
from .state import State, choose_plan
from .validation import (
    ValidationFailed,
    validate_acceptance,
    validate_advisory,
    validate_amendment,
    validate_change,
    validate_exploited,
    validate_freeze,
    validate_plan,
    validate_release,
    validate_reset,
    validate_scan,
    validate_token,
    validate_withdrawal,
    validate_yank,
)
from .versions import parse_version, valid_ecosystem, valid_id


class HtmlResponse(str):
    pass


def _reject_constant(_value):
    raise ValueError("invalid JSON constant")


def _parse_json(raw):
    try:
        text = raw.decode("utf-8")
        value = json.loads(text, parse_constant=_reject_constant)
        return True, value
    except Exception:
        return False, None


def _fingerprint(parsed_ok, parsed, raw):
    if parsed_ok:
        canonical = json.dumps(parsed, sort_keys=True, separators=(",", ":"),
                               ensure_ascii=False)
        return "j:" + hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    return "r:" + hashlib.sha256(raw).hexdigest()


def _err(status, code, message=""):
    return status, {"error": {"code": code, "message": message or code}}


class ApiError(Exception):
    def __init__(self, status, code, message=""):
        super().__init__(code)
        self.status = status
        self.code = code
        self.message = message


def _parse_as_of(text, state):
    if not isinstance(text, str) or not text or \
            any(ch not in "0123456789" for ch in text):
        raise ValidationFailed("bad as_of")
    value = int(text)
    if value > state.highest_day or value < state.history_floor:
        raise ValidationFailed("bad as_of")
    return value


def _query_as_of(query, key_name, state):
    pairs = urllib.parse.parse_qsl(query, keep_blank_values=True)
    params = {}
    for key, value in pairs:
        if key in params:
            raise ValidationFailed("duplicate query parameter")
        params[key] = value
    if not set(params.keys()) <= {key_name}:
        raise ValidationFailed("unknown query parameter")
    if key_name in params:
        return _parse_as_of(params[key_name], state)
    return None


def _parse_known(text, as_of, state):
    if not isinstance(text, str) or not text or \
            any(ch not in "0123456789" for ch in text):
        raise ValidationFailed("bad known")
    value = int(text)
    if value < as_of or value > state.highest_day or \
            value < state.history_floor:
        raise ValidationFailed("bad known")
    return value


def _query_time(query, state):
    pairs = urllib.parse.parse_qsl(query, keep_blank_values=True)
    params = {}
    for key, value in pairs:
        if key in params:
            raise ValidationFailed("duplicate query parameter")
        params[key] = value
    if not set(params.keys()) <= {"as_of", "known"}:
        raise ValidationFailed("unknown query parameter")
    as_of = None
    if "as_of" in params:
        as_of = _parse_as_of(params["as_of"], state)
    known = None
    if "known" in params:
        if as_of is None:
            raise ValidationFailed("known without as_of")
        known = _parse_known(params["known"], as_of, state)
    return as_of, known


class App:
    def __init__(self, data_dir):
        self.state = State(data_dir)

    def _caller(self, authorization):
        if not isinstance(authorization, str) or " " not in authorization:
            raise ApiError(401, "unauthenticated")
        scheme, token = authorization.split(" ", 1)
        if scheme.lower() != "bearer" or token == "":
            raise ApiError(401, "unauthenticated")
        caller = self.state.active_tokens.get(token)
        if caller is None:
            raise ApiError(401, "unauthenticated")
        return caller

    @staticmethod
    def _role(caller):
        if caller.startswith("role:"):
            return caller[5:]
        return "team"

    @staticmethod
    def _team(caller):
        return caller[5:] if caller.startswith("team:") else None

    def _require(self, caller, allowed):
        role = self._role(caller)
        if role not in allowed:
            raise ApiError(403, "forbidden")

    def _deployment_visible(self, caller, deployment_id):
        if deployment_id not in self.state.deployments:
            raise ApiError(404, "not_found")
        if self._role(caller) == "team" and \
                self.state.deployments[deployment_id]["team_id"] != self._team(caller):
            raise ApiError(404, "not_found")

    def _store_refusal(self, caller, key, path, fingerprint, status, body):
        entry = {"path": path, "fingerprint": fingerprint, "status": status,
                 "body": copy.deepcopy(body)}
        self.state.idem_put(caller, key, entry)
        self.state.log({"op": "idem", "caller": caller, "key": key,
                        "entry": entry})

    def _finish(self, op_record, caller, key, path, fingerprint, status, body):
        entry = {"path": path, "fingerprint": fingerprint, "status": status,
                 "body": copy.deepcopy(body)}
        self.state.idem_put(caller, key, entry)
        op_record["caller"] = caller
        op_record["key"] = key
        op_record["entry"] = entry
        self.state.log(op_record)
        return status, body

    def _idempotent(self, caller, path, key_value, parsed_ok, parsed, raw_body,
                    validator, operation, scan=False):
        key_ok = isinstance(key_value, str) and 1 <= len(key_value) <= 200
        body_ok = False
        clean = None
        if parsed_ok:
            try:
                clean = validator(parsed)
                body_ok = True
            except ValidationFailed:
                body_ok = False
        fingerprint = _fingerprint(parsed_ok, parsed, raw_body)
        if not key_ok or not body_ok:
            status, body = _err(422, "validation_failed")
            if key_ok and not body_ok:
                existing = self.state.idem_get(caller, key_value)
                if existing is None:
                    entry = {"path": path, "fingerprint": fingerprint,
                             "status": status, "body": copy.deepcopy(body)}
                    self.state.idem_put(caller, key_value, entry)
                    self.state.log({"op": "idem", "caller": caller,
                                    "key": key_value, "entry": entry})
            return status, body
        existing = self.state.idem_get(caller, key_value)
        if existing is not None:
            if existing["path"] == path and \
                    existing["fingerprint"] == fingerprint:
                return existing["status"], existing["body"]
            return _err(409, "idempotency_key_reuse")
        if scan:
            stale = clean["day"] < max(self.state.history_floor,
                                       self.state.highest_day - 14)
        else:
            stale = clean["day"] < self.state.highest_day
        if stale:
            status, body = _err(409, "stale_time")
            self._store_refusal(caller, key_value, path, fingerprint,
                                status, body)
            return status, body
        return operation(clean, caller, key_value, path, fingerprint)

    def handle(self, method, target, authorization, idem_key, raw_body):
        with self.state.lock:
            try:
                return self._dispatch(method, target, authorization, idem_key,
                                      raw_body)
            except ApiError as exc:
                return _err(exc.status, exc.code, exc.message)
            except ValidationFailed:
                return _err(422, "validation_failed")
            except Exception:
                traceback.print_exc(file=sys.stderr)
                return _err(500, "internal_error")

    # ---- routing --------------------------------------------------------

    def _dispatch(self, method, target, authorization, idem_key, raw_body):
        split = urllib.parse.urlsplit(target)
        parts = [urllib.parse.unquote(part) for part in split.path.split("/")]
        query = split.query

        if method == "GET" and parts == ["", "health"]:
            return 200, {"status": "ok"}
        if method == "GET" and parts == ["", "dashboard"]:
            return 200, HtmlResponse(DASHBOARD_HTML)
        if method == "POST" and parts == ["", "_test", "reset"]:
            return self._reset(raw_body)
        if method == "GET" and parts == ["", "_test", "export"]:
            return 200, self.state.export_document()
        if method == "POST" and parts == ["", "_test", "import"]:
            return self._import(raw_body)

        if method == "POST" and parts == ["", "tokens"]:
            caller = self._caller(authorization)
            self._require(caller, {"ops"})
            parsed_ok, parsed = _parse_json(raw_body)
            return self._idempotent(caller, "/tokens", idem_key, parsed_ok,
                                    parsed, raw_body, validate_token,
                                    self._op_token)
        if method == "POST" and parts == ["", "releases"]:
            caller = self._caller(authorization)
            self._require(caller, {"feed"})
            parsed_ok, parsed = _parse_json(raw_body)
            return self._idempotent(caller, "/releases", idem_key, parsed_ok,
                                    parsed, raw_body, validate_release,
                                    self._op_release)
        if method == "POST" and parts == ["", "yanks"]:
            caller = self._caller(authorization)
            self._require(caller, {"feed"})
            parsed_ok, parsed = _parse_json(raw_body)
            return self._idempotent(caller, "/yanks", idem_key, parsed_ok,
                                    parsed, raw_body, validate_yank,
                                    self._op_yank)
        if method == "POST" and parts == ["", "advisories"]:
            caller = self._caller(authorization)
            self._require(caller, {"feed"})
            parsed_ok, parsed = _parse_json(raw_body)
            return self._idempotent(caller, "/advisories", idem_key, parsed_ok,
                                    parsed, raw_body, validate_advisory,
                                    self._op_advisory)
        if method == "POST" and len(parts) == 4 and parts[0] == "" and \
                parts[1] == "advisories" and parts[3] == "exploited":
            advisory_id = parts[2]
            caller = self._caller(authorization)
            self._require(caller, {"feed"})
            if advisory_id not in self.state.advisories:
                raise ApiError(404, "not_found")
            parsed_ok, parsed = _parse_json(raw_body)
            path = f"/advisories/{advisory_id}/exploited"
            return self._idempotent(
                caller, path, idem_key, parsed_ok, parsed, raw_body,
                validate_exploited,
                lambda clean, c, k, p, fp: self._op_exploited(
                    advisory_id, clean, c, k, p, fp))
        if method == "POST" and len(parts) == 4 and parts[0] == "" and \
                parts[1] == "advisories" and parts[3] in ("amendments",
                                                          "withdrawal"):
            advisory_id = parts[2]
            caller = self._caller(authorization)
            self._require(caller, {"feed"})
            if advisory_id not in self.state.advisories:
                raise ApiError(404, "not_found")
            parsed_ok, parsed = _parse_json(raw_body)
            if parts[3] == "amendments":
                path = f"/advisories/{advisory_id}/amendments"
                ecosystem = self.state.advisories[advisory_id]["ecosystem"]
                return self._idempotent(
                    caller, path, idem_key, parsed_ok, parsed, raw_body,
                    lambda value: validate_amendment(value, ecosystem),
                    lambda clean, c, k, p, fp: self._op_amendment(
                        advisory_id, clean, c, k, p, fp))
            path = f"/advisories/{advisory_id}/withdrawal"
            return self._idempotent(
                caller, path, idem_key, parsed_ok, parsed, raw_body,
                validate_withdrawal,
                lambda clean, c, k, p, fp: self._op_withdrawal(
                    advisory_id, clean, c, k, p, fp))
        if method == "POST" and parts == ["", "acceptances"]:
            caller = self._caller(authorization)
            self._require(caller, {"team", "ops"})
            parsed_ok, parsed = _parse_json(raw_body)
            return self._idempotent(caller, "/acceptances", idem_key,
                                    parsed_ok, parsed, raw_body,
                                    validate_acceptance,
                                    self._op_acceptance)
        if method == "GET" and len(parts) == 3 and parts[0] == "" and \
                parts[1] == "advisories":
            advisory_id = parts[2]
            caller = self._caller(authorization)
            self._require(caller, {"ops"})
            if advisory_id not in self.state.advisories:
                raise ApiError(404, "not_found")
            return 200, {"advisory": self.state.advisory_view(advisory_id)}
        if method == "POST" and len(parts) == 4 and parts[0] == "" and \
                parts[1] == "deployments" and parts[3] == "scans":
            deployment_id = parts[2]
            caller = self._caller(authorization)
            self._require(caller, {"scanner"})
            if deployment_id not in self.state.deployments:
                raise ApiError(404, "not_found")
            parsed_ok, parsed = _parse_json(raw_body)
            path = f"/deployments/{deployment_id}/scans"
            return self._idempotent(
                caller, path, idem_key, parsed_ok, parsed, raw_body,
                validate_scan,
                lambda clean, c, k, p, fp: self._op_scan(
                    deployment_id, clean, c, k, p, fp), scan=True)
        if method == "POST" and len(parts) == 4 and parts[0] == "" and \
                parts[1] == "deployments" and parts[3] == "changes":
            deployment_id = parts[2]
            caller = self._caller(authorization)
            self._require(caller, {"ops"})
            if deployment_id not in self.state.deployments:
                raise ApiError(404, "not_found")
            parsed_ok, parsed = _parse_json(raw_body)
            path = f"/deployments/{deployment_id}/changes"
            return self._idempotent(
                caller, path, idem_key, parsed_ok, parsed, raw_body,
                validate_change,
                lambda clean, c, k, p, fp: self._op_change(
                    deployment_id, clean, c, k, p, fp))
        if method == "GET" and len(parts) == 3 and parts[0] == "" and \
                parts[1] == "deployments":
            deployment_id = parts[2]
            caller = self._caller(authorization)
            self._require(caller, {"team", "ops"})
            self._deployment_visible(caller, deployment_id)
            as_of = _query_as_of(query, "as_of", self.state)
            if as_of is not None:
                view = self.state.deployment_view_as_of(deployment_id, as_of)
            else:
                view = self.state.deployment_view(deployment_id)
            return 200, {"deployment": view}
        if method == "POST" and parts == ["", "freezes"]:
            caller = self._caller(authorization)
            self._require(caller, {"team", "ops"})
            parsed_ok, parsed = _parse_json(raw_body)
            return self._idempotent(caller, "/freezes", idem_key, parsed_ok,
                                    parsed, raw_body, validate_freeze,
                                    self._op_freeze)
        if method == "GET" and parts == ["", "exposures"]:
            caller = self._caller(authorization)
            self._require(caller, {"team", "ops"})
            return self._get_exposures(caller, query)
        if method == "GET" and parts == ["", "summary"]:
            caller = self._caller(authorization)
            self._require(caller, {"ops"})
            as_of, known = _query_time(query, self.state)
            day = as_of if as_of is not None else self.state.highest_day
            cutoff = self.state.cutoff_for_known(known) \
                if known is not None else None
            return 200, self.state.summary_at(day, cutoff)
        if method == "POST" and parts == ["", "plans"]:
            caller = self._caller(authorization)
            self._require(caller, {"ops"})
            parsed_ok, parsed = _parse_json(raw_body)
            return self._idempotent(caller, "/plans", idem_key, parsed_ok,
                                    parsed, raw_body, validate_plan,
                                    self._op_plan)
        raise ApiError(404, "not_found")

    # ---- test endpoints -------------------------------------------------

    def _reset(self, raw_body):
        parsed_ok, parsed = _parse_json(raw_body)
        if not parsed_ok:
            raise ValidationFailed("invalid body")
        body = validate_reset(parsed)
        self.state.apply_reset(body)
        self.state.log({"op": "reset", "body": body})
        return 204, None

    def _import(self, raw_body):
        parsed_ok, parsed = _parse_json(raw_body)
        if not parsed_ok:
            raise ValidationFailed("invalid body")
        parsed_state = self.state.prepare_import(parsed)
        self.state.apply_import(parsed_state)
        self.state.log({"op": "import", "document": parsed})
        return 204, None

    # ---- idempotent operations -----------------------------------------

    def _op_release(self, clean, caller, key, path, fingerprint):
        ecosystem = clean["ecosystem"]
        package, version, day = clean["package"], clean["version"], clean["day"]
        requires = clean["requires"]
        version_key = parse_version(version, ecosystem)
        if version_key in self.state.releases.get((ecosystem, package), {}):
            status, body = _err(409, "already_released")
            self._store_refusal(caller, key, path, fingerprint, status, body)
            return status, body
        seq = self.state.seq + 1
        self.state.apply_release(ecosystem, package, version, day, requires,
                                 seq)
        response = {"release": {"ecosystem": ecosystem, "package": package,
                                "version": version, "day": day,
                                "requires": copy.deepcopy(requires)}}
        return self._finish(
            {"op": "release", "ecosystem": ecosystem, "package": package,
             "version": version, "day": day,
             "requires": copy.deepcopy(requires), "seq": seq}, caller, key,
            path, fingerprint, 201, response)

    def _op_yank(self, clean, caller, key, path, fingerprint):
        ecosystem = clean["ecosystem"]
        package, version, day = clean["package"], clean["version"], clean["day"]
        version_key = parse_version(version, ecosystem)
        versions = self.state.releases.get((ecosystem, package), {})
        record = versions.get(version_key)
        if record is None:
            status, body = _err(409, "unknown_release")
            self._store_refusal(caller, key, path, fingerprint, status, body)
            return status, body
        if record["yanked"]:
            status, body = _err(409, "already_yanked")
            self._store_refusal(caller, key, path, fingerprint, status, body)
            return status, body
        released_version = record["version"]
        seq = self.state.seq + 1
        self.state.apply_yank(ecosystem, package, released_version, day, seq)
        response = {"yank": {"ecosystem": ecosystem, "package": package,
                             "version": released_version, "day": day}}
        return self._finish(
            {"op": "yank", "ecosystem": ecosystem, "package": package,
             "version": released_version, "day": day, "seq": seq},
            caller, key, path, fingerprint, 200, response)

    def _op_advisory(self, clean, caller, key, path, fingerprint):
        advisory_id = clean["advisory_id"]
        if advisory_id in self.state.advisories:
            status, body = _err(409, "already_exists")
            self._store_refusal(caller, key, path, fingerprint, status, body)
            return status, body
        advisory = {
            "advisory_id": advisory_id,
            "ecosystem": clean["ecosystem"],
            "package": clean["package"],
            "ranges": clean["ranges"],
            "severity": clean["severity"],
            "likelihood": clean["likelihood"],
            "published_day": clean["day"],
            "exploited_day": None,
        }
        seq = self.state.seq + 1
        self.state.apply_advisory(advisory, clean["day"], seq)
        response = {"advisory": self.state.advisory_view(advisory_id)}
        return self._finish(
            {"op": "advisory", "advisory": advisory, "day": clean["day"],
             "seq": seq},
            caller, key, path, fingerprint, 201, response)

    def _op_amendment(self, advisory_id, clean, caller, key, path, fingerprint):
        advisory = self.state.advisories[advisory_id]
        if advisory["withdrawn_day"] is not None:
            status, body = _err(409, "withdrawn")
            self._store_refusal(caller, key, path, fingerprint, status, body)
            return status, body
        seq = self.state.seq + 1
        self.state.apply_amendment(advisory_id, clean["day"],
                                   clean.get("ranges"),
                                   clean.get("severity"), seq)
        response = {"advisory": self.state.advisory_view(advisory_id)}
        record = {"op": "amendment", "advisory_id": advisory_id,
                  "day": clean["day"], "seq": seq}
        if "ranges" in clean:
            record["ranges"] = clean["ranges"]
        if "severity" in clean:
            record["severity"] = clean["severity"]
        return self._finish(record, caller, key, path, fingerprint, 200,
                            response)

    def _op_withdrawal(self, advisory_id, clean, caller, key, path,
                       fingerprint):
        advisory = self.state.advisories[advisory_id]
        if advisory["withdrawn_day"] is not None:
            status, body = _err(409, "withdrawn")
            self._store_refusal(caller, key, path, fingerprint, status, body)
            return status, body
        seq = self.state.seq + 1
        self.state.apply_withdrawal(advisory_id, clean["day"], seq)
        response = {"advisory": self.state.advisory_view(advisory_id)}
        return self._finish(
            {"op": "withdrawal", "advisory_id": advisory_id,
             "day": clean["day"], "seq": seq}, caller, key, path,
            fingerprint, 200, response)

    def _op_exploited(self, advisory_id, clean, caller, key, path, fingerprint):
        advisory = self.state.advisories[advisory_id]
        if advisory["withdrawn_day"] is not None:
            status, body = _err(409, "withdrawn")
            self._store_refusal(caller, key, path, fingerprint, status, body)
            return status, body
        if advisory["exploited_day"] is not None:
            status, body = _err(409, "already_exploited")
            self._store_refusal(caller, key, path, fingerprint, status, body)
            return status, body
        since = clean.get("since", clean["day"])
        if since < advisory["published_day"]:
            status, body = _err(409, "before_publication")
            self._store_refusal(caller, key, path, fingerprint, status, body)
            return status, body
        seq = self.state.seq + 1
        self.state.apply_exploited(advisory_id, clean["day"], since, seq)
        response = {"advisory": self.state.advisory_view(advisory_id)}
        return self._finish(
            {"op": "exploited", "advisory_id": advisory_id,
             "day": clean["day"], "exploited_day": since, "seq": seq},
            caller, key, path, fingerprint, 200, response)

    def _op_acceptance(self, clean, caller, key, path, fingerprint):
        deployment_id = clean["deployment_id"]
        advisory_id = clean["advisory_id"]
        if deployment_id not in self.state.deployments:
            status, body = _err(404, "not_found")
            self._store_refusal(caller, key, path, fingerprint, status, body)
            return status, body
        if self._role(caller) == "team" and \
                self.state.deployments[deployment_id]["team_id"] != \
                self._team(caller):
            status, body = _err(404, "not_found")
            self._store_refusal(caller, key, path, fingerprint, status, body)
            return status, body
        if not self.state.is_currently_open(deployment_id, advisory_id):
            status, body = _err(409, "not_exposed")
            self._store_refusal(caller, key, path, fingerprint, status, body)
            return status, body
        seq = self.state.seq + 1
        self.state.apply_acceptance(deployment_id, advisory_id, clean["day"],
                                    clean["until"], seq)
        response = {"acceptance": {
            "deployment_id": deployment_id, "advisory_id": advisory_id,
            "from": clean["day"], "until": clean["until"]}}
        return self._finish(
            {"op": "acceptance", "deployment_id": deployment_id,
             "advisory_id": advisory_id, "from": clean["day"],
             "until": clean["until"], "seq": seq},
            caller, key, path, fingerprint, 201, response)

    def _op_scan(self, deployment_id, clean, caller, key, path, fingerprint):
        day, packages = clean["day"], clean["packages"]
        for item in packages:
            ecosystem = item["ecosystem"]
            package = item["package"]
            version_key = parse_version(item["version"], ecosystem)
            if version_key not in self.state.releases.get(
                    (ecosystem, package), {}):
                status, body = _err(409, "unknown_release")
                self._store_refusal(caller, key, path, fingerprint, status,
                                    body)
                return status, body
        seq = self.state.seq + 1
        self.state.apply_scan(deployment_id, day, packages, seq)
        response = {"deployment": self.state.deployment_view(deployment_id)}
        return self._finish(
            {"op": "scan", "deployment_id": deployment_id, "day": day,
             "packages": packages, "seq": seq}, caller, key, path,
            fingerprint, 200, response)

    def _op_change(self, deployment_id, clean, caller, key, path, fingerprint):
        seq = self.state.seq + 1
        self.state.apply_change(deployment_id, clean["day"],
                                clean.get("criticality"),
                                clean.get("windows"), seq)
        response = {"deployment": self.state.deployment_view(deployment_id)}
        record = {"op": "change", "deployment_id": deployment_id,
                  "day": clean["day"], "seq": seq}
        if "criticality" in clean:
            record["criticality"] = clean["criticality"]
        if "windows" in clean:
            record["windows"] = clean["windows"]
        return self._finish(record, caller, key, path, fingerprint, 200, response)

    def _op_freeze(self, clean, caller, key, path, fingerprint):
        deployment_id = clean["deployment_id"]
        if deployment_id not in self.state.deployments:
            status, body = _err(404, "not_found")
            self._store_refusal(caller, key, path, fingerprint, status, body)
            return status, body
        if self._role(caller) == "team" and \
                self.state.deployments[deployment_id]["team_id"] != \
                self._team(caller):
            status, body = _err(404, "not_found")
            self._store_refusal(caller, key, path, fingerprint, status, body)
            return status, body
        seq = self.state.seq + 1
        self.state.apply_freeze(deployment_id, clean["from"], clean["until"],
                                clean["day"], seq)
        response = {"freeze": {"deployment_id": deployment_id,
                               "from": clean["from"],
                               "until": clean["until"],
                               "day": clean["day"]}}
        return self._finish(
            {"op": "freeze", "deployment_id": deployment_id,
             "from": clean["from"], "until": clean["until"],
             "day": clean["day"], "seq": seq}, caller, key, path,
            fingerprint, 201, response)

    def _op_token(self, clean, caller, key, path, fingerprint):
        kind, name, day = clean["kind"], clean["name"], clean["day"]
        if kind == "team" and name not in self.state.team_tokens:
            status, body = _err(404, "not_found")
            self._store_refusal(caller, key, path, fingerprint, status, body)
            return status, body
        if clean["token"] in self.state.all_tokens:
            status, body = _err(409, "token_taken")
            self._store_refusal(caller, key, path, fingerprint, status, body)
            return status, body
        seq = self.state.seq + 1
        self.state.apply_token(kind, name, clean["token"], day, seq)
        if kind == "team":
            token_view = {"team_id": name, "day": day}
        else:
            token_view = {"role": name, "day": day}
        response = {"token": token_view}
        return self._finish(
            {"op": "token", "kind": kind, "name": name,
             "new_token": clean["token"], "day": day, "seq": seq},
            caller, key, path, fingerprint, 200, response)

    def _op_plan(self, clean, caller, key, path, fingerprint):
        day, slots = clean["day"], clean["slots"]
        if day in self.state.plans:
            status, body = _err(409, "already_planned")
            self._store_refusal(caller, key, path, fingerprint, status, body)
            return status, body
        snapshot = self.state.plan_snapshot(day, slots)
        upgrades = choose_plan(snapshot)
        seq = self.state.seq + 1
        self.state.record_plan(day, slots, upgrades, seq)
        response = {"plan": {"day": day, "slots": slots,
                             "upgrades": [dict(item) for item in upgrades]}}
        return self._finish(
            {"op": "plan", "day": day, "slots": slots, "upgrades": upgrades,
             "seq": seq}, caller, key, path, fingerprint, 201, response)

    # ---- exposures ------------------------------------------------------

    def _get_exposures(self, caller, query):
        pairs = urllib.parse.parse_qsl(query, keep_blank_values=True)
        params = {}
        for key, value in pairs:
            if key in params:
                raise ValidationFailed("duplicate query parameter")
            params[key] = value
        if not set(params.keys()) <= {"deployment_id", "limit", "after",
                                      "ecosystem", "as_of", "known"}:
            raise ValidationFailed("unknown query parameter")
        ecosystem_filter = params.get("ecosystem")
        if ecosystem_filter is not None and \
                not valid_ecosystem(ecosystem_filter):
            raise ValidationFailed("bad ecosystem")

        limit = 100
        if "limit" in params:
            text = params["limit"]
            if not text or any(ch not in "0123456789" for ch in text):
                raise ValidationFailed("bad limit")
            limit = int(text)
            if not 1 <= limit <= 500:
                raise ValidationFailed("bad limit")
        after = None
        if "after" in params:
            text = params["after"]
            pieces = text.split("/")
            if len(pieces) != 2 or not valid_id(pieces[0]) or \
                    not valid_id(pieces[1]):
                raise ValidationFailed("bad after")
            after = (pieces[0], pieces[1])
        as_of = None
        if "as_of" in params:
            as_of = _parse_as_of(params["as_of"], self.state)
        known = None
        if "known" in params:
            if as_of is None:
                raise ValidationFailed("known without as_of")
            known = _parse_known(params["known"], as_of, self.state)

        deployment_filter = params.get("deployment_id")
        if deployment_filter is not None:
            self._deployment_visible(caller, deployment_filter)

        day = as_of if as_of is not None else self.state.highest_day
        cutoff = self.state.cutoff_for_known(known) \
            if known is not None else None
        rows = self.state.exposure_rows_at(day, cutoff)
        if self._role(caller) == "team":
            team_id = self._team(caller)
            rows = [row for row in rows if
                    self.state.deployments[row["deployment_id"]]["team_id"] == team_id]
        if deployment_filter is not None:
            rows = [row for row in rows if
                    row["deployment_id"] == deployment_filter]
        if ecosystem_filter is not None:
            rows = [row for row in rows if
                    row["ecosystem"] == ecosystem_filter]
        if after is not None:
            rows = [row for row in rows if
                    (row["deployment_id"], row["advisory_id"]) > after]
        has_more = len(rows) > limit
        return 200, {"exposures": rows[:limit], "has_more": has_more}


class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    disable_nagle_algorithm = True

    def log_message(self, format, *args):  # noqa: A002
        pass

    def _read_body(self):
        encoding = self.headers.get("Transfer-Encoding", "")
        if "chunked" in encoding.lower():
            chunks = []
            while True:
                line = self.rfile.readline(65536)
                if not line:
                    break
                size_text = line.strip().split(b";", 1)[0]
                try:
                    size = int(size_text, 16)
                except ValueError:
                    return b""
                if size == 0:
                    while True:
                        trailer = self.rfile.readline(65536)
                        if not trailer or trailer in (b"\r\n", b"\n"):
                            break
                    break
                chunks.append(self.rfile.read(size))
                self.rfile.read(2)
            return b"".join(chunks)
        length = self.headers.get("Content-Length")
        if length is None:
            return b""
        try:
            count = int(length)
        except ValueError:
            return b""
        if count <= 0:
            return b""
        return self.rfile.read(count)

    def _serve(self, method):
        raw_body = self._read_body() if method == "POST" else b""
        status, body = self.server.app.handle(
            method, self.path, self.headers.get("Authorization"),
            self.headers.get("Idempotency-Key"), raw_body)
        if isinstance(body, HtmlResponse):
            data = body.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)
            return
        data = b""
        if status != 204 and body is not None:
            data = json.dumps(body, ensure_ascii=False,
                              separators=(",", ":")).encode("utf-8")
        self.send_response(status)
        if status != 204:
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        if data:
            self.wfile.write(data)

    def do_GET(self):
        self._serve("GET")

    def do_POST(self):
        self._serve("POST")


class Server(http.server.ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True
    request_queue_size = 128


def main():
    port = int(os.environ.get("PORT", "8000"))
    data_dir = os.environ.get("DATA_DIR", "/data")
    app = App(data_dir)
    server = Server(("0.0.0.0", port), Handler)
    server.app = app
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
