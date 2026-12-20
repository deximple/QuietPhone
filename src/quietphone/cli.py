"""QuietPhone command line. The default platform is built only when a command needs it."""

from __future__ import annotations

import argparse
import sys
from typing import TYPE_CHECKING, NoReturn

from quietphone import __version__
from quietphone.config import (
    DEFAULT_MODE,
    FOCUS_TEST_SAMPLES,
    LIVE_ENGINES,
    MAX_WAIT_LABELS,
    MODES,
    TARGETS,
)
from quietphone.errors import USAGE
from quietphone.hostfacts import doctor
from quietphone.reporting import emit, exit_code
from quietphone.results import make_result, refusal

if TYPE_CHECKING:
    from quietphone.session import Platform

REFUSED = ("type", "scroll", "swipe", "drag", "key", "screenshot", "launch", "unlock", "clipboard")


class UsageError(Exception):
    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class QuietParser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        raise UsageError(message)


class SingleOption(argparse.Action):
    """Reject accidental overrides of the intended window, label or safety policy."""

    def __call__(
        self,
        parser: argparse.ArgumentParser,
        namespace: argparse.Namespace,
        values: object,
        option_string: str | None = None,
    ) -> None:
        seen = f"_given_{self.dest}"
        if getattr(namespace, seen, False):
            raise UsageError(f"Pass {option_string} only once.")
        setattr(namespace, seen, True)
        setattr(namespace, self.dest, values)


def parser() -> QuietParser:
    top = QuietParser(
        prog="quietphone",
        allow_abbrev=False,
        description="Keep the Mac in the foreground while an agent uses iPhone Mirroring.",
    )
    top.add_argument("--version", action="store_true", help="Print the version and exit")
    top.add_argument("--json", action="store_true", help="Print a stable JSON result")
    commands = top.add_subparsers(dest="command")

    def add(name: str, help_text: str) -> argparse.ArgumentParser:
        item = commands.add_parser(name, help=help_text, allow_abbrev=False)
        item.add_argument("--json", action="store_true")
        return item

    diagnostic = add("doctor", "Inspect the host without changing it")
    diagnostic.add_argument("--strict", action="store_true")
    diagnostic.add_argument(
        "--ocr",
        action="store_true",
        help="Time isolated Korean and English OCR on a generated image without reading the phone",
    )
    diagnostic.add_argument(
        "--home",
        action="store_true",
        help="With --ocr, also check a generated portrait grid twice without a phone",
    )
    status = add("status", "Show whether one mirror window is selected")
    status_options = status.add_mutually_exclusive_group()
    status_options.add_argument("--show-title", action="store_true")
    status_options.add_argument(
        "--check", action="store_true", help="Test tap readiness without reading the phone"
    )
    status.add_argument(
        "--mode", choices=MODES, action=SingleOption, help="Activity policy for --check"
    )
    add("inspect", "Show window geometry without screen text")
    add("permissions", "Report permission preflights")
    add("capabilities", "List supported and refused actions")
    engines = add("engines", "Find CLI planners without reading the phone")
    engines.add_argument("--check", choices=LIVE_ENGINES[1:], action=SingleOption,
                         help="Check one CLI login and available models without sending a prompt")
    voice = add("voice", "Preview Korean or English Home Screen commands")
    source = voice.add_mutually_exclusive_group(required=True)
    source.add_argument(
        "--stream",
        action="store_true",
        help="Preview final UTF-8 phrases as JSON lines, never execute",
    )
    source.add_argument("--stdin", action="store_true", help="One final UTF-8 phrase to EOF")
    source.add_argument(
        "--audio", action=SingleOption, metavar="FILE", help="One short mono PCM WAV"
    )
    source.add_argument(
        "--listen", action="store_true", help="Explicitly listen for one phrase on this Mac"
    )
    source.add_argument(
        "--check", action="store_true", help="Check the local speech model without recording"
    )
    voice.add_argument("--language", choices=("ko", "en"), default="ko", action=SingleOption)
    voice.add_argument("--mode", choices=MODES, default=DEFAULT_MODE, action=SingleOption)
    voice.add_argument(
        "--execute",
        action="store_true",
        help="Allow a checked read or pinned open on the approved Home Screen",
    )
    voice.add_argument(
        "--allow-open",
        choices=("Settings", "Clock", "설정", "시계"),
        action=SingleOption,
        help="Allow a single open only if the phrase names exactly this icon",
    )
    live = add("live", "Keep a bounded session for final phrases on stdin (JSON lines out)")
    live.add_argument("--engine", choices=LIVE_ENGINES, default="quietphone", action=SingleOption,
                      help="Opt in to a CLI planner for recognized phrases. May use a paid account.")
    live.add_argument("--model", action=SingleOption, help="Model ID from engines --check")
    live.add_argument("--effort", action=SingleOption, help="Reasoning level for that model")
    live.add_argument("--mode", choices=MODES, default=DEFAULT_MODE, action=SingleOption)
    live.add_argument("--execute", action="store_true", help="Use an already approved window")
    live.add_argument("--window-id", type=int, action=SingleOption)
    live.add_argument("--allow-open", choices=("Settings", "Clock", "설정", "시계"),
                      action="append", default=[], help="Allow one named destination (repeatable)")
    live.add_argument("--allow-home", action="store_true", help="Return only from a verified open")
    live.add_argument("--events", action="store_true", help="Include a worker-ready event")
    observe = add("observe", "Read exact labels from JSON lines on stdin without posting input")
    observe.add_argument(
        "--home",
        action="store_true",
        help="Check only approved Home Screen icons using find requests",
    )
    observe.add_argument("--mode", choices=MODES, default=DEFAULT_MODE, action=SingleOption)
    find = add("find", "List labels that match text")
    find.add_argument(
        "--panel",
        action="store_true",
        help="Check room selection for the supplied labels on an approved panel",
    )
    find.add_argument("text", nargs="+", help="One search, or several whole labels with --exact")
    tap = add("tap", "Tap one unique label or its measured Home Screen icon")
    tap.add_argument("--text", required=True, action=SingleOption)
    tap.add_argument(
        "--target",
        choices=TARGETS,
        default="auto",
        action=SingleOption,
        help="Require a target kind. Auto detects a supported icon grid.",
    )
    expectation = tap.add_mutually_exclusive_group()
    expectation.add_argument(
        "--expect",
        action="append",
        default=[],
        metavar="LABEL",
        help="Verify a new exact label twice after one tap. Repeat to require all labels.",
    )
    expectation.add_argument(
        "--expect-any",
        action="extend",
        nargs="+",
        default=[],
        metavar="LABEL",
        help="Verify the same new label twice from a set of possible destinations",
    )
    tap.add_argument(
        "--timeout",
        type=float,
        action=SingleOption,
        help="Seconds for verification (default 5, over 0.2 and up to 30)",
    )
    verify = add("verify", "Check whether one label is visible")
    verify.add_argument("--text", required=True, action=SingleOption)
    wait = add("wait", "Wait for a label or a set of exact labels in one frame")
    goal = wait.add_mutually_exclusive_group(required=True)
    goal.add_argument("--text", action=SingleOption)
    goal.add_argument(
        "--any",
        dest="wait_any",
        nargs="+",
        metavar="LABEL",
        action=SingleOption,
        help=f"Wait for any of 2 to {MAX_WAIT_LABELS} whole labels",
    )
    goal.add_argument(
        "--all",
        dest="wait_all",
        nargs="+",
        metavar="LABEL",
        action=SingleOption,
        help=f"Wait for all 2 to {MAX_WAIT_LABELS} whole labels together",
    )
    wait.add_argument("--timeout", type=float, default=10, action=SingleOption)
    for item in (find, verify, wait):
        item.add_argument(
            "--exact",
            action="store_true",
            help="Match the entire label, including ambiguous weak copies",
        )
    search = add("search", "Find a named app or search Messages without opening any conversation")
    actions = search.add_mutually_exclusive_group(required=True)
    actions.add_argument(
        "--inspect", action="store_true", help="Identify controls without printing screen text"
    )
    actions.add_argument(
        "--home-from",
        action=SingleOption,
        metavar="LABEL",
        help="Require this exact source label and return to Home",
    )
    actions.add_argument(
        "--app-result",
        action=SingleOption,
        metavar="NAME",
        help="Inspect Spotlight for a measured app icon",
    )
    actions.add_argument(
        "--open-app",
        action=SingleOption,
        metavar="NAME",
        help="Open a measured Spotlight app and check a new label",
    )
    search.add_argument(
        "--replace-app",
        action=SingleOption,
        metavar="OLD",
        help="Clear just this verified Spotlight app query before --app",
    )
    search.add_argument(
        "--expect-any",
        action=SingleOption,
        nargs="+",
        metavar="LABEL",
        help="Require new labels after --open-app or open the measured result of --app",
    )
    actions.add_argument(
        "--app",
        action=SingleOption,
        metavar="NAME",
        help="Find an iPhone app, opening only with --expect-any",
    )
    actions.add_argument(
        "--apps",
        action="store_true",
        help="Find a Messages icon or App Library on up to ten new Home pages",
    )
    actions.add_argument(
        "--next-apps", action="store_true", help="Advance one verified Home page toward App Library"
    )
    actions.add_argument(
        "--spotlight", action="store_true", help="Open the measured Home search control"
    )
    actions.add_argument(
        "--locate-messages",
        action="store_true",
        help="Look up only the Messages app in empty Spotlight",
    )
    actions.add_argument(
        "--open-messages", action="store_true", help="Open a measured Messages icon on Home"
    )
    actions.add_argument(
        "--focus", action="store_true", help="Focus an empty Messages search field"
    )
    actions.add_argument(
        "--text", action=SingleOption, metavar="QUERY", help="Enter once. Never press Return"
    )
    actions.add_argument(
        "--results",
        action=SingleOption,
        metavar="QUERY",
        help="Check an existing query without typing",
    )
    actions.add_argument(
        "--show-all",
        action=SingleOption,
        metavar="QUERY",
        help="Expand the Messages result section",
    )
    search.add_argument(
        "--from-label",
        action=SingleOption,
        metavar="LABEL",
        help="Start --text via Home or --app via Spotlight from this verified label",
    )
    search.add_argument(
        "--pages", type=int, default=0, action=SingleOption, help="Maximum downward steps (0–50)"
    )
    search.add_argument("--snippets", action="store_true", help="Include only matching OCR lines")
    text = add("text", "Check one Unicode line locally or fill a verified empty draft field")
    purpose = text.add_mutually_exclusive_group(required=True)
    purpose.add_argument("--check-stdin", action="store_true", help="Check a single line locally without phone access")
    purpose.add_argument("--draft-stdin", action="store_true",
                         help="Private JSON with title, placeholder and text. Requires a focused empty field. Never sends.")
    chat = add("chat", "Experimental Korean KakaoTalk contact search and authorized direct message")
    choice = chat.add_mutually_exclusive_group(required=True)
    choice.add_argument(
        "--inspect", action="store_true", help="Report only recognized controls and target evidence"
    )
    choice.add_argument(
        "--locate", action="store_true", help="Search for a friend by exact display name"
    )
    choice.add_argument(
        "--draft-stdin", action="store_true", help="Private JSON with to and text. Stop at the verified draft"
    )
    choice.add_argument(
        "--send-stdin", action="store_true", help="One private JSON object with to and text"
    )
    chat.add_argument("--to", action=SingleOption, metavar="NAME")
    chat.add_argument(
        "--return-to-list",
        action="store_true",
        help="Return after confirming the new outgoing bubble",
    )
    for item in (find, tap, verify, wait, search, chat, text):
        item.add_argument(
            "--mode",
            choices=MODES,
            action=SingleOption,
            default=DEFAULT_MODE,
            help="Keep working in other Mac apps (default: %(default)s). Use strict to require an idle Mac.",
        )
    session = add("session", "Confirm, inspect, or clear the approved mirror window")
    session.add_argument("action", choices=("confirm", "status", "clear"))
    session.add_argument(
        "--window-id",
        type=int,
        action=SingleOption,
        help="Confirm only the window the person accepted",
    )
    bench = add("benchmark", "Time generated images or an approved read-only fixture")
    pages = bench.add_mutually_exclusive_group(required=True)
    pages.add_argument("--synthetic", action="store_true", help="Offline, with generated pictures")
    pages.add_argument(
        "--home",
        action="store_true",
        help="Read an approved Home Screen without returning its labels",
    )
    pages.add_argument(
        "--fixture-run",
        action=SingleOption,
        metavar="RUN_ID",
        help="Read a prepared test page on an approved mirror",
    )
    bench.add_argument(
        "--fresh", action="store_true", help="Force full recognition on each Home Screen read"
    )
    bench.add_argument("--samples", type=int, action=SingleOption, default=3, help="1 to 30 reads")
    bench.add_argument("--mode", choices=MODES, action=SingleOption, help="Connected reads only")
    focus = add("focus-test", "Sample focus and the pointer without sending input")
    focus.add_argument("--samples", type=int, default=FOCUS_TEST_SAMPLES)
    for name in REFUSED:
        add(name, f"Refused in v{__version__}").add_argument(
            "rest", nargs=argparse.REMAINDER, help=argparse.SUPPRESS
        )
    skill = add("skill", "Read the bundled guide or manage the agent skill")
    skill.add_argument("action", nargs="?", choices=("install", "uninstall"))
    skill.add_argument("--apply", action="store_true")
    skill.add_argument("--dest")
    return top


def default_platform() -> Platform:
    if sys.platform != "darwin":
        from quietphone.backends.unsupported import UnsupportedPlatform

        return UnsupportedPlatform()
    from quietphone.backends.live_mac import live_platform

    return live_platform()


def dispatch(args: argparse.Namespace, platform: Platform | None) -> dict[str, object]:
    command = args.command
    if command == "engines":
        from quietphone.engines import connections

        return connections(args.check)
    if command == "voice":
        from quietphone.voice import run

        return run(args, lambda: platform if platform is not None else default_platform())
    from quietphone.session import (
        capabilities,
        check_status,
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
    from quietphone.skill_install import install_skill, skill_source, uninstall_skill

    if command == "capabilities":
        return capabilities()
    if command == "skill":
        from pathlib import Path

        if args.action is None:
            if args.apply or args.dest is not None:
                return refusal(
                    "skill",
                    USAGE,
                    "Select install or uninstall for these options.",
                    "Run quietphone skill --help.",
                    retry_safe=False,
                )
            return make_result(
                "skill",
                ok=True,
                message=f"QuietPhone {__version__} guide.",
                data={"guide": skill_source().read_text(encoding="utf-8")},
            )
        dest = Path(args.dest) if args.dest else None
        if args.action == "install":
            return install_skill(dest, apply=args.apply)
        return uninstall_skill(dest, apply=args.apply)
    if command == "text" and args.check_stdin:
        from quietphone.draft import check_text

        return check_text(sys.stdin)
    if command in REFUSED:
        return unsupported(command)
    if command == "benchmark" and args.fresh and not args.home:
        return refusal(
            "benchmark",
            USAGE,
            "--fresh requires --home.",
            "Run quietphone benchmark --help.",
            retry_safe=False,
        )
    if command == "benchmark" and args.synthetic:
        from quietphone.benchmark import synthetic

        if args.mode is not None:
            return refusal(
                "benchmark",
                USAGE,
                "--mode only applies to a connected fixture.",
                "Omit --mode for generated pictures.",
                retry_safe=False,
            )
        return synthetic(args.samples)
    if platform is None:
        platform = default_platform()
    if command == "benchmark":
        from quietphone.benchmark import benchmark
        from quietphone.checked_read import HomeGrid

        return benchmark(
            platform,
            HomeGrid(fresh=args.fresh) if args.home else args.fixture_run,
            args.samples,
            args.mode or DEFAULT_MODE,
        )
    if command == "doctor":
        if args.home and not args.ocr:
            return refusal(
                "doctor",
                USAGE,
                "--home requires --ocr for a generated image check.",
                "Use quietphone doctor --ocr --home.",
                retry_safe=False,
            )
        report = doctor(platform.doctor_readers(), strict=args.strict)
        if args.ocr:
            from quietphone.backends.vision_diagnostic import check

            return check(report, supported=platform.supported, home=args.home)
        return report
    if command == "status":
        if args.check:
            return check_status(platform, mode=args.mode or DEFAULT_MODE)
        if args.mode:
            return refusal(
                "status",
                USAGE,
                "--mode requires --check.",
                "Run quietphone status --help.",
                retry_safe=False,
            )
        return status(platform, show_title=args.show_title)
    if command == "inspect":
        return inspect(platform)
    if command == "permissions":
        return permissions(platform)
    if command == "find":
        return find_text(
            platform,
            args.text[0],
            mode=args.mode,
            exact=args.exact,
            additional=tuple(args.text[1:]),
            panel=args.panel,
        )
    if command == "session":
        if args.window_id is not None and (args.action != "confirm" or args.window_id <= 0):
            return refusal(
                "session",
                USAGE,
                "Use a positive window id with confirm only.",
                "Read quietphone status.",
                retry_safe=False,
            )
        if args.action == "status":
            return session_status(platform)
        if args.action == "clear":
            return clear_session(platform)
        return confirm_session(platform, window_id=args.window_id)
    if command == "text":
        from quietphone.draft import draft

        return draft(platform, sys.stdin, args.mode)
    if command == "chat":
        from quietphone.chat import chat

        action = "locate" if args.locate else "inspect"
        if args.send_stdin or args.draft_stdin:
            action = "send" if args.send_stdin else "draft"
        return chat(
            platform,
            action,
            name=args.to,
            source=sys.stdin if args.send_stdin or args.draft_stdin else None,
            mode=args.mode,
            return_to_list=args.return_to_list,
        )
    if command == "search":
        from quietphone.search import search

        options = {
            "query": args.text,
            "results": args.results,
            "expand": args.show_all,
            "app": args.app,
            "app-result": args.app_result,
            "open-app": args.open_app,
        }
        flags = {
            "home": args.home_from is not None,
            "apps": args.apps,
            "next-apps": args.next_apps,
            "locate": args.locate_messages,
            "spotlight": args.spotlight,
            "open": args.open_messages,
            "focus": args.focus,
            "inspect": args.inspect,
        }
        action = next((a for a, value in options.items() if value is not None), None)
        if action is None:
            action = next(a for a, selected in flags.items() if selected)
        if args.from_label is not None and action not in {"query", "app"}:
            return refusal(
                "search",
                USAGE,
                "--from-label requires --text or --app.",
                "Run quietphone search --help.",
                retry_safe=False,
            )
        return search(
            platform,
            action,
            query=options.get(action),
            expected=tuple(args.expect_any or []),
            replace_app=args.replace_app,
            anchor=args.home_from if args.home_from is not None else args.from_label,
            pages=args.pages,
            snippets=args.snippets,
            mode=args.mode,
        )
    if command == "tap":
        return tap_text(
            platform,
            args.text,
            mode=args.mode,
            target=args.target,
            expect=tuple(args.expect),
            expect_any=tuple(args.expect_any),
            timeout=args.timeout,
        )
    if command == "verify":
        return verify_text(platform, args.text, mode=args.mode, exact=args.exact)
    if command == "wait":
        labels = args.wait_any or args.wait_all or [args.text]
        return wait_for_text(
            platform,
            labels[0],
            args.timeout,
            mode=args.mode,
            exact=args.exact,
            additional=tuple(labels[1:]),
            policy="any" if args.wait_any else "all" if args.wait_all else "text",
        )
    if command == "focus-test":
        return focus_test(platform, args.samples)
    return refusal(
        "quietphone", USAGE, "Choose a command.", "Run quietphone --help.", retry_safe=False
    )


def main(argv: list[str] | None = None, platform: Platform | None = None) -> int:
    raw = list(sys.argv[1:] if argv is None else argv)
    json_mode = "--json" in raw
    try:
        args = parser().parse_args(raw)
    except UsageError as exc:
        result = refusal(
            "quietphone", USAGE, exc.message, "Run quietphone --help.", retry_safe=False
        )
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
    if args.command == "live":
        from quietphone.live import serve_stdio
        return serve_stdio(args, default_platform)
    if args.command == "voice" and args.stream:
        if args.execute or args.allow_open is not None:
            result = refusal(
                "voice",
                USAGE,
                "Text streams only support previews.",
                "Omit --execute and --allow-open.",
                retry_safe=False,
            )
            emit(result, json_mode=True)
            return exit_code(result)
        from quietphone.voice_stream import serve_stdio as serve_previews

        return serve_previews()
    if args.command == "observe":
        from quietphone.observe import serve_stdio

        return serve_stdio(
            platform if platform is not None else default_platform(), args.mode, home=args.home
        )
    result = dispatch(args, platform)
    emit(result, json_mode=json_mode or getattr(args, "json", False))
    return exit_code(result)
