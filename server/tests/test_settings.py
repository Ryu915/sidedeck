"""Tests saving settings, and that only this Mac can change them."""

import json

import pytest
from fastapi.testclient import TestClient

from config import Settings
from main import PORT, create_app
from plugins.look import Look

MAC = ("127.0.0.1", 5000)
URL = f"http://127.0.0.1:{PORT}"


def screen(**changes):
    return {"id": "a", "name": "A", "apps": [], "panels": {}, **changes}


@pytest.fixture
def settings(tmp_path):
    return Settings(tmp_path / "config.json")


def test_saved_settings_survive_a_restart(settings):
    settings.save({"screens": [screen(apps=["Notion", "Notion"]), screen(id="b")], "iconSize": 50, "noteSize": 24, "messageSize": 20, "desktopSize": 220})
    again = Settings(settings.path)
    assert [s["id"] for s in again.values["screens"]] == ["a", "b"]
    assert again.values["screens"][0]["apps"] == ["Notion"]
    assert again.values["iconSize"] == 50
    assert again.values["noteSize"] == 24
    assert again.values["messageSize"] == 20
    assert again.values["desktopSize"] == 220


def test_settings_from_before_screens_become_the_first_screen(tmp_path):
    path = tmp_path / "config.json"
    path.write_text(json.dumps({"apps": ["Figma"], "panels": {"stats": False}, "iconSize": 50}))
    values = Settings(path).values
    assert len(values["screens"]) == 1
    assert values["screens"][0]["apps"] == ["Figma"]
    assert values["screens"][0]["panels"]["stats"] is False
    assert values["screens"][0]["panels"]["spotify"] is True
    assert values["iconSize"] == 50


@pytest.mark.parametrize("bad", [
    {"iconSize": 500}, {"iconSize": "big"}, {"noteSize": 11}, {"noteSize": 33}, {"noteSize": True}, {"messageSize": 11}, {"messageSize": 29}, {"desktopSize": 99}, {"desktopSize": 321}, {"accent": "red; }"}, {"screens": []}, {"screens": "x"},
    {"screens": [screen(apps=["../x"])]}, {"screens": [screen(panels=1)]}, {"screens": [screen(name=5)]},
    {"screens": [screen(id="../x")]}, {"screens": [screen(), screen()]}, {"screens": [screen(id=str(i)) for i in range(11)]},
    {"cursorEdge": "top"}, {"glass": 101}, {"playerSide": "up"},
])
def test_bad_settings_are_refused_and_nothing_changes(settings, bad):
    before = settings.values
    with pytest.raises(ValueError):
        settings.save(bad)
    assert settings.values == before and not settings.path.exists()


def test_mac_can_save(settings):
    app = create_app([Look(settings)], "t", settings)
    with TestClient(app, base_url=URL, client=MAC) as client:
        assert client.put("/api/settings", json={"iconSize": 60}).status_code == 200
        assert client.put("/api/settings", json={"iconSize": 1}).status_code == 422
    assert settings.values["iconSize"] == 60


@pytest.mark.parametrize("base_url, client", [
    (URL, ("192.168.1.9", 5000)),        # another device
    ("http://evil.example", MAC),        # DNS rebinding
])
def test_others_cannot_see_or_change_settings(settings, base_url, client):
    app = create_app([Look(settings)], "t", settings)
    with TestClient(app, base_url=base_url, client=client) as c:
        assert c.get("/api/settings").status_code == 403
        assert c.put("/api/settings", json={"iconSize": 60}).status_code == 403
        # The pairing code holds the secret token, so it matters most of all.
        assert c.get("/api/pairing.svg").status_code == 403
        assert c.put("/api/permissions/files").status_code == 403
    assert settings.values["iconSize"] == 40


def test_quick_apps_stay_on_screens_saved_before_they_could_be_hidden(tmp_path):
    path = tmp_path / "config.json"
    path.write_text(json.dumps({"screens": [screen(panels={"spotify": True}), screen(id="b", panels={"apps": False})]}))
    first, second = Settings(path).values["screens"]
    assert first["panels"]["apps"] is True and first["panels"]["spotify"] is True
    assert first["panels"]["desktops"] is False  # other new panels start off
    assert second["panels"]["apps"] is False
