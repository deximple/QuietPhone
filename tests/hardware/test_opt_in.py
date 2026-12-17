"""Live-device entry point. Default pytest and CI do not run this module's body."""

import os

import pytest


def live_input_allowed() -> bool:
    return os.environ.get("QUIETPHONE_HARDWARE") == "1" and os.environ.get("QUIETPHONE_HARDWARE_ALLOW") == "1"


@pytest.mark.hardware
def test_approved_synthetic_protocol() -> None:
    if not live_input_allowed():
        pytest.skip("set QUIETPHONE_HARDWARE=1 and QUIETPHONE_HARDWARE_ALLOW=1 inside an authorized window")
    from quietphone.backends.live_mac import live_platform
    from quietphone.hardware_protocol import run_synthetic_cases

    platform = live_platform()
    results = run_synthetic_cases(
        platform,
        [
            {"name": "confirm", "action": "confirm"},
            {"name": "english", "action": "tap", "text": "Settings"},
            {"name": "korean", "action": "verify", "text": "설정"},
        ],
    )
    assert results[0]["result"]["ok"] is True
    assert results[1]["result"]["retry_safe"] is False
