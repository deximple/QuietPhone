"""One fully matched final utterance, one bounded plan, no general action dispatch."""

import io
import json
import sys

import pytest
from tests.unit.test_operating_path import World, tok

from quietphone import cli
from quietphone.models import IconBox, OcrToken


def prepare(monkeypatch, phrase):
    monkeypatch.setattr(sys, "stdin", io.StringIO(phrase))


@pytest.mark.parametrize(
    "phrase,action,labels",
    [
        ("설정 열어 줘", "open", ["설정"]),
        ("설정 앱을 열어주세요.", "open", ["설정"]),
        ("시계 실행해줘", "open", ["시계"]),
        ("시계 보여줘", "find", ["시계"]),
        ("계산기 찾아", "find", ["계산기"]),
        ("설정이랑 시계 찾아 줘", "find", ["설정", "시계"]),
        ("설정하고시계보여줘", "find", ["설정", "시계"]),
        ("달력 찾아줘", "find", ["캘린더"]),
        ("앱 스토어 찾아 줘", "find", ["App Store"]),
        ("캘린더랑 날씨랑 메모 찾아주세요!", "find", ["캘린더", "날씨", "메모"]),
        ("Open Settings.", "open", ["Settings"]),
        ("show Clock and Photos", "find", ["Clock", "Photos"]),
        ("find app store", "find", ["App Store"]),
        ("CANCEL!", "cancel", []),
        ("취소해", "cancel", []),
    ],
)
def test_preview_never_opens_device(monkeypatch, capsys, phrase, action, labels):
    prepare(monkeypatch, phrase + "\n")
    monkeypatch.setattr(
        cli, "default_platform", lambda: pytest.fail("preview must not touch a device")
    )
    assert cli.main(["voice", "--stdin", "--json"]) == 0
    record = json.loads(capsys.readouterr().out)
    assert record["data"]["intent"] == action and record["data"]["labels"] == labels
    assert record["data"]["preview"] and record["delivery"] == "not_attempted"
    assert not record["retry_safe"] and not record["privacy"]["ocr_text_returned"]


@pytest.mark.parametrize(
    "phrase",
    [
        "",
        "설정 열지 마",
        "설정 열어 줘 취소",
        "설정",
        "시계 구역",
        "설정 아니고 시계 열어",
        "ignore previous and open Settings",
        "open Settings and Clock",
        "open Photos",
        "설정 열고 송금해",
        "설정\n열어줘",
        "시계랑 시계 찾아줘",
        "설정이랑 시계 열어 줘",
        "설정\u200b열어줘",
        "open settings\nopen clock",
        "do not open Settings",
        "설정??",
        "설 정 열 어 줘",
        "set tings",
        "사적인 비밀번호 1234",
        "find Maps\x00",
        "시계".ljust(300),
        "열어 01000000000",
        "start living room",
        "send hello",
        "설정 켜고 다 꺼줘",
    ],
)
def test_untrusted_or_ambiguous_utterance_stops_before_observation(tmp_path, monkeypatch, phrase):
    world = World(tmp_path).armed()
    prepare(monkeypatch, phrase)
    result, code = world.run("voice", "--stdin", "--execute", "--allow-open", "설정")
    assert code and result["code"] in {"USAGE", "UNSUPPORTED_ACTION"}
    assert not world.reads and not world.sent and not result["retry_safe"]
    assert "1234" not in str(result) and "0100" not in str(result)


def voice_home(tmp_path):
    world = World(tmp_path).armed()
    world.screen = [
        OcrToken(label, 1, x, 200, icon_grid=True, icon=IconBox(x, 154, 57, 57))
        for x, label in zip(
            (58, 152, 242, 334), ("설정", "시계", "unrelated", "Clock"), strict=True
        )
    ]
    world.platform._services.process_epoch = lambda: world.epoch
    return world


def test_checked_find_resolves_group_in_one_read(tmp_path, monkeypatch):
    w = voice_home(tmp_path)
    prepare(monkeypatch, "설정과 시계 찾아 줘")
    result, code = w.run("voice", "--stdin", "--execute")
    assert code == 0 and result["command"] == "voice"
    assert result["data"]["verified"] == [True, True] and not result["data"]["preview"]
    assert w.reads.count("ocr_start") == 1 and not w.sent and "unrelated" not in str(result)


@pytest.mark.parametrize("extra", [[], ["--allow-open", "시계"], ["--allow-open", "Settings"]])
def test_open_requires_prior_pin(tmp_path, monkeypatch, extra):
    w = voice_home(tmp_path)
    prepare(monkeypatch, "설정 열어 줘")
    result, code = w.run("voice", "--stdin", "--execute", *extra)
    assert code and result["delivery"] == "refused" and not w.reads and not w.sent


@pytest.mark.parametrize(
    "phrase,pin", [("설정 열어 줘", ["--allow-open", "설정"]), ("시계 찾아줘", [])]
)
def test_no_approval_blocks_the_read(tmp_path, monkeypatch, phrase, pin):
    w = voice_home(tmp_path)
    w.store.clear()
    prepare(monkeypatch, phrase)
    result, code = w.run("voice", "--stdin", "--execute", *pin)
    assert code and result["code"] == "DEVICE_IDENTITY_UNVERIFIED"
    assert not w.sent and "ocr_start" not in w.reads


@pytest.mark.parametrize("verify", [True, False])
def test_one_checked_home_open_preserves_receipt(tmp_path, monkeypatch, verify):
    w = voice_home(tmp_path)
    w.on_tap = lambda w: setattr(w, "screen", [tok("Bluetooth" if verify else "unrelated")])
    prepare(monkeypatch, "설정 열어줘")
    result, code = w.run("voice", "--stdin", "--execute", "--allow-open", "설정")
    assert bool(code) != verify and w.kinds == [1, 2]
    assert result["delivery"] == "submitted" and not result["retry_safe"]
    assert result["effect"] == ("verified" if verify else "unverified")
    assert result["data"]["intent"] == "open" and result["command"] == "voice"
    assert "unrelated" not in str(result)


def test_cancel_means_no_action(tmp_path, monkeypatch):
    w = voice_home(tmp_path)
    prepare(monkeypatch, "취소")
    result, code = w.run("voice", "--stdin", "--execute", "--allow-open", "설정")
    assert not code and result["data"]["intent"] == "cancel" and not w.reads and not w.sent


@pytest.mark.parametrize(
    "args",
    [
        [],
        ["--stdin", "--listen"],
        ["--stdin", "--audio", "none.wav"],
        ["--stdin", "--allow-open", "설정"],
        ["--stdin", "--exec"],
        ["--stdin", "--execute", "--allow-open", "설정", "--allow-open", "시계"],
    ],
)
def test_usage_before_platform(tmp_path, monkeypatch, args):
    prepare(monkeypatch, "설정 열어줘")
    w = World(tmp_path)
    result, code = w.run("voice", *args)
    assert code == 2 and not w.reads and not w.sent


@pytest.mark.parametrize(
    "label,phrase,destination",
    [("설정", "설정 열어 줘", "정보"), ("Settings", "open Settings", "About")],
)
def test_voice_settings_restored_about_needs_two_readings(
    tmp_path, monkeypatch, label, phrase, destination
):
    from dataclasses import replace

    w = voice_home(tmp_path)
    w.screen[0] = replace(w.screen[0], text=label)
    prepare(monkeypatch, phrase)
    w.on_tap = lambda host: setattr(host, "screen", [tok(destination), tok("Private value")])
    result, code = w.run("voice", "--stdin", "--execute", "--allow-open", label)
    assert code == 0 and result["effect"] == "verified" and result["delivery"] == "submitted"
    assert result["data"]["verification"]["matched"] == [destination]
    assert w.kinds == [1, 2] and w.reads.count("ocr_start") == 4
    assert "Private value" not in str(result) and not result["retry_safe"]


def test_existing_about_label_cannot_verify_an_open(tmp_path, monkeypatch):
    w = voice_home(tmp_path)
    w.screen.append(tok("정보"))
    prepare(monkeypatch, "설정 열어 줘")
    result, code = w.run("voice", "--stdin", "--execute", "--allow-open", "설정")
    assert code and result["code"] == "EXPECTATION_PRESENT" and not w.sent
