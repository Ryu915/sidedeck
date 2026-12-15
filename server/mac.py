"""The only file that talks to macOS. Everything else calls these functions."""

import subprocess
from datetime import datetime
from pathlib import Path

NEEDS_ACCESSIBILITY = (
    "Allow control in System Settings > Privacy & Security > Accessibility, then restart Sidedeck."
)
NEEDS_SCREEN_RECORDING = (
    "Allow it in System Settings > Privacy & Security > Screen Recording, then restart Sidedeck."
)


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


def open_app(name: str) -> None:
    _run(["open", "-a", name])


def open_url(url: str) -> None:
    _run(["open", url])


def lock_screen() -> None:
    # Presses Control-Command-Q, the Mac's own lock shortcut.
    run_applescript(
        'tell application "System Events" to keystroke "q" using {control down, command down}'
    )


def sleep_display() -> None:
    _run(["pmset", "displaysleepnow"])


def take_screenshot() -> Path:
    import Quartz  # imported here because it only exists on macOS

    # Without permission macOS captures only the wallpaper, so check first.
    if not Quartz.CGPreflightScreenCaptureAccess():
        Quartz.CGRequestScreenCaptureAccess()
        raise MacError(NEEDS_SCREEN_RECORDING)
    folder = Path.home() / "Pictures" / "Sidedeck"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"Screenshot {datetime.now():%Y-%m-%d %H.%M.%S}.png"
    _run(["screencapture", "-x", str(path)])  # -x means no shutter sound
    return path
