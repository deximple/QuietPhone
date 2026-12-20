"""Remember mirror conflicts for one command. Other apps are not conflicts."""

from collections import deque
from time import perf_counter_ns

from quietphone.config import FOCUS_GUARD_INTERVAL_SECONDS, FOCUS_GUARD_SAMPLES
from quietphone.focus import focus_known, focus_report, mirror_has_focus, same_owner, same_pointer
from quietphone.hit_test import interpret_window_number
from quietphone.models import FocusSample, Window


class ConflictWatch:
    """Sticky vetoes. A conflict seen once is not forgotten when it goes away."""

    def __init__(self, *, track_guard: bool = False) -> None:
        # Only a live open can use these intervals. Keep just the recent ticks.
        self._ticks: deque[int] | None = (
            deque(maxlen=2 * FOCUS_GUARD_SAMPLES) if track_guard else None
        )
        self.samples: list[FocusSample] = []
        self.mirror_pid: int | None = None
        self.mirror_focus = False
        self.pointer_on_mirror = False
        self.unknown = False
        self.recent_input = False

    def note(self, sample: FocusSample, hit: int | None, window: Window) -> None:
        if self._ticks is not None:
            self._ticks.append(perf_counter_ns())
        self.samples.append(sample)
        self.mirror_pid = window.pid
        if not focus_known(sample):
            self.unknown = True
        if mirror_has_focus(sample, window.pid):
            self.mirror_focus = True
        if interpret_window_number(hit) is None:
            self.unknown = True
        elif hit == window.window_id:
            self.pointer_on_mirror = True

    def covered_intervals(self, captured_ns: int | None) -> int:
        """Count complete observed intervals since capture, always leaving a fresh wait."""
        if captured_ns is None or self.blocked() or not self._ticks:
            return 0
        period = round(FOCUS_GUARD_INTERVAL_SECONDS * 1e9)
        now = perf_counter_ns()
        previous = None
        count = 0
        for tick in self._ticks:
            if tick < captured_ns:
                continue
            if previous is None or tick - previous > 2 * period:
                previous, count = tick, 0
            elif tick < previous:
                return 0
            elif tick - previous >= period:
                previous = tick
                count += 1
        if previous is None or not 0 <= now - self._ticks[-1] <= 2 * period:
            return 0
        return min(count, FOCUS_GUARD_SAMPLES - 1)

    def blocked(self) -> str | None:
        if self.unknown:
            return "unknown"
        if self.mirror_focus:
            return "focus"
        if self.pointer_on_mirror:
            return "pointer"
        return None

    def report(self, *, target_verified: bool) -> dict[str, object]:
        report = focus_report(self.samples, self.mirror_pid)
        # Report every observed change, including visits that ended before the last sample.
        owner_changed = any(not same_owner(self.samples[0], sample) for sample in self.samples)
        pointer_changed = any(not same_pointer(self.samples[0], sample) for sample in self.samples)
        conflict = self.mirror_focus or self.pointer_on_mirror
        return {
            **report,
            "human_activity_observed": self.recent_input or owner_changed or pointer_changed or conflict,
            "mirror_interaction_detected": conflict,
            "foreground_changed": owner_changed,
            "pointer_changed": pointer_changed,
            "automation_requested_activation": False,
            "automation_requested_pointer_movement": False,
            "input_target_verified": target_verified and self.blocked() is None,
            "conflict_detected": conflict,
            "attribution_unknown": self.unknown,
        }
