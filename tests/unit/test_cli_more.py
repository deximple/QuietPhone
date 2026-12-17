import json
import subprocess
import sys

from tests.support import FakePlatform, arm

from quietphone import __version__
from quietphone.cli import main


def test_version_and_capabilities(capsys) -> None:
    assert main(["--version"]) == 0
    assert __version__ in capsys.readouterr().out
    assert main(["capabilities", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert "tap" in payload["data"]["supported"]
    assert payload["data"]["foreground_fallback"] is False


def test_doctor_and_permissions(capsys) -> None:
    platform = FakePlatform()
    assert main(["doctor", "--json"], platform=platform) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["data"]["permissions_changed"] is False
    assert report["data"]["symbols_proven"] is False
    assert main(["permissions", "--json"], platform=platform) == 0


def test_more_commands(capsys) -> None:
    from quietphone.models import Permissions

    platform = arm(FakePlatform())
    platform.tokens = [__import__("tests.support", fromlist=["token"]).token("General")]
    assert main(["find", "General", "--json"], platform=platform) == 0
    assert main(["verify", "--text", "Missing", "--json"], platform=platform) == 4
    assert main(["focus-test", "--samples", "2", "--json"], platform=platform) == 0
    assert main(["inspect", "--json"], platform=platform) == 0
    assert main(["status", "--json"], platform=platform) == 0
    assert main(["type", "--json"], platform=platform) == 3
    assert main(["skill", "install", "--json"], platform=platform) == 0
    platform.permissions_state = Permissions(False, False, False)
    assert main(["permissions", "--json"], platform=platform) == 3
    readers = FakePlatform().doctor_readers()
    readers["screen_capture"] = lambda: False
    platform.doctor_readers = lambda: readers  # type: ignore[method-assign]
    assert main(["doctor", "--strict", "--json"], platform=platform) == 3
    capsys.readouterr()


def test_import_does_not_construct_a_live_backend() -> None:
    script = (
        "import sys, quietphone.cli; "
        "assert 'quietphone.backends.macos' not in sys.modules; "
        "assert 'quietphone.backends.skylight' not in sys.modules; "
        "assert 'quietphone.backends.live_mac' not in sys.modules"
    )
    completed = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True, check=False)
    assert completed.returncode == 0, completed.stderr
