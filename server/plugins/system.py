"""Controls the Mac itself: overall volume, lock, display sleep and screenshots."""

from mac import lock_screen, run_applescript, sleep_display, take_screenshot
from plugins.base import Plugin, to_int

VOLUME_SCRIPT = """
set v to get volume settings
return (output volume of v as text) & "," & (output muted of v as text)
"""


def parse_volume(output: str) -> dict:
    volume, muted = output.split(",")
    # Some HDMI monitors don't let the Mac set volume. It reports "missing value".
    return {"volume": int(volume) if volume.isdigit() else None, "muted": muted == "true"}


class System(Plugin):
    name = "system"

    def __init__(self) -> None:
        super().__init__()
        self.actions = {
            "volume": self.set_volume,
            "mute": lambda _: self.toggle_mute(),
            "lock": lambda _: lock_screen(),
            "sleep_display": lambda _: sleep_display(),
            "screenshot": lambda _: self.screenshot(),
        }

    def set_volume(self, value) -> None:
        run_applescript(
            "on run argv\nset volume output volume ((item 1 of argv) as integer)\nend run",
            str(to_int(value, 0, 100)),
        )

    def toggle_mute(self) -> None:
        run_applescript("set volume output muted not (output muted of (get volume settings))")

    def screenshot(self) -> str:
        take_screenshot()
        return "Saved to Pictures > Sidedeck on your Mac"

    def state(self) -> dict:
        return parse_volume(run_applescript(VOLUME_SCRIPT))
