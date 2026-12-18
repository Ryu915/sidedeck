"""Opens apps on the Mac, and supplies their icons."""

import plistlib
import subprocess
from pathlib import Path

from config import APP_FOLDERS, DATA, Settings
from plugins.base import Plugin
from windows import WindowCycler


class Launcher(Plugin):
    name = "launcher"
    interval = 10.0

    def __init__(self, settings: Settings) -> None:
        super().__init__()
        self.settings = settings
        self.actions = {"open": self.open}
        self.cycler = WindowCycler()

    @property
    def apps(self) -> list[str]:
        """Every app that's on any screen."""
        return [app for screen in self.settings.values["screens"] for app in screen["apps"]]

    def open(self, value) -> None:
        # Only apps from your settings can be opened, whatever the phone sends.
        if value not in self.apps:
            raise ValueError("That app isn't on your list")
        self.cycler.show(value)

    def icon(self, app: str) -> Path | None:
        """Copy the app's own icon to a PNG once, then reuse it."""
        if app not in self.apps:
            return None
        return self.make_icon(app)

    @staticmethod
    def make_icon(app: str) -> Path | None:
        png = DATA / "icons" / f"{app}.png"
        if png.exists():
            return png
        for folder in APP_FOLDERS:
            contents = folder / f"{app}.app" / "Contents"
            if not (contents / "Info.plist").exists():
                continue
            info = plistlib.loads((contents / "Info.plist").read_bytes())
            icon = contents / "Resources" / info.get("CFBundleIconFile", "")
            if icon.suffix != ".icns":
                icon = icon.with_name(icon.name + ".icns")
            if icon.exists():
                png.parent.mkdir(parents=True, exist_ok=True)
                subprocess.run(
                    ["sips", "-s", "format", "png", "-Z", "192", str(icon), "--out", str(png)],
                    capture_output=True,
                )
            return png if png.exists() else None
        return None
