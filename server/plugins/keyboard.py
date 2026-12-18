"""Sends the Mac's keyboard to a note on the phone.

Like the cursor, this uses an "event tap", here one that takes key presses
before the Mac sees them. Losing your keyboard would be far worse than losing
your cursor, so there are several ways out, and none of them needs the phone:
  - Esc, switching app, or clicking anything on the Mac
  - the phone must ask again every few seconds, or the keyboard comes back
"""

import threading
import time

from mac import NEEDS_ACCESSIBILITY
from plugins.base import Plugin
from typing_keys import read_key

LEASE = 5.0  # seconds until the keyboard comes back, unless the phone asks again
COPY_TIME = 3.0  # the phone may set the clipboard only this soon after Command-C
MAX_COPY = 100_000


class Keyboard(Plugin):
    name = "keyboard"
    interval = 10.0

    def __init__(self) -> None:
        super().__init__()
        self.actions = {"typing": self.set_typing, "copied": self.copied}
        self.problem: str | None = "Starting"
        self.push = lambda message: None
        self.tap = None
        self.until = 0.0  # when the phone's turn with the keyboard ends
        self.copy_until = 0.0
        self.held: set[int] = set()  # keys whose press we took, so we take the release too

    def state(self) -> dict:
        return {"ready": not self.problem}

    @property
    def typing(self) -> bool:
        return time.monotonic() < self.until

    def set_typing(self, value) -> None:
        if value is True and not self.problem:
            self.until = time.monotonic() + LEASE
            self.enable(True)
        else:
            self.release()

    def release(self) -> None:
        self.until = 0.0
        self.held.clear()
        self.enable(False)

    def enable(self, on: bool) -> None:
        if self.tap:
            import Quartz as Q

            Q.CGEventTapEnable(self.tap, on)

    def phone_left(self) -> None:
        self.release()

    def stop(self) -> None:
        self.release()

    def give_back(self) -> None:
        """Return the keyboard from the Mac's side, and tell the phone."""
        if self.until:
            self.release()
            self.push({"type": "key", "key": "stop"})

    def press(self, code: int, flags: int, text: str) -> bool:
        """Handle a key press. True means the phone took it, so the Mac shouldn't have it."""
        if not self.typing:
            self.give_back()  # the phone went quiet
            return False
        answer = read_key(code, flags, text)
        if answer in ("stop", "leave"):
            self.give_back()
            return answer == "stop"
        if answer == "pass":
            return False
        self.held.add(code)
        if answer == "drop":
            return True
        if answer["key"] == "paste":
            # Reading the clipboard can be slow, and a slow tap gets switched off.
            threading.Thread(target=self.paste, daemon=True).start()
            return True
        if answer["key"] in ("copy", "cut"):
            self.copy_until = time.monotonic() + COPY_TIME
        self.push({"type": "key", **answer})
        return True

    def paste(self) -> None:
        import AppKit

        board = AppKit.NSPasteboard.generalPasteboard()
        text = board.stringForType_(AppKit.NSPasteboardTypeString)
        if text:
            self.push({"type": "key", "key": "text", "text": str(text)[:MAX_COPY]})

    def copied(self, value) -> None:
        """Put the phone's selected text on the clipboard, but only just after Command-C."""
        if not isinstance(value, str) or not value or len(value) > MAX_COPY:
            raise ValueError("Nothing to copy")
        if time.monotonic() > self.copy_until:
            raise ValueError("Press Command-C first")
        self.copy_until = 0.0
        import AppKit

        board = AppKit.NSPasteboard.generalPasteboard()
        board.clearContents()
        board.setString_forType_(value, AppKit.NSPasteboardTypeString)

    def start(self, push) -> None:
        self.push = push
        threading.Thread(target=self.listen, daemon=True).start()

    def listen(self) -> None:
        try:
            import Quartz as Q
        except ImportError:  # not a Mac, such as when the tests run on GitHub
            return
        if not Q.CGPreflightPostEventAccess():
            self.problem = NEEDS_ACCESSIBILITY
            return

        def on_key(_proxy, kind, event, _info):
            if kind in (Q.kCGEventTapDisabledByTimeout, Q.kCGEventTapDisabledByUserInput):
                if self.typing:
                    Q.CGEventTapEnable(self.tap, True)
                return event
            code = Q.CGEventGetIntegerValueField(event, Q.kCGKeyboardEventKeycode)
            if kind == Q.kCGEventKeyUp:
                taken = code in self.held
                self.held.discard(code)
                return None if taken else event
            _, text = Q.CGEventKeyboardGetUnicodeString(event, 20, None, None)
            return None if self.press(code, Q.CGEventGetFlags(event), text or "") else event

        def on_click(_proxy, kind, event, _info):
            if kind in (Q.kCGEventTapDisabledByTimeout, Q.kCGEventTapDisabledByUserInput):
                Q.CGEventTapEnable(clicks, True)
            else:
                self.give_back()
            return event

        def add_tap(place, option, kinds, callback):
            mask = sum(Q.CGEventMaskBit(k) for k in kinds)
            tap = Q.CGEventTapCreate(Q.kCGSessionEventTap, place, option, mask, callback, None)
            if tap:
                source = Q.CFMachPortCreateRunLoopSource(None, tap, 0)
                Q.CFRunLoopAddSource(Q.CFRunLoopGetCurrent(), source, Q.kCFRunLoopCommonModes)
            return tap

        tap = add_tap(Q.kCGHeadInsertEventTap, Q.kCGEventTapOptionDefault,
                      [Q.kCGEventKeyDown, Q.kCGEventKeyUp], on_key)
        # Last in line, so it never sees clicks that cursor.py sent to the phone.
        clicks = add_tap(Q.kCGTailAppendEventTap, Q.kCGEventTapOptionListenOnly,
                         [Q.kCGEventLeftMouseDown, Q.kCGEventRightMouseDown], on_click)
        if not tap or not clicks:
            self.problem = NEEDS_ACCESSIBILITY
            return
        Q.CGEventTapEnable(tap, False)
        self.tap, self.problem = tap, None
        Q.CFRunLoopRun()  # runs until Sidedeck closes
