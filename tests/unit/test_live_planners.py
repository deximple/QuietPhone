"""Offline CLI protocol fixtures. Never launch an installed model or access a mirror."""

import json
import os
import sys
from pathlib import Path
from threading import Event

import pytest
from tests.unit.test_live import ARM, OPEN, stream
from tests.unit.test_voice import voice_home

from quietphone import agy, cli, planners
from quietphone.agy import AgyStream
from quietphone.planners import PlannerError


def program(tmp_path: Path, script: str):
    binary = tmp_path / "external"
    binary.write_text(f"#!{sys.executable}\nimport os,sys,json\n" + script)
    binary.chmod(0o700)
    return binary


def test_agy_session_protocol_and_rate(tmp_path, monkeypatch):
    exe = program(
        tmp_path,
        r"""
assert '--mode' in sys.argv and 'plan' in sys.argv
assert '--input-format' in sys.argv and '--output-format' in sys.argv
assert sys.argv[-1]=='gemini-4-neon-low'
print(json.dumps({'event':'init','conversation_id':'sample','init':{'model':sys.argv[-1]}}),flush=True)
for i, raw in enumerate(sys.stdin, 1):
    msg=json.loads(raw)
    assert msg["event"]=="user" and "Instruction:" in msg["message"]["content"]
    assert not os.listdir(".")
    info={'conversation_id':'sample','state':'DONE','step_type':'agent_response','usage':{'output_tokens':40},'duration_seconds':2.5}
    print(json.dumps({'event':'step_update','step_update':info}))
    result={'conversation_id':'sample','num_turns':i,'status':'SUCCESS','response':['find|시계','open|설정'][i-1]}
    print(json.dumps({'event':'result','result':result}),flush=True)
""",
    )
    monkeypatch.setattr(agy, "executable", lambda _: exe)
    code, rows = stream(
        ["시계 찾아", "시계 어디 있어?", "설정 열어 줘", "멈춰"],
        "--events",
        "--engine",
        "agy",
        "--model",
        "gemini-4-neon-low",
    )
    assert not code and len(rows) == 5
    assert rows[0]["data"]["event"] == "ready"
    assert [r["data"].get("output_tokens_per_second") for r in rows[1:]] == [16, None, 16, None]
    assert not rows[1]["data"]["plan_reused"] and rows[2]["data"]["plan_reused"]
    assert "sample" not in str(rows)


@pytest.mark.parametrize(
    "msg",
    [
        "private text",
        "{}",
        "[]",
        '{"event":"init","init":{}}',
        '{"event":"init","conversation_id":"a","init":{"model":"other"}}',
        '{"event":"result","result":{"status":"FAILED","conversation_id":"a"}}',
        '{"event":"step_update","step_update":{"conversation_id":"a","step_type":"tool"}}',
        '{"event":"result","result":{"status":"SUCCESS","conversation_id":"a","num_turns":2,"response":"home"}}',
    ],
)
def test_malformed_or_untrusted_stream_is_never_forwarded(msg):
    fd, out = os.pipe()
    try:
        os.write(out, (msg + "\n").encode())
        os.close(out)
        client = AgyStream(None, Event())
        client.identity = "a"
        with pytest.raises(PlannerError):
            client._read(fd)
    finally:
        os.close(fd)


def test_unavailable_planner_has_no_fallback(tmp_path, monkeypatch):
    w = voice_home(tmp_path)
    monkeypatch.setattr(agy, "executable", lambda _: None)
    for extra in ([], ["--events"]):
        code, rows = stream(["설정 열어줘"], *OPEN, "--engine", "agy", *extra, world=w)
        assert code and not rows[-1]["retry_safe"]
    assert not w.sent and "ocr_start" not in w.reads


@pytest.mark.parametrize("engine", ["codex", "claude", "grok"])
def test_other_engines(tmp_path, monkeypatch, engine):
    exe = program(
        tmp_path,
        r"""
assert not os.listdir(".")
assert 'Instruction: find Clock' in sys.argv[-1]
assert '--tools' in sys.argv or 'read-only' in sys.argv
print("find|Clock")
""",
    )
    monkeypatch.setattr(planners, "executable", lambda n: exe)
    code, rows = stream(["find Clock", "find Clock", "stop"], "--engine", engine)
    assert not code and rows[1]["data"]["plan_reused"] and len(rows) == 3


def test_no_model_injection_or_path_override(tmp_path, monkeypatch):
    exe = program(tmp_path, 'print("bad")')
    monkeypatch.setenv("PATH", str(tmp_path))
    monkeypatch.setattr(Path, "home", staticmethod(lambda: tmp_path))
    assert planners.executable("../codex") is None and planners.executable("external") is None
    assert planners.executable("quietphone") is None
    folder = tmp_path / ".local/bin"
    folder.mkdir(parents=True)
    (folder / "codex").symlink_to(exe)
    assert planners.executable("codex") == folder / "codex"
    with pytest.raises(PlannerError):
        planners.command("codex", "other", "hello")
    assert stream(["find Clock"], "--engine", "codex")[0] != 0


@pytest.mark.parametrize("body", ['print("a"*1025)', "sys.exit(2)", "import time;time.sleep(60)"])
def test_external_failures(tmp_path, monkeypatch, body):
    exe = program(tmp_path, body)
    monkeypatch.setattr(planners, "executable", lambda _: exe)
    monkeypatch.setattr(planners, "TIMEOUT", 0.5)
    assert stream(["find Clock"], "--engine", "claude")[0]


def test_interrupted_stream_and_metrics(tmp_path, monkeypatch):
    exe = program(tmp_path, "import time;time.sleep(60)")
    monkeypatch.setattr(agy, "executable", lambda _: exe)
    stop = Event()
    client = AgyStream(None, stop)
    client.start()
    stop.set()
    with pytest.raises(PlannerError):
        client.ask("synthetic")
    client.close()
    assert client.process.poll() is not None
    assert agy._rate({}) is None
    assert agy._rate({"duration_seconds": 0, "usage": {"output_tokens": 99}}) is None


def test_cli_requires_complete_lines_and_bounds_requests(tmp_path, monkeypatch, capsys):
    for content, expected in [
        (b"find Clock", 1),
        (b"open Clock\n" * 40, 32),
        (b"\xff\n", 1),
        (b"x" * 257 + b"\n", 1),
    ]:
        path = tmp_path / "input"
        path.write_bytes(content)
        with path.open(encoding="utf-8") as f:
            monkeypatch.setattr(sys, "stdin", f)
            code = cli.main(["live"])
        replies = [json.loads(x) for x in capsys.readouterr().out.splitlines()]
        assert len(replies) == expected and (code == 0) == (expected == 32)


def test_worker_scope_and_unverified_target(tmp_path):
    w = voice_home(tmp_path)
    code, rows = stream(["설정 열어"], *ARM, "--events", "--allow-open", "시계", world=w)
    assert code and rows[0]["data"]["event"] == "ready" and not w.sent
    w.store.clear()
    code, rows = stream(["설정 열어"], *OPEN, "--events", world=w)
    assert code and len(rows) == 1 and not w.sent and "ocr_start" not in w.reads
