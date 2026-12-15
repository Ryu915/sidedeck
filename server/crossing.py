"""Decides where the cursor is while it's on the phone.

This is plain arithmetic with no macOS code, so it can be tested anywhere.
"""

PUSH = 100  # how hard to push against the edge before crossing, in points
EXIT = 30  # how far past the phone's edge to push before going back


class Crossing:
    def __init__(self) -> None:
        self.on_phone = False
        self.pushed = 0.0
        self.x = self.y = 0.0
        self.width = self.height = 0.0

    def push_edge(self, outward: float, at_edge: bool) -> bool:
        """Call for each movement on the Mac. True means it's time to cross."""
        # Any movement away from the edge starts the count again, so only a
        # deliberate push crosses, not just touching a scrollbar.
        self.pushed = self.pushed + outward if at_edge and outward >= 0 else 0.0
        return self.pushed >= PUSH

    def enter(self, edge: str, width: float, height: float, y_ratio: float) -> None:
        self.on_phone, self.pushed = True, 0.0
        self.width, self.height = width, height
        # Leaving by the Mac's right edge means arriving at the phone's left edge.
        self.edge = edge
        self.x = 0.0 if edge == "right" else width
        self.y = y_ratio * height

    def move(self, dx: float, dy: float) -> bool:
        """Move on the phone. True means it went back through the edge it came from."""
        self.x += dx
        self.y = max(0.0, min(self.height - 1, self.y + dy))
        if self.edge == "right":
            leaving = self.x < -EXIT
            self.x = min(self.x, self.width - 1)
        else:
            leaving = self.x > self.width + EXIT
            self.x = max(self.x, 0.0)
        return leaving

    def leave(self) -> float:
        """Return how far down the phone it was, from 0 to 1."""
        self.on_phone = False
        return self.y / self.height if self.height else 0.5

    def position(self) -> dict:
        return {"x": round(max(0.0, min(self.width - 1, self.x)), 1), "y": round(self.y, 1)}
