import pytest
from tests.unit.test_operating_path import tok

from quietphone.models import Window
from quietphone.room_map import annotate_panel, room_target


def panel(*, duplicate=False, play=True, tab=True):
    w, h = 400, 880
    pixels = bytearray(bytes((31, 31, 31, 255)) * (w * h))

    def fill(x, y, color=(78, 125, 219)):
        pos = (y * w + x) * 4
        pixels[pos : pos + 3] = bytes(color)

    for y in range(395, 467):
        for x in range(63, 303):
            fill(x, y, (114, 169, 232))
    for cx in [185, 260] if duplicate else [185]:
        for x in range(-12, 13):
            for y in range(-12, 13):
                if x * x + y * y <= 144:
                    fill(cx + x, 378 + y, (94, 161, 238))
        for dy in range(-4, 5):
            fill(cx, 378 + dy, (255, 255, 255))
    if tab:
        for x in range(144, 153):
            fill(x, 754)
            fill(x, 755)
    for x in range(-37, 38):
        for y in range(-37, 38):
            if 33**2 < x * x + y * y < 37**2:
                fill(200 + x, 802 + y, (76, 98, 144))
            if play and -9 <= x <= 10 and abs(y) <= (11 - x) * 0.55:
                fill(200 + x, 802 + y)
    return annotate_panel(
        [
            tok("모두", 90, 745),
            tok("방", 148, 745),
            tok("구역", 200, 745),
            tok("도크", 298, 832),
            tok("맞춤 설정", 102, 832),
            tok("빠른 명령", 309, 745),
            tok("서재", 185, 407),
        ],
        pixels,
        w,
    )


@pytest.mark.parametrize(
    "kwargs,valid",
    [({}, True), ({"duplicate": True}, False), ({"play": False}, False), ({"tab": False}, False)],
)
def test_only_one_checked_room_with_play_button_and_active_tab(kwargs, valid):
    tokens = panel(**kwargs)
    window = Window(91, 72, "", 0, 0, 400, 880)
    assert (room_target(tokens, tokens[-1], window) is not None) is valid
    assert room_target(tokens, tokens[0], window) is None
    assert room_target(list(tokens), tokens[-1], window) is None


@pytest.mark.parametrize("mode", ["parallel", "strict"])
def test_only_start_in_the_checked_room_and_verify_a_room_specific_status(tmp_path, mode):
    from tests.unit.test_operating_path import MIRROR_PID, MIRROR_WID, World

    world = World(tmp_path, window=Window(MIRROR_PID, MIRROR_WID, "", 53, 67, 400, 880)).armed()
    world.screen = panel()
    world.platform._services.recognize = lambda win: world.screen
    report, code = world.run("find", "서재", "도크", "--exact", "--panel", "--mode", mode)
    assert code == 0 and report["data"]["panel"]["selected_rooms"] == ["서재"]
    assert "빠른 명령" not in str(report)
    world.on_tap = lambda w: setattr(w, "screen", [tok("서재 청소 중")])
    report, code = world.run(
        "tap",
        "--text",
        "서재",
        "--target",
        "room-start",
        "--expect",
        "서재 청소 중",
        "--mode",
        mode,
    )
    assert code == 0 and report["effect"] == "verified", report
    assert world.kinds == [1, 2] and world.records[0][-1] == (200, 802)


@pytest.mark.parametrize("extra", ["no-expect", "multiple", "wrong-mode", "changed"])
def test_room_run_never_starts_from_insufficient_evidence(tmp_path, extra):
    from tests.unit.test_operating_path import MIRROR_PID, MIRROR_WID, World

    world = World(tmp_path, window=Window(MIRROR_PID, MIRROR_WID, "", 53, 67, 400, 880)).armed()
    first = panel(duplicate=extra == "multiple", tab=extra != "wrong-mode")
    reads = iter([first, panel(duplicate=True) if extra == "changed" else first])
    world.platform._services.recognize = lambda win: next(reads)
    args = ["--expect", "서재 청소 중"] if extra != "no-expect" else []
    report, code = world.run("tap", "--text", "서재", "--target", "room-start", *args)
    assert code and not world.sent and report["delivery"] == "refused"
