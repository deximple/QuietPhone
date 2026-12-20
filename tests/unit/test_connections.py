"""Offline account and model discovery. No user's CLI or account is consulted."""

import json

import pytest
from tests.unit.test_live import stream
from tests.unit.test_live_planners import program

from quietphone import cli, planners
from quietphone.agy import AgyStream


def probe(capsys, engine):
    status = cli.main(["engines", "--check", engine, "--json"])
    raw = capsys.readouterr().out
    assert not any(secret in raw for secret in ["example.com", "private-value", "ignored-model"])
    return status, json.loads(raw)["data"]


def test_agy_limits_choices_to_account_models(capsys, monkeypatch, tmp_path):
    exe = program(
        tmp_path,
        r"""
assert not os.listdir('.')
if '--version' in sys.argv:print('1.6.1')
elif sys.argv[1:] == ['login', '--status']:print('user@example.com')
elif sys.argv[1:] == ['models']:
 print('gemini-4-neon-low\tGemini Neon (Low)')
 print('gemini-4-neon-high\tGemini Neon (High)')
 print('gemini-4-carbon-xhigh\tignored-model')
 print('ignored-model')
else:sys.exit(2)
""",
    )
    monkeypatch.setattr(planners, "executable", lambda _: exe)
    code, data = probe(capsys, "agy")
    assert not code and data["connection"] == "ready" and data["cli_version"] == "1.6.1"
    assert data["choices"] == [
        {"id": "gemini-4-neon", "title": "Gemini Neon", "efforts": ["low", "high"]}
    ]


@pytest.mark.parametrize(
    "engine,output,expected,levels",
    [
        (
            "claude",
            '{"loggedIn":true,"account":"private-value"}',
            "sonnet",
            ["low", "medium", "high", "xhigh", "max"],
        ),
        (
            "codex",
            '{"models":[{"slug":"gpt-6.3-astra","visibility":"list","supported_reasoning_levels":[{"effort":"high"},{"effort":"ultra"}]},{"slug":"gpt-reserve","visibility":"hide"},{"slug":"--ignored-model","visibility":"list"}]}',
            "gpt-6.3-astra",
            ["high", "ultra"],
        ),
        (
            "grok",
            "You are logged in with grok.com.\nAvailable models:\n  * grok-4.5 (default)\n  - ignored-model",
            "grok-4.5",
            ["low", "medium", "high"],
        ),
    ],
)
def test_provider_metadata(capsys, monkeypatch, tmp_path, engine, output, expected, levels):
    exe = program(
        tmp_path,
        f"""
if '--version' in sys.argv:print('CLI 1.2.3')
elif 'login' in sys.argv and 'status' in sys.argv:print('private-value', file=sys.stderr)
else:print({output!r})
""",
    )
    monkeypatch.setattr(planners, "executable", lambda _: exe)
    code, data = probe(capsys, engine)
    assert not code and data["connection"] == "ready"
    assert [row["efforts"] for row in data["choices"] if row["id"] == expected] == [levels]
    assert "gpt-reserve" not in str(data)


@pytest.mark.parametrize(
    "engine,script,status",
    [
        ("agy", 'print("private-value");sys.exit(1)', "login_required"),
        ("claude", 'print(json.dumps({"loggedIn":False}));sys.exit(1)', "login_required"),
        ("codex", "sys.exit(1)", "login_required"),
        ("claude", 'print("private-value")', "unavailable"),
        ("grok", 'print("private-value")', "unavailable"),
        ("agy", 'print("a" * 200000)', "unavailable"),
        ("codex", 'print("[]")', "unavailable"),
    ],
)
def test_not_connected_is_not_reported_as_ready(
    capsys, monkeypatch, tmp_path, engine, script, status
):
    exe = program(tmp_path, "if '--version' in sys.argv: print('1.2.3');sys.exit(0)\n" + script)
    monkeypatch.setattr(planners, "executable", lambda _: exe)
    code, data = probe(capsys, engine)
    assert code and data["connection"] == status and not data["choices"]


def test_missing_cli_and_inventory_are_local(capsys, monkeypatch):
    monkeypatch.setattr(planners, "executable", lambda _: None)
    monkeypatch.setattr(cli, "default_platform", lambda: pytest.fail("no device"))
    assert cli.main(["engines", "--json"]) == 0
    assert not json.loads(capsys.readouterr().out)["data"]["installed"]["agy"]
    code, data = probe(capsys, "claude")
    assert code and data["connection"] == "missing"


@pytest.mark.parametrize(
    "engine,model,effort,options",
    [
        ("claude", "opus", "high", ["--model", "opus", "--effort", "high"]),
        (
            "codex",
            "gpt-6.3-astra",
            "ultra",
            ["--model", "gpt-6.3-astra", "-c", 'model_reasoning_effort="ultra"'],
        ),
        ("grok", "grok-4.7", "low", ["--model", "grok-4.7", "--reasoning-effort", "low"]),
    ],
)
def test_worker_uses_chosen_model_and_effort(tmp_path, monkeypatch, engine, model, effort, options):
    exe = program(
        tmp_path,
        f"""
for flag, value in zip({options!r}[::2], {options!r}[1::2]):
 assert sys.argv[sys.argv.index(flag)+1] == value
assert 'Instruction: find Clock' in sys.argv[-1]
assert '--tools' in sys.argv or 'read-only' in sys.argv
print('find|Clock')
""",
    )
    monkeypatch.setattr(planners, "executable", lambda _: exe)
    code, rows = stream(
        ["find Clock"], "--events", "--engine", engine, "--model", model, "--effort", effort
    )
    assert not code and len(rows) == 2
    for row in rows:
        assert row["data"]["model"] == model and row["data"]["effort"] == effort


def test_agy_resolves_effort_to_exact_variant(monkeypatch):
    monkeypatch.setattr(AgyStream, "start", lambda self: None)
    seen = []

    def ask(self, prompt):
        seen.append(self.model)
        return "find|Clock"

    monkeypatch.setattr(AgyStream, "ask", ask)
    code, rows = stream(
        ["find Clock"],
        "--events",
        "--engine",
        "agy",
        "--model",
        "gemini-helium",
        "--effort",
        "xhigh",
    )
    assert not code and seen == ["gemini-helium-xhigh"]
    assert rows[0]["data"]["model"] == "gemini-helium-xhigh"
    assert rows[1]["data"]["effort"] == "xhigh"


@pytest.mark.parametrize(
    "options",
    [
        ["--engine", "grok", "--model", "grok-4.5", "--effort", "xhigh"],
        ["--engine", "grok", "--model", "grok-4.7-build-fast", "--effort", "high"],
        ["--engine", "agy", "--model", "gemini-4-carbon", "--effort", "xhigh"],
        ["--engine", "agy", "--model", "gemini-helium-low", "--effort", "medium"],
        ["--engine", "claude", "--model", "grok-4.7"],
        ["--engine", "codex", "--model", "gpt-6.3-astra\n-c"],
        ["--engine", "codex", "--model", "gpt-6.3-astra", "--effort", "bogus"],
        ["--engine", "claude", "--effort", "low"],
        ["--engine", "claude", "--model", "opus", "--model", "opus"],
        ["--engine", "agy", "--effort", "low", "--effort", "low"],
        ["--engine", "quietphone", "--effort", "high"],
    ],
)
def test_invalid_combinations_cannot_start_a_worker(capsys, monkeypatch, options):
    monkeypatch.setattr(planners, "executable", lambda _: pytest.fail("no provider launch"))
    monkeypatch.setattr(cli, "default_platform", lambda: pytest.fail("no device"))
    assert cli.main(["live", "--events", "--json", *options]) == 2
    assert json.loads(capsys.readouterr().out)["code"] == "USAGE"


def test_plain_output_shows_only_the_listing(monkeypatch, capsys, tmp_path):
    exe = program(
        tmp_path,
        """if '--version' in sys.argv: print('1.6.1')
elif 'models' in sys.argv: print('gemini-helium-high\\tprivate-value')
else: print('private-value')""",
    )
    monkeypatch.setattr(planners, "executable", lambda _: exe)
    assert cli.main(["engines", "--check", "agy"]) == 0
    text = capsys.readouterr().out
    assert "gemini-helium" in text and "high" in text and "private-value" not in text
    assert cli.main(["engines"]) == 0
    assert "agy" in capsys.readouterr().out


def test_ready_receipt_cannot_leak_untrusted_model_choices(monkeypatch, tmp_path, capsys):
    exe = program(
        tmp_path,
        """if '--version' in sys.argv: print('0.169.0')
elif 'login' in sys.argv: pass
else:
 print(json.dumps({'models':[
  {'slug':'gpt-6.3-astra','visibility':'list','supported_reasoning_levels':[{'effort':'low'}, {'effort':'--ignored-model'}]},
  {'slug':'gpt-6.3-astra','visibility':'list','supported_reasoning_levels':[{'effort':'high'}]},
  {'slug':'gpt-6-luna','visibility':'list','supported_reasoning_levels':[{'effort':'ultra'},{'effort':'max'}]},
  {'slug':'../../ignored-model','visibility':'list','supported_reasoning_levels':[]},
 ]}))""",
    )
    monkeypatch.setattr(planners, "executable", lambda _: exe)
    code, data = probe(capsys, "codex")
    assert not code
    assert [(row["id"], row["efforts"]) for row in data["choices"]] == [
        ("gpt-6.3-astra", ["low"]),
        ("gpt-6-luna", ["max"]),
    ]


def test_reject_mismatched_app_wheel(tmp_path):
    from zipfile import ZipFile

    from scripts.build_mac_app import embed_wheel

    with pytest.raises(SystemExit):
        embed_wheel(tmp_path / "older.whl", tmp_path, "0.13.0")
    stale = tmp_path / "quietphone-0.13.0-py3-none-any.whl"
    with ZipFile(stale, "w") as wheel:
        wheel.writestr("quietphone/__init__.py", b"older")
    with pytest.raises(SystemExit):
        embed_wheel(stale, tmp_path, "0.13.0")
