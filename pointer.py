"""Опрос курсора/кликов на X11 (окно клики не ловит, поэтому спрашиваем root)."""
import gi
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk


class PointerInput:
    """Позиция курсора, скорость, простой, клики."""

    def __init__(self, gx, gy, w, h):
        self.gx, self.gy, self.w, self.h = gx, gy, w, h
        self.root = Gdk.get_default_root_window()
        self.display = Gdk.Display.get_default()
        self.dev = None
        try:
            seat = self.display.get_default_seat()
            if seat is not None:
                self.dev = seat.get_pointer()
        except Exception:
            self.dev = None
        self.nx = self.ny = 0.0
        self.speed = 0.0
        self.idle = 0.0
        self.clicked = False
        self._last = None
        self._btn = False

    def _position(self):
        """Возвращает (x, y, modifier_mask) разными путями PyGObject."""
        x = y = None
        mask = 0
        if self.dev is not None and self.root is not None:
            try:
                r = list(self.root.get_device_position(self.dev))
            except Exception:
                r = []
            if r:
                if not isinstance(r[0], int):      # (window, x, y, mask)
                    r = r[1:]
                if len(r) >= 2:
                    x, y = int(r[0]), int(r[1])
                if len(r) >= 3 and r[2] is not None:
                    mask = r[2]
        if x is None:
            try:
                pos = self.dev.get_position()       # (screen, x, y)
                x, y = int(pos[-2]), int(pos[-1])
            except Exception:
                x, y = self.gx + self.w / 2, self.gy + self.h / 2
        return x, y, mask

    def poll(self, dt):
        x, y, mask = self._position()
        if self._last is not None and dt > 0:
            v = ((x - self._last[0]) ** 2 + (y - self._last[1]) ** 2) ** 0.5 / dt
            self.speed += (v - self.speed) * min(1.0, dt * 8)
            self.idle = 0.0 if v > 3 else self.idle + dt
        self._last = (x, y)
        self.nx = max(-1.0, min(1.0, (x - self.gx - self.w / 2) / (self.w / 2)))
        self.ny = max(-1.0, min(1.0, (y - self.gy - self.h / 2) / (self.h / 2)))
        down = bool(mask & (Gdk.ModifierType.BUTTON1_MASK
                            | Gdk.ModifierType.BUTTON2_MASK
                            | Gdk.ModifierType.BUTTON3_MASK))
        self.clicked = down and not self._btn
        self._btn = down
        if self.clicked:
            self.idle = 0.0
        return self
