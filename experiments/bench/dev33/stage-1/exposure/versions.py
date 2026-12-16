"""Version parsing and comparison (spec section 3)."""
from __future__ import annotations

import re

VERSION_RE = re.compile(r"^(0|[1-9][0-9]{0,8})\.(0|[1-9][0-9]{0,8})\.(0|[1-9][0-9]{0,8})$")


def parse_version(text):
    """Return (major, minor, patch) or raise ValueError."""
    if not isinstance(text, str):
        raise ValueError("version must be a string")
    found = VERSION_RE.fullmatch(text)
    if not found:
        raise ValueError("invalid version")
    return tuple(int(part) for part in found.groups())


def is_version(text):
    """Whether `text` is a valid version string."""
    try:
        parse_version(text)
        return True
    except ValueError:
        return False


def version_newer(a, b):
    """Whether version `a` is newer than version `b`."""
    return parse_version(a) > parse_version(b)


def version_in_range(version, rng):
    """Whether `version` lies inside one range dict."""
    at = parse_version(version)
    introduced = rng["introduced"]
    fixed = rng["fixed"]
    if introduced is not None and at < parse_version(introduced):
        return False
    if fixed is not None and at >= parse_version(fixed):
        return False
    return True


def version_in_ranges(version, ranges):
    """Whether `version` lies inside any of `ranges`."""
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
