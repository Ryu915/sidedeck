"""Tests the connection rules with a fake plug-in, so they run on any computer."""

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from main import NOT_PAIRED, create_app
from plugins.base import Plugin


class Fake(Plugin):
    name = "fake"
    interval = 60

    def __init__(self):
        super().__init__()
        self.calls = []
        self.actions = {"press": self.press}

    def press(self, value):
        if value == "bad":
            raise ValueError("Bad value")
        self.calls.append(value)

    def state(self):
        return {"presses": len(self.calls)}


@pytest.fixture
def setup():
    plugin = Fake()
    with TestClient(create_app([plugin], "secret")) as client:
        yield client, plugin


@pytest.mark.parametrize("hello", [{"token": "wrong"}, {}, {"token": 5}, []])
def test_unpaired_phone_is_refused(setup, hello):
    client, _ = setup
    with client.websocket_connect("/ws") as ws:
        ws.send_json(hello)
        with pytest.raises(WebSocketDisconnect) as closed:
            ws.receive_json()
        assert closed.value.code == NOT_PAIRED


def test_action_runs_and_new_state_comes_back(setup):
    client, plugin = setup
    with client.websocket_connect("/ws") as ws:
        ws.send_json({"token": "secret"})
        assert ws.receive_json()["state"] == {"presses": 0}
        ws.send_json({"app": "fake", "action": "press", "value": 7})
        assert ws.receive_json()["state"] == {"presses": 1}
    assert plugin.calls == [7]


@pytest.mark.parametrize("message", [
    {"app": "fake", "action": "delete_everything"},
    {"app": "nope", "action": "press"},
    {"app": ["fake"], "action": {}},
    {},
])
def test_only_listed_actions_run(setup, message):
    client, plugin = setup
    with client.websocket_connect("/ws") as ws:
        ws.send_json({"token": "secret"})
        ws.receive_json()
        ws.send_json(message)
        assert ws.receive_json() == {"type": "error", "message": "Unknown action"}
    assert plugin.calls == []


def test_bad_value_reports_an_error_and_keeps_the_connection(setup):
    client, _ = setup
    with client.websocket_connect("/ws") as ws:
        ws.send_json({"token": "secret"})
        ws.receive_json()
        ws.send_json({"app": "fake", "action": "press", "value": "bad"})
        assert ws.receive_json()["message"] == "Bad value"
        assert ws.receive_json()["type"] == "state"
