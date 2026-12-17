"""Please Wait: wait an hour, or drag the needle to FINISH. Gently. Very gently."""

from __future__ import annotations

TRACK_W = 76
SLIP_DROP = 0.1


class NeedleModel:
    def __init__(self, total: float = 3600, max_drag_speed: float = 0.08,
                 slip_rate: float = 0.25) -> None:
        self.total = total
        self.max_drag_speed = max_drag_speed
        self.slip_rate = slip_rate
        self.elapsed = 0.0
        self.pos = 0.0
        self.held = False

    @property
    def floor(self) -> float:
        return min(1.0, self.elapsed / self.total)

    @property
    def finished(self) -> bool:
        return self.pos >= 1.0

    def tick(self, dt: float) -> None:
        self.elapsed += dt
        if not self.held:
            self.pos -= self.slip_rate * dt
        self.pos = max(self.pos, self.floor)

    def grab(self) -> None:
        self.held = True

    def release(self) -> None:
        self.held = False

    def drag_to(self, frac: float, dt: float) -> None:
        if not self.held:
            return
        frac = min(1.0, max(0.0, frac))
        delta = frac - self.pos
        if delta > 0 and (dt <= 0 or delta / dt > self.max_drag_speed):
            self.held = False
            self.pos = max(self.floor, self.pos - SLIP_DROP)
            return
        self.pos = max(frac, self.floor)
