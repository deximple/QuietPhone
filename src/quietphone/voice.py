"""One final phrase maps to a bounded Home Screen operation. No arbitrary dispatch."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable
from time import perf_counter_ns
from typing import TYPE_CHECKING, Any, NamedTuple

from quietphone import errors
from quietphone.config import MAX_PHRASE_BYTES
from quietphone.results import make_result, refusal

if TYPE_CHECKING:
    from quietphone.session import Platform

MIN_SPEECH_CONFIDENCE = 0.6
_KO = {
    "설정": "설정",
    "시계": "시계",
    "카메라": "카메라",
    "계산기": "계산기",
    "캘린더": "캘린더",
    "달력": "캘린더",
    "날씨": "날씨",
    "메모": "메모",
    "지도": "지도",
    "사진": "사진",
    "앱스토어": "App Store",
    "앱 스토어": "App Store",
    "메시지": "메시지",
    "카카오톡": "카카오톡",
    "로보락": "Roborock",
}
_EN = {
    name.lower(): name
    for name in (
        "Settings",
        "Clock",
        "Camera",
        "Calculator",
        "Calendar",
        "Weather",
        "Notes",
        "Maps",
        "Photos",
        "App Store",
        "Messages",
        "KakaoTalk",
        "Roborock",
    )
}
DESTINATIONS = {
    "Settings": ("Bluetooth", "Wi-Fi", "General", "About"),
    "설정": ("Bluetooth", "Wi-Fi", "일반", "정보"),
    "Clock": ("World Clock", "Alarms", "Stopwatch", "Timers"),
    "시계": ("세계 시계", "알람", "스톱워치", "타이머"),
}
_KO_COMMAND = re.compile(
    r"(.+?) *(?:앱 *)?(?:을|를)? *(열어|실행해|켜|찾아|보여) *(?:줘|줘요|주세요)?"
)


class Intent(NamedTuple):
    action: str
    labels: tuple[str, ...] = ()


def parse_phrase(raw: str) -> Intent | None:
    """Match the whole utterance. Never repair a near match or extract a subphrase."""
    if len(raw.encode("utf-8")) > MAX_PHRASE_BYTES:
        return None
    phrase = unicodedata.normalize("NFC", raw.removesuffix("\n").removesuffix("\r"))
    if not phrase.isprintable():
        return None
    phrase = re.sub(" +", " ", phrase.strip(" ")).removesuffix(".").removesuffix("!")
    if phrase.lower() in {"cancel", "stop", "취소", "취소해", "취소해줘", "취소해 줘", "그만"}:
        return Intent("cancel")
    if ko := _KO_COMMAND.fullmatch(phrase):
        action = "find" if ko[2] in {"찾아", "보여"} else "open"
        names = re.split(" *(?:이랑|랑|하고|그리고|과|와) *", ko[1])
        labels = tuple(_KO.get(s, "") for s in names)
    elif en := re.fullmatch(r"(find|show|open) (.+)", phrase.lower()):
        action = "open" if en[1] == "open" else "find"
        labels = tuple(_EN.get(s, "") for s in en[2].split(" and "))
    else:
        return None
    if not 1 <= len(labels) <= 8 or not all(labels) or len(set(labels)) != len(labels):
        return None
    if action == "open" and (len(labels) != 1 or labels[0] not in DESTINATIONS):
        return None
    return Intent(action, labels)


def _denied(code: str, message: str) -> dict[str, Any]:
    return refusal(
        "voice",
        code,
        message,
        "Check the command and the approved window before proceeding.",
        retry_safe=False,
    )


def _plan(raw: str, timing: dict[str, float]) -> Intent | None:
    start = perf_counter_ns()
    intent = parse_phrase(raw)
    timing["plan"] = round((perf_counter_ns() - start) / 1e6, 4)
    return intent


def _fields(intent: Intent, timing: dict[str, float], *, preview: bool) -> dict[str, Any]:
    return {
        "intent": intent.action,
        "labels": list(intent.labels),
        "preview": preview,
        "voice_ms": timing,
    }


def _preview(intent: Intent | None, timing: dict[str, float], *, execute: bool) -> dict[str, Any]:
    if intent is None:
        return _denied(errors.UNSUPPORTED_ACTION, "Unsupported or ambiguous voice command.")
    return make_result(
        "voice",
        ok=True,
        message="Cancelled."
        if intent.action == "cancel"
        else "Preview only. No device was accessed.",
        data=_fields(intent, timing, preview=not execute),
    )


def plan_phrase(raw: str) -> dict[str, Any]:
    timing: dict[str, float] = {}
    return _preview(_plan(raw, timing), timing, execute=False)


def dispatch_phrase(
    raw: str,
    *,
    execute: bool,
    pin: str | None,
    mode: str,
    get_platform: Callable[[], Platform],
    timing: dict[str, float],
) -> dict[str, Any]:
    intent = _plan(raw, timing)
    if not execute or intent is None or intent.action == "cancel":
        return _preview(intent, timing, execute=execute)
    labels = intent.labels
    if (intent.action == "open" or pin is not None) and not (
        intent.action == "open" and pin == labels[0]
    ):
        return _denied(
            errors.UNSUPPORTED_ACTION, "An open command must match one explicitly allowed icon."
        )
    from quietphone.backends.macos import MacPlatform
    from quietphone.checked_read import HomeGrid, home_query
    from quietphone.session import tap_text

    started = perf_counter_ns()
    platform = get_platform()
    if intent.action == "open":
        result = tap_text(
            platform, labels[0], mode=mode, target="home-icon", expect_any=DESTINATIONS[labels[0]]
        )
    elif isinstance(platform, MacPlatform):
        with platform.observation_scope() as reader:
            result = home_query(reader, HomeGrid(fresh=True), labels, mode)
    else:
        return _denied(errors.UNSUPPORTED_OS, "Use a Mac for a live Home Screen check.")
    timing["device"] = round((perf_counter_ns() - started) / 1e6, 3)
    result["command"] = "voice"
    result["data"].update(_fields(intent, timing, preview=False))
    result["retry_safe"] = False
    return result


def _clarifies_find(
    raw: str, primary: Intent | None, alternative: str, *, uncertain: bool
) -> bool:
    """A preview may recover missing leading labels, never change an existing choice."""
    if not alternative:
        return False
    secondary = parse_phrase(alternative)
    if not secondary or secondary.action != "find":
        return False
    if primary is None:
        # Only a clipped fragment can be completed. Preserve any cancellation,
        # negation or unrecognized complete command in the first transcript.
        fragment = unicodedata.normalize("NFC", raw).replace(" ", "")
        return not re.search(r"열|실행|켜|취소|그만|중지|아니|말고|하지|마|안|찾아|보여", fragment)
    return (
        uncertain
        and primary.action == "find"
        and len(secondary.labels) > len(primary.labels)
        and secondary.labels[-len(primary.labels) :] == primary.labels
    )


def run(args: Any, get_platform: Callable[[], Platform]) -> dict[str, Any]:
    import sys

    if getattr(args, "stream", False):
        return _denied(errors.USAGE, "Text streams require the preview-only stream reader.")
    if args.execute and (args.audio is not None or args.check):
        return _denied(errors.USAGE, "Recorded files and model checks never execute a command.")
    if args.allow_open is not None and not args.execute:
        return _denied(errors.USAGE, "--allow-open requires --execute.")
    repaired = False
    uncertain = False
    timing: dict[str, float] = {}
    if args.stdin:
        try:
            raw = sys.stdin.read(MAX_PHRASE_BYTES + 1)
            raw.encode("utf-8")
        except (OSError, UnicodeError, ValueError):
            return _denied(errors.USAGE, "Use one complete UTF-8 phrase.")
    else:
        from quietphone.backends.speech import SpeechError, transcribe

        try:
            answer = transcribe(
                args.language,
                audio=args.audio,
                check=args.check,
                listen=args.listen,
                preview=not args.execute,
            )
        except SpeechError as exc:
            return _denied(exc.code, exc.message)
        if args.check:
            return make_result(
                "voice",
                ok=True,
                message="On-device dictation is ready.",
                data={"language": args.language, "ready": True, "preview": True},
            )
        raw = answer.phrase
        timing.update(answer.timing)
        primary = parse_phrase(raw)
        uncertain = answer.confidence < MIN_SPEECH_CONFIDENCE
        if args.execute and uncertain and primary and primary.action != "cancel":
            return _denied(errors.UNSUPPORTED_ACTION, "Uncertain phrase. No device was accessed.")
        if not args.execute and args.language == "ko" and _clarifies_find(
            raw, primary, answer.alternative, uncertain=uncertain
        ):
            raw = answer.alternative
            repaired = True
    result = dispatch_phrase(
        raw,
        execute=args.execute,
        pin=args.allow_open,
        mode=args.mode,
        get_platform=get_platform,
        timing=timing,
    )
    if not args.execute and result["ok"] and (repaired or uncertain):
        result["data"]["uncertain"] = True
    if repaired:
        result["data"]["repaired"] = True
    return result
