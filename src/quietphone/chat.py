"""Bounded, one-recipient KakaoTalk actions. No general-purpose keystrokes."""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from time import perf_counter
from typing import Any, ClassVar, TextIO

from quietphone import errors
from quietphone.chat_screen import classify_chat, valid_message, valid_name
from quietphone.config import DEFAULT_MODE
from quietphone.conflict import ConflictWatch
from quietphone.focus import focus_report
from quietphone.models import OcrToken
from quietphone.results import make_result, refusal
from quietphone.search import _require, _Run, _Stop
from quietphone.search_screen import SearchView
from quietphone.session import Platform, _accept_mode, _preface, _run_action
from quietphone.text_input import private_fields, valid_draft


@dataclass
class _Chat(_Run):
    command: ClassVar[str] = "chat"
    name: str = ""
    body: str | None = None
    draft_only: bool = False
    return_to_list: bool = False

    def screen_for(self, tokens: list[OcrToken], anchor: str | None) -> SearchView:
        origin_verified = bool(
            (
                self.pending == "friend-search"
                and self.observed
                and self.observed.screen == "contacts"
            )
            or (self.steps and self.steps[0]["action"] == "friend-search")
        )
        return classify_chat(
            tokens,
            self.window,
            self.name,
            self.body,
            origin_verified=origin_verified,
            draft_only=self.draft_only,
        )

    def text_for(self, action: str, before: SearchView) -> str | None:
        if action == "recipient":
            return self.name
        if action in {"draft", "field-text"}:
            return self.body
        raise _Stop(errors.UNSUPPORTED_ACTION)

    def proceed(self, action: str) -> None:
        view = self.read(inspect=action == "inspect")
        self.observed = view
        if action == "inspect":
            return
        if view.screen == "contacts":
            _require(view.point is not None)
            view = self.step(
                "friend-search",
                view,
                lambda v: v.screen == "contact-search",
                point=view.point,
                chain=True,
            )
        if view.screen == "contact-search":
            view = self.step(
                "recipient",
                view,
                lambda v: v.screen in {"contact-found", "ambiguous"},
                chain=action in {"send", "draft"},
            )
        _require(view.screen != "ambiguous", errors.TARGET_AMBIGUOUS)
        if action == "locate":
            _require(view.screen == "contact-found")
            return
        _require(view.screen == "contact-found" and view.point is not None)
        _require(self.body is not None)
        view = self.step(
            "friend", view, lambda v: v.screen == "profile", point=view.point, chain=True
        )
        _require(view.point is not None)
        view = self.step(
            "one-to-one", view, lambda v: v.screen == "one-to-one", point=view.point, chain=True
        )
        _require(view.point is not None)
        if not view.field:
            view = self.step(
                "compose",
                view,
                lambda v: v.screen == "one-to-one" and v.field is not None,
                point=view.point,
                chain=True,
            )
        _require(view.field is not None)
        if action == "draft":
            started = perf_counter()
            self.guard(view)
            self.post("field-text", None, view)
            checked = self.read()
            _require(checked.screen == "draft-ready", errors.TARGET_CHANGED)
            self.observed = checked
            self.steps.append(
                {
                    "action": "draft",
                    "effect": "verified",
                    "elapsed_ms": round(1000 * (perf_counter() - started)),
                }
            )
            self.pending = None
            return
        _require(action == "send")
        view = self.step("draft", view, lambda v: v.screen == "draft-ready")
        _require(view.point is not None)
        view = self.step("send", view, lambda v: v.screen == "outgoing", point=view.point)
        if self.return_to_list:
            _require(view.point is not None)
            view = self.step(
                "back", view, lambda v: v.screen in {"contacts", "contact-found"}, point=view.point
            )
            if view.screen == "contact-found":
                _require(view.more is not None)
                self.step("close-search", view, lambda v: v.screen == "contacts", point=view.more)

    def finish(self, reason: str | None) -> dict[str, Any]:
        submitted = bool(self.steps or self.pending)
        data: dict[str, Any] = {
            "steps": self.steps,
            "readings": self.reads,
            "elapsed_ms": round((perf_counter() - self.start) * 1000),
            "draft_verified": any(s["action"] == "draft" for s in self.steps),
            "outgoing_verified": any(s["action"] == "send" for s in self.steps),
        }
        data["send_attempted"] = bool(data["outgoing_verified"] or self.pending == "send")
        if self.blocked_layout:
            data["blocked_context"] = self.blocked_layout
        if self.observed and not self.pending:
            data.update(
                screen=self.observed.screen,
                controls=self.observed.cues,
                control_measured=self.observed.point is not None,
            )
        if self.pending:
            data["unverified_action"] = "draft" if self.pending == "field-text" else self.pending
        focus = focus_report([self.baseline, *self.samples], self.window.pid)
        if reason:
            data["reason"] = reason
            code = (
                errors.DELIVERY_UNKNOWN
                if self.unknown
                else errors.EFFECT_UNVERIFIED
                if submitted
                else reason
            )
            return refusal(
                "chat",
                code,
                "Stopped without replaying any input.",
                self.recovery("Inspect the current screen. Never replay a submitted send."),
                delivery="unknown" if self.unknown else "submitted" if submitted else "refused",
                effect="unverified" if submitted else "not_checked",
                retry_safe=False,
                focus=focus,
                data=data,
            )
        return make_result(
            "chat",
            ok=True,
            message="KakaoTalk screen checked.",
            delivery="submitted" if submitted else "not_attempted",
            effect="verified" if submitted else "not_checked",
            focus=focus,
            data=data,
        )


def chat(
    platform: Platform,
    action: str,
    *,
    name: str | None = None,
    source: TextIO | None = None,
    mode: str = DEFAULT_MODE,
    return_to_list: bool = False,
) -> dict[str, Any]:
    body = None
    try:
        if action in {"send", "draft"}:
            if name is not None or source is None or (action == "draft" and return_to_list):
                raise ValueError
            values = private_fields(source, ("to", "text"))
            name, body = values["to"], values["text"]
            validator = valid_draft if action == "draft" else valid_message
            if not validator(body):
                raise ValueError
        elif source is not None or return_to_list or action not in {"inspect", "locate"}:
            raise ValueError
        if name is not None:
            name = unicodedata.normalize("NFC", name)
        if name is None or not valid_name(name):
            raise ValueError
    except (OSError, ValueError, TypeError, RecursionError):
        return refusal(
            "chat",
            errors.USAGE,
            "Provide one contact and one short message for the requested action.",
            "See quietphone chat --help.",
            retry_safe=False,
        )
    rejected = _accept_mode(platform, "chat", mode)
    if rejected:
        return rejected
    watch = ConflictWatch() if mode == "parallel" else None
    recipient = name

    def run() -> dict[str, Any]:
        start = perf_counter()
        window, baseline, failed = _preface(
            platform, "chat", needs_input=True, mode=mode, watch=watch
        )
        if failed:
            return failed
        assert window is not None and baseline is not None
        flow = _Chat(
            platform,
            window,
            baseline,
            mode,
            watch,
            None,
            False,
            start,
            name=recipient,
            body=body,
            draft_only=action == "draft",
            return_to_list=return_to_list,
        )
        try:
            flow.proceed(action)
            flow.gate()
            return flow.finish(None)
        except _Stop as stop:
            return flow.finish(stop.reason)
        except KeyboardInterrupt:
            return flow.finish("interrupted")
        except Exception:
            return flow.finish(errors.HOST_FAILURE)

    return _run_action(platform, "chat", run, watch)
