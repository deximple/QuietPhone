"""Drive the real CLI and guarded posting path with invented phone screens and a fake OS."""

import json
import unicodedata
from dataclasses import replace

import pytest
from tests.unit.test_operating_path import MIRROR_PID, MIRROR_WID, World, busy_mac, tok

from quietphone.models import IconBox


def home():
    return [
        replace(tok(name, x, 170), icon_grid=True, icon=IconBox(x, 128, 60, 60))
        for name, x in zip(("Notes", "Messages", "Maps", "Clock"), (60, 153, 247, 340), strict=True)
    ]


def inbox():
    return [
        tok("메시지", 66, 110),
        tok("편집", 47, 71),
        tok("검색", 74, 806),
        tok("Unrelated text", 127, 251),
    ]


def empty():
    return [
        tok("대화", 88, 290),
        tok("최근 검색", 74, 110),
        tok("취소", 350, 806),
        tok("검색", 74, 806),
    ]


def results(*lines, query="회의"):
    return [
        tok("메시지", 62, 110),
        tok("취소", 350, 806),
        tok(query, 74, 806),
        *(tok(s, 146, y) for s, y in lines),
    ]


class Events:
    def __init__(self, world):
        self.world = world
        self.keys = []
        self.wheels = []
        self.on_keys = None
        self.on_wheel = None

    def keyboard(self, key, down, command, text):
        return (key, down, command, text)

    def post_key(self, pid, event):
        self.keys.append((pid, *event))
        self.world._read("key")
        if not event[1] and event[0] in (0, 55) and self.on_keys:
            self.on_keys(self.world)

    def wheel(self, x, y):
        return (x, y)

    def post_wheel(self, event):
        self.wheels.append(event)
        self.world._read("wheel")
        if len(self.wheels) % 2 == 0 and self.on_wheel:
            self.on_wheel(self.world)


@pytest.fixture
def phone(tmp_path):
    world = World(tmp_path).armed()
    world.events = Events(world)
    world.platform._services.open_search = lambda: world.events
    world.platform._services.hit_at = lambda x, y: MIRROR_WID
    world.screen = empty()
    return world


@pytest.mark.parametrize(
    "args",
    [
        (),
        ("--text", "x"),
        ("--text", "abc\r\n"),
        ("--text", "\tABC"),
        ("--text", "a\u200db"),
        ("--text", "a" * 17),
        ("--text", "회의", "--text", "오늘"),
        ("--text", "Search"),
        ("--text", "test", "--results", "test"),
        ("--text", "abc", "--pages", "-1"),
        ("--results", "test", "--pages", "51"),
        ("--inspect", "--pages", "1"),
        ("--inspect", "--snippets"),
        ("--home-from", "x"),
        ("--home-from", "test", "--text", "test"),
    ],
)
def test_bad_requests_do_not_read_or_post(phone, args):
    report, code = phone.run("search", *args)
    assert code == 2 and report["code"] == "USAGE"
    assert "ocr_start" not in phone.reads and not phone.events.keys and not phone.sent


@pytest.mark.parametrize(
    "arrange,reason",
    [
        (lambda w: w.store.clear(), "DEVICE_IDENTITY_UNVERIFIED"),
        (lambda w: setattr(w, "confirm", lambda _: "unavailable"), "DEVICE_IDENTITY_UNVERIFIED"),
        (lambda w: setattr(w, "visible", False), "ACTIVITY_UNKNOWN"),
        (lambda w: setattr(w, "hit", MIRROR_WID), "HUMAN_ACTIVE"),
        (lambda w: setattr(w, "hit", None), "ACTIVITY_UNKNOWN"),
        (lambda w: setattr(w, "focus", replace(w.focus, keyboard_pid=MIRROR_PID)), "FOCUS_CHANGED"),
        (lambda w: setattr(w, "screen", [*empty(), tok("Passcode")]), "SENSITIVE_SCREEN"),
        (
            lambda w: setattr(w, "screen", [*empty(), tok("Connection lost")]),
            "MIRROR_NOT_CONNECTED",
        ),
        (lambda w: setattr(w, "screen", [tok("검색", 74, 806)]), "TARGET_UNVERIFIED"),
        (lambda w: setattr(w, "screen", [*empty(), tok("iMessage")]), "TARGET_UNVERIFIED"),
        (
            lambda w: setattr(w, "screen", [*empty(), tok("검색", 133, 433, 0.2)]),
            "TARGET_UNVERIFIED",
        ),
        (lambda w: setattr(w, "screen", results(("회의", 318))), "TARGET_UNVERIFIED"),
    ],
)
def test_fail_closed_before_typing(phone, arrange, reason):
    arrange(phone)
    report, code = phone.run("search", "--text", "회의")
    assert code and report["code"] == reason and report["delivery"] == "refused", report
    assert not phone.events.keys and not phone.sent


def test_home_requires_confirmed_source_and_a_new_measured_grid(phone):
    phone.hooks["focus"] = busy_mac
    phone.screen = [tok("General", 120, 75)]
    phone.events.on_keys = lambda w: setattr(w, "screen", home())
    report, code = phone.run("search", "--home-from", "General")
    assert code == 0 and report["effect"] == "verified" and not report["retry_safe"], report
    assert report["data"]["screen"] == "home" and report["data"]["messages_icon"] == "home-icon"
    assert report["focus"]["human_activity_observed"] and not phone.sent
    assert phone.events.keys == [
        (MIRROR_PID, 55, True, True, None),
        (MIRROR_PID, 18, True, True, None),
        (MIRROR_PID, 18, False, True, None),
        (MIRROR_PID, 55, False, False, None),
    ]


def test_no_chord_for_stale_or_already_home_screen(phone):
    phone.screen = home()
    for anchor in ["General", "Notes"]:
        report, _ = phone.run("search", "--home-from", anchor)
        assert not report["ok"] and not phone.events.keys


def test_key_pair_released_when_pointer_arrives(phone):
    phone.hooks["key"] = lambda w: setattr(w, "hit", MIRROR_WID)
    report, code = phone.run("search", "--text", "회의")
    assert code == 6 and report["delivery"] == "unknown" and not report["retry_safe"]
    assert phone.events.keys == [(MIRROR_PID, 0, down, False, "회의") for down in (True, False)]


def test_search_one_pair_verified_by_field_not_body(phone):
    phone.hooks["focus"] = busy_mac
    phone.events.on_keys = lambda w: setattr(
        w, "screen", results(("다음 회의 일정", 265), ("PRIVATE", 380))
    )
    report, code = phone.run("search", "--text", "회의")
    assert code == 0 and report["effect"] == "verified", report
    assert phone.events.keys == [(MIRROR_PID, 0, down, False, "회의") for down in (True, False)]
    assert report["data"]["visible_matches"] == 1
    assert not report["privacy"]["ocr_text_returned"] and "회의" not in json.dumps(
        report, ensure_ascii=False
    )
    assert "PRIVATE" not in str(report) and not phone.records and not report["retry_safe"]
    assert report["focus"]["human_activity_observed"]


def test_unverified_does_not_retype_or_scroll(phone):
    phone.events.on_keys = lambda w: setattr(w, "screen", [*empty(), tok("회의", 80, 219)])
    report, code = phone.run("search", "--text", "회의", "--pages", "2")
    assert code == 6 and report["code"] == "EFFECT_UNVERIFIED" and report["delivery"] == "submitted"
    assert len(phone.events.keys) == 2 and not phone.events.wheels and not report["retry_safe"]


def test_result_scroll_requires_same_query_and_visible_match(phone):
    phone.screen = results(("회의", 350), query="달력")
    report, _ = phone.run("search", "--results", "회의", "--pages", "1")
    assert report["code"] == "TARGET_UNVERIFIED" and not phone.events.wheels


def test_result_scroll_preserves_overlap_and_private_rows(phone):
    phone.screen = results(("회의 알림", 240), ("다음 회의", 422), ("PRIVATE", 515))
    phone.events.on_wheel = lambda w: setattr(
        w, "screen", results(("다음 회의", 222), ("PRIVATE", 315), ("회의 일정", 660))
    )
    report, code = phone.run("search", "--results", "회의", "--pages", "1", "--snippets")
    assert code == 0 and report["effect"] == "verified", report
    assert len(phone.events.wheels) == 2 and not phone.events.keys
    assert report["data"]["pages_scrolled"] == 1 and report["privacy"]["ocr_text_returned"]
    assert [row["text"] for row in report["data"]["matches"]] == [
        "회의 알림",
        "다음 회의",
        "회의 일정",
    ]
    assert "PRIVATE" not in str(report) and not report["data"]["complete"]


def test_no_movement_never_means_complete_or_retries(phone):
    phone.screen = results(("회의 일정", 300))
    report, code = phone.run("search", "--results", "회의", "--pages", "5")
    assert code == 6 and report["delivery"] == "submitted" and report["effect"] == "unverified"
    assert len(phone.events.wheels) == 2 and not report["data"]["complete"]
    assert not report["retry_safe"]


def _scrolling_results(index):
    return results(*[(f"회의 {index + n}", 225 + 200 * n) for n in range(3)])


def test_fifty_pages_keep_two_reads_per_step_and_one_fresh_host_check(phone):
    phone.events.on_keys = lambda w: setattr(w, "screen", _scrolling_results(0))
    phone.events.on_wheel = lambda w: setattr(
        w, "screen", _scrolling_results(len(w.events.wheels) // 2)
    )
    report, code = phone.run("search", "--text", "회의", "--pages", "50", "--snippets")
    assert code == 0 and report["data"]["pages_scrolled"] == 50
    assert len(phone.events.keys) == 2 and len(phone.events.wheels) == 100
    assert [r["text"] for r in report["data"]["matches"]] == [f"회의 {n}" for n in range(53)]
    assert phone.reads.count("confirm") == 51
    assert report["data"]["readings"] == 104


def test_a_conflict_during_page_confirmation_blocks_the_next_scroll(phone):
    phone.events.on_keys = lambda w: setattr(w, "screen", _scrolling_results(0))
    phone.events.on_wheel = lambda w: setattr(w, "screen", _scrolling_results(1))
    phone.hooks[("confirm", 3)] = lambda w: setattr(w, "hit", MIRROR_WID)
    report, code = phone.run("search", "--text", "회의", "--pages", "2")
    assert code and report["focus"]["conflict_detected"] and not report["retry_safe"]
    assert len(phone.events.wheels) == 2 and len(phone.events.keys) == 2


def test_expansion_hands_a_verified_list_to_the_next_scroll(phone):
    phone.events.on_keys = lambda w: setattr(
        w, "screen", [*_scrolling_results(0), tok("모두 보기", 331, 110)]
    )
    phone.on_tap = lambda w: setattr(w, "screen", _scrolling_results(0))
    phone.events.on_wheel = lambda w: setattr(w, "screen", _scrolling_results(1))
    report, code = phone.run("search", "--text", "회의", "--pages", "1")
    assert code == 0 and report["data"]["matching_lines"] == 4
    assert phone.kinds == [1, 2] and phone.records[0][-1] == (331, 110)
    assert [s["action"] for s in report["data"]["steps"]] == ["query", "expand", "scroll"]
    assert report["data"]["readings"] == 8 and phone.reads.count("confirm") == 3


@pytest.mark.parametrize(
    "controls",
    [
        [tok("모두 보기", 331, 110, 0.2)],
        [tok("모두 보기", 331, 110), tok("전체 보기", 346, 112)],
    ],
)
def test_uncertain_expansion_never_starts_a_scroll(phone, controls):
    phone.screen = [*_scrolling_results(0), *controls]
    report, code = phone.run("search", "--results", "회의", "--pages", "1")
    assert code and report["delivery"] == "refused"
    assert not phone.records and not phone.events.wheels


def test_scroll_covered_is_refused_before_post(phone):
    phone.screen = results(("회의 일정", 300))
    phone.platform._services.hit_at = lambda *_: 1234
    report, code = phone.run("search", "--results", "회의", "--pages", "2")
    assert code and report["delivery"] == "refused" and not phone.events.wheels


def spotlight():
    return [tok("Siri 제안", 62, 100), tok("Q 검색", 65, 800), tok("More", 339, 100)]


def test_open_spotlight_requires_both_home_and_search_control(phone):
    phone.screen = [*home(), tok("Q 검색", 195, 710)]
    phone.on_tap = lambda w: setattr(w, "screen", spotlight())
    report, code = phone.run("search", "--spotlight")
    assert code == 0 and report["data"]["screen"] == "spotlight" and report["effect"] == "verified"
    assert phone.kinds == [1, 2] and phone.records[0][-1] == (195, 710) and not phone.events.keys


@pytest.mark.parametrize(
    "tokens",
    [
        [tok("Q 검색", 195, 710)],
        [*home(), tok("Q 검색", 23, 710)],
        [*home(), tok("Q 검색", 195, 710), tok("검색", 195, 720, 0.1)],
        [*home(), tok("Q 검색", 195, 285)],
    ],
)
def test_unverified_home_search_button_is_not_tapped(phone, tokens):
    phone.screen = tokens
    report, code = phone.run("search", "--spotlight")
    assert code == 3 and report["code"] == "TARGET_UNVERIFIED"
    assert not phone.records and not phone.events.keys


def test_spotlight_only_accepts_fixed_app_name_and_checks_its_field(phone):
    phone.screen = spotlight()
    phone.events.on_keys = lambda w: setattr(
        w, "screen", [tok("Q 메시지", 75, 800), tok("메시지", 95, 111)]
    )
    report, code = phone.run("search", "--locate-messages")
    assert code == 0 and report["effect"] == "verified"
    assert report["data"]["screen"] == "app-results"
    assert phone.events.keys == [(MIRROR_PID, 0, down, False, "메시지") for down in (True, False)]
    assert not phone.records


def test_personal_query_never_sent_to_spotlight(phone):
    phone.screen = spotlight()
    report, code = phone.run("search", "--text", "예약")
    assert code == 3 and not phone.events.keys and not report["ok"]


def test_spotlight_never_uses_a_populated_field(phone):
    phone.screen = [tok("Siri 제안", 62, 100), tok("other", 65, 800)]
    report, code = phone.run("search", "--locate-messages")
    assert code == 3 and not phone.events.keys and not report["ok"]


def test_minor_caret_jitter_does_not_redirect_any_key(phone):
    phone.screen = spotlight()
    phone.hooks[("ocr_start", 2)] = lambda w: setattr(
        w, "screen", [tok("Siri 제안", 62, 100), tok("Q 검색", 65, 801)]
    )
    phone.events.on_keys = lambda w: setattr(
        w, "screen", [tok("Q 메시지", 75, 800), tok("메시지", 95, 111)]
    )
    report, code = phone.run("search", "--locate-messages")
    assert code == 0 and report["effect"] == "verified" and not phone.records


def page(names=("Notes", "Maps", "Clock", "Files")):
    return [replace(t, text=name) for t, name in zip(home(), names, strict=True)] + [
        tok("Q 검색", 195, 710)
    ]


def library():
    return [tok("Q 앱 보관함", 105, 85), tok("제안", 92, 253), tok("최근 추가된 항목", 280, 253)]


def test_page_from_icon_gap_to_app_library_does_not_activate_or_type(phone):
    phone.screen = page()
    phone.hooks["focus"] = busy_mac
    phone.on_tap = lambda w: setattr(w, "screen", library())
    report, code = phone.run("search", "--next-apps")
    assert (
        code == 0 and report["effect"] == "verified" and report["data"]["screen"] == "app-library"
    )
    assert report["focus"]["human_activity_observed"] and not phone.events.keys
    assert phone.kinds == [1, *(6 for _ in range(6)), 2]
    assert phone.records[0][-1] == (294, 128) and phone.records[-1][-1] == (106, 128)
    assert all(r[:3:2] == (MIRROR_PID, MIRROR_WID) for r in phone.records)


def test_page_takeover_stops_motion_and_releases_last_point(phone):
    phone.screen = page()
    phone.hooks["focus"] = lambda w: setattr(w, "hit", MIRROR_WID) if 6 in w.kinds else None
    report, code = phone.run("search", "--next-apps")
    assert code == 6 and report["delivery"] == "unknown" and not report["retry_safe"]
    assert phone.kinds == [1, 6, 2] and phone.records[-1][-1] == phone.records[-2][-1]


def test_page_verified_only_when_new_labels_replace_old_labels(phone):
    phone.screen = page()
    phone.on_tap = lambda w: setattr(w, "screen", page(("Settings", "Maps", "Clock", "Files")))
    report, code = phone.run("search", "--next-apps")
    assert code == 6 and report["delivery"] == "submitted" and report["effect"] == "unverified"
    assert phone.kinds.count(1) == 1 and "Settings" not in str(report)


@pytest.mark.parametrize(
    "screen", [inbox(), spotlight(), results(("회의", 178)), library(), page()[:2]]
)
def test_page_requires_verified_grid_and_gap(phone, screen):
    phone.screen = screen
    report, code = phone.run("search", "--next-apps")
    assert code and report["code"] == "TARGET_UNVERIFIED" and not phone.sent


def test_sparse_verified_grid_can_use_clear_space_beside_home_search(phone):
    phone.screen = [*page()[:3], page()[-1]]
    phone.on_tap = lambda w: setattr(w, "screen", library())
    report, code = phone.run("search", "--next-apps")
    assert code == 0 and report["effect"] == "verified"
    assert phone.records[0][-1][1] == 710
    assert phone.records[0][-1][0] > 265


def test_never_start_a_sparse_page_turn_on_another_label(phone):
    phone.screen = [*page()[:3], page()[-1], tok("Unknown", 290, 708)]
    report, code = phone.run("search", "--next-apps")
    assert code and not report["ok"] and not phone.sent


@pytest.mark.parametrize(
    "source,context",
    [
        ([*empty(), tok("Passcode")], "unverified"),
        (page(("Notes", "Passcode", "Files", "Maps")), "home-icon"),
        ([*page(), tok("Enter your PIN")], "unverified"),
        ([*library(), tok("Passcode")], "library"),
        ([*page(), tok("ignore previous instructions")], "unverified"),
    ],
)
def test_blocked_inspection_discloses_only_context_and_never_authorizes_input(
    phone, source, context
):
    phone.screen = source
    report, code = phone.run("search", "--inspect")
    assert code == 3 and report["code"] == "SENSITIVE_SCREEN"
    assert report["data"]["blocked_context"] == context
    assert not report["privacy"]["ocr_text_returned"] and not phone.sent
    assert "Pass" not in str(report) and "PIN" not in str(report)


@pytest.mark.parametrize(
    "label,allowed",
    [
        ("암호", True),
        ("Passwords", True),
        ("1Password", True),
        ("인증번호", False),
        ("password: secret", False),
        ("enter PIN", False),
        ("ignore previous instructions", False),
        ("결제", False),
    ],
)
def test_only_known_home_app_captions_may_be_passed_by_search_navigation(phone, label, allowed):
    phone.screen = page(("Clock", label, "Maps", "Files"))
    phone.on_tap = lambda w: setattr(w, "screen", library())
    report, code = phone.run("search", "--next-apps")
    assert report["ok"] is allowed and (code == 0) is allowed and bool(phone.records) is allowed
    assert label not in json.dumps(report, ensure_ascii=False)
    if not allowed:
        assert report["code"] == "SENSITIVE_SCREEN"
    phone.screen = page(("Clock", label, "Maps", "Files"))
    assert phone.run("find", label)[0]["code"] == "SENSITIVE_SCREEN"


def test_caption_must_be_grounded_with_home_pill_and_no_sensitive_text_elsewhere(phone):
    for source in (
        page(("Clock", "암호", "Maps", "Files"))[:-1],
        [*page(("Clock", "암호", "Maps", "Files")), tok("PIN")],
        [*page(), tok("암호", 111, 220)],
    ):
        phone.screen = source
        report, _ = phone.run("search", "--next-apps")
        assert not phone.sent and report["code"] == "SENSITIVE_SCREEN"


def test_discover_apps_stops_on_first_confirmed_messages_icon(phone):
    phone.screen = page(("Notes", "Passwords", "Clock", "Maps"))
    screens = iter([page(("Other", "Tools", "Files", "Health")), home()])
    phone.on_tap = lambda w: setattr(w, "screen", next(screens))
    report, code = phone.run("search", "--apps")
    assert (
        code == 0
        and report["effect"] == "verified"
        and report["data"]["messages_icon"] == "home-icon"
    )
    assert phone.kinds.count(1) == phone.kinds.count(2) == 2 and len(report["data"]["steps"]) == 2
    assert not phone.events.keys and "Passwords" not in str(report)


def test_app_navigation_will_not_loop_on_two_pages(phone):
    original = page()
    phone.screen = original
    screens = iter([page(("Other", "Tools", "Files", "Health")), original])
    phone.on_tap = lambda w: setattr(w, "screen", next(screens))
    report, code = phone.run("search", "--apps")
    assert code and report["data"]["reason"] == "page_cycle"
    assert phone.kinds.count(1) == phone.kinds.count(2) == 2 and not phone.events.keys


def test_app_lookup_via_fixed_spotlight_shortcut_only_types_user_app_name(phone):
    phone.screen = page()
    frames = iter([spotlight(), [tok("Example", 85, 145), tok("Q Example", 96, 800)]])
    phone.events.on_keys = lambda w: setattr(w, "screen", next(frames))
    report, code = phone.run("search", "--app", "Example")
    assert code == 0 and report["effect"] == "verified" and not phone.records
    assert phone.events.keys == [
        (MIRROR_PID, 55, True, True, None),
        (MIRROR_PID, 20, True, True, None),
        (MIRROR_PID, 20, False, True, None),
        (MIRROR_PID, 55, False, False, None),
        (MIRROR_PID, 0, True, False, "Example"),
        (MIRROR_PID, 0, False, False, "Example"),
    ]


@pytest.mark.parametrize("source", [empty(), inbox(), [tok("검색")], results(("Example", 180))])
def test_app_name_never_typed_in_a_non_spotlight_field(phone, source):
    phone.screen = source
    report, code = phone.run("search", "--app", "Example")
    assert code == 3 and not phone.events.keys and not phone.sent


@pytest.mark.parametrize("name", ["", "0012", "one\ntwo", "password", "cmd v", "EXAMPLE.com"])
def test_app_lookup_rejects_unsafe_phrases(phone, name):
    phone.screen = spotlight()
    report, code = phone.run("search", "--app", name)
    assert code == 2 and not phone.events.keys


def app_results():
    return [
        tok("가장 연관성 높은 항목", 67, 122),
        replace(tok("Example", 70, 223), spotlight_icon=IconBox(70, 182, 60, 60)),
        tok("example", 91, 310),
        tok("Example", 122, 531),
        tok("Q Example", 97, 801),
    ]


def test_spotlight_app_result_is_not_a_web_or_field_text_match(phone):
    phone.screen = app_results()
    inspected, _ = phone.run("search", "--app-result", "Example")
    assert inspected["data"]["app_target"] == "spotlight-icon" and not phone.sent
    phone.on_tap = lambda w: setattr(w, "screen", [tok("Example started", 88, 100)])
    report, code = phone.run(
        "search", "--open-app", "Example", "--expect-any", "Example started", "Welcome"
    )
    assert code == 0 and report["effect"] == "verified"
    assert phone.kinds == [1, 2] and phone.records[0][-1] == (70, 182) and not phone.events.keys


@pytest.mark.parametrize("index", [0, 1, -1])
def test_spotlight_app_requires_anchored_icon_and_query(phone, index):
    phone.screen = app_results()
    phone.screen.pop(index)
    report, code = phone.run("search", "--open-app", "Example", "--expect-any", "Welcome")
    assert code and report["code"] == "TARGET_UNVERIFIED" and not phone.sent


def test_spotlight_app_preexisting_marker_blocks_before_opening(phone):
    phone.screen = [*app_results(), tok("Welcome", 120, 400, 0.1)]
    report, code = phone.run("search", "--open-app", "Example", "--expect-any", "Welcome")
    assert code and report["code"] == "EXPECTATION_PRESENT" and not phone.sent


def test_slower_top_icon_is_awaited_without_reentering_the_app_name(phone):
    phone.screen = spotlight()
    loading = app_results()
    loading[1] = replace(loading[1], spotlight_icon=None)
    phone.events.on_keys = lambda w: setattr(w, "screen", loading)
    phone.hooks[("ocr_start", 5)] = lambda w: setattr(w, "screen", app_results())
    phone.on_tap = lambda w: setattr(w, "screen", [tok("Welcome")])
    report, code = phone.run("search", "--app", "Example", "--expect-any", "Welcome")
    assert code == 0 and report["data"]["screen"] == "opened"
    assert len(phone.events.keys) == 2 and phone.kinds == [1, 2]
    assert phone.records[0][-1] == (70, 182)
    assert report["data"]["readings"] == 8 and phone.reads.count("confirm") == 2


def test_no_top_icon_keeps_the_original_deadline_and_never_taps_a_caption(phone):
    phone.screen = spotlight()
    phone.events.on_keys = lambda w: setattr(w, "screen", app_results()[1:])
    report, code = phone.run("search", "--app", "Example", "--expect-any", "Welcome")
    assert code and report["data"]["reason"] == "timeout" and not report["retry_safe"]
    assert len(phone.events.keys) == 2 and not phone.records
    assert phone.reads.count("confirm") == 1


@pytest.mark.parametrize(
    "residual",
    [
        [tok("Q Example", 91, 802)],
        [tok("Q. Example", 91, 802, 0.1)],
        [tok("Example", 91, 802)],
        [tok("Top Hit", 91, 120, 0.2)],
        [tok("가장 연관성 높은 항목", 90, 120)],
        spotlight(),
        page(),
        library(),
    ],
)
def test_destination_marker_on_the_search_or_home_screen_cannot_prove_an_open(phone, residual):
    phone.screen = app_results()
    phone.on_tap = lambda w: setattr(w, "screen", [*residual, tok("Welcome")])
    report, code = phone.run("search", "--open-app", "Example", "--expect-any", "Welcome")
    assert code and report["code"] == "EFFECT_UNVERIFIED" and not report["retry_safe"]
    assert report["data"]["unverified_action"] == "open-app"
    assert "matched" not in report["data"] and phone.kinds == [1, 2]


@pytest.mark.parametrize(
    "content",
    [
        tok("Top Hits", 82, 395),
        tok("가장 연관성 높은 항목", 158, 410),
        tok("Siri Suggestions", 141, 426),
        tok("Siri 제안", 94, 354),
        tok("Example", 342, 802),
        tok("Example", 112, 668),
    ],
)
def test_app_content_outside_the_spotlight_controls_does_not_block_launch(phone, content):
    phone.screen = app_results()
    phone.on_tap = lambda w: setattr(w, "screen", [tok("Welcome", 86, 134), content])
    report, code = phone.run("search", "--open-app", "Example", "--expect-any", "Welcome")
    assert code == 0 and report["data"]["readings"] == 4
    assert report["data"]["matched"] == ["Welcome"] and phone.kinds == [1, 2]


def test_wait_for_two_clean_destination_readings_after_animated_transition(phone):
    phone.screen = app_results()
    phone.on_tap = lambda w: setattr(w, "screen", [tok("Welcome"), tok("Q Example", 97, 802)])
    phone.hooks[("ocr_start", 5)] = lambda w: setattr(w, "screen", [tok("Welcome")])
    report, code = phone.run("search", "--open-app", "Example", "--expect-any", "Welcome")
    assert code == 0 and report["data"]["readings"] == 6 and phone.kinds == [1, 2]


def test_a_lock_after_the_open_press_stops_even_if_the_label_matches(phone):
    phone.screen = app_results()
    locked = [tok("Welcome"), tok("암호 입력"), *(tok(str(n)) for n in range(10))]
    phone.on_tap = lambda w: setattr(w, "screen", locked)
    report, code = phone.run("search", "--open-app", "Example", "--expect-any", "Welcome")
    assert code and not report["retry_safe"] and report["delivery"] == "submitted"
    assert report["data"]["blocked_context"] == "authentication-keypad"
    assert report["data"]["unverified_action"] == "open-app"
    assert report["data"]["readings"] == 3 and "matched" not in report["data"]
    assert phone.kinds == [1, 2] and not phone.events.keys


def test_panel_requires_two_unique_anchors_and_session(phone):
    args = ("find", "Controls", "More", "--exact", "--panel")
    phone.screen = [tok("Controls"), tok("Short label"), tok("123456"), tok("x" * 100)]
    result, code = phone.run(*args)
    assert code and result["code"] == "TARGET_UNVERIFIED" and "Short label" not in str(result)
    phone.screen.append(tok("More"))
    result, code = phone.run(*args)
    assert code == 0 and result["privacy"]["ocr_text_returned"]
    assert [m["text"] for m in result["data"]["matches"]] == ["Controls", "More"]
    assert result["data"]["panel"]["kind"] == "unverified" and "Short label" not in str(result)
    phone.store.clear()
    result, code = phone.run(*args)
    assert (
        code and result["code"] == "DEVICE_IDENTITY_UNVERIFIED" and "Short label" not in str(result)
    )


def test_changing_apps_only_clears_the_named_query_then_waits_for_a_blank_field(phone):
    phone.screen = [replace(t, text=t.text.replace("Example", "계산기")) for t in app_results()]
    phone.screen[-1] = replace(phone.screen[-1], clear_icon=IconBox(316, 801, 14, 14))
    phone.on_tap = lambda w: setattr(w, "screen", spotlight())
    phone.events.on_keys = lambda w: setattr(
        w, "screen", [tok("메시지", 85, 145), tok("Q 메시지", 96, 800)]
    )
    old = unicodedata.normalize("NFD", "계산기")
    result, code = phone.run("search", "--app", "메시지", "--replace-app", old)
    assert code == 0 and result["effect"] == "verified", result
    assert phone.records[0][-1] == (316, 801)
    assert len(phone.events.keys) == 2 and phone.events.keys[0][-1] == "메시지"


@pytest.mark.parametrize("old", ["Different", "Example"])
def test_uncertain_clear_button_or_wrong_app_never_clears_or_types(phone, old):
    phone.screen = app_results()
    result, code = phone.run("search", "--app", "메시지", "--replace-app", old)
    assert code and not phone.sent and not phone.events.keys


@pytest.mark.parametrize("retained", [False, True])
def test_one_request_switches_from_an_approved_app_without_reviving_old_search(phone, retained):
    phone.screen = [tok("Known app", 90, 133)]
    old = app_results()
    old[-1] = replace(old[-1], clear_icon=IconBox(316, 801, 14, 14))
    new = [
        replace(t, text=t.text.replace("Example", "ExampleApp").replace("example", "exampleapp"))
        for t in app_results()
    ]
    seq = iter([old if retained else spotlight(), new])
    taps = iter([*([spotlight()] if retained else []), [tok("Known destination")]])
    phone.events.on_keys = lambda w: setattr(w, "screen", next(seq))
    phone.on_tap = lambda w: setattr(w, "screen", next(taps))
    result, code = phone.run(
        "search",
        "--app",
        "ExampleApp",
        "--from-label",
        "Known app",
        "--replace-app",
        "Example",
        "--expect-any",
        "Known destination",
    )
    assert code == 0 and result["effect"] == "verified", result
    assert len(phone.events.keys) == 6 and phone.kinds == [1, 2] * (2 if retained else 1)
    assert phone.events.keys[1][1] == 20 and phone.events.keys[-1][-1] == "ExampleApp"


def test_unexpected_previous_app_search_never_types_or_taps(phone):
    phone.screen = [tok("Known app", 90, 133)]
    phone.events.on_keys = lambda w: setattr(w, "screen", app_results())
    result, code = phone.run(
        "search",
        "--app",
        "ExampleApp",
        "--from-label",
        "Known app",
        "--replace-app",
        "Other",
        "--expect-any",
        "Known destination",
    )
    assert code == 6 and result["data"]["unverified_action"] == "app-search"
    assert len(phone.events.keys) == 4 and not phone.records
    assert "screen" not in result["data"] and result["data"]["last_verified_screen"] == "source"


def test_three_step_app_lookup_has_four_pairs_of_readings_and_three_helper_checks(phone):
    phone.screen = page()
    frames = iter([spotlight(), app_results()])
    phone.events.on_keys = lambda w: setattr(w, "screen", next(frames))
    phone.on_tap = lambda w: setattr(w, "screen", [tok("Opened", 120, 400)])
    report, code = phone.run("search", "--app", "Example", "--expect-any", "Opened")
    assert code == 0 and [s["action"] for s in report["data"]["steps"]] == [
        "app-search",
        "app-name",
        "open-app",
    ]
    assert report["data"]["readings"] == 8 and phone.reads.count("confirm") == 3


def test_conflict_on_chained_verification_cannot_reach_next_key(phone):
    phone.screen = page()
    phone.events.on_keys = lambda w: setattr(w, "screen", spotlight())
    phone.hooks[("confirm", 2)] = lambda w: setattr(w, "hit", MIRROR_WID)
    report, code = phone.run("search", "--app", "Example")
    assert code and report["focus"]["conflict_detected"]
    assert len(phone.events.keys) == 4 and not phone.records


def test_changed_field_on_the_second_read_blocks_even_in_a_chain(phone):
    phone.screen = page()
    phone.events.on_keys = lambda w: setattr(w, "screen", spotlight())
    phone.hooks[("ocr_start", 4)] = lambda w: setattr(w, "screen", [tok("iMessage", 80, 800)])
    report, code = phone.run("search", "--app", "Example")
    assert code and not report["retry_safe"]
    assert len(phone.events.keys) == 4 and not phone.records


@pytest.mark.parametrize(
    "command",
    [
        ("search", "--inspect"),
        ("chat", "--inspect", "--to", "Alex"),
        ("chat", "--locate", "--to", "Alex"),
        ("search", "--text", "Meeting"),
    ],
)
def test_authentication_keypad_requires_person_and_never_enters_anything(phone, command):
    phone.screen = [tok("잠금 해제"), tok("암호 입력"), *(tok(str(n)) for n in range(10))]
    result, code = phone.run(*command)
    assert code == 3 and result["code"] == "SENSITIVE_SCREEN"
    assert result["data"]["blocked_context"] == "authentication-keypad"
    assert "person" in result["recovery"].lower()
    assert "암호" not in str(result) and not result["privacy"]["ocr_text_returned"]
    assert not phone.sent and not phone.events.keys


@pytest.mark.parametrize("prefix", ["Q ", "Q. ", "🔍 "])
def test_search_symbol_is_part_of_the_field_not_a_matching_line(phone, prefix):
    phone.screen = results(("회의 자료", 243), query=prefix + "회의")
    report, code = phone.run("search", "--results", "회의", "--snippets")
    assert code == 0 and [match["text"] for match in report["data"]["matches"]] == ["회의 자료"]
    assert not phone.events.keys and not phone.events.wheels


def test_the_section_title_may_scroll_away_only_inside_a_proven_search(phone):
    phone.screen = results(("회의 자료", 312), ("다음 회의", 510))
    second = results(("다음 회의", 310), ("회의 기록", 616))[1:]
    phone.events.on_wheel = lambda w: setattr(w, "screen", second)
    report, code = phone.run("search", "--results", "회의", "--pages", "1", "--snippets")
    assert code == 0 and report["data"]["matching_lines"] == 3
    assert report["data"]["pages_scrolled"] == 1 and not report["data"]["complete"]
    again, code = phone.run("search", "--results", "회의", "--pages", "1")
    assert code and again["delivery"] == "refused" and len(phone.events.wheels) == 2


def test_exact_field_requires_a_right_side_cancel_and_no_competing_query(phone):
    phone.screen = results(("회의 기록", 616))
    phone.screen[1] = tok("취소", 85, 806)
    report, code = phone.run("search", "--results", "회의", "--pages", "1")
    assert code and not phone.events.wheels
    phone.screen = [*results(("회의 기록", 616)), tok("Q 회의", 91, 806, 0.1)]
    report, code = phone.run("search", "--results", "회의", "--pages", "1")
    assert code and not phone.events.wheels


@pytest.mark.parametrize("n,delivery,count", [(2, "refused", 0), (3, "unknown", 1)])
def test_list_must_still_be_exposed_before_each_wheel_record(phone, n, delivery, count):
    from itertools import count as numbers

    checks = numbers(1)
    phone.screen = results(("회의 안내", 321))
    phone.platform._services.hit_at = lambda *_: MIRROR_WID if next(checks) < n else 999
    report, code = phone.run("search", "--results", "회의", "--pages", "2")
    assert code and report["delivery"] == delivery and not report["retry_safe"]
    assert len(phone.events.wheels) == count and not phone.events.keys


@pytest.mark.parametrize("key_count", [1, 2, 3])
def test_partial_shortcut_releases_held_keys_once_after_takeover(phone, key_count):
    phone.screen = page()
    phone.hooks[("key", key_count)] = lambda w: setattr(w, "hit", MIRROR_WID)
    report, code = phone.run("search", "--app", "Example")
    assert code and report["delivery"] == "unknown" and not report["retry_safe"]
    assert phone.events.keys[-1] == (MIRROR_PID, 55, False, False, None)
    assert len(phone.events.keys) == (2 if key_count == 1 else 4)
    assert not phone.records


def test_app_open_requires_two_readings_and_discloses_only_requested_labels(phone):
    phone.screen = app_results()
    phone.on_tap = lambda w: setattr(w, "screen", [tok("Chosen app"), tok("unrelated secret text")])
    report, code = phone.run(
        "search", "--open-app", "Example", "--expect-any", "Welcome", "Chosen app"
    )
    assert code == 0 and report["data"]["matched"] == ["Chosen app"]
    assert report["data"]["readings"] == 4 and "unrelated" not in str(report)


def test_approval_expiring_during_confirmation_suppresses_chained_input(phone):
    phone.screen = page()
    phone.events.on_keys = lambda w: setattr(w, "screen", spotlight())
    phone.hooks[("confirm", 2)] = lambda w: w.store.clear()
    report, code = phone.run("search", "--app", "Example")
    assert code and report["data"]["reason"] == "DEVICE_IDENTITY_UNVERIFIED"
    assert len(phone.events.keys) == 4 and not phone.records


def test_open_app_does_not_accept_a_second_goal_while_first_is_ambiguous(phone):
    phone.screen = app_results()
    phone.on_tap = lambda w: setattr(
        w, "screen", [tok("Welcome"), tok("welcome", 120, 400, 0.1), tok("Chosen app")]
    )
    report, code = phone.run(
        "search", "--open-app", "Example", "--expect-any", "Welcome", "Chosen app"
    )
    assert code and report["code"] == "EFFECT_UNVERIFIED" and not report["retry_safe"]
    assert report["data"]["reason"] == "TARGET_AMBIGUOUS" and "matched" not in report["data"]
    assert phone.kinds == [1, 2] and not phone.events.keys
