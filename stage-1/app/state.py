"""Core state model, validation and request handling for Exposure stage 1."""

import bisect
import copy
import hashlib
import json
import re
import threading

from . import config
from .errors import ApiError
from .persistence import Store
from .policy_runner import (PlanContext, PolicyRunner, build_snapshot,
                            compute_reference_plan, _advisory_view,
                            validate_policy_result)
from .versions import in_ranges, parse_ranges, parse_version

ID_RE = re.compile(r"[A-Za-z0-9_.:-]{1,64}")
PACKAGE_RE = re.compile(r"[a-z0-9][a-z0-9-]{0,63}")

STATE_KEYS = (
    "accepted_day", "teams", "feed_token", "scanner_token", "ops_token",
    "used_tokens", "deployments", "releases", "advisories", "scans", "changes",
    "token_rotations", "exposures", "plans", "idempotency",
)

EXPORT_KEYS = {"format", "version", "state", "checksum"}

IDEMPOTENT_ROUTES = {"tokens", "releases", "advisories", "exploited", "scans",
                     "changes", "plans"}

PUBLIC_ROUTES = {"health", "reset", "export", "import"}

ALLOWED = {
    "tokens": {"ops"},
    "releases": {"feed"},
    "advisories": {"feed"},
    "exploited": {"feed"},
    "scans": {"scanner"},
    "get_deployment": {"team", "ops"},
    "changes": {"ops"},
    "get_advisory": {"ops"},
    "exposures": {"team", "ops"},
    "plans": {"ops"},
    "summary": {"ops"},
}

_EXACT_ROUTES = {
    ("GET", "/health"): "health",
    ("POST", "/_test/reset"): "reset",
    ("GET", "/_test/export"): "export",
    ("POST", "/_test/import"): "import",
    ("POST", "/tokens"): "tokens",
    ("POST", "/releases"): "releases",
    ("POST", "/advisories"): "advisories",
    ("GET", "/exposures"): "exposures",
    ("POST", "/plans"): "plans",
    ("GET", "/summary"): "summary",
}


def canonical_json(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def match_route(method, path):
    name = _EXACT_ROUTES.get((method, path))
    if name is not None:
        return name, {}
    segments = path.split("/")
    if len(segments) == 4 and segments[0] == "" and segments[1] == "advisories" \
            and segments[3] == "exploited" and method == "POST" and segments[2]:
        return "exploited", {"advisory_id": segments[2]}
    if len(segments) == 3 and segments[0] == "" and segments[1] == "advisories" \
            and method == "GET" and segments[2]:
        return "get_advisory", {"advisory_id": segments[2]}
    if len(segments) == 4 and segments[0] == "" and segments[1] == "deployments" \
            and segments[2]:
        if method == "POST" and segments[3] == "scans":
            return "scans", {"deployment_id": segments[2]}
        if method == "POST" and segments[3] == "changes":
            return "changes", {"deployment_id": segments[2]}
    if len(segments) == 3 and segments[0] == "" and segments[1] == "deployments" \
            and method == "GET" and segments[2]:
        return "get_deployment", {"deployment_id": segments[2]}
    return None, {}


# ---- validators ------------------------------------------------------------------------

def validation_failed(message="validation failed"):
    raise ApiError(422, "validation_failed", message)


def _is_int(value):
    return type(value) is int


def _check_object(value, required, optional=()):
    if type(value) is not dict:
        validation_failed("expected an object")
    keys = set(value.keys())
    allowed = set(required) | set(optional)
    if not set(required).issubset(keys) or not keys.issubset(allowed):
        validation_failed("unexpected or missing field")


def _check_id(value):
    if type(value) is not str or ID_RE.fullmatch(value) is None:
        validation_failed("invalid id")


def _check_package(value):
    if type(value) is not str or PACKAGE_RE.fullmatch(value) is None:
        validation_failed("invalid package name")


def _check_version(value):
    if parse_version(value) is None:
        validation_failed("invalid version")


def _check_day(value):
    if not _is_int(value) or value < 0:
        validation_failed("invalid day")


def _check_int_range(value, low, high):
    if not _is_int(value) or value < low or value > high:
        validation_failed("value out of range")


def _check_windows(value):
    if type(value) is not list or not value:
        validation_failed("invalid windows")
    seen = set()
    for item in value:
        if not _is_int(item) or item < 0 or item > 6 or item in seen:
            validation_failed("invalid windows")
        seen.add(item)


def _check_ranges(value):
    if type(value) is not list or not (1 <= len(value) <= 10):
        validation_failed("invalid ranges")
    out = []
    for item in value:
        _check_object(item, ("introduced", "fixed"))
        intro = item["introduced"]
        fixed = item["fixed"]
        if intro is not None:
            _check_version(intro)
        if fixed is not None:
            _check_version(fixed)
        if intro is not None and fixed is not None:
            if not (parse_version(intro) < parse_version(fixed)):
                validation_failed("introduced must be older than fixed")
        out.append({"introduced": intro, "fixed": fixed})
    return out


def _check_packages_list(value):
    if type(value) is not list:
        validation_failed("packages must be a list")
    seen = set()
    out = []
    for item in value:
        _check_object(item, ("package", "version"))
        _check_package(item["package"])
        _check_version(item["version"])
        if item["package"] in seen:
            validation_failed("duplicate package")
        seen.add(item["package"])
        out.append({"package": item["package"], "version": item["version"]})
    return out


def _check_token_value(value):
    if type(value) is not str or len(value) == 0:
        validation_failed("invalid token")


def validate_body(route, body):
    if route == "releases":
        _check_object(body, ("package", "version", "day"))
        _check_package(body["package"])
        _check_version(body["version"])
        _check_day(body["day"])
    elif route == "advisories":
        _check_object(body, ("advisory_id", "package", "ranges", "severity",
                             "likelihood", "day"))
        _check_id(body["advisory_id"])
        _check_package(body["package"])
        _check_ranges(body["ranges"])
        _check_int_range(body["severity"], 0, 100)
        _check_int_range(body["likelihood"], 0, 1000)
        _check_day(body["day"])
    elif route == "exploited":
        _check_object(body, ("day",))
        _check_day(body["day"])
    elif route == "scans":
        _check_object(body, ("day", "packages"))
        _check_day(body["day"])
        _check_packages_list(body["packages"])
    elif route == "changes":
        _check_object(body, ("day",), ("criticality", "windows"))
        _check_day(body["day"])
        if "criticality" not in body and "windows" not in body:
            validation_failed("a change needs criticality or windows")
        if "criticality" in body:
            _check_int_range(body["criticality"], 1, 5)
        if "windows" in body:
            _check_windows(body["windows"])
    elif route == "tokens":
        _check_object(body, ("token", "day"), ("role", "team_id"))
        _check_token_value(body["token"])
        _check_day(body["day"])
        has_role = "role" in body
        has_team = "team_id" in body
        if has_role == has_team:
            validation_failed("name exactly one of role or team_id")
        if has_role:
            if body["role"] not in ("feed", "scanner"):
                validation_failed("invalid role")
        else:
            _check_id(body["team_id"])
    elif route == "plans":
        _check_object(body, ("day", "slots"))
        _check_day(body["day"])
        _check_int_range(body["slots"], 0, 1000)


def _parse_json(raw):
    if raw is None:
        raw = b""
    try:
        text = raw.decode("utf-8")
        value = json.loads(
            text,
            parse_constant=lambda _x: (_ for _ in ()).throw(ValueError("constant")),
        )
    except Exception:
        validation_failed("malformed JSON")
    if type(value) is not dict:
        validation_failed("body must be a JSON object")
    return value


def _parse_query(query):
    from urllib.parse import parse_qs
    parsed = parse_qs(query, keep_blank_values=True)
    out = {}
    for key, values in parsed.items():
        if key not in ("deployment_id", "limit", "after"):
            validation_failed("unknown query parameter")
        if len(values) != 1:
            validation_failed("repeated query parameter")
        out[key] = values[0]
    if "limit" in out:
        raw_limit = out["limit"]
        if re.fullmatch(r"[0-9]+", raw_limit) is None:
            validation_failed("invalid limit")
        limit = int(raw_limit)
        if limit < 1 or limit > 500:
            validation_failed("invalid limit")
        out["limit"] = limit
    else:
        out["limit"] = 100
    if "after" in out:
        raw_after = out["after"]
        parts = raw_after.split("/")
        if len(parts) != 2 or ID_RE.fullmatch(parts[0]) is None \
                or ID_RE.fullmatch(parts[1]) is None:
            validation_failed("invalid after")
        out["after"] = (parts[0], parts[1])
    return out


# ---- state snapshots (reset / export / import) -----------------------------------------

def _empty_state_dict():
    return {
        "accepted_day": 0,
        "teams": [],
        "feed_token": "",
        "scanner_token": "",
        "ops_token": "",
        "used_tokens": [],
        "deployments": [],
        "releases": [],
        "advisories": [],
        "scans": [],
        "changes": [],
        "token_rotations": [],
        "exposures": [],
        "plans": [],
        "idempotency": [],
    }


def validate_reset_body(body):
    _check_object(body, ("teams", "deployments", "feed_token", "scanner_token",
                         "ops_token"))
    teams = body["teams"]
    if type(teams) is not list:
        validation_failed("teams must be a list")
    team_rows = []
    team_ids = set()
    tokens = set()
    for item in teams:
        _check_object(item, ("team_id", "token"))
        _check_id(item["team_id"])
        _check_token_value(item["token"])
        if item["team_id"] in team_ids or item["token"] in tokens:
            validation_failed("duplicate team id or token")
        team_ids.add(item["team_id"])
        tokens.add(item["token"])
        team_rows.append({"team_id": item["team_id"], "token": item["token"]})
    feed_token = body["feed_token"]
    scanner_token = body["scanner_token"]
    ops_token = body["ops_token"]
    for token in (feed_token, scanner_token, ops_token):
        _check_token_value(token)
        if token in tokens:
            validation_failed("duplicate token")
        tokens.add(token)
    deployments = body["deployments"]
    if type(deployments) is not list:
        validation_failed("deployments must be a list")
    dep_rows = []
    dep_ids = set()
    for item in deployments:
        _check_object(item, ("deployment_id", "team_id", "criticality", "windows"))
        _check_id(item["deployment_id"])
        _check_id(item["team_id"])
        if item["team_id"] not in team_ids:
            validation_failed("unknown team in deployment")
        _check_int_range(item["criticality"], 1, 5)
        _check_windows(item["windows"])
        if item["deployment_id"] in dep_ids:
            validation_failed("duplicate deployment id")
        dep_ids.add(item["deployment_id"])
        dep_rows.append({
            "deployment_id": item["deployment_id"],
            "team_id": item["team_id"],
            "criticality": item["criticality"],
            "windows": list(item["windows"]),
            "packages": [],
            "last_scan_day": None,
        })
    state = _empty_state_dict()
    state["teams"] = team_rows
    state["feed_token"] = feed_token
    state["scanner_token"] = scanner_token
    state["ops_token"] = ops_token
    state["used_tokens"] = sorted(tokens)
    state["deployments"] = dep_rows
    return state


def validate_state_dict(sd):
    if type(sd) is not dict:
        validation_failed("invalid state document")
    _check_object(sd, STATE_KEYS)
    accepted_day = sd["accepted_day"]
    _check_day(accepted_day)

    teams = sd["teams"]
    if type(teams) is not list:
        validation_failed("invalid teams")
    team_rows = []
    team_ids = set()
    tokens = set()
    for item in teams:
        _check_object(item, ("team_id", "token"))
        _check_id(item["team_id"])
        _check_token_value(item["token"])
        if item["team_id"] in team_ids or item["token"] in tokens:
            validation_failed("duplicate team or token")
        team_ids.add(item["team_id"])
        tokens.add(item["token"])
        team_rows.append({"team_id": item["team_id"], "token": item["token"]})
    feed_token = sd["feed_token"]
    scanner_token = sd["scanner_token"]
    ops_token = sd["ops_token"]
    for token in (feed_token, scanner_token, ops_token):
        _check_token_value(token)
        if token in tokens:
            validation_failed("duplicate token")
        tokens.add(token)

    used_tokens = sd["used_tokens"]
    if type(used_tokens) is not list:
        validation_failed("invalid used_tokens")
    used_set = set()
    for token in used_tokens:
        _check_token_value(token)
        if token in used_set:
            validation_failed("duplicate used token")
        used_set.add(token)
    if not tokens.issubset(used_set):
        validation_failed("current tokens missing from used_tokens")

    deployments = sd["deployments"]
    if type(deployments) is not list:
        validation_failed("invalid deployments")
    dep_rows = []
    dep_ids = set()
    for item in deployments:
        _check_object(item, ("deployment_id", "team_id", "criticality", "windows",
                             "packages", "last_scan_day"))
        _check_id(item["deployment_id"])
        if item["deployment_id"] in dep_ids:
            validation_failed("duplicate deployment")
        dep_ids.add(item["deployment_id"])
        if type(item["team_id"]) is not str or item["team_id"] not in team_ids:
            validation_failed("unknown team in deployment")
        _check_int_range(item["criticality"], 1, 5)
        _check_windows(item["windows"])
        packages = _check_packages_list(item["packages"])
        if type(packages) is not list:
            validation_failed("invalid packages")
        pkg_names = [p["package"] for p in packages]
        if pkg_names != sorted(pkg_names):
            validation_failed("packages not sorted")
        last_scan_day = item["last_scan_day"]
        if last_scan_day is not None:
            _check_day(last_scan_day)
        dep_rows.append({
            "deployment_id": item["deployment_id"],
            "team_id": item["team_id"],
            "criticality": item["criticality"],
            "windows": list(item["windows"]),
            "packages": packages,
            "last_scan_day": last_scan_day,
        })

    releases = sd["releases"]
    if type(releases) is not list:
        validation_failed("invalid releases")
    release_rows = []
    release_seen = set()
    for item in releases:
        _check_object(item, ("package", "version", "day"))
        _check_package(item["package"])
        _check_version(item["version"])
        _check_day(item["day"])
        key = (item["package"], item["version"])
        if key in release_seen:
            validation_failed("duplicate release")
        release_seen.add(key)
        release_rows.append({"package": item["package"], "version": item["version"],
                             "day": item["day"]})

    advisories = sd["advisories"]
    if type(advisories) is not list:
        validation_failed("invalid advisories")
    advisory_rows = []
    advisory_ids = set()
    for item in advisories:
        _check_object(item, ("advisory_id", "package", "ranges", "severity",
                             "likelihood", "published_day", "exploited_day"))
        _check_id(item["advisory_id"])
        if item["advisory_id"] in advisory_ids:
            validation_failed("duplicate advisory")
        advisory_ids.add(item["advisory_id"])
        _check_package(item["package"])
        ranges = _check_ranges(item["ranges"])
        _check_int_range(item["severity"], 0, 100)
        _check_int_range(item["likelihood"], 0, 1000)
        _check_day(item["published_day"])
        exploited_day = item["exploited_day"]
        if exploited_day is not None:
            _check_day(exploited_day)
        advisory_rows.append({
            "advisory_id": item["advisory_id"],
            "package": item["package"],
            "ranges": ranges,
            "severity": item["severity"],
            "likelihood": item["likelihood"],
            "published_day": item["published_day"],
            "exploited_day": exploited_day,
        })

    scans = sd["scans"]
    if type(scans) is not list:
        validation_failed("invalid scans")
    scan_rows = []
    for item in scans:
        _check_object(item, ("deployment_id", "day", "packages"))
        if type(item["deployment_id"]) is not str or item["deployment_id"] not in dep_ids:
            validation_failed("unknown deployment in scan")
        _check_day(item["day"])
        scan_rows.append({
            "deployment_id": item["deployment_id"],
            "day": item["day"],
            "packages": _check_packages_list(item["packages"]),
        })

    changes = sd["changes"]
    if type(changes) is not list:
        validation_failed("invalid changes")
    change_rows = []
    for item in changes:
        _check_object(item, ("deployment_id", "day"), ("criticality", "windows"))
        if type(item["deployment_id"]) is not str or item["deployment_id"] not in dep_ids:
            validation_failed("unknown deployment in change")
        _check_day(item["day"])
        if "criticality" not in item and "windows" not in item:
            validation_failed("empty change")
        row = {"deployment_id": item["deployment_id"], "day": item["day"]}
        if "criticality" in item:
            _check_int_range(item["criticality"], 1, 5)
            row["criticality"] = item["criticality"]
        if "windows" in item:
            _check_windows(item["windows"])
            row["windows"] = list(item["windows"])
        change_rows.append(row)

    rotations = sd["token_rotations"]
    if type(rotations) is not list:
        validation_failed("invalid token_rotations")
    rotation_rows = []
    for item in rotations:
        _check_object(item, ("token", "day"), ("role", "team_id"))
        _check_token_value(item["token"])
        _check_day(item["day"])
        has_role = "role" in item
        has_team = "team_id" in item
        if has_role == has_team:
            validation_failed("invalid token rotation")
        if has_role:
            if item["role"] not in ("feed", "scanner"):
                validation_failed("invalid role")
            rotation_rows.append({"role": item["role"], "token": item["token"],
                                  "day": item["day"]})
        else:
            _check_id(item["team_id"])
            if item["team_id"] not in team_ids:
                validation_failed("unknown team in rotation")
            rotation_rows.append({"team_id": item["team_id"], "token": item["token"],
                                  "day": item["day"]})

    exposures = sd["exposures"]
    if type(exposures) is not list:
        validation_failed("invalid exposures")
    exposure_rows = []
    for item in exposures:
        _check_object(item, ("deployment_id", "advisory_id", "package", "version",
                             "opened_day", "fix_by", "closed_day"))
        if type(item["deployment_id"]) is not str or item["deployment_id"] not in dep_ids:
            validation_failed("unknown deployment in exposure")
        if type(item["advisory_id"]) is not str \
                or item["advisory_id"] not in advisory_ids:
            validation_failed("unknown advisory in exposure")
        _check_package(item["package"])
        _check_version(item["version"])
        _check_day(item["opened_day"])
        _check_day(item["fix_by"])
        closed_day = item["closed_day"]
        if closed_day is not None:
            _check_day(closed_day)
        exposure_rows.append({
            "deployment_id": item["deployment_id"],
            "advisory_id": item["advisory_id"],
            "package": item["package"],
            "version": item["version"],
            "opened_day": item["opened_day"],
            "fix_by": item["fix_by"],
            "closed_day": closed_day,
        })

    plans = sd["plans"]
    if type(plans) is not list:
        validation_failed("invalid plans")
    plan_rows = []
    plan_days = set()
    for item in plans:
        _check_object(item, ("day", "slots", "upgrades"))
        _check_day(item["day"])
        if item["day"] in plan_days:
            validation_failed("duplicate plan day")
        plan_days.add(item["day"])
        _check_int_range(item["slots"], 0, 1000)
        upgrades = item["upgrades"]
        if type(upgrades) is not list or len(upgrades) > item["slots"]:
            validation_failed("invalid plan upgrades")
        upgrade_rows = []
        pairs = set()
        for upgrade in upgrades:
            _check_object(upgrade, ("deployment_id", "package", "version"))
            if type(upgrade["deployment_id"]) is not str \
                    or upgrade["deployment_id"] not in dep_ids:
                validation_failed("unknown deployment in plan")
            _check_package(upgrade["package"])
            _check_version(upgrade["version"])
            pair = (upgrade["deployment_id"], upgrade["package"])
            if pair in pairs:
                validation_failed("duplicate plan pair")
            pairs.add(pair)
            upgrade_rows.append({"deployment_id": upgrade["deployment_id"],
                                 "package": upgrade["package"],
                                 "version": upgrade["version"]})
        plan_rows.append({"day": item["day"], "slots": item["slots"],
                          "upgrades": upgrade_rows})

    idempotency = sd["idempotency"]
    if type(idempotency) is not list:
        validation_failed("invalid idempotency")
    idem_rows = []
    seen_keys = set()
    for item in idempotency:
        _check_object(item, ("caller", "key", "path", "body_canon", "status", "body"))
        if type(item["caller"]) is not str or not item["caller"]:
            validation_failed("invalid caller")
        if type(item["key"]) is not str or not item["key"]:
            validation_failed("invalid key")
        if type(item["path"]) is not str:
            validation_failed("invalid path")
        if type(item["body_canon"]) is not str:
            validation_failed("invalid body_canon")
        if not _is_int(item["status"]):
            validation_failed("invalid status")
        if type(item["body"]) is not dict:
            validation_failed("invalid response body")
        key = (item["caller"], item["key"])
        if key in seen_keys:
            validation_failed("duplicate idempotency record")
        seen_keys.add(key)
        idem_rows.append({
            "caller": item["caller"],
            "key": item["key"],
            "path": item["path"],
            "body_canon": item["body_canon"],
            "status": item["status"],
            "body": item["body"],
        })

    return {
        "accepted_day": accepted_day,
        "teams": team_rows,
        "feed_token": feed_token,
        "scanner_token": scanner_token,
        "ops_token": ops_token,
        "used_tokens": sorted(used_set),
        "deployments": dep_rows,
        "releases": release_rows,
        "advisories": advisory_rows,
        "scans": scan_rows,
        "changes": change_rows,
        "token_rotations": rotation_rows,
        "exposures": exposure_rows,
        "plans": plan_rows,
        "idempotency": idem_rows,
    }


def validate_import_document(doc):
    if type(doc) is not dict:
        validation_failed("invalid export document")
    if set(doc.keys()) != EXPORT_KEYS:
        validation_failed("not an export document")
    if doc.get("format") != "exposure.stage1.export" or doc.get("version") != 1:
        validation_failed("not an export document")
    state = doc.get("state")
    if type(state) is not dict:
        validation_failed("invalid export state")
    checksum = doc.get("checksum")
    if type(checksum) is not str:
        validation_failed("invalid checksum")
    expected = hashlib.sha256(canonical_json(state).encode("utf-8")).hexdigest()
    if checksum != expected:
        validation_failed("checksum mismatch")
    return validate_state_dict(state)


# ---- the service -----------------------------------------------------------------------

def _caller_str(caller):
    if caller[0] == "team":
        return f"team:{caller[1]}"
    return caller[0]


class Service:
    def __init__(self, data_dir):
        self.lock = threading.RLock()
        self.store = Store(data_dir)
        self.policy_runner = PolicyRunner()
        self._blank()
        state_dict, records = self.store.load()
        if state_dict is not None:
            try:
                normalized = validate_state_dict(state_dict)
            except ApiError:
                normalized = _empty_state_dict()
            self._load_state_dict(normalized)
        for record in records:
            try:
                self._apply_record(record)
            except Exception:
                break

    # -- basic internals --

    def _blank(self):
        self.accepted_day = 0
        self.teams = {}
        self.feed_token = ""
        self.scanner_token = ""
        self.ops_token = ""
        self.used_tokens = set()
        self.token_to_caller = {}
        self.deployments = {}
        self.releases = []
        self.release_set = set()
        self.versions_sorted = {}
        self.advisories = {}
        self.ranges_parsed = {}
        self.advisories_by_pkg = {}
        self.scans = []
        self.changes = []
        self.rotations = []
        self.exposures_all = []
        self.exposures_open = {}
        self.open_by_dep = {}
        self.plans = {}
        self.plans_list = []
        self.idempotency = {}
        self._sorted_cache = None
        self._parsed_cache = {}

    def _parsed(self, text):
        result = self._parsed_cache.get(text)
        if result is None:
            result = parse_version(text)
            self._parsed_cache[text] = result
        return result

    def _load_state_dict(self, sd):
        self._blank()
        self.accepted_day = sd["accepted_day"]
        for row in sd["teams"]:
            self.teams[row["team_id"]] = row["token"]
            self.token_to_caller[row["token"]] = ("team", row["team_id"])
        self.feed_token = sd["feed_token"]
        self.scanner_token = sd["scanner_token"]
        self.ops_token = sd["ops_token"]
        self.token_to_caller[self.feed_token] = ("feed", None)
        self.token_to_caller[self.scanner_token] = ("scanner", None)
        self.token_to_caller[self.ops_token] = ("ops", None)
        self.used_tokens = set(sd["used_tokens"])
        for row in sd["deployments"]:
            self.deployments[row["deployment_id"]] = {
                "deployment_id": row["deployment_id"],
                "team_id": row["team_id"],
                "criticality": row["criticality"],
                "windows": list(row["windows"]),
                "packages": {p["package"]: p["version"] for p in row["packages"]},
                "last_scan_day": row["last_scan_day"],
            }
        self.releases = [dict(row) for row in sd["releases"]]
        self.release_set = set()
        for row in self.releases:
            key = (row["package"], row["version"])
            self.release_set.add(key)
            self.versions_sorted.setdefault(row["package"], []).append(
                (parse_version(row["version"]), row["version"]))
        for package in self.versions_sorted:
            self.versions_sorted[package].sort(key=lambda pair: pair[0])
        for row in sd["advisories"]:
            record = {
                "advisory_id": row["advisory_id"],
                "package": row["package"],
                "ranges": [{"introduced": r["introduced"], "fixed": r["fixed"]}
                           for r in row["ranges"]],
                "severity": row["severity"],
                "likelihood": row["likelihood"],
                "published_day": row["published_day"],
                "exploited_day": row["exploited_day"],
            }
            self.advisories[record["advisory_id"]] = record
            self.ranges_parsed[record["advisory_id"]] = parse_ranges(record["ranges"])
            self.advisories_by_pkg.setdefault(record["package"], []).append(
                record["advisory_id"])
        self.scans = [{"deployment_id": row["deployment_id"], "day": row["day"],
                       "packages": [dict(p) for p in row["packages"]]}
                      for row in sd["scans"]]
        self.changes = []
        for row in sd["changes"]:
            item = {"deployment_id": row["deployment_id"], "day": row["day"]}
            if "criticality" in row:
                item["criticality"] = row["criticality"]
            if "windows" in row:
                item["windows"] = list(row["windows"])
            self.changes.append(item)
        self.rotations = [dict(row) for row in sd["token_rotations"]]
        for row in sd["exposures"]:
            record = dict(row)
            self.exposures_all.append(record)
            if record["closed_day"] is None:
                key = (record["deployment_id"], record["advisory_id"])
                self.exposures_open[key] = record
                self.open_by_dep.setdefault(record["deployment_id"], set()).add(
                    record["advisory_id"])
        for row in sd["plans"]:
            record = {
                "day": row["day"],
                "slots": row["slots"],
                "upgrades": [dict(u) for u in row["upgrades"]],
            }
            self.plans[record["day"]] = record
            self.plans_list.append(record)
        for row in sd["idempotency"]:
            self.idempotency[(row["caller"], row["key"])] = {
                "path": row["path"],
                "body_canon": row["body_canon"],
                "status": row["status"],
                "body": copy.deepcopy(row["body"]),
            }
        self._sorted_cache = None

    def export_state_dict(self):
        teams = [{"team_id": tid, "token": self.teams[tid]}
                 for tid in sorted(self.teams)]
        deployments = []
        for dep_id in sorted(self.deployments):
            dep = self.deployments[dep_id]
            deployments.append({
                "deployment_id": dep["deployment_id"],
                "team_id": dep["team_id"],
                "criticality": dep["criticality"],
                "windows": list(dep["windows"]),
                "packages": [{"package": p, "version": dep["packages"][p]}
                             for p in sorted(dep["packages"])],
                "last_scan_day": dep["last_scan_day"],
            })
        releases = sorted(
            [dict(row) for row in self.releases],
            key=lambda row: (row["package"], parse_version(row["version"]), row["day"]),
        )
        advisories = [_advisory_view(self.advisories[aid])
                      for aid in sorted(self.advisories)]
        exposures = []
        for row in sorted(
                self.exposures_all,
                key=lambda e: (e["deployment_id"], e["advisory_id"], e["opened_day"],
                               -1 if e["closed_day"] is None else e["closed_day"])):
            exposures.append({
                "deployment_id": row["deployment_id"],
                "advisory_id": row["advisory_id"],
                "package": row["package"],
                "version": row["version"],
                "opened_day": row["opened_day"],
                "fix_by": row["fix_by"],
                "closed_day": row["closed_day"],
            })
        plans = [{"day": rec["day"], "slots": rec["slots"],
                  "upgrades": [dict(u) for u in rec["upgrades"]]}
                 for rec in sorted(self.plans_list, key=lambda r: r["day"])]
        idem = []
        for (caller, key) in sorted(self.idempotency):
            rec = self.idempotency[(caller, key)]
            idem.append({
                "caller": caller,
                "key": key,
                "path": rec["path"],
                "body_canon": rec["body_canon"],
                "status": rec["status"],
                "body": copy.deepcopy(rec["body"]),
            })
        return {
            "accepted_day": self.accepted_day,
            "teams": teams,
            "feed_token": self.feed_token,
            "scanner_token": self.scanner_token,
            "ops_token": self.ops_token,
            "used_tokens": sorted(self.used_tokens),
            "deployments": deployments,
            "releases": releases,
            "advisories": advisories,
            "scans": copy.deepcopy(self.scans),
            "changes": copy.deepcopy(self.changes),
            "token_rotations": copy.deepcopy(self.rotations),
            "exposures": exposures,
            "plans": plans,
            "idempotency": idem,
        }

    def export_document(self):
        state = self.export_state_dict()
        checksum = hashlib.sha256(canonical_json(state).encode("utf-8")).hexdigest()
        return {
            "format": "exposure.stage1.export",
            "version": 1,
            "state": state,
            "checksum": checksum,
        }

    def _replace_state(self, state_dict):
        self.store.save_snapshot(state_dict)
        self._load_state_dict(state_dict)

    # -- WAL replay / commit --

    def _apply_record(self, record):
        op = record.get("op")
        if op:
            self._apply_op(op)
        idem = record.get("idem")
        if idem:
            self._apply_idem(idem)

    def _apply_idem(self, idem):
        self.idempotency[(idem["caller"], idem["key"])] = {
            "path": idem["path"],
            "body_canon": idem["body_canon"],
            "status": idem["status"],
            "body": copy.deepcopy(idem["body"]),
        }

    def _apply_op(self, op):
        kind = op["kind"]
        if kind == "release":
            self._add_release(op["release"])
        elif kind == "advisory":
            self._add_advisory(copy.deepcopy(op["advisory"]))
        elif kind == "exploited":
            self.advisories[op["advisory_id"]]["exploited_day"] = op["day"]
        elif kind == "scan":
            self._do_scan(op["deployment_id"], op["day"], op["packages"])
        elif kind == "change":
            self._do_change(op["change"])
        elif kind == "token":
            self._do_token(op["rotation"])
        elif kind == "plan":
            self._add_plan(copy.deepcopy(op["plan"]))
        if op["day"] > self.accepted_day:
            self.accepted_day = op["day"]

    # -- low-level mutations --

    @staticmethod
    def _delta(severity):
        if severity >= 90:
            return 7
        if severity >= 70:
            return 30
        if severity >= 40:
            return 90
        return 180

    def _add_release(self, record):
        self.releases.append({"package": record["package"], "version": record["version"],
                              "day": record["day"]})
        self.release_set.add((record["package"], record["version"]))
        pair = (parse_version(record["version"]), record["version"])
        version_list = self.versions_sorted.setdefault(record["package"], [])
        bisect.insort(version_list, pair)

    def _open_exposure(self, dep_id, adv_id, package, version, day, severity):
        record = {
            "deployment_id": dep_id,
            "advisory_id": adv_id,
            "package": package,
            "version": version,
            "opened_day": day,
            "fix_by": day + self._delta(severity),
            "closed_day": None,
        }
        self.exposures_all.append(record)
        self.exposures_open[(dep_id, adv_id)] = record
        self.open_by_dep.setdefault(dep_id, set()).add(adv_id)
        self._sorted_cache = None

    def _add_advisory(self, advisory):
        self.advisories[advisory["advisory_id"]] = advisory
        self.ranges_parsed[advisory["advisory_id"]] = parse_ranges(advisory["ranges"])
        self.advisories_by_pkg.setdefault(advisory["package"], []).append(
            advisory["advisory_id"])
        package = advisory["package"]
        parsed_ranges = self.ranges_parsed[advisory["advisory_id"]]
        for dep_id in sorted(self.deployments):
            dep = self.deployments[dep_id]
            version_text = dep["packages"].get(package)
            if version_text is None:
                continue
            if in_ranges(self._parsed(version_text), parsed_ranges):
                self._open_exposure(dep_id, advisory["advisory_id"], package,
                                    version_text, advisory["published_day"],
                                    advisory["severity"])

    def _do_scan(self, dep_id, day, packages):
        dep = self.deployments[dep_id]
        new_packages = {}
        history_packages = []
        for item in packages:
            new_packages[item["package"]] = item["version"]
            history_packages.append({"package": item["package"], "version": item["version"]})
        dep["packages"] = new_packages
        dep["last_scan_day"] = day
        self.scans.append({"deployment_id": dep_id, "day": day,
                           "packages": history_packages})
        exposed = {}
        for package, version_text in new_packages.items():
            parsed = self._parsed(version_text)
            for adv_id in self.advisories_by_pkg.get(package, ()):
                if in_ranges(parsed, self.ranges_parsed[adv_id]):
                    exposed[adv_id] = (package, version_text)
        current = self.open_by_dep.get(dep_id)
        if current:
            for adv_id in list(current):
                if adv_id not in exposed:
                    record = self.exposures_open.pop((dep_id, adv_id))
                    record["closed_day"] = day
                    current.discard(adv_id)
                    self._sorted_cache = None
            if not current:
                self.open_by_dep.pop(dep_id, None)
        for adv_id, (package, version_text) in exposed.items():
            key = (dep_id, adv_id)
            record = self.exposures_open.get(key)
            if record is not None:
                record["version"] = version_text
            else:
                self._open_exposure(dep_id, adv_id, package, version_text, day,
                                    self.advisories[adv_id]["severity"])

    def _do_change(self, change_record):
        dep_id = change_record["deployment_id"]
        dep = self.deployments[dep_id]
        if "criticality" in change_record:
            dep["criticality"] = change_record["criticality"]
        if "windows" in change_record:
            dep["windows"] = list(change_record["windows"])
        stored = {"deployment_id": dep_id, "day": change_record["day"]}
        if "criticality" in change_record:
            stored["criticality"] = change_record["criticality"]
        if "windows" in change_record:
            stored["windows"] = list(change_record["windows"])
        self.changes.append(stored)

    def _do_token(self, rotation):
        new_token = rotation["token"]
        if "role" in rotation:
            role = rotation["role"]
            old_token = self.feed_token if role == "feed" else self.scanner_token
            if role == "feed":
                self.feed_token = new_token
            else:
                self.scanner_token = new_token
            self.token_to_caller[new_token] = (role, None)
        else:
            team_id = rotation["team_id"]
            old_token = self.teams[team_id]
            self.teams[team_id] = new_token
            self.token_to_caller[new_token] = ("team", team_id)
        self.token_to_caller.pop(old_token, None)
        self.used_tokens.add(new_token)
        stored = {"token": new_token, "day": rotation["day"]}
        if "role" in rotation:
            stored["role"] = rotation["role"]
        else:
            stored["team_id"] = rotation["team_id"]
        self.rotations.append(stored)

    def _add_plan(self, plan):
        record = {"day": plan["day"], "slots": plan["slots"],
                  "upgrades": [dict(u) for u in plan["upgrades"]]}
        self.plans[record["day"]] = record
        self.plans_list.append(record)

    # -- views --

    def _deployment_view(self, dep_id):
        dep = self.deployments[dep_id]
        return {
            "deployment_id": dep["deployment_id"],
            "team_id": dep["team_id"],
            "criticality": dep["criticality"],
            "windows": list(dep["windows"]),
            "packages": [{"package": p, "version": dep["packages"][p]}
                         for p in sorted(dep["packages"])],
            "last_scan_day": dep["last_scan_day"],
        }

    def _sorted_open_keys(self):
        if self._sorted_cache is None:
            self._sorted_cache = sorted(self.exposures_open.keys())
        return self._sorted_cache

    # -- operations --

    def _choose_plan(self, day, slots):
        switch = getattr(config, "POLICY_SWITCH", "reference")
        if switch == "optimized":
            try:
                snapshot = build_snapshot(self, day, slots)
                result = self.policy_runner.call(snapshot)
                context = PlanContext(self, day)
                if validate_policy_result(self, result, day, slots, context):
                    return [{"deployment_id": u["deployment_id"],
                             "package": u["package"],
                             "version": u["version"]} for u in result]
            except Exception:
                pass
        context = PlanContext(self, day)
        return compute_reference_plan(self, day, slots, context)

    def _op(self, route, params, body, query, caller):
        if route == "releases":
            package = body["package"]
            version = body["version"]
            day = body["day"]
            if (package, version) in self.release_set:
                raise ApiError(409, "already_released", "release already published")
            record = {"package": package, "version": version, "day": day}
            self._add_release(record)
            return 201, {"release": {"package": package, "version": version, "day": day}}, \
                {"kind": "release", "day": day, "release": record}

        if route == "advisories":
            adv_id = body["advisory_id"]
            day = body["day"]
            if adv_id in self.advisories:
                raise ApiError(409, "already_exists", "advisory already exists")
            advisory = {
                "advisory_id": adv_id,
                "package": body["package"],
                "ranges": [{"introduced": r["introduced"], "fixed": r["fixed"]}
                           for r in body["ranges"]],
                "severity": body["severity"],
                "likelihood": body["likelihood"],
                "published_day": day,
                "exploited_day": None,
            }
            self._add_advisory(advisory)
            return 201, {"advisory": _advisory_view(advisory)}, \
                {"kind": "advisory", "day": day, "advisory": copy.deepcopy(advisory)}

        if route == "exploited":
            adv_id = params["advisory_id"]
            advisory = self.advisories[adv_id]
            day = body["day"]
            if advisory["exploited_day"] is not None:
                raise ApiError(409, "already_exploited", "advisory already exploited")
            advisory["exploited_day"] = day
            return 200, {"advisory": _advisory_view(advisory)}, \
                {"kind": "exploited", "day": day, "advisory_id": adv_id}

        if route == "scans":
            dep_id = params["deployment_id"]
            day = body["day"]
            packages = body["packages"]
            for item in packages:
                if (item["package"], item["version"]) not in self.release_set:
                    raise ApiError(409, "unknown_release", "package version not released")
            history = [{"package": p["package"], "version": p["version"]} for p in packages]
            self._do_scan(dep_id, day, history)
            return 200, {"deployment": self._deployment_view(dep_id)}, \
                {"kind": "scan", "day": day, "deployment_id": dep_id,
                 "packages": copy.deepcopy(history)}

        if route == "changes":
            dep_id = params["deployment_id"]
            day = body["day"]
            change_record = {"deployment_id": dep_id, "day": day}
            if "criticality" in body:
                change_record["criticality"] = body["criticality"]
            if "windows" in body:
                change_record["windows"] = list(body["windows"])
            self._do_change(change_record)
            return 200, {"deployment": self._deployment_view(dep_id)}, \
                {"kind": "change", "day": day, "change": copy.deepcopy(change_record)}

        if route == "tokens":
            day = body["day"]
            new_token = body["token"]
            if "role" in body:
                role = body["role"]
                if new_token in self.used_tokens:
                    raise ApiError(409, "token_taken", "token already used")
                rotation = {"role": role, "token": new_token, "day": day}
                self._do_token(rotation)
                return 200, {"token": {"role": role, "day": day}}, \
                    {"kind": "token", "day": day, "rotation": rotation}
            team_id = body["team_id"]
            if team_id not in self.teams:
                raise ApiError(404, "not_found", "unknown team")
            if new_token in self.used_tokens:
                raise ApiError(409, "token_taken", "token already used")
            rotation = {"team_id": team_id, "token": new_token, "day": day}
            self._do_token(rotation)
            return 200, {"token": {"team_id": team_id, "day": day}}, \
                {"kind": "token", "day": day, "rotation": rotation}

        if route == "plans":
            day = body["day"]
            slots = body["slots"]
            if day in self.plans:
                raise ApiError(409, "already_planned", "plan already exists for day")
            upgrades = self._choose_plan(day, slots)
            plan = {"day": day, "slots": slots, "upgrades": upgrades}
            self._add_plan(plan)
            return 201, {"plan": {"day": day, "slots": slots,
                                  "upgrades": [dict(u) for u in upgrades]}}, \
                {"kind": "plan", "day": day, "plan": copy.deepcopy(plan)}

        if route == "get_deployment":
            return 200, {"deployment": self._deployment_view(params["deployment_id"])}, None

        if route == "get_advisory":
            return 200, {"advisory": _advisory_view(self.advisories[params["advisory_id"]])}, None

        if route == "exposures":
            return self._op_exposures(query, caller)

        if route == "summary":
            return self._op_summary()

        raise ApiError(404, "not_found", "unknown endpoint")

    def _op_exposures(self, query, caller):
        dep_filter = query.get("deployment_id")
        if dep_filter is not None:
            dep = self.deployments.get(dep_filter)
            if dep is None:
                raise ApiError(404, "not_found", "unknown deployment")
            if caller[0] == "team" and dep["team_id"] != caller[1]:
                raise ApiError(404, "not_found", "unknown deployment")
        limit = query.get("limit", 100)
        after = query.get("after")
        if dep_filter is not None:
            keys = sorted((dep_filter, aid)
                          for aid in self.open_by_dep.get(dep_filter, ()))
        elif caller[0] == "team":
            team_id = caller[1]
            keys = []
            for dep_id, dep in self.deployments.items():
                if dep["team_id"] == team_id:
                    for aid in self.open_by_dep.get(dep_id, ()):
                        keys.append((dep_id, aid))
            keys.sort()
        else:
            keys = self._sorted_open_keys()
        if after is not None:
            index = bisect.bisect_right(keys, after)
            keys = keys[index:]
        page = keys[:limit]
        has_more = len(keys) > limit
        day = self.accepted_day
        rows = []
        for key in page:
            exp = self.exposures_open[key]
            advisory = self.advisories[exp["advisory_id"]]
            rows.append({
                "deployment_id": exp["deployment_id"],
                "advisory_id": exp["advisory_id"],
                "package": exp["package"],
                "version": exp["version"],
                "opened_day": exp["opened_day"],
                "fix_by": exp["fix_by"],
                "exploited": advisory["exploited_day"] is not None,
                "overdue": day > exp["fix_by"],
            })
        return 200, {"exposures": rows, "has_more": has_more}, None

    def _op_summary(self):
        day = self.accepted_day
        open_count = len(self.exposures_open)
        overdue = 0
        exploited_open = 0
        risk = 0
        for exp in self.exposures_open.values():
            advisory = self.advisories[exp["advisory_id"]]
            exploited = advisory["exploited_day"] is not None
            is_overdue = day > exp["fix_by"]
            if exploited:
                exploited_open += 1
            if is_overdue:
                overdue += 1
            criticality = self.deployments[exp["deployment_id"]]["criticality"]
            risk += (criticality * advisory["severity"]
                     * (10 if exploited else 1) * (5 if is_overdue else 1))
        return 200, {"day": day, "open_exposures": open_count, "overdue": overdue,
                     "exploited_open": exploited_open, "risk": risk}, None

    # -- request entry point --

    def handle(self, method, path, query, headers, raw_body):
        with self.lock:
            return self._handle_locked(method, path, query, headers, raw_body)

    def _handle_locked(self, method, path, query, headers, raw_body):
        route, params = match_route(method, path)
        if route in PUBLIC_ROUTES:
            try:
                if route == "health":
                    return 200, {"status": "ok"}
                if route == "reset":
                    body = _parse_json(raw_body)
                    state_dict = validate_reset_body(body)
                    self._replace_state(state_dict)
                    return 204, None
                if route == "export":
                    return 200, self.export_document()
                if route == "import":
                    body = _parse_json(raw_body)
                    state_dict = validate_import_document(body)
                    self._replace_state(state_dict)
                    return 204, None
            except ApiError as exc:
                return exc.status, exc.body()
            except Exception:
                return 500, {"error": {"code": "internal_error",
                                       "message": "internal error"}}
        try:
            caller = self._authenticate(headers)
            if route is None:
                raise ApiError(404, "not_found", "unknown endpoint")
            kind = caller[0]
            if kind not in ALLOWED[route]:
                raise ApiError(403, "forbidden", "caller may not make this call")
            # ids in the path
            if "deployment_id" in params:
                dep = self.deployments.get(params["deployment_id"])
                if dep is None:
                    raise ApiError(404, "not_found", "unknown deployment")
                if kind == "team" and dep["team_id"] != caller[1]:
                    raise ApiError(404, "not_found", "unknown deployment")
            if "advisory_id" in params:
                if params["advisory_id"] not in self.advisories:
                    raise ApiError(404, "not_found", "unknown advisory")
            # body / query validation
            body = None
            key = None
            canon = None
            query_data = None
            if method == "POST":
                body = _parse_json(raw_body)
                validate_body(route, body)
                if route in IDEMPOTENT_ROUTES:
                    raw_key = headers.get("Idempotency-Key")
                    if type(raw_key) is not str or not (1 <= len(raw_key) <= 200):
                        raise validation_failed("invalid Idempotency-Key")
                    key = raw_key
                    canon = canonical_json(body)
            else:
                if route == "exposures":
                    query_data = _parse_query(query)
            caller_id = _caller_str(caller)
            # repeated key
            if route in IDEMPOTENT_ROUTES:
                existing = self.idempotency.get((caller_id, key))
                if existing is not None:
                    if existing["path"] != path or existing["body_canon"] != canon:
                        raise ApiError(409, "idempotency_key_reuse",
                                       "idempotency key reused with another request")
                    return existing["status"], copy.deepcopy(existing["body"])
            try:
                if route in IDEMPOTENT_ROUTES and body["day"] < self.accepted_day:
                    raise ApiError(409, "stale_time", "day is lower than accepted day")
                status, response, op = self._op(route, params, body, query_data, caller)
            except ApiError as exc:
                if route in IDEMPOTENT_ROUTES:
                    idem = {
                        "caller": caller_id,
                        "key": key,
                        "path": path,
                        "body_canon": canon,
                        "status": exc.status,
                        "body": exc.body(),
                    }
                    self._apply_idem(idem)
                    self.store.append({"op": None, "idem": idem})
                return exc.status, exc.body()
            if op is not None and body is not None:
                day = body.get("day")
                if _is_int(day) and day > self.accepted_day:
                    self.accepted_day = day
            idem = None
            if route in IDEMPOTENT_ROUTES:
                idem = {
                    "caller": caller_id,
                    "key": key,
                    "path": path,
                    "body_canon": canon,
                    "status": status,
                    "body": copy.deepcopy(response),
                }
                self._apply_idem(idem)
            if op is not None or idem is not None:
                self.store.append({"op": op, "idem": idem})
                if self.store.wal_size() > Store.COMPACT_BYTES:
                    self.store.save_snapshot(self.export_state_dict())
            return status, response
        except ApiError as exc:
            return exc.status, exc.body()
        except Exception:
            return 500, {"error": {"code": "internal_error", "message": "internal error"}}

    def _authenticate(self, headers):
        auth = headers.get("Authorization")
        if type(auth) is not str:
            raise ApiError(401, "unauthenticated", "missing token")
        parts = auth.split(" ", 1)
        if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1]:
            raise ApiError(401, "unauthenticated", "missing token")
        caller = self.token_to_caller.get(parts[1])
        if caller is None:
            raise ApiError(401, "unauthenticated", "unknown token")
        return caller
