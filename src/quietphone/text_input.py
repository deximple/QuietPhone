"""One bounded Unicode value. Never infer a keyboard layout or simulate an IME."""

import json
import re
import unicodedata as ud
from typing import Any, TextIO

from quietphone.matching import screen_blocks_input
from quietphone.models import OcrToken

DRAFT_UNITS = 64
SHORT_UNITS = 16


def units(value: str) -> int:
    return len(value.encode("utf-16-le")) // 2


def private_fields(source: TextIO, names: tuple[str, ...]) -> dict[str, str]:
    """Read one bounded private JSON object. Never interpolate input into errors."""
    if source.isatty():
        raise ValueError

    def distinct(pairs: list[tuple[str, Any]]) -> dict[str, str]:
        if len(pairs) != len(names) or {k for k, _ in pairs} != set(names):
            raise ValueError
        if any(not isinstance(v, str) for _, v in pairs):
            raise ValueError
        return {k: ud.normalize("NFC", v) for k, v in pairs}

    raw = source.read(1025)
    if len(raw) > 1024:
        raise ValueError
    obj = json.loads(raw, object_pairs_hook=distinct)
    if not isinstance(obj, dict):
        raise ValueError
    return obj


def _join(value: str, i: int) -> bool:
    """Allow word shaping and emoji joins, never an isolated format control."""
    if i == 0 or i + 1 == len(value):
        return False
    after = value[i + 1]
    if ud.combining(value[i - 1]) == 9 and after.isalpha():
        return True
    j = i - 1
    while j >= 0 and (ud.category(value[j]).startswith("M") or ud.category(value[j]) == "Sk"):
        j -= 1
    if j < 0:
        return False
    before = value[j]
    if (
        before.isalpha()
        and after.isalpha()
        and ud.bidirectional(before) == ud.bidirectional(after) == "AL"
    ):
        return True
    return value[i] == "\u200d" and ud.category(before) == ud.category(after) == "So"


def written(
    value: str, *, limit: int = SHORT_UNITS, letters: bool = False, prose: bool = False
) -> bool:
    """Use Unicode properties across scripts, independent of installed keyboards."""
    if not value or len(value) > limit or value != " ".join(value.split()):
        return False
    if ud.normalize("NFC", value) != value:
        return False
    for i, c in enumerate(value):
        kind = ud.category(c)
        if c in "\u034f\u115f\u1160\u17b4\u17b5\u2800\u3164\uffa0":
            return False
        if c in "\u200c\u200d":
            if not _join(value, i):
                return False
        elif kind.startswith("M"):
            if i == 0 or not (ud.category(value[i - 1])[0] in "LMNS" or value[i - 1] == "\u200d"):
                return False
        elif c.isalpha() or (not letters and (c.isdecimal() or c == " ")):
            continue
        elif prose and (kind.startswith("P") or kind in {"So", "Sk", "Sc"}):
            continue
        else:
            return False
    # Inspect compatibility forms for controls, never substitute them into the event.
    folded = ud.normalize("NFKC", value).replace("\u200d", "").replace("\u200c", "")
    if units(value) > limit or screen_blocks_input([OcrToken(folded, 1, 0, 0)]):
        return False
    if prose:
        if not any(c.isalpha() or ud.category(c) == "So" for c in value):
            return False
        if re.search(r"(?:\d\D*){5}", folded):
            return False
    return True


def valid_draft(text: str) -> bool:
    return written(text, limit=DRAFT_UNITS, prose=True)
