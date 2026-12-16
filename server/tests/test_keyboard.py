"""Tests typing on the phone, above all that the Mac always gets its keyboard back."""

import pytest

from plugins import keyboard as module
from plugins.keyboard import Keyboard
from typing_keys import COMMAND, CONTROL, OPTION, SHIFT, read_key


@pytest.mark.parametrize("code, flags, text, expected", [
    (0, 0, "a", {"key": "text", "text": "a"}),
    (0, OPTION, "å", {"key": "text", "text": "å"}),
    (36, 0, "\r", {"key": "text", "text": "\n"}),
    (51, OPTION, "\x7f", {"key": "delete", "way": "backward", "unit": "word", "select": False}),
    (124, COMMAND | SHIFT, "", {"key": "move", "way": "forward", "unit": "lineboundary", "select": True}),
    (6, COMMAND, "z", {"key": "undo"}),
    (6, COMMAND | SHIFT, "Z", {"key": "redo"}),
    (9, COMMAND, "v", {"key": "paste"}),
    (53, 0, "\x1b", "stop"),
    (48, COMMAND, "\t", "leave"),
    (49, COMMAND, " ", "leave"),
    (12, COMMAND, "q", "drop"),
    (21, COMMAND | SHIFT, "$", "pass"),
    (123, CONTROL, "", "pass"),
    (96, 0, "", "pass"),
    (0, 0, "", "drop"),
    (0, COMMAND, "", "drop"),
])
def test_what_keys_mean(code, flags, text, expected):
    assert read_key(code, flags, text) == expected


@pytest.fixture
def keyboard(monkeypatch):
    now = [100.0]
    monkeypatch.setattr(module.time, "monotonic", lambda: now[0])
    plugin = Keyboard()
    plugin.problem, plugin.now, plugin.sent = None, now, []
    plugin.push = plugin.sent.append
    return plugin


def test_mac_keeps_its_keyboard_until_the_phone_asks(keyboard):
    assert keyboard.press(0, 0, "a") is False and keyboard.sent == []
    keyboard.actions["typing"](True)
    assert keyboard.press(0, 0, "a") is True
    assert keyboard.sent == [{"type": "key", "key": "text", "text": "a"}]


def test_keyboard_comes_back_if_the_phone_goes_quiet(keyboard):
    keyboard.actions["typing"](True)
    keyboard.now[0] += 4
    keyboard.actions["typing"](True)
    keyboard.now[0] += 4
    assert keyboard.press(0, 0, "a") is True
    keyboard.now[0] += 2
    assert keyboard.press(0, 0, "a") is False
    assert keyboard.sent[-1] == {"type": "key", "key": "stop"}


@pytest.mark.parametrize("code, flags, text, taken", [(53, 0, "\x1b", True), (48, COMMAND, "\t", False)])
def test_escape_and_switching_app_give_it_back(keyboard, code, flags, text, taken):
    keyboard.actions["typing"](True)
    assert keyboard.press(code, flags, text) is taken
    assert not keyboard.typing and keyboard.press(0, 0, "a") is False


@pytest.mark.parametrize("value", [False, None, "yes", 1])
def test_anything_but_true_gives_it_back(keyboard, value):
    keyboard.actions["typing"](True)
    keyboard.actions["typing"](value)
    assert not keyboard.typing


def test_phone_leaving_gives_it_back(keyboard):
    keyboard.actions["typing"](True)
    keyboard.phone_left()
    assert keyboard.press(0, 0, "a") is False


def test_phone_cannot_set_the_clipboard_by_itself(keyboard):
    with pytest.raises(ValueError):
        keyboard.actions["copied"]("text")
