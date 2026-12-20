"""Opt-in CLI planning. External text never becomes a command or a device target."""

import os
import select
import signal
import subprocess
import tempfile
from contextlib import suppress
from pathlib import Path
from threading import Event
from time import monotonic
from typing import TYPE_CHECKING

from quietphone.config import LIVE_ENGINES
from quietphone.models_cli import selection
from quietphone.voice import Intent

if TYPE_CHECKING:
    from quietphone.agy import AgyStream

TIMEOUT = 12.0
MAX_OUTPUT = 1024


class PlannerError(Exception):
    """Never include provider output, prompts, account details or local paths."""


def executable(engine: str) -> Path | None:
    if engine not in LIVE_ENGINES[1:]:
        return None
    roots = (
        Path.home() / ".local/bin",
        Path.home() / ".grok/bin",
        Path.home() / ".npm-global/bin",
        Path("/opt/homebrew/bin"),
        Path("/usr/local/bin"),
        Path("/usr/bin"),
    )
    return next(
        (
            root / engine
            for root in roots
            if (root / engine).is_file() and os.access(root / engine, os.X_OK)
        ),
        None,
    )


def command(engine: str, model: str | None, prompt: str, *, effort: str | None = None) -> list[str]:
    if engine not in ("claude", "codex", "grok"):
        raise PlannerError
    try:
        selection(engine, model, effort)
    except ValueError:
        raise PlannerError from None
    binary = executable(engine)
    if not binary:
        raise PlannerError
    options = {
        "claude": [
            "--print",
            "--no-session-persistence",
            "--tools",
            "",
            "--no-chrome",
            "--strict-mcp-config",
            "--disable-slash-commands",
            "--setting-sources",
            "",
            "--output-format",
            "text",
        ],
        "codex": [
            "exec",
            "--ephemeral",
            "--skip-git-repo-check",
            "--ignore-user-config",
            "--ignore-rules",
            "--sandbox",
            "read-only",
            "--color",
            "never",
        ],
        "grok": [
            "--no-auto-update",
            "--no-memory",
            "--no-subagents",
            "--disable-web-search",
            "--permission-mode",
            "plan",
            "--tools",
            "",
            "--max-turns",
            "1",
            "--output-format",
            "plain",
        ],
    }
    argv = [str(binary), *options[engine]]
    if model:
        argv.extend(["--model", model])
    if effort:
        argv.extend(
            {
                "codex": ["-c", f'model_reasoning_effort="{effort}"'],
                "claude": ["--effort", effort],
                "grok": ["--reasoning-effort", effort],
            }[engine]
        )
    if engine == "grok":
        argv.append("-p")
    return [*argv, prompt]


def read_output(
    process: subprocess.Popen[bytes], stop: Event, *, limit: int, timeout: float
) -> tuple[int, str]:
    assert process.stdout is not None
    fd = process.stdout.fileno()
    deadline = monotonic() + timeout
    data = bytearray()
    while not stop.is_set() and len(data) <= limit:
        remaining = deadline - monotonic()
        if remaining <= 0:
            break
        if not select.select([fd], [], [], min(remaining, 0.04))[0]:
            continue
        if chunk := os.read(fd, min(65536, limit + 1 - len(data))):
            data.extend(chunk)
        elif process.poll() is not None:
            return process.returncode, data.decode("utf-8").strip()
        else:
            stop.wait(0.01)
    raise PlannerError


def invoke(
    engine: str, model: str | None, prompt: str, stop: Event, *, effort: str | None = None
) -> str:
    """No shell, inherited project, terminal, permission prompt or unbounded output."""
    argv = command(engine, model, prompt, effort=effort)
    if stop.is_set():
        raise PlannerError
    try:
        with (
            tempfile.TemporaryDirectory(prefix="quietphone-plan-") as cwd,
            subprocess.Popen(
                argv,
                cwd=cwd,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            ) as process,
        ):
            try:
                code, text = read_output(process, stop, limit=MAX_OUTPUT, timeout=TIMEOUT)
                if code:
                    raise PlannerError
                return text
            finally:
                if process.poll() is None:
                    with suppress(ProcessLookupError):
                        os.killpg(process.pid, signal.SIGKILL)
    except (OSError, UnicodeError) as exc:
        raise PlannerError from exc


def plan(
    engine: str,
    model: str | None,
    phrase: str,
    expected: Intent,
    stop: Event,
    agy: "AgyStream | None" = None,
    *,
    effort: str | None = None,
) -> Intent:
    """Only callers with a fully matched, finite command may enter this boundary."""
    if engine == "quietphone" or expected.action == "cancel":
        return expected
    # Labels and phrase come from the bounded grammar. Neither contains OCR or free dictation.
    prompt = (
        "Classify one phone instruction. No tools. Reply with exactly one line, no decoration. "
        "Choose find for locate/show, open for launch, home for return, check for visibility. "
        "Format: verb|label|label (home has no labels). Copy these labels in order exactly: "
        + "|".join(expected.labels)
        + "\nInstruction: "
        + phrase
    )
    answer = agy.ask(prompt) if agy else invoke(engine, model, prompt, stop, effort=effort)
    tokens = answer.split("|")
    proposal = Intent(tokens[0], tuple(tokens[1:]))
    if proposal != expected:
        raise PlannerError
    return proposal
