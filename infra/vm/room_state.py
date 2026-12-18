"""Interpret a coordinator's stop at the beginning of a BAND message."""

import re

MENTION = r"@\[\[[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\]\]"
_STOP = re.compile(rf"\A(?:{MENTION}\s+)*V3 STOP [1-4](?:\s|$)")


def is_stop(text):
    return bool(_STOP.match(text))
