"""Opt-in CLI connection checks. Do not return account names, CLI output or credentials."""

import json
import os
import re
import signal
import subprocess
import tempfile
from contextlib import suppress
from pathlib import Path
from threading import Event
from typing import Any

from quietphone import __version__, errors, planners
from quietphone.config import LIVE_ENGINES
from quietphone.models_cli import AGY, CLAUDE, EFFORTS, GROK, codex_model
from quietphone.results import make_result, refusal


def _read(binary: Path, *args: str, limit: int = 16384) -> tuple[int, str]:
    with (
        tempfile.TemporaryDirectory(prefix="quietphone-check-") as cwd,
        subprocess.Popen(
            [str(binary), *args],
            cwd=cwd,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        ) as process,
    ):
        try:
            return planners.read_output(process, Event(), limit=limit, timeout=8.0)
        finally:
            if process.poll() is None:
                with suppress(ProcessLookupError):
                    os.killpg(process.pid, signal.SIGKILL)


def _listed(engine: str, text: str) -> list[dict]:
    rows = []
    if engine == "codex":
        raw = json.loads(text)
        items = raw.get("models") if isinstance(raw, dict) else raw
        if not isinstance(items, list):
            raise ValueError
        for item in items:
            if not isinstance(item, dict) or item.get("visibility") != "list":
                continue
            model = item.get("slug")
            if not codex_model(model) or any(row["id"] == model for row in rows):
                continue
            advertised = item.get("supported_reasoning_levels")
            if not isinstance(advertised, list):
                continue
            levels = [opt.get("effort") for opt in advertised if isinstance(opt, dict)]
            possible = EFFORTS[:5] if model.endswith("-luna") else EFFORTS
            rows.append(
                {"id": model, "title": model, "efforts": [e for e in possible if e in levels]}
            )
            if len(rows) == 32:
                break
        return rows
    if engine == "agy":
        offered = {line.split()[0] for line in text.splitlines() if line.strip()}
        for model, (title, levels) in AGY.items():
            found = [e for e in levels if f"{model}-{e}" in offered]
            if found:
                rows.append({"id": model, "title": title, "efforts": found})
        return rows
    if engine == "grok":
        offered = set(re.findall(r"(?m)^\s*[*-]\s+(grok-[\w.-]+)(?:\s|$)", text))
        available = {k: v for k, v in GROK.items() if k in offered}
    else:
        available = CLAUDE
    return [{"id": key, "title": name, "efforts": list(e)} for key, (name, e) in available.items()]


def _check(engine: str, binary: Path, info: dict) -> str:
    prefix = ["--no-auto-update"] if engine == "grok" else []
    code, version = _read(binary, *prefix, "--version")
    match = re.search(r"\b[0-9]{1,4}\.[0-9]{1,4}\.[0-9]{1,6}\b", version)
    if code or not match:
        return "unavailable"
    info["cli_version"] = match[0]
    if engine == "claude":
        code, text = _read(binary, "auth", "status", "--json")
        body = json.loads(text)
        if not isinstance(body, dict) or type(body.get("loggedIn")) is not bool:
            return "unavailable"
        if not body["loggedIn"]:
            return "login_required"
    elif engine == "grok":
        code, text = _read(binary, *prefix, "models")
        if "not logged in" in text.lower():
            return "login_required"
        if "you are logged in" not in text.lower():
            return "unavailable"
    else:
        auth = ("login", "--status") if engine == "agy" else ("login", "status")
        code, _ = _read(binary, *auth)
        if code:
            return "login_required" if code == 1 else "unavailable"
        if engine == "agy":
            code, text = _read(binary, "models", limit=65536)
        else:
            code, text = _read(binary, "debug", "models", limit=4 * 1024 * 1024)
    if code:
        return "unavailable"
    info["choices"] = _listed(engine, text)
    return "ready" if info["choices"] else "unavailable"


def connections(engine: str | None) -> dict[str, Any]:
    if not engine:
        return make_result(
            "engines",
            ok=True,
            message="Installed CLI tools. No account was checked.",
            data={"installed": {k: planners.executable(k) is not None for k in LIVE_ENGINES[1:]}},
        )
    data = {"engine": engine, "version": __version__, "choices": []}
    binary = planners.executable(engine)
    try:
        status = _check(engine, binary, data) if binary else "missing"
    except (OSError, ValueError, RecursionError, planners.PlannerError):
        status = "unavailable"
    data["connection"] = status
    if status != "ready":
        return refusal(
            "engines",
            errors.HOST_FAILURE,
            f"CLI connection check: {status}.",
            "Check installation and login in the selected CLI.",
            retry_safe=False,
            data=data,
        )
    return make_result(
        "engines",
        ok=True,
        message="CLI account and model choices checked. No prompt sent.",
        data=data,
    )
