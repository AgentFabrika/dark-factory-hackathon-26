#!/usr/bin/env python3
"""Independent in-memory reference service for Exposure stage 1.

Built strictly from challenges/exposure/spec/stage-1.md for MLProof instrumentation:
- validates the probe harness before the authors' service arrives
- provides an independent starting-policy baseline for quarter-loss comparisons
Not part of the delivery repository. Thread-safe, in-memory only.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

VERSION_RE = re.compile(r"(0|[1-9][0-9]{0,8})\.(0|[1-9][0-9]{0,8})\.(0|[1-9][0-9]{0,8})")
PACKAGE_RE = re.compile(r"[a-z0-9][a-z0-9-]{0,63}")
ID_RE = re.compile(r"[A-Za-z0-9_.:-]{1,64}")


def is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def parse_version(v):
    if not isinstance(v, str):
        return None
    m = VERSION_RE.fullmatch(v)
    if not m:
        return None
    return tuple(int(p) for p in m.groups())


def valid_package(v):
    return isinstance(v, str) and PACKAGE_RE.fullmatch(v) is not None


def valid_id(v):
    return isinstance(v, str) and ID_RE.fullmatch(v) is not None


def inside(ver, ranges):
    at = parse_version(ver)
    for r in ranges:
        intro = r["introduced"]
        fixed = r["fixed"]
        if (intro is None or at >= parse_version(intro)) and (fixed is None or at < parse_version(fixed)):
            return True
    return False


def fix_by_day(opened_day, severity):
    if severity >= 90:
        return opened_day + 7
    if severity >= 70:
        return opened_day + 30
    if severity >= 40:
        return opened_day + 90
    return opened_day + 180


class ApiError(Exception):
    def __init__(self, status, code, message="error"):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


def vfail(msg="validation_failed"):
    return ApiError(422, "validation_failed", msg)


class State:
    def __init__(self):
        self.lock = threading.RLock()
        self.reset_state({
            "teams": [],
            "deployments": [],
            "feed_token": "f",
            "scanner_token": "s",
            "ops_token": "o",
        })

    def reset_state(self, body):
        teams = {}
        current = {}
        ever = set()
        for t in body["teams"]:
            teams[t["team_id"]] = {"team_id": t["team_id"], "token": t["token"]}
            current[t["token"]] = ("team", t["team_id"])
            ever.add(t["token"])
        current[body["feed_token"]] = ("feed", None)
        current[body["scanner_token"]] = ("scanner", None)
        current[body["ops_token"]] = ("ops", None)
        ever.update([body["feed_token"], body["scanner_token"], body["ops_token"]])
        deployments = {}
        for d in body["deployments"]:
            deployments[d["deployment_id"]] = {
                "deployment_id": d["deployment_id"],
                "team_id": d["team_id"],
                "criticality": d["criticality"],
                "windows": list(d["windows"]),
                "packages": {},
                "last_scan_day": None,
            }
        self.teams = teams
        self.deployments = deployments
        self.current_tokens = current
        self.ever_tokens = ever
        self.feed_token = body["feed_token"]
        self.scanner_token = body["scanner_token"]
        self.ops_token = body["ops_token"]
        self.releases = {}       # package -> set(version str)
        self.advisories = {}     # advisory_id -> dict
        self.by_package = {}     # package -> list advisory ids
        self.exposures = {}      # (dep_id, adv_id) -> {package, version, opened_day}
        self.plans = {}          # day -> plan response dict
        self.day = 0
        self.idem = {}           # (scope, key) -> {path, body, status, response}
        self.activity = []

    # ---- validation ---------------------------------------------------------------
    def validate_reset(self, body):
        if not isinstance(body, dict):
            raise vfail()
        if set(body) != {"teams", "deployments", "feed_token", "scanner_token", "ops_token"}:
            raise vfail()
        for k in ("feed_token", "scanner_token", "ops_token"):
            if not isinstance(body[k], str) or not body[k]:
                raise vfail()
        tokens = [body["feed_token"], body["scanner_token"], body["ops_token"]]
        if len(set(tokens)) != 3:
            raise vfail()
        if not isinstance(body["teams"], list) or not isinstance(body["deployments"], list):
            raise vfail()
        team_ids = set()
        for t in body["teams"]:
            if not isinstance(t, dict) or set(t) != {"team_id", "token"}:
                raise vfail()
            if not valid_id(t["team_id"]) or not isinstance(t["token"], str) or not t["token"]:
                raise vfail()
            if t["team_id"] in team_ids or t["token"] in tokens:
                raise vfail()
            team_ids.add(t["team_id"])
            tokens.append(t["token"])
        dep_ids = set()
        for d in body["deployments"]:
            if not isinstance(d, dict) or set(d) != {"deployment_id", "team_id", "criticality", "windows"}:
                raise vfail()
            if not valid_id(d["deployment_id"]) or d["deployment_id"] in dep_ids:
                raise vfail()
            if d["team_id"] not in team_ids:
                raise vfail()
            if not is_int(d["criticality"]) or not (1 <= d["criticality"] <= 5):
                raise vfail()
            w = d["windows"]
            if not isinstance(w, list) or not w:
                raise vfail()
            if not all(is_int(x) and 0 <= x <= 6 for x in w):
                raise vfail()
            if len(set(w)) != len(w):
                raise vfail()
            dep_ids.add(d["deployment_id"])

    def check_day(self, v):
        if not is_int(v) or v < 0:
            raise vfail()

    def validate_ranges(self, ranges):
        if not isinstance(ranges, list) or not (1 <= len(ranges) <= 10):
            raise vfail()
        out = []
        for r in ranges:
            if not isinstance(r, dict) or set(r) != {"introduced", "fixed"}:
                raise vfail()
            intro, fixed = r["introduced"], r["fixed"]
            pi = None if intro is None else parse_version(intro)
            pf = None if fixed is None else parse_version(fixed)
            if intro is not None and pi is None:
                raise vfail()
            if fixed is not None and pf is None:
                raise vfail()
            if pi is not None and pf is not None and not (pi < pf):
                raise vfail()
            out.append(r)
        return out

    # ---- views --------------------------------------------------------------------
    def deployment_view(self, d):
        return {
            "deployment_id": d["deployment_id"],
            "team_id": d["team_id"],
            "criticality": d["criticality"],
            "windows": list(d["windows"]),
            "packages": [{"package": p, "version": d["packages"][p]} for p in sorted(d["packages"])],
            "last_scan_day": d["last_scan_day"],
        }

    def advisory_view(self, a):
        return {
            "advisory_id": a["advisory_id"],
            "package": a["package"],
            "ranges": a["ranges"],
            "severity": a["severity"],
            "likelihood": a["likelihood"],
            "published_day": a["published_day"],
            "exploited_day": a["exploited_day"],
        }

    def exposure_view(self, dep_id, adv_id, e):
        adv = self.advisories[adv_id]
        due = fix_by_day(e["opened_day"], adv["severity"])
        return {
            "deployment_id": dep_id,
            "advisory_id": adv_id,
            "package": e["package"],
            "version": e["version"],
            "opened_day": e["opened_day"],
            "fix_by": due,
            "exploited": adv["exploited_day"] is not None,
            "overdue": self.day > due,
        }

    def weight(self, dep_id, adv_id, e, day=None):
        d = self.deployments[dep_id]
        a = self.advisories[adv_id]
        due = fix_by_day(e["opened_day"], a["severity"])
        when = self.day if day is None else day
        factor = 10 if (a["exploited_day"] is not None and a["exploited_day"] <= when) else 1
        if when > due:
            factor *= 5
        return d["criticality"] * a["severity"] * factor

    def open_exposures_for_packages(self, dep_id, day):
        d = self.deployments[dep_id]
        holding = {}
        for pkg, ver in d["packages"].items():
            for adv_id in self.by_package.get(pkg, ()):
                adv = self.advisories[adv_id]
                if inside(ver, adv["ranges"]):
                    holding[adv_id] = (pkg, ver)
        held = {adv_id: e for (did, adv_id), e in self.exposures.items() if did == dep_id}
        for adv_id in list(held):
            if adv_id not in holding:
                del self.exposures[(dep_id, adv_id)]
        for adv_id, (pkg, ver) in holding.items():
            key = (dep_id, adv_id)
            if key in self.exposures:
                self.exposures[key]["version"] = ver
            else:
                self.exposures[key] = {"package": pkg, "version": ver, "opened_day": day}

    # ---- requests -----------------------------------------------------------------
    def handle(self, method, raw_path, headers, raw_body):
        with self.lock:
            parts = urlsplit(raw_path)
            path = parts.path
            query = parse_qs(parts.query, keep_blank_values=True)
            if method == "GET" and path == "/health":
                return 200, {"ok": True}
            if path.startswith("/_test/"):
                try:
                    return self.handle_test(method, path, raw_body)
                except ApiError as e:
                    return self.err(e)
            try:
                caller = self.authenticate(headers)
                body = None
                if method == "POST":
                    body = self.parse_json(raw_body)
                handler = self.route(method, path, query, caller, headers, body)
                return handler
            except ApiError as e:
                return self.err(e)

    def err(self, e):
        return e.status, {"error": {"code": e.code, "message": e.message}}

    @staticmethod
    def parse_json(raw):
        if not raw:
            raise vfail()
        try:
            return json.loads(raw.decode("utf-8"))
        except Exception:
            raise vfail()

    def authenticate(self, headers):
        auth = headers.get("Authorization")
        if not auth or not isinstance(auth, str) or not auth.startswith("Bearer "):
            raise ApiError(401, "unauthenticated")
        token = auth[len("Bearer "):]
        if token not in self.current_tokens:
            raise ApiError(401, "unauthenticated")
        return self.current_tokens[token]

    @staticmethod
    def need(caller, allowed):
        kind, _ = caller
        if kind not in allowed:
            raise ApiError(403, "forbidden")

    # ---- /_test -------------------------------------------------------------------
    def handle_test(self, method, path, raw_body):
        if method == "POST" and path == "/_test/reset":
            body = self.parse_json(raw_body)
            self.validate_reset(body)
            self.reset_state(body)
            return 204, None
        if method == "GET" and path == "/_test/export":
            payload = {
                "teams": self.teams,
                "deployments": self.deployments,
                "current_tokens": {t: list(v) for t, v in self.current_tokens.items()},
                "ever_tokens": sorted(self.ever_tokens),
                "feed_token": self.feed_token,
                "scanner_token": self.scanner_token,
                "ops_token": self.ops_token,
                "releases": {p: sorted(vs) for p, vs in self.releases.items()},
                "advisories": self.advisories,
                "by_package": self.by_package,
                "exposures": [[d, a, e] for (d, a), e in self.exposures.items()],
                "plans": self.plans,
                "day": self.day,
                "idem": [[list(k), v] for k, v in self.idem.items()],
            }
            blob = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
            doc = {"format": "mlproof-ref-1", "payload": payload,
                   "sha256": hashlib.sha256(blob).hexdigest()}
            return 200, doc
        if method == "POST" and path == "/_test/import":
            body = self.parse_json(raw_body)
            if not isinstance(body, dict) or set(body) != {"format", "payload", "sha256"}:
                raise vfail()
            if body.get("format") != "mlproof-ref-1":
                raise vfail()
            payload = body["payload"]
            blob = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
            if hashlib.sha256(blob).hexdigest() != body["sha256"]:
                raise vfail()
            try:
                self.validate_import(payload)
            except Exception:
                raise vfail()
            self.restore(payload)
            return 204, None
        raise ApiError(404, "not_found")

    def validate_import(self, p):
        if not isinstance(p, dict):
            raise ValueError
        needed = {"teams", "deployments", "current_tokens", "ever_tokens", "feed_token",
                  "scanner_token", "ops_token", "releases", "advisories", "by_package",
                  "exposures", "plans", "day", "idem"}
        if set(p) != needed:
            raise ValueError
        if not is_int(p["day"]) or p["day"] < 0:
            raise ValueError
        for t in p["current_tokens"]:
            if not isinstance(t, str):
                raise ValueError

    def restore(self, p):
        self.teams = p["teams"]
        self.deployments = p["deployments"]
        self.current_tokens = {t: tuple(v) for t, v in p["current_tokens"].items()}
        self.ever_tokens = set(p["ever_tokens"])
        self.feed_token = p["feed_token"]
        self.scanner_token = p["scanner_token"]
        self.ops_token = p["ops_token"]
        self.releases = {pk: set(vs) for pk, vs in p["releases"].items()}
        self.advisories = p["advisories"]
        self.by_package = p["by_package"]
        self.exposures = {(d, a): e for d, a, e in p["exposures"]}
        self.plans = {int(k): v for k, v in p["plans"].items()}
        self.day = p["day"]
        def _scope(x):
            return tuple(x) if isinstance(x, list) else x
        self.idem = {(_scope(k[0]), k[1]): v for k, v in p["idem"]}

    # ---- routes -------------------------------------------------------------------
    def route(self, method, path, query, caller, headers, body):
        if method == "GET":
            if path == "/summary":
                return self.get_summary(caller)
            if path == "/exposures":
                return self.get_exposures(caller, query)
            if path.startswith("/deployments/"):
                return self.get_deployment(caller, path[len("/deployments/"):])
            if path.startswith("/advisories/"):
                return self.get_advisory(caller, path[len("/advisories/"):])
        if method == "POST":
            if path == "/tokens":
                return self.post_tokens(caller, headers, body)
            if path == "/releases":
                return self.post_releases(caller, headers, body)
            if path == "/advisories":
                return self.post_advisories(caller, headers, body)
            if path == "/plans":
                return self.post_plans(caller, headers, body)
            if path.startswith("/advisories/") and path.endswith("/exploited"):
                adv_id = path[len("/advisories/"):-len("/exploited")]
                return self.post_exploited(caller, headers, adv_id, body)
            if path.startswith("/deployments/") and path.endswith("/scans"):
                dep_id = path[len("/deployments/"):-len("/scans")]
                return self.post_scan(caller, headers, dep_id, body)
            if path.startswith("/deployments/") and path.endswith("/changes"):
                dep_id = path[len("/deployments/"):-len("/changes")]
                return self.post_change(caller, headers, dep_id, body)
        raise ApiError(404, "not_found")

    # ---- idempotency + day --------------------------------------------------------
    def idem_step(self, caller, headers, method, path, body):
        key = headers.get("Idempotency-Key")
        if not isinstance(key, str) or not (1 <= len(key) <= 200):
            raise vfail()
        scope = caller
        canon = json.dumps(body, sort_keys=True, separators=(",", ":"))
        record = self.idem.get((scope, key))
        if record is not None:
            if record["path"] == path and record["body"] == canon:
                return record
            raise ApiError(409, "idempotency_key_reuse")
        return {"scope": scope, "key": key, "path": path, "body": canon}

    def commit_idem(self, pending, status, response):
        self.idem[(pending["scope"], pending["key"])] = {
            "path": pending["path"], "body": pending["body"],
            "status": status, "response": response,
        }
        return status, response

    def stale_check(self, body):
        day = body.get("day")
        self.check_day(day)
        if day < self.day:
            raise ApiError(409, "stale_time")
        return day

    def accept_day(self, day):
        if day > self.day:
            self.day = day

    def replay_or_raise(self, record):
        return record["status"], record["response"]

    # ---- token endpoints ----------------------------------------------------------
    def post_tokens(self, caller, headers, body):
        self.need(caller, {"ops"})
        if not isinstance(body, dict):
            raise vfail()
        allowed = {"role", "team_id", "token", "day"}
        if not set(body) <= allowed:
            raise vfail()
        if "day" not in body or "token" not in body:
            raise vfail()
        self.check_day(body["day"])
        token = body["token"]
        if not isinstance(token, str) or not token:
            raise vfail()
        has_role = "role" in body
        has_team = "team_id" in body
        if has_role == has_team:
            raise vfail()
        if has_role:
            if body["role"] not in ("feed", "scanner"):
                raise vfail()
        else:
            if not valid_id(body["team_id"]):
                raise vfail()
        pending = self.idem_step(caller, headers, "POST", "/tokens", body)
        if "status" in pending:
            return self.replay_or_raise(pending)
        try:
            day = self.stale_check(body)
            if has_team and body["team_id"] not in self.teams:
                raise ApiError(404, "not_found")
            if token in self.ever_tokens:
                raise ApiError(409, "token_taken")
            # mutate
            self.ever_tokens.add(token)
            if has_role:
                role = body["role"]
                if role == "feed":
                    old = self.feed_token
                    self.feed_token = token
                    new_caller = ("feed", None)
                else:
                    old = self.scanner_token
                    self.scanner_token = token
                    new_caller = ("scanner", None)
                self.current_tokens.pop(old, None)
                self.current_tokens[token] = new_caller
                resp = {"token": {"role": role, "day": day}}
            else:
                team_id = body["team_id"]
                old = self.teams[team_id]["token"]
                self.teams[team_id]["token"] = token
                self.current_tokens.pop(old, None)
                self.current_tokens[token] = ("team", team_id)
                resp = {"token": {"team_id": team_id, "day": day}}
            self.accept_day(day)
            return self.commit_idem(pending, 200, resp)
        except ApiError as e:
            return self.commit_idem(pending, e.status, {"error": {"code": e.code, "message": e.message}})

    # ---- releases -----------------------------------------------------------------
    def post_releases(self, caller, headers, body):
        self.need(caller, {"feed"})
        if not isinstance(body, dict) or set(body) != {"package", "version", "day"}:
            raise vfail()
        if not valid_package(body["package"]):
            raise vfail()
        if parse_version(body["version"]) is None:
            raise vfail()
        self.check_day(body["day"])
        pending = self.idem_step(caller, headers, "POST", "/releases", body)
        if "status" in pending:
            return self.replay_or_raise(pending)
        try:
            day = self.stale_check(body)
            pkg, ver = body["package"], body["version"]
            if ver in self.releases.get(pkg, set()):
                raise ApiError(409, "already_released")
            self.releases.setdefault(pkg, set()).add(ver)
            self.accept_day(day)
            resp = {"release": {"package": pkg, "version": ver, "day": day}}
            return self.commit_idem(pending, 201, resp)
        except ApiError as e:
            return self.commit_idem(pending, e.status, {"error": {"code": e.code, "message": e.message}})

    # ---- advisories ---------------------------------------------------------------
    def post_advisories(self, caller, headers, body):
        self.need(caller, {"feed"})
        if not isinstance(body, dict) or set(body) != {"advisory_id", "package", "ranges",
                                                       "severity", "likelihood", "day"}:
            raise vfail()
        if not valid_id(body["advisory_id"]) or not valid_package(body["package"]):
            raise vfail()
        self.validate_ranges(body["ranges"])
        if not is_int(body["severity"]) or not (0 <= body["severity"] <= 100):
            raise vfail()
        if not is_int(body["likelihood"]) or not (0 <= body["likelihood"] <= 1000):
            raise vfail()
        self.check_day(body["day"])
        pending = self.idem_step(caller, headers, "POST", "/advisories", body)
        if "status" in pending:
            return self.replay_or_raise(pending)
        try:
            day = self.stale_check(body)
            adv_id = body["advisory_id"]
            if adv_id in self.advisories:
                raise ApiError(409, "already_exists")
            adv = {
                "advisory_id": adv_id, "package": body["package"], "ranges": body["ranges"],
                "severity": body["severity"], "likelihood": body["likelihood"],
                "published_day": day, "exploited_day": None,
            }
            self.advisories[adv_id] = adv
            self.by_package.setdefault(body["package"], []).append(adv_id)
            for dep_id in list(self.deployments):
                self.open_exposures_for_packages(dep_id, day)
            self.accept_day(day)
            return self.commit_idem(pending, 201, {"advisory": self.advisory_view(adv)})
        except ApiError as e:
            return self.commit_idem(pending, e.status, {"error": {"code": e.code, "message": e.message}})

    def get_advisory(self, caller, adv_id):
        self.need(caller, {"ops"})
        if adv_id not in self.advisories:
            raise ApiError(404, "not_found")
        return 200, {"advisory": self.advisory_view(self.advisories[adv_id])}

    def post_exploited(self, caller, headers, adv_id, body):
        self.need(caller, {"feed"})
        if not valid_id(adv_id) or adv_id not in self.advisories:
            raise ApiError(404, "not_found")
        if not isinstance(body, dict) or set(body) != {"day"}:
            raise vfail()
        self.check_day(body["day"])
        pending = self.idem_step(caller, headers, "POST", f"/advisories/{adv_id}/exploited", body)
        if "status" in pending:
            return self.replay_or_raise(pending)
        try:
            day = self.stale_check(body)
            adv = self.advisories[adv_id]
            if adv["exploited_day"] is not None:
                raise ApiError(409, "already_exploited")
            adv["exploited_day"] = day
            self.accept_day(day)
            return self.commit_idem(pending, 200, {"advisory": self.advisory_view(adv)})
        except ApiError as e:
            return self.commit_idem(pending, e.status, {"error": {"code": e.code, "message": e.message}})

    # ---- deployments --------------------------------------------------------------
    def get_deployment(self, caller, dep_id):
        kind, team_id = caller
        if kind not in ("team", "ops"):
            raise ApiError(403, "forbidden")
        d = self.deployments.get(dep_id)
        if d is None or (kind == "team" and d["team_id"] != team_id):
            raise ApiError(404, "not_found")
        return 200, {"deployment": self.deployment_view(d)}

    def post_scan(self, caller, headers, dep_id, body):
        self.need(caller, {"scanner"})
        if not valid_id(dep_id) or dep_id not in self.deployments:
            raise ApiError(404, "not_found")
        if not isinstance(body, dict) or set(body) != {"day", "packages"}:
            raise vfail()
        self.check_day(body["day"])
        packages = body["packages"]
        if not isinstance(packages, list):
            raise vfail()
        seen = set()
        parsed = {}
        for item in packages:
            if not isinstance(item, dict) or set(item) != {"package", "version"}:
                raise vfail()
            if not valid_package(item["package"]) or parse_version(item["version"]) is None:
                raise vfail()
            if item["package"] in seen:
                raise vfail()
            seen.add(item["package"])
            parsed[item["package"]] = item["version"]
        pending = self.idem_step(caller, headers, "POST", f"/deployments/{dep_id}/scans", body)
        if "status" in pending:
            return self.replay_or_raise(pending)
        try:
            day = self.stale_check(body)
            for pkg, ver in parsed.items():
                if ver not in self.releases.get(pkg, set()):
                    raise ApiError(409, "unknown_release")
            d = self.deployments[dep_id]
            d["packages"] = parsed
            d["last_scan_day"] = day
            self.open_exposures_for_packages(dep_id, day)
            self.accept_day(day)
            return self.commit_idem(pending, 200, {"deployment": self.deployment_view(d)})
        except ApiError as e:
            return self.commit_idem(pending, e.status, {"error": {"code": e.code, "message": e.message}})

    def post_change(self, caller, headers, dep_id, body):
        self.need(caller, {"ops"})
        if not valid_id(dep_id) or dep_id not in self.deployments:
            raise ApiError(404, "not_found")
        if not isinstance(body, dict):
            raise vfail()
        if not set(body) <= {"day", "criticality", "windows"}:
            raise vfail()
        if "day" not in body:
            raise vfail()
        if "criticality" not in body and "windows" not in body:
            raise vfail()
        self.check_day(body["day"])
        if "criticality" in body:
            if not is_int(body["criticality"]) or not (1 <= body["criticality"] <= 5):
                raise vfail()
        if "windows" in body:
            w = body["windows"]
            if not isinstance(w, list) or not w or not all(is_int(x) and 0 <= x <= 6 for x in w) \
                    or len(set(w)) != len(w):
                raise vfail()
        pending = self.idem_step(caller, headers, "POST", f"/deployments/{dep_id}/changes", body)
        if "status" in pending:
            return self.replay_or_raise(pending)
        try:
            day = self.stale_check(body)
            d = self.deployments[dep_id]
            if "criticality" in body:
                d["criticality"] = body["criticality"]
            if "windows" in body:
                d["windows"] = list(body["windows"])
            self.accept_day(day)
            return self.commit_idem(pending, 200, {"deployment": self.deployment_view(d)})
        except ApiError as e:
            return self.commit_idem(pending, e.status, {"error": {"code": e.code, "message": e.message}})

    # ---- exposures/summary --------------------------------------------------------
    def get_exposures(self, caller, query):
        kind, team_id = caller
        if kind not in ("team", "ops"):
            raise ApiError(403, "forbidden")
        limit = 100
        after = None
        dep_filter = None
        if "limit" in query:
            vals = query["limit"]
            if len(vals) != 1 or not re.fullmatch(r"[0-9]{1,4}", vals[0]):
                raise vfail()
            limit = int(vals[0])
            if not (1 <= limit <= 500):
                raise vfail()
        if "after" in query:
            vals = query["after"]
            if len(vals) != 1:
                raise vfail()
            a = vals[0]
            if a.count("/") != 1:
                raise vfail()
            ad, aa = a.split("/")
            if not valid_id(ad) or not valid_id(aa):
                raise vfail()
            after = (ad, aa)
        if "deployment_id" in query:
            vals = query["deployment_id"]
            if len(vals) != 1:
                raise vfail()
            dep_filter = vals[0]
            if not valid_id(dep_filter) or dep_filter not in self.deployments:
                raise ApiError(404, "not_found")
            if kind == "team" and self.deployments[dep_filter]["team_id"] != team_id:
                raise ApiError(404, "not_found")
        rows = []
        for (dep_id, adv_id), e in self.exposures.items():
            d = self.deployments[dep_id]
            if kind == "team" and d["team_id"] != team_id:
                continue
            if dep_filter is not None and dep_id != dep_filter:
                continue
            rows.append((dep_id, adv_id, self.exposure_view(dep_id, adv_id, e)))
        rows.sort(key=lambda r: (r[0], r[1]))
        if after is not None:
            rows = [r for r in rows if (r[0], r[1]) > after]
        has_more = len(rows) > limit
        rows = rows[:limit]
        return 200, {"exposures": [r[2] for r in rows], "has_more": has_more}

    def get_summary(self, caller):
        self.need(caller, {"ops"})
        overdue = exploited = risk = 0
        for (dep_id, adv_id), e in self.exposures.items():
            view = self.exposure_view(dep_id, adv_id, e)
            overdue += int(view["overdue"])
            exploited += int(view["exploited"])
            risk += self.weight(dep_id, adv_id, e)
        return 200, {
            "day": self.day,
            "open_exposures": len(self.exposures),
            "overdue": overdue,
            "exploited_open": exploited,
            "risk": risk,
        }

    # ---- plans --------------------------------------------------------------------
    def post_plans(self, caller, headers, body):
        self.need(caller, {"ops"})
        if not isinstance(body, dict) or set(body) != {"day", "slots"}:
            raise vfail()
        self.check_day(body["day"])
        if not is_int(body["slots"]) or not (0 <= body["slots"] <= 1000):
            raise vfail()
        pending = self.idem_step(caller, headers, "POST", "/plans", body)
        if "status" in pending:
            return self.replay_or_raise(pending)
        try:
            day = self.stale_check(body)
            if day in self.plans:
                raise ApiError(409, "already_planned")
            plan = self.make_plan(day, body["slots"])
            self.plans[day] = plan
            self.accept_day(day)
            return self.commit_idem(pending, 201, plan)
        except ApiError as e:
            return self.commit_idem(pending, e.status, {"error": {"code": e.code, "message": e.message}})

    def make_plan(self, day, slots):
        candidates = []
        for (dep_id, adv_id), e in self.exposures.items():
            d = self.deployments[dep_id]
            if day % 7 not in d["windows"]:
                continue
            adv = self.advisories[adv_id]
            running_v = parse_version(e["version"])
            closers = [v for v in self.releases.get(e["package"], set())
                       if parse_version(v) > running_v and not inside(v, adv["ranges"])]
            if not closers:
                continue
            candidates.append((dep_id, adv_id, e, adv, self.weight(dep_id, adv_id, e, day)))
        candidates.sort(key=lambda c: (-c[4], c[0], c[1]))
        upgrades = []
        used_pairs = set()
        for dep_id, adv_id, e, adv, _w in candidates:
            if len(upgrades) >= slots:
                break
            pair = (dep_id, e["package"])
            if pair in used_pairs:
                continue
            running_v = parse_version(e["version"])
            closers = sorted((parse_version(v), v) for v in self.releases.get(e["package"], set())
                             if parse_version(v) > running_v and not inside(v, adv["ranges"]))
            if not closers:
                continue
            used_pairs.add(pair)
            upgrades.append({"deployment_id": dep_id, "package": e["package"], "version": closers[0][1]})
        return {"plan": {"day": day, "slots": slots, "upgrades": upgrades}}


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    disable_nagle_algorithm = True
    server_version = "mlproof-ref/1"

    def log_message(self, fmt, *args):
        pass

    def _handle(self, method):
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b""
        state = self.server.state
        status, body = state.handle(method, self.path, self.headers, raw)
        if status == 204:
            self.send_response(204)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        data = json.dumps(body, separators=(",", ":")).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self._handle("GET")

    def do_POST(self):
        self._handle("POST")


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 18081
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.daemon_threads = True
    server.state = State()
    print(f"listening on {port}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
