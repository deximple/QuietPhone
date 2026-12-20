"""Verify a generated Clock tab row without ever pressing a tab or accepting a duplicate."""

from dataclasses import replace

import pytest
from tests.unit.test_live import ARM, stream
from tests.unit.test_operating_path import tok
from tests.unit.test_search_path import Events, home
from tests.unit.test_voice import voice_home

from quietphone.clock_tabs import CLOCK_TABS, ClockVerification
from quietphone.expectations import Verification
from quietphone.models import Window

WIN = Window(1, 2, "", 0, 0, 400, 866)


def row(language="시계"):
    return [
        tok(label, x, 810)
        for label, x in zip(CLOCK_TABS[language], (65, 155, 245, 335), strict=True)
    ]


@pytest.mark.parametrize("language", ["시계", "Clock"])
@pytest.mark.parametrize("index", range(4))
def test_title_is_never_an_anchor(language, index):
    tabs = row(language)
    scene = tabs + [tok(tabs[index].text, 105, 110)]
    check = ClockVerification(CLOCK_TABS[language], WIN)
    assert check.observe(scene) is None and not check.matched
    assert check.observe(scene) is None and len(check.matched) == 3
    assert tabs[index].text not in check.matched
    assert Verification(CLOCK_TABS[language], True).observe(scene) == "TARGET_AMBIGUOUS"


@pytest.mark.parametrize(
    "fault",
    [
        "swap",
        "missing",
        "weak",
        "double",
        "body",
        "detail",
        "offset",
        "two_titles",
        "blurry",
        "grid",
    ],
)
def test_invalid_row_never_verifies(fault):
    tabs = row()
    if fault == "swap":
        tabs[1] = replace(tabs[1], x=250)
    if fault == "missing":
        tabs.pop()
    if fault == "weak":
        tabs[3] = replace(tabs[3], confidence=0.1)
    if fault == "double":
        tabs.append(tabs[0])
    if fault == "body":
        tabs.append(tok(tabs[0].text, 50, 410))
    if fault == "detail":
        tabs[1] = replace(tabs[1], detail_only=True)
    if fault == "offset":
        tabs[2] = replace(tabs[2], y=773)
    if fault == "two_titles":
        tabs.extend([tok(tabs[0].text, 55, 91), tok(tabs[2].text, 150, 173)])
    if fault == "blurry":
        tabs.append(tok(tabs[0].text, 80, 140, conf=0.2))
    if fault == "grid":
        tabs[2] = replace(tabs[2], icon_grid=True)
    check = ClockVerification(CLOCK_TABS["시계"], WIN)
    for _ in range(2):
        reason = check.observe(tabs)
        assert not check.matched
        if reason:
            assert reason == "TARGET_AMBIGUOUS"
            break


def test_motion_resets_the_pair_and_one_word_is_insufficient():
    check = ClockVerification(CLOCK_TABS["시계"], WIN)
    shifted = [replace(t, y=t.y + 10) for t in row()]
    for scene in (row(), row()[:1], row(), shifted):
        assert check.observe(scene) is None and not check.matched
    assert check.observe(shifted) is None and check.matched


def test_live_open_and_home_use_unique_anchor_with_repeated_title(tmp_path):
    w = voice_home(tmp_path)
    original = list(w.screen)
    w.on_tap = lambda w: setattr(w, "screen", [tok("세계 시계", 70, 99), *row()])
    w.events = Events(w)
    w.platform._services.open_search = lambda: w.events
    w.platform._services.hit_at = lambda *_: w.window.window_id
    w.events.on_keys = lambda w: setattr(w, "screen", original + home())
    code, rows = stream(
        ["시계 열어 줘", "홈으로"], *ARM, "--allow-open", "시계", "--allow-home", world=w
    )
    assert not code and [r["effect"] for r in rows] == ["verified", "verified"]
    evidence = rows[0]["data"]["verification"]
    assert evidence["matched"] == list(CLOCK_TABS["시계"][1:]) and evidence["consecutive"] == 2
    assert w.kinds == [1, 2] and len(w.events.keys) == 4


def test_changed_heading_requires_another_fresh_pair():
    check = ClockVerification(CLOCK_TABS["시계"], WIN)
    first = row() + [tok("세계 시계", 85, 100)]
    next_page = row() + [tok("알람", 90, 130)]
    for page in (first, next_page):
        assert check.observe(page) is None and not check.matched
    assert check.observe(next_page) is None and "알람" not in check.matched and check.matched
