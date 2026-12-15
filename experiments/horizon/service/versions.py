import functools
import re

_VERSION = re.compile(r"(0|[1-9][0-9]{0,8})\.(0|[1-9][0-9]{0,8})\.(0|[1-9][0-9]{0,8})")


@functools.lru_cache(maxsize=None)
def parse_version(text):
    if not isinstance(text, str):
        raise ValueError("version must be a string")
    match = _VERSION.fullmatch(text)
    if match is None:
        raise ValueError("invalid version")
    return tuple(int(part) for part in match.groups())


version_key = parse_version


def is_version(text):
    try:
        parse_version(text)
        return True
    except ValueError:
        return False


def in_range(version, rng):
    at = parse_version(version)
    introduced = rng["introduced"]
    fixed = rng["fixed"]
    if introduced is not None and at < parse_version(introduced):
        return False
    if fixed is not None and at >= parse_version(fixed):
        return False
    return True


def in_ranges(version, ranges):
    at = parse_version(version)
    for rng in ranges:
        introduced = rng["introduced"]
        fixed = rng["fixed"]
        if introduced is not None and at < parse_version(introduced):
            continue
        if fixed is not None and at >= parse_version(fixed):
            continue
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
