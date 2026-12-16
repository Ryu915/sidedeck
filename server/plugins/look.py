"""Tells the phone which screens to show and how they look, based on your settings."""

from config import Settings
from plugins.base import Plugin


class Look(Plugin):
    name = "look"
    interval = 10.0

    def __init__(self, settings: Settings) -> None:
        super().__init__()
        self.settings = settings

    def state(self) -> dict:
        return self.settings.values
