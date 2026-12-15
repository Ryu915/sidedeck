"""The only file that talks to macOS. Everything else calls these functions."""

import subprocess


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
        raise MacError(result.stderr.strip() or "The Mac couldn't do that.")
    return result.stdout.rstrip("\n")


def run_applescript(script: str, *args: str) -> str:
    """Run AppleScript. Extra values arrive in the script as `argv`."""
    return _run(["osascript", "-e", script, *args])


def open_app(name: str) -> None:
    _run(["open", "-a", name])


def open_url(url: str) -> None:
    _run(["open", url])
