"""Live-device entry point. Default pytest and CI do not run this module's body."""

import json
import os
from pathlib import Path

import pytest


def live_input_allowed() -> bool:
    return os.environ.get("QUIETPHONE_HARDWARE") == "1" and os.environ.get("QUIETPHONE_HARDWARE_ALLOW") == "1"


def _record_path() -> Path:
    return Path(__file__).resolve().parents[1] / "fixtures" / "runs" / "hardware-result.json"


@pytest.mark.hardware
def test_approved_synthetic_protocol() -> None:
    if not live_input_allowed():
        pytest.skip("set QUIETPHONE_HARDWARE=1 and QUIETPHONE_HARDWARE_ALLOW=1 inside an authorized window")
    from quietphone.matching import is_fixture_run_id

    run_id = os.environ.get("QUIETPHONE_FIXTURE_RUN", "")
    if not is_fixture_run_id(run_id):
        pytest.skip("set QUIETPHONE_FIXTURE_RUN to the eight-digit id on the synthetic page")
    from quietphone.hardware_protocol import (
        hardware_mode,
        public_hardware_record,
        run_fixture_check,
    )

    try:
        mode = hardware_mode(os.environ.get("QUIETPHONE_HARDWARE_MODE"))
    except ValueError:
        pytest.fail("QUIETPHONE_HARDWARE_MODE must be strict or parallel")
    from quietphone.backends.live_mac import live_platform

    report = run_fixture_check(live_platform(), run_id, mode=mode)
    record = public_hardware_record(report)
    destination = _record_path()
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    assert record["mode"] == mode
    assert report["verdict"]["ok"] is True
    assert report["verdict"]["state"] == "passed"
