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

STATE3_KEYS = STATE2_KEYS + ("as_of_min", "as_of_base", "as_of_history")

STATE_KEYS = STATE3_KEYS + ("known_min", "scan_floor", "seq_counter",
                            "accepted_requests", "acceptances")

S1_STATE_KEYS = (
    "accepted_day", "teams", "feed_token", "scanner_token", "ops_token",
    "used_tokens", "deployments", "releases", "advisories", "scans", "changes",
    "token_rotations", "exposures", "plans", "idempotency",
)

EXPORT_KEYS = {"format", "version", "state", "checksum"}

IDEMPOTENT_ROUTES = {"tokens", "releases", "advisories", "exploited", "scans",
                     "changes", "plans", "yanks", "freezes", "amendments",
                     "withdrawal", "acceptances"}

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
    "amendments": {"feed"},
    "withdrawal": {"feed"},
    "acceptances": {"team", "ops"},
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
    ("POST", "/acceptances"): "acceptances",
}


def canonical_json(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def match_route(method, path):
    name = _EXACT_ROUTES.get((method, path))
    if name is not None:
        return name, {}
    segments = path.split("/")
    if len(segments) == 4 and segments[0] == "" and segments[1] == "advisories" \
            and method == "POST" and segments[2]:
        if segments[3] == "exploited":
            return "exploited", {"advisory_id": segments[2]}
        if segments[3] == "amendments":
            return "amendments", {"advisory_id": segments[2]}
        if segments[3] == "withdrawal":
            return "withdrawal", {"advisory_id": segments[2]}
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


def validate_body(route, body, advisory=None):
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
        _check_object(body, ("day",), ("since",))
        _check_day(body["day"])
        if "since" in body:
            _check_int_range(body["since"], 0, body["day"])
    elif route == "amendments":
        _check_object(body, ("day",), ("ranges", "severity"))
        _check_day(body["day"])
        if "ranges" not in body and "severity" not in body:
            validation_failed("an amendment needs ranges or severity")
        ecosystem = advisory["ecosystem"] if advisory is not None else "plain"
        if "ranges" in body:
            _check_ranges(body["ranges"], ecosystem)
        if "severity" in body:
            _check_int_range(body["severity"], 0, 100)
    elif route == "withdrawal":
        _check_object(body, ("day",))
        _check_day(body["day"])
    elif route == "acceptances":
        _check_object(body, ("deployment_id", "advisory_id", "until", "day"))
        _check_id(body["deployment_id"])
        _check_id(body["advisory_id"])
        _check_day(body["until"])
        _check_day(body["day"])
        if body["until"] < body["day"]:
            validation_failed("until must be at least day")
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


def _validate_as_of_known(out, accepted_day, as_of_min, known_min):
    if "as_of" in out:
        as_of = _parse_day_param(out["as_of"])
        if as_of < as_of_min or as_of > accepted_day:
            validation_failed("invalid as_of")
        out["as_of"] = as_of
    if "known" in out:
        if "as_of" not in out:
            validation_failed("known requires as_of")
        known = _parse_day_param(out["known"])
        if known < out["as_of"] or known > accepted_day or known < known_min:
            validation_failed("invalid known")
        out["known"] = known
    else:
        out["known"] = None


def _parse_exposures_query(query, accepted_day, as_of_min, known_min):
    from urllib.parse import parse_qs
    parsed = parse_qs(query, keep_blank_values=True)
    out = {}
    for key, values in parsed.items():
        if key not in ("deployment_id", "limit", "after", "ecosystem", "as_of",
                       "known"):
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
    _validate_as_of_known(out, accepted_day, as_of_min, known_min)
    if "ecosystem" in out:
        if out["ecosystem"] not in ECOSYSTEM_SET:
            validation_failed("invalid ecosystem")
    return out


def _parse_summary_query(query, accepted_day, as_of_min, known_min):
    from urllib.parse import parse_qs
    parsed = parse_qs(query, keep_blank_values=True)
    out = {}
    for key, values in parsed.items():
        if key not in ("as_of", "known"):
            validation_failed("unknown query parameter")
        if len(values) != 1:
            validation_failed("repeated query parameter")
        out[key] = values[0]
    _validate_as_of_known(out, accepted_day, as_of_min, known_min)
    out["as_of"] = out.get("as_of")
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
        "known_min": 0,
        "scan_floor": 0,
        "seq_counter": 0,
        "accepted_requests": [],
        "acceptances": [],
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


def validate_state3_state_dict(sd):
    """Validate and normalize a stage-3 state document."""
    if type(sd) is not dict:
        validation_failed("invalid state document")
    _check_object(sd, STATE3_KEYS)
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


def _validate_accepted_requests(value, seq_counter):
    if type(value) is not list:
        validation_failed("invalid accepted_requests")
    rows = []
    last_seq = None
    for item in value:
        _check_object(item, ("seq", "day"))
        if not _is_int(item["seq"]) or item["seq"] < 0:
            validation_failed("invalid accepted request seq")
        _check_day(item["day"])
        if last_seq is not None and item["seq"] <= last_seq:
            validation_failed("accepted_requests not ordered")
        last_seq = item["seq"]
        if item["seq"] > seq_counter:
            validation_failed("accepted request seq beyond counter")
        rows.append({"seq": item["seq"], "day": item["day"]})
    return rows


def _validate_advisory_extra(item, ecosystem, package):
    revisions = item["revisions"]
    if type(revisions) is not list or not revisions:
        validation_failed("invalid advisory revisions")
    rev_rows = []
    last_day = None
    for revision in revisions:
        _check_object(revision, ("seq", "day", "ranges", "severity"))
        if not _is_int(revision["seq"]) or revision["seq"] < 0:
            validation_failed("invalid revision seq")
        _check_day(revision["day"])
        ranges = _check_ranges(revision["ranges"], ecosystem)
        _check_int_range(revision["severity"], 0, 100)
        if last_day is not None and revision["day"] < last_day:
            validation_failed("revision days decrease")
        last_day = revision["day"]
        rev_rows.append({"seq": revision["seq"], "day": revision["day"],
                         "ranges": ranges, "severity": revision["severity"]})
    if rev_rows[0]["day"] != item["published_day"]:
        validation_failed("first revision not publication")
    withdrawal = item["withdrawal"]
    withdrawal_row = None
    if withdrawal is not None:
        _check_object(withdrawal, ("seq", "day"))
        if not _is_int(withdrawal["seq"]) or withdrawal["seq"] < 0:
            validation_failed("invalid withdrawal seq")
        _check_day(withdrawal["day"])
        withdrawal_row = {"seq": withdrawal["seq"], "day": withdrawal["day"]}
    exploits = item["exploits"]
    if type(exploits) is not list:
        validation_failed("invalid exploits")
    exploit_rows = []
    for event in exploits:
        _check_object(event, ("seq", "day", "exploited_day"))
        if not _is_int(event["seq"]) or event["seq"] < 0:
            validation_failed("invalid exploit seq")
        _check_day(event["day"])
        _check_day(event["exploited_day"])
        if event["exploited_day"] > event["day"]:
            validation_failed("invalid exploited_day")
        exploit_rows.append({"seq": event["seq"], "day": event["day"],
                             "exploited_day": event["exploited_day"]})
    amended_day = rev_rows[-1]["day"] if len(rev_rows) > 1 else None
    withdrawn_day = withdrawal_row["day"] if withdrawal_row is not None else None
    exploited_day = exploit_rows[-1]["exploited_day"] if exploit_rows else None
    if item["amended_day"] != amended_day or item["withdrawn_day"] != withdrawn_day \
            or item["exploited_day"] != exploited_day:
        validation_failed("advisory history mismatch")
    if rev_rows[-1]["ranges"] != item["ranges"] \
            or rev_rows[-1]["severity"] != item["severity"]:
        validation_failed("advisory current values mismatch")
    return rev_rows, withdrawal_row, exploit_rows


def validate_state_dict(sd):
    """Validate and normalize a stage-4 state document."""
    if type(sd) is not dict:
        validation_failed("invalid state document")
    _check_object(sd, STATE_KEYS)
    known_min = sd["known_min"]
    scan_floor = sd["scan_floor"]
    _check_day(known_min)
    _check_day(scan_floor)
    seq_counter = sd["seq_counter"]
    if not _is_int(seq_counter) or seq_counter < 0:
        validation_failed("invalid seq_counter")
    requests = _validate_accepted_requests(sd["accepted_requests"], seq_counter)
    if type(sd["advisories"]) is not list:
        validation_failed("invalid advisories")
    if type(sd["scans"]) is not list:
        validation_failed("invalid scans")
    advisor_extras = []
    stripped_advisories = []
    for item in sd["advisories"]:
        if type(item) is not dict:
            validation_failed("invalid advisory")
        _check_object(item, ("advisory_id", "ecosystem", "package", "ranges",
                             "severity", "likelihood", "published_day",
                             "exploited_day", "amended_day", "withdrawn_day",
                             "revisions", "withdrawal", "exploits"))
        _check_ecosystem(item["ecosystem"])
        _check_package(item["package"])
        for field in ("amended_day", "withdrawn_day"):
            if item[field] is not None:
                _check_day(item[field])
        revisions, withdrawal, exploits = _validate_advisory_extra(
            item, item["ecosystem"], item["package"])
        advisor_extras.append({"amended_day": item["amended_day"],
                               "withdrawn_day": item["withdrawn_day"],
                               "revisions": revisions,
                               "withdrawal": withdrawal,
                               "exploits": exploits})
        stripped_advisories.append({
            "advisory_id": item["advisory_id"],
            "ecosystem": item["ecosystem"],
            "package": item["package"],
            "ranges": item["ranges"],
            "severity": item["severity"],
            "likelihood": item["likelihood"],
            "published_day": item["published_day"],
            "exploited_day": item["exploited_day"],
        })
    scan_seqs = []
    stripped_scans = []
    for item in sd["scans"]:
        if type(item) is not dict:
            validation_failed("invalid scan")
        _check_object(item, ("deployment_id", "day", "packages", "seq"))
        if not _is_int(item["seq"]) or item["seq"] < 0:
            validation_failed("invalid scan seq")
        if item["seq"] > seq_counter:
            validation_failed("scan seq beyond counter")
        scan_seqs.append(item["seq"])
        stripped_scans.append({k: item[k] for k in ("deployment_id", "day",
                                                    "packages")})
    stripped = {key: sd[key] for key in STATE3_KEYS}
    stripped["advisories"] = stripped_advisories
    stripped["scans"] = stripped_scans
    normalized = validate_state3_state_dict(stripped)
    if known_min > normalized["accepted_day"] or scan_floor > normalized["accepted_day"]:
        validation_failed("invalid floor")
    dep_ids = {row["deployment_id"] for row in normalized["deployments"]}
    advisory_ids = {row["advisory_id"] for row in normalized["advisories"]}
    for index, advisory in enumerate(normalized["advisories"]):
        advisory.update(advisor_extras[index])
    for index, scan in enumerate(normalized["scans"]):
        scan["seq"] = scan_seqs[index]
    acceptances = sd["acceptances"]
    if type(acceptances) is not list:
        validation_failed("invalid acceptances")
    acceptance_rows = []
    seen_accept = set()
    for item in acceptances:
        _check_object(item, ("deployment_id", "advisory_id", "from", "until",
                             "day", "seq"))
        if type(item["deployment_id"]) is not str or item["deployment_id"] not in dep_ids:
            validation_failed("unknown deployment in acceptance")
        if type(item["advisory_id"]) is not str or item["advisory_id"] not in advisory_ids:
            validation_failed("unknown advisory in acceptance")
        _check_day(item["from"])
        _check_day(item["until"])
        _check_day(item["day"])
        if item["until"] < item["from"] or item["from"] != item["day"]:
            validation_failed("invalid acceptance interval")
        if not _is_int(item["seq"]) or item["seq"] < 0 or item["seq"] > seq_counter:
            validation_failed("invalid acceptance seq")
        key = (item["deployment_id"], item["advisory_id"], item["seq"])
        if key in seen_accept:
            validation_failed("duplicate acceptance")
        seen_accept.add(key)
        acceptance_rows.append({"deployment_id": item["deployment_id"],
                                "advisory_id": item["advisory_id"],
                                "from": item["from"], "until": item["until"],
                                "day": item["day"], "seq": item["seq"]})
    normalized["known_min"] = known_min
    normalized["scan_floor"] = scan_floor
    normalized["seq_counter"] = seq_counter
    normalized["accepted_requests"] = requests
    normalized["acceptances"] = acceptance_rows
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


def convert_s3_to_s4(s3):
    payload = copy.deepcopy(s3)
    accepted = payload["accepted_day"]
    advisories = payload["advisories"]
    events = []
    for index, advisory in enumerate(advisories):
        events.append((advisory["published_day"], 0, index, "pub",
                       advisory["advisory_id"]))
        if advisory["exploited_day"] is not None:
            events.append((advisory["exploited_day"], 1, index, "exploit",
                           advisory["advisory_id"]))
    for index, scan in enumerate(payload["scans"]):
        events.append((scan["day"], 2, index, "scan", index))
    events.sort(key=lambda item: (item[0], item[1], item[2]))
    seq_counter = 0
    pub_seq = {}
    exploit_seq = {}
    scan_seq = {}
    for _day, _priority, _index, kind, ref in events:
        seq_counter += 1
        if kind == "pub":
            pub_seq[ref] = seq_counter
        elif kind == "exploit":
            exploit_seq[ref] = seq_counter
        elif kind == "scan":
            scan_seq[ref] = seq_counter
    new_advisories = []
    for advisory in advisories:
        aid = advisory["advisory_id"]
        entry = {
            "advisory_id": aid,
            "ecosystem": advisory["ecosystem"],
            "package": advisory["package"],
            "ranges": [{"introduced": r["introduced"], "fixed": r["fixed"]}
                       for r in advisory["ranges"]],
            "severity": advisory["severity"],
            "likelihood": advisory["likelihood"],
            "published_day": advisory["published_day"],
            "exploited_day": advisory["exploited_day"],
            "amended_day": None,
            "withdrawn_day": None,
            "revisions": [{"seq": pub_seq[aid], "day": advisory["published_day"],
                           "ranges": [{"introduced": r["introduced"],
                                       "fixed": r["fixed"]}
                                      for r in advisory["ranges"]],
                           "severity": advisory["severity"]}],
            "withdrawal": None,
            "exploits": [],
        }
        if aid in exploit_seq:
            entry["exploits"].append({"seq": exploit_seq[aid],
                                      "day": advisory["exploited_day"],
                                      "exploited_day": advisory["exploited_day"]})
        new_advisories.append(entry)
    new_scans = []
    for index, scan in enumerate(payload["scans"]):
        item = dict(scan)
        item["seq"] = scan_seq[index]
        new_scans.append(item)
    payload["advisories"] = new_advisories
    payload["scans"] = new_scans
    payload["known_min"] = accepted
    payload["scan_floor"] = accepted
    payload["seq_counter"] = seq_counter
    payload["accepted_requests"] = []
    payload["acceptances"] = []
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
    if fmt == "exposure.stage4.export":
        return validate_state_dict(state)
    if fmt == "exposure.stage3.export":
        s3 = validate_state3_state_dict(state)
        return validate_state_dict(convert_s3_to_s4(s3))
    if fmt == "exposure.stage2.export":
        s2 = validate_state2_state_dict(state)
        s3 = validate_state3_state_dict(convert_s2_to_s3(s2))
        return validate_state_dict(convert_s3_to_s4(s3))
    if fmt == "exposure.stage1.export":
        s1 = validate_s1_state_dict(state)
        s2 = validate_state2_state_dict(convert_s1_to_s2(s1))
        s3 = validate_state3_state_dict(convert_s2_to_s3(s2))
        return validate_state_dict(convert_s3_to_s4(s3))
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
        self._req_cache = {}
        self.advisories = {}
        self.advisory_revisions = {}
        self.withdrawals = {}
        self.exploit_events = {}
        self.ranges_parsed = {}
        self.advisories_by_pkg = {}
        self.scans = []
        self.scans_by_dep = {}
        self.changes = []
        self.rotations = []
        self.yanks = []
        self.freezes = []
        self.acceptances = []
        self.plans = {}
        self.plans_list = []
        self.idempotency = {}
        self._order_cache = {}
        self._rows_cache = {}
        self._scan_via_cache = {}
        self._scan_adv_cache = {}
        self._scan_candidates_cache = {}
        self._scan_order_cache = {}
        self._reverse_req_cache = {}
        self._current_replay = {}
        self._cutoff_states = {}
        self._dep_moments = {}
        self.key_advisory_events = {}
        self.key_deployments = {}
        self.as_of_min = 0
        self.as_of_base = {}
        self.as_of_history = []
        self.known_min = 0
        self.scan_floor = 0
        self.seq_counter = 0
        self.accepted_requests = []

    def _order(self, ecosystem, text):
        key = (ecosystem, text)
        if key in self._order_cache:
            return self._order_cache[key]
        result = version_order(ecosystem, text)
        self._order_cache[key] = result
        return result

    def _release_requires(self, ecosystem, package, version_text):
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

    def _reverse_requires(self, dep_id):
        cached = self._reverse_req_cache.get(dep_id)
        if cached is not None:
            return cached
        reverse = {}
        for key, version_text in self.deployments[dep_id]["packages"].items():
            for target_name, parsed_range in self._release_requires(
                    key[0], key[1], version_text):
                target = (key[0], target_name)
                reverse.setdefault(target, []).append((key, parsed_range))
        self._reverse_req_cache[dep_id] = reverse
        return reverse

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
            aid = row["advisory_id"]
            ecosystem = row["ecosystem"]
            revisions = []
            for revision in row["revisions"]:
                ranges = [{"introduced": r["introduced"], "fixed": r["fixed"]}
                          for r in revision["ranges"]]
                revisions.append({
                    "seq": revision["seq"], "day": revision["day"],
                    "ranges": ranges, "severity": revision["severity"],
                    "parsed": parse_ranges(ranges, ecosystem),
                })
            withdrawal = None
            if row["withdrawal"] is not None:
                withdrawal = {"seq": row["withdrawal"]["seq"],
                              "day": row["withdrawal"]["day"]}
            exploits = [{"seq": e["seq"], "day": e["day"],
                         "exploited_day": e["exploited_day"]}
                        for e in row["exploits"]]
            meta = {
                "advisory_id": aid,
                "ecosystem": ecosystem,
                "package": row["package"],
                "ranges": [{"introduced": r["introduced"], "fixed": r["fixed"]}
                           for r in row["ranges"]],
                "severity": row["severity"],
                "likelihood": row["likelihood"],
                "published_day": row["published_day"],
                "exploited_day": row["exploited_day"],
                "amended_day": row["amended_day"],
                "withdrawn_day": row["withdrawn_day"],
            }
            self.advisories[aid] = meta
            self.advisory_revisions[aid] = revisions
            self.withdrawals[aid] = withdrawal
            self.exploit_events[aid] = exploits
            self.ranges_parsed[aid] = parse_ranges(meta["ranges"], ecosystem)
            key = (ecosystem, meta["package"])
            self.advisories_by_pkg.setdefault(key, []).append(aid)
            for rev in revisions:
                self.key_advisory_events.setdefault(key, []).append({
                    "seq": rev["seq"], "day": rev["day"], "kind": "set",
                    "advisory_id": aid, "parsed": rev["parsed"],
                    "severity": rev["severity"]})
            if withdrawal is not None:
                self.key_advisory_events.setdefault(key, []).append({
                    "seq": withdrawal["seq"], "day": withdrawal["day"],
                    "kind": "withdraw", "advisory_id": aid,
                    "parsed": None, "severity": None})
        for events in self.key_advisory_events.values():
            events.sort(key=lambda e: e["seq"])
        self.scans = []
        for row in sd["scans"]:
            record = {"deployment_id": row["deployment_id"], "day": row["day"],
                      "seq": row["seq"],
                      "packages": [dict(p) for p in row["packages"]]}
            self.scans.append(record)
            self.scans_by_dep.setdefault(record["deployment_id"], []).append(record)
            for item in record["packages"]:
                key = (item["ecosystem"], item["package"])
                self.key_deployments.setdefault(key, set()).add(record["deployment_id"])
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
        self.acceptances = [dict(row) for row in sd["acceptances"]]
        self.as_of_min = sd["as_of_min"]
        self.as_of_base = {dep_id: {"criticality": row["criticality"],
                                    "windows": list(row["windows"])}
                           for dep_id, row in sd["as_of_base"].items()}
        self.as_of_history = []
        for row in sd["as_of_history"]:
            item = {"deployment_id": row["deployment_id"], "day": row["day"]}
            if "criticality" in row:
                item["criticality"] = row["criticality"]
            if "windows" in row:
                item["windows"] = list(row["windows"])
            self.as_of_history.append(item)
        self.known_min = sd["known_min"]
        self.scan_floor = sd["scan_floor"]
        self.seq_counter = sd["seq_counter"]
        self.accepted_requests = [dict(row) for row in sd["accepted_requests"]]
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
        self._rows_cache = {}

    def _replay_step(self, state, day, kind, payload_a, payload_b):
        dep_id = state["dep_id"]
        running = state["running"]
        if kind == 0:
            running = payload_a
            state["running"] = running
            cache_key = payload_b
            via_map = self._scan_via_cache.get(cache_key)
            if via_map is None:
                via_map = self._compute_via(running)
                self._scan_via_cache[cache_key] = via_map
            state["via_map"] = via_map
            candidates = self._scan_candidates_cache.get(cache_key)
            if candidates is None:
                found = []
                seen = set()
                for key in running:
                    for aid in self.advisories_by_pkg.get(key, ()):
                        if aid not in seen:
                            seen.add(aid)
                            found.append((aid, key))
                candidates = tuple(found)
                self._scan_candidates_cache[cache_key] = candidates
            orders = self._scan_order_cache.get(cache_key)
            if orders is None:
                orders = {key: self._order(key[0], ver)
                          for key, ver in running.items()}
                self._scan_order_cache[cache_key] = orders
            held = state["held"]
            extra_held = []
            if held:
                for aid in held:
                    advisory = self.advisories[aid]
                    key = (advisory["ecosystem"], advisory["package"])
                    if key not in running:
                        extra_held.append((aid, key))
            if extra_held:
                changed = list(candidates)
                changed.extend(extra_held)
            else:
                changed = candidates
        else:
            aid = payload_a
            event = payload_b
            if event[2] == "withdraw":
                state["adv_state"][aid] = None
            else:
                state["adv_state"][aid] = (event[3], event[4])
            if running is None:
                return
            changed = ((aid, None),)
            orders = None
        via_map = state["via_map"]
        held = state["held"]
        adv_state = state["adv_state"]
        made = state["made"]
        for aid, key in changed:
            st = adv_state.get(aid)
            record = held.get(aid)
            if st is None:
                if record is not None:
                    record["closed"] = day
                    del held[aid]
                continue
            if key is None:
                advisory = self.advisories[aid]
                key = (advisory["ecosystem"], advisory["package"])
            version_text = running.get(key) if running is not None else None
            if version_text is None:
                if record is not None:
                    record["closed"] = day
                    del held[aid]
                continue
            if orders is not None and key in orders:
                order_value = orders[key]
            else:
                order_value = self._order(key[0], version_text)
            if order_value is None or \
                    not in_ranges(order_value, st[0]):
                if record is not None:
                    record["closed"] = day
                    del held[aid]
                continue
            if record is None:
                record = {"advisory_id": aid, "ecosystem": key[0],
                          "package": key[1], "deployment_id": dep_id,
                          "opened_day": day, "closed": None, "changes": []}
                held[aid] = record
                made.append(record)
            via_list = via_map.get(key, ())
            changes = record["changes"]
            if changes and changes[-1]["day"] == day:
                changes.pop()
            if not changes or changes[-1]["version"] != version_text \
                    or changes[-1]["via"] != via_list:
                changes.append({"day": day, "version": version_text,
                                "via": list(via_list)})

    def _build_current_replay(self, dep_id):
        state = {"dep_id": dep_id, "running": None, "via_map": {},
                 "held": {}, "made": [], "adv_state": {}, "run_keys": set(),
                 "last_seq": 0, "last_day": -1}
        scans = [s for s in self.scans_by_dep.get(dep_id, ())]
        scans_sorted = sorted(scans, key=lambda s: (s["day"], s["seq"]))
        moments = []
        for scan in scans_sorted:
            packages = {}
            for item in scan["packages"]:
                key = (item["ecosystem"], item["package"])
                packages[key] = item["version"]
                state["run_keys"].add(key)
            moments.append((scan["day"], scan["seq"], 0, packages,
                            (dep_id, scan["seq"])))
        for key in state["run_keys"]:
            for ev in self.key_advisory_events.get(key, ()):
                moments.append((ev["day"], ev["seq"], 1, ev["advisory_id"],
                                (ev["day"], ev["seq"], ev["kind"],
                                 ev["parsed"], ev["severity"])))
        moments.sort(key=lambda m: (m[0], m[1]))
        for day, seq, kind, payload_a, payload_b in moments:
            self._replay_step(state, day, kind, payload_a, payload_b)
            if seq > state["last_seq"]:
                state["last_seq"] = seq
            if day > state["last_day"]:
                state["last_day"] = day
        return state

    def _current_episodes(self, dep_id):
        state = self._current_replay.get(dep_id)
        if state is None:
            state = self._build_current_replay(dep_id)
            self._current_replay[dep_id] = state
            return state["made"]
        last_seq = state["last_seq"]
        new_scans = []
        for scan in reversed(self.scans_by_dep.get(dep_id, ())):
            if scan["seq"] <= last_seq:
                break
            new_scans.append(scan)
        new_scans.reverse()
        rebuild = False
        for scan in new_scans:
            if scan["day"] < state["last_day"]:
                rebuild = True
                break
            for item in scan["packages"]:
                key = (item["ecosystem"], item["package"])
                if key not in state["run_keys"]:
                    rebuild = True
                    break
            if rebuild:
                break
        new_adv = []
        if not rebuild:
            for key in state["run_keys"]:
                events = self.key_advisory_events.get(key, ())
                for ev in reversed(events):
                    if ev["seq"] <= last_seq:
                        break
                    if ev["day"] < state["last_day"]:
                        rebuild = True
                        break
                    new_adv.append(ev)
                if rebuild:
                    break
        if rebuild:
            state = self._build_current_replay(dep_id)
            self._current_replay[dep_id] = state
            return state["made"]
        if not new_scans and not new_adv:
            return state["made"]
        moments = []
        for scan in new_scans:
            packages = {}
            for item in scan["packages"]:
                key = (item["ecosystem"], item["package"])
                packages[key] = item["version"]
            moments.append((scan["day"], scan["seq"], 0, packages,
                            (dep_id, scan["seq"])))
        for ev in new_adv:
            moments.append((ev["day"], ev["seq"], 1, ev["advisory_id"],
                            (ev["day"], ev["seq"], ev["kind"], ev["parsed"],
                             ev["severity"])))
        moments.sort(key=lambda m: (m[0], m[1]))
        for day, seq, kind, payload_a, payload_b in moments:
            self._replay_step(state, day, kind, payload_a, payload_b)
            if seq > state["last_seq"]:
                state["last_seq"] = seq
            if day > state["last_day"]:
                state["last_day"] = day
        return state["made"]

    def _cached_episodes(self):
        episodes = []
        for dep_id in sorted(self.deployments):
            episodes.extend(self._current_episodes(dep_id))
        return episodes

    def _replay_episodes_for_export(self):
        as_of = self.accepted_day
        context = self._build_row_context(as_of, None)
        rows = []
        for rec in self._cached_episodes():
            changes = rec["changes"]
            if not changes:
                continue
            last = changes[-1]
            advisory = self.advisories[rec["advisory_id"]]
            severity = context["severity"].get(rec["advisory_id"],
                                               advisory["severity"])
            opened = rec["opened_day"]
            rows.append({
                "deployment_id": rec["deployment_id"],
                "advisory_id": rec["advisory_id"],
                "ecosystem": rec["ecosystem"],
                "package": rec["package"],
                "version": last["version"],
                "via": list(last["via"]),
                "opened_day": opened,
                "fix_by": opened + self._delta(severity),
                "closed_day": rec["closed"],
                "history": [{"day": c["day"], "version": c["version"],
                             "via": list(c["via"])} for c in changes],
            })
        rows.sort(key=lambda e: (e["deployment_id"], e["advisory_id"],
                                 e["opened_day"],
                                 -1 if e["closed_day"] is None else e["closed_day"]))
        return rows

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
        advisories = []
        for aid in sorted(self.advisories):
            meta = self.advisories[aid]
            advisories.append({
                "advisory_id": aid,
                "ecosystem": meta["ecosystem"],
                "package": meta["package"],
                "ranges": [{"introduced": r["introduced"], "fixed": r["fixed"]}
                           for r in meta["ranges"]],
                "severity": meta["severity"],
                "likelihood": meta["likelihood"],
                "published_day": meta["published_day"],
                "exploited_day": meta["exploited_day"],
                "amended_day": meta["amended_day"],
                "withdrawn_day": meta["withdrawn_day"],
                "revisions": [{"seq": rev["seq"], "day": rev["day"],
                               "ranges": [{"introduced": r["introduced"],
                                           "fixed": r["fixed"]}
                                          for r in rev["ranges"]],
                               "severity": rev["severity"]}
                              for rev in self.advisory_revisions[aid]],
                "withdrawal": (None if self.withdrawals[aid] is None
                               else dict(self.withdrawals[aid])),
                "exploits": [dict(e) for e in self.exploit_events[aid]],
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
            "exposures": self._replay_episodes_for_export(),
            "plans": plans,
            "idempotency": idem,
            "as_of_min": self.as_of_min,
            "as_of_base": {dep_id: {"criticality": row["criticality"],
                                    "windows": list(row["windows"])}
                           for dep_id, row in sorted(self.as_of_base.items())},
            "as_of_history": copy.deepcopy(self.as_of_history),
            "known_min": self.known_min,
            "scan_floor": self.scan_floor,
            "seq_counter": self.seq_counter,
            "accepted_requests": copy.deepcopy(self.accepted_requests),
            "acceptances": copy.deepcopy(self.acceptances),
        }

    def export_document(self):
        state = self.export_state_dict()
        checksum = hashlib.sha256(canonical_json(state).encode("utf-8")).hexdigest()
        return {"format": "exposure.stage4.export", "version": 1,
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
        day = op["day"]
        seq = op.get("seq")
        if kind == "release":
            self._add_release(op["release"])
        elif kind == "advisory":
            self._add_advisory(copy.deepcopy(op["advisory"]), seq)
        elif kind == "amend":
            self._apply_amendment(op["advisory_id"], day,
                                  copy.deepcopy(op["ranges"]), op["severity"], seq)
        elif kind == "withdraw":
            self._apply_withdrawal(op["advisory_id"], day, seq)
        elif kind == "exploited":
            self._apply_exploit(op["advisory_id"], day, op["exploited_day"], seq)
        elif kind == "scan":
            self._do_scan(op["deployment_id"], day, op["packages"], seq)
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
        elif kind == "acceptance":
            self._add_acceptance(copy.deepcopy(op["acceptance"]))
        if seq is not None:
            if seq > self.seq_counter:
                self.seq_counter = seq
            self.accepted_requests.append({"seq": seq, "day": day})
        if day > self.accepted_day:
            self.accepted_day = day
        self._rows_cache.clear()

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
        self._rows_cache.clear()

    def _add_yank(self, yank):
        key = (yank["ecosystem"], yank["package"])
        order_value = self._order(yank["ecosystem"], yank["version"])
        entry = self.release_lookup[key][order_value]
        entry["yanked_day"] = yank["day"]
        self.yanks.append({"ecosystem": yank["ecosystem"], "package": yank["package"],
                           "version": entry["version"], "day": yank["day"]})

    def _add_advisory(self, advisory, seq):
        aid = advisory["advisory_id"]
        ecosystem = advisory["ecosystem"]
        ranges = [{"introduced": r["introduced"], "fixed": r["fixed"]}
                  for r in advisory["ranges"]]
        meta = {
            "advisory_id": aid,
            "ecosystem": ecosystem,
            "package": advisory["package"],
            "ranges": ranges,
            "severity": advisory["severity"],
            "likelihood": advisory["likelihood"],
            "published_day": advisory["published_day"],
            "exploited_day": None,
            "amended_day": None,
            "withdrawn_day": None,
        }
        self.advisories[aid] = meta
        self.advisory_revisions[aid] = [{
            "seq": seq, "day": advisory["published_day"],
            "ranges": [dict(r) for r in ranges],
            "severity": advisory["severity"],
            "parsed": parse_ranges(ranges, ecosystem),
        }]
        self.withdrawals[aid] = None
        self.exploit_events[aid] = []
        self.ranges_parsed[aid] = parse_ranges(ranges, ecosystem)
        key = (ecosystem, meta["package"])
        self.advisories_by_pkg.setdefault(key, []).append(aid)
        self._scan_adv_cache.clear()
        self._scan_candidates_cache.clear()
        self.key_advisory_events.setdefault(key, []).append({
            "seq": seq, "day": advisory["published_day"], "kind": "set",
            "advisory_id": aid,
            "parsed": self.advisory_revisions[aid][0]["parsed"],
            "severity": advisory["severity"]})
        self._invalidate_key_episodes(ecosystem, meta["package"])
        self._rows_cache.clear()

    def _apply_amendment(self, aid, day, ranges, severity, seq):
        meta = self.advisories[aid]
        meta["ranges"] = [{"introduced": r["introduced"], "fixed": r["fixed"]}
                          for r in ranges]
        meta["severity"] = severity
        meta["amended_day"] = day
        parsed = parse_ranges(meta["ranges"], meta["ecosystem"])
        self.ranges_parsed[aid] = parsed
        self.advisory_revisions[aid].append({
            "seq": seq, "day": day,
            "ranges": [{"introduced": r["introduced"], "fixed": r["fixed"]}
                       for r in ranges],
            "severity": severity, "parsed": parsed,
        })
        self.key_advisory_events.setdefault((meta["ecosystem"], meta["package"]), []).append({
            "seq": seq, "day": day, "kind": "set", "advisory_id": aid,
            "parsed": parsed, "severity": severity})
        self._invalidate_key_episodes(meta["ecosystem"], meta["package"])
        self._rows_cache.clear()

    def _apply_withdrawal(self, aid, day, seq):
        meta = self.advisories[aid]
        meta["withdrawn_day"] = day
        self.withdrawals[aid] = {"seq": seq, "day": day}
        self.key_advisory_events.setdefault((meta["ecosystem"], meta["package"]), []).append({
            "seq": seq, "day": day, "kind": "withdraw", "advisory_id": aid,
            "parsed": None, "severity": None})
        self._invalidate_key_episodes(meta["ecosystem"], meta["package"])
        self._rows_cache.clear()

    def _apply_exploit(self, aid, day_request, exploited_day, seq):
        self.advisories[aid]["exploited_day"] = exploited_day
        self.exploit_events[aid].append({"seq": seq, "day": day_request,
                                         "exploited_day": exploited_day})
        self._rows_cache.clear()

    def _do_scan(self, dep_id, day, packages, seq):
        record = {"deployment_id": dep_id, "day": day, "seq": seq,
                  "packages": [{"ecosystem": p["ecosystem"],
                                "package": p["package"],
                                "version": p["version"]} for p in packages]}
        self.scans.append(record)
        self.scans_by_dep.setdefault(dep_id, []).append(record)
        for item in record["packages"]:
            key = (item["ecosystem"], item["package"])
            self.key_deployments.setdefault(key, set()).add(dep_id)
        self._invalidate_dep_episodes(dep_id)
        self._reverse_req_cache.pop(dep_id, None)
        scans = self.scans_by_dep[dep_id]
        latest = max(scans, key=lambda s: (s["day"], s["seq"]))
        dep = self.deployments[dep_id]
        dep["packages"] = {(p["ecosystem"], p["package"]): p["version"]
                           for p in latest["packages"]}
        dep["last_scan_day"] = max(s["day"] for s in scans)
        self._rows_cache.clear()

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

    def _add_acceptance(self, record):
        self.acceptances.append({"deployment_id": record["deployment_id"],
                                 "advisory_id": record["advisory_id"],
                                 "from": record["from"], "until": record["until"],
                                 "day": record["day"], "seq": record["seq"]})
        self._rows_cache.clear()

    def frozen_set(self, day):
        frozen = set()
        for freeze in self.freezes:
            if freeze["from"] <= day <= freeze["until"]:
                frozen.add(freeze["deployment_id"])
        return frozen

    def _invalidate_dep_episodes(self, dep_id):
        self._cutoff_states.clear()
        self._dep_moments.pop(dep_id, None)

    def _invalidate_key_episodes(self, ecosystem, package):
        self._cutoff_states.clear()
        self._dep_moments.clear()

    # -- exposure replay and history reads --

    def _build_replay_context(self, as_of, cutoff):
        context = {"adv_events": {}, "severity": {}, "exploited_day": {},
                   "accepted_until": {}, "adv_by_key": {}, "adv_key": {}}
        for aid, meta in self.advisories.items():
            events = []
            severity = None
            for rev in self.advisory_revisions[aid]:
                if cutoff is not None and rev["seq"] >= cutoff:
                    continue
                if rev["day"] <= as_of:
                    events.append((rev["day"], rev["seq"], "set", rev["parsed"],
                                   rev["severity"]))
                    severity = rev["severity"]
            withdrawal = self.withdrawals[aid]
            if withdrawal is not None and (cutoff is None or withdrawal["seq"] < cutoff) \
                    and withdrawal["day"] <= as_of:
                events.append((withdrawal["day"], withdrawal["seq"], "withdraw",
                               None, None))
            if events:
                events.sort(key=lambda e: (e[0], e[1]))
                context["adv_events"][aid] = events
                key = (meta["ecosystem"], meta["package"])
                context["adv_by_key"].setdefault(key, []).append(aid)
                context["adv_key"][aid] = key
            if severity is not None:
                context["severity"][aid] = severity
            exploited = None
            for event in self.exploit_events[aid]:
                if cutoff is None or event["seq"] < cutoff:
                    exploited = event["exploited_day"]
            if exploited is not None:
                context["exploited_day"][aid] = exploited
        for acc in self.acceptances:
            if cutoff is not None and acc["seq"] >= cutoff:
                continue
            if acc["from"] <= as_of <= acc["until"]:
                key = (acc["deployment_id"], acc["advisory_id"])
                current = context["accepted_until"].get(key)
                if current is None or acc["until"] > current:
                    context["accepted_until"][key] = acc["until"]
        return context

    def _dep_all_moments(self, dep_id):
        cached = self._dep_moments.get(dep_id)
        if cached is not None:
            return cached
        moments = []
        run_keys = set()
        for scan in self.scans_by_dep.get(dep_id, ()):
            packages = {}
            for item in scan["packages"]:
                key = (item["ecosystem"], item["package"])
                packages[key] = item["version"]
                run_keys.add(key)
            moments.append((scan["day"], scan["seq"], 0, packages,
                            (dep_id, scan["seq"])))
        for key in run_keys:
            for ev in self.key_advisory_events.get(key, ()):
                moments.append((ev["day"], ev["seq"], 1, ev["advisory_id"],
                                (ev["day"], ev["seq"], ev["kind"],
                                 ev["parsed"], ev["severity"])))
        moments.sort(key=lambda m: (m[0], m[1]))
        self._dep_moments[dep_id] = moments
        return moments

    def _new_replay_state(self, dep_id):
        return {"dep_id": dep_id, "running": None, "via_map": {},
                "held": {}, "made": [], "adv_state": {}, "run_keys": set(),
                "last_seq": 0, "last_day": -1, "cutoff": None}

    def _build_cutoff_state(self, dep_id, cutoff):
        state = self._new_replay_state(dep_id)
        state["cutoff"] = cutoff
        scans = [s for s in self.scans_by_dep.get(dep_id, ())
                 if cutoff is None or s["seq"] < cutoff]
        scans_sorted = sorted(scans, key=lambda s: (s["day"], s["seq"]))
        moments = []
        for scan in scans_sorted:
            packages = {}
            for item in scan["packages"]:
                key = (item["ecosystem"], item["package"])
                packages[key] = item["version"]
                state["run_keys"].add(key)
            moments.append((scan["day"], scan["seq"], 0, packages,
                            (dep_id, scan["seq"])))
        for key in state["run_keys"]:
            for ev in self.key_advisory_events.get(key, ()):
                if cutoff is not None and ev["seq"] >= cutoff:
                    continue
                moments.append((ev["day"], ev["seq"], 1, ev["advisory_id"],
                                (ev["day"], ev["seq"], ev["kind"],
                                 ev["parsed"], ev["severity"])))
        moments.sort(key=lambda m: (m[0], m[1]))
        for day, seq, kind, payload_a, payload_b in moments:
            self._replay_step(state, day, kind, payload_a, payload_b)
            if seq > state["last_seq"]:
                state["last_seq"] = seq
            if day > state["last_day"]:
                state["last_day"] = day
        return state

    def _cutoff_episodes_for(self, dep_id, cutoff):
        state = self._cutoff_states.get(dep_id)
        if state is not None and state["cutoff"] == cutoff:
            return state["made"]
        if state is None or state["cutoff"] > cutoff:
            state = self._build_cutoff_state(dep_id, cutoff)
            self._cutoff_states[dep_id] = state
            return state["made"]
        last_seq = state["last_seq"]
        new_scans = []
        for scan in reversed(self.scans_by_dep.get(dep_id, ())):
            if scan["seq"] <= last_seq:
                break
            if cutoff is not None and scan["seq"] >= cutoff:
                continue
            new_scans.append(scan)
        new_scans.reverse()
        rebuild = False
        for scan in new_scans:
            if scan["day"] < state["last_day"]:
                rebuild = True
                break
            for item in scan["packages"]:
                key = (item["ecosystem"], item["package"])
                if key not in state["run_keys"]:
                    rebuild = True
                    break
            if rebuild:
                break
        new_adv = []
        if not rebuild:
            for key in state["run_keys"]:
                for ev in reversed(self.key_advisory_events.get(key, ())):
                    if ev["seq"] <= last_seq:
                        break
                    if cutoff is not None and ev["seq"] >= cutoff:
                        continue
                    if ev["day"] < state["last_day"]:
                        rebuild = True
                        break
                    new_adv.append(ev)
                if rebuild:
                    break
        if rebuild:
            state = self._build_cutoff_state(dep_id, cutoff)
            self._cutoff_states[dep_id] = state
            return state["made"]
        if not new_scans and not new_adv:
            state["cutoff"] = cutoff
            return state["made"]
        moments = []
        for scan in new_scans:
            packages = {}
            for item in scan["packages"]:
                key = (item["ecosystem"], item["package"])
                packages[key] = item["version"]
            moments.append((scan["day"], scan["seq"], 0, packages,
                            (dep_id, scan["seq"])))
        for ev in new_adv:
            moments.append((ev["day"], ev["seq"], 1, ev["advisory_id"],
                            (ev["day"], ev["seq"], ev["kind"], ev["parsed"],
                             ev["severity"])))
        moments.sort(key=lambda m: (m[0], m[1]))
        for day, seq, kind, payload_a, payload_b in moments:
            self._replay_step(state, day, kind, payload_a, payload_b)
            if seq > state["last_seq"]:
                state["last_seq"] = seq
            if day > state["last_day"]:
                state["last_day"] = day
        state["cutoff"] = cutoff
        return state["made"]

    def _replay_deployment(self, dep_id, as_of, cutoff, context=None):
        state = self._new_replay_state(dep_id)
        for day, seq, kind, payload_a, payload_b in self._dep_all_moments(dep_id):
            if day > as_of or (cutoff is not None and seq >= cutoff):
                continue
            self._replay_step(state, day, kind, payload_a, payload_b)
        return state["made"]

    def _build_row_context(self, as_of, cutoff):
        context = {"severity": {}, "exploited_day": {}, "accepted_until": {}}
        for aid, meta in self.advisories.items():
            severity = None
            for rev in self.advisory_revisions[aid]:
                if cutoff is not None and rev["seq"] >= cutoff:
                    continue
                if rev["day"] <= as_of:
                    severity = rev["severity"]
            if severity is not None:
                context["severity"][aid] = severity
            exploited = None
            for event in self.exploit_events[aid]:
                if cutoff is None or event["seq"] < cutoff:
                    exploited = event["exploited_day"]
            if exploited is not None:
                context["exploited_day"][aid] = exploited
        for acc in self.acceptances:
            if cutoff is not None and acc["seq"] >= cutoff:
                continue
            if acc["from"] <= as_of <= acc["until"]:
                key = (acc["deployment_id"], acc["advisory_id"])
                current = context["accepted_until"].get(key)
                if current is None or acc["until"] > current:
                    context["accepted_until"][key] = acc["until"]
        return context

    def rows_at(self, as_of, cutoff=None):
        cache_key = (cutoff, as_of)
        cached = self._rows_cache.get(cache_key)
        if cached is not None:
            return cached
        if len(self._rows_cache) >= 4:
            self._rows_cache.clear()
        row_context = self._build_row_context(as_of, cutoff)
        rows = []
        for dep_id in sorted(self.deployments):
            if cutoff is None:
                episodes = self._current_episodes(dep_id)
            else:
                episodes = self._cutoff_episodes_for(dep_id, cutoff)
            for record in episodes:
                if record["opened_day"] > as_of:
                    continue
                if record["closed"] is not None and record["closed"] <= as_of:
                    continue
                last = None
                for change in record["changes"]:
                    if change["day"] <= as_of:
                        last = change
                    else:
                        break
                if last is None:
                    continue
                aid = record["advisory_id"]
                advisory = self.advisories[aid]
                severity = row_context["severity"].get(aid, advisory["severity"])
                fix_by = record["opened_day"] + self._delta(severity)
                exploited_day = row_context["exploited_day"].get(aid)
                exploited = exploited_day is not None and exploited_day <= as_of
                accepted_until = row_context["accepted_until"].get((dep_id, aid))
                overdue = as_of > fix_by and accepted_until is None
                rows.append({
                    "deployment_id": dep_id,
                    "advisory_id": aid,
                    "ecosystem": record["ecosystem"],
                    "package": record["package"],
                    "version": last["version"],
                    "via": list(last["via"]),
                    "opened_day": record["opened_day"],
                    "fix_by": fix_by,
                    "exploited": exploited,
                    "overdue": overdue,
                    "accepted_until": accepted_until,
                    "severity": severity,
                })
        rows.sort(key=lambda r: (r["deployment_id"], r["advisory_id"]))
        self._rows_cache[cache_key] = rows
        return rows

    def _plan_exposures(self, day):
        return self.rows_at(day, None)

    def _open_exposure_exists(self, dep_id, adv_id):
        advisory = self.advisories.get(adv_id)
        if advisory is None:
            return False
        as_of = self.accepted_day
        scans = [s for s in self.scans_by_dep.get(dep_id, ()) if s["day"] <= as_of]
        if not scans:
            return False
        key = (advisory["ecosystem"], advisory["package"])
        moments = []
        for scan in scans:
            packages = {(p["ecosystem"], p["package"]): p["version"]
                        for p in scan["packages"]}
            moments.append((scan["day"], scan["seq"], 0, packages, None))
        for rev in self.advisory_revisions[adv_id]:
            if rev["day"] <= as_of:
                moments.append((rev["day"], rev["seq"], 1,
                                (rev["parsed"], rev["severity"]), None))
        withdrawal = self.withdrawals[adv_id]
        if withdrawal is not None and withdrawal["day"] <= as_of:
            moments.append((withdrawal["day"], withdrawal["seq"], 1, None, None))
        moments.sort(key=lambda m: (m[0], m[1]))
        running = None
        adv_state = None
        held = False
        for day, _seq, kind, payload, _other in moments:
            if kind == 0:
                running = payload
                version_text = running.get(key)
                ok = (running is not None and version_text is not None
                      and adv_state is not None
                      and in_ranges(self._order(key[0], version_text), adv_state[0]))
                if not ok:
                    held = False
                else:
                    held = True
            else:
                adv_state = payload
                if running is None:
                    continue
                version_text = running.get(key)
                ok = (version_text is not None and adv_state is not None
                      and in_ranges(self._order(key[0], version_text), adv_state[0]))
                if not ok:
                    held = False
                else:
                    held = True
        return held

    def _cutoff_for_known(self, known):
        for request in self.accepted_requests:
            if request["day"] > known:
                return request["seq"]
        return None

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

    def _deployment_view_as_of(self, dep_id, as_of):
        dep = self.deployments[dep_id]
        criticality, windows = self._deployment_state_at(dep_id, as_of)
        scans = [s for s in self.scans_by_dep.get(dep_id, ()) if s["day"] <= as_of]
        packages = []
        last_scan_day = None
        if scans:
            latest = max(scans, key=lambda s: (s["day"], s["seq"]))
            last_scan_day = latest["day"]
            packages = sorted(
                [{"ecosystem": item["ecosystem"], "package": item["package"],
                  "version": item["version"]} for item in latest["packages"]],
                key=lambda item: (item["ecosystem"], item["package"]))
        return {
            "deployment_id": dep["deployment_id"],
            "team_id": dep["team_id"],
            "criticality": criticality,
            "windows": list(windows),
            "packages": packages,
            "last_scan_day": last_scan_day,
        }

    @staticmethod
    def _public_row(row):
        return {
            "deployment_id": row["deployment_id"],
            "advisory_id": row["advisory_id"],
            "ecosystem": row["ecosystem"],
            "package": row["package"],
            "version": row["version"],
            "via": list(row["via"]),
            "opened_day": row["opened_day"],
            "fix_by": row["fix_by"],
            "exploited": row["exploited"],
            "overdue": row["overdue"],
            "accepted_until": row["accepted_until"],
        }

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

    def _op(self, route, params, body, query, caller, seq):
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
            }
            self._add_advisory(advisory, seq)
            return 201, {"advisory": _advisory_view(self.advisories[adv_id])}, \
                {"kind": "advisory", "day": day,
                 "advisory": copy.deepcopy(advisory)}

        if route == "amendments":
            adv_id = params["advisory_id"]
            advisory = self.advisories[adv_id]
            day = body["day"]
            if advisory["withdrawn_day"] is not None:
                raise ApiError(409, "withdrawn", "advisory is withdrawn")
            new_ranges = ([{"introduced": r["introduced"], "fixed": r["fixed"]}
                           for r in body["ranges"]] if "ranges" in body
                          else [{"introduced": r["introduced"], "fixed": r["fixed"]}
                                for r in advisory["ranges"]])
            new_severity = body["severity"] if "severity" in body else advisory["severity"]
            self._apply_amendment(adv_id, day, new_ranges, new_severity, seq)
            return 200, {"advisory": _advisory_view(advisory)}, \
                {"kind": "amend", "day": day, "advisory_id": adv_id,
                 "ranges": copy.deepcopy(new_ranges), "severity": new_severity}

        if route == "withdrawal":
            adv_id = params["advisory_id"]
            advisory = self.advisories[adv_id]
            day = body["day"]
            if advisory["withdrawn_day"] is not None:
                raise ApiError(409, "withdrawn", "advisory is withdrawn")
            self._apply_withdrawal(adv_id, day, seq)
            return 200, {"advisory": _advisory_view(advisory)}, \
                {"kind": "withdraw", "day": day, "advisory_id": adv_id}

        if route == "exploited":
            adv_id = params["advisory_id"]
            advisory = self.advisories[adv_id]
            day = body["day"]
            if advisory["withdrawn_day"] is not None:
                raise ApiError(409, "withdrawn", "advisory is withdrawn")
            if advisory["exploited_day"] is not None:
                raise ApiError(409, "already_exploited", "advisory already exploited")
            value = body["since"] if "since" in body else day
            if "since" in body and value < advisory["published_day"]:
                raise ApiError(409, "before_publication",
                               "since is before publication")
            self._apply_exploit(adv_id, day, value, seq)
            return 200, {"advisory": _advisory_view(advisory)}, \
                {"kind": "exploited", "day": day, "advisory_id": adv_id,
                 "exploited_day": value}

        if route == "scans":
            dep_id = params["deployment_id"]
            day = body["day"]
            packages = self._packages_from_body(body["packages"])
            for item in packages:
                key = (item["ecosystem"], item["package"])
                order_value = self._order(item["ecosystem"], item["version"])
                if order_value not in self.release_lookup.get(key, {}):
                    raise ApiError(409, "unknown_release", "package version not released")
            self._do_scan(dep_id, day, packages, seq)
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

        if route == "acceptances":
            dep_id = body["deployment_id"]
            adv_id = body["advisory_id"]
            day = body["day"]
            dep = self.deployments.get(dep_id)
            if dep is None:
                raise ApiError(404, "not_found", "unknown deployment")
            if caller[0] == "team" and dep["team_id"] != caller[1]:
                raise ApiError(404, "not_found", "unknown deployment")
            if not self._open_exposure_exists(dep_id, adv_id):
                raise ApiError(409, "not_exposed", "deployment has no open exposure")
            record = {"deployment_id": dep_id, "advisory_id": adv_id,
                      "from": day, "until": body["until"], "day": day, "seq": seq}
            self._add_acceptance(record)
            return 201, {"acceptance": {"deployment_id": dep_id,
                                        "advisory_id": adv_id,
                                        "from": day, "until": body["until"]}}, \
                {"kind": "acceptance", "day": day,
                 "acceptance": copy.deepcopy(record)}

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
        known = query.get("known")
        if as_of is None:
            read_day = self.accepted_day
            cutoff = None
        else:
            read_day = as_of
            cutoff = None if known is None else self._cutoff_for_known(known)
        rows = self.rows_at(read_day, cutoff)
        filtered = []
        for row in rows:
            if dep_filter is not None and row["deployment_id"] != dep_filter:
                continue
            if caller[0] == "team":
                if self.deployments[row["deployment_id"]]["team_id"] != caller[1]:
                    continue
            if eco_filter is not None and row["ecosystem"] != eco_filter:
                continue
            filtered.append(row)
        if after is not None:
            keys = [(r["deployment_id"], r["advisory_id"]) for r in filtered]
            index = bisect.bisect_right(keys, after)
            filtered = filtered[index:]
        page = filtered[:limit]
        has_more = len(filtered) > limit
        return 200, {"exposures": [self._public_row(r) for r in page],
                     "has_more": has_more}, None

    def _op_summary(self, query):
        as_of = query.get("as_of") if query else None
        known = query.get("known") if query else None
        if as_of is None:
            day = self.accepted_day
            cutoff = None
        else:
            day = as_of
            cutoff = None if known is None else self._cutoff_for_known(known)
        rows = self.rows_at(day, cutoff)
        overdue = 0
        exploited_open = 0
        risk = 0
        for row in rows:
            exploited = row["exploited"]
            if exploited:
                exploited_open += 1
            if row["overdue"]:
                overdue += 1
            if row["accepted_until"] is None:
                criticality = self._deployment_state_at(row["deployment_id"], day)[0]
                risk += (criticality * row["severity"]
                         * (10 if exploited else 1)
                         * (5 if day > row["fix_by"] else 1))
        return 200, {"day": day, "open_exposures": len(rows), "overdue": overdue,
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
            advisory_for_body = None
            if "advisory_id" in params:
                advisory_for_body = self.advisories.get(params["advisory_id"])
                if advisory_for_body is None:
                    raise ApiError(404, "not_found", "unknown advisory")
            body = None
            key = None
            canon = None
            query_data = None
            if method == "POST":
                body = _parse_json(raw_body)
                validate_body(route, body, advisory_for_body)
                if route in IDEMPOTENT_ROUTES:
                    raw_key = headers.get("Idempotency-Key")
                    if type(raw_key) is not str or not (1 <= len(raw_key) <= 200):
                        raise validation_failed("invalid Idempotency-Key")
                    key = raw_key
                    canon = canonical_json(body)
            else:
                if route == "exposures":
                    query_data = _parse_exposures_query(
                        query, self.accepted_day, self.as_of_min, self.known_min)
                elif route == "summary":
                    query_data = _parse_summary_query(
                        query, self.accepted_day, self.as_of_min, self.known_min)
                elif route == "get_deployment":
                    query_data = _parse_as_of_only_query(
                        query, self.accepted_day, self.as_of_min)
            caller_id = _caller_str(caller)
            if route in IDEMPOTENT_ROUTES:
                existing = self.idempotency.get((caller_id, key))
                if existing is not None:
                    if existing["path"] != path or existing["body_canon"] != canon:
                        raise ApiError(409, "idempotency_key_reuse",
                                       "idempotency key reused with another request")
                    return existing["status"], copy.deepcopy(existing["body"])
            next_seq = self.seq_counter + 1
            try:
                if route in IDEMPOTENT_ROUTES:
                    day = body["day"]
                    if route == "scans":
                        if day < self.accepted_day - 14 or day < self.scan_floor:
                            raise ApiError(409, "stale_time",
                                           "day is lower than accepted day")
                    elif day < self.accepted_day:
                        raise ApiError(409, "stale_time",
                                       "day is lower than accepted day")
                status, response, op = self._op(
                    route, params, body, query_data, caller, next_seq)
            except ApiError as exc:
                if route in IDEMPOTENT_ROUTES:
                    idem = {"caller": caller_id, "key": key, "path": path,
                            "body_canon": canon, "status": exc.status,
                            "body": exc.body()}
                    self._apply_idem(idem)
                    self.store.append({"op": None, "idem": idem})
                return exc.status, exc.body()
            if op is not None:
                op["seq"] = next_seq
                self.seq_counter = next_seq
                self.accepted_requests.append({"seq": next_seq,
                                               "day": body["day"]})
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
