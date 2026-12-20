"""Two matching Home layouts can have different pixels. No device access."""

from dataclasses import replace

import pytest
from tests.unit.test_operating_path import tok

from quietphone.backends.home_poll import MAX_PARTIAL, BandIndex, HomePoll
from quietphone.matching import screen_blocks_input
from quietphone.models import Window

WIN = Window(7, 51, "", 20, 30, 400, 866, process_epoch=14)
WORDS = [tok("Clock", x=60, y=355), tok("Files", x=160, y=455), tok("Mail", x=250, y=456)]
LABELS = ("Clock", "Files", "Mail", "Maps")


def grid(tag, edit=None):
    return tuple((b"!" if edit == n else tag) * 512 for n in range(64))


def loaded(*, words=WORDS, labels=LABELS):
    poll = HomePoll()
    poll.request(labels)
    poll.remember_full(WIN, grid(b"a"), WORDS)
    poll.remember_full(WIN, grid(b"b"), words)
    return poll


def test_older_layout_only_when_every_other_changed_pixel_fits():
    poll = loaded()
    assert poll.select(WIN, grid(b"a", 3)) is not poll.index
    assert poll.select(WIN, grid(b"b", 3)) is poll.index
    assert poll.select(WIN, grid(b"c", 3)) is None
    assert poll.select(WIN, grid(b"b")) is None
    assert poll.select(WIN, grid(b"a")) is None
    assert poll.select(WIN, grid(b"a", 3)[:54] + grid(b"b")[54:]) is None
    assert poll.select(replace(WIN, process_epoch=15), grid(b"a", 3)) is None
    assert poll.select(replace(WIN, window_id=53), grid(b"a", 3)) is None
    poll.clear()
    assert poll.select(WIN, grid(b"a", 3)) is None


@pytest.mark.parametrize(
    "words",
    [
        [],
        WORDS[1:],
        [*WORDS, tok("Maps")],
        [*WORDS, tok("Passcode", conf=0.01)],
        [*WORDS, replace(WORDS[0], confidence=0.10)],
        [replace(WORDS[0], confidence=0.2), replace(WORDS[1], confidence=0.01), WORDS[2]],
        [replace(WORDS[0], confidence=0.10), *WORDS[1:]],
        [replace(WORDS[0], x=90), *WORDS[1:]],
        [replace(WORDS[0], detail_only=True), *WORDS[1:]],
    ],
)
def test_different_weak_or_duplicate_target_invalidates_return(words):
    assert loaded(words=words).select(WIN, grid(b"a", 2)) is None


def test_never_retain_more_than_two_complete_readings():
    poll = loaded()
    poll.remember_full(WIN, grid(b"c"), WORDS)
    assert poll.select(WIN, grid(b"a", 3)) is None
    assert poll.select(WIN, grid(b"b", 3)) is not None
    poll.request(("Mail",))
    assert poll.select(WIN, grid(b"b", 3)) is None


def test_no_return_for_an_unknown_or_absent_target():
    for labels in ((), ("Maps",)):
        assert loaded(labels=labels).select(WIN, grid(b"a", 2)) is None


def test_only_observations_can_prepare_a_return():
    poll = HomePoll(fresh=True)
    poll.request(LABELS)
    for _ in range(2):
        assert poll.recognize(b"offline", WIN, lambda: WORDS, lambda *_: pytest.fail()) == WORDS
    assert not poll.index.signatures and not poll.alternate and not poll.partial


def test_return_does_not_extend_either_full_read():
    poll = loaded()
    for i in range(MAX_PARTIAL):
        key = grid(b"b" if i % 2 == 0 else b"a", i)
        state = poll.select(WIN, key)
        # The prior reading is one observation older, so it expires first.
        if i + 1 == MAX_PARTIAL:
            assert state is None
            state = poll.select(WIN, grid(b"b", i))
        assert state is not None
        assert state.validate([], 0, 170, requested=LABELS) == WORDS
        poll.accept_partial(state)
    assert poll.select(WIN, grid(b"a", 3)) is None
    assert poll.select(WIN, grid(b"b", 3)) is None


@pytest.mark.parametrize("case", ["return", "duplicate", "warning", "touched", "new", "expired"])
def test_real_crops_return_only_unchanged_targets_and_propagate_veto(case):
    pytest.importorskip("Quartz")
    from scripts.benchmark_grouped import frame

    poll = HomePoll()
    poll.request(LABELS)
    words = WORDS
    if case == "touched":
        words = [replace(WORDS[0], x=250, y=128), *WORDS[1:]]
    calls = []

    def full():
        calls.append("full")
        return words

    def crop(data, width, height):
        calls.append("crop")
        assert data and 0 < width <= WIN.width and 0 < height < WIN.height / 2
        if case == "duplicate":
            return [tok("Mail", x=width / 2, y=height / 2, conf=0.1)]
        if case == "warning":
            return [tok("passcode", x=0, y=0, conf=0.01)]
        return []

    for i in (0, 1):
        assert poll.recognize(frame("theme", i), WIN, full, crop) == words
    if case == "new":
        poll.request(("Clock", "Maps"))
    if case == "expired":
        poll.index.count = MAX_PARTIAL
    poll.reset_timing()
    result = poll.recognize(frame("theme", 2), WIN, full, crop)
    if case == "warning":
        assert screen_blocks_input(result) and calls == ["full", "full", "crop"]
        assert not poll.index.words
    elif case == "return":
        assert result == words and poll.partial and poll.alternate
        assert calls == ["full", "full", "crop"]
    else:
        assert result == words and not poll.partial and not poll.alternate
        assert calls.count("full") == 3
        assert calls.count("crop") == int(case in ("duplicate", "touched"))
    poll.reset_timing()
    assert not poll.alternate


def test_candidate_index_is_not_a_source_of_taps():
    state = BandIndex()
    state.remember(WIN, grid(b"a"), WORDS)
    assert state.validate([tok("Maps", y=20)], 0, 100, requested=LABELS) is None
