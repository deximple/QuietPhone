"""Command orchestration. Input is refused unless every check passes."""

from collections.abc import Callable
from contextlib import suppress
from time import perf_counter
from typing import Any, Protocol, TypeVar

from quietphone import __version__, errors
from quietphone.app_pages import PageTurn
from quietphone.backends.agent_desktop import CHECK_RESULTS
from quietphone.backends.frame_poll import FramePoll
from quietphone.config import (
    DEFAULT_MODE,
    FOCUS_GUARD_INTERVAL_SECONDS,
    FOCUS_GUARD_SAMPLES,
    IDLE_SECONDS,
    MAX_BENCHMARK_SAMPLES,
    MAX_PHRASE_BYTES,
    MAX_WAIT_LABELS,
    MAX_WAIT_SECONDS,
    MIN_CONFIDENCE,
    MODES,
    OBSERVE_IDLE_SECONDS,
    OBSERVE_MAX_BYTES,
    OBSERVE_MAX_REQUESTS,
    TARGETS,
    VISION_TIMEOUT_SECONDS,
    WAIT_POLL_SECONDS,
)
from quietphone.conflict import ConflictWatch
from quietphone.discovery import select_mirror, title_class
from quietphone.expectations import OpenTiming, Verification
from quietphone.focus import (
    focus_known,
    focus_report,
    mirror_has_focus,
    same_owner,
    same_pointer,
)
from quietphone.hit_test import interpret_window_number
from quietphone.hostfacts import input_failed_without_mirror, required_input_met
from quietphone.matching import (
    authentication_keypad,
    distinct_labels,
    safe_local_point,
    screen_blocks_input,
    visible_matches,
    whole_label_groups,
    whole_labels,
)
from quietphone.models import FocusSample, OcrToken, Window
from quietphone.results import make_result, refusal
from quietphone.room_map import RoomPanel, room_target
from quietphone.targets import TapTarget, resolve_target

T = TypeVar("T")


class Platform(Protocol):
    supported: bool

    def process_running(self) -> bool: ...

    def list_windows(self) -> list[Window]: ...

    def permissions(self) -> Any: ...

    def idle_seconds(self) -> float: ...

    def sample_focus(self) -> FocusSample: ...

    def recognize(self, window: Window) -> list[OcrToken]: ...

    def confirm_window(self, window: Window) -> str: ...

    def session_target(self) -> tuple[int, int, float, float, float, float] | None: ...

    def accept_target(self, window: Window) -> None: ...

    def clear_target(self) -> None: ...

    def session_block_reason(self, window: Window | None) -> str | None: ...

    def input_checks(self) -> dict[str, bool]: ...

    def submit_turn(self, window: Window, turn: PageTurn, probe: Callable[[], None]) -> None: ...

    def submit_search(
        self, window: Window, action: str, value: str | None, probe: Callable[[], None]
    ) -> None: ...

    def submit_tap(self, window: Window, local_x: int, local_y: int, probe: object = None) -> int | None: ...

    def try_lock(self) -> bool: ...

    def release_lock(self) -> None: ...

    def monotonic(self) -> float: ...

    def sleep(self, seconds: float) -> None: ...

    def hit_testing_available(self) -> bool: ...

    def pointer_window_id(self) -> int | None: ...

    def mirror_on_screen(self, window: Window) -> bool | None: ...

    def while_busy(self, work: Callable[[], T], tick: Callable[[], None]) -> T: ...

    def doctor_readers(self) -> dict[str, Callable[[], Any]]: ...


def _retryable(code: str) -> bool:
    return code in errors.RETRYABLE


def _host_failure(command: str, exc: Exception, *, posted: bool = False) -> dict[str, Any]:
    """Name the failure type only. Its message can contain a path or screen text."""
    data = {"error": type(exc).__name__}
    if posted:
        return refusal(
            command,
            errors.DELIVERY_UNKNOWN,
            "The host failed around a submitted tap. It was not repeated.",
            "Read the screen with quietphone verify before any other action.",
            retry_safe=False,
            delivery="unknown",
            effect="unverified",
            data=data,
        )
    if isinstance(exc, errors.VisionTimeout):
        if exc.stage in ("transfer", "response", "decode"):
            data["stage"] = exc.stage
        return refusal(
            command, errors.HOST_FAILURE,
            "Local OCR exceeded its time limit. Nothing was sent.",
            "Check the host and phone state before deciding on a new action.",
            retry_safe=False, data=data,
        )
    return refusal(
        command,
        errors.HOST_FAILURE,
        "A macOS call or helper program failed. Nothing was sent.",
        "Run quietphone doctor, then look again.",
        retry_safe=False,
        data=data,
    )


def _locked(platform: Platform, command: str, body: Callable[[], dict[str, Any]]) -> dict[str, Any]:
    try:
        owned = platform.try_lock()
    except OSError as exc:
        return _host_failure(command, exc)
    if not owned:
        return refusal(
            command,
            errors.DEVICE_BUSY,
            "Another QuietPhone process owns the mirror.",
            "Wait for that process to finish. Do not start a second action.",
            retry_safe=False,
        )
    try:
        return body()
    except Exception as exc:
        return _host_failure(command, exc)
    finally:
        # The kernel frees the lock when the process exits. Losing the result of a tap is worse.
        with suppress(OSError):
            platform.release_lock()


def _run_action(
    platform: Platform, command: str, body: Callable[[], dict[str, Any]], watch: ConflictWatch | None
) -> dict[str, Any]:
    """Give reads and taps the same mode and activity reporting, including refusals."""
    result = _locked(platform, command, body)
    if result["ok"] or result["delivery"] == "submitted":
        result["data"]["mode"] = "parallel" if watch is not None else "strict"
    if watch is not None and watch.samples:
        verified = result["ok"] and result["delivery"] == "submitted"
        result["focus"] = {**(result["focus"] or {}), **watch.report(target_verified=verified)}
    return result


def _require_window(platform: Platform, command: str) -> tuple[Window | None, dict[str, Any] | None]:
    window, code = select_mirror(platform.list_windows(), process_running=platform.process_running())
    if code == errors.WINDOW_AMBIGUOUS:
        return None, refusal(
            command,
            code,
            "More than one mirror window is visible.",
            "Leave only one iPhone Mirroring window on screen, then look again.",
            retry_safe=_retryable(code),
        )
    if code == errors.MIRROR_NOT_RUNNING:
        return None, refusal(
            command,
            code,
            "iPhone Mirroring is not running.",
            "Open iPhone Mirroring yourself and connect the phone. QuietPhone will not launch it.",
            retry_safe=False,
        )
    if code == errors.MIRROR_NOT_CONNECTED or window is None:
        return None, refusal(
            command,
            errors.MIRROR_NOT_CONNECTED,
            "No connected portrait mirror window was found.",
            "Connect the phone in iPhone Mirroring yourself, then retry.",
            retry_safe=False,
        )
    return window, None


def _accept_mode(platform: Platform, command: str, mode: str) -> dict[str, Any] | None:
    if mode not in MODES:
        return refusal(command, errors.USAGE, "Mode must be strict or parallel.", "Pass --mode strict or --mode parallel.", retry_safe=False)
    if not platform.supported:
        return None
    try:
        available = platform.hit_testing_available()
    except Exception:
        available = False
    if not available:
        return refusal(
            command,
            errors.ACTIVITY_UNKNOWN,
            "QuietPhone cannot see which window is under the pointer.",
            "Check the pointer hit test with quietphone doctor.",
            retry_safe=False,
        )
    return None


def _conflict_refusal(
    command: str,
    watch: ConflictWatch,
) -> dict[str, Any] | None:
    reason = watch.blocked()
    if reason is None:
        return None
    focus = watch.report(target_verified=False)
    if reason == "focus":
        return refusal(
            command,
            errors.FOCUS_CHANGED,
            "The mirror has foreground or keyboard focus.",
            "Use another Mac app. QuietPhone will not take the mirror forward.",
            retry_safe=False,
            focus=focus,
        )
    if reason == "pointer":
        return refusal(
            command,
            errors.HUMAN_ACTIVE,
            "The pointer is on the mirror window.",
            "Keep the pointer off the phone window. Check the screen before any new action.",
            retry_safe=False,
            focus=focus,
        )
    return refusal(
        command,
        errors.ACTIVITY_UNKNOWN,
        "Could not confirm mirror visibility, focus, or the window under the pointer.",
        "Check that the mirror is on the current Space and the pointer is over another app.",
        retry_safe=False,
        focus=focus,
    )


def _on_current_space(platform: Platform, window: Window) -> bool:
    """The full window list includes other Spaces. Require positive visibility evidence."""
    try:
        return platform.mirror_on_screen(window) is True
    except Exception:
        return False


def _note_parallel(platform: Platform, watch: ConflictWatch, sample: FocusSample, window: Window) -> None:
    if not _on_current_space(platform, window):
        watch.unknown = True
    try:
        hit = platform.pointer_window_id()
    except Exception:
        watch.unknown = True
        hit = None
    watch.note(sample, hit, window)
    # Typing in another app can leave both the pointer and the owner unchanged.
    # An unavailable idle timer never vetoes parallel work.
    if not watch.recent_input:
        with suppress(Exception):
            watch.recent_input = platform.idle_seconds() < IDLE_SECONDS


def _watched(
    platform: Platform, window: Window, watch: ConflictWatch | None, work: Callable[[], T],
    *, interrupt: Callable[[], None] | None = None,
) -> T:
    """Run a slow read. Parallel mode keeps sampling, so a short visit to the phone is not missed."""
    if watch is None:
        return work()

    def tick() -> None:
        first = watch.blocked() is None
        _note_parallel(platform, watch, platform.sample_focus(), window)
        if first and interrupt is not None and watch.blocked() is not None:
            interrupt()

    result = platform.while_busy(work, tick)
    # Even a fast call may finish between ticks with a different owner or hit.
    tick()
    return result


def _after_read(
    platform: Platform, command: str, watch: ConflictWatch | None, window: Window, baseline: FocusSample,
    samples: list[FocusSample] | None = None,
) -> dict[str, Any] | None:
    if watch is not None:
        conflict = _conflict_refusal(command, watch)
        if conflict is not None:
            return conflict
    current, _ = select_mirror(platform.list_windows(), process_running=platform.process_running())
    if current != window:
        return _changed_window(command)
    if getattr(platform, "requires_live_session", False) and not _session_matches(platform, window):
        return _approval_expired(command)
    if watch is None:
        # Strict reads also yield when the person returns during a blocking call.
        return _observe_guard(
            platform, baseline, window, command,
            samples if samples is not None else [baseline], mode="strict",
        )
    return None


def _changed_window(command: str) -> dict[str, Any]:
    return refusal(
        command,
        errors.TARGET_CHANGED,
        "The mirror changed during the command.",
        "Look again. The previous reading was discarded.",
        retry_safe=False,
    )


def _read_screen(
    platform: Platform, window: Window, command: str, watch: ConflictWatch | None, baseline: FocusSample,
    samples: list[FocusSample] | None = None, *, poll: FramePoll | None = None,
) -> tuple[list[OcrToken], dict[str, Any] | None]:
    def read() -> list[OcrToken]:
        observe = getattr(platform, "recognize_frame", None)
        if observe is not None:
            return observe(window, command, poll)
        if command == "chat":
            return getattr(platform, "recognize_chat", platform.recognize)(window)
        return platform.recognize(window)

    try:
        tokens = _watched(
            platform, window, watch, read, interrupt=getattr(platform, "interrupt_reader", None)
        )
    except OSError:
        # A shutdown wakes the native channel with EOF or a socket error.
        if watch is not None and (conflict := _conflict_refusal(command, watch)) is not None:
            return [], conflict
        raise
    failure = _after_read(platform, command, watch, window, baseline, samples)
    if failure is not None:
        return [], failure
    return tokens, _classify(command, tokens)


def _resting_pointer(platform: Platform, command: str, window: Window) -> dict[str, Any] | None:
    """Strict reads and taps require the current Space even while the Mac is idle."""
    if not _on_current_space(platform, window):
        return refusal(
            command,
            errors.ACTIVITY_UNKNOWN,
            "Could not confirm the mirror is on the current Space.",
            "Keep the mirror on the current Space, behind another Mac app.",
            retry_safe=False,
        )
    try:
        hit = platform.pointer_window_id()
    except Exception:
        hit = None
    if interpret_window_number(hit) is None:
        return refusal(
            command,
            errors.ACTIVITY_UNKNOWN,
            "The window under the pointer could not be determined.",
            "Nothing was sent. Do not guess which window was under the pointer.",
            retry_safe=False,
        )
    if hit == window.window_id:
        return refusal(
            command,
            errors.HUMAN_ACTIVE,
            "The pointer is on the mirror window.",
            "Keep the pointer off the phone window. Check the screen before any new action.",
            retry_safe=False,
        )
    return None


def _preface(
    platform: Platform,
    command: str,
    *,
    needs_input: bool,
    mode: str,
    anchor: Window | None = None,
    watch: ConflictWatch | None = None,
    checkpoint: Callable[[str], None] | None = None,
) -> tuple[Window | None, FocusSample | None, dict[str, Any] | None]:
    if not platform.supported:
        return None, None, refusal(
            command,
            errors.UNSUPPORTED_OS,
            "This operating system cannot host iPhone Mirroring.",
            "Run QuietPhone on a Mac.",
            retry_safe=False,
        )
    # Both input readiness checks include all permissions. Observation checks only
    # need capture permission and never authorize a post.
    input_checks = platform.input_checks() if needs_input else {}
    if needs_input and input_failed_without_mirror(input_checks):
        return None, None, refusal(
            command,
            errors.PERMISSION_REQUIRED,
            "Input dependencies are missing. Doctor would report input_ready false.",
            "Run quietphone doctor. Grant Screen Recording and Accessibility to the app that runs QuietPhone.",
            retry_safe=False,
        )
    if not needs_input and not platform.permissions().capture_ready:
        return None, None, refusal(
            command,
            errors.PERMISSION_REQUIRED,
            "Screen capture permission is missing.",
            "Grant Screen Recording in System Settings. QuietPhone will not change it.",
            retry_safe=False,
        )
    window, failed = _require_window(platform, command)
    if failed is not None or window is None:
        return None, None, failed
    if anchor is not None and window != anchor:
        return None, None, _changed_window(command)
    if needs_input and not required_input_met(platform.input_checks()):
        return None, None, refusal(
            command,
            errors.PERMISSION_REQUIRED,
            "Input dependencies are missing. Doctor would report input_ready false.",
            "Run quietphone doctor. Grant Screen Recording and Accessibility to the app that runs QuietPhone.",
            retry_safe=False,
        )
    if mode == "strict" and platform.idle_seconds() < IDLE_SECONDS:
        return None, None, refusal(
            command,
            errors.HUMAN_ACTIVE,
            "The Mac was used recently. QuietPhone yielded.",
            "Pause pointer and keyboard use, then look at the phone again.",
            retry_safe=False,
        )
    sample = platform.sample_focus()
    if mode == "parallel":
        if watch is None:
            return None, None, refusal(
                command,
                errors.ACTIVITY_UNKNOWN,
                "Parallel mode has no conflict watch.",
                "Run quietphone doctor.",
                retry_safe=False,
            )
        _note_parallel(platform, watch, sample, window)
        blocked = _conflict_refusal(command, watch)
        if blocked is not None:
            return None, None, blocked
    elif not focus_known(sample) or mirror_has_focus(sample, window.pid):
        return None, None, refusal(
            command,
            errors.FOCUS_CHANGED,
            "Focus is unknown or the mirror is already the foreground app.",
            "Focus a different Mac app. QuietPhone will not activate the mirror.",
            retry_safe=False,
            focus=focus_report([sample], window.pid),
        )
    else:
        resting = _resting_pointer(platform, command, window)
        if resting is not None:
            return None, None, resting

    # A pinned live worker also requires approval for read-only follow-ups.
    scoped = command in {"home", "benchmark"} or getattr(platform, "requires_live_session", False)
    if scoped and not _session_matches(platform, window):
        return None, None, _approval_expired(command)

    def confirm() -> str:
        if checkpoint is not None:
            checkpoint("initial")
        # Preparation accepts no window or query. Only the subsequent checked read
        # can capture a frame. A readiness probe never starts the reader.
        prepare = getattr(platform, "prepare_reader", None)
        if command != "status" and prepare is not None:
            prepare()
        if checkpoint is not None:
            checkpoint("prepare")
        result = platform.confirm_window(window)
        if checkpoint is not None:
            checkpoint("window_check")
        return result

    confirmation = _watched(
        platform, window, watch, confirm, interrupt=getattr(platform, "interrupt_confirmation", None)
    )
    blocked = _after_read(platform, command, watch, window, sample)
    if blocked is not None:
        return None, None, blocked
    if confirmation != "confirmed" and (needs_input or confirmation != "unavailable"):
        check = confirmation if confirmation in CHECK_RESULTS else "rejected"
        recovery = {
            "interactive_controls": "Check iPhone Mirroring for a connection prompt. Only the person can dismiss it.",
            "unavailable": "Install agent-desktop and check quietphone doctor.",
            "start_failed": "Check that agent-desktop can start a local session without tracing.",
            "snapshot_failed": "Check the agent-desktop installation and Accessibility permission.",
            "invalid_response": "Check the agent-desktop installation and version.",
        }.get(check, "Check the mirror connection and window. Session approval cannot override this refusal.")
        return None, None, refusal(
            command,
            errors.DEVICE_IDENTITY_UNVERIFIED,
            "agent-desktop could not confirm the mirror window.",
            recovery,
            retry_safe=False,
            focus=focus_report([sample], window.pid),
            data={"window_check": check},
        )
    if needs_input and not _session_matches(platform, window):
        return None, None, refusal(
            command,
            errors.DEVICE_IDENTITY_UNVERIFIED,
            "This session has no explicit target window.",
            "Only after the person accepts this window, run quietphone session confirm --window-id ID.",
            retry_safe=False,
            focus=focus_report([sample], window.pid),
            data={"window_check": "confirmed"},
        )
    return window, sample, None


def _target_key(window: Window) -> tuple[int, int, float, float, float, float]:
    return (window.pid, window.window_id, window.x, window.y, window.width, window.height)


def _approval_expired(command: str) -> dict[str, Any]:
    return refusal(
        command,
        errors.DEVICE_IDENTITY_UNVERIFIED,
        "The approved target expired or no longer matches.",
        "Run quietphone session status. Nothing was tapped.",
        retry_safe=False,
    )


def _session_matches(platform: Platform, window: Window) -> bool:
    return platform.session_target() == _target_key(window)


def _classify(command: str, tokens: list[OcrToken]) -> dict[str, Any] | None:
    if authentication_keypad(tokens):
        return refusal(
            command,
            errors.SENSITIVE_SCREEN,
            "Authentication is required.",
            "Only the person can authenticate. Never request the passcode.",
            retry_safe=False,
            data={"blocked_context": "authentication-keypad"},
        )
    reason = screen_blocks_input(tokens)
    if reason == "disconnected":
        return refusal(
            command,
            errors.MIRROR_NOT_CONNECTED,
            "The mirror does not show a connected phone.",
            "Reconnect iPhone Mirroring yourself. QuietPhone will not dismiss that screen.",
            retry_safe=False,
        )
    if reason == "sensitive":
        return refusal(
            command,
            errors.SENSITIVE_SCREEN,
            "The screen looks sensitive, or its text is untrusted. Nothing was executed.",
            "Leave the screen yourself, then retry on a harmless page.",
            retry_safe=False,
        )
    return None


def _public_match(token: OcrToken) -> dict[str, Any]:
    return {
        "text": token.text,
        **({"detail_only": True} if token.detail_only else {}),
        "x": int(round(token.x)),
        "y": int(round(token.y)),
        "confidence": token.confidence,
    }


def _target_match(token: OcrToken, window: Window) -> dict[str, Any]:
    target = resolve_target(token, window)
    kind = target.kind if target and token.confidence >= MIN_CONFIDENCE else "unresolved"
    return {**_public_match(token), "target": kind}


def _invalid_query(command: str, queries: tuple[str, ...], exact: bool) -> dict[str, Any] | None:
    if (len(queries) > 1 and not exact) or (exact and not distinct_labels(queries)):
        return refusal(
            command,
            errors.USAGE,
            "Exact queries need distinct labels of at least two characters.",
            "Use --exact for multiple searches and check the label lengths.",
            retry_safe=False,
        )
    return None


def _timing(
    start: float, preflight: float, target: float, delivery: float | None = None
) -> dict[str, int]:
    """Monotonic durations only. Excludes process startup and lock acquisition."""
    end = perf_counter()
    spans = {"total": end - start, "preflight": preflight - start, "target": target - preflight}
    if delivery is not None:
        spans.update(delivery=delivery - target, verification=end - delivery)
    return {key: round(value * 1000) for key, value in spans.items()}


def _run_read(
    platform: Platform, command: str, mode: str, body: Callable[[], dict[str, Any]],
    watch: ConflictWatch | None,
) -> dict[str, Any]:
    """Overlap a helper-free reader's imports with host imports under the lock."""
    if mode not in MODES:
        return refusal(
            command, errors.USAGE, "Mode must be strict or parallel.",
            "Pass --mode strict or --mode parallel.", retry_safe=False,
        )

    def checked() -> dict[str, Any]:
        preload = getattr(platform, "preload_reader", None)
        if platform.supported and preload is not None:
            preload()
        return _accept_mode(platform, command, mode) or body()

    return _run_action(platform, command, checked, watch)


def find_text(
    platform: Platform,
    query: str,
    *,
    mode: str = DEFAULT_MODE,
    exact: bool = False,
    additional: tuple[str, ...] = (),
    panel: bool = False,
) -> dict[str, Any]:
    if panel and (not exact or not additional):
        return refusal(
            "find",
            errors.USAGE,
            "A panel requires two or more exact labels.",
            "Pass --exact with distinct anchors.",
            retry_safe=False,
        )
    queries = (query, *additional)
    rejected = _invalid_query("find", queries, exact)
    if rejected is not None:
        return rejected
    watch = ConflictWatch() if mode == "parallel" else None

    def body() -> dict[str, Any]:
        start = perf_counter()
        window, baseline, failed = _preface(
            platform, "find", needs_input=panel, mode=mode, watch=watch
        )
        if failed is not None or window is None or baseline is None:
            return failed or refusal(
                "find",
                errors.MIRROR_NOT_CONNECTED,
                "No mirror.",
                "Connect the phone.",
                retry_safe=False,
            )
        preflight = perf_counter()
        timer = FramePoll(measure_only=True)
        tokens, blocked = _read_screen(platform, window, "find", watch, baseline, poll=timer)
        if blocked is not None:
            return blocked
        if not tokens:
            return refusal(
                "find",
                errors.EFFECT_UNVERIFIED,
                "OCR returned nothing, so the search has no answer.",
                "Look again. An empty reading is not proof that the label is absent.",
                retry_safe=False,
                effect="unverified",
            )
        groups = (
            whole_label_groups(tokens, queries)
            if exact
            else [visible_matches(tokens, query, exact=False)]
        )
        found = [item for group in groups for item in group]
        panel_data: dict[str, object] = {}
        if panel:
            if not all(len(g) == 1 and g[0].confidence >= MIN_CONFIDENCE for g in groups):
                return refusal(
                    "find",
                    errors.TARGET_UNVERIFIED,
                    "Panel labels could not be verified.",
                    "Check the intended screen.",
                    retry_safe=False,
                )
            veto = _commit_gate(platform, window, baseline, "find", mode, watch)
            if veto:
                return veto
            if isinstance(tokens, RoomPanel):
                panel_data = {
                    "kind": "room-map",
                    "number_one": tokens.evidence["number_one"],
                    "multiple_badges": len(tokens.evidence["badges"]) > 1
                    or tokens.evidence["additional_badge"],
                    "start_available": bool(tokens.evidence["play"]),
                    "selected_rooms": [t.text for t in found if room_target(tokens, t, window)],
                }
            else:
                panel_data = {"kind": "unverified"}
        return make_result(
            "find",
            ok=True,
            message="Matching labels only. Other screen text was not returned.",
            effect="not_checked",
            ocr_text_returned=bool(found),
            data={
                **({"panel": panel_data} if panel else {}),
                "ambiguous": any(len(group) > 1 for group in groups),
                "counts": [len(group) for group in groups],
                "matches": [_target_match(token, window) for token in found],
                "timing_ms": {
                    **_timing(start, preflight, perf_counter()),
                    **timer.timing().get("timing_ms", {}),
                },
            },
        )

    return _run_read(platform, "find", mode, body, watch)


def verify_text(platform: Platform, query: str, *, mode: str = DEFAULT_MODE, exact: bool = False) -> dict[str, Any]:
    rejected = _invalid_query("verify", (query,), exact)
    if rejected is not None:
        return rejected
    watch = ConflictWatch() if mode == "parallel" else None

    def body() -> dict[str, Any]:
        start = perf_counter()
        window, baseline, failed = _preface(platform, "verify", needs_input=False, mode=mode, watch=watch)
        if failed is not None or window is None or baseline is None:
            return failed or refusal("verify", errors.MIRROR_NOT_CONNECTED, "No mirror.", "Connect the phone.", retry_safe=False)
        preflight = perf_counter()
        timer = FramePoll(measure_only=True)
        tokens, blocked = _read_screen(platform, window, "verify", watch, baseline, poll=timer)
        if blocked is not None:
            return blocked
        if not tokens:
            return refusal(
                "verify",
                errors.EFFECT_UNVERIFIED,
                "OCR returned nothing, so the effect is unverified.",
                "Look again. An empty reading is not proof that the label is absent.",
                retry_safe=False,
                effect="unverified",
            )
        found = visible_matches(tokens, query, exact=exact)
        if len(found) == 1:
            if not found[0].confidence >= MIN_CONFIDENCE:
                return refusal(
                    "verify", errors.EFFECT_UNVERIFIED,
                    "The exact label was too uncertain to verify.",
                    "Do not repeat any previous tap.", retry_safe=False, effect="unverified",
                )
            return make_result(
                "verify",
                ok=True,
                message="The label is visible.",
                effect="verified",
                ocr_text_returned=True,
                data={
                    "matches": [_public_match(found[0])],
                    "timing_ms": {
                        **_timing(start, preflight, perf_counter()),
                        **timer.timing().get("timing_ms", {}),
                    },
                },
            )
        if len(found) > 1:
            return refusal(
                "verify",
                errors.TARGET_AMBIGUOUS,
                "More than one label matches.",
                "Use a more specific label.",
                retry_safe=True,
                effect="unverified",
                ocr_text_returned=True,
                data={"matches": [_public_match(token) for token in found]},
            )
        return refusal(
            "verify",
            errors.TARGET_NOT_FOUND,
            "A readable screen does not show that label.",
            "Do not assume an earlier tap failed or succeeded from this reading alone.",
            retry_safe=True,
            effect="contradicted",
        )

    return _run_read(platform, "verify", mode, body, watch)


def wait_for_text(
    platform: Platform, query: str, timeout: float, *, mode: str = DEFAULT_MODE,
    exact: bool = False, additional: tuple[str, ...] = (), policy: str = "text",
) -> dict[str, Any]:
    labels = (query, *additional)
    grouped = policy in ("any", "all")
    if not (
        (policy == "text" and not additional)
        or (grouped and 2 <= len(labels) <= MAX_WAIT_LABELS)
    ):
        return refusal(
            "wait", errors.USAGE, "Invalid wait policy or label count.",
            f"Use --text with one label or --any/--all with 2 to {MAX_WAIT_LABELS} labels.",
            retry_safe=False,
        )
    rejected = _invalid_query("wait", labels, grouped or exact)
    if rejected is not None:
        return rejected
    if not 0 < timeout <= MAX_WAIT_SECONDS:  # Also refuses NaN.
        return refusal(
            "wait",
            errors.USAGE,
            f"Timeout must be between 0 and {MAX_WAIT_SECONDS} seconds.",
            "Pass a shorter timeout.",
            retry_safe=False,
        )
    watch = ConflictWatch() if mode == "parallel" else None

    def body() -> dict[str, Any]:
        start = platform.monotonic()
        deadline = start + timeout
        anchor = None
        poll = FramePoll(deadline=deadline)
        readings = 0
        preflight = 0.0

        def metrics() -> dict[str, Any]:
            return {
                **poll.timing(preflight),
                "readings": readings,
                "ocr_reused": poll.reused,
                "elapsed_ms": round(1000 * (platform.monotonic() - start)),
            }

        while anchor is None or platform.monotonic() < deadline:
            started = platform.monotonic()
            window, baseline, failed = _preface(
                platform, "wait", needs_input=False, mode=mode, watch=watch, anchor=anchor
            )
            preflight += platform.monotonic() - started
            if failed is not None:
                return failed
            if window is None or baseline is None:
                return refusal("wait", errors.MIRROR_NOT_CONNECTED, "No mirror.", "Connect the phone.", retry_safe=False)
            if platform.monotonic() >= deadline:
                break  # The helper can use the rest of the budget.
            anchor = window
            readings += 1
            try:
                tokens, blocked = _read_screen(platform, window, "wait", watch, baseline, poll=poll)
            except errors.ObservationExpired:
                break
            if blocked is not None:
                return blocked
            if platform.monotonic() > deadline:
                break  # A late reading cannot establish success.
            groups = (
                whole_label_groups(tokens, labels)
                if grouped
                else [visible_matches(tokens, query, exact=exact)]
            )
            if any(len(group) > 1 for group in groups):
                return refusal(
                    "wait",
                    errors.TARGET_AMBIGUOUS,
                    "More than one label matches.",
                    "Use a more specific label.",
                    retry_safe=True,
                    effect="unverified",
                )
            matched = [
                label for label, group in zip(labels, groups, strict=True)
                if group and group[0].confidence >= MIN_CONFIDENCE
            ]
            if matched and (policy == "any" or len(matched) == len(labels)):
                if platform.monotonic() > deadline:
                    break
                data: dict[str, Any] = dict(metrics())
                if grouped:
                    data.update(policy=policy, matched=matched)
                else:
                    data["matches"] = [_public_match(groups[0][0])]
                return make_result(
                    "wait", ok=True,
                    message="The wait condition was met." if grouped else "The label appeared.",
                    effect="verified", ocr_text_returned=not grouped, data=data,
                )
            wake = min(deadline, started + WAIT_POLL_SECONDS)
            while (remaining := wake - platform.monotonic()) > 0:
                if watch is None:
                    platform.sleep(remaining)
                    break
                platform.sleep(min(FOCUS_GUARD_INTERVAL_SECONDS, remaining))
                _note_parallel(platform, watch, platform.sample_focus(), window)
                conflict = _conflict_refusal("wait", watch)
                if conflict is not None:
                    return conflict
        return refusal(
            "wait",
            errors.TARGET_NOT_FOUND,
            "The wait condition was not met before the timeout." if grouped
            else "The label did not appear before the timeout.",
            "Do not repeat an earlier tap just because the wait expired.",
            retry_safe=False,
            effect="unverified",
            data=metrics(),
        )

    return _run_read(platform, "wait", mode, body, watch)


def _expectation_present(
    tokens: list[OcrToken], expected: tuple[str, ...]
) -> dict[str, Any] | None:
    if any(whole_label_groups(tokens, expected)):
        return refusal(
            "tap",
            errors.EXPECTATION_PRESENT,
            "An expected label was already visible before the tap.",
            "Choose an exact label that will first appear after the tap.",
            retry_safe=False,
        )
    return None


def _resolve_action(
    tokens: list[OcrToken], token: OcrToken, window: Window, kind: str
) -> TapTarget | None:
    if kind == "room-start":
        return room_target(tokens, token, window)
    return resolve_target(token, window, kind)


def _recheck_screen(
    platform: Platform,
    window: Window,
    query: str,
    original: TapTarget,
    baseline: FocusSample,
    require: Callable[[list[OcrToken], Window], tuple[int, int] | None] | None,
    watch: ConflictWatch | None,
    expected: tuple[str, ...],
    home_layout: Callable[[list[OcrToken], Window], bool] | None = None,
) -> dict[str, Any] | None:
    tokens, blocked = _read_screen(platform, window, "tap", watch, baseline)
    if blocked is not None:
        return blocked
    present = _expectation_present(tokens, expected)
    if present is not None:
        return present
    if require is None:
        found = whole_labels(tokens, query)
        matches = (
            len(found) == 1
            and found[0].confidence >= MIN_CONFIDENCE
            and (home_layout is None or (not found[0].detail_only and home_layout(tokens, window)))
            and _resolve_action(tokens, found[0], window, original.kind) == original
        )
    else:
        matches = require(tokens, window) == original.point
    if not matches:
        return refusal(
            "tap",
            errors.TARGET_CHANGED,
            "The label, target type, position, or match changed before input.",
            "Look again. The previous point was discarded and was not tapped.",
            retry_safe=False,
        )
    return None


def _observe_guard(
    platform: Platform,
    baseline: FocusSample,
    window: Window,
    command: str,
    samples: list[FocusSample],
    *,
    mode: str,
    watch: ConflictWatch | None = None,
    sample: FocusSample | None = None,
) -> dict[str, Any] | None:
    sample = sample or platform.sample_focus()
    samples.append(sample)
    if mode == "parallel":
        if watch is None:
            return refusal(command, errors.ACTIVITY_UNKNOWN, "Parallel mode has no conflict watch.", "Run quietphone doctor.", retry_safe=False)
        _note_parallel(platform, watch, sample, window)
        return _conflict_refusal(command, watch)
    # Check the target first. A coincident owner or pointer change must never
    # mask a lost Space or an unknown pointer hit in the final delivery report.
    blocked = _resting_pointer(platform, command, window)
    if blocked is not None:
        return blocked
    if platform.idle_seconds() < IDLE_SECONDS:
        return refusal(
            command,
            errors.HUMAN_ACTIVE,
            "The Mac became active during the command.",
            "QuietPhone did not send input.",
            retry_safe=False,
            focus=focus_report(samples, window.pid),
        )
    if not focus_known(sample) or not same_owner(baseline, sample) or mirror_has_focus(sample, window.pid):
        return refusal(
            command,
            errors.FOCUS_CHANGED,
            "Focus changed during the command.",
            "QuietPhone did not send input.",
            retry_safe=False,
            focus=focus_report(samples, window.pid),
        )
    if not same_pointer(baseline, sample):
        return refusal(
            command,
            errors.POINTER_CHANGED,
            "The pointer moved during the command.",
            "QuietPhone did not send input.",
            retry_safe=False,
            focus=focus_report(samples, window.pid),
        )
    return None


def _guard_focus(
    platform: Platform,
    baseline: FocusSample,
    window: Window,
    command: str,
    *,
    mode: str,
    watch: ConflictWatch | None = None,
    captured_ns: int | None = None,
) -> tuple[list[FocusSample], dict[str, Any] | None]:
    samples = [baseline]
    covered = watch.covered_intervals(captured_ns) if mode == "parallel" and watch else 0
    for _ in range(FOCUS_GUARD_SAMPLES - covered):
        failed = _observe_guard(platform, baseline, window, command, samples, mode=mode, watch=watch)
        if failed is not None:
            return samples, failed
        platform.sleep(FOCUS_GUARD_INTERVAL_SECONDS)
    # The last sleep is not proof. Recheck without another wait.
    return samples, _commit_gate(platform, window, baseline, command, mode, watch, samples)


def _can_confirm(platform: Platform, window: Window) -> bool:
    """Called under the device lock. Geometry changes still need explicit approval."""
    target = platform.session_target()
    return target is None or target[:2] == (window.pid, window.window_id)


def confirm_session(platform: Platform, *, window_id: int | None = None) -> dict[str, Any]:
    """Record the current window as this session's target. Does not send input."""

    def body() -> dict[str, Any]:
        window, failed = _require_window(platform, "session")
        if failed is not None or window is None:
            return failed or refusal(
                "session", errors.MIRROR_NOT_CONNECTED, "No mirror.", "Connect the phone.", retry_safe=False
            )
        if window_id is not None and window.window_id != window_id:
            return _changed_window("session")
        if window_id is not None and not _can_confirm(platform, window):
            return refusal(
                "session",
                errors.DEVICE_BUSY,
                "A different window has an active approval.",
                "Keep the existing session until its owner finishes.",
                retry_safe=False,
            )
        platform.accept_target(window)
        return make_result(
            "session",
            ok=True,
            message="Session target recorded. The device model is still unverified.",
            data={
                "window_identity": "unique",
                "device_identity": "session_confirmed",
                "device_model": "unverified",
                "window_id": window.window_id,
            },
        )

    return _locked(platform, "session", body)


def session_status(platform: Platform) -> dict[str, Any]:
    """Report whether the stored approval still matches this window. Does not confirm one."""

    def body() -> dict[str, Any]:
        if not platform.supported:
            return refusal(
                "session",
                errors.UNSUPPORTED_OS,
                "This operating system cannot host iPhone Mirroring.",
                "Run QuietPhone on a Mac.",
                retry_safe=False,
            )
        window, code = select_mirror(platform.list_windows(), process_running=platform.process_running())
        current = window if code is None else None
        reason = platform.session_block_reason(current)
        valid = reason is None
        return make_result(
            "session",
            ok=True,
            message="Session status does not approve a window.",
            data={
                "valid": valid,
                "reason": reason,
                "window_id": current.window_id if current else None,
                "window_identity": _window_identity(current, code),
                "can_confirm": current is not None and (
                    reason != "window_changed" or _can_confirm(platform, current)
                ),
                "device_identity": "session_confirmed" if valid else "unverified",
                "device_model": "unverified",
            },
        )

    return _locked(platform, "session", body)


def clear_session(platform: Platform) -> dict[str, Any]:
    """Drop the stored approval. Does not send input."""

    def body() -> dict[str, Any]:
        platform.clear_target()
        return make_result(
            "session",
            ok=True,
            message="Session target cleared.",
            data={"valid": False, "reason": "cleared", "device_model": "unverified"},
        )

    return _locked(platform, "session", body)


def _commit_gate(
    platform: Platform,
    window: Window,
    baseline: FocusSample,
    command: str,
    mode: str,
    watch: ConflictWatch | None,
    samples: list[FocusSample] | None = None,
) -> dict[str, Any] | None:
    """Recheck the approved target and take the last activity sample before posting."""
    try:
        current, code = select_mirror(platform.list_windows(), process_running=platform.process_running())
        approved = _session_matches(platform, window)
    finally:
        # Release must see a fresh owner even when a window or session lookup fails.
        sample = platform.sample_focus()
    if code is not None or current != window:
        return _changed_window(command)
    if not approved:
        return _approval_expired(command)
    return _observe_guard(
        platform, baseline, window, command, samples if samples is not None else [baseline],
        mode=mode, watch=watch, sample=sample,
    )


def _report_tap(
    platform: Platform,
    query: str,
    window: Window,
    baseline: FocusSample,
    guarded: list[FocusSample],
    resolved: TapTarget,
    mode: str,
    watch: ConflictWatch | None,
) -> dict[str, Any]:
    """Describe a pair that was already posted. Nothing here sends input."""
    veto = _commit_gate(platform, window, baseline, "tap", mode, watch, guarded)
    report = focus_report(guarded, window.pid)
    report["mirror_app_notified_active"] = True
    if veto is not None:
        # The positioned pair was already sent. Never return a pre-press refusal here.
        strict_change = (
            mode == "strict"
            and veto["code"] in (errors.FOCUS_CHANGED, errors.POINTER_CHANGED)
            and focus_known(guarded[-1])
            and not mirror_has_focus(guarded[-1], window.pid)
        )
        return refusal(
            "tap",
            veto["code"] if strict_change else errors.DELIVERY_UNKNOWN,
            "The final check after the tap failed. The tap was not repeated.",
            "Check the phone visually. Do not repeat the tap.",
            retry_safe=False,
            delivery="submitted" if strict_change else "unknown",
            effect="unverified",
            focus=report,
        )
    return make_result(
        "tap",
        ok=True,
        message="Tap submitted. Check for the expected change with verify or wait. Do not replay.",
        delivery="submitted",
        effect="unverified",
        retry_safe=False,
        focus=report,
        data={"label": query, "target": resolved.kind, "x": resolved.point[0], "y": resolved.point[1]},
    )


def _verify_after_tap(
    platform: Platform,
    window: Window,
    baseline: FocusSample,
    guarded: list[FocusSample],
    mode: str,
    watch: ConflictWatch | None,
    receipt: dict[str, Any],
    verification: Verification,
    timeout: float,
    timing: OpenTiming | None,
) -> dict[str, Any]:
    """Read-only phase under the original lock. No return path can resubmit a press."""

    poll = FramePoll()

    def finish(reason: str | None) -> dict[str, Any]:
        receipt["data"]["verification"] = {
            **verification.report(reason), **poll.timing(), "ocr_reused": poll.reused,
        }
        receipt["focus"].update(focus_report(guarded, window.pid))
        if reason is None:
            receipt.update(
                effect="verified",
                message="One tap submitted. The expected change appeared on two consecutive readings.",
            )
        else:
            receipt.update(
                ok=False,
                code=errors.EFFECT_UNVERIFIED,
                effect="unverified",
                message="One tap was submitted. The expected change could not be verified.",
                recovery="Stop. Check the result without repeating the tap.",
            )
        return receipt

    try:
        deadline = platform.monotonic() + timeout
        poll.deadline = deadline
        previous_capture_ns = None
        while platform.monotonic() < deadline:
            blocked = _commit_gate(platform, window, baseline, "tap", mode, watch, guarded)
            if blocked is not None:
                return finish(blocked["code"])
            if not platform.permissions().capture_ready:
                return finish(errors.PERMISSION_REQUIRED)
            captured = platform.monotonic()
            if captured >= deadline:
                break
            verification.readings += 1
            poll.captured_ns = None
            tokens, blocked = _read_screen(platform, window, "tap", watch, baseline, guarded, poll=poll)
            if blocked is not None:
                return finish(blocked["code"])
            blocked = _commit_gate(platform, window, baseline, "tap", mode, watch, guarded)
            if blocked is not None:
                return finish(blocked["code"])
            if platform.monotonic() > deadline:
                break
            failure = verification.observe(tokens)
            if timing is not None and verification.matched and failure is None:
                # Only the first frame of the *successful* adjacent pair counts.
                timing.first_frame_ns = previous_capture_ns
            previous_capture_ns = poll.captured_ns if verification.previous else None
            if verification.previous:
                poll.clear()  # A second positive needs independent OCR.
            if failure or verification.matched:
                return finish(failure)
            # Preserve the backoff on misses. After a positive, count OCR
            # towards the interval but always allow a fresh guarded tick.
            now = platform.monotonic()
            interval_start = captured if verification.previous else now
            wake = min(
                deadline,
                max(interval_start + verification.delay(), now + FOCUS_GUARD_INTERVAL_SECONDS),
            )
            while (remaining := wake - platform.monotonic()) > 0:
                platform.sleep(min(FOCUS_GUARD_INTERVAL_SECONDS, remaining))
                blocked = _observe_guard(
                    platform, baseline, window, "tap", guarded, mode=mode, watch=watch
                )
                if blocked is not None:
                    return finish(blocked["code"])
        return finish("timeout")
    except errors.ObservationExpired:
        return finish("timeout")
    except KeyboardInterrupt:
        return finish("interrupted")
    except Exception:
        # A host exception during observation cannot turn a submitted tap into a refusal.
        return finish(errors.HOST_FAILURE)


def tap_text(
    platform: Platform,
    query: str,
    *,
    require: Callable[[list[OcrToken], Window], tuple[int, int] | None] | None = None,
    mode: str = DEFAULT_MODE,
    target: str = "auto",
    expect: tuple[str, ...] = (),
    expect_any: tuple[str, ...] = (),
    timeout: float | None = None,
    home_layout: Callable[[list[OcrToken], Window], bool] | None = None,
    timing: OpenTiming | None = None,
) -> dict[str, Any]:
    expected = expect or expect_any
    if (
        target not in TARGETS
        or (home_layout is not None and target != "home-icon")
        or (target == "room-start" and not expected)
        or (expect and expect_any)
        or (expected and not distinct_labels((query, *expected)))
        or (
            timeout is not None
            and (not expected or not WAIT_POLL_SECONDS < timeout <= MAX_WAIT_SECONDS)
        )
        or (require is not None and (target != "auto" or expected))
    ):
        return refusal(
            "tap",
            errors.USAGE,
            "Use distinct labels of at least two characters. An expectation allows a timeout over 0.2 and up to 30 seconds.",
            "Run quietphone tap --help.",
            retry_safe=False,
        )
    rejected = _accept_mode(platform, "tap", mode)
    if rejected is not None:
        return rejected
    # Only a pinned, parallel live Home open samples while its first frame is
    # recognized. No cached reads and no credit for elapsed time without ticks.
    overlap = (
        mode == "parallel" and home_layout is not None and timing is not None
        and getattr(platform, "requires_live_session", False)
    )
    watch = ConflictWatch(track_guard=overlap) if mode == "parallel" else None

    def body() -> dict[str, Any]:
        start = perf_counter()
        window, baseline, failed = _preface(
            platform, "tap", needs_input=True, mode=mode, watch=watch
        )
        if failed is not None or window is None or baseline is None:
            return failed or refusal(
                "tap",
                errors.MIRROR_NOT_CONNECTED,
                "No mirror.",
                "Connect the phone.",
                retry_safe=False,
            )
        preflight = perf_counter()
        first = FramePoll(measure_only=True) if overlap else None
        tokens, blocked = _read_screen(platform, window, "tap", watch, baseline, poll=first)
        if blocked is not None:
            return blocked
        present = _expectation_present(tokens, expected)
        if present is not None:
            return present
        if require is None:
            found = whole_labels(tokens, query)
            if not found or (len(found) == 1 and not found[0].confidence >= MIN_CONFIDENCE):
                return refusal(
                    "tap",
                    errors.TARGET_NOT_FOUND,
                    "No confident label is exactly that text.",
                    "Run quietphone find, then pass the whole label. Coordinates are not accepted.",
                    retry_safe=True,
                )
            if len(found) > 1:
                return refusal(
                    "tap",
                    errors.TARGET_AMBIGUOUS,
                    "More than one label matches. QuietPhone did not choose one.",
                    "Go to a screen where the label appears once.",
                    retry_safe=True,
                    ocr_text_returned=True,
                    data={"matches": [_public_match(token) for token in found]},
                )
            if home_layout is not None and (found[0].detail_only or not home_layout(tokens, window)):
                return refusal(
                    "tap", errors.TARGET_CHANGED, "Home layout unverified.",
                    "Check the approved Home Screen.", retry_safe=False,
                )
            if safe_local_point(found[0], window) is None:
                return refusal(
                    "tap",
                    errors.TARGET_NOT_FOUND,
                    "The label is outside the safe window region.",
                    "Move the control into the visible area. Only verified Messages results support scrolling.",
                    retry_safe=True,
                )
            resolved = _resolve_action(tokens, found[0], window, target)
            if resolved is None:
                return refusal(
                    "tap",
                    errors.TARGET_UNVERIFIED,
                    "The requested target could not be confirmed from the label and its surroundings.",
                    "Inspect the exact label with find. Do not try a different target type as a fallback.",
                    retry_safe=False,
                )
        else:
            point = require(tokens, window)
            if point is None:
                return refusal(
                    "tap",
                    errors.TARGET_CHANGED,
                    "This reading is not the untouched synthetic fixture.",
                    "Open the prepared page. A same-named button on another screen was not tapped.",
                    retry_safe=False,
                )
            resolved = TapTarget("label", point, point)
        point = resolved.point
        drifted = _commit_gate(platform, window, baseline, "tap", mode, watch)
        if drifted is not None:
            return drifted
        if require is not None:
            # The synthetic hardware protocol requires a third fixture reading.
            restale = _recheck_screen(
                platform, window, query, resolved, baseline, require, watch, expected
            )
            if restale is not None:
                return restale
        guarded, guard_failure = _guard_focus(
            platform, baseline, window, "tap", mode=mode, watch=watch,
            captured_ns=first.captured_ns if first is not None else None,
        )
        if guard_failure is not None:
            return guard_failure
        # Take the last reading after the guard interval, immediately before the commit gate.
        restale = _recheck_screen(
            platform, window, query, resolved, baseline, require, watch, expected, home_layout
        )
        if restale is not None:
            return restale
        posture = _commit_gate(platform, window, baseline, "tap", mode, watch)
        if posture is not None:
            return posture

        def probe() -> None:
            # The poster preserves this refusal up to mouse-down. Once a press has
            # started, it finishes the pair and converts every veto to unknown delivery.
            veto = _commit_gate(platform, window, baseline, "tap", mode, watch)
            if veto is not None:
                raise errors.NotDeliveredError(veto["code"], veto["message"])

        resolved_at = perf_counter()
        try:
            up_ns = platform.submit_tap(window, point[0], point[1], probe)
        except (errors.DeliveryUnknownError, KeyboardInterrupt):
            return refusal(
                "tap",
                errors.DELIVERY_UNKNOWN,
                "Input delivery is unknown. It was not repeated.",
                "Read the screen with quietphone verify before any other action.",
                retry_safe=False,
                delivery="unknown",
                effect="unverified",
            )
        except errors.NotDeliveredError as exc:
            return refusal(
                "tap",
                exc.code,
                str(exc),
                "No substitute input path was used.",
                retry_safe=False,
            )
        except Exception as exc:
            return _host_failure("tap", exc, posted=True)
        try:
            receipt = _report_tap(platform, query, window, baseline, guarded, resolved, mode, watch)
        except Exception as exc:
            return _host_failure("tap", exc, posted=True)

        if not receipt["ok"]:
            return receipt
        try:
            delivered = perf_counter()
            if expected:
                verification = Verification(expected, bool(expect_any))
                if home_layout is not None and query in ("Clock", "시계"):
                    from quietphone.clock_tabs import CLOCK_TABS, ClockVerification

                    if expect_any == CLOCK_TABS[query]:
                        verification = ClockVerification(expected, window)
                receipt = _verify_after_tap(
                    platform,
                    window,
                    baseline,
                    guarded,
                    mode,
                    watch,
                    receipt,
                    verification,
                    timeout if timeout is not None else 5.0,
                    timing,
                )
                if timing is not None and receipt["ok"] and receipt["effect"] == "verified":
                    timing.tap_up_ns = up_ns
            receipt["data"]["timing_ms"] = _timing(start, preflight, resolved_at, delivered)
            return receipt
        except Exception:
            return refusal(
                "tap",
                errors.EFFECT_UNVERIFIED,
                "One tap was submitted. Reporting its effect failed.",
                "Do not repeat the tap.",
                delivery="submitted",
                effect="unverified",
                retry_safe=False,
                focus=receipt["focus"],
            )

    return _run_action(platform, "tap", body, watch)


def read_screen_tokens(platform: Platform, *, mode: str = DEFAULT_MODE) -> tuple[list[OcrToken] | None, dict[str, Any] | None]:
    """One locked reading for in-process checks. Does not submit input."""
    rejected = _accept_mode(platform, "verify", mode)
    if rejected is not None:
        return None, rejected

    found: list[OcrToken] = []
    watch = ConflictWatch() if mode == "parallel" else None

    def body() -> dict[str, Any]:
        window, baseline, failed = _preface(platform, "verify", needs_input=False, mode=mode, watch=watch)
        if failed is not None or window is None or baseline is None:
            return failed or refusal("verify", errors.MIRROR_NOT_CONNECTED, "No mirror.", "Connect the phone.", retry_safe=False)
        tokens, blocked = _read_screen(platform, window, "verify", watch, baseline)
        if blocked is not None:
            return blocked
        found.extend(tokens)
        return make_result("verify", ok=True, message="One screen reading.", effect="not_checked")

    result = _run_action(platform, "verify", body, watch)
    if not result["ok"]:
        return None, result
    return found, None


def focus_test(platform: Platform, samples: int) -> dict[str, Any]:
    if samples < 2 or samples > 200:
        return refusal(
            "focus-test",
            errors.USAGE,
            "Sample count must be from 2 through 200.",
            "Pass a smaller sample count.",
            retry_safe=False,
        )
    if not platform.supported:
        return refusal(
            "focus-test",
            errors.UNSUPPORTED_OS,
            "Focus sampling is only available on macOS.",
            "Run QuietPhone on a Mac.",
            retry_safe=False,
        )
    window, _code = select_mirror(platform.list_windows(), process_running=platform.process_running())
    mirror_pid = window.pid if window is not None else None
    taken = [platform.sample_focus() for _ in range(samples)]
    return make_result(
        "focus-test",
        ok=True,
        message="Focus samples only. No input was sent. Sampling cannot prove the gaps between samples.",
        focus=focus_report(taken, mirror_pid),
        data={
            "window_identity": "unique" if window is not None else "missing",
            "device_identity": "session_confirmed" if window is not None and _session_matches(platform, window) else "unverified",
            "device_model": "unverified",
            "identity_verified": bool(window is not None and _session_matches(platform, window)),
        },
    )


def status(platform: Platform, *, show_title: bool) -> dict[str, Any]:
    windows = platform.list_windows() if platform.supported else []
    running = platform.process_running() if platform.supported else False
    window, code = select_mirror(windows, process_running=running)
    data: dict[str, Any] = {
        "supported_os": platform.supported,
        "mirror_running": running,
        "window_count": len([item for item in windows if item.bundle_id == "com.apple.ScreenContinuity"]),
        "window_id": window.window_id if window else None,
        "window_identity": _window_identity(window, code),
        "device_identity": "session_confirmed" if window is not None and _session_matches(platform, window) else "unverified",
        "device_model": "unverified",
        "identity_verified": bool(window is not None and code is None and _session_matches(platform, window)),
        "title_class": title_class(window.title) if window else "missing",
        "selection_code": code,
    }
    if show_title and window is not None:
        data["title"] = window.title
    message = "Status does not include screen text."
    if code == errors.WINDOW_AMBIGUOUS:
        return refusal("status", code, "More than one mirror window is visible.", "Close the extra window.", retry_safe=True, data=data)
    return make_result("status", ok=True, message=message, data=data)


def check_status(platform: Platform, *, mode: str = DEFAULT_MODE) -> dict[str, Any]:
    """Dry-run the actual tap preface. Never approve, capture, OCR, or post."""
    watch = ConflictWatch() if mode == "parallel" else None

    def body() -> dict[str, Any]:
        failed = _accept_mode(platform, "status", mode)
        checked = None
        if failed is None:
            checked, _, failed = _preface(
                platform, "status", needs_input=True, mode=mode, watch=watch
            )
        checks = platform.input_checks()
        windows = platform.list_windows() if platform.supported else []
        window, code = select_mirror(windows, process_running=platform.process_running())
        reason = platform.session_block_reason(window)
        approved = window is not None and reason is None and _session_matches(platform, window)
        ready = required_input_met(checks)
        if failed is None and (window != checked or not approved or not ready):
            failed = _changed_window("status")
        result = failed or make_result(
            "status",
            ok=True,
            message="The tap preflight passed. The screen and target label have not been read.",
        )
        result["data"] = {
            "mode": mode,
            "window_id": window.window_id if window else None,
            "window_identity": _window_identity(window, code),
            "device_identity": "session_confirmed" if approved else "unverified",
            "device_model": "unverified",
            "window_check": result["data"].get(
                "window_check", "confirmed" if checked else "not_checked"
            ),
            "session_reason": reason,
            "input_ready": ready,
            "tap_ready": failed is None,
        }
        return result

    return _run_action(platform, "status", body, watch)


def inspect(platform: Platform) -> dict[str, Any]:
    report = status(platform, show_title=False)
    window, _code = select_mirror(
        platform.list_windows() if platform.supported else [],
        process_running=platform.process_running() if platform.supported else False,
    )
    geometry = None
    if window is not None:
        geometry = {
            "x": window.x,
            "y": window.y,
            "width": window.width,
            "height": window.height,
        }
    data = dict(report["data"])
    data["geometry"] = geometry
    data["permissions"] = _permission_data(platform)
    report["data"] = data
    report["command"] = "inspect"
    return report


def _window_identity(window: Window | None, code: str | None) -> str:
    if code == errors.WINDOW_AMBIGUOUS:
        return "ambiguous"
    if window is None or code is not None:
        return "missing"
    return "unique"


def _permission_data(platform: Platform) -> dict[str, bool]:
    permissions = platform.permissions()
    return {
        "accessibility": bool(permissions.accessibility),
        "screen_capture": bool(permissions.screen_capture),
        "post_event": bool(permissions.post_event),
    }


def permissions(platform: Platform) -> dict[str, Any]:
    data = _permission_data(platform)
    missing = [name for name, ready in data.items() if not ready]
    if missing:
        return refusal(
            "permissions",
            errors.PERMISSION_REQUIRED,
            "One or more permissions are not granted.",
            "Grant them in System Settings. QuietPhone will not open that pane or edit the permission database.",
            retry_safe=False,
            data=data,
        )
    return make_result("permissions", ok=True, message="Required permissions are granted.", data=data)


def capabilities() -> dict[str, Any]:
    from quietphone.config import LIVE_ENGINES
    from quietphone.models_cli import AGY_MODELS

    return make_result(
        "capabilities",
        ok=True,
        message=f"v{__version__} keeps other Mac apps usable by default. Use --mode strict to require an idle Mac.",
        data={
            "supported": [
                "doctor",
                "status",
                "inspect",
                "permissions",
                "capabilities",
                "find",
                "verify",
                "wait",
                "observe",
                "voice",
                "live",
                "engines",
                "session",
                "tap",
                "search",
                "text",
                "chat",
                "focus-test",
                "benchmark",
                "skill",
            ],
            "unsupported": [
                "type",
                "scroll",
                "swipe",
                "drag",
                "key",
                "screenshot",
                "launch",
                "unlock",
                "clipboard",
            ],
            "foreground_fallback": False,
            "benchmark": {
                "read_only": True,
                "synthetic": True,
                "fixture_requires_session": True,
                "home_requires_session": True,
                "max_samples": MAX_BENCHMARK_SAMPLES,
            },
            "ocr": {
                "local": True,
                "isolated": True,
                "frame_timeout_seconds": VISION_TIMEOUT_SECONDS,
            },
            "live": {
                "preview_default": True,
                "engines": list(LIVE_ENGINES),
                "agy_models": list(AGY_MODELS),
                "model_discovery": "engines --check",
                "effort_per_model": True,
                "max_requests": OBSERVE_MAX_REQUESTS,
                "idle_seconds": OBSERVE_IDLE_SECONDS,
                "requires_approved_window_to_execute": True,
                "home_after_verified_open_only": True,
            },
            "voice": {
                "preview_default": True,
                "stream": {
                    "input": "utf8_lines",
                    "output": "jsonl",
                    "preview_only": True,
                    "max_bytes": MAX_PHRASE_BYTES,
                    "max_requests": OBSERVE_MAX_REQUESTS,
                    "idle_seconds": OBSERVE_IDLE_SECONDS,
                },
                "languages": ["ko", "en"],
                "open_requires_pin": True,
                "open_labels": ["Settings", "Clock", "설정", "시계"],
                "requires_session_to_execute": True,
            },
            "observe": {
                "read_only": True,
                "protocol": "jsonl",
                "home_requests": ["find"],
                "requests": ["find", "verify", "wait", "any", "all"],
                "max_labels": MAX_WAIT_LABELS,
                "max_bytes": OBSERVE_MAX_BYTES,
                "max_requests": OBSERVE_MAX_REQUESTS,
                "idle_seconds": OBSERVE_IDLE_SECONDS,
                "exact": True,
            },
            "search": {
                "scope": "Messages search and named Spotlight apps",
                "max_utf16_units": 16,
                "max_pages": 50,
                "replays": 0,
                "auto_submit": False,
                "snippets": "opt-in",
                "result_direction": "unverified",
            },
            "text": {
                "input": "unicode",
                "keyboard": "system",
                "switches_layout": False,
                "transliterates": False,
                "clipboard": False,
                "check_requires_device": False,
                "draft_requires": ["title", "placeholder", "focused_empty_field"],
                "max_utf16_units": 64,
                "auto_submit": False,
                "replays": 0,
            },
            "chat": {
                "draft_only": "--draft-stdin",
                "draft_max_utf16_units": 64,
                "scope": "Korean KakaoTalk private chats",
                "experimental": True,
                "recipient_limit": 1,
                "send_requires": "--send-stdin",
                "max_utf16_units": 16,
                "replays": 0,
                "receipt": "new outgoing bubble only",
            },
            "room_start": {
                "experimental": True,
                "requires": [
                    "one selected room",
                    "room mode",
                    "measured play button",
                    "expectation",
                ],
            },
            "effect_of_tap": "unverified by default. --expect checks new exact labels on two consecutive readings",
            "tap_expect": {
                "policies": ["all", "any"],
                "consecutive_readings": 2,
                "max_seconds": MAX_WAIT_SECONDS,
                "replays": 0,
            },
            "wait": {
                "policies": ["text", "any", "all"],
                "max_labels": MAX_WAIT_LABELS,
                "max_seconds": MAX_WAIT_SECONDS,
                "grouped_exact": True,
                "same_frame": True,
            },
            "exact_observation": ["find", "verify", "wait"],
            "preflight": "status --check",
            "modes": {"default": DEFAULT_MODE, "parallel": "default", "strict": "opt-in"},
            "parallel_activity": "Other Mac activity is reported in focus.human_activity_observed and does not block.",
            "tap_target": "one exact label, measured Home icon, or explicitly requested room start",
            "tap_targets": list(TARGETS),
            "parallel_blocks": [
                "mirror foreground or keyboard focus",
                "pointer on the mirror window",
                "unknown pointer window or focus",
                "mirror off the current Space or visibility unknown",
                "moved, resized, expired, or unverified target",
            ],
        },
    )


def unsupported(command: str) -> dict[str, Any]:
    return refusal(
        command,
        errors.UNSUPPORTED_ACTION,
        f"{command} is not supported. There is no foreground fallback.",
        "Use find, verify, wait, or tap --text. Do not send a global click instead.",
        retry_safe=False,
    )
