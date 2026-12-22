"""The only file that talks to macOS. Everything else calls these functions."""

import signal
import subprocess
import time
from datetime import datetime
from pathlib import Path

NEEDS_ACCESSIBILITY = (
    "Allow control in System Settings > Privacy & Security > Accessibility, then restart Sidedeck."
)
NEEDS_SCREEN_RECORDING = (
    "Allow it in System Settings > Privacy & Security > Screen Recording, then restart Sidedeck."
)


SETTLE = 0.5  # seconds for macOS to finish sliding to another desktop


class MacError(Exception):
    """Something went wrong on the Mac. The message is safe to show on the phone."""


def _run(command: list[str]) -> str:
    # A list of arguments (never one big string) means no shell is involved,
    # so text inside an argument can't turn into another command.
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=5)
    except subprocess.TimeoutExpired:
        raise MacError("The Mac took too long. Check it for a permission pop-up.")
    if result.returncode != 0:
        if "-1743" in result.stderr:  # macOS code for "automation not allowed"
            raise MacError(
                "Allow control in System Settings > Privacy & Security > Automation."
            )
        if "not allowed" in result.stderr:  # e.g. "not allowed to send keystrokes"
            raise MacError(NEEDS_ACCESSIBILITY)
        raise MacError(result.stderr.strip() or "The Mac couldn't do that.")
    return result.stdout.rstrip("\n")


def run_applescript(script: str, *args: str) -> str:
    """Run AppleScript. Extra values arrive in the script as `argv`."""
    return _run(["osascript", "-e", script, *args])


def open_app(name: str, background: bool = False, hidden: bool = False) -> None:
    """background keeps you in the app you're using. hidden also keeps its window out of
    sight, so macOS doesn't take you to the desktop it's on. Clicking its Dock icon shows it."""
    _run(["open", *(["-g"] if background else []), *(["-j"] if hidden else []), "-a", name])


def open_out_of_sight(name: str, bundle_id: str, watch: float = 5.0) -> None:
    """Open an app hidden, and keep you where you are.

    Some apps, like Spotify, ignore "open hidden" and bring themselves forward as they
    start. If the app is assigned to a desktop, macOS then slides over to it. So for a
    few seconds, hide it whenever it shows and hand the front back to the app you were
    using. You may see a quick slide there and back. Its Dock icon shows it again.
    """
    import AppKit  # imported here because it only exists on macOS

    before = AppKit.NSWorkspace.sharedWorkspace().frontmostApplication()
    open_app(name, background=True, hidden=True)
    if before is None or before.bundleIdentifier() == bundle_id:
        return  # you were using it, so leave it showing
    pulled_at = None  # when it last came forward, until you're sent back
    deadline = time.monotonic() + watch
    while time.monotonic() < deadline:
        for app in AppKit.NSRunningApplication.runningApplicationsWithBundleIdentifier_(bundle_id):
            if app.isActive():
                pulled_at = time.monotonic()
            if not app.isHidden():
                app.hide()
        # macOS finishes sliding to its desktop a moment after it comes forward. Going back
        # sooner is undone by the slide, so wait until it has settled.
        if pulled_at and time.monotonic() - pulled_at > SETTLE:
            # Bringing its windows forward is what takes macOS back to their desktop.
            before.activateWithOptions_(AppKit.NSApplicationActivateAllWindows | AppKit.NSApplicationActivateIgnoringOtherApps)
            pulled_at = None
        time.sleep(0.03)


def lock_screen() -> None:
    # Presses Control-Command-Q, the Mac's own lock shortcut.
    run_applescript(
        'tell application "System Events" to keystroke "q" using {control down, command down}'
    )


def sleep_display() -> None:
    _run(["pmset", "displaysleepnow"])


def _capture_path(folder: Path, kind: str) -> Path:
    import Quartz  # imported here because it only exists on macOS

    # Without permission macOS captures only the wallpaper, so check first.
    if not Quartz.CGPreflightScreenCaptureAccess():
        Quartz.CGRequestScreenCaptureAccess()
        raise MacError(NEEDS_SCREEN_RECORDING)
    folder.mkdir(parents=True, exist_ok=True)
    return folder / f"{kind} {datetime.now():%Y-%m-%d %H.%M.%S}"


def take_screenshot() -> None:
    path = _capture_path(Path.home() / "Pictures" / "Sidedeck", "Screenshot")
    _run(["screencapture", "-x", f"{path}.png"])  # -x means no shutter sound


class ScreenRecorder:
    """Records the main screen, without sound, using macOS's screencapture tool."""

    def __init__(self) -> None:
        self.process: subprocess.Popen | None = None

    @property
    def active(self) -> bool:
        return self.process is not None and self.process.poll() is None

    def start(self) -> None:
        path = _capture_path(Path.home() / "Movies" / "Sidedeck", "Recording")
        # It stops when it sees any typed input, so give it a pipe that stays silent.
        self.process = subprocess.Popen(
            ["screencapture", "-v", "-x", f"{path}.mov"],
            stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )

    def stop(self) -> None:
        if not self.active:
            return
        self.process.send_signal(signal.SIGINT)  # like Ctrl+C: finish the file, then quit
        try:
            self.process.wait(timeout=20)
        except subprocess.TimeoutExpired:
            self.process.kill()
            raise MacError("The recording didn't finish properly.")


def press_media_key(code: int) -> None:
    """Press a media key, such as Play on the top row of the keyboard."""
    import AppKit
    import Quartz

    # Without permission macOS ignores the key press silently, so check first.
    if not Quartz.CGPreflightPostEventAccess():
        Quartz.CGRequestPostEventAccess()
        raise MacError(NEEDS_ACCESSIBILITY)
    for phase in (0xA, 0xB):  # key down, then key up
        event = AppKit.NSEvent.otherEventWithType_location_modifierFlags_timestamp_windowNumber_context_subtype_data1_data2_(
            AppKit.NSEventTypeSystemDefined, (0, 0), phase << 8, 0, 0, None,
            8,  # subtype 8 means "media key"
            (code << 16) | (phase << 8),  # which key, and whether it's down or up
            -1,
        )
        Quartz.CGEventPost(Quartz.kCGHIDEventTap, event.CGEvent())
