"""Live-device entry point. Default pytest and CI do not run this module's body."""

import json
import os
import platform as host
import subprocess
import time
from pathlib import Path
from typing import Any

import pytest


def live_input_allowed() -> bool:
    return os.environ.get("QUIETPHONE_HARDWARE") == "1" and os.environ.get("QUIETPHONE_HARDWARE_ALLOW") == "1"


def _record_path(mode: str, run_id: str, started: float) -> Path:
    """One file per run, so a later run never replaces earlier evidence."""
    stamp = time.strftime("%Y%m%dT%H%M%S", time.localtime(started))
    return Path(__file__).resolve().parents[1] / "fixtures" / "runs" / f"hardware-{mode}-{run_id}-{stamp}.json"


def _commit() -> str:
    """Short commit, marked when the tree differs from it. UNKNOWN outside a checkout."""
    root = Path(__file__).resolve().parents[2]
    found = subprocess.run(["git", "describe", "--always", "--dirty"], cwd=root, capture_output=True, text=True, check=False)
    return found.stdout.strip() or "UNKNOWN"


def _time_calls(platform: Any, clock: float) -> tuple[list[int], dict[str, int]]:
    """Milliseconds for each capture with OCR, and for the one tap. Nothing read is kept."""
    taken: list[int] = []
    tap: dict[str, int] = {}
    recognize = platform.recognize
    submit = platform.submit_tap

    def timed(window: Any) -> Any:
        start = time.perf_counter()
        try:
            return recognize(window)
        finally:
            taken.append(round((time.perf_counter() - start) * 1000))

    def timed_submit(*args: Any) -> None:
        start = time.perf_counter()
        try:
            submit(*args)
        finally:
            tap.update(tap_at_ms=round((start - clock) * 1000), tap_call_ms=round((time.perf_counter() - start) * 1000))

    platform.recognize = timed
    platform.submit_tap = timed_submit
    return taken, tap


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

    platform = live_platform()
    started = time.time()
    clock = time.perf_counter()
    readings, tap = _time_calls(platform, clock)
    report = run_fixture_check(platform, run_id, mode=mode)
    record = public_hardware_record(report)
    facts = {
        "commit": _commit(),
        "macos": host.mac_ver()[0],
        "started_at": time.strftime("%Y-%m-%dT%H:%M:%S%z", time.localtime(started)),
        "started_epoch": round(started, 3),
        "total_ms": round((time.perf_counter() - clock) * 1000),
        "ocr_ms": readings,
        **tap,
        # Neither is visible to QuietPhone. A person fills them in.
        "ios": "UNKNOWN",
        "device_model": "UNKNOWN",
    }
    destination = _record_path(mode, run_id, started)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps({**record, **facts}, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(destination)
    assert record["mode"] == mode
    assert report["verdict"]["ok"] is True
    assert report["verdict"]["state"] == "passed"
