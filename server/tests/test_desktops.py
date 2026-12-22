"""Tests the desktops panel with made-up desktops, so it runs on any computer."""

import pytest
from fastapi.testclient import TestClient

import desktops
from config import Settings
from main import create_app
from plugins.desktops import Desktops

CONTROL_FN = desktops.CONTROL | desktops.FN


def space(space_id, uuid="", kind=0):
    return {"ManagedSpaceID": space_id, "uuid": uuid, "type": kind}


DISPLAYS = [{
    "Current Space": {"ManagedSpaceID": 20},
    "Spaces": [space(10), space(20, "B"), space(30, "C", desktops.FULL_SCREEN), space(40, "D")],
}]
WINDOWS = {
    20: [{"app": "Code", "title": "main.py"}, {"app": "Terminal", "title": ""}, {"app": "Code", "title": "x"}],
    30: [{"app": "Keynote", "title": "Slides"}],
}


def test_desktops_are_numbered_like_mission_control():
    found = desktops.read_displays(DISPLAYS, WINDOWS)
    assert [d["number"] for d in found] == [1, 2, None, 3]  # a full-screen app isn't a numbered desktop
    assert [d["current"] for d in found] == [False, True, False, False]
    assert found[1]["apps"] == ["Code", "Terminal"]  # front first, no repeats
    assert found[1]["title"] == "main.py"
    assert found[0]["key"] == "display-1-first"  # the first desktop sometimes has no id of its own
    assert found[2]["fullScreen"] is True


def test_moving_desktops_keeps_their_keys():
    moved = [{**DISPLAYS[0], "Spaces": [DISPLAYS[0]["Spaces"][i] for i in (0, 3, 1, 2)]}]
    found = desktops.read_displays(moved, WINDOWS)
    assert [d["key"] for d in found] == ["display-1-first", "D", "B", "C"]
    assert [d["number"] for d in found] == [1, 2, 3, None]


@pytest.mark.parametrize("target, keys", [
    (40, [(desktops.RIGHT_KEY, CONTROL_FN)] * 2),  # two steps right, past the full-screen app
    (10, [(desktops.LEFT_KEY, CONTROL_FN)]),
    (20, []),  # already there
])
def test_steps_with_control_and_an_arrow(target, keys):
    assert desktops.keys_to_reach(desktops.read_displays(DISPLAYS, {}), target, {}) == keys


def test_jumps_with_a_desktop_shortcut_when_it_is_on():
    found = desktops.read_displays(DISPLAYS, {})
    assert desktops.keys_to_reach(found, 40, {3: (20, desktops.CONTROL)}) == [(20, desktops.CONTROL)]


def test_a_desktop_that_has_gone_is_an_error():
    with pytest.raises(ValueError):
        desktops.keys_to_reach(desktops.read_displays(DISPLAYS, {}), 99, {})


def test_shortcuts_are_read_from_keyboard_settings():
    hotkeys = {
        "118": {"enabled": True, "value": {"parameters": [65535, 18, 262144]}},
        "119": {"enabled": False, "value": {"parameters": [65535, 19, 262144]}},
    }
    assert desktops.read_shortcuts(hotkeys) == {1: (18, 262144)}
    assert desktops.arrows_are_on({}) is True  # on unless turned off
    assert desktops.arrows_are_on({"79": {"enabled": False}}) is False


class FakeMac:
    def __init__(self):
        self.went = []

    def read(self):
        return desktops.read_displays(DISPLAYS, WINDOWS)

    def picture(self, space_id):
        return f"picture {space_id}".encode() if space_id in WINDOWS else None

    def go(self, space_id):
        self.went.append(space_id)


@pytest.fixture
def settings(tmp_path):
    settings = Settings(tmp_path / "config.json")
    screen = settings.values["screens"][0]
    settings.save({**settings.values, "screens": [{**screen, "panels": {**screen["panels"], "desktops": True}}],
                   "desktopNames": {"B": " Work ", "D": ""}})
    return settings


def plugin(settings):
    found = Desktops(settings, FakeMac())
    found.can_capture = lambda: True
    return found


def test_state_has_names_and_picture_versions(settings):
    state = plugin(settings).state()
    by_key = {d["key"]: d for d in state["desktops"]}
    assert by_key["B"]["name"] == "Work"  # trimmed, and blank names are dropped
    assert by_key["D"]["name"] == ""
    assert by_key["B"]["picture"] and by_key["display-1-first"]["picture"] is None


def test_no_work_when_no_screen_shows_the_panel(tmp_path):
    assert plugin(Settings(tmp_path / "config.json")).state() == {"off": True}


def test_only_a_paired_phone_gets_pictures(settings):
    desktops_plugin = plugin(settings)
    desktops_plugin.state()
    with TestClient(create_app([desktops_plugin], "secret")) as client:
        assert client.get("/desktops/20.jpg").status_code == 401
        assert client.get("/desktops/20.jpg", headers={"Authorization": "Bearer wrong"}).status_code == 401
        response = client.get("/desktops/20.jpg", headers={"Authorization": "Bearer secret"})
        assert response.content == b"picture 20"
        assert response.headers["cache-control"] == "no-store"
        assert client.get("/desktops/10.jpg", headers={"Authorization": "Bearer secret"}).status_code == 404


def test_tapping_a_desktop_goes_there(settings):
    desktops_plugin = plugin(settings)
    desktops_plugin.actions["go"](40)
    assert desktops_plugin.source.went == [40]
    with pytest.raises(ValueError):
        desktops_plugin.actions["go"]("forty")


@pytest.mark.parametrize("names", [{"B": "x" * 25}, {"bad key!": "Work"}, {"B": 3}, "Work"])
def test_bad_desktop_names_are_refused(settings, names):
    with pytest.raises(ValueError):
        settings.save({**settings.values, "desktopNames": names})
