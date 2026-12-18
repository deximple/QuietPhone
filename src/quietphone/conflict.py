"""Remember mirror conflicts for one command. Other apps are not conflicts."""

from quietphone.models import FocusSample, Window


class ConflictWatch:
    """Sticky vetoes. A conflict seen once is not forgotten when it goes away."""

    def __init__(self) -> None:
        self.samples: list[FocusSample] = []
        self.mirror_focus = False
        self.pointer_on_mirror = False
        self.unknown = False
        self.focus_unchanged = True
        self.pointer_unchanged = True
        self._first: tuple[tuple[int, int], tuple[int, int]] | None = None

    def note(self, sample: FocusSample, hit: int | None, window: Window) -> None:
        self.samples.append(sample)
        focus = (sample.front_pid, sample.keyboard_pid)
        pointer = (sample.pointer_x, sample.pointer_y)
        if self._first is None:
            self._first = (focus, pointer)
        else:
            self.focus_unchanged = self.focus_unchanged and focus == self._first[0]
            self.pointer_unchanged = self.pointer_unchanged and pointer == self._first[1]
        if sample.front_pid <= 0 or sample.keyboard_pid <= 0:
            self.unknown = True
        elif window.pid in focus:
            self.mirror_focus = True
        if hit is None or hit <= 0:
            self.unknown = True
        elif hit == window.window_id:
            self.pointer_on_mirror = True

    def blocked(self) -> str | None:
        if self.unknown:
            return "unknown"
        if self.mirror_focus:
            return "focus"
        if self.pointer_on_mirror:
            return "pointer"
        return None

    def fields(self, *, target_verified: bool) -> dict[str, bool]:
        conflict = self.mirror_focus or self.pointer_on_mirror
        return {
            "human_activity_observed": (not self.focus_unchanged) or (not self.pointer_unchanged) or conflict,
            "mirror_interaction_detected": conflict and not self.unknown,
            "mirror_received_system_focus": self.mirror_focus,
            "foreground_changed": not self.focus_unchanged,
            "pointer_changed": not self.pointer_unchanged,
            "automation_requested_activation": False,
            "automation_requested_pointer_movement": False,
            "input_target_verified": target_verified and self.blocked() is None,
            "conflict_detected": conflict and not self.unknown,
            "attribution_unknown": self.unknown,
        }
