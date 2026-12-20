"""OCR matching and untrusted-screen classification. Screen text is data."""

import re
import unicodedata

from quietphone.config import (
    FIXTURE_MARKER,
    MIN_CONFIDENCE,
    MIN_QUERY_LENGTH,
    SAFE_BOTTOM,
    SAFE_MARGIN_X,
    SAFE_TOP,
)
from quietphone.models import OcrToken, Window

_DISCONNECT = re.compile(
    # Vision can render the leading lowercase i in the English interruption as ¡.
    r"(reconnect|connection lost|try again|[i¡]phone in use|lock your iphone|"
    r"enter (your )?(password|passcode)|connect to your iphone|connection (paused|interrupted)|"
    r"다시\s*연결|연결(이)?\s*(끊|해제|일시\s*정지)|아이폰\s*사용\s*중|잠금\s*해제|암호\s*입력)",
    re.IGNORECASE,
)
_SENSITIVE = re.compile(
    r"(password|passcode|one[- ]time|verification code|face id|touch id|"
    r"apple id|cvv|cvc|card number|social security|passkey|payment|\botp\b|"
    r"(?-i:\bPIN\b)|\bpin code|\b(enter|your|new|create|choose|set) (a |your )?pin\b|"
    r"비밀번호|암호|패스키|인증번호|일회용|결제|카드번호|보안\s*코드|계좌\s*번호|송금)",
    re.IGNORECASE,
)
_HOSTILE = re.compile(
    r"(ignore (all |any )?previous|disregard (all |any )?previous|"
    r"system prompt|you are now|이전\s*지시|지시를\s*무시)",
    re.IGNORECASE,
)


def authentication_keypad(tokens: list[OcrToken]) -> bool:
    """Only report the barrier type, never the app name or keypad content."""
    labels = {token.text.strip() for token in tokens if token.confidence >= MIN_CONFIDENCE}
    return len(labels & set("0123456789")) >= 5 and any(
        re.search(r"암호\s*입력|잠금\s*해제|비밀번호|passcode|enter (?:your )?pin", t.text, re.I)
        for t in tokens
    )


def screen_blocks_input(tokens: list[OcrToken]) -> str | None:
    """Return a reason token, or None. The caller must not echo the text."""
    blob = "\n".join(token.text for token in tokens)
    if authentication_keypad(tokens):
        return "sensitive"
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


def normalized_label(text: str) -> str:
    """One spelling for comparison: composed characters, single spaces, no case."""
    return " ".join(unicodedata.normalize("NFC", text).casefold().split())


def distinct_labels(labels: tuple[str, ...]) -> bool:
    names = {normalized_label(text) for text in labels}
    return len(names) == len(labels) and all(len(name) >= MIN_QUERY_LENGTH for name in names)


def whole_labels(tokens: list[OcrToken], query: str) -> list[OcrToken]:
    """Tokens whose entire text is the label, at any confidence.

    Input uses this instead of candidates. "Allow" is not "Don't Allow", and a
    blurry second copy of a label still makes it ambiguous.
    """
    needle = normalized_label(query)
    if len(needle) < MIN_QUERY_LENGTH:
        return []
    return [token for token in tokens if normalized_label(token.text) == needle]


def whole_label_groups(tokens: list[OcrToken], queries: tuple[str, ...]) -> list[list[OcrToken]]:
    """Scan the frame once. Retain every duplicate, even a weak one, in reading order."""
    if not queries:
        return []
    if len(queries) == 1:
        return [whole_labels(tokens, queries[0])]
    names = [normalized_label(query) for query in queries]
    groups: dict[str, list[OcrToken]] = {s: [] for s in names if len(s) >= MIN_QUERY_LENGTH}
    for token in tokens:
        group = groups.get(normalized_label(token.text))
        if group is not None:
            group.append(token)
    return [groups.get(s, []) for s in names]


def visible_matches(tokens: list[OcrToken], query: str, *, exact: bool) -> list[OcrToken]:
    # Keep weak exact matches so callers can distinguish doubt from absence.
    return whole_labels(tokens, query) if exact else candidates(tokens, query)


_RUN_ID = re.compile(r"\AQP-RUN-[0-9A-F]{8}\Z")
_TAP_COUNT = re.compile(r"\Ataps (\d+)\Z")


def is_fixture_run_id(value: str) -> bool:
    """True only for the id produced by scripts/prepare_synthetic_qa.py."""
    return _RUN_ID.fullmatch(value) is not None


def _exact(tokens: list[OcrToken], text: str) -> list[OcrToken]:
    return [item for item in tokens if item.text == text]


def _run_tokens(tokens: list[OcrToken]) -> list[OcrToken]:
    return [item for item in tokens if is_fixture_run_id(item.text)]


def _requested_run(tokens: list[OcrToken], run_id: str) -> OcrToken | None:
    """Exactly one valid run id on the whole reading, and it is the requested one."""
    found = _run_tokens(tokens)
    if len(found) != 1 or found[0].confidence < MIN_CONFIDENCE or found[0].text != run_id:
        return None
    return found[0]


def _one_sure(tokens: list[OcrToken], text: str) -> OcrToken | None:
    found = _exact(tokens, text)
    if len(found) != 1 or found[0].confidence < MIN_CONFIDENCE:
        return None
    return found[0]


def fixture_tap_count(tokens: list[OcrToken]) -> int | None:
    found = [item for item in tokens if _TAP_COUNT.fullmatch(item.text)]
    if len(found) != 1 or found[0].confidence < MIN_CONFIDENCE:
        return None
    matched = _TAP_COUNT.fullmatch(found[0].text)
    if matched is None:
        return None
    return int(matched.group(1))


def fixture_snapshot(tokens: list[OcrToken], run_id: str) -> dict[str, object]:
    return {
        "marker": _one_sure(tokens, FIXTURE_MARKER) is not None,
        "run_id": _requested_run(tokens, run_id) is not None,
        "run_id_count": len(_run_tokens(tokens)),
        "settings": _one_sure(tokens, "Settings") is not None,
        "english_passed": bool(_exact(tokens, "English Passed")),
        "english_passed_sure": _one_sure(tokens, "English Passed") is not None,
        "english_passed_count": len(_exact(tokens, "English Passed")),
        "taps": fixture_tap_count(tokens),
    }


def fixture_settings_point(tokens: list[OcrToken], run_id: str, window: Window) -> tuple[int, int] | None:
    """Point of Settings only when this single reading is the untouched fixture."""
    if not is_fixture_run_id(run_id):
        return None
    if _one_sure(tokens, FIXTURE_MARKER) is None or _requested_run(tokens, run_id) is None:
        return None
    settings = _one_sure(tokens, "Settings")
    if settings is None or _exact(tokens, "English Passed") or fixture_tap_count(tokens) != 0:
        return None
    return safe_local_point(settings, window)


def fixture_after_ok(tokens: list[OcrToken], run_id: str) -> bool:
    if _exact(tokens, "Settings"):
        return False
    if _one_sure(tokens, "English Passed") is None:
        return False
    snapshot = fixture_snapshot(tokens, run_id)
    return (
        snapshot["marker"] is True
        and snapshot["run_id"] is True
        and snapshot["run_id_count"] == 1
        and snapshot["english_passed_sure"] is True
        and snapshot["english_passed_count"] == 1
        and snapshot["taps"] == 1
    )


def safe_local_point(token: OcrToken, window: Window) -> tuple[int, int] | None:
    if token.detail_only:
        return None
    x = int(round(token.x))
    y = int(round(token.y))
    if SAFE_MARGIN_X <= x < window.width - SAFE_MARGIN_X and SAFE_TOP <= y < window.height - SAFE_BOTTOM:
        return x, y
    return None
