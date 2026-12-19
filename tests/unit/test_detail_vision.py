"""Tiny controls from an enlarged second pass over the original, private frame."""

from tests.unit.test_operating_path import tok

from quietphone.backends.vision_tokens import merge_detail


def test_detail_does_not_duplicate_labels_or_hide_sensitive_text():
    first = [tok("Room", 108, 180), tok("Dock", 124, 705)]
    second = [tok("Room", 110, 181), tok("Office", 165, 335), tok("Passcode", 200, 250, 0.22)]
    assert [t.text for t in merge_detail(first, second)] == ["Room", "Dock", "Office", "Passcode"]
