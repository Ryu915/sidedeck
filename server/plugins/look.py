"""Tells the phone how it should look, based on your settings."""

from config import Settings
from plugins.base import Plugin


class Look(Plugin):
    name = "look"
    interval = 10.0

    def __init__(self, settings: Settings) -> None:
        super().__init__()
        self.settings = settings

    def state(self) -> dict:
        return {k: v for k, v in self.settings.values.items() if k != "apps"}
