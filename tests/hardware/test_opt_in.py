import os

import pytest


@pytest.mark.hardware
def test_live_device_is_not_unattended() -> None:
    if os.environ.get("QUIETPHONE_HARDWARE") != "1":
        pytest.skip("authorized hardware window required")
    pytest.fail("unattended live input is not part of this suite")
