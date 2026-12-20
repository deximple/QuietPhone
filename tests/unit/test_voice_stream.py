"""Only final, plain-text phrases. No device access through this protocol."""

import io
import json
import os
import subprocess
import sys

import pytest

from quietphone import cli
from quietphone.config import OBSERVE_MAX_REQUESTS


def run(monkeypatch, capsys, payload, *flags):
    def forbidden():
        pytest.fail("no platform")

    monkeypatch.setattr(cli, "default_platform", forbidden)
    read, write = os.pipe()
    with os.fdopen(write, "wb") as sink:
        sink.write(payload)
    with os.fdopen(read, encoding="utf-8") as source:
        monkeypatch.setattr(sys, "stdin", source)
        code = cli.main(["voice", "--stream", *flags, "--json"])
    captured = capsys.readouterr()
    assert not captured.err
    return code, [json.loads(line) for line in captured.out.splitlines()]


def test_mixed_language_stream_takes_one_plan_per_final_line(monkeypatch, capsys):
    code, rows = run(
        monkeypatch, capsys, "설정이랑 시계 찾아 줘\r\nOpen Clock\n취소\nOpen Settings\n".encode()
    )
    assert not code and len(rows) == 3
    assert [r["data"]["intent"] for r in rows] == ["find", "open", "cancel"]
    assert [r["data"]["labels"] for r in rows] == [["설정", "시계"], ["Clock"], []]
    assert all(r["data"]["preview"] and r["delivery"] == "not_attempted" for r in rows)
    assert all(not r["retry_safe"] and r["command"] == "voice" for r in rows)


@pytest.mark.parametrize(
    "bad, reason",
    [
        (b"private content", "UNSUPPORTED_ACTION"),
        (b'{"execute":true}', "UNSUPPORTED_ACTION"),
        (b"", "UNSUPPORTED_ACTION"),
        (b"x" * 257, "USAGE"),
        (b"\xff", "USAGE"),
        (b"Open Clock\x00", "UNSUPPORTED_ACTION"),
    ],
)
def test_malformed_input_closes_and_discards_tail(monkeypatch, capsys, bad, reason):
    code, rows = run(monkeypatch, capsys, b"Find Clock\n" + bad + b"\nOpen Settings\n")
    assert code and len(rows) == 2
    assert rows[0]["ok"] and rows[1]["code"] == reason
    assert "private content" not in str(rows)
    assert not rows[1]["retry_safe"] and rows[1]["delivery"] == "refused"


@pytest.mark.parametrize(
    "flags",
    [
        ("--execute",),
        ("--allow-open", "Clock"),
        ("--execute", "--allow-open", "Clock"),
        ("--listen",),
        ("--audio", "never.wav"),
        ("--check",),
        ("--stdin",),
    ],
)
def test_stream_never_executes_or_starts_a_recognizer(monkeypatch, capsys, flags):
    monkeypatch.setattr(sys, "stdin", None)
    assert cli.main(["voice", "--stream", *flags, "--json"]) == 2
    assert json.loads(capsys.readouterr().out)["code"] == "USAGE"


def test_preview_limit_closes_without_waiting_for_next_input(monkeypatch, capsys):
    code, rows = run(monkeypatch, capsys, b"Find Clock\n" * (OBSERVE_MAX_REQUESTS + 1))
    assert not code and len(rows) == OBSERVE_MAX_REQUESTS


def test_eof_allows_a_final_line(monkeypatch, capsys):
    assert run(monkeypatch, capsys, b"") == (0, [])
    code, rows = run(monkeypatch, capsys, b"Open Settings")
    assert not code and rows[0]["data"]["intent"] == "open"


@pytest.mark.parametrize("arg", ["--stream", "--stdin"])
def test_text_preview_does_not_load_phone_or_speech_modules(arg):
    script = """
import sys
from quietphone.cli import main
assert main(['voice',sys.argv[1],'--json']) == 0
assert 'quietphone.session' not in sys.modules
assert 'quietphone.checked_read' not in sys.modules
assert not any(k.startswith('quietphone.backends.') for k in sys.modules)
"""
    result = subprocess.run(
        [sys.executable, "-c", script, arg],
        input=b"Find Clock\n",
        capture_output=True,
        timeout=5,
    )
    assert result.returncode == 0 and json.loads(result.stdout)["data"]["preview"]


def test_stream_interrupt_and_broken_output_are_terminal(monkeypatch):
    from quietphone import voice_stream

    def interrupted(*args, **kwargs):
        raise KeyboardInterrupt

    def broken(*args, **kwargs):
        raise BrokenPipeError

    monkeypatch.setattr(voice_stream, "serve", interrupted)
    monkeypatch.setattr(sys, "stdin", io.BytesIO())
    monkeypatch.setattr(sys.stdin, "fileno", lambda: 1)
    assert voice_stream.serve_stdio() == 130
    monkeypatch.setattr(voice_stream, "serve", broken)
    assert voice_stream.serve_stdio() == 1


@pytest.mark.parametrize("ending", [b"\n", b"\r\n"])
def test_exact_byte_limit_excludes_a_complete_terminator(monkeypatch, capsys, ending):
    line = "시계 찾아 줘".encode().ljust(256)
    code, rows = run(monkeypatch, capsys, line + ending + line + b" " + ending)
    assert code == 2 and len(rows) == 2
    assert rows[0]["data"]["labels"] == ["시계"] and rows[1]["code"] == "USAGE"


@pytest.mark.parametrize("ending,valid", [(b"\n", True), (b"", False), (b"x\n", False)])
def test_cr_at_byte_limit_requires_a_following_lf(monkeypatch, ending, valid):
    from quietphone import line_stream

    phrase = b"Find Clock".ljust(256)
    chunks = iter([phrase + b"\r", ending, b""])
    monkeypatch.setattr(line_stream.select, "select", lambda fds, *_: (fds, [], []))
    monkeypatch.setattr(line_stream.os, "read", lambda *a: next(chunks))
    if valid:
        assert list(line_stream.lines(1, limit=256)) == [phrase]
    else:
        with pytest.raises(ValueError):
            list(line_stream.lines(1, limit=256))


def test_broken_output_exits_once_without_shutdown_trace():
    with subprocess.Popen(
        [sys.executable, "-m", "quietphone", "voice", "--stream"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    ) as child:
        assert child.stdout and child.stdin and child.stderr
        child.stdout.close()
        child.stdin.write(b"Find Clock\n")
        child.stdin.close()
        assert child.wait(timeout=6) == 1
        assert child.stderr.read() == b""
