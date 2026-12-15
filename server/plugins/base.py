"""The shape every plug-in follows."""

from collections.abc import Callable
from typing import Any


class Plugin:
    name = ""  # what the phone calls it, e.g. "spotify"
    interval = 1.0  # seconds between state updates

    def __init__(self) -> None:
        # The allowlist. The phone can only run what's in here.
        # Every action takes one value, which is None for simple buttons.
        # An action can return a short message to show on the phone.
        self.actions: dict[str, Callable[[Any], str | None]] = {}

    def state(self) -> dict:
        """What the phone should show right now."""
        return {}

    def start(self, push: Callable[[dict], None]) -> None:
        """Runs once at startup. `push` sends a message to the phone at any time."""

    def phone_left(self) -> None:
        """Runs when the last phone disconnects."""

    def stop(self) -> None:
        """Runs when the server closes, for tidying up."""


def to_int(value: Any, low: int, high: int) -> int:
    """Check a number from the phone and keep it within limits."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("Expected a number")
    return int(max(low, min(high, value)))
