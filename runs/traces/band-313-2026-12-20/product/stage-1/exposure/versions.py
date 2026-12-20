"""Shared version, name and range rules for Stage 1 (spec sections 3 and 9)."""
from __future__ import annotations

import re

VERSION_RE = re.compile(
    r"(0|[1-9][0-9]{0,8})\.(0|[1-9][0-9]{0,8})\.(0|[1-9][0-9]{0,8})")
PACKAGE_RE = re.compile(r"[a-z0-9][a-z0-9-]{0,63}")
ID_RE = re.compile(r"[A-Za-z0-9_.:-]{1,64}")

BANDS = ((90, 7), (70, 30), (40, 90), (0, 180))


def parse_version(text):
    if not isinstance(text, str):
        raise ValueError("not a version")
    found = VERSION_RE.fullmatch(text)
    if not found:
        raise ValueError("not a version")
    return tuple(int(part) for part in found.groups())


def valid_version(text):
    try:
        parse_version(text)
        return True
    except ValueError:
        return False


def valid_package(text):
    return isinstance(text, str) and PACKAGE_RE.fullmatch(text) is not None


def valid_id(text):
    return isinstance(text, str) and ID_RE.fullmatch(text) is not None


def fix_by_days(severity):
    return next(days for floor, days in BANDS if severity >= floor)


def in_range(version, one_range):
    at = parse_version(version)
    introduced = one_range["introduced"]
    fixed = one_range["fixed"]
    if introduced is not None and at < parse_version(introduced):
        return False
    if fixed is not None and not at < parse_version(fixed):
        return False
    return True


def in_ranges(version, ranges):
    return any(in_range(version, one_range) for one_range in ranges)
