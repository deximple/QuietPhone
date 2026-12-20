"""Synthetic audio and injected process output only. No microphone or device calls."""

import json
import os
import subprocess
import wave
from pathlib import Path

import pytest
from tests.unit.test_operating_path import World

from quietphone import cli
from quietphone.backends import speech


def clip(path, *, rate=16000, length=16000, channels=1):
    with wave.open(str(path), "wb") as out:
        out.setparams((channels, 2, rate, 0, "NONE", "NONE"))
        out.writeframes(bytes(length * 2 * channels))
    return path


def fake(monkeypatch, answer):
    calls = []

    def run(cmd, **kwargs):
        calls.append((cmd, kwargs))
        out = answer if isinstance(answer, bytes) else json.dumps(answer).encode()
        return subprocess.CompletedProcess(cmd, 0, out, b"secret")

    monkeypatch.setattr(speech, "_binary", lambda: Path("/safe/reader"))
    monkeypatch.setattr(speech.subprocess, "run", run)
    return calls


def reply(phrase):
    return {
        "phrase": phrase,
        "confidence": 0.95,
        "prepare_ms": 12,
        "finish_ms": 9,
        "repair_ms": 0,
        "alternative": "",
    }


def test_wave_goes_by_pipe_and_never_echoes_source(monkeypatch, tmp_path):
    w = World(tmp_path)
    calls = fake(monkeypatch, reply("설정 앱 열어줘"))
    sample = clip(tmp_path / "private.wav")
    report, code = w.run("voice", "--audio", str(sample))
    assert not code and not w.reads and not w.sent
    assert len(calls) == 1 and calls[0][1]["input"] == bytes(32000)
    assert "private" not in str(calls[0][0]) and str(sample) not in str(report)
    assert "열어줘" not in str(report)
    assert report["data"]["voice_ms"]["finish"] == 9


@pytest.mark.parametrize(
    "bad",
    [
        "oversize",
        "missing",
        "fifo",
        "link",
        "duration",
        "stereo",
        "bad_rate",
        "notwave",
        "truncated",
    ],
)
def test_unsafe_audio_refused_before_worker(monkeypatch, tmp_path, bad):
    calls = fake(monkeypatch, reply("시계 열어"))
    p = tmp_path / "secret.wav"
    if bad == "oversize":
        p.write_bytes(b"x" * 1048577)
    if bad == "link":
        p.symlink_to(clip(tmp_path / "file.wav"))
    if bad == "fifo":
        os.mkfifo(p)
    if bad == "notwave":
        p.write_bytes(b"secret")
    if bad == "truncated":
        clip(p)
        p.write_bytes(p.read_bytes()[:-2])
    if bad == "duration":
        clip(p, length=16000 * 9)
    if bad == "stereo":
        clip(p, channels=2)
    if bad == "bad_rate":
        clip(p, rate=8000)
    w = World(tmp_path)
    report, code = w.run("voice", "--audio", str(p))
    assert code and not calls and not w.reads and "secret" not in str(report)


@pytest.mark.parametrize(
    "answer",
    [
        b"",
        b"oops",
        b"[]",
        b"private" * 5000,
        {},
        {"phrase": 123},
        dict(reply("설정 열어"), confidence=True),
        dict(reply("설정 열어"), finish_ms=float("inf")),
        dict(reply("설정 열어"), phrase="X" * 300),
    ],
)
def test_worker_cannot_inject_an_action(monkeypatch, tmp_path, answer):
    fake(monkeypatch, answer)
    w = World(tmp_path)
    report, code = w.run("voice", "--audio", str(clip(tmp_path / "sample.wav")))
    assert code and not w.reads and "private" not in str(report)


def test_secondary_decoding_only_accepts_read_preview(monkeypatch, tmp_path):
    w = World(tmp_path)
    target = clip(tmp_path / "clip.wav")
    for alternative, expected in [("시계 보여 줘", True), ("시계 열어줘", False)]:
        fake(monkeypatch, dict(reply("시계"), alternative=alternative, repair_ms=100))
        report, code = w.run("voice", "--audio", str(target))
        assert (code == 0) == expected and not w.reads and not w.sent
        if expected:
            assert report["data"]["intent"] == "find" and report["data"]["repaired"]


def test_no_secondary_after_cancel(monkeypatch, tmp_path):
    w = World(tmp_path)
    fake(monkeypatch, dict(reply("취소"), alternative="시계 찾아줘"))
    report, code = w.run("voice", "--audio", str(clip(tmp_path / "clip.wav")))
    assert not code and report["data"]["intent"] == "cancel" and not w.reads


def test_recording_and_check_flags_cannot_acquire_a_device(monkeypatch, tmp_path):
    calls = fake(monkeypatch, reply("시계 열어줘"))
    for source in (["--check"], ["--audio", "some.wav"]):
        w = World(tmp_path)
        report, code = w.run("voice", *source, "--execute", "--allow-open", "시계")
        assert code == 2 and not w.reads and not calls and not w.sent


def test_no_microphone_during_check(monkeypatch, tmp_path):
    calls = fake(monkeypatch, {"ready": True})
    w = World(tmp_path)
    report, code = w.run("voice", "--check", "--language", "en")
    assert not code and report["data"]["ready"] and not w.reads
    assert calls[0][0][1:] == ["check", "en"]


def test_low_confidence_audio_never_posts(monkeypatch, tmp_path):
    calls = fake(monkeypatch, dict(reply("설정 열어줘"), confidence=0.42))
    w = World(tmp_path).armed()
    report, code = w.run("voice", "--listen", "--execute", "--allow-open", "설정")
    assert code and not w.reads and not w.sent and len(calls) == 1


def test_audio_previews_do_not_need_desktop(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(cli, "default_platform", lambda: pytest.fail("no desktop"))
    fake(monkeypatch, reply("open settings"))
    assert (
        cli.main(
            ["voice", "--audio", str(clip(tmp_path / "test.wav")), "--language", "en", "--json"]
        )
        == 0
    )
    assert json.loads(capsys.readouterr().out)["data"]["preview"]


def test_voice_cache_is_private_and_refuses_links(monkeypatch, tmp_path):
    root = tmp_path / "cache"
    speech._ensure_private(root)
    assert root.stat().st_mode & 0o777 == 0o700
    other = tmp_path / "other"
    other.symlink_to(root)
    with pytest.raises(speech.SpeechError):
        speech._ensure_private(other)
    root.chmod(0o755)
    with pytest.raises(speech.SpeechError):
        speech._ensure_private(root)


def test_interrupted_voice_never_executes(monkeypatch, tmp_path):
    def stop(*args, **kwargs):
        raise KeyboardInterrupt

    monkeypatch.setattr(speech, "_binary", stop)
    w = World(tmp_path).armed()
    report, code = w.run("voice", "--listen", "--execute", "--allow-open", "시계")
    assert code and not w.reads and not w.sent


@pytest.mark.parametrize(
    "result,expected",
    [
        (20, "HOST_FAILURE"),
        (21, "PERMISSION_REQUIRED"),
        (22, "UNSUPPORTED_ACTION"),
        (23, "HOST_FAILURE"),
    ],
)
def test_helper_failure_drops_speech_before_dispatch(tmp_path, monkeypatch, result, expected):
    monkeypatch.setattr(speech, "_binary", lambda: Path("helper"))
    monkeypatch.setattr(
        speech.subprocess,
        "run",
        lambda cmd, **kw: subprocess.CompletedProcess(cmd, result, b"secret", b"private"),
    )
    world = World(tmp_path)
    report, code = world.run("voice", "--listen", "--execute", "--allow-open", "Clock")
    assert code and report["code"] == expected and not world.reads and not world.sent
    assert "secret" not in str(report) and "private" not in str(report)


def test_cached_helper_is_private_reused_and_never_follows_links(monkeypatch, tmp_path):
    (tmp_path / "Library" / "Caches").mkdir(parents=True)
    monkeypatch.setattr(speech.sys, "platform", "darwin")
    monkeypatch.setattr(speech.platform, "mac_ver", lambda: ("26.0", "", ""))
    monkeypatch.setattr(speech.platform, "machine", lambda: "arm64")
    monkeypatch.setattr(speech.Path, "home", lambda: tmp_path)
    calls = []

    def install(cmd, **kw):
        calls.append(cmd[0])
        if cmd[0] == "/usr/bin/swiftc":
            assert b"NSMicrophoneUsageDescription" in Path(cmd[-3]).read_bytes()
            Path(cmd[-1]).write_bytes(b"stand-in")
        return subprocess.CompletedProcess(cmd, 0)

    monkeypatch.setattr(speech.subprocess, "run", install)
    binary = speech._binary()
    assert binary == speech._binary() and binary.stat().st_mode & 0o777 == 0o500
    assert calls == ["/usr/bin/xcode-select", "/usr/bin/swiftc"]
    binary.unlink()
    binary.symlink_to(tmp_path / "nonexistent")
    with pytest.raises(speech.SpeechError):
        speech._binary()


def test_unsupported_speech_host_never_opens_phone(monkeypatch, tmp_path):
    monkeypatch.setattr(speech.sys, "platform", "linux")
    world = World(tmp_path)
    report, code = world.run("voice", "--check")
    assert code and report["code"] == "UNSUPPORTED_OS" and not world.reads and not world.sent


def test_uncertain_group_cannot_silently_shrink_before_execution(monkeypatch, tmp_path):
    calls = fake(monkeypatch, dict(reply("계산기 찾아줘"), confidence=0.5))
    w = World(tmp_path).armed()
    report, code = w.run("voice", "--listen", "--execute")
    assert code and report["code"] == "UNSUPPORTED_ACTION"
    assert not w.reads and not w.sent and len(calls) == 1
    assert not report["retry_safe"] and "계산기" not in str(report)
    assert "preview" not in calls[0][0]


def test_uncertain_preview_marks_the_result(monkeypatch, tmp_path):
    fake(monkeypatch, dict(reply("시계 보여줘"), confidence=0.59))
    w = World(tmp_path)
    report, code = w.run("voice", "--listen")
    assert not code and report["data"]["uncertain"] and report["data"]["preview"]
    assert not w.reads and not w.sent


def test_low_confidence_cancel_always_stops(monkeypatch, tmp_path):
    fake(monkeypatch, dict(reply("취소"), confidence=0))
    w = World(tmp_path).armed()
    report, code = w.run("voice", "--listen", "--execute", "--allow-open", "설정")
    assert not code and not w.reads and not w.sent
    assert report["data"]["intent"] == "cancel" and report["delivery"] == "not_attempted"


def test_live_timing_is_numeric_and_does_not_include_transcript(monkeypatch, tmp_path):
    w = World(tmp_path)
    fake(monkeypatch, dict(reply("시계 찾아 줘"), audio_ms=850, silence_ms=404, tail_ms=466.1))
    result, code = w.run("voice", "--listen")
    assert not code and not w.sent and not w.reads
    times = result["data"]["voice_ms"]
    assert (times["audio"], times["silence"], times["tail"]) == (850, 404, 466.1)
    assert "찾아 줘" not in str(result)


@pytest.mark.parametrize(
    "bad",
    [
        {"tail_ms": None},
        {"tail_ms": -1},
        {"silence_ms": 399},
        {"audio_ms": 8001},
        {"silence_ms": 1900},
        {"audio_ms": True},
        {"tail_ms": float("nan")},
        {"audio_ms": "ignored"},
    ],
)
def test_invalid_end_timing_blocks_execution(monkeypatch, tmp_path, bad):
    w = World(tmp_path).armed()
    data = dict(reply("시계 열어 줘"), audio_ms=1600, silence_ms=420, tail_ms=501)
    fake(monkeypatch, {**data, **bad})
    result, code = w.run("voice", "--listen", "--execute", "--allow-open", "시계")
    assert code and result["code"] == "HOST_FAILURE" and not w.reads and not w.sent


@pytest.mark.parametrize(
    "first,second,confidence,labels,repaired",
    [
        ("계산기 찾아줘", "설정 하고 계산기 찾아줘", 0.49, ["설정", "계산기"], True),
        ("시계랑 지도 보여", "날씨랑 시계랑 지도 보여", 0.59, ["날씨", "시계", "지도"], True),
        ("시계 보여", "날씨랑 시계 보여", 0.6, ["시계"], False),
        ("시계 보여", "날씨랑 지도 보여", 0.59, ["시계"], False),
        ("시계 보여", "시계랑 날씨 보여", 0.59, ["시계"], False),
        ("시계 보여", "설정 열어 줘", 0.59, ["시계"], False),
        ("시계 보여", "시계랑 시계 보여", 0.5, ["시계"], False),
        ("시계랑 지도 보여", "설정이랑 지도랑 시계 보여", 0.5, ["시계", "지도"], False),
    ],
)
def test_korean_preview_can_recover_a_missing_prefix_only(
    monkeypatch, tmp_path, first, second, confidence, labels, repaired
):
    calls = fake(monkeypatch, dict(reply(first), confidence=confidence, alternative=second))
    world = World(tmp_path)
    result, code = world.run("voice", "--audio", str(clip(tmp_path / "clip.wav")))
    assert code == 0 and result["data"]["preview"] and not world.reads and not world.sent
    assert result["data"]["intent"] == "find" and result["data"]["labels"] == labels
    assert bool(result["data"].get("repaired")) == repaired
    assert bool(result["data"].get("uncertain")) == (confidence < 0.60)
    assert len(calls) == 1 and not result["retry_safe"]


@pytest.mark.parametrize(
    "first", ["설정 찾지 마", "취소해 줘 아니", "열어줘 아니 시계", "시계 실행 중지", "그만해 줘"]
)
def test_preview_never_repairs_stop_negation_or_open(monkeypatch, tmp_path, first):
    fake(monkeypatch, dict(reply(first), confidence=0.25, alternative="시계 찾아줘"))
    world = World(tmp_path)
    result, code = world.run("voice", "--audio", str(clip(tmp_path / "clip.wav")))
    assert code and result["code"] == "UNSUPPORTED_ACTION"
    assert not world.reads and not world.sent


def test_second_read_cannot_authorize_even_a_find(monkeypatch, tmp_path):
    calls = fake(
        monkeypatch,
        dict(reply("계산기 찾아줘"), confidence=0.49, alternative="설정하고 계산기 찾아줘"),
    )
    world = World(tmp_path).armed()
    result, code = world.run("voice", "--listen", "--execute")
    assert code and result["code"] == "UNSUPPORTED_ACTION"
    assert not world.reads and not world.sent and "preview" not in calls[0][0]
