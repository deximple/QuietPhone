"""One locked, checked Messages search. No step is retried after submission."""

import unicodedata
from collections.abc import Callable
from dataclasses import dataclass, field
from time import perf_counter
from typing import Any, ClassVar

from quietphone import errors
from quietphone.backends.frame_poll import FramePoll
from quietphone.config import DEFAULT_MODE, FOCUS_GUARD_INTERVAL_SECONDS, MIN_CONFIDENCE
from quietphone.conflict import ConflictWatch
from quietphone.focus import focus_report
from quietphone.matching import authentication_keypad, distinct_labels, whole_label_groups
from quietphone.models import FocusSample, OcrToken, Window
from quietphone.results import make_result, refusal
from quietphone.search_screen import (
    SearchView,
    added_lines,
    blocked_context,
    classify,
    home_navigation,
    movement,
    source_anchor,
    spotlight_visible,
    valid_app,
    valid_query,
)
from quietphone.session import (
    Platform,
    _accept_mode,
    _commit_gate,
    _guard_focus,
    _preface,
    _read_screen,
    _run_action,
)

_COMMAND = "search"
_RESULT_SCREENS = {"results", "no-results"}


class _Stop(Exception):
    def __init__(self, reason: str):
        self.reason = reason


def _require(condition: bool, reason: str = errors.TARGET_UNVERIFIED) -> None:
    if not condition:
        raise _Stop(reason)


@dataclass
class _Run:
    command: ClassVar[str] = _COMMAND
    platform: Platform
    window: Window
    baseline: FocusSample
    mode: str
    watch: ConflictWatch | None
    query: str | None
    snippets: bool
    start: float
    samples: list[FocusSample] = field(default_factory=list)
    steps: list[dict[str, Any]] = field(default_factory=list)
    collected: list[OcrToken] = field(default_factory=list)
    observed: SearchView | None = None
    pending: str | None = None
    unknown: bool = False
    reads: int = 0
    pages: int = 0
    blocked_layout: str | None = None
    navigating: bool = False
    app: str | None = None
    expected: tuple[str, ...] = ()
    replacement: str | None = None
    prepared: SearchView | None = None
    prepared_until: float = 0.0

    def gate(self) -> None:
        failed = _commit_gate(
            self.platform,
            self.window,
            self.baseline,
            self.command,
            self.mode,
            self.watch,
            self.samples,
        )
        if failed:
            raise _Stop(failed["code"])

    def probe(self) -> None:
        try:
            self.gate()
        except _Stop as stop:
            raise errors.NotDeliveredError(stop.reason, "Search stopped.") from stop

    def pause(self, seconds: float) -> None:
        deadline = self.platform.monotonic() + seconds
        while (left := deadline - self.platform.monotonic()) > 0:
            self.platform.sleep(min(left, FOCUS_GUARD_INTERVAL_SECONDS))
            self.gate()

    def read(
        self, anchor: str | None = None, *, inspect: bool = False, poll: FramePoll | None = None
    ) -> SearchView:
        self.gate()
        _require(self.platform.permissions().capture_ready, errors.PERMISSION_REQUIRED)
        self.reads += 1
        tokens, failed = _read_screen(
            self.platform,
            self.window,
            self.command,
            self.watch,
            self.baseline,
            self.samples,
            poll=poll,
        )
        if failed:
            if authentication_keypad(tokens):
                self.blocked_layout = "authentication-keypad"
                raise _Stop(errors.SENSITIVE_SCREEN)
            if inspect and failed["code"] in {errors.SENSITIVE_SCREEN, errors.MIRROR_NOT_CONNECTED}:
                self.blocked_layout = blocked_context(tokens, self.window)
            if failed["code"] == errors.SENSITIVE_SCREEN:
                if self.navigating or inspect:
                    home = home_navigation(tokens, self.window)
                    if home:
                        self.gate()
                        return home
            raise _Stop(failed["code"])
        self.gate()
        return self.screen_for(tokens, anchor)

    def screen_for(self, tokens: list[OcrToken], anchor: str | None) -> SearchView:
        view = classify(tokens, self.window, self.query, app=self.app, previous=self.observed)
        if self.expected:
            if self.pending == "open-app":
                if (
                    not self.app
                    or view.screen in {"app-results", "spotlight", "home", "app-library"}
                    or spotlight_visible(tokens, self.window, self.app)
                ):
                    return view
                groups = whole_label_groups(tokens, self.expected)
                if any(len(found) > 1 for found in groups):
                    raise _Stop(errors.TARGET_AMBIGUOUS)
                labels = tuple(
                    name
                    for name, found in zip(self.expected, groups, strict=True)
                    if found and found[0].confidence >= MIN_CONFIDENCE
                )
                if labels:
                    return SearchView("opened", (), grid_names=frozenset(labels))
            elif (
                view.screen == "app-results"
                and not self.replacement
                and any(whole_label_groups(tokens, self.expected))
            ):
                raise _Stop(errors.EXPECTATION_PRESENT)
        if anchor is not None:
            point = source_anchor(tokens, self.window, anchor)
            _require(point is not None)
            return SearchView("source", (), point)
        return view

    def check_host(self) -> None:
        if self.steps or self.pending:
            # Reconfirm the exact mirror and host readiness for each new action.
            _, _, failed = _preface(
                self.platform,
                self.command,
                needs_input=True,
                mode=self.mode,
                anchor=self.window,
                watch=self.watch,
            )
            if failed:
                raise _Stop(failed["code"])
        guarded, failed = _guard_focus(
            self.platform,
            self.baseline,
            self.window,
            self.command,
            mode=self.mode,
            watch=self.watch,
        )
        self.samples.extend(guarded)
        if failed:
            raise _Stop(failed["code"])

    def guard(self, initial: SearchView, anchor: str | None = None) -> None:
        # Consume a pair of readings exactly once. Its second frame was taken
        # *after* the next action's fresh helper, permission and focus checks.
        prepared, self.prepared = self.prepared, None
        if prepared is initial and not anchor and self.platform.monotonic() <= self.prepared_until:
            _require(self.platform.permissions().input_ready, errors.PERMISSION_REQUIRED)
            self.gate()
            return
        self.check_host()
        fresh = self.read(anchor)
        if self.app and initial.screen == "home":
            _require(
                fresh.screen == "home"
                and initial.spotlight == fresh.spotlight
                and initial.messages_icon == fresh.messages_icon
                and initial.cues == fresh.cues,
                errors.TARGET_CHANGED,
            )
        else:
            _require(initial.stable(fresh), errors.TARGET_CHANGED)
        _require(self.platform.permissions().input_ready, errors.PERMISSION_REQUIRED)
        self.gate()

    def text_for(self, action: str, before: SearchView) -> str | None:
        if action == "query":
            return self.query
        if action == "locate":
            return before.app_name
        return self.app if action == "app-name" else None

    def post(self, action: str, point: tuple[int, int] | None, before: SearchView) -> None:
        self.pending = action
        try:
            if action == "next-apps":
                assert before.turn is not None
                self.platform.submit_turn(self.window, before.turn, self.probe)
            elif point is not None:
                self.platform.submit_tap(self.window, *point, self.probe)
            else:
                value = self.text_for(action, before)
                self.platform.submit_search(self.window, action, value, self.probe)
        except errors.NotDeliveredError as exc:
            self.pending = None
            raise _Stop(exc.code) from exc
        except (Exception, KeyboardInterrupt) as exc:
            self.unknown = True
            raise _Stop(errors.DELIVERY_UNKNOWN) from exc

    def step(
        self,
        action: str,
        before: SearchView,
        accepts: Callable[[SearchView], bool],
        *,
        point: tuple[int, int] | None = None,
        anchor: str | None = None,
        chain: bool = False,
    ) -> SearchView:
        started = perf_counter()
        self.guard(before, anchor)
        self.post(action, point, before)
        previous: SearchView | None = None
        deadline = self.platform.monotonic() + 6
        poll = FramePoll(deadline=deadline)
        while self.platform.monotonic() < deadline:
            if chain and previous is not None:
                self.check_host()
            captured = self.platform.monotonic()
            if captured >= deadline:
                break
            try:
                after = self.read(poll=poll)
            except errors.ObservationExpired:
                break
            if self.platform.monotonic() > deadline:
                break
            if accepts(after):
                poll.clear()  # Each positive reading must run its own OCR.
                if previous is not None and previous.stable(after):
                    self.steps.append(
                        {
                            "action": action,
                            "effect": "verified",
                            "ocr_reused": poll.reused,
                            **poll.timing(),
                            "elapsed_ms": round(1000 * (perf_counter() - started)),
                        }
                    )
                    self.pending = None
                    self.observed = after
                    if chain:
                        self.prepared = after
                        self.prepared_until = self.platform.monotonic() + 0.075
                    return after
                previous = after
            else:
                previous = None
            self.pause(max(0.0, captured + 0.20 - self.platform.monotonic()))
        raise _Stop("no_verified_movement" if action == "scroll" else "timeout")

    def walk(self, view: SearchView, pages: int) -> None:
        self.collected.extend(view.matches)
        if view.screen == "no-results":
            return
        for page in range(pages):
            _require(view.screen == "results" and bool(view.matches))
            _require(view.more is None, "expand_required")
            before = view

            def advanced(after: SearchView) -> bool:
                return (
                    after.screen == "results"
                    and after.point == before.point
                    and movement(before, after) is not None
                )

            view = self.step("scroll", before, advanced, chain=page + 1 < pages)
            shift = movement(before, view)
            assert shift is not None
            self.pages += 1
            self.collected.extend(added_lines(before, view, shift))

    def apps(self, view: SearchView) -> SearchView:
        _require(view.screen in {"home", "app-library"})
        visited = set()
        while view.screen == "home" and view.messages_icon is None:
            _require(view.grid_names not in visited, "page_cycle")
            _require(len(visited) < 10, "app_page_limit")
            _require(view.turn is not None)
            visited.add(view.grid_names)
            before = view
            view = self.step("next-apps", before, lambda v: v.advanced_from(before))
        return view

    def execute(self, action: str, anchor: str | None, pages: int) -> None:
        self.navigating = action in {"app", "apps", "next-apps", "open", "spotlight", "query"}
        view = self.read(anchor, inspect=action == "inspect")
        self.observed = view
        if action == "inspect":
            return
        if anchor and action != "app":
            view = self.step(
                "home", view, lambda v: v.screen == "home", anchor=anchor, chain=action != "home"
            )
            if action == "home":
                return
        if action in {"app-result", "open-app"}:
            _require(view.screen == "app-results" and view.app_name == self.app)
            if action == "open-app":
                _require(view.app_target is not None)
                self.step("open-app", view, lambda v: v.screen == "opened", point=view.app_target)
            return
        if action == "app":
            if view.screen in {"home", "source"}:
                _require(view.screen == "source" or view.spotlight is not None)
                view = self.step(
                    "app-search",
                    view,
                    lambda v: (
                        v.screen == "spotlight"
                        or (
                            self.replacement is not None
                            and v.screen == "app-results"
                            and v.app_target is not None
                            and v.clear is not None
                        )
                    ),
                    anchor=anchor,
                    chain=True,
                )
            if self.replacement:
                if view.screen != "spotlight":
                    _require(
                        view.screen == "app-results"
                        and view.clear is not None
                        and view.app_target is not None
                    )
                    view = self.step(
                        "clear-app",
                        view,
                        lambda v: v.screen == "spotlight",
                        point=view.clear,
                        chain=True,
                    )
                self.app = self.replacement
                self.replacement = None
            _require(view.screen == "spotlight" and view.field is not None)
            view = self.step(
                "app-name",
                view,
                lambda v: (
                    v.screen == "app-results"
                    and v.app_name == self.app
                    and (not self.expected or v.app_target is not None)
                    and v.point is not None
                    and view.field is not None
                    and abs(v.point[1] - view.field[1]) <= 0.05 * self.window.width
                ),
                chain=bool(self.expected),
            )
            if self.expected:
                _require(view.app_target is not None)
                self.step("open-app", view, lambda v: v.screen == "opened", point=view.app_target)
            return
        if action == "apps":
            self.apps(view)
            return
        if action == "next-apps":
            _require(view.screen == "home" and view.turn is not None and view.messages_icon is None)
            self.step("next-apps", view, lambda v: v.advanced_from(view))
            return
        if action == "locate":
            _require(
                view.screen == "spotlight"
                and view.app_name is not None
                and view.messages_icon is None
            )
            self.step(
                "locate",
                view,
                lambda v: (
                    v.screen == "app-results"
                    and v.app_name == view.app_name
                    and v.point is not None
                    and view.point is not None
                    and abs(v.point[1] - view.point[1]) < 0.04 * self.window.width
                ),
            )
            return
        if action == "spotlight":
            _require(view.screen == "home" and view.spotlight is not None)
            self.step("spotlight", view, lambda v: v.screen == "spotlight", point=view.spotlight)
            return
        if action == "open" or (action == "query" and view.screen == "home"):
            _require(
                view.screen in {"home", "spotlight"}
                and view.messages_icon is not None
                and view.point is not None
            )
            view = self.step(
                "open",
                view,
                lambda v: v.screen in {"inbox", "empty-search"},
                point=view.point,
                chain=action == "query",
            )
            if action == "open":
                return
        if action == "focus" or (action == "query" and view.screen == "inbox"):
            _require(view.screen == "inbox" and view.point is not None)
            view = self.step(
                "focus",
                view,
                lambda v: v.screen == "empty-search",
                point=view.point,
                chain=action == "query",
            )
            if action == "focus":
                return
        if action == "query":
            _require(view.screen == "empty-search")
            view = self.step(
                "query",
                view,
                lambda v: (
                    v.screen in _RESULT_SCREENS
                    and v.point is not None
                    and view.point is not None
                    and abs(v.point[1] - view.point[1]) <= self.window.width * 0.04
                ),
                chain=bool(pages),
            )
        else:
            _require(view.screen in _RESULT_SCREENS)
            self.pause(0.15)
            _require(view.stable(self.read()), errors.TARGET_CHANGED)
        if action == "expand" or (pages and view.more is not None):
            _require(view.screen == "results" and view.more is not None)
            view = self.step(
                "expand",
                view,
                lambda v: v.screen == "results" and v.more is None and bool(v.matches),
                point=view.more,
                chain=bool(pages),
            )
        self.walk(view, pages)

    def recovery(self, fallback: str) -> str:
        if self.blocked_layout == "authentication-keypad":
            return "The person must authenticate in the mirror and return to another Mac app. Never request the passcode. Inspect again without replaying input."
        return fallback

    def finish(self, reason: str | None) -> dict[str, Any]:
        submitted = self.pending is not None or bool(self.steps)
        data: dict[str, Any] = {
            "steps": self.steps,
            "pages_scrolled": self.pages,
            "matching_lines": len(self.collected),
            "complete": False,
            "direction": "unverified",
            "readings": self.reads,
            "elapsed_ms": round(1000 * (perf_counter() - self.start)),
        }
        if self.blocked_layout:
            data["blocked_context"] = self.blocked_layout
        if self.observed and self.pending is None:
            data.update(self.observed.report())
            if self.observed.screen == "opened":
                data["matched"] = [
                    label for label in self.expected if label in self.observed.grid_names
                ]
        if self.pending is not None:
            data["unverified_action"] = self.pending
            if self.observed:
                data["last_verified_screen"] = self.observed.screen
        expose = self.snippets and bool(self.collected)
        if expose:
            data["matches"] = [
                {"text": t.text, "confidence": t.confidence, "direction": "unverified"}
                for t in self.collected
            ]
        focus = focus_report([self.baseline, *self.samples], self.window.pid)
        if reason is not None:
            data["reason"] = reason
            code = (
                errors.DELIVERY_UNKNOWN
                if self.unknown
                else (errors.EFFECT_UNVERIFIED if submitted else reason)
            )
            return refusal(
                _COMMAND,
                code,
                "Search stopped. No action was repeated.",
                self.recovery("Inspect the current state without replaying input."),
                delivery="unknown" if self.unknown else ("submitted" if submitted else "refused"),
                effect="unverified" if submitted else "not_checked",
                retry_safe=False,
                data=data,
                ocr_text_returned=expose,
                focus=focus,
            )
        return make_result(
            _COMMAND,
            ok=True,
            message="Search step verified." if submitted else "Search screen checked.",
            delivery="submitted" if submitted else "not_attempted",
            effect="verified" if submitted else "not_checked",
            ocr_text_returned=expose,
            data=data,
            focus=focus,
        )


def search(
    platform: Platform,
    action: str,
    *,
    query: str | None = None,
    anchor: str | None = None,
    pages: int = 0,
    snippets: bool = False,
    mode: str = DEFAULT_MODE,
    expected: tuple[str, ...] = (),
    replace_app: str | None = None,
) -> dict[str, Any]:
    if query is not None:
        query = unicodedata.normalize("NFC", query)
    if replace_app is not None:
        replace_app = unicodedata.normalize("NFC", replace_app)
    app_command = action in {"app", "app-result", "open-app"}
    needs_query = action in {"query", "results", "expand"}
    if (
        action
        not in {
            "home",
            "app",
            "app-result",
            "open-app",
            "apps",
            "next-apps",
            "spotlight",
            "locate",
            "open",
            "inspect",
            "focus",
            "query",
            "results",
            "expand",
        }
        or (
            anchor is not None
            and (action not in {"home", "query", "app"} or not distinct_labels((anchor,)))
        )
        or (action == "home" and not anchor)
        or (needs_query and (query is None or not valid_query(query)))
        or (app_command and (query is None or not valid_app(query)))
        or (action == "open-app" and not expected)
        or (expected and action not in {"app", "open-app"})
        or (
            replace_app is not None
            and (action != "app" or not valid_app(replace_app) or replace_app == query)
        )
        or (expected and (not distinct_labels(expected) or len(expected) > 20))
        or (not needs_query and ((query is not None and not app_command) or pages or snippets))
        or not 0 <= pages <= 50
    ):
        return refusal(
            _COMMAND,
            errors.USAGE,
            "Use a short search phrase (2–16 UTF-16 units, letters, digits and spaces) and 0–50 pages.",
            "Run quietphone search --help.",
            retry_safe=False,
        )
    rejected = _accept_mode(platform, _COMMAND, mode)
    if rejected:
        return rejected
    watch = ConflictWatch() if mode == "parallel" else None

    def body() -> dict[str, Any]:
        start = perf_counter()
        window, baseline, failed = _preface(
            platform, _COMMAND, needs_input=True, mode=mode, watch=watch
        )
        if failed:
            return failed
        assert window is not None and baseline is not None
        run = _Run(platform, window, baseline, mode, watch, query, snippets, start)
        if app_command:
            run.app, run.query, run.expected = replace_app or query, None, expected
            run.replacement = query if replace_app else None
        try:
            run.execute(action, anchor, pages)
            run.gate()
            return run.finish(None)
        except _Stop as stop:
            return run.finish(stop.reason)
        except KeyboardInterrupt:
            return run.finish("interrupted")
        except Exception:
            return run.finish(errors.HOST_FAILURE)

    return _run_action(platform, _COMMAND, body, watch)
