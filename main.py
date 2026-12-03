"""ASCII Eye — живые обои для Linux Mint (Cinnamon, X11).

Запуск:      python3 main.py
Остановка:   python3 main.py --stop
Статус:      python3 main.py --status
"""
import argparse
import math
import os
import pathlib
import signal
import sys
import time
import traceback

try:
    import cairo
    import gi
    gi.require_version("Gtk", "3.0")
    gi.require_version("Gdk", "3.0")
    from gi.repository import Gdk, GLib, Gtk
except Exception as exc:      # noqa: BLE001
    sys.stderr.write(
        "Не найдены GTK3/cairo для Python.\n"
        "Установи: sudo apt install python3-gi python3-gi-cairo "
        "gir1.2-gtk-3.0 python3-cairo\n"
        f"({exc})\n")
    raise SystemExit(1)

import x11desk
from config import load_config
from eye_model import EyeState
from glyphs import GlyphAtlas, find_font
from pointer import PointerInput
from renderer_ink import RendererInk

APP = "ascii-eye"
PIDFILE = pathlib.Path(os.environ.get("XDG_RUNTIME_DIR", "/tmp")) / (APP + ".pid")


# ---------------------------------------------------------------- pid helpers
def pid_alive(pid):
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    return True


def looks_like_ours(pid):
    """Не убить чужой процесс, если pid переиспользован."""
    try:
        raw = pathlib.Path(f"/proc/{pid}/cmdline").read_bytes()
    except OSError:
        return True
    return b"main.py" in raw or b"ascii" in raw.lower()


def read_pid():
    try:
        return int(PIDFILE.read_text().strip())
    except (OSError, ValueError):
        return 0


def stop():
    pid = read_pid()
    if not pid or not pid_alive(pid):
        PIDFILE.unlink(missing_ok=True)
        print("ASCII Eye не запущен.")
        return 0
    if not looks_like_ours(pid):
        PIDFILE.unlink(missing_ok=True)
        print("PID-файл устарел, чищу.")
        return 0
    try:
        os.kill(pid, signal.SIGTERM)
    except OSError as exc:
        print(f"Не удалось остановить (pid {pid}): {exc}")
        return 1
    for _ in range(40):
        if not pid_alive(pid):
            break
        time.sleep(0.05)
    else:
        try:
            os.kill(pid, signal.SIGKILL)
        except OSError:
            pass
    PIDFILE.unlink(missing_ok=True)
    print("ASCII Eye остановлен.")
    return 0


def status():
    pid = read_pid()
    if pid and pid_alive(pid) and looks_like_ours(pid):
        print(f"ASCII Eye работает (pid {pid}).")
        return 0
    print("ASCII Eye не запущен.")
    return 1


# ---------------------------------------------------------------- layout
def choose_layout(d, p, screen_w, screen_h):
    """Пиксели канвы + масштаб показа. Канва ограничена бюджетом пикселей."""
    cw = int(p.get("cell_w", d.get("cell_w", 8)))
    ch = int(p.get("cell_h", d.get("cell_h", 12)))
    w = p.get("canvas_w") or d.get("canvas_w")
    h = p.get("canvas_h") or d.get("canvas_h")
    if not w or not h:
        ar = float(d.get("canvas_aspect", 0.62))
        budget = float(d.get("canvas_pixels", 1_000_000))
        w = int(round(math.sqrt(max(10000.0, budget) / ar)))
        h = int(round(w * ar))
    w = max(cw * 20, min(int(w), int(screen_w)))
    h = max(ch * 20, min(int(h), int(screen_h)))
    cols, rows = max(20, w // cw), max(20, h // ch)
    w, h = cols * cw, rows * ch
    scale = min(screen_w * 0.96 / w, screen_h * 0.96 / h)
    scale = min(scale, float(d.get("max_upscale", 1.6)))
    scale = max(0.25, scale)
    return cw, ch, cols, rows, w, h, scale


# ---------------------------------------------------------------- window
class EyeWallpaper(Gtk.Window):
    def __init__(self, cfg, preset_name, fps_override=None):
        super().__init__()
        d, p = cfg.get("display", {}), cfg["presets"][preset_name]
        p = dict(p)
        p.setdefault("edge_fade", d.get("edge_fade", 0.06))
        self.d, self.p = d, p

        hints = {
            "desktop": Gdk.WindowTypeHint.DESKTOP,
            "dock": Gdk.WindowTypeHint.DOCK,
            "normal": Gdk.WindowTypeHint.NORMAL,
        }
        self.set_title("ASCII Eye")
        self.set_type_hint(hints.get(str(d.get("window_type", "desktop")).lower(),
                                     Gdk.WindowTypeHint.DESKTOP))
        self.set_decorated(False)
        self.set_resizable(False)
        self.set_keep_below(True)
        self.stick()
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_accept_focus(False)
        self.set_focus_on_map(False)

        disp = Gdk.Display.get_default()
        mon = None
        if disp is not None:
            mon = disp.get_primary_monitor() or (
                disp.get_monitor(0) if disp.get_n_monitors() > 0 else None)
        geo = mon.get_geometry() if mon is not None else None
        if geo is not None:
            self.sx, self.sy, self.sw, self.sh = geo.x, geo.y, geo.width, geo.height
        else:
            self.sx, self.sy, self.sw, self.sh = 0, 0, 1920, 1080
        if self.sw <= 0 or self.sh <= 0:
            self.sw, self.sh = 1920, 1080
        self.resize(self.sw, self.sh)
        self.move(self.sx, self.sy)

        cw, ch, cols, rows, w, h, scale = choose_layout(self.d, p, self.sw, self.sh)
        self.cw, self.ch = cw, ch
        self.canvas_w, self.canvas_h = w, h
        self.scale = scale
        self.disp_w = max(1, int(round(w * scale)))
        self.disp_h = max(1, int(round(h * scale)))
        self.offx = (self.sw - self.disp_w) // 2
        self.offy = (self.sh - self.disp_h) // 2

        mono = find_font(d.get("mono_font", "DejaVu Sans Mono"))
        rune = find_font(d.get("rune_font", "DejaVu Sans"), "16a0") or mono
        chars = (p.get("ramp", "") + p.get("runes", "") + p.get("halo_runes", "")
                 + "01/\\|-@%#*=.:,;+_~\"'◦·•")
        atlas = GlyphAtlas(chars, cw, ch, mono, rune)
        self.r = RendererInk(cols, rows, atlas, p,
                             d.get("brightness", p.get("brightness", 1.0)))
        self.surface = cairo.ImageSurface.create_for_data(
            self.r.buf, cairo.FORMAT_ARGB32, w, h, w * 4)

        self.bg = tuple(float(c) / 255.0 for c in self.r.pal["bg"])
        filt = str(d.get("scale_filter", "bilinear")).lower()
        self.filter = {
            "nearest": cairo.FILTER_NEAREST,
            "good": cairo.FILTER_GOOD,
            "fast": cairo.FILTER_FAST,
        }.get(filt, cairo.FILTER_BILINEAR)

        self.state = EyeState(p)
        self.ptr = PointerInput(self.sx, self.sy, self.sw, self.sh)
        self.paused = False
        self.pause_when_obscured = bool(d.get("pause_when_obscured", False))
        self._xlib = self._xdpy = None
        self._icons_done = False
        self._frames = 0
        self.t0 = self.last = time.monotonic()
        self.fps = int(fps_override or p.get("fps", d.get("fps", 24)))
        self.fps = max(1, min(self.fps, 120))
        self.idle_fps = float(d.get("idle_fps", 15) or 0)
        self.idle_after = float(d.get("idle_after", 90) or 90)

        self.add_events(Gdk.EventMask.VISIBILITY_NOTIFY_MASK)
        self.connect("visibility-notify-event", self.on_visibility)
        self.connect("realize", self.on_realize)
        self.connect("draw", self.on_draw)

        GLib.timeout_add(max(4, int(1000 / self.fps)), self.tick)

    def on_realize(self, *_):
        win = self.get_window()
        if win is not None:
            win.move_resize(self.sx, self.sy, self.sw, self.sh)
        GLib.timeout_add(800, self._log_window)
        # клики/колёсико проходят сквозь окно на рабочий стол
        self.input_shape_combine_region(cairo.Region())
        # Сами не опускаемся: на Cinnamon ниже лежат обои (csd-background).
        # desktop_icons = "above" дополнительно поднимает иконки Nemo над глазом.
        self._xlib, self._xdpy = x11desk.open_display()
        if str(self.d.get("desktop_icons", "hidden")).lower() == "above":
            for delay in (1200, 4000, 9000):
                GLib.timeout_add(delay, self._raise_icons)

    def _log_window(self):
        win = self.get_window()
        if win is not None:
            try:
                print(f"ASCII Eye: окно 0x{win.get_xid():x} "
                      f"нужно {self.sw}x{self.sh} в {self.sx},{self.sy}; "
                      f"факт {win.get_width()}x{win.get_height()}, "
                      f"viewable={win.is_viewable()}", flush=True)
            except Exception:      # noqa: BLE001
                traceback.print_exc()
        return False

    def _raise_icons(self):
        if self._icons_done or self._xlib is None:
            return False
        try:
            if x11desk.raise_nemo_icons(self._xlib, self._xdpy):
                self._icons_done = True
        except Exception:      # noqa: BLE001
            traceback.print_exc()
        return False

    def on_visibility(self, _w, ev):
        if self.pause_when_obscured:
            self.paused = ev.state == Gdk.VisibilityState.FULLY_OBSCURED

    def tick(self):
        """Кадр. Ошибка рендера не должна убивать таймер и оставлять пустое окно."""
        try:
            return self._tick()
        except Exception:      # noqa: BLE001
            traceback.print_exc()
            GLib.timeout_add(1000, self.tick)
            return False

    def _tick(self):
        now = time.monotonic()
        dt, self.last = min(now - self.last, 0.1), now
        if self.paused:
            GLib.timeout_add(250, self.tick)
            return False

        self.state.update(dt, self.ptr.poll(dt))
        self.r.render(self.state, now - self.t0)
        self.surface.mark_dirty()
        self.queue_draw()

        delay = 1000.0 / self.fps
        if (self.idle_fps > 0
                and self.ptr.idle > self.idle_after
                and self.state.glitch < 0.01
                and self.state.blink_p is None):
            delay = 1000.0 / self.idle_fps
        GLib.timeout_add(max(4, int(delay)), self.tick)
        return False

    def on_draw(self, _w, cr):
        try:
            self._paint(cr)
            if self._frames == 0:
                print("ASCII Eye: первый кадр отрисован", flush=True)
            self._frames += 1
        except Exception:      # noqa: BLE001
            traceback.print_exc()
            cr.set_source_rgb(0.0, 0.0, 0.0)
            cr.paint()

    def _paint(self, cr):
        cr.set_source_rgb(*self.bg)
        cr.paint()
        if self.scale != 1.0:
            cr.save()
            cr.translate(self.offx, self.offy)
            cr.scale(self.scale, self.scale)
            cr.set_source_surface(self.surface, 0, 0)
            cr.get_source().set_filter(self.filter)
            cr.paint()
            cr.restore()
        else:
            cr.set_source_surface(self.surface, self.offx, self.offy)
            cr.get_source().set_filter(self.filter)
            cr.paint()


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description="ASCII Eye — живые обои (Cinnamon/X11)")
    ap.add_argument("--stop", action="store_true", help="остановить запущенный экземпляр")
    ap.add_argument("--status", action="store_true", help="проверить, запущен ли")
    ap.add_argument("--config", help="путь к config.toml")
    ap.add_argument("--preset", help="имя пресета из config.toml")
    ap.add_argument("--fps", type=int, help="переопределить fps")
    a = ap.parse_args()

    if a.stop:
        return stop()
    if a.status:
        return status()

    pid = read_pid()
    if pid and pid_alive(pid) and looks_like_ours(pid):
        print(f"ASCII Eye уже запущен (pid {pid}).")
        return 0
    PIDFILE.unlink(missing_ok=True)

    cfg = load_config(a.config)
    preset = a.preset or cfg.get("eye", {}).get("preset", "crimson_ink")
    if preset not in cfg.get("presets", {}):
        sys.stderr.write(f"Нет пресета '{preset}' в config.toml\n")
        return 2

    win = EyeWallpaper(cfg, preset, a.fps)
    win.connect("destroy", lambda *_: Gtk.main_quit())
    win.show_all()
    PIDFILE.write_text(str(os.getpid()))

    for s in (signal.SIGTERM, signal.SIGINT):
        GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, s, Gtk.main_quit)
    Gtk.main()
    PIDFILE.unlink(missing_ok=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
