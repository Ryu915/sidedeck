"""Lets the Mac's cursor slide off the screen's edge and onto the phone.

macOS can share mouse events through an "event tap". Two are used:
  - a listener, which only watches for a push against the edge
  - a blocker, which is on only while the cursor is on the phone, so your
    clicks go to the phone and not to whatever is behind the Mac's cursor
"""

import threading

from config import Settings
from crossing import Crossing
from mac import NEEDS_ACCESSIBILITY
from plugins.base import Plugin, to_int


class Cursor(Plugin):
    name = "cursor"
    interval = 10.0

    def __init__(self, settings: Settings) -> None:
        super().__init__()
        self.settings = settings
        self.crossing = Crossing()
        self.size: tuple[int, int] | None = None  # the phone's screen, once it tells us
        self.problem: str | None = None
        self.push = lambda message: None
        self.blocker = None
        self.actions = {"size": self.set_size}

    def set_size(self, value) -> None:
        if not isinstance(value, dict):
            raise ValueError("Expected a width and height")
        self.size = (to_int(value.get("w"), 100, 10_000), to_int(value.get("h"), 100, 10_000))
        if self.crossing.on_phone:
            self.release()  # the phone was turned, so the old position is meaningless

    def state(self) -> dict:
        return {"error": self.problem} if self.problem else {}

    def start(self, push) -> None:
        self.push = push
        # Event taps need a loop of their own, so they get a thread.
        threading.Thread(target=self.listen, daemon=True).start()

    def stop(self) -> None:
        if self.crossing.on_phone:
            self.release()

    def phone_left(self) -> None:
        """No phone is connected, so never leave the cursor stranded."""
        self.size = None
        self.stop()

    def listen(self) -> None:
        import Quartz as Q

        if not Q.CGPreflightPostEventAccess():
            Q.CGRequestPostEventAccess()
            self.problem = NEEDS_ACCESSIBILITY
            return

        moves = [Q.kCGEventMouseMoved, Q.kCGEventLeftMouseDragged, Q.kCGEventRightMouseDragged]
        others = [Q.kCGEventLeftMouseDown, Q.kCGEventLeftMouseUp, Q.kCGEventRightMouseDown,
                  Q.kCGEventRightMouseUp, Q.kCGEventScrollWheel]

        def add_tap(kind, types, callback):
            mask = sum(Q.CGEventMaskBit(t) for t in types)
            tap = Q.CGEventTapCreate(Q.kCGSessionEventTap, Q.kCGHeadInsertEventTap, kind, mask, callback, None)
            if tap:
                source = Q.CFMachPortCreateRunLoopSource(None, tap, 0)
                Q.CFRunLoopAddSource(Q.CFRunLoopGetCurrent(), source, Q.kCFRunLoopCommonModes)
            return tap

        def watch(_proxy, kind, event, _info):
            if kind == Q.kCGEventTapDisabledByTimeout:
                Q.CGEventTapEnable(listener, True)  # macOS pauses taps it thinks are slow
            elif not self.crossing.on_phone:
                self.watch_edge(Q, event)
            return event

        def block(_proxy, kind, event, _info):
            if kind in (Q.kCGEventTapDisabledByTimeout, Q.kCGEventTapDisabledByUserInput):
                if self.crossing.on_phone:
                    Q.CGEventTapEnable(self.blocker, True)
                return event
            if not self.crossing.on_phone:
                return event
            self.on_phone_event(Q, kind, event, moves)
            return None  # None swallows the event, so the Mac never sees it

        listener = add_tap(Q.kCGEventTapOptionListenOnly, moves, watch)
        self.blocker = add_tap(Q.kCGEventTapOptionDefault, moves + others, block)
        if not listener or not self.blocker:
            self.problem = NEEDS_ACCESSIBILITY
            return
        Q.CGEventTapEnable(self.blocker, False)
        Q.CFRunLoopRun()  # runs until Sidedeck closes

    def watch_edge(self, Q, event) -> None:
        edge = self.settings.values["cursorEdge"]
        if edge == "off" or not self.size:
            return
        sign = 1 if edge == "right" else -1
        point = Q.CGEventGetLocation(event)
        dx = Q.CGEventGetIntegerValueField(event, Q.kCGMouseEventDeltaX)
        # It's the real edge only if no other monitor continues beyond it.
        _, beyond, _ = Q.CGGetDisplaysWithPoint((point.x + sign * 2, point.y), 1, None, None)
        if not self.crossing.push_edge(dx * sign, at_edge=not beyond):
            return
        _, displays, _ = Q.CGGetDisplaysWithPoint(point, 1, None, None)
        if not displays:
            return
        self.screen = Q.CGDisplayBounds(displays[0])
        ratio = (point.y - self.screen.origin.y) / self.screen.size.height
        self.crossing.enter(edge, *self.size, ratio)
        Q.CGEventTapEnable(self.blocker, True)
        # Unhook the mouse from the Mac's cursor, which stays parked at the edge.
        Q.CGAssociateMouseAndMouseCursorPosition(False)
        self.push({"type": "cursor", **self.crossing.position()})

    def on_phone_event(self, Q, kind, event, moves) -> None:
        if kind in moves:
            dx = Q.CGEventGetIntegerValueField(event, Q.kCGMouseEventDeltaX)
            dy = Q.CGEventGetIntegerValueField(event, Q.kCGMouseEventDeltaY)
            if self.crossing.move(dx, dy):
                self.release()
            else:
                self.push({"type": "cursor", **self.crossing.position()})
        elif kind in (Q.kCGEventLeftMouseDown, Q.kCGEventLeftMouseUp):
            self.push({"type": "cursor", "pressed": kind == Q.kCGEventLeftMouseDown})
        elif kind == Q.kCGEventScrollWheel:
            amount = Q.CGEventGetIntegerValueField(event, Q.kCGScrollWheelEventPointDeltaAxis1)
            sideways = Q.CGEventGetIntegerValueField(event, Q.kCGScrollWheelEventPointDeltaAxis2)
            self.push({"type": "cursor", "scroll": -amount, "scrollX": -sideways})

    def release(self) -> None:
        """Give the cursor back to the Mac."""
        import Quartz as Q

        ratio = self.crossing.leave()
        Q.CGEventTapEnable(self.blocker, False)
        x = self.screen.origin.x + (self.screen.size.width - 6 if self.crossing.edge == "right" else 6)
        Q.CGWarpMouseCursorPosition((x, self.screen.origin.y + ratio * (self.screen.size.height - 1)))
        Q.CGAssociateMouseAndMouseCursorPosition(True)
        self.push({"type": "cursor", "hidden": True})
