"""Lists an app's open windows, and Chrome's profiles, and switches between them.

It reads the app's own menus through Accessibility. The Window menu lists every
window, even ones on another desktop, and Chrome's Profiles menu lists profiles.
"""

from mac import MacError, run_applescript
from plugins.base import Plugin

# App name -> the name its process uses, which is sometimes different.
SWITCHABLE = {"Google Chrome": "Google Chrome", "Visual Studio Code": "Code"}
SEPARATOR = "\x1f"
NOT_WINDOWS = {"Bring All to Front", "Arrange in Front"}  # shown when no window is open

# Values arrive in argv, never inside the script, so a window title can't act as code.
READ_MENU = """
on run argv
    set {processName, menuName} to argv
    tell application "System Events"
        if not (exists process processName) then return ""
        set names to name of menu items of menu 1 of menu bar item menuName of menu bar 1 of process processName
    end tell
    set output to ""
    repeat with itemName in names
        -- divider lines in a menu have no name
        if contents of itemName is missing value then set itemName to ""
        set output to output & itemName & (character id 31)
    end repeat
    return output
end run
"""

CLICK_MENU = """
on run argv
    set {processName, menuName, position, expected} to argv
    tell application "System Events" to tell process processName
        set target to menu item (position as integer) of menu 1 of menu bar item menuName of menu bar 1
        if name of target is not expected then return "changed"
        set frontmost to true
        click target
    end tell
    return "ok"
end run
"""


def sections(output: str) -> list[list[dict]]:
    """Split a menu at its divider lines, remembering each item's position."""
    groups: list[list[dict]] = [[]]
    for position, title in enumerate(output.split(SEPARATOR)[:-1], start=1):
        if title:
            groups[-1].append({"position": position, "title": title})
        else:
            groups.append([])
    return groups


class Windows(Plugin):
    name = "windows"
    interval = 60.0  # the list is read when you open it, not on a timer

    def __init__(self) -> None:
        super().__init__()
        self.current: dict = {"app": None, "profiles": [], "windows": []}
        self.actions = {"list": self.list, "show": self.show}

    def state(self) -> dict:
        return self.current

    def list(self, app) -> None:
        if app not in SWITCHABLE:
            raise ValueError("That app can't list its windows")
        self.current = {"app": app, "profiles": [], "windows": []}
        process = SWITCHABLE[app]
        # Windows are always the last section of the Window menu.
        windows = sections(run_applescript(READ_MENU, process, "Window"))[-1]
        profiles = []
        if app == "Google Chrome":
            try:  # profiles are the first section. Chrome hides the menu if there's only one
                profiles = sections(run_applescript(READ_MENU, process, "Profiles"))[0]
            except MacError:
                pass
        self.current = {
            "app": app,
            "profiles": profiles,
            "windows": [w for w in windows if w["title"] not in NOT_WINDOWS],
        }

    def show(self, value) -> None:
        kind = value.get("kind") if isinstance(value, dict) else None
        item = value.get("item") if isinstance(value, dict) else None
        app = self.current["app"]
        # Only something from the list we sent can be clicked, never any other menu item.
        if kind not in ("profiles", "windows") or item not in self.current[kind]:
            raise ValueError("That list is out of date. Open it again.")
        menu = "Profiles" if kind == "profiles" else "Window"
        result = run_applescript(
            CLICK_MENU, SWITCHABLE[app], menu, str(item["position"]), item["title"]
        )
        if result == "changed":
            raise ValueError("That window changed. Open the list again.")
