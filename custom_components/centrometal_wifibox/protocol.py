"""Centrometal WiFi-Box MQTT message signing.

Every JSON message exchanged with the box carries a `_sign`: the hex HMAC-SHA1 of the
compact JSON of the other fields, in order. The 40-character key is the box's MQTT
password followed by the end of a constant taken from the box firmware (KEY1..KEY4, the
same for every box), i.e. `password + FIRMWARE_KEY[len(password):]`.

Reverse engineered by scr34m (https://github.com/scr34m/centrometal-wifibox and
https://github.com/scr34m/centrometal-reverse-engineering).

Pure Python on purpose (no Home Assistant import) so it can be tested on its own.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import re
from typing import Any, Iterable

# KEY1 + KEY2 + KEY3 + KEY4, as the boiler sends them to the box over RS485.
FIRMWARE_KEY = "158208e846" "65e0158208" "e84665e065" "e0158208e8"

# `"_sign":"<40 hex>"` with the comma separating it from the previous field, if any.
_SIGN_RE = re.compile(r',?"_sign"\s*:\s*"([0-9a-fA-F]{40})"')


def sign_key(password: str) -> bytes:
    """Return the HMAC key for a box authenticating with this MQTT password."""
    return (password + FIRMWARE_KEY[len(password):]).encode("utf-8")


def _encode(fields: Iterable[tuple[str, Any]]) -> str:
    return "{" + ",".join(
        f"{json.dumps(k)}:{json.dumps(v, separators=(',', ':'))}" for k, v in fields
    ) + "}"


def digest(key: bytes, data: str) -> str:
    return hmac.new(key, data.encode("utf-8"), hashlib.sha1).hexdigest()


def build(key: bytes, fields: list[tuple[str, Any]]) -> str:
    """Serialise `fields` in order, as compact JSON, with `_sign` appended."""
    return _encode([*fields, ("_sign", digest(key, _encode(fields)))])


def verify(key: bytes, payload: str) -> bool | None:
    """Check the `_sign` of a raw message from the box.

    Returns None when the message carries no signature.
    """
    match = _SIGN_RE.search(payload)
    if match is None:
        return None
    unsigned = payload[: match.start()] + payload[match.end():]
    if unsigned.startswith("{,"):  # `_sign` was the first field
        unsigned = "{" + unsigned[2:]
    return hmac.compare_digest(digest(key, unsigned), match.group(1).lower())
