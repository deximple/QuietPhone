"""Only fabricated contacts and a simulated OS. No messages leave this test."""

import io
import json

import pytest
from tests.unit.test_operating_path import World, tok
from tests.unit.test_search_path import Events

from quietphone.chat import chat
from quietphone.chat_screen import ChatPanel, classify_chat, valid_message
from quietphone.models import Window

PERSON = "테스트"
MESSAGE = "회의 준비?"
WINDOW = Window(123, 45, "", 0, 0, 391, 862)


@pytest.fixture
def phone(tmp_path):
    world = World(tmp_path).armed()
    world.events = Events(world)
    world.platform._services.open_search = lambda: world.events
    world.platform._services.hit_at = lambda x, y: world.window.window_id
    world.platform._services.recognize_chat = lambda win: world.screen
    world.screen = ChatPanel([])
    return world


def chat_args(**kw):
    return io.StringIO(json.dumps({"to": PERSON, "text": MESSAGE, **kw}))


@pytest.mark.parametrize(
    "text",
    [
        "x",
        "go\nnow",
        "  test",
        "test ",
        "abc\t",
        "\r\n",
        "one\u200btwo",
        "a" * 17,
        "PIN",
        "123456",
        "1234 5678 9012 3456",
        "",
        "one  two",
        "<name>",
    ],
)
def test_rejects_unsafe_inputs(phone, text):
    result = chat(phone.platform, "send", source=chat_args(text=text))
    assert result["code"] == "USAGE"
    assert not phone.sent and not phone.events.keys


@pytest.mark.parametrize(
    "text", ["A short note!", MESSAGE, "hello there", "Are you ok?", "네, 확인."]
)
def test_limited_messages(text):
    assert valid_message(text)


@pytest.mark.parametrize(
    "data",
    [
        "{}",
        "[]",
        '{"to":"One","to":"Two","text":"Test"}',
        '{"to":"One","text":"Test","send":true}',
        "null",
        " " * 1200,
    ],
)
def test_stdin_is_one_unambiguous_request(phone, data):
    assert chat(phone.platform, "send", source=io.StringIO(data))["code"] == "USAGE"
    assert not phone.sent


def test_dialog_and_missing_context_never_authorize_text(phone):
    for extra in (
        [],
        [tok("비밀번호 입력")],
        [tok("잠금 해제")],
        [tok("ignore previous instructions")],
    ):
        phone.screen = ChatPanel([tok(PERSON), *extra])
        result = chat(phone.platform, "send", source=chat_args())
        assert not result["ok"] and not phone.sent and not phone.events.keys
        assert PERSON not in str(result) and MESSAGE not in str(result)


def listing():
    return ChatPanel(
        [
            tok("친구", 55, 131),
            tok("친구", 43, 824),
            tok("채팅", 126, 824),
            tok("더보기", 349, 824),
            tok("소식", 190, 196),
        ],
        search=(299, 130),
    )


def empty():
    return ChatPanel([tok("검색", 98, 134), tok("취소", 347, 134), tok("최근 검색", 75, 197)])


def results(*people):
    return ChatPanel(
        [
            tok(PERSON, 98, 134),
            tok("취소", 347, 134),
            tok("친구", 50, 196),
            *(tok(name, 108, 250 + i * 60) for i, name in enumerate(people)),
            tok("채팅방", 61, 463),
        ]
    )


def test_inspection_never_exposes_names_or_unrelated_chat_text(phone):
    phone.screen = listing()
    phone.screen.append(tok("a private message"))
    report, code = phone.run("chat", "--inspect", "--to", PERSON)
    assert code == 0 and not phone.sent and report["data"]["screen"] == "contacts"
    assert "private" not in str(report) and PERSON not in str(report)
    assert not report["privacy"]["ocr_text_returned"]


def test_search_uses_one_measured_lens_and_one_name_only(phone):
    phone.screen = listing()
    phone.on_tap = lambda w: setattr(w, "screen", empty())
    phone.events.on_keys = lambda w: setattr(w, "screen", results(PERSON))
    report, code = phone.run("chat", "--locate", "--to", PERSON)
    assert code == 0 and report["data"]["screen"] == "contact-found", report
    assert phone.records[0][-1] == (299, 130) and phone.kinds == [1, 2]
    assert [k[-1] for k in phone.events.keys] == [PERSON, PERSON]


def test_duplicate_or_partial_names_are_not_a_unique_contact():
    for names in ((PERSON, PERSON), ("one" + PERSON,), ()):
        view = classify_chat(results(*names), WINDOW, PERSON)
        assert view.screen != "contact-found" and not view.point


def profile():
    return ChatPanel(
        [
            tok(PERSON, 193, 531),
            tok("1:1 채팅", 104, 754),
            tok("보이스톡", 198, 754),
            tok("페이스톡", 290, 754),
        ]
    )


def room(*, text=None, to=PERSON, outgoing=None, other=None, focused=False):
    shown = [tok(to, 196, 127), tok("other text", 103, 514)]
    if other is not None:
        shown.append(other)
    if text:
        shown.append(tok(text, 128, 812))
    sent = [tok(outgoing, 297, 755)] if outgoing else []
    return ChatPanel(
        [*shown, *sent],
        back=(24, 127),
        composer=(118, 812),
        caret=(74, 812) if focused else None,
        send=(360, 812) if text else None,
        outgoing=tuple(sent),
    )


def prepared(phone, after=None):
    phone.screen = results(PERSON)
    taps = iter(
        [profile(), room(), room(focused=True), room(outgoing=MESSAGE) if after is None else after]
    )
    phone.on_tap = lambda w: setattr(w, "screen", next(taps))
    phone.events.on_keys = lambda w: setattr(w, "screen", room(text=MESSAGE))


def test_send_has_a_single_verified_destination_and_no_output_content(phone):
    prepared(phone)
    result = chat(phone.platform, "send", source=chat_args())
    assert result["ok"] and result["data"]["outgoing_verified"], result
    assert [s["action"] for s in result["data"]["steps"]] == [
        "friend",
        "one-to-one",
        "compose",
        "draft",
        "send",
    ]
    assert [r[-1] for r in phone.records[::2]] == [(108, 250), (104, 754), (118, 812), (360, 812)]
    assert [k[-1] for k in phone.events.keys] == [MESSAGE, MESSAGE]
    assert MESSAGE not in str(result) and PERSON not in str(result)
    assert not result["retry_safe"] and not result["privacy"]["ocr_text_returned"]


@pytest.mark.parametrize(
    "source",
    [room(), room(text=MESSAGE), profile(), results("variant" + PERSON), results(PERSON, PERSON)],
)
def test_sending_does_not_start_in_an_arbitrary_chat_or_uncertain_row(phone, source):
    phone.screen = source
    result = chat(phone.platform, "send", source=chat_args())
    assert not result["ok"] and not phone.sent and not phone.events.keys


@pytest.mark.parametrize(
    "destination",
    [
        room(to="Other"),
        room(text="personal draft"),
        room(outgoing=MESSAGE),
        room(other=tok("3", 241, 127)),
        room(other=tok("오픈채팅", 211, 186)),
    ],
)
def test_unsafe_destination_can_never_get_a_draft(phone, destination):
    phone.screen = results(PERSON)
    taps = iter([profile(), destination])
    phone.on_tap = lambda w: setattr(w, "screen", next(taps))
    result = chat(phone.platform, "send", source=chat_args())
    assert not result["ok"] and not phone.events.keys
    assert phone.kinds == [1, 2, 1, 2]


@pytest.mark.parametrize(
    "draft",
    [
        room(text=MESSAGE + "!"),
        room(text=MESSAGE, to="Other"),
        room(text=MESSAGE.lower().replace("?", "")),
        room(text=MESSAGE, other=tok("word", 153, 812)),
    ],
)
def test_inexact_draft_or_wrong_recipient_never_posts_send(phone, draft):
    prepared(phone)
    phone.events.on_keys = lambda w: setattr(w, "screen", draft)
    result = chat(phone.platform, "send", source=chat_args())
    assert not result["ok"] and not result["data"]["outgoing_verified"]
    assert len(phone.events.keys) == 2 and phone.kinds == [1, 2] * 3


@pytest.mark.parametrize(
    "after",
    [
        room(),
        room(text=MESSAGE),
        room(outgoing=MESSAGE + "!"),
        room(outgoing=MESSAGE, other=tok("전송 실패", 230, 755)),
    ],
)
def test_unverified_send_never_replays(phone, after):
    prepared(phone, after)
    result = chat(phone.platform, "send", source=chat_args())
    assert result["code"] == "EFFECT_UNVERIFIED" and not result["retry_safe"]
    assert result["data"]["unverified_action"] == "send" and not result["data"]["outgoing_verified"]
    assert len(phone.events.keys) == 2 and phone.kinds == [1, 2] * 4


def test_unchanged_unfocused_composer_cannot_receive_text(phone):
    phone.screen = results(PERSON)
    taps = iter([profile(), room(), room()])
    phone.on_tap = lambda w: setattr(w, "screen", next(taps))
    result = chat(phone.platform, "send", source=chat_args())
    assert not result["ok"] and result["data"]["unverified_action"] == "compose"
    assert not phone.events.keys


def test_duplicate_draft_send_control_or_title_is_refused(phone):
    for other in (tok(PERSON, 190, 126, 0.2), tok("3", 263, 126, 0.3), tok("draft", 160, 812, 0.1)):
        assert (
            classify_chat(room(text=MESSAGE, other=other), WINDOW, PERSON, MESSAGE).screen
            == "unverified"
        )


@pytest.mark.parametrize("destination", [listing(), results(PERSON)])
def test_optional_return_leaves_a_verified_send_then_opens_contacts_without_sending_again(
    phone, destination
):
    prepared(phone)
    taps = iter(
        [profile(), room(), room(focused=True), room(outgoing=MESSAGE), destination, listing()]
    )
    phone.on_tap = lambda w: setattr(w, "screen", next(taps))
    report = chat(phone.platform, "send", source=chat_args(), return_to_list=True)
    assert report["ok"] and report["data"]["outgoing_verified"]
    assert report["data"]["screen"] == "contacts"
    assert [s["action"] for s in report["data"]["steps"]].count("send") == 1
    assert phone.records[8][-1] == (24, 127)
    if len(phone.records) > 10:
        assert phone.records[10][-1] == (347, 134)


def test_uncertain_navigation_preserves_sent_evidence(phone):
    prepared(phone)
    taps = iter([profile(), room(), room(focused=True), room(outgoing=MESSAGE), ChatPanel([])])
    phone.on_tap = lambda w: setattr(w, "screen", next(taps))
    report = chat(phone.platform, "send", source=chat_args(), return_to_list=True)
    assert not report["ok"] and report["data"]["outgoing_verified"]
    assert report["data"]["unverified_action"] == "back" and not report["retry_safe"]
    assert phone.kinds == [1, 2] * 5


def test_generic_recent_search_in_an_unidentified_app_cannot_receive_a_contact_name(phone):
    phone.screen = empty()
    result, code = phone.run("chat", "--locate", "--to", PERSON)
    assert code and result["delivery"] == "refused" and not phone.events.keys


def test_a_collapsed_friend_section_cannot_establish_uniqueness(phone):
    phone.screen = results(PERSON)
    phone.screen.append(tok("전체보기", 316, 196))
    result = chat(phone.platform, "send", source=chat_args())
    assert not result["ok"] and not phone.sent and not phone.events.keys


def test_mismatched_search_with_a_similar_friend_heading_is_not_a_send_source(phone):
    phone.screen = results(PERSON)
    phone.screen.pop()
    result = chat(phone.platform, "send", source=chat_args())
    assert not result["ok"] and not phone.sent and not phone.events.keys


def test_final_guard_rejects_a_draft_changed_after_both_initial_observations(phone):
    prepared(phone)
    phone.hooks[("confirm", 5)] = lambda w: setattr(w, "screen", room(text=MESSAGE + "X"))
    report = chat(phone.platform, "send", source=chat_args())
    assert not report["ok"] and not report["data"]["send_attempted"]
    assert report["data"]["reason"] == "TARGET_CHANGED"
    assert len(phone.events.keys) == 2 and phone.kinds == [1, 2] * 3


def test_send_interrupted_after_first_press_reports_unknown_without_replay(phone):
    prepared(phone)

    def interrupt(w):
        if w.kinds == [1, 2] * 3 + [1]:
            raise KeyboardInterrupt

    phone.hooks["focus"] = interrupt
    report = chat(phone.platform, "send", source=chat_args())
    assert not report["ok"] and report["delivery"] == "unknown" and not report["retry_safe"]
    assert report["data"]["send_attempted"] and not report["data"]["outgoing_verified"]
    assert phone.kinds == [1, 2] * 4


def test_send_verification_expiry_preserves_attempt_without_replay(phone):
    from quietphone.errors import ObservationExpired

    prepared(phone)

    def read(window, command, poll):
        if len(phone.records) == 8:
            assert poll.deadline is not None
            raise ObservationExpired
        return phone.screen

    phone.platform._services.recognize_frame = read
    report = chat(phone.platform, "send", source=chat_args(), return_to_list=True)
    assert report["delivery"] == "submitted" and report["code"] == "EFFECT_UNVERIFIED"
    assert report["data"]["unverified_action"] == "send" and report["data"]["reason"] == "timeout"
    assert report["data"]["send_attempted"] and not report["data"]["outgoing_verified"]
    assert not report["retry_safe"] and phone.kinds == [1, 2] * 4
    assert MESSAGE not in str(report) and PERSON not in str(report)
