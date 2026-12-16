"""Ecosystem version parsing and ordering (stage-2 spec: Versions)."""
from __future__ import annotations

import re
from functools import lru_cache

ECOSYSTEMS = ("crane", "heron", "plain", "wren")
ECOSYSTEM_SET = frozenset(ECOSYSTEMS)
MAX_VERSION_LENGTH = 64

# A number: non-negative decimal integer, at most 9 digits, no leading zero.
_NUM = r"(?:0|[1-9][0-9]{0,8})"

_PLAIN_RE = re.compile(r"^(" + _NUM + r")\.(" + _NUM + r")\.(" + _NUM + r")$")
_WREN_RE = re.compile(
    r"^(" + _NUM + r")\.(" + _NUM + r")\.(" + _NUM + r")"
    r"(?:-([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?"
    r"(?:\+([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?$")
_HERON_RE = re.compile(
    r"^(?:(" + _NUM + r")!)?"
    r"(" + _NUM + r"(?:\." + _NUM + r"){0,4})"
    r"(?:(a|b|rc)(" + _NUM + r")|\.(post|dev)(" + _NUM + r"))?$")
_CRANE_RE = re.compile(
    r"^(?:(" + _NUM + r"):)?"
    r"([0-9][0-9A-Za-z.+~]*)"
    r"(?:-([0-9A-Za-z.+~]+))?$")
_WREN_NUM_RE = re.compile(r"^" + _NUM + r"$")
_CRANE_DIGITS_RE = re.compile(r"[0-9]+")

_HERON_SUFFIX_RANK = {None: 4, "dev": 0, "a": 1, "b": 2, "rc": 3, "post": 5}
_CRANE_END_CHAR = (1, "")
_CRANE_END_RUN = (_CRANE_END_CHAR,)
_CRANE_MAX_CYCLES = 64


def _parse_plain(text):
    match = _PLAIN_RE.fullmatch(text)
    if not match:
        raise ValueError("invalid plain version")
    return tuple(int(part) for part in match.groups())


def _parse_wren(text):
    match = _WREN_RE.fullmatch(text)
    if not match:
        raise ValueError("invalid wren version")
    major, minor, patch = (int(match.group(i)) for i in (1, 2, 3))
    pre = match.group(4)
    if pre is None:
        return (major, minor, patch, 1, ())
    identifiers = []
    for ident in pre.split("."):
        if ident.isdigit():
            if not _WREN_NUM_RE.fullmatch(ident):
                raise ValueError("invalid numeric pre-release identifier")
            identifiers.append((1, int(ident)))
        else:
            identifiers.append((0, ident))
    return (major, minor, patch, 0, tuple(identifiers))


def _parse_heron(text):
    match = _HERON_RE.fullmatch(text)
    if not match:
        raise ValueError("invalid heron version")
    epoch = int(match.group(1)) if match.group(1) is not None else 0
    release = [int(part) for part in match.group(2).split(".")]
    release.extend([0] * (5 - len(release)))
    if match.group(3) is not None:
        kind, number = match.group(3), int(match.group(4))
    elif match.group(5) is not None:
        kind, number = match.group(5), int(match.group(6))
    else:
        kind, number = None, 0
    return (epoch, tuple(release), (_HERON_SUFFIX_RANK[kind], number))


def _crane_non_digit_key(run):
    chars = []
    for ch in run:
        if ch == "~":
            chars.append((0, ""))
        elif ("A" <= ch <= "Z") or ("a" <= ch <= "z"):
            chars.append((2, ch))
        elif ch == ".":
            chars.append((3, ""))
        elif ch == "+":
            chars.append((4, ""))
        else:
            raise ValueError("unexpected character in crane version")
    chars.append(_CRANE_END_CHAR)
    return tuple(chars)


def _crane_part_key(part):
    cycles = []
    length = len(part)
    pos = 0
    while pos < length:
        start = pos
        while pos < length and not ("0" <= part[pos] <= "9"):
            pos += 1
        non_digit = part[start:pos]
        start = pos
        while pos < length and "0" <= part[pos] <= "9":
            pos += 1
        digits = part[start:pos]
        cycles.append((_crane_non_digit_key(non_digit),
                       int(digits) if digits else 0))
    while len(cycles) < _CRANE_MAX_CYCLES:
        cycles.append((_CRANE_END_RUN, 0))
    return tuple(cycles)


def _parse_crane(text):
    match = _CRANE_RE.fullmatch(text)
    if not match:
        raise ValueError("invalid crane version")
    epoch = int(match.group(1)) if match.group(1) is not None else 0
    upstream = match.group(2)
    revision = match.group(3) if match.group(3) is not None else "0"
    for part in (upstream, revision):
        for run in _CRANE_DIGITS_RE.findall(part):
            if len(run) > 9:
                raise ValueError("crane digit run is too long")
    return (epoch, _crane_part_key(upstream), _crane_part_key(revision))


@lru_cache(maxsize=65536)
def _parse_key(ecosystem, text):
    if ecosystem == "plain":
        return _parse_plain(text)
    if ecosystem == "wren":
        return _parse_wren(text)
    if ecosystem == "heron":
        return _parse_heron(text)
    return _parse_crane(text)


def parse_version(ecosystem, text):
    """Return a comparable key for `text` in `ecosystem` or raise ValueError."""
    if ecosystem not in ECOSYSTEM_SET:
        raise ValueError("unknown ecosystem")
    if not isinstance(text, str):
        raise ValueError("version must be a string")
    if not text or len(text) > MAX_VERSION_LENGTH:
        raise ValueError("invalid version length")
    return _parse_key(ecosystem, text)


def is_version(ecosystem, text):
    """Whether `text` is a valid version string of `ecosystem`."""
    try:
        parse_version(ecosystem, text)
        return True
    except (ValueError, TypeError):
        return False


def version_newer(ecosystem, a, b):
    """Whether version `a` is newer than version `b` in `ecosystem`."""
    return parse_version(ecosystem, a) > parse_version(ecosystem, b)


def version_same(ecosystem, a, b):
    """Whether two version texts are the same version in `ecosystem`."""
    return parse_version(ecosystem, a) == parse_version(ecosystem, b)


def version_in_range(ecosystem, version, rng):
    """Whether `version` lies inside one range dict."""
    at = parse_version(ecosystem, version)
    introduced = rng["introduced"]
    fixed = rng["fixed"]
    if introduced is not None and at < parse_version(ecosystem, introduced):
        return False
    if fixed is not None and at >= parse_version(ecosystem, fixed):
        return False
    return True


def version_in_ranges(ecosystem, version, ranges):
    """Whether `version` lies inside any of `ranges`."""
    at = parse_version(ecosystem, version)
    for rng in ranges:
        introduced = rng["introduced"]
        fixed = rng["fixed"]
        if introduced is not None and at < parse_version(ecosystem, introduced):
            continue
        if fixed is not None and at >= parse_version(ecosystem, fixed):
            continue
        return True
    return False
