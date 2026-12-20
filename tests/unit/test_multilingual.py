"""Generated text and a mock mirror. Neither a device nor real posts are used."""

import io
import json
import sys
from dataclasses import replace

import pytest
from tests.unit import test_chat as kakao

from quietphone.chat_screen import valid_message, valid_name
from quietphone.models import OcrToken
from quietphone.search_screen import valid_app, valid_query

phone = kakao.phone


def test_system_text_keeps_marks_and_real_joiners():
    for text in ("தமிழ்", "العَرَبِيَّة", "किताब", "สวัสดี", "বাংলা", "みんな", "𞤀𞤣𞤤𞤢𞤥", "می\u200cروم"):
        assert valid_app(text) and valid_query(text) and valid_name(text) and valid_message(text)
    for unsafe in (
        "a\u200db",
        "\u093fx",
        "Hi\u202e!",
        "x\ufeffy",
        "a\nb",
        "a\ud800b",
        "ＡＰＰＬＥ ＩＤ",
    ):
        assert not valid_query(unsafe) and not valid_message(unsafe)
    assert not valid_message("test ١٢٣٤٥")


def test_check_is_local_and_never_prints_text(phone, monkeypatch):
    secret = "日本語 हिंदी 👩🏽‍💻"
    monkeypatch.setattr(sys, "stdin", io.StringIO(secret + "\n"))
    seen = list(phone.reads)
    result, code = phone.run("text", "--check-stdin")
    assert code == 0 and result["data"]["utf16_units"] == len(secret.encode("utf-16-le")) // 2
    assert result["delivery"] == "not_attempted" and secret not in str(result)
    assert phone.reads == seen


def test_named_draft_never_selects_the_send_button(phone, monkeypatch):
    text = "नमस्ते दुनिया! 안녕하세요"
    # Older bubbles must not be mistaken for evidence of a send during a draft.
    phone.screen = kakao.results(kakao.PERSON)
    taps = iter(
        [kakao.profile(), kakao.room(outgoing=text), kakao.room(outgoing=text, focused=True)]
    )
    phone.on_tap = lambda w: setattr(w, "screen", next(taps))
    phone.events.on_keys = lambda w: setattr(w, "screen", kakao.room(text=text, outgoing=text))
    monkeypatch.setattr(sys, "stdin", kakao.chat_args(text=text))
    result, code = phone.run("chat", "--draft-stdin")
    assert code == 0 and result["data"]["draft_verified"]
    assert not result["data"]["send_attempted"] and text not in str(result)
    assert [k[-1] for k in phone.events.keys] == [text, text]
    assert phone.kinds == [1, 2] * 3


def field(value="Memo", *, caret=True, extra=()):
    from quietphone.draft import read_field

    w, h = 400, 882
    pixels = bytearray([255, 255, 255, 255]) * (w * h)
    if caret:
        for y in range(289, 312):
            start = 4 * (y * w + 77)
            pixels[start : start + 8] = bytes([0, 122, 255, 255]) * 2
    words = [OcrToken("Journal", 1, 195, 94, 90, 18), OcrToken(value, 1, 105, 293, 65, 18), *extra]
    return read_field(words, pixels, 391, 862)


def request(phone, monkeypatch, body):
    # Preserve frame metadata, like the native recognize_frame adapter.
    phone.platform._services.recognize_frame = lambda *_: phone.screen
    monkeypatch.setattr(
        sys,
        "stdin",
        io.StringIO(json.dumps({"title": "Journal", "placeholder": "Memo", "text": body})),
    )
    return phone.run("text", "--draft-stdin")[0]


@pytest.mark.parametrize("changed", [False, True])
def test_exact_draft_or_stop_after_one_unicode_pair(phone, monkeypatch, changed):
    body = "Please email me こんにちは नमस्ते مرحبا 👩🏽‍💻"
    phone.screen = field()
    phone.events.on_keys = lambda w: setattr(
        w, "screen", field(body + "!" if changed else body, caret=False)
    )
    result = request(phone, monkeypatch, body)
    assert [k[-1] for k in phone.events.keys] == [body, body]
    assert (
        result["ok"] != changed and result["delivery"] == "submitted" and not result["retry_safe"]
    )
    assert result["effect"] == ("unverified" if changed else "verified")
    assert result["data"]["readings"] == 2
    assert body not in str(result) and not phone.records
    assert all(kind == 13 or blank for kind, _, blank in phone.sent)


def test_never_write_to_an_unconfirmed_or_occupied_field(phone, monkeypatch):
    token = OcrToken("Memo", 0.1, 112, 338, 65, 18)
    for screen in (
        field(caret=False),
        field("Old text"),
        field(extra=[token]),
        field(extra=[replace(token, text="암호")]),
        field(extra=[replace(token, text="Email")]),
        field(extra=[replace(token, text="Old", y=294)]),
    ):
        phone.screen = screen
        assert not request(phone, monkeypatch, "Hola")["ok"]
    assert not phone.events.keys and not phone.sent
