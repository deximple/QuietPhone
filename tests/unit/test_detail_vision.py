"""Tiny controls from an enlarged second pass over the original, private frame."""

from tests.unit.test_operating_path import tok

from quietphone.backends.vision_tokens import merge_detail


def test_detail_does_not_duplicate_labels_or_hide_sensitive_text():
    first = [tok("Room", 108, 180), tok("Dock", 124, 705)]
    second = [tok("Room", 110, 181), tok("Office", 165, 335), tok("Passcode", 200, 250, 0.22)]
    assert [t.text for t in merge_detail(first, second)] == ["Room", "Dock", "Office", "Passcode"]


def test_split_only_known_profile_controls_with_distinct_vision_segments():
    from quietphone.backends.vision_tokens import profile_actions

    positions = {
        0: (0.15, 0.12, 0.17, 0.019),
        7: (0.43, 0.12, 0.16, 0.02),
        12: (0.69, 0.12, 0.15, 0.019),
    }
    label = "1:1 채팅 보이스톡 페이스톡"
    assert [p[0] for p in profile_actions(label, 1, lambda i, n: positions[i])] == [
        "1:1 채팅",
        "보이스톡",
        "페이스톡",
    ]
    assert not profile_actions(label, 1, lambda i, n: (0.15, 0.12, 0.69, 0.02))
    assert not profile_actions(label, 0.1, lambda i, n: positions[i])
    assert not profile_actions(label, 1, lambda i, n: None)
    assert not profile_actions("미확인 " + label, 1, lambda i, n: positions[i])
    assert not profile_actions(label, 1, lambda i, n: (positions[i][0], 0.7, 0.16, 0.02))
    assert not profile_actions(label, 1, lambda i, n: (positions[i][0], 0.12, 0.29, 0.02))
