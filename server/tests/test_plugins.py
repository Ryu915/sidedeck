"""Tests each plug-in without touching the real apps."""

import pytest

from plugins import launcher, media, spotify, stats, system, whatsapp


def test_spotify_state_is_parsed():
    output = "\x1f".join([
        "playing", "A, Song", "Someone", "Album", "https://example.com/a.jpg",
        "180000", "42000", "70", "true", "false", "spotify:track:abc",
    ])
    state = spotify.parse_state(output)
    assert state["title"] == "A, Song"
    assert state["position"] == 42000
    assert state["shuffle"] is True and state["repeat"] is False
    assert state["isAd"] is False


def test_spotify_closed():
    assert spotify.parse_state("closed") == {"status": "closed"}


@pytest.mark.parametrize("sent, used", [(50, "50"), (900, "100"), (-5, "0")])
def test_volume_stays_in_range(monkeypatch, sent, used):
    calls = []
    monkeypatch.setattr(spotify, "run_applescript", lambda *args: calls.append(args))
    spotify.Spotify().actions["volume"](sent)
    assert calls[0][1] == used


@pytest.mark.parametrize("value", ["50", None, True, '1" & quit'])
def test_volume_rejects_non_numbers(value):
    with pytest.raises(ValueError):
        spotify.Spotify().actions["volume"](value)


def test_launcher_opens_only_listed_apps(monkeypatch):
    opened = []
    monkeypatch.setattr(launcher, "open_app", opened.append)
    plugin = launcher.Launcher(["Notion"])
    plugin.actions["open"]("Notion")
    with pytest.raises(ValueError):
        plugin.actions["open"]("Terminal")
    assert opened == ["Notion"]
    assert plugin.icon("../../secret") is None


def test_whatsapp_keeps_numbers_on_the_mac(monkeypatch):
    opened = []
    monkeypatch.setattr(whatsapp, "open_url", opened.append)
    monkeypatch.setattr(whatsapp, "run_applescript", lambda _: "3")
    plugin = whatsapp.WhatsApp([{"name": "Sam", "phone": "+1 555-123"}])
    plugin.actions["open_chat"]("Sam")
    assert opened == ["whatsapp://send?phone=1555123"]
    assert plugin.state() == {"chats": ["Sam"], "unread": 3}


def test_mac_volume_is_parsed():
    assert system.parse_volume("55,false") == {"volume": 55, "muted": False}
    assert system.parse_volume("missing value,true") == {"volume": None, "muted": True}


def test_mac_volume_stays_in_range(monkeypatch):
    calls = []
    monkeypatch.setattr(system, "run_applescript", lambda *args: calls.append(args))
    system.System().actions["volume"](250)
    assert calls[0][1] == "100"


def test_network_speed():
    assert stats.Stats.speed(3000, 1000, 2) == 1000
    assert stats.Stats.speed(0, 5000, 2) == 0  # the counter restarted


def test_stats_are_percentages():
    state = stats.Stats().state()
    assert all(0 <= state[key] <= 100 for key in ("cpu", "memory", "disk"))


def test_each_media_button_presses_its_own_key(monkeypatch):
    pressed = []
    monkeypatch.setattr(media, "press_media_key", pressed.append)
    actions = media.Media().actions
    for name in ("playpause", "next", "previous"):
        actions[name](None)
    assert pressed == [16, 17, 18]
