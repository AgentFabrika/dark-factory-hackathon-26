"""Ecosystem version, name and range rules for Stage 2."""
from __future__ import annotations

import functools
import re

ECOSYSTEMS = ("plain", "wren", "heron", "crane")

_NUMBER = r"(?:0|[1-9][0-9]{0,8})"
_IDENT = r"[0-9A-Za-z-]+"

PLAIN_RE = re.compile(r"(" + _NUMBER + r")\.(" + _NUMBER + r")\.(" + _NUMBER + r")")

WREN_RE = re.compile(
    r"(" + _NUMBER + r")\.(" + _NUMBER + r")\.(" + _NUMBER + r")"
    r"(?:-(" + _IDENT + r"(?:\." + _IDENT + r")*))?"
    r"(?:\+(" + _IDENT + r"(?:\." + _IDENT + r")*))?"
)

HERON_RE = re.compile(
    r"(?:(" + _NUMBER + r")!)?"
    r"(" + _NUMBER + r"(?:\." + _NUMBER + r"){0,4})"
    r"(?:(?:(a|b|rc)(" + _NUMBER + r"))|(?:\.(post|dev)(" + _NUMBER + r")))?"
)

CRANE_RE = re.compile(
    r"(?:(" + _NUMBER + r"):)?"
    r"([0-9A-Za-z.+~]+)"
    r"(?:-([0-9A-Za-z.+~]+))?"
)

_DIGITS_RE = re.compile(r"[0-9]+")
_NUMBER_FULL_RE = re.compile(_NUMBER)

PACKAGE_RE = re.compile(r"[a-z0-9][a-z0-9-]{0,63}")
ID_RE = re.compile(r"[A-Za-z0-9_.:-]{1,64}")

BANDS = ((90, 7), (70, 30), (40, 90), (0, 180))
MAX_VERSION_LENGTH = 64


def valid_ecosystem(value):
    return isinstance(value, str) and value in ECOSYSTEMS


def _wren_identifier_key(ident):
    if _DIGITS_RE.fullmatch(ident):
        if _NUMBER_FULL_RE.fullmatch(ident) is None:
            raise ValueError("invalid numeric pre-release identifier")
        return (1, int(ident))
    return (0, ident)


def _parse_wren(text):
    found = WREN_RE.fullmatch(text)
    if not found:
        raise ValueError("not a wren version")
    major, minor, patch, pre, _build = found.groups()
    if pre is None:
        pre_key = ()
        pre_flag = 1
    else:
        pre_key = tuple(_wren_identifier_key(ident) for ident in pre.split("."))
        pre_flag = 0
    return (int(major), int(minor), int(patch), pre_flag, pre_key)


def _parse_heron(text):
    found = HERON_RE.fullmatch(text)
    if not found:
        raise ValueError("not a heron version")
    epoch, release, s1, n1, s2, n2 = found.groups()
    components = [int(part) for part in release.split(".")]
    padded = tuple(components + [0] * (5 - len(components)))
    if s1 is not None:
        kind, number = s1, int(n1)
    elif s2 is not None:
        kind, number = s2, int(n2)
    else:
        kind, number = None, 0
    ranks = {"dev": 0, "a": 1, "b": 2, "rc": 3, None: 4, "post": 5}
    return (int(epoch) if epoch is not None else 0, padded,
            ranks[kind], number)


def _crane_part_key(text):
    pairs = []
    i = 0
    length = len(text)
    while i < length:
        j = i
        while j < length and not text[j].isdigit():
            j += 1
        nondigits = text[i:j]
        k = j
        while k < length and text[k].isdigit():
            k += 1
        digits = text[j:k]
        pairs.append((_crane_nondigit_key(nondigits),
                      int(digits) if digits else 0))
        i = k
    pairs.append((_crane_nondigit_key(""), 0))
    return tuple(pairs)


def _crane_nondigit_key(text):
    tokens = []
    for ch in text:
        if ch == "~":
            tokens.append((0, ord(ch)))
        elif ("A" <= ch <= "Z") or ("a" <= ch <= "z"):
            tokens.append((2, ord(ch)))
        elif ch == ".":
            tokens.append((3, ord(ch)))
        elif ch == "+":
            tokens.append((4, ord(ch)))
        else:
            raise ValueError("invalid crane character")
    tokens.append((1, 0))
    return tuple(tokens)


def _parse_crane(text):
    found = CRANE_RE.fullmatch(text)
    if not found:
        raise ValueError("not a crane version")
    epoch, upstream, revision = found.groups()
    if not upstream[0].isdigit():
        raise ValueError("invalid crane upstream part")
    for part in (upstream, revision):
        if part is None:
            continue
        if any(len(run) > 9 for run in _DIGITS_RE.findall(part)):
            raise ValueError("invalid crane digit run")
    revision_key = _crane_part_key(revision if revision is not None else "0")
    return (int(epoch) if epoch is not None else 0,
            _crane_part_key(upstream), revision_key)


@functools.lru_cache(maxsize=65536)
def parse_version(text, ecosystem="plain"):
    if not isinstance(text, str) or len(text) > MAX_VERSION_LENGTH:
        raise ValueError("not a version")
    if ecosystem == "plain":
        found = PLAIN_RE.fullmatch(text)
        if not found:
            raise ValueError("not a plain version")
        return tuple(int(part) for part in found.groups())
    if ecosystem == "wren":
        return _parse_wren(text)
    if ecosystem == "heron":
        return _parse_heron(text)
    if ecosystem == "crane":
        return _parse_crane(text)
    raise ValueError("unknown ecosystem")


def valid_version(text, ecosystem="plain"):
    try:
        parse_version(text, ecosystem)
        return True
    except (ValueError, TypeError):
        return False


def compare_versions(ecosystem, first, second):
    a = parse_version(first, ecosystem)
    b = parse_version(second, ecosystem)
    if a < b:
        return -1
    if a > b:
        return 1
    return 0


def valid_package(text):
    return isinstance(text, str) and PACKAGE_RE.fullmatch(text) is not None


def valid_id(text):
    return isinstance(text, str) and ID_RE.fullmatch(text) is not None


def fix_by_days(severity):
    return next(days for floor, days in BANDS if severity >= floor)


def in_range(version, one_range, ecosystem="plain"):
    at = parse_version(version, ecosystem)
    introduced = one_range["introduced"]
    fixed = one_range["fixed"]
    if introduced is not None and at < parse_version(introduced, ecosystem):
        return False
    if fixed is not None and not at < parse_version(fixed, ecosystem):
        return False
    return True


def in_ranges(version, ranges, ecosystem="plain"):
    return any(in_range(version, one_range, ecosystem)
               for one_range in ranges)
