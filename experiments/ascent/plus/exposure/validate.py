import json
import re

from versions import fix_by_day, in_ranges, parse_version

NAME_RE = re.compile(r"[a-z0-9][a-z0-9-]{0,63}")
ID_RE = re.compile(r"[A-Za-z0-9_.:-]{1,64}")

RESET_KEYS = {"teams", "deployments", "feed_token", "scanner_token", "ops_token"}


def is_int(value):
    return type(value) is int


def is_str(value):
    return type(value) is str


def _deny_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate object field")
        result[key] = value
    return result


def _deny_constant(value):
    raise ValueError("invalid JSON constant")


def parse_json(raw):
    if not isinstance(raw, (bytes, bytearray)):
        raise ValueError("body must be bytes")
    try:
        text = raw.decode("utf-8")
    except Exception as exc:
        raise ValueError("body is not utf-8") from exc
    try:
        return json.loads(text, object_pairs_hook=_deny_duplicate_keys,
                          parse_constant=_deny_constant)
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("malformed JSON") from exc


def require_object(value, label="body"):
    if not isinstance(value, dict):
        raise ValueError(f"{label} must be an object")
    return value


def require_exact_fields(value, required, optional=(), label="body"):
    require_object(value, label)
    allowed = set(required) | set(optional)
    keys = set(value)
    if not set(required) <= keys:
        raise ValueError(f"{label} is missing a field")
    if not keys <= allowed:
        raise ValueError(f"{label} has an unnamed field")
    return value


def validate_id(value, label="id"):
    if not is_str(value) or ID_RE.fullmatch(value) is None:
        raise ValueError(f"{label} is invalid")
    return value


def validate_name(value, label="package"):
    if not is_str(value) or NAME_RE.fullmatch(value) is None:
        raise ValueError(f"{label} is invalid")
    return value


def validate_version(value, label="version"):
    if not is_str(value):
        raise ValueError(f"{label} is invalid")
    try:
        parse_version(value)
    except ValueError as exc:
        raise ValueError(f"{label} is invalid") from exc
    return value


def validate_day(value, label="day"):
    if not is_int(value) or value < 0:
        raise ValueError(f"{label} is invalid")
    return value


def validate_token_text(value, label="token"):
    if not is_str(value) or value == "":
        raise ValueError(f"{label} is invalid")
    return value


def validate_criticality(value):
    if not is_int(value) or not 1 <= value <= 5:
        raise ValueError("criticality is invalid")
    return value


def validate_windows(value):
    if not isinstance(value, list) or not value:
        raise ValueError("windows is invalid")
    seen = set()
    out = []
    for item in value:
        if not is_int(item) or not 0 <= item <= 6 or item in seen:
            raise ValueError("windows is invalid")
        seen.add(item)
        out.append(item)
    return out


def validate_ranges(value):
    if not isinstance(value, list) or not 1 <= len(value) <= 10:
        raise ValueError("ranges is invalid")
    out = []
    for item in value:
        require_exact_fields(item, {"introduced", "fixed"}, label="range")
        introduced = item["introduced"]
        fixed = item["fixed"]
        if introduced is not None:
            validate_version(introduced, "introduced")
        if fixed is not None:
            validate_version(fixed, "fixed")
        if introduced is not None and fixed is not None:
            if not parse_version(introduced) < parse_version(fixed):
                raise ValueError("range is invalid")
        out.append({"introduced": introduced, "fixed": fixed})
    return out


def validate_reset_body(value):
    require_exact_fields(value, RESET_KEYS)
    teams_in = value["teams"]
    deps_in = value["deployments"]
    if not isinstance(teams_in, list):
        raise ValueError("teams must be a list")
    if not isinstance(deps_in, list):
        raise ValueError("deployments must be a list")

    teams = []
    team_ids = set()
    all_ids_tokens = []
    for item in teams_in:
        require_exact_fields(item, {"team_id", "token"}, label="team")
        team_id = validate_id(item["team_id"], "team_id")
        token = validate_token_text(item["token"], "token")
        if team_id in team_ids:
            raise ValueError("duplicate team_id")
        team_ids.add(team_id)
        all_ids_tokens.append(team_id)
        all_ids_tokens.append(token)
        teams.append({"team_id": team_id, "token": token})

    deployments = []
    dep_ids = set()
    for item in deps_in:
        require_exact_fields(item, {"deployment_id", "team_id", "criticality", "windows"},
                             label="deployment")
        dep_id = validate_id(item["deployment_id"], "deployment_id")
        team_id = item["team_id"]
        if not is_str(team_id) or team_id not in team_ids:
            raise ValueError("deployment team_id is not a listed team")
        criticality = validate_criticality(item["criticality"])
        windows = validate_windows(item["windows"])
        if dep_id in dep_ids:
            raise ValueError("duplicate deployment_id")
        dep_ids.add(dep_id)
        all_ids_tokens.append(dep_id)
        deployments.append({"deployment_id": dep_id, "team_id": team_id,
                            "criticality": criticality, "windows": windows})

    feed_token = validate_token_text(value["feed_token"], "feed_token")
    scanner_token = validate_token_text(value["scanner_token"], "scanner_token")
    ops_token = validate_token_text(value["ops_token"], "ops_token")
    all_ids_tokens.extend((feed_token, scanner_token, ops_token))
    if len(set(all_ids_tokens)) != len(all_ids_tokens):
        raise ValueError("ids and tokens must be unique")

    return {"teams": teams, "deployments": deployments,
            "feed_token": feed_token, "scanner_token": scanner_token,
            "ops_token": ops_token}


def validate_release_body(value):
    require_exact_fields(value, {"package", "version", "day"})
    return {"package": validate_name(value["package"]),
            "version": validate_version(value["version"]),
            "day": validate_day(value["day"])}


def validate_advisory_body(value):
    require_exact_fields(value, {"advisory_id", "package", "ranges", "severity",
                                 "likelihood", "day"})
    severity = value["severity"]
    likelihood = value["likelihood"]
    if not is_int(severity) or not 0 <= severity <= 100:
        raise ValueError("severity is invalid")
    if not is_int(likelihood) or not 0 <= likelihood <= 1000:
        raise ValueError("likelihood is invalid")
    return {"advisory_id": validate_id(value["advisory_id"], "advisory_id"),
            "package": validate_name(value["package"]),
            "ranges": validate_ranges(value["ranges"]),
            "severity": severity,
            "likelihood": likelihood,
            "day": validate_day(value["day"])}


def validate_exploited_body(value):
    require_exact_fields(value, {"day"})
    return {"day": validate_day(value["day"])}


def validate_scan_body(value):
    require_exact_fields(value, {"day", "packages"})
    day = validate_day(value["day"])
    packages_in = value["packages"]
    if not isinstance(packages_in, list):
        raise ValueError("packages must be a list")
    packages = []
    seen = set()
    for item in packages_in:
        require_exact_fields(item, {"package", "version"}, label="package entry")
        package = validate_name(item["package"])
        version = validate_version(item["version"])
        if package in seen:
            raise ValueError("duplicate package")
        seen.add(package)
        packages.append({"package": package, "version": version})
    return {"day": day, "packages": packages}


def validate_change_body(value):
    require_object(value)
    allowed = {"day", "criticality", "windows"}
    if not set(value) <= allowed:
        raise ValueError("change has an unnamed field")
    if "day" not in value:
        raise ValueError("change is missing day")
    if "criticality" not in value and "windows" not in value:
        raise ValueError("change must carry criticality or windows")
    out = {"day": validate_day(value["day"])}
    if "criticality" in value:
        out["criticality"] = validate_criticality(value["criticality"])
    if "windows" in value:
        out["windows"] = validate_windows(value["windows"])
    return out


def validate_token_body(value):
    require_object(value)
    keys = set(value)
    if keys == {"team_id", "token", "day"}:
        return {"target": "team",
                "team_id": validate_id(value["team_id"], "team_id"),
                "token": validate_token_text(value["token"]),
                "day": validate_day(value["day"])}
    if keys == {"role", "token", "day"}:
        role = value["role"]
        if role not in ("feed", "scanner"):
            raise ValueError("role is invalid")
        return {"target": "role", "role": role,
                "token": validate_token_text(value["token"]),
                "day": validate_day(value["day"])}
    raise ValueError("token request body is invalid")


def validate_plan_body(value):
    require_exact_fields(value, {"day", "slots"})
    slots = value["slots"]
    if not is_int(slots) or not 0 <= slots <= 1000:
        raise ValueError("slots is invalid")
    return {"day": validate_day(value["day"]), "slots": slots}


def validate_exposure_list_query(limit_text, after_text):
    limit = 100
    if limit_text is not None:
        if not is_str(limit_text) or re.fullmatch(r"[0-9]+", limit_text) is None:
            raise ValueError("limit is invalid")
        limit = int(limit_text)
        if not 1 <= limit <= 500:
            raise ValueError("limit is invalid")
    after = None
    if after_text is not None:
        if not is_str(after_text):
            raise ValueError("after is invalid")
        parts = after_text.split("/")
        if len(parts) != 2:
            raise ValueError("after is invalid")
        for part in parts:
            if ID_RE.fullmatch(part) is None:
                raise ValueError("after is invalid")
        after = (parts[0], parts[1])
    return limit, after
