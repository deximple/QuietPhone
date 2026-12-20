"""Guard both sides of an approved read. Return only timings and requested icon checks."""

import math
from collections import Counter
from functools import partial
from time import perf_counter
from typing import Any

from quietphone import errors
from quietphone.backends.frame_poll import FramePoll
from quietphone.backends.home_poll import HomePoll
from quietphone.backends.macos import MacPlatform
from quietphone.config import MAX_WAIT_LABELS, MIN_CONFIDENCE
from quietphone.conflict import ConflictWatch
from quietphone.matching import (
    distinct_labels,
    fixture_settings_point,
    normalized_label,
    whole_label_groups,
)
from quietphone.models import FocusSample, OcrToken, Window
from quietphone.results import make_result, refusal
from quietphone.session import _commit_gate, _preface, _read_screen, _run_read


class HomeGrid:
    """For one bounded read-only stream. Layout evidence never grants input."""

    def __init__(self, *, fresh: bool = False) -> None:
        self._layout = _Layout()
        self.poll = HomePoll(fresh=fresh, layout_check=self._layout.check)

    def check(self, words: list[OcrToken], window: Window) -> bool:
        return self._layout.check(words, window)


class _Layout:
    """Share only the approved layout comparison with the frame reader."""

    def __init__(self) -> None:
        self._anchors: dict[str, tuple[int, int]] | None = None

    def check(self, words: list[OcrToken], window: Window) -> bool:
        from quietphone.targets import resolve_target

        names = Counter(normalized_label(t.text) for t in words)
        found = {}
        for t in words:
            name = normalized_label(t.text)
            if not name or t.confidence < MIN_CONFIDENCE or t.detail_only or names[name] != 1:
                continue
            target = resolve_target(t, window, "home-icon")
            if target:
                found[name] = target.point
        if self._anchors is None:
            self._anchors = found
        same = {
            point
            for key, point in found.items()
            if key in self._anchors and math.dist(point, self._anchors[key]) <= 2
        }
        return (
            len(same) >= 3
            and max(x for x, _ in same) - min(x for x, _ in same) > 0.15 * window.width
        )


def checked_sample(
    reader: MacPlatform,
    run_id: str | HomeGrid,
    mode: str,
    watch: ConflictWatch | None,
    start: float,
    labels: tuple[str, ...] = (),
) -> dict[str, Any]:
    command = "home" if labels else "benchmark"

    def guard(window: Window, baseline: FocusSample) -> dict[str, Any] | None:
        if not reader.permissions().capture_ready:
            return refusal(
                command,
                errors.PERMISSION_REQUIRED,
                "Capture permission changed.",
                "Check Screen Recording permission before testing.",
                retry_safe=False,
            )
        return _commit_gate(reader, window, baseline, command, mode, watch)

    previous = start
    parts: dict[str, float] = {}

    def checkpoint(stage: str) -> None:
        # Calls in the confirmation worker finish before the next guard runs.
        nonlocal previous
        now = perf_counter()
        parts[stage] = round(1000 * (now - previous), 3)
        previous = now

    window, baseline, failed = _preface(
        reader,
        command,
        needs_input=False,
        mode=mode,
        watch=watch,
        checkpoint=checkpoint if isinstance(run_id, HomeGrid) else None,
    )
    if failed is not None:
        return failed
    if window is None or baseline is None:
        return refusal(
            command,
            errors.MIRROR_NOT_CONNECTED,
            "No mirror.",
            "Connect the intended mirror.",
            retry_safe=False,
        )
    # Check the approval again on each side of the capture. A read
    # here never changes the session or grants an input capability.
    blocked = guard(window, baseline)
    if blocked is not None:
        return blocked
    prepared = perf_counter()
    timer = run_id.poll if isinstance(run_id, HomeGrid) else FramePoll(measure_only=True)
    if isinstance(timer, HomePoll):
        timer.request(labels)
    timer.reset_timing()
    kind = "home" if isinstance(run_id, HomeGrid) else "find"
    words, blocked = _read_screen(reader, window, kind, watch, baseline, poll=timer)
    if blocked is not None:
        return blocked
    blocked = guard(window, baseline)
    if blocked is not None:
        return blocked
    data: dict[str, Any] = {}
    timing: dict[str, Any] = {
        "preflight": round(1000 * (prepared - start)),
        **timer.timing().get("timing_ms", {}),
    }
    if isinstance(run_id, HomeGrid):
        if not run_id.check(words, window):
            return refusal(
                command,
                errors.TARGET_CHANGED,
                "Home layout unverified.",
                "Check the approved Home Screen.",
                retry_safe=False,
            )
        parts["before_capture"] = round(1000 * (prepared - previous), 3)
        timing["preflight_parts_ms"] = parts
        timing["ocr_reused"] = bool(timer.reused)
        timing["partial_ocr"] = run_id.poll.partial
        timing["alternate_ocr"] = run_id.poll.alternate
        if labels:
            from quietphone.targets import resolve_target

            groups = whole_label_groups(words, labels)
            if any(len(g) > 1 for g in groups):
                return refusal(
                    command,
                    errors.TARGET_AMBIGUOUS,
                    "A requested label occurs twice.",
                    "Inspect the screen. No icon was selected.",
                    retry_safe=False,
                )
            data["verified"] = [
                len(g) == 1
                and g[0].confidence >= MIN_CONFIDENCE
                and not g[0].detail_only
                and resolve_target(g[0], window, "home-icon") is not None
                for g in groups
            ]
            data["ocr_reused"] = bool(timer.reused)
    elif fixture_settings_point(words, run_id, window) is None:
        return refusal(
            command,
            errors.TARGET_CHANGED,
            "The untouched test page was not verified.",
            "Check the synthetic page and its run ID.",
            retry_safe=False,
        )
    return make_result(
        command,
        ok=True,
        message="Checked the approved screen.",
        data={**data, "timing": timing},
    )


def home_query(
    reader: MacPlatform, grid: HomeGrid, labels: tuple[str, ...], mode: str
) -> dict[str, Any]:
    if not 1 <= len(labels) <= MAX_WAIT_LABELS or not distinct_labels(labels):
        return refusal(
            "home",
            errors.USAGE,
            "Invalid Home Screen query.",
            "Pass distinct whole labels.",
            retry_safe=False,
        )
    watch = ConflictWatch() if mode == "parallel" else None
    body = partial(checked_sample, reader, grid, mode, watch, perf_counter(), labels)
    result = _run_read(reader, "home", mode, body, watch)
    if watch is not None and result["ok"]:
        result["focus"] = watch.report(target_verified=False)
    return result
