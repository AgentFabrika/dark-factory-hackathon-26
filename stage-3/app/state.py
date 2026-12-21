"""Stage-2 state model, validation and request handling for Exposure."""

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
                            _requires_copy, validate_policy_result)
from .versions import (ECOSYSTEM_SET, in_ranges, parse_ranges, version_order)

ID_RE = re.compile(r"[A-Za-z0-9_.:-]{1,64}")
PACKAGE_RE = re.compile(r"[a-z0-9][a-z0-9-]{0,63}")

STATE2_KEYS = (
    "accepted_day", "teams", "feed_token", "scanner_token", "ops_token",
    "used_tokens", "deployments", "releases", "advisories", "scans", "changes",
    "token_rotations", "yanks", "freezes", "exposures", "plans", "idempotency",
)

STATE_KEYS = STATE2_KEYS + ("as_of_min", "as_of_base", "as_of_history")

S1_STATE_KEYS = (
    "accepted_day", "teams", "feed_token", "scanner_token", "ops_token",
    "used_tokens", "deployments", "releases", "advisories", "scans", "changes",
    "token_rotations", "exposures", "plans", "idempotency",
)

EXPORT_KEYS = {"format", "version", "state", "checksum"}

IDEMPOTENT_ROUTES = {"tokens", "releases", "advisories", "exploited", "scans",
                     "changes", "plans", "yanks", "freezes"}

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
    "yanks": {"feed"},
    "freezes": {"team", "ops"},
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
    ("POST", "/yanks"): "yanks",
    ("POST", "/freezes"): "freezes",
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


def _check_ecosystem(value):
    if type(value) is not str or value not in ECOSYSTEM_SET:
        validation_failed("invalid ecosystem")


def _ecosystem_of(obj):
    if "ecosystem" in obj:
        _check_ecosystem(obj["ecosystem"])
        return obj["ecosystem"]
    return "plain"


def _check_version(value, ecosystem):
    if version_order(ecosystem, value) is None:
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


def _check_ranges(value, ecosystem):
    if type(value) is not list or not (1 <= len(value) <= 10):
        validation_failed("invalid ranges")
    out = []
    for item in value:
        _check_object(item, ("introduced", "fixed"))
        intro = item["introduced"]
        fixed = item["fixed"]
        if intro is not None:
            _check_version(intro, ecosystem)
        if fixed is not None:
            _check_version(fixed, ecosystem)
        if intro is not None and fixed is not None:
            if not (version_order(ecosystem, intro) < version_order(ecosystem, fixed)):
                validation_failed("introduced must be older than fixed")
        out.append({"introduced": intro, "fixed": fixed})
    return out


def _check_packages_list(value):
    if type(value) is not list:
        validation_failed("packages must be a list")
    seen = set()
    out = []
    for item in value:
        _check_object(item, ("package", "version"), ("ecosystem",))
        ecosystem = _ecosystem_of(item)
        _check_package(item["package"])
        _check_version(item["version"], ecosystem)
        key = (ecosystem, item["package"])
        if key in seen:
            validation_failed("duplicate package")
        seen.add(key)
        out.append({"ecosystem": ecosystem, "package": item["package"],
                    "version": item["version"]})
    return out


def _check_token_value(value):
    if type(value) is not str or len(value) == 0:
        validation_failed("invalid token")


def _check_requires(value, ecosystem, own_package):
    """Validate and normalize a release's `requires` list."""
    if type(value) is not list or len(value) > 10:
        validation_failed("invalid requires")
    out = []
    seen = set()
    for item in value:
        _check_object(item, ("package", "range"))
        _check_package(item["package"])
        if item["package"] == own_package:
            validation_failed("a release cannot require itself")
        if item["package"] in seen:
            validation_failed("duplicate requirement package")
        seen.add(item["package"])
        parsed = _check_ranges([item["range"]], ecosystem)
        out.append({"package": item["package"], "range": parsed[0]})
    return out


def validate_body(route, body):
    if route == "releases":
        _check_object(body, ("package", "version", "day"), ("ecosystem", "requires"))
        ecosystem = _ecosystem_of(body)
        _check_package(body["package"])
        _check_version(body["version"], ecosystem)
        _check_day(body["day"])
        if "requires" in body:
            _check_requires(body["requires"], ecosystem, body["package"])
    elif route == "advisories":
        _check_object(body, ("advisory_id", "package", "ranges", "severity",
                             "likelihood", "day"), ("ecosystem",))
        ecosystem = _ecosystem_of(body)
        _check_id(body["advisory_id"])
        _check_package(body["package"])
        _check_ranges(body["ranges"], ecosystem)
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
    elif route == "yanks":
        _check_object(body, ("package", "version", "day"), ("ecosystem",))
        ecosystem = _ecosystem_of(body)
        _check_package(body["package"])
        _check_version(body["version"], ecosystem)
        _check_day(body["day"])
    elif route == "freezes":
        _check_object(body, ("deployment_id", "from", "until", "day"))
        _check_id(body["deployment_id"])
        _check_day(body["day"])
        _check_day(body["from"])
        _check_day(body["until"])
        if body["from"] < body["day"] or body["until"] < body["from"]:
            validation_failed("invalid freeze interval")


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


def _parse_day_param(raw):
    if re.fullmatch(r"[0-9]+", raw) is None:
        validation_failed("invalid as_of")
    return int(raw)


def _parse_exposures_query(query, accepted_day, as_of_min):
    from urllib.parse import parse_qs
    parsed = parse_qs(query, keep_blank_values=True)
    out = {}
    for key, values in parsed.items():
        if key not in ("deployment_id", "limit", "after", "ecosystem", "as_of"):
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
    if "as_of" in out:
        as_of = _parse_day_param(out["as_of"])
        if as_of < as_of_min or as_of > accepted_day:
            validation_failed("invalid as_of")
        out["as_of"] = as_of
    if "ecosystem" in out:
        if out["ecosystem"] not in ECOSYSTEM_SET:
            validation_failed("invalid ecosystem")
    return out


def _parse_as_of_only_query(query, accepted_day, as_of_min):
    from urllib.parse import parse_qs
    parsed = parse_qs(query, keep_blank_values=True)
    out = {"as_of": None}
    for key, values in parsed.items():
        if key != "as_of":
            validation_failed("unknown query parameter")
        if len(values) != 1:
            validation_failed("repeated query parameter")
        as_of = _parse_day_param(values[0])
        if as_of < as_of_min or as_of > accepted_day:
            validation_failed("invalid as_of")
        out["as_of"] = as_of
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
        "yanks": [],
        "freezes": [],
        "exposures": [],
        "plans": [],
        "idempotency": [],
        "as_of_min": 0,
        "as_of_base": {},
        "as_of_history": [],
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
    state["as_of_min"] = 0
    state["as_of_base"] = {
        row["deployment_id"]: {"criticality": row["criticality"],
                               "windows": list(row["windows"])}
        for row in dep_rows
    }
    state["as_of_history"] = []
    return state


def _validate_teams_and_tokens(sd):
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
    return team_rows, team_ids, feed_token, scanner_token, ops_token, used_set


def _validate_rotations(rotations, team_ids):
    if type(rotations) is not list:
        validation_failed("invalid token_rotations")
    rows = []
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
            rows.append({"role": item["role"], "token": item["token"],
                         "day": item["day"]})
        else:
            _check_id(item["team_id"])
            if item["team_id"] not in team_ids:
                validation_failed("unknown team in rotation")
            rows.append({"team_id": item["team_id"], "token": item["token"],
                         "day": item["day"]})
    return rows


def _validate_idempotency(idempotency):
    if type(idempotency) is not list:
        validation_failed("invalid idempotency")
    rows = []
    seen = set()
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
        if key in seen:
            validation_failed("duplicate idempotency record")
        seen.add(key)
        rows.append({"caller": item["caller"], "key": item["key"],
                     "path": item["path"], "body_canon": item["body_canon"],
                     "status": item["status"], "body": item["body"]})
    return rows


def validate_state2_state_dict(sd):
    """Validate and normalize a stage-2 state document."""
    if type(sd) is not dict:
        validation_failed("invalid state document")
    _check_object(sd, STATE2_KEYS)
    accepted_day = sd["accepted_day"]
    _check_day(accepted_day)
    team_rows, team_ids, feed_token, scanner_token, ops_token, used_set = \
        _validate_teams_and_tokens(sd)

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
        keys = [(p["ecosystem"], p["package"]) for p in packages]
        if keys != sorted(keys):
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
    release_lookup = {}
    for item in releases:
        _check_object(item, ("ecosystem", "package", "version", "day", "yanked_day"))
        _check_ecosystem(item["ecosystem"])
        _check_package(item["package"])
        _check_version(item["version"], item["ecosystem"])
        _check_day(item["day"])
        yanked_day = item["yanked_day"]
        if yanked_day is not None:
            _check_day(yanked_day)
        order_value = version_order(item["ecosystem"], item["version"])
        key = (item["ecosystem"], item["package"])
        lookup = release_lookup.setdefault(key, {})
        if order_value in lookup:
            validation_failed("duplicate release")
        row = {"ecosystem": item["ecosystem"], "package": item["package"],
               "version": item["version"], "day": item["day"],
               "yanked_day": yanked_day}
        lookup[order_value] = row
        release_rows.append(row)

    advisories = sd["advisories"]
    if type(advisories) is not list:
        validation_failed("invalid advisories")
    advisory_rows = []
    advisory_ids = set()
    advisory_info = {}
    for item in advisories:
        _check_object(item, ("advisory_id", "ecosystem", "package", "ranges",
                             "severity", "likelihood", "published_day",
                             "exploited_day"))
        _check_id(item["advisory_id"])
        if item["advisory_id"] in advisory_ids:
            validation_failed("duplicate advisory")
        advisory_ids.add(item["advisory_id"])
        _check_ecosystem(item["ecosystem"])
        _check_package(item["package"])
        ranges = _check_ranges(item["ranges"], item["ecosystem"])
        _check_int_range(item["severity"], 0, 100)
        _check_int_range(item["likelihood"], 0, 1000)
        _check_day(item["published_day"])
        exploited_day = item["exploited_day"]
        if exploited_day is not None:
            _check_day(exploited_day)
        row = {
            "advisory_id": item["advisory_id"],
            "ecosystem": item["ecosystem"],
            "package": item["package"],
            "ranges": ranges,
            "severity": item["severity"],
            "likelihood": item["likelihood"],
            "published_day": item["published_day"],
            "exploited_day": exploited_day,
        }
        advisory_info[row["advisory_id"]] = (row["ecosystem"], row["package"])
        advisory_rows.append(row)

    scans = sd["scans"]
    if type(scans) is not list:
        validation_failed("invalid scans")
    scan_rows = []
    for item in scans:
        _check_object(item, ("deployment_id", "day", "packages"))
        if type(item["deployment_id"]) is not str or item["deployment_id"] not in dep_ids:
            validation_failed("unknown deployment in scan")
        _check_day(item["day"])
        scan_rows.append({"deployment_id": item["deployment_id"],
                          "day": item["day"],
                          "packages": _check_packages_list(item["packages"])})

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

    rotation_rows = _validate_rotations(sd["token_rotations"], team_ids)

    yanks = sd["yanks"]
    if type(yanks) is not list:
        validation_failed("invalid yanks")
    yank_rows = []
    for item in yanks:
        _check_object(item, ("ecosystem", "package", "version", "day"))
        _check_ecosystem(item["ecosystem"])
        _check_package(item["package"])
        _check_version(item["version"], item["ecosystem"])
        _check_day(item["day"])
        key = (item["ecosystem"], item["package"])
        order_value = version_order(item["ecosystem"], item["version"])
        entry = release_lookup.get(key, {}).get(order_value)
        if entry is None or entry["yanked_day"] is None:
            validation_failed("yank without yanked release")
        yank_rows.append({"ecosystem": item["ecosystem"], "package": item["package"],
                          "version": item["version"], "day": item["day"]})

    freezes = sd["freezes"]
    if type(freezes) is not list:
        validation_failed("invalid freezes")
    freeze_rows = []
    for item in freezes:
        _check_object(item, ("deployment_id", "from", "until", "day"))
        if type(item["deployment_id"]) is not str or item["deployment_id"] not in dep_ids:
            validation_failed("unknown deployment in freeze")
        _check_day(item["day"])
        _check_day(item["from"])
        _check_day(item["until"])
        if item["from"] < item["day"] or item["until"] < item["from"]:
            validation_failed("invalid freeze interval")
        freeze_rows.append({"deployment_id": item["deployment_id"],
                            "from": item["from"], "until": item["until"],
                            "day": item["day"]})

    exposures = sd["exposures"]
    if type(exposures) is not list:
        validation_failed("invalid exposures")
    exposure_rows = []
    for item in exposures:
        _check_object(item, ("deployment_id", "advisory_id", "ecosystem", "package",
                             "version", "opened_day", "fix_by", "closed_day"))
        if type(item["deployment_id"]) is not str or item["deployment_id"] not in dep_ids:
            validation_failed("unknown deployment in exposure")
        if type(item["advisory_id"]) is not str \
                or item["advisory_id"] not in advisory_ids:
            validation_failed("unknown advisory in exposure")
        _check_ecosystem(item["ecosystem"])
        _check_package(item["package"])
        _check_version(item["version"], item["ecosystem"])
        _check_day(item["opened_day"])
        _check_day(item["fix_by"])
        closed_day = item["closed_day"]
        if closed_day is not None:
            _check_day(closed_day)
        if (item["ecosystem"], item["package"]) != advisory_info[item["advisory_id"]]:
            validation_failed("exposure package does not match advisory")
        exposure_rows.append({
            "deployment_id": item["deployment_id"],
            "advisory_id": item["advisory_id"],
            "ecosystem": item["ecosystem"],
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
        if type(upgrades) is not list:
            validation_failed("invalid plan upgrades")
        upgrade_rows = []
        pairs = set()
        groups = set()
        plain_count = 0
        for upgrade in upgrades:
            _check_object(upgrade, ("deployment_id", "ecosystem", "package",
                                    "version"))
            if type(upgrade["deployment_id"]) is not str \
                    or upgrade["deployment_id"] not in dep_ids:
                validation_failed("unknown deployment in plan")
            _check_ecosystem(upgrade["ecosystem"])
            _check_package(upgrade["package"])
            _check_version(upgrade["version"], upgrade["ecosystem"])
            pair = (upgrade["deployment_id"], upgrade["ecosystem"], upgrade["package"])
            if pair in pairs:
                validation_failed("duplicate plan pair")
            pairs.add(pair)
            key = (upgrade["ecosystem"], upgrade["package"])
            order_value = version_order(upgrade["ecosystem"], upgrade["version"])
            if order_value not in release_lookup.get(key, {}):
                validation_failed("plan names unreleased version")
            if upgrade["ecosystem"] == "plain":
                plain_count += 1
            else:
                groups.add((upgrade["ecosystem"], upgrade["package"], order_value))
            upgrade_rows.append({"deployment_id": upgrade["deployment_id"],
                                 "ecosystem": upgrade["ecosystem"],
                                 "package": upgrade["package"],
                                 "version": upgrade["version"]})
        if plain_count + len(groups) > item["slots"]:
            validation_failed("plan exceeds slots")
        plan_rows.append({"day": item["day"], "slots": item["slots"],
                          "upgrades": upgrade_rows})

    idem_rows = _validate_idempotency(sd["idempotency"])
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
        "yanks": yank_rows,
        "freezes": freeze_rows,
        "exposures": exposure_rows,
        "plans": plan_rows,
        "idempotency": idem_rows,
    }


def _validate_via_list(value):
    if type(value) is not list:
        validation_failed("invalid via")
    out = []
    for name in value:
        if type(name) is not str or PACKAGE_RE.fullmatch(name) is None:
            validation_failed("invalid via")
        out.append(name)
    if out != sorted(set(out)):
        validation_failed("invalid via order")
    return out


def validate_state_dict(sd):
    """Validate and normalize a stage-3 state document."""
    if type(sd) is not dict:
        validation_failed("invalid state document")
    _check_object(sd, STATE_KEYS)
    as_of_min = sd["as_of_min"]
    _check_day(as_of_min)
    releases_orig = sd["releases"]
    exposures_orig = sd["exposures"]
    if type(releases_orig) is not list or type(exposures_orig) is not list:
        validation_failed("invalid state lists")
    stripped = {key: sd[key] for key in STATE2_KEYS}
    requires_by_index = []
    stripped_releases = []
    for item in releases_orig:
        if type(item) is not dict:
            validation_failed("invalid release")
        _check_object(item, ("ecosystem", "package", "version", "day",
                             "yanked_day", "requires"))
        _check_ecosystem(item["ecosystem"])
        _check_package(item["package"])
        requires_by_index.append(_check_requires(item["requires"], item["ecosystem"],
                                                 item["package"]))
        stripped_releases.append({k: item[k] for k in
                                  ("ecosystem", "package", "version", "day",
                                   "yanked_day")})
    extras_by_index = []
    stripped_exposures = []
    for item in exposures_orig:
        if type(item) is not dict:
            validation_failed("invalid exposure")
        _check_object(item, ("deployment_id", "advisory_id", "ecosystem", "package",
                             "version", "via", "opened_day", "fix_by", "closed_day",
                             "history"))
        ecosystem = item["ecosystem"]
        _check_ecosystem(ecosystem)
        _check_package(item["package"])
        _check_version(item["version"], ecosystem)
        via_names = _validate_via_list(item["via"])
        history = item["history"]
        if type(history) is not list or not history:
            validation_failed("invalid exposure history")
        hist_rows = []
        last_day = None
        for event in history:
            _check_object(event, ("day", "version", "via"))
            _check_day(event["day"])
            _check_version(event["version"], ecosystem)
            event_via = _validate_via_list(event["via"])
            if last_day is not None and event["day"] < last_day:
                validation_failed("exposure history days decrease")
            last_day = event["day"]
            hist_rows.append({"day": event["day"], "version": event["version"],
                              "via": event_via})
        if hist_rows[0]["day"] != item["opened_day"]:
            validation_failed("exposure history start")
        if hist_rows[-1]["version"] != item["version"] \
                or hist_rows[-1]["via"] != via_names:
            validation_failed("exposure history end")
        extras_by_index.append({"via": via_names, "history": hist_rows})
        stripped_exposures.append({k: item[k] for k in
                                   ("deployment_id", "advisory_id", "ecosystem",
                                    "package", "version", "opened_day", "fix_by",
                                    "closed_day")})
    stripped["releases"] = stripped_releases
    stripped["exposures"] = stripped_exposures
    normalized = validate_state2_state_dict(stripped)
    if as_of_min > normalized["accepted_day"]:
        validation_failed("invalid as_of_min")
    dep_ids = {row["deployment_id"] for row in normalized["deployments"]}
    base = sd["as_of_base"]
    if type(base) is not dict or set(base.keys()) != dep_ids:
        validation_failed("invalid as_of_base")
    base_rows = {}
    for dep_id, row in base.items():
        _check_object(row, ("criticality", "windows"))
        _check_int_range(row["criticality"], 1, 5)
        _check_windows(row["windows"])
        base_rows[dep_id] = {"criticality": row["criticality"],
                             "windows": list(row["windows"])}
    history = sd["as_of_history"]
    if type(history) is not list:
        validation_failed("invalid as_of_history")
    history_rows = []
    for item in history:
        _check_object(item, ("deployment_id", "day"), ("criticality", "windows"))
        if type(item["deployment_id"]) is not str \
                or item["deployment_id"] not in dep_ids:
            validation_failed("unknown deployment in as_of_history")
        _check_day(item["day"])
        if "criticality" not in item and "windows" not in item:
            validation_failed("empty as_of_history record")
        row = {"deployment_id": item["deployment_id"], "day": item["day"]}
        if "criticality" in item:
            _check_int_range(item["criticality"], 1, 5)
            row["criticality"] = item["criticality"]
        if "windows" in item:
            _check_windows(item["windows"])
            row["windows"] = list(item["windows"])
        history_rows.append(row)
    for index, release in enumerate(normalized["releases"]):
        release["requires"] = requires_by_index[index]
    for index, exposure in enumerate(normalized["exposures"]):
        exposure.update(extras_by_index[index])
    normalized["as_of_min"] = as_of_min
    normalized["as_of_base"] = base_rows
    normalized["as_of_history"] = history_rows
    return normalized


def _check_old_packages_list(value):
    if type(value) is not list:
        validation_failed("packages must be a list")
    seen = set()
    out = []
    for item in value:
        _check_object(item, ("package", "version"))
        _check_package(item["package"])
        if version_order("plain", item["version"]) is None:
            validation_failed("invalid version")
        if item["package"] in seen:
            validation_failed("duplicate package")
        seen.add(item["package"])
        out.append({"package": item["package"], "version": item["version"]})
    return out


def validate_s1_state_dict(sd):
    """Validate a stage-1 state document (all packages plain)."""
    if type(sd) is not dict:
        validation_failed("invalid state document")
    _check_object(sd, S1_STATE_KEYS)
    accepted_day = sd["accepted_day"]
    _check_day(accepted_day)
    team_rows, team_ids, feed_token, scanner_token, ops_token, used_set = \
        _validate_teams_and_tokens(sd)

    dep_rows = []
    dep_ids = set()
    if type(sd["deployments"]) is not list:
        validation_failed("invalid deployments")
    for item in sd["deployments"]:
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
        packages = _check_old_packages_list(item["packages"])
        names = [p["package"] for p in packages]
        if names != sorted(names):
            validation_failed("packages not sorted")
        last_scan_day = item["last_scan_day"]
        if last_scan_day is not None:
            _check_day(last_scan_day)
        dep_rows.append({"deployment_id": item["deployment_id"],
                         "team_id": item["team_id"],
                         "criticality": item["criticality"],
                         "windows": list(item["windows"]),
                         "packages": packages,
                         "last_scan_day": last_scan_day})

    if type(sd["releases"]) is not list:
        validation_failed("invalid releases")
    release_rows = []
    release_orders = set()
    for item in sd["releases"]:
        _check_object(item, ("package", "version", "day"))
        _check_package(item["package"])
        if version_order("plain", item["version"]) is None:
            validation_failed("invalid version")
        _check_day(item["day"])
        order_value = version_order("plain", item["version"])
        key = (item["package"], order_value)
        if key in release_orders:
            validation_failed("duplicate release")
        release_orders.add(key)
        release_rows.append({"package": item["package"], "version": item["version"],
                             "day": item["day"]})

    if type(sd["advisories"]) is not list:
        validation_failed("invalid advisories")
    advisory_rows = []
    advisory_ids = set()
    advisory_packages = {}
    for item in sd["advisories"]:
        _check_object(item, ("advisory_id", "package", "ranges", "severity",
                             "likelihood", "published_day", "exploited_day"))
        _check_id(item["advisory_id"])
        if item["advisory_id"] in advisory_ids:
            validation_failed("duplicate advisory")
        advisory_ids.add(item["advisory_id"])
        _check_package(item["package"])
        ranges = _check_ranges(item["ranges"], "plain")
        _check_int_range(item["severity"], 0, 100)
        _check_int_range(item["likelihood"], 0, 1000)
        _check_day(item["published_day"])
        exploited_day = item["exploited_day"]
        if exploited_day is not None:
            _check_day(exploited_day)
        advisory_packages[item["advisory_id"]] = item["package"]
        advisory_rows.append({"advisory_id": item["advisory_id"],
                              "package": item["package"], "ranges": ranges,
                              "severity": item["severity"],
                              "likelihood": item["likelihood"],
                              "published_day": item["published_day"],
                              "exploited_day": exploited_day})

    if type(sd["scans"]) is not list:
        validation_failed("invalid scans")
    scan_rows = []
    for item in sd["scans"]:
        _check_object(item, ("deployment_id", "day", "packages"))
        if type(item["deployment_id"]) is not str or item["deployment_id"] not in dep_ids:
            validation_failed("unknown deployment in scan")
        _check_day(item["day"])
        scan_rows.append({"deployment_id": item["deployment_id"],
                          "day": item["day"],
                          "packages": _check_old_packages_list(item["packages"])})

    if type(sd["changes"]) is not list:
        validation_failed("invalid changes")
    change_rows = []
    for item in sd["changes"]:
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

    rotation_rows = _validate_rotations(sd["token_rotations"], team_ids)

    if type(sd["exposures"]) is not list:
        validation_failed("invalid exposures")
    exposure_rows = []
    for item in sd["exposures"]:
        _check_object(item, ("deployment_id", "advisory_id", "package", "version",
                             "opened_day", "fix_by", "closed_day"))
        if type(item["deployment_id"]) is not str or item["deployment_id"] not in dep_ids:
            validation_failed("unknown deployment in exposure")
        if type(item["advisory_id"]) is not str \
                or item["advisory_id"] not in advisory_ids:
            validation_failed("unknown advisory in exposure")
        _check_package(item["package"])
        if version_order("plain", item["version"]) is None:
            validation_failed("invalid version")
        if item["package"] != advisory_packages[item["advisory_id"]]:
            validation_failed("exposure package mismatch")
        _check_day(item["opened_day"])
        _check_day(item["fix_by"])
        closed_day = item["closed_day"]
        if closed_day is not None:
            _check_day(closed_day)
        exposure_rows.append({"deployment_id": item["deployment_id"],
                              "advisory_id": item["advisory_id"],
                              "package": item["package"],
                              "version": item["version"],
                              "opened_day": item["opened_day"],
                              "fix_by": item["fix_by"],
                              "closed_day": closed_day})

    if type(sd["plans"]) is not list:
        validation_failed("invalid plans")
    plan_rows = []
    plan_days = set()
    for item in sd["plans"]:
        _check_object(item, ("day", "slots", "upgrades"))
        _check_day(item["day"])
        if item["day"] in plan_days:
            validation_failed("duplicate plan day")
        plan_days.add(item["day"])
        _check_int_range(item["slots"], 0, 1000)
        upgrades = item["upgrades"]
        if type(upgrades) is not list or len(upgrades) > item["slots"]:
            validation_failed("invalid plan upgrades")
        rows = []
        pairs = set()
        for upgrade in upgrades:
            _check_object(upgrade, ("deployment_id", "package", "version"))
            if type(upgrade["deployment_id"]) is not str \
                    or upgrade["deployment_id"] not in dep_ids:
                validation_failed("unknown deployment in plan")
            _check_package(upgrade["package"])
            if version_order("plain", upgrade["version"]) is None:
                validation_failed("invalid version")
            pair = (upgrade["deployment_id"], upgrade["package"])
            if pair in pairs:
                validation_failed("duplicate plan pair")
            pairs.add(pair)
            if (upgrade["package"], version_order("plain", upgrade["version"])) \
                    not in release_orders:
                validation_failed("plan names unreleased version")
            rows.append({"deployment_id": upgrade["deployment_id"],
                         "package": upgrade["package"],
                         "version": upgrade["version"]})
        plan_rows.append({"day": item["day"], "slots": item["slots"],
                          "upgrades": rows})

    idem_rows = _validate_idempotency(sd["idempotency"])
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


def convert_s1_to_s2(s1):
    payload = copy.deepcopy(s1)
    for dep in payload["deployments"]:
        dep["packages"] = [{"ecosystem": "plain", "package": p["package"],
                            "version": p["version"]} for p in dep["packages"]]
    for release in payload["releases"]:
        release["ecosystem"] = "plain"
        release["yanked_day"] = None
    for advisory in payload["advisories"]:
        advisory["ecosystem"] = "plain"
    for scan in payload["scans"]:
        scan["packages"] = [{"ecosystem": "plain", "package": p["package"],
                             "version": p["version"]} for p in scan["packages"]]
    for exposure in payload["exposures"]:
        exposure["ecosystem"] = "plain"
    for plan in payload["plans"]:
        plan["upgrades"] = [{"deployment_id": u["deployment_id"],
                             "ecosystem": "plain", "package": u["package"],
                             "version": u["version"]} for u in plan["upgrades"]]
    payload["yanks"] = []
    payload["freezes"] = []
    return payload


def convert_s2_to_s3(s2):
    payload = copy.deepcopy(s2)
    accepted = payload["accepted_day"]
    for release in payload["releases"]:
        release["requires"] = []
    for exposure in payload["exposures"]:
        package = exposure["package"]
        exposure["via"] = [package]
        exposure["history"] = [{"day": exposure["opened_day"],
                                "version": exposure["version"],
                                "via": [package]}]
    payload["as_of_min"] = accepted
    payload["as_of_base"] = {
        dep["deployment_id"]: {"criticality": dep["criticality"],
                               "windows": list(dep["windows"])}
        for dep in payload["deployments"]
    }
    payload["as_of_history"] = []
    return payload


def validate_import_document(doc):
    if type(doc) is not dict:
        validation_failed("invalid export document")
    if set(doc.keys()) != EXPORT_KEYS:
        validation_failed("not an export document")
    version = doc.get("version")
    if not _is_int(version) or version != 1:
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
    fmt = doc.get("format")
    if fmt == "exposure.stage3.export":
        return validate_state_dict(state)
    if fmt == "exposure.stage2.export":
        s2 = validate_state2_state_dict(state)
        return validate_state_dict(convert_s2_to_s3(s2))
    if fmt == "exposure.stage1.export":
        s1 = validate_s1_state_dict(state)
        s2 = validate_state2_state_dict(convert_s1_to_s2(s1))
        return validate_state_dict(convert_s2_to_s3(s2))
    validation_failed("not an export document")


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
        self.releases_sorted = {}
        self.release_lookup = {}
        self.advisories = {}
        self.ranges_parsed = {}
        self.advisories_by_pkg = {}
        self.scans = []
        self.changes = []
        self.rotations = []
        self.yanks = []
        self.freezes = []
        self.exposures_all = []
        self.exposures_open = {}
        self.open_by_dep = {}
        self.plans = {}
        self.plans_list = []
        self.idempotency = {}
        self._sorted_cache = None
        self._order_cache = {}
        self._req_cache = {}
        self.as_of_min = 0
        self.as_of_base = {}
        self.as_of_history = []

    def _order(self, ecosystem, text):
        key = (ecosystem, text)
        if key in self._order_cache:
            return self._order_cache[key]
        result = version_order(ecosystem, text)
        self._order_cache[key] = result
        return result

    def _release_requires(self, ecosystem, package, version_text):
        """List of (required_package_name, (introduced_order|None, fixed_order|None))."""
        order_value = self._order(ecosystem, version_text)
        cache_key = (ecosystem, package, order_value)
        cached = self._req_cache.get(cache_key)
        if cached is not None:
            return cached
        entry = self.release_lookup.get((ecosystem, package), {}).get(order_value)
        if entry is None:
            return []
        parsed = []
        for requirement in entry.get("requires", []):
            range_pair = parse_ranges([requirement["range"]], ecosystem)[0]
            parsed.append((requirement["package"], range_pair))
        self._req_cache[cache_key] = parsed
        return parsed

    def _compute_via(self, packages):
        running = packages
        edges = {}
        required = set()
        for key in running:
            targets = []
            for target_name, _parsed_range in self._release_requires(
                    key[0], key[1], running[key]):
                target_key = (key[0], target_name)
                if target_key in running:
                    targets.append(target_key)
            edges[key] = targets
            required.update(targets)
        tops = sorted(set(running) - required)
        via = {key: set() for key in running}
        for top in tops:
            name = top[1]
            seen = set()
            stack = [top]
            while stack:
                current = stack.pop()
                if current in seen:
                    continue
                seen.add(current)
                via[current].add(name)
                stack.extend(edges.get(current, ()))
        return {key: sorted(names) for key, names in via.items()}

    def _deployment_state_at(self, dep_id, day):
        base = self.as_of_base.get(dep_id)
        if base is None:
            dep = self.deployments[dep_id]
            criticality = dep["criticality"]
            windows = list(dep["windows"])
        else:
            criticality = base["criticality"]
            windows = list(base["windows"])
        for change in self.as_of_history:
            if change["deployment_id"] != dep_id or change["day"] > day:
                continue
            if "criticality" in change:
                criticality = change["criticality"]
            if "windows" in change:
                windows = list(change["windows"])
        return criticality, windows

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
            packages = {}
            for p in row["packages"]:
                packages[(p["ecosystem"], p["package"])] = p["version"]
            self.deployments[row["deployment_id"]] = {
                "deployment_id": row["deployment_id"],
                "team_id": row["team_id"],
                "criticality": row["criticality"],
                "windows": list(row["windows"]),
                "packages": packages,
                "last_scan_day": row["last_scan_day"],
            }
        for row in sd["releases"]:
            entry = {"ecosystem": row["ecosystem"], "package": row["package"],
                     "version": row["version"], "day": row["day"],
                     "yanked_day": row["yanked_day"],
                     "requires": _requires_copy(row.get("requires", []))}
            self.releases.append(entry)
            order_value = self._order(entry["ecosystem"], entry["version"])
            key = (entry["ecosystem"], entry["package"])
            self.release_lookup.setdefault(key, {})[order_value] = entry
            bisect.insort(self.releases_sorted.setdefault(key, []),
                          (order_value, entry))
        self._req_cache = {}
        for row in sd["advisories"]:
            record = {
                "advisory_id": row["advisory_id"],
                "ecosystem": row["ecosystem"],
                "package": row["package"],
                "ranges": [{"introduced": r["introduced"], "fixed": r["fixed"]}
                           for r in row["ranges"]],
                "severity": row["severity"],
                "likelihood": row["likelihood"],
                "published_day": row["published_day"],
                "exploited_day": row["exploited_day"],
            }
            self.advisories[record["advisory_id"]] = record
            self.ranges_parsed[record["advisory_id"]] = parse_ranges(
                record["ranges"], record["ecosystem"])
            key = (record["ecosystem"], record["package"])
            self.advisories_by_pkg.setdefault(key, []).append(record["advisory_id"])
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
        self.yanks = [dict(row) for row in sd["yanks"]]
        self.freezes = [dict(row) for row in sd["freezes"]]
        for row in sd["exposures"]:
            record = dict(row)
            record["via"] = list(row.get("via", []))
            record["history"] = [{"day": event["day"],
                                  "version": event["version"],
                                  "via": list(event["via"])}
                                 for event in row.get("history", [])]
            self.exposures_all.append(record)
            if record["closed_day"] is None:
                key = (record["deployment_id"], record["advisory_id"])
                self.exposures_open[key] = record
                self.open_by_dep.setdefault(record["deployment_id"], set()).add(
                    record["advisory_id"])
        self.as_of_min = sd.get("as_of_min", 0)
        self.as_of_base = {dep_id: {"criticality": row["criticality"],
                                    "windows": list(row["windows"])}
                           for dep_id, row in sd.get("as_of_base", {}).items()}
        self.as_of_history = []
        for row in sd.get("as_of_history", []):
            item = {"deployment_id": row["deployment_id"], "day": row["day"]}
            if "criticality" in row:
                item["criticality"] = row["criticality"]
            if "windows" in row:
                item["windows"] = list(row["windows"])
            self.as_of_history.append(item)
        for row in sd["plans"]:
            record = {"day": row["day"], "slots": row["slots"],
                      "upgrades": [dict(u) for u in row["upgrades"]]}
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
            packages = [{"ecosystem": key[0], "package": key[1],
                         "version": dep["packages"][key]}
                        for key in sorted(dep["packages"], key=lambda k: (k[0], k[1]))]
            deployments.append({
                "deployment_id": dep["deployment_id"],
                "team_id": dep["team_id"],
                "criticality": dep["criticality"],
                "windows": list(dep["windows"]),
                "packages": packages,
                "last_scan_day": dep["last_scan_day"],
            })
        releases = []
        for entry in sorted(self.releases,
                            key=lambda r: (r["ecosystem"], r["package"],
                                           self._order(r["ecosystem"], r["version"]),
                                           r["day"])):
            releases.append({"ecosystem": entry["ecosystem"],
                             "package": entry["package"],
                             "version": entry["version"],
                             "day": entry["day"],
                             "yanked_day": entry["yanked_day"],
                             "requires": _requires_copy(entry["requires"])})
        advisories = [_advisory_view(self.advisories[aid])
                      for aid in sorted(self.advisories)]
        exposures = []
        for row in sorted(self.exposures_all,
                          key=lambda e: (e["deployment_id"], e["advisory_id"],
                                         e["opened_day"],
                                         -1 if e["closed_day"] is None
                                         else e["closed_day"])):
            exposures.append({
                "deployment_id": row["deployment_id"],
                "advisory_id": row["advisory_id"],
                "ecosystem": row["ecosystem"],
                "package": row["package"],
                "version": row["version"],
                "via": list(row.get("via", [])),
                "opened_day": row["opened_day"],
                "fix_by": row["fix_by"],
                "closed_day": row["closed_day"],
                "history": [{"day": event["day"], "version": event["version"],
                             "via": list(event["via"])}
                            for event in row.get("history", [])],
            })
        plans = [{"day": rec["day"], "slots": rec["slots"],
                  "upgrades": [dict(u) for u in rec["upgrades"]]}
                 for rec in sorted(self.plans_list, key=lambda r: r["day"])]
        idem = []
        for (caller, key) in sorted(self.idempotency):
            rec = self.idempotency[(caller, key)]
            idem.append({"caller": caller, "key": key, "path": rec["path"],
                         "body_canon": rec["body_canon"], "status": rec["status"],
                         "body": copy.deepcopy(rec["body"])})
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
            "yanks": copy.deepcopy(self.yanks),
            "freezes": copy.deepcopy(self.freezes),
            "exposures": exposures,
            "plans": plans,
            "idempotency": idem,
            "as_of_min": self.as_of_min,
            "as_of_base": {dep_id: {"criticality": row["criticality"],
                                    "windows": list(row["windows"])}
                           for dep_id, row in sorted(self.as_of_base.items())},
            "as_of_history": copy.deepcopy(self.as_of_history),
        }

    def export_document(self):
        state = self.export_state_dict()
        checksum = hashlib.sha256(canonical_json(state).encode("utf-8")).hexdigest()
        return {"format": "exposure.stage3.export", "version": 1,
                "state": state, "checksum": checksum}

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
        elif kind == "yank":
            self._add_yank(copy.deepcopy(op["yank"]))
        elif kind == "freeze":
            self.freezes.append(copy.deepcopy(op["freeze"]))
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
        entry = {"ecosystem": record["ecosystem"], "package": record["package"],
                 "version": record["version"], "day": record["day"],
                 "yanked_day": record.get("yanked_day"),
                 "requires": _requires_copy(record.get("requires", []))}
        self.releases.append(entry)
        order_value = self._order(entry["ecosystem"], entry["version"])
        key = (entry["ecosystem"], entry["package"])
        self.release_lookup.setdefault(key, {})[order_value] = entry
        bisect.insort(self.releases_sorted.setdefault(key, []), (order_value, entry))
        self._req_cache = {}

    def _add_yank(self, yank):
        key = (yank["ecosystem"], yank["package"])
        order_value = self._order(yank["ecosystem"], yank["version"])
        entry = self.release_lookup[key][order_value]
        entry["yanked_day"] = yank["day"]
        self.yanks.append({"ecosystem": yank["ecosystem"], "package": yank["package"],
                           "version": entry["version"], "day": yank["day"]})

    def _open_exposure(self, dep_id, adv_id, ecosystem, package, version, day,
                       severity, via=None):
        via_list = list(via) if via is not None else []
        record = {
            "deployment_id": dep_id,
            "advisory_id": adv_id,
            "ecosystem": ecosystem,
            "package": package,
            "version": version,
            "via": via_list,
            "opened_day": day,
            "fix_by": day + self._delta(severity),
            "closed_day": None,
            "history": [{"day": day, "version": version, "via": list(via_list)}],
        }
        self.exposures_all.append(record)
        self.exposures_open[(dep_id, adv_id)] = record
        self.open_by_dep.setdefault(dep_id, set()).add(adv_id)
        self._sorted_cache = None

    def _add_advisory(self, advisory):
        advisory_id = advisory["advisory_id"]
        self.advisories[advisory_id] = advisory
        self.ranges_parsed[advisory_id] = parse_ranges(advisory["ranges"],
                                                       advisory["ecosystem"])
        key = (advisory["ecosystem"], advisory["package"])
        self.advisories_by_pkg.setdefault(key, []).append(advisory_id)
        parsed_ranges = self.ranges_parsed[advisory_id]
        for dep_id in sorted(self.deployments):
            dep = self.deployments[dep_id]
            version_text = dep["packages"].get(key)
            if version_text is None:
                continue
            order_value = self._order(key[0], version_text)
            if in_ranges(order_value, parsed_ranges):
                via_map = self._compute_via(dep["packages"])
                self._open_exposure(dep_id, advisory_id, key[0], key[1],
                                    version_text, advisory["published_day"],
                                    advisory["severity"],
                                    via=via_map.get(key, []))

    def _do_scan(self, dep_id, day, packages):
        dep = self.deployments[dep_id]
        new_packages = {}
        history_packages = []
        for item in packages:
            key = (item["ecosystem"], item["package"])
            new_packages[key] = item["version"]
            history_packages.append({"ecosystem": item["ecosystem"],
                                     "package": item["package"],
                                     "version": item["version"]})
        dep["packages"] = new_packages
        dep["last_scan_day"] = day
        self.scans.append({"deployment_id": dep_id, "day": day,
                           "packages": history_packages})
        via_map = self._compute_via(new_packages)
        exposed = {}
        for key, version_text in new_packages.items():
            order_value = self._order(key[0], version_text)
            for adv_id in self.advisories_by_pkg.get(key, ()):
                if in_ranges(order_value, self.ranges_parsed[adv_id]):
                    exposed[adv_id] = (key[0], key[1], version_text)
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
        for adv_id, (ecosystem, package, version_text) in exposed.items():
            key = (dep_id, adv_id)
            key_pair = (ecosystem, package)
            new_via = via_map.get(key_pair, [])
            record = self.exposures_open.get(key)
            if record is not None:
                changed = record["version"] != version_text or record["via"] != new_via
                record["version"] = version_text
                record["via"] = list(new_via)
                if changed:
                    record["history"].append({"day": day, "version": version_text,
                                              "via": list(new_via)})
            else:
                self._open_exposure(dep_id, adv_id, ecosystem, package,
                                    version_text, day,
                                    self.advisories[adv_id]["severity"],
                                    via=new_via)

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
        self.as_of_history.append(copy.deepcopy(stored))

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

    def frozen_set(self, day):
        frozen = set()
        for freeze in self.freezes:
            if freeze["from"] <= day <= freeze["until"]:
                frozen.add(freeze["deployment_id"])
        return frozen

    # -- views --

    def _deployment_view(self, dep_id):
        dep = self.deployments[dep_id]
        packages = [{"ecosystem": key[0], "package": key[1],
                     "version": dep["packages"][key]}
                    for key in sorted(dep["packages"], key=lambda k: (k[0], k[1]))]
        return {
            "deployment_id": dep["deployment_id"],
            "team_id": dep["team_id"],
            "criticality": dep["criticality"],
            "windows": list(dep["windows"]),
            "packages": packages,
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
                             "ecosystem": u["ecosystem"],
                             "package": u["package"],
                             "version": u["version"]} for u in result]
            except Exception:
                pass
        context = PlanContext(self, day)
        return compute_reference_plan(self, day, slots, context)

    @staticmethod
    def _packages_from_body(package_rows):
        out = []
        for item in package_rows:
            out.append({"ecosystem": item.get("ecosystem", "plain"),
                        "package": item["package"], "version": item["version"]})
        return out

    def _op(self, route, params, body, query, caller):
        if route == "releases":
            ecosystem = body.get("ecosystem", "plain")
            package = body["package"]
            version = body["version"]
            day = body["day"]
            requires = _requires_copy(body.get("requires", []))
            key = (ecosystem, package)
            order_value = self._order(ecosystem, version)
            if order_value in self.release_lookup.get(key, {}):
                raise ApiError(409, "already_released", "release already published")
            record = {"ecosystem": ecosystem, "package": package,
                      "version": version, "day": day, "yanked_day": None,
                      "requires": requires}
            self._add_release(record)
            return 201, {"release": {"ecosystem": ecosystem, "package": package,
                                     "version": version, "day": day,
                                     "requires": _requires_copy(requires)}}, \
                {"kind": "release", "day": day, "release": copy.deepcopy(record)}

        if route == "advisories":
            adv_id = body["advisory_id"]
            ecosystem = body.get("ecosystem", "plain")
            day = body["day"]
            if adv_id in self.advisories:
                raise ApiError(409, "already_exists", "advisory already exists")
            advisory = {
                "advisory_id": adv_id,
                "ecosystem": ecosystem,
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
            packages = self._packages_from_body(body["packages"])
            for item in packages:
                key = (item["ecosystem"], item["package"])
                order_value = self._order(item["ecosystem"], item["version"])
                if order_value not in self.release_lookup.get(key, {}):
                    raise ApiError(409, "unknown_release", "package version not released")
            self._do_scan(dep_id, day, packages)
            return 200, {"deployment": self._deployment_view(dep_id)}, \
                {"kind": "scan", "day": day, "deployment_id": dep_id,
                 "packages": copy.deepcopy(packages)}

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

        if route == "yanks":
            ecosystem = body.get("ecosystem", "plain")
            package = body["package"]
            day = body["day"]
            key = (ecosystem, package)
            order_value = self._order(ecosystem, body["version"])
            entry = self.release_lookup.get(key, {}).get(order_value)
            if entry is None:
                raise ApiError(409, "unknown_release", "package version not released")
            if entry["yanked_day"] is not None:
                raise ApiError(409, "already_yanked", "release already yanked")
            yank_record = {"ecosystem": ecosystem, "package": package,
                           "version": entry["version"], "day": day}
            self._add_yank(yank_record)
            return 200, {"yank": dict(yank_record)}, \
                {"kind": "yank", "day": day, "yank": copy.deepcopy(yank_record)}

        if route == "freezes":
            dep_id = body["deployment_id"]
            day = body["day"]
            dep = self.deployments.get(dep_id)
            if dep is None:
                raise ApiError(404, "not_found", "unknown deployment")
            if caller[0] == "team" and dep["team_id"] != caller[1]:
                raise ApiError(404, "not_found", "unknown deployment")
            freeze_record = {"deployment_id": dep_id, "from": body["from"],
                             "until": body["until"], "day": day}
            self.freezes.append(copy.deepcopy(freeze_record))
            return 201, {"freeze": dict(freeze_record)}, \
                {"kind": "freeze", "day": day, "freeze": copy.deepcopy(freeze_record)}

        if route == "get_deployment":
            as_of = query.get("as_of") if query else None
            if as_of is not None:
                return 200, {"deployment": self._deployment_view_as_of(
                    params["deployment_id"], as_of)}, None
            return 200, {"deployment": self._deployment_view(params["deployment_id"])}, None

        if route == "get_advisory":
            return 200, {"advisory": _advisory_view(self.advisories[params["advisory_id"]])}, None

        if route == "exposures":
            return self._op_exposures(query, caller)

        if route == "summary":
            return self._op_summary(query)

        raise ApiError(404, "not_found", "unknown endpoint")

    def _exposure_view(self, exp, day):
        advisory = self.advisories[exp["advisory_id"]]
        exploited_day = advisory["exploited_day"]
        return {
            "deployment_id": exp["deployment_id"],
            "advisory_id": exp["advisory_id"],
            "ecosystem": exp["ecosystem"],
            "package": exp["package"],
            "version": exp["version"],
            "via": list(exp.get("via", [])),
            "opened_day": exp["opened_day"],
            "fix_by": exp["fix_by"],
            "exploited": exploited_day is not None and exploited_day <= day,
            "overdue": day > exp["fix_by"],
        }

    def _exposure_view_as_of(self, exp, as_of):
        event = None
        for item in exp.get("history", []):
            if item["day"] <= as_of:
                event = item
            else:
                break
        version_text = event["version"] if event is not None else exp["version"]
        via = list(event["via"]) if event is not None else list(exp.get("via", []))
        advisory = self.advisories[exp["advisory_id"]]
        exploited_day = advisory["exploited_day"]
        return {
            "deployment_id": exp["deployment_id"],
            "advisory_id": exp["advisory_id"],
            "ecosystem": exp["ecosystem"],
            "package": exp["package"],
            "version": version_text,
            "via": via,
            "opened_day": exp["opened_day"],
            "fix_by": exp["fix_by"],
            "exploited": exploited_day is not None and exploited_day <= as_of,
            "overdue": as_of > exp["fix_by"],
        }

    def _open_records_at(self, as_of):
        rows = []
        for exp in self.exposures_all:
            if exp["opened_day"] <= as_of and (exp["closed_day"] is None
                                               or exp["closed_day"] > as_of):
                rows.append(exp)
        return rows

    def _deployment_view_as_of(self, dep_id, as_of):
        dep = self.deployments[dep_id]
        criticality, windows = self._deployment_state_at(dep_id, as_of)
        last_scan = None
        for scan in self.scans:
            if scan["deployment_id"] == dep_id and scan["day"] <= as_of:
                last_scan = scan
        packages = []
        last_scan_day = None
        if last_scan is not None:
            last_scan_day = last_scan["day"]
            packages = sorted(
                [{"ecosystem": item["ecosystem"], "package": item["package"],
                  "version": item["version"]} for item in last_scan["packages"]],
                key=lambda item: (item["ecosystem"], item["package"]))
        return {
            "deployment_id": dep["deployment_id"],
            "team_id": dep["team_id"],
            "criticality": criticality,
            "windows": list(windows),
            "packages": packages,
            "last_scan_day": last_scan_day,
        }

    def _op_exposures(self, query, caller):
        dep_filter = query.get("deployment_id")
        if dep_filter is not None:
            dep = self.deployments.get(dep_filter)
            if dep is None:
                raise ApiError(404, "not_found", "unknown deployment")
            if caller[0] == "team" and dep["team_id"] != caller[1]:
                raise ApiError(404, "not_found", "unknown deployment")
        eco_filter = query.get("ecosystem")
        limit = query.get("limit", 100)
        after = query.get("after")
        as_of = query.get("as_of")
        if as_of is None:
            effective_day = self.accepted_day
            records = {}
            for key in self._sorted_open_keys():
                exp = self.exposures_open[key]
                if dep_filter is not None and exp["deployment_id"] != dep_filter:
                    continue
                if caller[0] == "team" and \
                        self.deployments[exp["deployment_id"]]["team_id"] != caller[1]:
                    continue
                if eco_filter is not None and exp["ecosystem"] != eco_filter:
                    continue
                records[key] = exp
            keys = sorted(records)
            if after is not None:
                index = bisect.bisect_right(keys, after)
                keys = keys[index:]
            page = keys[:limit]
            has_more = len(keys) > limit
            rows = [self._exposure_view(records[key], effective_day) for key in page]
            return 200, {"exposures": rows, "has_more": has_more}, None
        records = {}
        for exp in self._open_records_at(as_of):
            if dep_filter is not None and exp["deployment_id"] != dep_filter:
                continue
            if caller[0] == "team" and \
                    self.deployments[exp["deployment_id"]]["team_id"] != caller[1]:
                continue
            if eco_filter is not None and exp["ecosystem"] != eco_filter:
                continue
            records[(exp["deployment_id"], exp["advisory_id"])] = exp
        keys = sorted(records)
        if after is not None:
            index = bisect.bisect_right(keys, after)
            keys = keys[index:]
        page = keys[:limit]
        has_more = len(keys) > limit
        rows = [self._exposure_view_as_of(records[key], as_of) for key in page]
        return 200, {"exposures": rows, "has_more": has_more}, None

    def _op_summary(self, query):
        as_of = query.get("as_of") if query else None
        if as_of is None:
            day = self.accepted_day
            exposures = list(self.exposures_open.values())
        else:
            day = as_of
            exposures = self._open_records_at(as_of)
        open_count = len(exposures)
        overdue = 0
        exploited_open = 0
        risk = 0
        for exp in exposures:
            advisory = self.advisories[exp["advisory_id"]]
            exploited_day = advisory["exploited_day"]
            exploited = exploited_day is not None and exploited_day <= day
            is_overdue = day > exp["fix_by"]
            if exploited:
                exploited_open += 1
            if is_overdue:
                overdue += 1
            if as_of is None:
                criticality = self.deployments[exp["deployment_id"]]["criticality"]
            else:
                criticality = self._deployment_state_at(exp["deployment_id"], day)[0]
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
            if "deployment_id" in params:
                dep = self.deployments.get(params["deployment_id"])
                if dep is None:
                    raise ApiError(404, "not_found", "unknown deployment")
                if kind == "team" and dep["team_id"] != caller[1]:
                    raise ApiError(404, "not_found", "unknown deployment")
            if "advisory_id" in params:
                if params["advisory_id"] not in self.advisories:
                    raise ApiError(404, "not_found", "unknown advisory")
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
                    query_data = _parse_exposures_query(query, self.accepted_day,
                                                        self.as_of_min)
                elif route in ("summary", "get_deployment"):
                    query_data = _parse_as_of_only_query(query, self.accepted_day,
                                                         self.as_of_min)
            caller_id = _caller_str(caller)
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
                    idem = {"caller": caller_id, "key": key, "path": path,
                            "body_canon": canon, "status": exc.status,
                            "body": exc.body()}
                    self._apply_idem(idem)
                    self.store.append({"op": None, "idem": idem})
                return exc.status, exc.body()
            if op is not None and body is not None:
                day = body.get("day")
                if _is_int(day) and day > self.accepted_day:
                    self.accepted_day = day
            idem = None
            if route in IDEMPOTENT_ROUTES:
                idem = {"caller": caller_id, "key": key, "path": path,
                        "body_canon": canon, "status": status,
                        "body": copy.deepcopy(response)}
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

    def is_ops_token(self, headers):
        with self.lock:
            auth = headers.get("Authorization")
            if type(auth) is not str:
                return False
            parts = auth.split(" ", 1)
            if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1]:
                return False
            return self.token_to_caller.get(parts[1]) == ("ops", None)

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
