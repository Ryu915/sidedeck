"""Tests cycling through windows, with a pretend Window menu."""

import pytest

import windows
from mac import MacError


def menu(front, *items):
    """Items are titles. A leading tick marks the current window."""
    parts = [front]
    for item in items:
        parts += [item.removeprefix("✓"), "✓" if item.startswith("✓") else ""]
    return "\x1f".join(parts)


@pytest.fixture
def mac(monkeypatch):
    log = []
    state = {"menu": "closed"}

    def script(source, *args):
        if source is windows.READ_MENU:
            if state["menu"] is None:
                raise MacError("No permission")
            return state["menu"]
        log.append(args)
        return ""

    monkeypatch.setattr(windows, "run_applescript", script)
    monkeypatch.setattr(windows, "open_app", lambda app: log.append(("open", app)))
    return state, log


@pytest.mark.parametrize("output", [
    "closed",
    menu("false", "Minimise", "", "One", "Two"),  # running, but behind another app
    menu("true", "Minimise", "", "Bring All to Front"),  # no windows
    None,  # no permission
])
def test_first_tap_opens_the_app(mac, output):
    state, log = mac
    state["menu"] = output
    windows.WindowCycler().show("Google Chrome")
    assert log == [("open", "Google Chrome")]


@pytest.mark.parametrize("items, expected", [
    (("✓One", "Two", "Three"), ("3", "One", "Two")),
    (("One", "Two", "✓Three"), ("3", "Three", "One")),
])
def test_next_tap_moves_on_and_wraps_around(mac, items, expected):
    state, log = mac
    state["menu"] = menu("true", "Minimise", "", *items)
    windows.WindowCycler().show("Visual Studio Code")
    process, position, title = log[0]
    assert process == "Code" and title == expected[2]
    assert int(position) == 3 + [i.removeprefix("✓") for i in items].index(title)


def test_cycles_without_tick_marks(mac):
    state, log = mac
    state["menu"] = menu("true", "Minimise", "", "Same name", "Same name")
    cycler = windows.WindowCycler()
    for _ in range(3):
        cycler.show("Google Chrome")
    assert [entry[1] for entry in log] == ["3", "4", "3"]
