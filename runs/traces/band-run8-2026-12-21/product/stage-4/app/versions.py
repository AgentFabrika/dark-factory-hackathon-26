"""Ecosystem version parsing, ordering and ranges for Exposure stage 2 (spec Versions)."""

import re

ECOSYSTEMS = ("plain", "wren", "heron", "crane")
ECOSYSTEM_SET = set(ECOSYSTEMS)
MAX_VERSION_LENGTH = 64

_NUMBER = r"(?:0|[1-9][0-9]{0,8})"
_PLAIN_RE = re.compile(rf"({_NUMBER})\.({_NUMBER})\.({_NUMBER})")
_WREN_RE = re.compile(
    rf"({_NUMBER})\.({_NUMBER})\.({_NUMBER})"
    r"(?:-([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?"
    r"(?:\+[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?"
)
_HERON_RE = re.compile(
    rf"(?:({_NUMBER})!)?"
    rf"({_NUMBER}(?:\.{_NUMBER}){{0,4}})"
    r"(?:(a|b|rc)(%s)|\.(post|dev)(%s))?" % (_NUMBER, _NUMBER)
)
_CRANE_RE = re.compile(
    rf"(?:({_NUMBER}):)?([0-9][0-9A-Za-z.+~]*)(?:-([0-9A-Za-z.+~]+))?"
)
_NUMBER_RE = re.compile(_NUMBER)
_DIGIT_RUN_10 = re.compile(r"[0-9]{10}")

_HERON_RANK = {"dev": 0, "a": 1, "b": 2, "rc": 3, None: 4, "post": 5}
_END = ((0,), 0)


def _is_ascii(text):
    try:
        text.encode("ascii")
        return True
    except (UnicodeEncodeError, AttributeError):
        return False


def _plain(text):
    match = _PLAIN_RE.fullmatch(text)
    if match is None:
        return None
    return (int(match.group(1)), int(match.group(2)), int(match.group(3)))


def _wren(text):
    match = _WREN_RE.fullmatch(text)
    if match is None:
        return None
    core = (int(match.group(1)), int(match.group(2)), int(match.group(3)))
    pre_text = match.group(4)
    if pre_text is None:
        return (core, 1, ())
    identifiers = []
    for identifier in pre_text.split("."):
        if all("0" <= ch <= "9" for ch in identifier):
            if _NUMBER_RE.fullmatch(identifier) is None:
                return None
            identifiers.append((1, int(identifier)))
        else:
            identifiers.append((0, identifier))
    return (core, 0, tuple(identifiers))


def _heron(text):
    match = _HERON_RE.fullmatch(text)
    if match is None:
        return None
    epoch = int(match.group(1)) if match.group(1) is not None else 0
    numbers = [int(n) for n in match.group(2).split(".")]
    if len(numbers) > 5:
        return None
    release = tuple(numbers + [0] * (5 - len(numbers)))
    if match.group(3) is not None:
        kind = match.group(3)
        number = int(match.group(4))
    elif match.group(5) is not None:
        kind = match.group(5)
        number = int(match.group(6))
    else:
        kind = None
        number = 0
    return (epoch, release, _HERON_RANK[kind], number)


def _crane_letter_weight(char):
    if char == "~":
        return -1
    if char == ".":
        return 300
    if char == "+":
        return 301
    return ord(char)


def _crane_letters(text):
    return tuple(_crane_letter_weight(ch) for ch in text) + (0,)


def _crane_part(text):
    pairs = []
    index = 0
    length = len(text)
    while index < length:
        start = index
        while index < length and not ("0" <= text[index] <= "9"):
            index += 1
        letters = text[start:index]
        start = index
        while index < length and "0" <= text[index] <= "9":
            index += 1
        digits = text[start:index]
        if not letters and not digits:
            break
        pairs.append((_crane_letters(letters), int(digits) if digits else 0))
    pairs.append(_END)
    return tuple(pairs)


def _crane(text):
    match = _CRANE_RE.fullmatch(text)
    if match is None:
        return None
    epoch = int(match.group(1)) if match.group(1) is not None else 0
    upstream = match.group(2)
    revision = match.group(3) if match.group(3) is not None else "0"
    if _DIGIT_RUN_10.search(upstream) or _DIGIT_RUN_10.search(revision):
        return None
    return (epoch, _crane_part(upstream), _crane_part(revision))


_ORDERS = {"plain": _plain, "wren": _wren, "heron": _heron, "crane": _crane}


def version_order(ecosystem, text):
    """Return the comparable order value of `text` in `ecosystem`, or None if invalid."""
    if ecosystem not in ECOSYSTEM_SET:
        return None
    if type(text) is not str or len(text) == 0 or len(text) > MAX_VERSION_LENGTH:
        return None
    if not _is_ascii(text):
        return None
    return _ORDERS[ecosystem](text)


def parse_version(text):
    """Backward-compatible plain parser (used by old references)."""
    return version_order("plain", text)


def parse_ranges(ranges, ecosystem):
    """Convert raw ranges into (introduced_order|None, fixed_order|None) pairs."""
    out = []
    for item in ranges:
        intro = item["introduced"]
        fixed = item["fixed"]
        out.append((
            version_order(ecosystem, intro) if intro is not None else None,
            version_order(ecosystem, fixed) if fixed is not None else None,
        ))
    return out


def in_range(order_value, parsed_range):
    intro, fixed = parsed_range
    if intro is not None and order_value < intro:
        return False
    if fixed is not None and order_value >= fixed:
        return False
    return True


def in_ranges(order_value, parsed_ranges):
    for parsed in parsed_ranges:
        if in_range(order_value, parsed):
            return True
    return False
