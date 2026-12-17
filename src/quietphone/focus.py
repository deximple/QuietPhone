"""Compare focus samples. Sampling is evidence, not a guarantee."""

from quietphone.models import FocusSample


def mirror_has_focus(sample: FocusSample, mirror_pid: int) -> bool:
    return mirror_pid in (sample.front_pid, sample.keyboard_pid)


def focus_known(sample: FocusSample) -> bool:
    return sample.front_pid > 0 and sample.keyboard_pid > 0


def same_owner(before: FocusSample, after: FocusSample) -> bool:
    return before.front_pid == after.front_pid and before.keyboard_pid == after.keyboard_pid


def same_pointer(before: FocusSample, after: FocusSample) -> bool:
    return before.pointer_x == after.pointer_x and before.pointer_y == after.pointer_y


def focus_report(samples: list[FocusSample], mirror_pid: int | None) -> dict[str, object]:
    if not samples:
        preserved_front = False
        preserved_key = False
        preserved_pointer = False
        mirror_focused = False
    else:
        first = samples[0]
        preserved_front = all(sample.front_pid == first.front_pid for sample in samples)
        preserved_key = all(sample.keyboard_pid == first.keyboard_pid for sample in samples)
        preserved_pointer = all(
            sample.pointer_x == first.pointer_x and sample.pointer_y == first.pointer_y
            for sample in samples
        )
        mirror_focused = bool(
            mirror_pid is not None and any(mirror_has_focus(sample, mirror_pid) for sample in samples)
        )
    if mirror_pid is not None and samples and mirror_has_focus(samples[0], mirror_pid):
        preserved_front = False
    return {
        "foreground_preserved": preserved_front and not mirror_focused,
        "keyboard_preserved": preserved_key and not mirror_focused,
        "pointer_unchanged_at_samples": preserved_pointer,
        "mirror_received_system_focus": mirror_focused,
        "sample_count": len(samples),
        "sampling_is_not_a_guarantee": True,
    }
