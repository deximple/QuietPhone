"""QuietPhone command line. The default platform is built only when a command needs it."""

import argparse
import sys
from typing import NoReturn

from quietphone import __version__
from quietphone.config import DEFAULT_MODE, FOCUS_TEST_SAMPLES, MODES
from quietphone.errors import USAGE
from quietphone.hostfacts import doctor
from quietphone.reporting import emit, exit_code
from quietphone.results import refusal
from quietphone.session import (
    capabilities,
    clear_session,
    confirm_session,
    find_text,
    focus_test,
    inspect,
    permissions,
    session_status,
    status,
    tap_text,
    unsupported,
    verify_text,
    wait_for_text,
)
from quietphone.skill_install import install_skill, uninstall_skill

REFUSED = ("type", "scroll", "swipe", "drag", "key", "screenshot", "launch", "unlock", "clipboard")


class UsageError(Exception):
    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class QuietParser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        raise UsageError(message)


def parser() -> QuietParser:
    top = QuietParser(prog="quietphone", description="Keep the Mac in the foreground while an agent uses iPhone Mirroring.")
    top.add_argument("--version", action="store_true", help="Print the version and exit")
    top.add_argument("--json", action="store_true", help="Print a stable JSON result")
    commands = top.add_subparsers(dest="command")

    def add(name: str, help_text: str) -> argparse.ArgumentParser:
        item = commands.add_parser(name, help=help_text)
        item.add_argument("--json", action="store_true")
        return item

    add("doctor", "Inspect the host without changing it").add_argument("--strict", action="store_true")
    add("status", "Show whether one mirror window is selected").add_argument("--show-title", action="store_true")
    add("inspect", "Show window geometry without screen text")
    add("permissions", "Report permission preflights")
    add("capabilities", "List supported and refused actions")
    find = add("find", "List labels that match text")
    find.add_argument("text")
    tap = add("tap", "Tap the center of one unique text label")
    tap.add_argument("--text", required=True)
    verify = add("verify", "Check whether one label is visible")
    verify.add_argument("--text", required=True)
    wait = add("wait", "Wait until one label is visible")
    wait.add_argument("--text", required=True)
    wait.add_argument("--timeout", type=float, default=10)
    for item in (find, tap, verify, wait):
        item.add_argument(
            "--mode",
            choices=MODES,
            default=DEFAULT_MODE,
            help="Keep working in other Mac apps (default: %(default)s). Use strict to require an idle Mac.",
        )
    session = add("session", "Confirm, inspect, or clear the approved mirror window")
    session.add_argument("action", choices=("confirm", "status", "clear"))
    focus = add("focus-test", "Sample focus and the pointer without sending input")
    focus.add_argument("--samples", type=int, default=FOCUS_TEST_SAMPLES)
    for name in REFUSED:
        add(name, f"Refused in v{__version__}").add_argument("rest", nargs=argparse.REMAINDER, help=argparse.SUPPRESS)
    skill = add("skill", "Install or uninstall the agent skill")
    skill.add_argument("action", choices=("install", "uninstall"))
    skill.add_argument("--apply", action="store_true")
    skill.add_argument("--dest")
    return top


def default_platform() -> object:
    if sys.platform != "darwin":
        from quietphone.backends.unsupported import UnsupportedPlatform

        return UnsupportedPlatform()
    from quietphone.backends.live_mac import live_platform

    return live_platform()


def dispatch(args: argparse.Namespace, platform: object) -> dict[str, object]:
    command = args.command
    if command == "doctor":
        return doctor(platform.doctor_readers(), strict=args.strict)  # type: ignore[attr-defined]
    if command == "status":
        return status(platform, show_title=args.show_title)  # type: ignore[arg-type]
    if command == "inspect":
        return inspect(platform)  # type: ignore[arg-type]
    if command == "permissions":
        return permissions(platform)  # type: ignore[arg-type]
    if command == "capabilities":
        return capabilities()
    if command == "find":
        return find_text(platform, args.text, mode=args.mode)  # type: ignore[arg-type]
    if command == "session":
        if args.action == "status":
            return session_status(platform)  # type: ignore[arg-type]
        if args.action == "clear":
            return clear_session(platform)  # type: ignore[arg-type]
        return confirm_session(platform)  # type: ignore[arg-type]
    if command == "tap":
        return tap_text(platform, args.text, mode=args.mode)  # type: ignore[arg-type]
    if command == "verify":
        return verify_text(platform, args.text, mode=args.mode)  # type: ignore[arg-type]
    if command == "wait":
        return wait_for_text(platform, args.text, args.timeout, mode=args.mode)  # type: ignore[arg-type]
    if command == "focus-test":
        return focus_test(platform, args.samples)  # type: ignore[arg-type]
    if command == "skill":
        from pathlib import Path

        dest = Path(args.dest) if args.dest else None
        if args.action == "install":
            return install_skill(dest, apply=args.apply)
        return uninstall_skill(dest, apply=args.apply)
    if command in REFUSED:
        return unsupported(command)
    return refusal("quietphone", USAGE, "Choose a command.", "Run quietphone --help.", retry_safe=False)


def main(argv: list[str] | None = None, platform: object | None = None) -> int:
    raw = list(sys.argv[1:] if argv is None else argv)
    json_mode = "--json" in raw
    try:
        args = parser().parse_args(raw)
    except UsageError as exc:
        result = refusal("quietphone", USAGE, exc.message, "Run quietphone --help.", retry_safe=False)
        emit(result, json_mode=json_mode)
        return exit_code(result)
    if args.version:
        result = {
            "ok": True,
            "command": "version",
            "code": None,
            "message": __version__,
            "recovery": None,
            "delivery": "not_attempted",
            "effect": "not_checked",
            "retry_safe": False,
            "focus": None,
            "privacy": {"capture_retained": False, "telemetry": False, "ocr_text_returned": False},
            "data": {"version": __version__},
        }
        emit(result, json_mode=json_mode or args.json)
        return 0
    if args.command is None:
        parser().print_help()
        return 2
    selected = platform if platform is not None or args.command in {"capabilities", "skill"} else default_platform()
    if args.command in {"capabilities", "skill"} and platform is None:
        selected = platform
    result = dispatch(args, selected if selected is not None else _Empty())
    emit(result, json_mode=json_mode or getattr(args, "json", False))
    return exit_code(result)


class _Empty:
    """Placeholder so skill and capabilities do not construct a live platform."""

    def doctor_readers(self) -> dict[str, object]:
        return {}
