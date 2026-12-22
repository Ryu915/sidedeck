"""Lists the Mac's desktops, draws a small picture of each, and moves between them.

macOS calls desktops "spaces". Apple offers no way for other apps to list them, so
this uses the functions Mission Control itself uses. They aren't documented, so an
update could change them. If that happens, the panel says so and the rest carries on.
The arithmetic is kept apart from macOS, in plain functions, so it can be tested anywhere.
"""

import ctypes
import functools
import os
import plistlib
import time
from pathlib import Path

HOTKEYS = Path.home() / "Library/Preferences/com.apple.symbolichotkeys.plist"
FIRST_DESKTOP_HOTKEY = 118  # macOS's numbers for "Switch to Desktop 1" to 9 are 118 to 126
LEFT_HOTKEY, RIGHT_HOTKEY = 79, 81  # "Move left a space" and "Move right a space"
LEFT_KEY, RIGHT_KEY = 123, 124  # the arrow keys' codes
CONTROL, FN = 0x40000, 0x800000  # macOS adds fn to the arrow keys by itself
STEP_GAP = 0.25  # seconds between steps, so macOS sees each one
FULL_SCREEN = 4  # the space type of an app in full screen
PREVIEW_WIDTH = 360  # pixels
MIN_WINDOW = 60  # smaller windows are toolbars and pop-ups, not windows


# ---- Plain logic, tested without a Mac ----

def read_displays(displays: list[dict], spaces_of_windows: dict[int, list[dict]]) -> list[dict]:
    """Turn Mission Control's lists into desktops, numbered as Mission Control numbers them.

    spaces_of_windows maps each space to its windows, front first.
    """
    desktops = []
    for display_number, display in enumerate(displays, start=1):
        current = display.get("Current Space", {}).get("ManagedSpaceID")
        number = 0
        for position, space in enumerate(display.get("Spaces", [])):
            space_id = space["ManagedSpaceID"]
            windows = spaces_of_windows.get(space_id, [])
            full_screen = space.get("type") == FULL_SCREEN
            if not full_screen:
                number += 1  # full-screen apps aren't counted as desktops
            apps = list(dict.fromkeys(w["app"] for w in windows))  # front first, no repeats
            desktops.append({
                "id": space_id,
                # Stable across restarts, so your names for desktops stay put.
                "key": space.get("uuid") or f"display-{display_number}-first",
                "display": display_number,
                "position": position,
                "number": None if full_screen else number,
                "fullScreen": full_screen,
                "current": space_id == current,
                "apps": apps,
                "title": next((w["title"] for w in windows if w["title"]), ""),
            })
    return desktops


def keys_to_reach(desktops: list[dict], target_id: int, shortcuts: dict[int, tuple[int, int]]) -> list[tuple[int, int]]:
    """The key presses that move from the current desktop to the target.

    shortcuts holds the "Switch to Desktop N" shortcuts that are turned on, as
    N -> (key code, modifier flags). Without one, step there with Control and an arrow.
    """
    target = next((d for d in desktops if d["id"] == target_id), None)
    if not target:
        raise ValueError("That desktop has gone")
    current = next((d for d in desktops if d["current"] and d["display"] == target["display"]), None)
    if not current or current["id"] == target_id:
        return []
    if target["display"] == 1 and target["number"] in shortcuts:
        return [shortcuts[target["number"]]]
    steps = target["position"] - current["position"]
    key = RIGHT_KEY if steps > 0 else LEFT_KEY
    return [(key, CONTROL | FN)] * abs(steps)


def read_shortcuts(hotkeys: dict) -> dict[int, tuple[int, int]]:
    """Which "Switch to Desktop N" shortcuts are on, from macOS's keyboard settings."""
    shortcuts = {}
    for number in range(1, 10):
        entry = hotkeys.get(str(FIRST_DESKTOP_HOTKEY + number - 1), {})
        parameters = entry.get("value", {}).get("parameters", [])
        if entry.get("enabled") and len(parameters) == 3:
            shortcuts[number] = (parameters[1], parameters[2])  # key code, modifiers
    return shortcuts


def arrows_are_on(hotkeys: dict) -> bool:
    return all(hotkeys.get(str(k), {}).get("enabled", True) for k in (LEFT_HOTKEY, RIGHT_HOTKEY))


# ---- macOS ----

ALL_SPACES = 7  # every kind of space


@functools.cache
def _frameworks() -> tuple:
    """macOS's graphics libraries, loaded on first use, so the tests also run elsewhere."""
    cg = ctypes.CDLL("/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics")
    cf = ctypes.CDLL("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation")
    cg._CGSDefaultConnection.restype = ctypes.c_int
    cg.CGSCopyManagedDisplaySpaces.restype = ctypes.c_void_p
    cg.CGSCopyManagedDisplaySpaces.argtypes = [ctypes.c_int]
    cg.CGSCopySpacesForWindows.restype = ctypes.c_void_p
    cg.CGSCopySpacesForWindows.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_void_p]
    cf.CFRelease.argtypes = [ctypes.c_void_p]
    return cg, cf


def _take(pointer: int | None):
    """Turn a list macOS handed over into a Python one, and let macOS's copy go."""
    import objc

    if not pointer:
        return []
    try:
        return objc.objc_object(c_void_p=pointer)  # this holds its own reference
    finally:
        _frameworks()[1].CFRelease(pointer)


def _windows() -> list[dict]:
    """Every ordinary window on every desktop, front first."""
    import Quartz

    options = Quartz.kCGWindowListOptionAll | Quartz.kCGWindowListExcludeDesktopElements
    own = os.getpid()
    windows = []
    for info in Quartz.CGWindowListCopyWindowInfo(options, Quartz.kCGNullWindowID) or []:
        bounds = info.get("kCGWindowBounds", {})
        if (info.get("kCGWindowLayer") != 0 or info.get("kCGWindowAlpha", 1) == 0
                or info.get("kCGWindowOwnerPID") == own
                or bounds.get("Width", 0) < MIN_WINDOW or bounds.get("Height", 0) < MIN_WINDOW):
            continue
        windows.append({
            "number": info["kCGWindowNumber"],
            # Some apps, like WhatsApp, start their name with an invisible character.
            "app": str(info.get("kCGWindowOwnerName", "")).strip("\u200e\u200f"),
            "title": str(info.get("kCGWindowName") or ""),
        })
    return windows


class Desktops:
    """Reads desktops and draws their pictures. One per server."""

    def __init__(self) -> None:
        self.cg = _frameworks()[0]
        self.connection = self.cg._CGSDefaultConnection()
        self.window_numbers: dict[int, list[int]] = {}  # space -> its windows, front first

    def read(self) -> list[dict]:
        from Foundation import NSArray

        spaces_of_windows: dict[int, list[dict]] = {}
        for window in _windows():
            one = NSArray.arrayWithObject_(window["number"])
            pointer = self.cg.CGSCopySpacesForWindows(self.connection, ALL_SPACES, objc_id(one))
            spaces = list(_take(pointer))
            if len(spaces) == 1:  # a window on every desktop, like a widget, tells them apart no better
                spaces_of_windows.setdefault(int(spaces[0]), []).append(window)
        self.window_numbers = {s: [w["number"] for w in ws] for s, ws in spaces_of_windows.items()}
        displays = _take(self.cg.CGSCopyManagedDisplaySpaces(self.connection))
        return read_displays(list(displays), spaces_of_windows)

    def picture(self, space_id: int) -> bytes | None:
        """A small JPEG of the desktop's windows, where they sit on the screen."""
        import Quartz

        numbers = self.window_numbers.get(space_id)
        if not numbers:
            return None
        screen = Quartz.CGDisplayBounds(Quartz.CGMainDisplayID())
        image = Quartz.CGWindowListCreateImageFromArray(
            screen, numbers, Quartz.kCGWindowImageBoundsIgnoreFraming | Quartz.kCGWindowImageNominalResolution)
        if not image:
            return None
        width = PREVIEW_WIDTH
        height = round(width * screen.size.height / screen.size.width)
        context = Quartz.CGBitmapContextCreate(None, width, height, 8, 0, Quartz.CGColorSpaceCreateDeviceRGB(),
                                               Quartz.kCGImageAlphaNoneSkipLast)
        Quartz.CGContextSetRGBFillColor(context, 0.07, 0.07, 0.08, 1)  # the space around the windows
        Quartz.CGContextFillRect(context, Quartz.CGRectMake(0, 0, width, height))
        Quartz.CGContextSetInterpolationQuality(context, Quartz.kCGInterpolationHigh)
        Quartz.CGContextDrawImage(context, Quartz.CGRectMake(0, 0, width, height), image)
        return _jpeg(Quartz.CGBitmapContextCreateImage(context))

    def go(self, space_id: int) -> None:
        import Quartz

        from mac import NEEDS_ACCESSIBILITY, MacError

        if not Quartz.CGPreflightPostEventAccess():
            Quartz.CGRequestPostEventAccess()
            raise MacError(NEEDS_ACCESSIBILITY)
        hotkeys = plistlib.loads(HOTKEYS.read_bytes()).get("AppleSymbolicHotKeys", {}) if HOTKEYS.exists() else {}
        shortcuts = read_shortcuts(hotkeys)
        keys = keys_to_reach(self.read(), space_id, shortcuts)
        if len(keys) > 1 and not arrows_are_on(hotkeys):
            raise MacError("Turn on Control-arrow for desktops in System Settings > Keyboard > Keyboard Shortcuts > Mission Control.")
        for i, (code, flags) in enumerate(keys):
            if i:
                time.sleep(STEP_GAP)
            for down in (True, False):
                event = Quartz.CGEventCreateKeyboardEvent(None, code, down)
                Quartz.CGEventSetFlags(event, flags)
                Quartz.CGEventPost(Quartz.kCGHIDEventTap, event)


def objc_id(value) -> int:
    import objc

    return objc.pyobjc_id(value)


def _jpeg(image) -> bytes | None:
    import Quartz
    from Foundation import NSMutableData

    data = NSMutableData.data()
    destination = Quartz.CGImageDestinationCreateWithData(data, "public.jpeg", 1, None)
    if not destination:
        return None
    Quartz.CGImageDestinationAddImage(destination, image, {Quartz.kCGImageDestinationLossyCompressionQuality: 0.6})
    Quartz.CGImageDestinationFinalize(destination)
    return bytes(data)
