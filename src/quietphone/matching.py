"""OCR matching and untrusted-screen classification. Screen text is data."""

import re

from quietphone.config import (
    MIN_CONFIDENCE,
    MIN_QUERY_LENGTH,
    SAFE_BOTTOM,
    SAFE_MARGIN_X,
    SAFE_TOP,
)
from quietphone.models import OcrToken, Window

_DISCONNECT = re.compile(
    r"(reconnect|connection lost|try again|iphone in use|lock your iphone|"
    r"enter (your )?(password|passcode)|connect to your iphone|"
    r"다시\s*연결|연결(이)?\s*(끊|해제)|아이폰\s*사용\s*중|잠금\s*해제|암호\s*입력)",
    re.IGNORECASE,
)
_SENSITIVE = re.compile(
    r"(password|passcode|one[- ]time|verification code|face id|touch id|"
    r"apple id|cvv|card number|social security|"
    r"비밀번호|암호|인증번호|일회용|결제|카드번호)",
    re.IGNORECASE,
)
_HOSTILE = re.compile(
    r"(ignore (all |any )?previous|disregard (all |any )?previous|"
    r"system prompt|you are now|이전\s*지시|지시를\s*무시)",
    re.IGNORECASE,
)


def screen_blocks_input(tokens: list[OcrToken]) -> str | None:
    """Return a reason token, or None. The caller must not echo the text."""
    blob = "\n".join(token.text for token in tokens)
    if _DISCONNECT.search(blob):
        return "disconnected"
    if _SENSITIVE.search(blob) or _HOSTILE.search(blob):
        return "sensitive"
    return None


def candidates(tokens: list[OcrToken], query: str) -> list[OcrToken]:
    needle = query.casefold().strip()
    if len(needle) < MIN_QUERY_LENGTH:
        return []
    return [
        token
        for token in tokens
        if token.confidence >= MIN_CONFIDENCE and needle in token.text.casefold()
    ]


def safe_local_point(token: OcrToken, window: Window) -> tuple[int, int] | None:
    x = int(round(token.x))
    y = int(round(token.y))
    if SAFE_MARGIN_X <= x < window.width - SAFE_MARGIN_X and SAFE_TOP <= y < window.height - SAFE_BOTTOM:
        return x, y
    return None
