"""Moves to an app's next window, so tapping its icon cycles through them all.

It reads the app's own Window menu through Accessibility. That menu lists every
window, including ones on another desktop or in another Chrome profile.
"""

from mac import MacError, open_app, run_applescript

# Most processes are named after their app. These aren't.
PROCESS_NAMES = {"Visual Studio Code": "Code"}
NOT_WINDOWS = {"Bring All to Front", "Arrange in Front"}  # shown when no window is open

# Returns whether the app is in front, then each menu item and its tick mark.
# Values arrive in argv, never inside the script, so a window title can't act as code.
READ_MENU = """
on run argv
    set sep to character id 31
    tell application "System Events"
        if not (exists process (item 1 of argv)) then return "closed"
        tell process (item 1 of argv)
            set output to (frontmost as text)
            set theMenu to menu 1 of menu bar item "Window" of menu bar 1
            set names to name of menu items of theMenu
            set marks to value of attribute "AXMenuItemMarkChar" of menu items of theMenu
        end tell
    end tell
    repeat with i from 1 to count of names
        set itemName to item i of names
        set mark to item i of marks
        if itemName is missing value then set itemName to "" -- a divider line
        if mark is missing value then set mark to ""
        set output to output & sep & itemName & sep & mark
    end repeat
    return output
end run
"""

CLICK_MENU = """
on run argv
    -- Not called "position", because System Events already uses that word.
    set {processName, itemNumber, expectedTitle} to argv
    tell application "System Events" to tell process processName
        set target to menu item (itemNumber as integer) of menu 1 of menu bar item "Window" of menu bar 1
        if name of target is expectedTitle then click target
    end tell
end run
"""


def parse_menu(output: str) -> tuple[bool, list[dict]]:
    """Return whether the app is in front, and its windows."""
    front, *rest = output.split("\x1f")
    windows: list[dict] = []
    for position, (title, mark) in enumerate(zip(rest[::2], rest[1::2]), start=1):
        if not title:
            windows = []  # windows come after the last divider, so start again
        elif title not in NOT_WINDOWS:
            windows.append({"position": position, "title": title, "current": mark == "✓"})
    return front == "true", windows


def next_window(windows: list[dict], last_position: int | None) -> dict:
    """The window after the current one, going back to the first at the end."""
    for i, window in enumerate(windows):
        if window["current"]:
            return windows[(i + 1) % len(windows)]
    # No tick, for example if every window is minimised. Carry on from the last one shown.
    later = [w for w in windows if last_position and w["position"] > last_position]
    return (later or windows)[0]


class WindowCycler:
    def __init__(self) -> None:
        self.last: dict[str, int] = {}  # app -> position of the window shown last

    def show(self, app: str) -> None:
        """First tap: bring the app forward. Further taps: its next window."""
        process = PROCESS_NAMES.get(app, app)
        try:
            in_front, windows = parse_menu(run_applescript(READ_MENU, process))
        except MacError:
            in_front, windows = False, []  # no Window menu, or no permission: just open it
        if not in_front or not windows:
            open_app(app)
            return
        target = next_window(windows, self.last.get(app))
        self.last[app] = target["position"]
        run_applescript(CLICK_MENU, process, str(target["position"]), target["title"])
