"""One bounded conversation. Plans expire on every refusal and never grant permission."""

import re
import signal
import sys
import unicodedata
from argparse import Namespace
from collections.abc import Callable, Iterable
from contextlib import ExitStack
from threading import Event
from time import perf_counter_ns
from typing import TYPE_CHECKING, Any, TextIO

from quietphone import __version__, errors, planners
from quietphone.config import MAX_PHRASE_BYTES, OBSERVE_MAX_REQUESTS
from quietphone.expectations import OpenTiming
from quietphone.line_stream import lines, write_reply
from quietphone.models_cli import selection
from quietphone.results import make_result, refusal
from quietphone.voice import DESTINATIONS, Intent, parse_phrase

if TYPE_CHECKING:
    from quietphone.backends.macos import MacPlatform
    from quietphone.checked_read import HomeGrid
    from quietphone.session import Platform

Reply = dict[str, Any]


def _denied(code: str, reason: str) -> Reply:
    return refusal(
        "live",
        code,
        reason,
        "Check the scope and current screen. Start a new session.",
        retry_safe=False,
    )


def _validate(a: Namespace) -> bool:
    try:
        selection(a.engine, a.model, a.effort)
    except ValueError:
        return False
    return (
        (
            (a.execute and a.window_id is not None and 0 < a.window_id <= 0xFFFFFFFF)
            or (not a.execute and a.window_id is None and not a.allow_open)
        )
        and (not a.allow_home or bool(a.allow_open))
        and len(set(a.allow_open)) == len(a.allow_open)
    )


_DETAILS = {label.lower(): label for labels in DESTINATIONS.values() for label in labels}
_DETAILS.update(
    {"블루투스": "Bluetooth", "와이파이": "Wi-Fi", "와이 파이": "Wi-Fi", "wifi": "Wi-Fi"}
)


def _parse(line: str) -> tuple[str, Intent | None]:
    if not line.isprintable():
        return "", None
    text = unicodedata.normalize("NFC", line).strip(" ")
    text = re.sub(r"^(?:quiet ?phone|콰이어트 ?폰),? +", "", text, flags=re.I)
    text = re.sub(" +", " ", text).removesuffix(".").removesuffix("!")
    if text.lower() in {
        "멈춰",
        "멈춰 줘",
        "멈춰줘",
        "정지",
        "아니",
        "잠깐",
        "중지",
        "끝",
        "stop listening",
    }:
        return text, Intent("cancel")
    if text.lower() in {
        "홈",
        "홈으로",
        "홈으로 가",
        "홈으로 가줘",
        "홈으로 가 줘",
        "홈 화면",
        "홈 화면으로",
        "home",
        "go home",
        "go back home",
    }:
        return text, Intent("home")
    text = re.sub(r"^please +", "", text, flags=re.I)
    text = re.sub(r"^(?:아이폰에서|아이폰|on my iphone) +", "", text, flags=re.I)
    normalized = re.sub(r" +좀 +(?=열어|실행해|켜|찾아|보여)", " ", text)
    query = re.fullmatch(r"(.+?) *(?:어디 *(?:있어|있지|있어요))\??", normalized)
    if query:
        return text, parse_phrase(query[1] + " 찾아")
    detail = re.fullmatch(r"(.+?) *(?:있어|보여|확인해(?: *줘)?)\??", normalized)
    english = re.fullmatch(r"(?:check|is) (.+?)(?: visible)?\??", normalized, flags=re.I)
    if detail or english:
        name = (detail or english)[1].lower()
        if name in _DETAILS:
            return text, Intent("check", (_DETAILS[name],))
    return text, parse_phrase(normalized)


def _ms(start: int) -> float:
    return round((perf_counter_ns() - start) / 1e6, 4)


class Conversation:
    def __init__(
        self, args: Namespace, platform: Callable[[], "Platform"], stop: Event, stack: ExitStack
    ) -> None:
        self.args = args
        self.model, self.effort = selection(args.engine, args.model, args.effort)
        self.stop = stop
        self.stack = stack
        self.platform = platform
        self.reader: MacPlatform | None = None
        self.grid: HomeGrid | None = None
        self.anchor: str | None = None
        self.details: tuple[str, ...] = ()
        # Reuse validated language plans only. A new utterance always needs new device evidence.
        self.agreed: set[Intent] = set()
        self.agy = None
        if args.engine == "agy":
            from quietphone.agy import AgyStream

            self.agy = AgyStream(self.model, stop)
            self.stack.callback(self.agy.close)

    def connect(self) -> Reply | None:
        from quietphone.backends.macos import MacPlatform
        from quietphone.checked_read import HomeGrid

        platform = self.platform()
        if not isinstance(platform, MacPlatform):
            return _denied(errors.UNSUPPORTED_OS, "A Mac is required for device work.")
        self.reader = self.stack.enter_context(
            platform.observation_scope(
                window_id=self.args.window_id, stopped=self.stop.is_set, live_frames=True
            )
        )
        self.grid = HomeGrid()
        return None

    def ready(self) -> Reply:
        a = self.args
        if a.execute:
            if failure := self.connect():
                return failure
            assert self.reader is not None
            from quietphone.session import session_status

            # Ready only acknowledges the worker and existing session. It never authorizes a
            # post. Perform the fresh helper check under the action lock, after speech ends.
            status = session_status(self.reader)
            if not status["ok"]:
                status.update(command="live", retry_safe=False)
                return status
            if not status["data"]["valid"]:
                return _denied(errors.DEVICE_IDENTITY_UNVERIFIED, "An approved window is required.")
            self.reader.prepare_reader()
        if self.agy:
            try:
                self.agy.start()
            except planners.PlannerError:
                return _denied(errors.HOST_FAILURE, "Could not start agy.")
        return make_result(
            "live",
            ok=True,
            message="Ready for final phrases.",
            data={
                "event": "ready",
                "preview": not a.execute,
                "version": __version__,
                "engine": a.engine,
                "model": self.model,
                "effort": self.effort,
                "window_id": a.window_id,
            },
        )

    def run(self, raw: bytes) -> Reply:
        if len(raw) > MAX_PHRASE_BYTES:
            raise ValueError
        started = perf_counter_ns()
        text, intent = _parse(raw.decode("utf-8"))
        a = self.args
        if not intent:
            return _denied(errors.UNSUPPORTED_ACTION, "Unsupported or ambiguous instruction.")
        if a.execute and (
            (intent.action == "open" and intent.labels[0] not in a.allow_open)
            or (intent.action == "home" and (not a.allow_home or not self.anchor))
            or (intent.action == "check" and intent.labels[0] not in self.details)
            or (self.anchor and intent.action not in ("home", "check", "cancel"))
        ):
            return _denied(errors.UNSUPPORTED_ACTION, "Outside the approved scope or screen.")
        reused = intent in self.agreed
        try:
            if not reused:
                intent = planners.plan(
                    a.engine, self.model, text, intent, self.stop, self.agy, effort=self.effort
                )
                if a.engine != "quietphone" and intent.action != "cancel":
                    self.agreed.add(intent)
        except planners.PlannerError:
            return _denied(errors.TARGET_UNVERIFIED, "Planner unavailable or plans did not match.")
        timing = {"plan": _ms(started)}
        if self.stop.is_set():
            return _denied(errors.TARGET_CHANGED, "Stopped before dispatch.")
        if intent.action == "cancel" or not a.execute:
            result = make_result(
                "live",
                ok=True,
                message="Stopped."
                if intent.action == "cancel"
                else "Preview only. No device was accessed.",
            )
        else:
            before = perf_counter_ns()
            checks = self.reader.window_checks if self.reader is not None else 0
            window_ns = self.reader.window_check_ns if self.reader is not None else 0
            marks = OpenTiming() if intent.action == "open" else None
            result = self._device(intent, marks)
            if marks and result["ok"] and result["effect"] == "verified":
                timing.update(marks.offsets(started, perf_counter_ns()))
            timing["device"] = _ms(before)
            if self.reader is not None:
                result["data"]["window_checks"] = self.reader.window_checks - checks
                timing["window_check"] = round((self.reader.window_check_ns - window_ns) / 1e6, 4)
        timing["total"] = _ms(started)
        result.update(command="live", retry_safe=False)
        result["data"].update(
            intent=intent.action,
            labels=list(intent.labels),
            preview=not a.execute,
            engine=a.engine,
            model=self.model,
            effort=self.effort,
            plan_reused=reused,
            voice_ms=timing,
        )
        if self.agy and intent.action != "cancel":
            result["data"]["output_tokens_per_second"] = (
                None if reused else self.agy.tokens_per_second
            )
        return result

    def _device(self, intent: Intent, marks: OpenTiming | None) -> Reply:
        from quietphone.checked_read import HomeGrid, home_query
        from quietphone.session import tap_text

        if self.reader is None and (failure := self.connect()):
            return failure
        assert self.reader is not None and self.grid is not None
        mode = self.args.mode
        if intent.action == "check":
            from quietphone.session import verify_text

            result = verify_text(self.reader, intent.labels[0], exact=True, mode=mode)
            if result["code"] == errors.TARGET_NOT_FOUND and result["effect"] == "contradicted":
                # A readable negative answers the question. Home still needs a fresh anchor check.
                return make_result(
                    "live",
                    ok=True,
                    effect="contradicted",
                    message="The requested label was not seen in this reading.",
                    focus=result["focus"],
                )
            # No raw tokens or coordinates on the live pipe, even for ambiguity.
            result["data"].pop("matches", None)
            result["privacy"]["ocr_text_returned"] = False
            return result
        if intent.action == "home":
            from quietphone.search import search

            assert self.anchor is not None
            result = search(self.reader, "home", anchor=self.anchor, mode=mode)
            self.anchor = None
            self.details = ()
            self.grid = HomeGrid()
            return result
        if intent.action == "find":
            return home_query(self.reader, self.grid, intent.labels, mode)
        label = intent.labels[0]
        # Do the exact icon lookup on the first full tap frame. Both pre-press frames
        # must independently match the Home grid. No cached frame can authorize input.
        result = tap_text(
            self.reader,
            label,
            mode=mode,
            target="home-icon",
            expect_any=DESTINATIONS[label],
            home_layout=self.grid.check,
            timing=marks,
        )
        result["data"].pop("matches", None)
        result["privacy"]["ocr_text_returned"] = False
        if result["ok"] and result["effect"] == "verified":
            matches = result["data"]["verification"]["matched"]
            self.anchor = matches[0]
            self.details = DESTINATIONS[label]
        return result


def serve(
    args: Namespace,
    requests: Iterable[bytes],
    out: TextIO,
    platform: Callable[[], "Platform"],
    stop: Event,
) -> int:
    if not _validate(args):
        return write_reply(_denied(errors.USAGE, "Invalid live session options."), out)
    with ExitStack() as stack:
        session = Conversation(args, platform, stop, stack)
        if args.events and (code := write_reply(session.ready(), out)):
            return code
        try:
            for count, raw in enumerate(requests, 1):
                if stop.is_set():
                    return 130
                result = session.run(raw)
                code = write_reply(result, out)
                if (
                    code
                    or stop.is_set()
                    or count >= OBSERVE_MAX_REQUESTS
                    or result["data"]["intent"] == "cancel"
                ):
                    return code
        except (ValueError, UnicodeError):
            return write_reply(
                _denied(errors.USAGE, "Expected one complete bounded UTF-8 line."), out
            )
    return 0


def serve_stdio(args: Namespace, platform: Callable[[], "Platform"]) -> int:
    stop = Event()

    def requests() -> Iterable[bytes]:
        # Validate CLI choices before touching stdin, even with no attached terminal.
        yield from lines(
            sys.stdin.fileno(),
            limit=MAX_PHRASE_BYTES,
            require_lf=True,
            one_at_a_time=args.execute,
        )

    old = signal.signal(signal.SIGUSR1, lambda *_: stop.set())
    try:
        return serve(args, requests(), sys.stdout, platform, stop)
    except (BrokenPipeError, OSError):
        return 1
    except KeyboardInterrupt:
        return 130
    finally:
        signal.signal(signal.SIGUSR1, old)
