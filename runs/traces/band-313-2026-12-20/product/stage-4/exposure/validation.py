"""Strict request-body validation for Stage 3."""
from __future__ import annotations

from .versions import (
    ECOSYSTEMS,
    parse_version,
    valid_ecosystem,
    valid_id,
    valid_package,
    valid_version,
)


class ValidationFailed(Exception):
    pass


def _fail():
    raise ValidationFailed("validation failed")


def is_int(value):
    return type(value) is int


def _require_dict(value, keys, optional=()):
    if not isinstance(value, dict):
        _fail()
    allowed = set(keys) | set(optional)
    if not set(value.keys()) <= allowed:
        _fail()
    if not set(keys) <= set(value.keys()):
        _fail()
    return value


def _day(value):
    if not is_int(value) or value < 0:
        _fail()
    return value


def _criticality(value):
    if not is_int(value) or not 1 <= value <= 5:
        _fail()
    return value


def _windows(value):
    if not isinstance(value, list) or not value:
        _fail()
    seen = set()
    result = []
    for item in value:
        if not is_int(item) or not 0 <= item <= 6 or item in seen:
            _fail()
        seen.add(item)
        result.append(item)
    return result


def _ecosystem(value):
    if not valid_ecosystem(value):
        _fail()
    return value


def _version(value, ecosystem):
    if not isinstance(value, str) or not valid_version(value, ecosystem):
        _fail()
    return value


def _package(value):
    if not isinstance(value, str) or not valid_package(value):
        _fail()
    return value


def _id(value):
    if not isinstance(value, str) or not valid_id(value):
        _fail()
    return value


def _range(value, ecosystem):
    if not isinstance(value, dict):
        _fail()
    if set(value.keys()) != {"introduced", "fixed"}:
        _fail()
    introduced = value["introduced"]
    fixed = value["fixed"]
    if introduced is not None:
        _version(introduced, ecosystem)
    if fixed is not None:
        _version(fixed, ecosystem)
    if introduced is not None and fixed is not None and \
            parse_version(introduced, ecosystem) >= \
            parse_version(fixed, ecosystem):
        _fail()
    return {"introduced": introduced, "fixed": fixed}


def _ranges(value, ecosystem):
    if not isinstance(value, list) or not 1 <= len(value) <= 10:
        _fail()
    return [_range(one, ecosystem) for one in value]


def _requires(value, ecosystem, own_package):
    if not isinstance(value, list) or len(value) > 10:
        _fail()
    seen = set()
    result = []
    for item in value:
        if not isinstance(item, dict) or \
                set(item.keys()) != {"package", "range"}:
            _fail()
        package = _package(item["package"])
        if package == own_package or package in seen:
            _fail()
        seen.add(package)
        result.append({"package": package,
                       "range": _range(item["range"], ecosystem)})
    return result


def validate_reset(body):
    if not isinstance(body, dict):
        _fail()
    if set(body.keys()) != {"teams", "deployments", "feed_token", "scanner_token",
                            "ops_token"}:
        _fail()
    tokens = []
    for key in ("feed_token", "scanner_token", "ops_token"):
        token = body[key]
        if not isinstance(token, str) or token == "":
            _fail()
        tokens.append(token)
    teams = body["teams"]
    if not isinstance(teams, list):
        _fail()
    team_ids = set()
    clean_teams = []
    for team in teams:
        if not isinstance(team, dict) or set(team.keys()) != {"team_id", "token"}:
            _fail()
        team_id = _id(team["team_id"])
        token = team["token"]
        if not isinstance(token, str) or token == "":
            _fail()
        if team_id in team_ids:
            _fail()
        team_ids.add(team_id)
        tokens.append(token)
        clean_teams.append({"team_id": team_id, "token": token})
    if len(set(tokens)) != len(tokens):
        _fail()
    deployments = body["deployments"]
    if not isinstance(deployments, list):
        _fail()
    deployment_ids = set()
    clean_deployments = []
    for deployment in deployments:
        if not isinstance(deployment, dict) or set(deployment.keys()) != {
                "deployment_id", "team_id", "criticality", "windows"}:
            _fail()
        deployment_id = _id(deployment["deployment_id"])
        team_id = _id(deployment["team_id"])
        if deployment_id in deployment_ids or team_id not in team_ids:
            _fail()
        deployment_ids.add(deployment_id)
        clean_deployments.append({
            "deployment_id": deployment_id,
            "team_id": team_id,
            "criticality": _criticality(deployment["criticality"]),
            "windows": _windows(deployment["windows"]),
        })
    return {
        "teams": clean_teams,
        "deployments": clean_deployments,
        "feed_token": body["feed_token"],
        "scanner_token": body["scanner_token"],
        "ops_token": body["ops_token"],
    }


def validate_release(body):
    _require_dict(body, {"package", "version", "day"},
                  optional=("ecosystem", "requires"))
    ecosystem = _ecosystem(body.get("ecosystem", "plain"))
    package = _package(body["package"])
    version = _version(body["version"], ecosystem)
    requires = _requires(body.get("requires", []), ecosystem, package)
    return {"ecosystem": ecosystem,
            "package": package,
            "version": version,
            "day": _day(body["day"]),
            "requires": requires}


def validate_advisory(body):
    _require_dict(body, {"advisory_id", "package", "ranges", "severity",
                         "likelihood", "day"}, optional=("ecosystem",))
    ecosystem = _ecosystem(body.get("ecosystem", "plain"))
    severity = body["severity"]
    likelihood = body["likelihood"]
    if not is_int(severity) or not 0 <= severity <= 100:
        _fail()
    if not is_int(likelihood) or not 0 <= likelihood <= 1000:
        _fail()
    return {"advisory_id": _id(body["advisory_id"]),
            "ecosystem": ecosystem,
            "package": _package(body["package"]),
            "ranges": _ranges(body["ranges"], ecosystem),
            "severity": severity,
            "likelihood": likelihood,
            "day": _day(body["day"])}


def validate_exploited(body):
    _require_dict(body, {"day"}, optional=("since",))
    day = _day(body["day"])
    clean = {"day": day}
    if "since" in body:
        since = body["since"]
        if not is_int(since) or not 0 <= since <= day:
            _fail()
        clean["since"] = since
    return clean


def validate_scan(body):
    _require_dict(body, {"day", "packages"})
    day = _day(body["day"])
    packages = body["packages"]
    if not isinstance(packages, list):
        _fail()
    seen = set()
    clean = {}
    for item in packages:
        if not isinstance(item, dict) or not (
                set(item.keys()) == {"package", "version"} or
                set(item.keys()) == {"ecosystem", "package", "version"}):
            _fail()
        ecosystem = _ecosystem(item.get("ecosystem", "plain"))
        package = _package(item["package"])
        version = _version(item["version"], ecosystem)
        key = (ecosystem, package)
        if key in seen:
            _fail()
        seen.add(key)
        clean[key] = version
    ordered = [{"ecosystem": ecosystem, "package": package,
                "version": clean[(ecosystem, package)]}
               for ecosystem, package in sorted(clean)]
    return {"day": day, "packages": ordered}


def validate_change(body):
    if not isinstance(body, dict):
        _fail()
    if not set(body.keys()) <= {"day", "criticality", "windows"}:
        _fail()
    if "day" not in body or ("criticality" not in body and
                             "windows" not in body):
        _fail()
    clean = {"day": _day(body["day"])}
    if "criticality" in body:
        clean["criticality"] = _criticality(body["criticality"])
    if "windows" in body:
        clean["windows"] = _windows(body["windows"])
    return clean


def validate_token(body):
    if not isinstance(body, dict):
        _fail()
    if not set(body.keys()) <= {"day", "token", "role", "team_id"}:
        _fail()
    if not {"day", "token"} <= set(body.keys()):
        _fail()
    if ("role" in body) == ("team_id" in body):
        _fail()
    day = _day(body["day"])
    token = body["token"]
    if not isinstance(token, str) or token == "":
        _fail()
    if "role" in body:
        role = body["role"]
        if role not in ("feed", "scanner"):
            _fail()
        return {"day": day, "token": token, "kind": "role", "name": role}
    team_id = _id(body["team_id"])
    return {"day": day, "token": token, "kind": "team", "name": team_id}


def validate_plan(body):
    _require_dict(body, {"day", "slots"})
    slots = body["slots"]
    if not is_int(slots) or not 0 <= slots <= 1000:
        _fail()
    return {"day": _day(body["day"]), "slots": slots}


def validate_yank(body):
    _require_dict(body, {"package", "version", "day"}, optional=("ecosystem",))
    ecosystem = _ecosystem(body.get("ecosystem", "plain"))
    return {"ecosystem": ecosystem,
            "package": _package(body["package"]),
            "version": _version(body["version"], ecosystem),
            "day": _day(body["day"])}


def validate_freeze(body):
    _require_dict(body, {"deployment_id", "from", "until", "day"})
    deployment_id = _id(body["deployment_id"])
    day = _day(body["day"])
    start = _day(body["from"])
    until = _day(body["until"])
    if start < day or until < start:
        _fail()
    return {"deployment_id": deployment_id, "from": start,
            "until": until, "day": day}


def validate_amendment(body, ecosystem):
    if not isinstance(body, dict):
        _fail()
    if not set(body.keys()) <= {"day", "ranges", "severity"} or \
            "day" not in body or \
            ("ranges" not in body and "severity" not in body):
        _fail()
    clean = {"day": _day(body["day"])}
    if "ranges" in body:
        clean["ranges"] = _ranges(body["ranges"], ecosystem)
    if "severity" in body:
        severity = body["severity"]
        if not is_int(severity) or not 0 <= severity <= 100:
            _fail()
        clean["severity"] = severity
    return clean


def validate_withdrawal(body):
    _require_dict(body, {"day"})
    return {"day": _day(body["day"])}


def validate_acceptance(body):
    _require_dict(body, {"deployment_id", "advisory_id", "until", "day"})
    deployment_id = _id(body["deployment_id"])
    advisory_id = _id(body["advisory_id"])
    day = _day(body["day"])
    until = _day(body["until"])
    if until < day:
        _fail()
    return {"deployment_id": deployment_id, "advisory_id": advisory_id,
            "until": until, "day": day}
