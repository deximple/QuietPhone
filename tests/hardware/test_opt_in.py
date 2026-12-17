"""Live-device entry point. Default pytest and CI do not run this module's body."""

import os

import pytest


def live_input_allowed() -> bool:
    return os.environ.get("QUIETPHONE_HARDWARE") == "1" and os.environ.get("QUIETPHONE_HARDWARE_ALLOW") == "1"


@pytest.mark.hardware
def test_approved_synthetic_protocol() -> None:
    if not live_input_allowed():
        pytest.skip("set QUIETPHONE_HARDWARE=1 and QUIETPHONE_HARDWARE_ALLOW=1 inside an authorized window")
    from quietphone.matching import is_fixture_run_id

    run_id = os.environ.get("QUIETPHONE_FIXTURE_RUN", "")
    if not is_fixture_run_id(run_id):
        pytest.skip("set QUIETPHONE_FIXTURE_RUN to the eight-digit id on the synthetic page")
    from quietphone.backends.live_mac import live_platform
    from quietphone.hardware_protocol import run_fixture_check

    report = run_fixture_check(live_platform(), run_id)
    assert report["verdict"]["ok"] is True
    assert report["verdict"]["state"] == "passed"
