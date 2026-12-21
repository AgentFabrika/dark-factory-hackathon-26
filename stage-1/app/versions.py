"""Version helpers for Exposure (spec §3)."""

import re

_VERSION_RE = re.compile(r"(0|[1-9][0-9]{0,8})\.(0|[1-9][0-9]{0,8})\.(0|[1-9][0-9]{0,8})")


def parse_version(text):
    """Return the comparable tuple for a valid version string, else None."""
    if type(text) is not str:
        return None
    match = _VERSION_RE.fullmatch(text)
    if match is None:
        return None
    return (int(match.group(1)), int(match.group(2)), int(match.group(3)))


def parse_ranges(ranges):
    """Convert raw ranges into (introduced_tuple|None, fixed_tuple|None) pairs."""
    out = []
    for item in ranges:
        intro = item["introduced"]
        fixed = item["fixed"]
        out.append((parse_version(intro) if intro is not None else None,
                    parse_version(fixed) if fixed is not None else None))
    return out


def in_range(version_tuple, parsed_range):
    intro, fixed = parsed_range
    if intro is not None and version_tuple < intro:
        return False
    if fixed is not None and version_tuple >= fixed:
        return False
    return True


def in_ranges(version_tuple, parsed_ranges):
    for parsed in parsed_ranges:
        if in_range(version_tuple, parsed):
            return True
    return False
