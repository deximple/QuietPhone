"""Command orchestration. Input is refused unless every check passes."""

from collections.abc import Callable
from typing import Any, Protocol

from quietphone import errors
from quietphone.config import (
    FOCUS_GUARD_INTERVAL_SECONDS,
    FOCUS_GUARD_SAMPLES,
    IDLE_SECONDS,
    MAX_WAIT_SECONDS,
    WAIT_POLL_SECONDS,
)
from quietphone.discovery import select_mirror, title_class
from quietphone.focus import (
    focus_known,
    focus_report,
    mirror_has_focus,
    same_owner,
    same_pointer,
)
from quietphone.hostfacts import input_failed_without_mirror, required_input_met
from quietphone.matching import candidates, safe_local_point, screen_blocks_input
from quietphone.models import FocusSample, OcrToken, Window
from quietphone.results import make_result, refusal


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

    def submit_tap(self, window: Window, local_x: int, local_y: int, probe: object = None) -> None: ...

    def try_lock(self) -> bool: ...

    def release_lock(self) -> None: ...

    def monotonic(self) -> float: ...

    def sleep(self, seconds: float) -> None: ...

    def host_facts(self) -> dict[str, Any]: ...


def _retryable(code: str) -> bool:
    return code in errors.RETRYABLE


def _locked(platform: Platform, command: str, body: Callable[[], dict[str, Any]]) -> dict[str, Any]:
    if not platform.try_lock():
        return refusal(
            command,
            errors.DEVICE_BUSY,
            "Another QuietPhone process owns the mirror.",
            "Wait for that process to finish. Do not start a second action.",
            retry_safe=False,
        )
    try:
        return body()
    finally:
        platform.release_lock()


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


def _preface(platform: Platform, command: str, *, needs_input: bool) -> tuple[Window | None, FocusSample | None, dict[str, Any] | None]:
    if not platform.supported:
        return None, None, refusal(
            command,
            errors.UNSUPPORTED_OS,
            "This operating system cannot host iPhone Mirroring.",
            "Run QuietPhone on a Mac.",
            retry_safe=False,
        )
    permissions = platform.permissions()
    input_checks = platform.input_checks() if needs_input else {}
    if needs_input and input_failed_without_mirror(input_checks):
        return None, None, refusal(
            command,
            errors.PERMISSION_REQUIRED,
            "Input dependencies are missing. Doctor would report input_ready false.",
            "Grant Screen Recording and Accessibility to the stable interpreter. QuietPhone will not change them.",
            retry_safe=False,
        )
    if not needs_input and not permissions.capture_ready:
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
    if needs_input and not required_input_met(platform.input_checks()):
        return None, None, refusal(
            command,
            errors.PERMISSION_REQUIRED,
            "Input dependencies are missing. Doctor would report input_ready false.",
            "Grant Screen Recording and Accessibility to the stable interpreter. QuietPhone will not change them.",
            retry_safe=False,
        )
    if platform.idle_seconds() < IDLE_SECONDS:
        return None, None, refusal(
            command,
            errors.HUMAN_ACTIVE,
            "The Mac was used recently. QuietPhone yielded.",
            "Pause pointer and keyboard use, then look at the phone again.",
            retry_safe=False,
        )
    sample = platform.sample_focus()
    if not focus_known(sample) or mirror_has_focus(sample, window.pid):
        return None, None, refusal(
            command,
            errors.FOCUS_CHANGED,
            "Focus is unknown or the mirror is already the foreground app.",
            "Focus a different Mac app. QuietPhone will not activate the mirror.",
            retry_safe=False,
            focus=focus_report([sample], window.pid),
        )
    confirmation = platform.confirm_window(window)
    if needs_input and confirmation != "confirmed":
        return None, None, refusal(
            command,
            errors.DEVICE_IDENTITY_UNVERIFIED,
            "The mirror window is not confirmed, so input is refused.",
            "agent-desktop must identify this window. A missing tool is not confirmation.",
            retry_safe=False,
            focus=focus_report([sample], window.pid),
        )
    if needs_input and not _session_matches(platform, window):
        return None, None, refusal(
            command,
            errors.DEVICE_IDENTITY_UNVERIFIED,
            "This session has no explicit target window.",
            "Read status, then run quietphone session confirm. The window title is not a device model.",
            retry_safe=False,
            focus=focus_report([sample], window.pid),
        )
    if not needs_input and confirmation not in {"confirmed", "unavailable"}:
        return None, None, refusal(
            command,
            errors.DEVICE_IDENTITY_UNVERIFIED,
            "The accessibility snapshot does not match the mirror window.",
            "Run quietphone status. Do not continue against a different window.",
            retry_safe=False,
            focus=focus_report([sample], window.pid),
        )
    return window, sample, None


def _target_key(window: Window) -> tuple[int, int, float, float, float, float]:
    return (window.pid, window.window_id, window.x, window.y, window.width, window.height)


def _session_matches(platform: Platform, window: Window) -> bool:
    return platform.session_target() == _target_key(window)


def _same_window(before: Window, after: Window) -> bool:
    return (
        before.pid == after.pid
        and before.window_id == after.window_id
        and before.x == after.x
        and before.y == after.y
        and before.width == after.width
        and before.height == after.height
        and before.title == after.title
    )


def _reread(platform: Platform, window: Window, command: str, baseline: FocusSample) -> dict[str, Any] | None:
    current, code = select_mirror(platform.list_windows(), process_running=platform.process_running())
    if current is None or code is not None or not _same_window(window, current):
        return refusal(
            command,
            errors.TARGET_CHANGED,
            "The mirror changed before the action.",
            "Look again. The previous coordinates were discarded.",
            retry_safe=False,
        )
    if platform.idle_seconds() < IDLE_SECONDS:
        return refusal(
            command,
            errors.HUMAN_ACTIVE,
            "The Mac became active before the action.",
            "QuietPhone did not send input.",
            retry_safe=False,
        )
    sample = platform.sample_focus()
    if not same_owner(baseline, sample) or mirror_has_focus(sample, window.pid):
        return refusal(
            command,
            errors.FOCUS_CHANGED,
            "Focus changed before the action.",
            "QuietPhone did not send input.",
            retry_safe=False,
            focus=focus_report([baseline, sample], window.pid),
        )
    if not same_pointer(baseline, sample):
        return refusal(
            command,
            errors.POINTER_CHANGED,
            "The pointer moved before the action.",
            "QuietPhone did not send input.",
            retry_safe=False,
            focus=focus_report([baseline, sample], window.pid),
        )
    return None


def _classify(command: str, tokens: list[OcrToken]) -> dict[str, Any] | None:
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
        "x": int(round(token.x)),
        "y": int(round(token.y)),
        "confidence": token.confidence,
    }


def find_text(platform: Platform, query: str) -> dict[str, Any]:
    def body() -> dict[str, Any]:
        window, _baseline, failed = _preface(platform, "find", needs_input=False)
        if failed is not None or window is None:
            return failed or refusal(
                "find", errors.MIRROR_NOT_CONNECTED, "No mirror.", "Connect the phone.", retry_safe=False
            )
        tokens = platform.recognize(window)
        blocked = _classify("find", tokens)
        if blocked is not None:
            return blocked
        found = candidates(tokens, query)
        return make_result(
            "find",
            ok=True,
            message="Matching labels only. Other screen text was not returned.",
            effect="not_checked",
            ocr_text_returned=bool(found),
            data={"ambiguous": len(found) > 1, "matches": [_public_match(token) for token in found]},
        )

    return _locked(platform, "find", body)


def verify_text(platform: Platform, query: str) -> dict[str, Any]:
    def body() -> dict[str, Any]:
        window, _baseline, failed = _preface(platform, "verify", needs_input=False)
        if failed is not None or window is None:
            return failed or refusal("verify", errors.MIRROR_NOT_CONNECTED, "No mirror.", "Connect the phone.", retry_safe=False)
        tokens = platform.recognize(window)
        blocked = _classify("verify", tokens)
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
        found = candidates(tokens, query)
        if len(found) == 1:
            return make_result(
                "verify",
                ok=True,
                message="The label is visible.",
                effect="verified",
                ocr_text_returned=True,
                data={"matches": [_public_match(found[0])]},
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

    return _locked(platform, "verify", body)


def wait_for_text(platform: Platform, query: str, timeout: float) -> dict[str, Any]:
    if timeout <= 0 or timeout > MAX_WAIT_SECONDS:
        return refusal(
            "wait",
            errors.USAGE,
            f"Timeout must be between 0 and {MAX_WAIT_SECONDS} seconds.",
            "Pass a shorter timeout.",
            retry_safe=False,
        )

    def body() -> dict[str, Any]:
        deadline = platform.monotonic() + timeout
        while True:
            window, _baseline, failed = _preface(platform, "wait", needs_input=False)
            if failed is not None:
                return failed
            if window is None:
                return refusal("wait", errors.MIRROR_NOT_CONNECTED, "No mirror.", "Connect the phone.", retry_safe=False)
            tokens = platform.recognize(window)
            blocked = _classify("wait", tokens)
            if blocked is not None:
                return blocked
            found = candidates(tokens, query)
            if len(found) == 1:
                return make_result(
                    "wait",
                    ok=True,
                    message="The label appeared.",
                    effect="verified",
                    ocr_text_returned=True,
                    data={"matches": [_public_match(found[0])]},
                )
            if len(found) > 1:
                return refusal(
                    "wait",
                    errors.TARGET_AMBIGUOUS,
                    "More than one label matches.",
                    "Use a more specific label.",
                    retry_safe=True,
                    effect="unverified",
                )
            if platform.monotonic() >= deadline:
                return refusal(
                    "wait",
                    errors.TARGET_NOT_FOUND,
                    "The label did not appear before the timeout.",
                    "Do not repeat an earlier tap just because the wait expired.",
                    retry_safe=False,
                    effect="unverified",
                )
            platform.sleep(WAIT_POLL_SECONDS)

    return _locked(platform, "wait", body)


def _recheck_screen(
    platform: Platform,
    window: Window,
    query: str,
    point: tuple[int, int],
    require: Callable[[list[OcrToken], Window], tuple[int, int] | None] | None = None,
) -> dict[str, Any] | None:
    tokens = platform.recognize(window)
    if require is None:
        if screen_blocks_input(tokens) is not None or len(candidates(tokens, query)) != 1:
            fresh = None
        else:
            fresh = safe_local_point(candidates(tokens, query)[0], window)
    else:
        blocked = _classify("tap", tokens)
        if blocked is not None:
            return blocked
        fresh = require(tokens, window)
    if fresh is None or fresh != point:
        return refusal(
            "tap",
            errors.TARGET_CHANGED,
            "The label, screen, or match changed immediately before input.",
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
) -> dict[str, Any] | None:
    if platform.idle_seconds() < IDLE_SECONDS:
        return refusal(
            command,
            errors.HUMAN_ACTIVE,
            "The Mac became active immediately before input.",
            "QuietPhone did not send input.",
            retry_safe=False,
            focus=focus_report(samples, window.pid),
        )
    sample = platform.sample_focus()
    samples.append(sample)
    if not same_owner(baseline, sample) or mirror_has_focus(sample, window.pid):
        return refusal(
            command,
            errors.FOCUS_CHANGED,
            "Focus changed immediately before input.",
            "QuietPhone did not send input.",
            retry_safe=False,
            focus=focus_report(samples, window.pid),
        )
    if not same_pointer(baseline, sample):
        return refusal(
            command,
            errors.POINTER_CHANGED,
            "The pointer moved immediately before input.",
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
) -> tuple[list[FocusSample], dict[str, Any] | None]:
    samples = [baseline]
    for _ in range(FOCUS_GUARD_SAMPLES):
        failed = _observe_guard(platform, baseline, window, command, samples)
        if failed is not None:
            return samples, failed
        platform.sleep(FOCUS_GUARD_INTERVAL_SECONDS)
    # The last sleep is not proof. Recheck with no further wait, before mouse-down.
    failed = _observe_guard(platform, baseline, window, command, samples)
    if failed is not None:
        return samples, failed
    current, code = select_mirror(platform.list_windows(), process_running=platform.process_running())
    if current is None or code is not None or not _same_window(window, current):
        return samples, refusal(
            command,
            errors.TARGET_CHANGED,
            "The mirror changed immediately before input.",
            "QuietPhone did not send input.",
            retry_safe=False,
            focus=focus_report(samples, window.pid),
        )
    if not _session_matches(platform, window):
        return samples, refusal(
            command,
            errors.DEVICE_IDENTITY_UNVERIFIED,
            "The approved target changed immediately before input.",
            "Run quietphone session status. The previous approval was not used.",
            retry_safe=False,
            focus=focus_report(samples, window.pid),
        )
    return samples, None


def confirm_session(platform: Platform) -> dict[str, Any]:
    """Record the current window as this session's target. Does not send input."""

    def body() -> dict[str, Any]:
        window, failed = _require_window(platform, "session")
        if failed is not None or window is None:
            return failed or refusal(
                "session", errors.MIRROR_NOT_CONNECTED, "No mirror.", "Connect the phone.", retry_safe=False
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


def tap_text(
    platform: Platform,
    query: str,
    *,
    require: Callable[[list[OcrToken], Window], tuple[int, int] | None] | None = None,
) -> dict[str, Any]:
    def body() -> dict[str, Any]:
        window, baseline, failed = _preface(platform, "tap", needs_input=True)
        if failed is not None or window is None or baseline is None:
            return failed or refusal("tap", errors.MIRROR_NOT_CONNECTED, "No mirror.", "Connect the phone.", retry_safe=False)
        tokens = platform.recognize(window)
        blocked = _classify("tap", tokens)
        if blocked is not None:
            return blocked
        if require is None:
            found = candidates(tokens, query)
            if not found:
                return refusal(
                    "tap",
                    errors.TARGET_NOT_FOUND,
                    "No unique confident label matches.",
                    "Run quietphone find with a more specific label. Coordinates are not accepted.",
                    retry_safe=True,
                )
            if len(found) > 1:
                return refusal(
                    "tap",
                    errors.TARGET_AMBIGUOUS,
                    "More than one label matches. QuietPhone did not choose one.",
                    "Pass a label that appears once.",
                    retry_safe=True,
                    ocr_text_returned=True,
                    data={"matches": [_public_match(token) for token in found]},
                )
            point = safe_local_point(found[0], window)
            if point is None:
                return refusal(
                    "tap",
                    errors.TARGET_NOT_FOUND,
                    "The label is outside the safe window region.",
                    "Scrolling is not supported. Move to the control on the phone yourself.",
                    retry_safe=True,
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
        drifted = _reread(platform, window, "tap", baseline)
        if drifted is not None:
            return drifted
        restale = _recheck_screen(platform, window, query, point, require)
        if restale is not None:
            return restale
        guarded, guard_failure = _guard_focus(platform, baseline, window, "tap")
        if guard_failure is not None:
            return guard_failure
        if require is not None:
            final_tokens = platform.recognize(window)
            final_block = _classify("tap", final_tokens)
            if final_block is not None:
                return final_block
            if require(final_tokens, window) != point:
                return refusal(
                    "tap",
                    errors.TARGET_CHANGED,
                    "The fixture changed immediately before input.",
                    "Nothing was tapped. Look again before any other action.",
                    retry_safe=False,
                )

        def probe() -> None:
            sample = platform.sample_focus()
            if (
                platform.idle_seconds() < IDLE_SECONDS
                or not same_owner(baseline, sample)
                or not same_pointer(baseline, sample)
                or mirror_has_focus(sample, window.pid)
            ):
                raise errors.DeliveryUnknownError("activity during delivery")

        try:
            platform.submit_tap(window, point[0], point[1], probe)
        except errors.DeliveryUnknownError:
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
        after = platform.sample_focus()
        report = focus_report([*guarded, after], window.pid)
        if not same_owner(baseline, after) or mirror_has_focus(after, window.pid):
            return refusal(
                "tap",
                errors.FOCUS_CHANGED,
                "Focus changed around the submitted tap. It was not repeated.",
                "Check the phone visually. Do not tap again unless the screen shows no change.",
                retry_safe=False,
                delivery="submitted",
                effect="unverified",
                focus=report,
            )
        if not same_pointer(baseline, after):
            return refusal(
                "tap",
                errors.POINTER_CHANGED,
                "The pointer changed around the submitted tap. It was not repeated.",
                "Check the phone visually before trying again.",
                retry_safe=False,
                delivery="submitted",
                effect="unverified",
                focus=report,
            )
        return make_result(
            "tap",
            ok=True,
            message="Tap was submitted to the mirror window. The phone-side effect was not verified.",
            delivery="submitted",
            effect="unverified",
            retry_safe=False,
            focus=report,
            data={"label": query, "x": point[0], "y": point[1]},
        )

    return _locked(platform, "tap", body)


def read_screen_tokens(platform: Platform) -> tuple[list[OcrToken] | None, dict[str, Any] | None]:
    """One locked reading for in-process checks. Does not submit input."""

    found: list[OcrToken] = []

    def body() -> dict[str, Any]:
        window, _baseline, failed = _preface(platform, "verify", needs_input=False)
        if failed is not None or window is None:
            return failed or refusal("verify", errors.MIRROR_NOT_CONNECTED, "No mirror.", "Connect the phone.", retry_safe=False)
        tokens = platform.recognize(window)
        blocked = _classify("verify", tokens)
        if blocked is not None:
            return blocked
        found.extend(tokens)
        return make_result("verify", ok=True, message="One screen reading.", effect="not_checked")

    result = _locked(platform, "verify", body)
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
    return make_result(
        "capabilities",
        ok=True,
        message="v0.1.0 supports observation and one background tap. Other gestures are refused.",
        data={
            "supported": ["doctor", "status", "inspect", "permissions", "capabilities", "find", "verify", "wait", "session", "tap", "focus-test", "skill"],
            "unsupported": ["type", "scroll", "swipe", "drag", "key", "screenshot", "launch", "unlock", "clipboard"],
            "foreground_fallback": False,
            "effect_of_tap": "unverified until a later verify or wait",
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
