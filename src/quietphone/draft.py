"""One visible, focused draft field. Never focus, clear, submit or retry it."""

import re
import unicodedata
from dataclasses import dataclass
from time import perf_counter
from typing import Any, ClassVar, TextIO

from quietphone import errors
from quietphone.config import MIN_CONFIDENCE
from quietphone.conflict import ConflictWatch
from quietphone.home_icons import FRAME_WIDTH
from quietphone.models import OcrToken
from quietphone.results import make_result, refusal
from quietphone.search import _require, _Run, _Stop
from quietphone.search_screen import SearchView
from quietphone.session import Platform, _accept_mode, _preface, _run_action
from quietphone.text_input import private_fields, units, valid_draft

# A content search must use the corresponding guided command. Do not interpret
# search bars, sign-in, payment or action prompts as draft fields.
_NOT_DRAFT = re.compile(
    r"\b(?:search|spotlight|find|pin|otp|cvv|login|log in|sign in|e-?mail|verification)\b|"
    r"검색|인증|로그인|이메일|密码|密碼|パスワード|contraseña|mot de passe|passwort|"
    r"пароль|كلمة المرور|पासवर्ड|验证码|認証コード"
)


class FieldFrame(list[OcrToken]):
    """Only keep the indices of labels with adjacent caret evidence."""

    def __init__(self, words: list[OcrToken], focused: tuple[int, ...]):
        super().__init__(words)
        self.focused = focused


def _caret(pixels: bytearray, token: OcrToken, scale: float) -> bool:
    """Measure the blue caret at either edge of the placeholder, including RTL."""
    w = FRAME_WIDTH
    y = round(token.y * scale)
    left = round((token.x - token.width / 2) * scale)
    right = round((token.x + token.width / 2) * scale)
    if not (12 <= left < right < w - 12 and 21 <= y < len(pixels) // (4 * w) - 21):
        return False

    def blue(x: int, row: int) -> bool:
        i = 4 * (row * w + x)
        r, g, b = pixels[i : i + 3]
        return b >= 165 and b - r >= 95 and b - g >= 42

    ink = [
        x for x in range(8, w - 8) if blue(x, y) and all(blue(x, j) for j in range(y - 6, y + 7))
    ]
    if not 1 <= len(ink) <= 3 or ink[-1] - ink[0] != len(ink) - 1:
        return False
    # A trailing caret can indicate existing text equal to the placeholder.
    direction = next(
        (
            unicodedata.bidirectional(c)
            for c in token.text
            if unicodedata.bidirectional(c) in {"L", "AL", "R"}
        ),
        None,
    )
    if direction is None:
        return False
    # Vision sometimes includes the caret itself in the leading edge of the box.
    start_ok = (
        left - 12 <= ink[-1] <= left + 6 if direction == "L" else right - 6 <= ink[0] <= right + 12
    )
    if not start_ok:
        return False
    return all(not blue(x, y - 19) and not blue(x, y + 19) for x in ink)


def read_field(words: list[OcrToken], pixels: bytearray, width: float, height: float) -> FieldFrame:
    scale = FRAME_WIDTH / width
    focused = tuple(
        i
        for i, token in enumerate(words)
        if 0.23 < token.y / height < 0.84
        and 7 <= token.height * scale <= 32
        and _caret(pixels, token, scale)
    )
    return FieldFrame(words, focused)


def _blocked(value: str) -> bool:
    label = unicodedata.normalize("NFKC", value).casefold()
    return _NOT_DRAFT.search(label) is not None


def _unique(words: list[OcrToken], label: str) -> int:
    matches = [i for i, t in enumerate(words) if unicodedata.normalize("NFC", t.text) == label]
    _require(len(matches) == 1, errors.TARGET_AMBIGUOUS if matches else errors.TARGET_UNVERIFIED)
    token = words[matches[0]]
    _require(token.confidence >= MIN_CONFIDENCE and not token.detail_only and not token.icon_grid)
    return matches[0]


@dataclass
class _Draft(_Run):
    command: ClassVar[str] = "text"
    title: str = ""
    placeholder: str = ""

    def text_for(self, action: str, before: SearchView) -> str | None:
        _require(action == "field-text" and before.screen == "empty-field")
        return self.query

    def screen_for(self, tokens: list[OcrToken], anchor: str | None) -> SearchView:
        if not isinstance(tokens, FieldFrame) or self.query is None:
            raise _Stop(errors.TARGET_UNVERIFIED)
        width, height = self.window.width, self.window.height
        readback = self.pending is not None
        # After posting, only the exact draft may contain a UI word such as "email".
        # The shared sensitive-screen check still covers every token on both reads.
        _require(
            not any(
                _blocked(t.text)
                for t in tokens
                if not readback or unicodedata.normalize("NFC", t.text) != self.query
            ),
            errors.SENSITIVE_SCREEN,
        )
        header = tokens[_unique(tokens, self.title)]
        _require(0.06 < header.y / height < 0.21 and 0.12 < header.x / width < 0.88)
        index = _unique(tokens, self.query if readback else self.placeholder)
        field = tokens[index]
        _require(0.23 < field.y / height < 0.84 and 0 < field.width < width * 0.93)
        _require(
            not any(i != index and abs(t.y - field.y) < 0.06 * width for i, t in enumerate(tokens))
        )
        if not readback:
            _require(not any(unicodedata.normalize("NFC", t.text) == self.query for t in tokens))
            _require(tokens.focused == (index,))
            return SearchView("empty-field", (), lines=(header, field))
        _require(not any(unicodedata.normalize("NFC", t.text) == self.placeholder for t in tokens))
        assert self.observed is not None
        previous, old = self.observed.lines
        _require(abs(header.x - previous.x) <= 4 and abs(header.y - previous.y) <= 4)
        _require(
            abs(old.y - field.y) <= 6
            and min(abs(old.x - field.x + s * (old.width - field.width) / 2) for s in (-1, 1)) <= 10
        )
        return SearchView("draft-ready", ())


def _bad_text() -> dict[str, Any]:
    return refusal(
        "text",
        errors.USAGE,
        "Expected one safe, single-line draft.",
        "See quietphone text --help.",
        retry_safe=False,
    )


def check_text(source: TextIO) -> dict[str, Any]:
    """No host discovery, language detection, keyboard API or phone access."""
    try:
        if source.isatty():
            raise ValueError
        value = unicodedata.normalize("NFC", source.read(1025).removesuffix("\n"))
        if not valid_draft(value):
            raise ValueError
    except (OSError, ValueError):
        return _bad_text()
    return make_result(
        "text",
        ok=True,
        message="Draft accepted locally. No device access.",
        data={"preview": True, "utf16_units": units(value), "send_attempted": False},
    )


def draft(platform: Platform, source: TextIO, mode: str) -> dict[str, Any]:
    try:
        obj = private_fields(source, ("title", "placeholder", "text"))
        if (
            len(set(obj.values())) != 3
            or not all(valid_draft(v) for v in obj.values())
            or _blocked(obj["title"])
            or _blocked(obj["placeholder"])
            or min(len(obj["title"]), len(obj["placeholder"])) < 2
        ):
            raise ValueError
    except (OSError, ValueError, TypeError, RecursionError):
        return _bad_text()
    rejected = _accept_mode(platform, "text", mode)
    if rejected:
        return rejected
    watch = ConflictWatch() if mode == "parallel" else None

    def run() -> dict[str, Any]:
        start = perf_counter()
        window, baseline, failed = _preface(
            platform, "text", needs_input=True, mode=mode, watch=watch
        )
        if failed:
            return failed
        assert window is not None and baseline is not None
        flow = _Draft(
            platform,
            window,
            baseline,
            mode,
            watch,
            obj["text"],
            False,
            start,
            title=obj["title"],
            placeholder=obj["placeholder"],
        )
        try:
            flow.check_host()
            flow.observed = flow.read()
            _require(platform.permissions().input_ready, errors.PERMISSION_REQUIRED)
            flow.gate()
            flow.post("field-text", None, flow.observed)
            flow.read()
            flow.gate()
        except (Exception, KeyboardInterrupt) as exc:
            reason = exc.reason if isinstance(exc, _Stop) else errors.HOST_FAILURE
            code = (
                errors.DELIVERY_UNKNOWN
                if flow.unknown
                else errors.EFFECT_UNVERIFIED
                if flow.pending
                else reason
            )
            return refusal(
                "text",
                code,
                "Draft stopped. No send was requested.",
                "Check the field manually. Never replay a submitted draft.",
                delivery="unknown" if flow.unknown else "submitted" if flow.pending else "refused",
                effect="unverified" if flow.pending else "not_checked",
                retry_safe=False,
                data={
                    "send_attempted": False,
                    "draft_verified": False,
                    "readings": flow.reads,
                    "reason": reason,
                },
            )
        return make_result(
            "text",
            ok=True,
            message="Draft matched in the same field. No send was requested.",
            delivery="submitted",
            effect="verified",
            data={"draft_verified": True, "send_attempted": False, "readings": flow.reads},
        )

    return _run_action(platform, "text", run, watch)
