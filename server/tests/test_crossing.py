"""Tests the cursor arithmetic. No Mac needed."""

import pytest

from crossing import Crossing


def test_only_a_deliberate_push_crosses():
    c = Crossing()
    assert not c.push_edge(60, at_edge=True)
    assert not c.push_edge(-1, at_edge=True)  # moved back, so start again
    assert not c.push_edge(60, at_edge=True)
    assert c.push_edge(60, at_edge=True)


def test_fast_movement_away_from_the_edge_does_not_cross():
    assert not Crossing().push_edge(500, at_edge=False)


@pytest.mark.parametrize("edge, start, inward", [("right", 0, 1), ("left", 799, -1)])
def test_enter_move_and_go_back(edge, start, inward):
    c = Crossing()
    c.enter(edge, 800, 400, 0.5)
    assert c.position() == {"x": start, "y": 200}
    assert not c.move(100 * inward, 50)
    assert c.position()["y"] == 250
    assert c.move(-200 * inward, 0)
    assert c.leave() == 0.625 and not c.on_phone


def test_cursor_stays_on_the_phone_at_the_far_side():
    c = Crossing()
    c.enter("right", 800, 400, 0.5)
    assert not c.move(5000, 5000)
    assert c.position() == {"x": 799, "y": 399}
    assert not c.move(-10, 0)  # responds at once, with no distance to make up
    assert c.position()["x"] == 789
