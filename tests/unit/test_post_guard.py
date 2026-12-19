"""Exercise the real posting path against a simulated clock and record sink."""

from dataclasses import replace

import pytest
from tests.unit.test_operating_path import ACTIVATED, DEACTIVATED, PREPARED, World

from quietphone.config import (
    FOCUS_GUARD_INTERVAL_SECONDS,
    TAP_HOLD_SECONDS,
    TAP_PREPARE_SECONDS,
    TAP_SETTLE_SECONDS,
)
from quietphone.errors import (
    HOST_FAILURE,
    HUMAN_ACTIVE,
    TARGET_CHANGED,
    DeliveryUnknownError,
    NotDeliveredError,
)


@pytest.fixture
def world(tmp_path):
    world = World(tmp_path).armed()
    world.platform.sample_focus()
    return world


@pytest.mark.parametrize(
    "start,expected",
    [
        (0, []),
        (0.020, [ACTIVATED, DEACTIVATED]),
        (0.140, [*PREPARED, DEACTIVATED]),
    ],
)
def test_brief_takeover_before_down_aborts_even_the_remaining_preparation(world, start, expected):
    began = world.now

    def probe():
        if start <= world.now - began < start + 0.030:
            raise NotDeliveredError(HUMAN_ACTIVE, "Pointer on the mirror")

    with pytest.raises(NotDeliveredError) as failed:
        world.platform.submit_tap(world.window, 100, 200, probe)
    assert failed.value.code == HUMAN_ACTIVE
    assert world.sent == expected
    assert world.platform.submitted_count == 0


@pytest.mark.parametrize("start", [0.260, 0.310, 0.410])
def test_brief_takeover_during_hold_or_settle_only_finishes_one_pair(world, start):
    began = world.now

    def probe():
        if start <= world.now - began < start + 0.020:
            raise NotDeliveredError(HUMAN_ACTIVE, "Pointer on the mirror")

    with pytest.raises(DeliveryUnknownError):
        world.platform.submit_tap(world.window, 100, 200, probe)
    assert world.kinds == [1, 2]
    assert world.platform.submitted_count == 1


def test_slow_probes_count_towards_each_delay(world):
    cost = 0.008
    samples = []
    began = world.now

    def probe():
        samples.append(world.now)
        world.now += cost

    world.platform.submit_tap(world.window, 100, 200, probe)
    budget = 2 * TAP_PREPARE_SECONDS + TAP_HOLD_SECONDS + TAP_SETTLE_SECONDS
    held = world.pressed_at[1] - world.pressed_at[0]
    longest_gap = max(b - a for a, b in zip(samples, samples[1:]))
    assert budget <= world.now - began <= budget + 5 * cost + 1e-8
    assert TAP_HOLD_SECONDS <= held <= TAP_HOLD_SECONDS + cost + 1e-8
    assert longest_gap <= FOCUS_GUARD_INTERVAL_SECONDS + cost + 1e-8


@pytest.mark.parametrize("raises", [True, False])
def test_unknown_focus_cannot_reuse_an_old_owner_for_deactivation(world, raises):
    def fail(_w):
        raise OSError("Focus lookup failed")

    def probe():
        if world.kinds:
            if raises:
                world.hooks["focus"] = fail
            world.focus = replace(world.focus, keyboard_pid=0)
            world.platform.sample_focus()
            raise NotDeliveredError(HUMAN_ACTIVE, "Focus is unknown")

    with pytest.raises(DeliveryUnknownError):
        world.platform.submit_tap(world.window, 100, 200, probe)
    assert world.kinds == [1, 2]
    assert DEACTIVATED not in world.sent


def test_same_number_and_geometry_on_another_process_is_a_changed_target(world):
    world.windows = [replace(world.window, pid=world.window.pid + 1)]
    with pytest.raises(NotDeliveredError) as failed:
        world.platform.submit_tap(world.window, 100, 200, lambda: None)
    assert failed.value.code == TARGET_CHANGED
    assert not world.sent


def test_failure_resolving_the_process_precedes_all_records(world):
    def fail(_pid):
        raise OSError("Missing process")

    world.process_serial = fail
    with pytest.raises(NotDeliveredError) as failed:
        world.platform.submit_tap(world.window, 100, 200, lambda: None)
    assert failed.value.code == HOST_FAILURE
    assert world.platform.submitted_count == 0
    assert not world.sent


def test_an_error_at_mouse_up_cannot_turn_a_post_into_a_refusal(world):
    world.poster_status[2] = NotDeliveredError(HOST_FAILURE, "Mouse-up failed")
    with pytest.raises(DeliveryUnknownError):
        world.platform.submit_tap(world.window, 100, 200, lambda: None)
    assert world.kinds == [1, 2]
    assert world.platform.submitted_count == 1
