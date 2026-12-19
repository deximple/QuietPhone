"""Timing of verification on a simulated clock. No native inputs or app access."""

import pytest
from tests.unit.test_operating_path import World, tok


def transition(world, costs, labels):
    captures = []

    def read(window, command, poll):
        if poll is None:
            return world.screen
        assert command == "tap"
        i = len(captures)
        captures.append(world.now)
        world.now += costs[i]
        return [tok(labels[i])]

    world.platform._services.recognize_frame = read
    return captures


@pytest.mark.parametrize("mode", ["strict", "parallel"])
@pytest.mark.parametrize(
    "duration,interval", [(0.01, 0.2), (0.13, 0.2), (0.25, 0.275), (0.4, 0.425)]
)
def test_effect_checks_count_recognition_time_but_keep_a_guard_tick(
    tmp_path, mode, duration, interval
):
    world = World(tmp_path).armed()
    captures = transition(world, [duration] * 2, ["Done"] * 2)
    receipt, code = world.run("tap", "--text", "Settings", "--mode", mode, "--expect", "Done")
    assert code == 0 and receipt["effect"] == "verified" and not receipt["retry_safe"]
    assert len(captures) == 2 and world.kinds == [1, 2]
    assert captures[1] - captures[0] == pytest.approx(interval)


def test_deadline_that_allows_two_slow_reads_can_now_verify_once(tmp_path):
    world = World(tmp_path).armed()
    captures = transition(world, [0.3] * 2, ["Done"] * 2)
    result, code = world.run("tap", "--text", "Settings", "--expect", "Done", "--timeout", "0.7")
    assert code == 0 and result["effect"] == "verified" and result["delivery"] == "submitted"
    assert len(captures) == 2 and world.kinds == [1, 2]


def test_not_enough_time_for_guard_and_second_read_does_not_replay(tmp_path):
    world = World(tmp_path).armed()
    captures = transition(world, [0.3] * 2, ["Done"] * 2)
    result, code = world.run("tap", "--text", "Settings", "--expect", "Done", "--timeout", "0.31")
    assert code and result["code"] == "EFFECT_UNVERIFIED" and not result["retry_safe"]
    assert result["data"]["verification"]["reason"] == "timeout"
    assert len(captures) == 1 and world.kinds == [1, 2]


def test_slow_transition_backs_off_then_uses_an_independent_confirmation(tmp_path):
    world = World(tmp_path).armed()
    captures = transition(world, [0.12] * 5, ["Pending"] * 3 + ["Done"] * 2)
    result, code = world.run("tap", "--text", "Settings", "--expect", "Done")
    assert code == 0 and result["effect"] == "verified" and world.kinds == [1, 2]
    assert [t - captures[0] for t in captures] == pytest.approx([0, 0.32, 0.64, 1.16, 1.36])
