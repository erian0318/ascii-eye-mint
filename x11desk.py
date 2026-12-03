"""Слой рабочего стола Cinnamon через libX11 (ctypes, без внешних утилит).

На Cinnamon обои рисует csd-background, иконки — nemo-desktop, а порядок
внутри слоя DESKTOP задаёт Muffin (MetaStack), но не X11. Поэтому:

* своё окно нельзя опускать в самый низ — там его закрывают обои;
* единственный надёжный способ положить иконки Nemo поверх своего окна —
  один раз пересоздать (unmap/map) окно nemo-desktop.
"""
import ctypes
import ctypes.util
import time


class _XClassHint(ctypes.Structure):
    _fields_ = [("res_name", ctypes.c_char_p), ("res_class", ctypes.c_char_p)]


def open_display():
    """Возвращает (libX11, Display*) или (None, None), если X11 недоступен."""
    path = ctypes.util.find_library("X11")
    if not path:
        return None, None
    lib = ctypes.CDLL(path)
    lib.XOpenDisplay.argtypes = [ctypes.c_char_p]
    lib.XOpenDisplay.restype = ctypes.c_void_p
    lib.XCloseDisplay.argtypes = [ctypes.c_void_p]
    lib.XDefaultRootWindow.argtypes = [ctypes.c_void_p]
    lib.XDefaultRootWindow.restype = ctypes.c_ulong
    lib.XQueryTree.argtypes = [
        ctypes.c_void_p, ctypes.c_ulong,
        ctypes.POINTER(ctypes.c_ulong), ctypes.POINTER(ctypes.c_ulong),
        ctypes.POINTER(ctypes.POINTER(ctypes.c_ulong)),
        ctypes.POINTER(ctypes.c_uint)]
    lib.XQueryTree.restype = ctypes.c_int
    lib.XGetClassHint.argtypes = [
        ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(_XClassHint)]
    lib.XGetClassHint.restype = ctypes.c_int
    lib.XGetGeometry.argtypes = [
        ctypes.c_void_p, ctypes.c_ulong,
        ctypes.POINTER(ctypes.c_ulong), ctypes.POINTER(ctypes.c_int),
        ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ctypes.c_uint),
        ctypes.POINTER(ctypes.c_uint), ctypes.POINTER(ctypes.c_uint),
        ctypes.POINTER(ctypes.c_uint)]
    lib.XGetGeometry.restype = ctypes.c_int
    lib.XUnmapWindow.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
    lib.XMapWindow.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
    lib.XSync.argtypes = [ctypes.c_void_p, ctypes.c_int]
    lib.XFree.argtypes = [ctypes.c_void_p]
    dpy = lib.XOpenDisplay(None)
    if not dpy:
        return None, None
    return lib, dpy


def find_nemo(lib, dpy):
    """XID самого большого окна с WM_CLASS, содержащим nemo-desktop."""
    root = lib.XDefaultRootWindow(dpy)
    tr = ctypes.c_ulong()
    par = ctypes.c_ulong()
    children = ctypes.POINTER(ctypes.c_ulong)()
    count = ctypes.c_uint()
    if not lib.XQueryTree(dpy, root, ctypes.byref(tr), ctypes.byref(par),
                          ctypes.byref(children), ctypes.byref(count)):
        return 0
    best = 0
    best_area = 0
    try:
        for i in range(count.value):
            win = int(children[i])
            hint = _XClassHint()
            if not lib.XGetClassHint(dpy, win, ctypes.byref(hint)):
                continue
            name = (hint.res_name or b"").decode("utf-8", "ignore")
            if hint.res_name:
                lib.XFree(ctypes.cast(hint.res_name, ctypes.c_void_p))
            if hint.res_class:
                lib.XFree(ctypes.cast(hint.res_class, ctypes.c_void_p))
            if "nemo-desktop" not in name:
                continue
            r = ctypes.c_ulong()
            x = ctypes.c_int()
            y = ctypes.c_int()
            w = ctypes.c_uint()
            h = ctypes.c_uint()
            bw = ctypes.c_uint()
            depth = ctypes.c_uint()
            if not lib.XGetGeometry(dpy, win, ctypes.byref(r), ctypes.byref(x),
                                    ctypes.byref(y), ctypes.byref(w),
                                    ctypes.byref(h), ctypes.byref(bw),
                                    ctypes.byref(depth)):
                continue
            area = int(w.value) * int(h.value)
            if area > best_area:
                best, best_area = win, area
    finally:
        if children:
            lib.XFree(children)
    return best


def raise_nemo_icons(lib, dpy):
    """Один unmap/map окна nemo-desktop: иконки оказываются над нашей сценой.

    Повторять не нужно — от частых remap иконки мигают. Возвращает True,
    если окно найдено и пересоздано.
    """
    win = find_nemo(lib, dpy)
    if not win:
        return False
    lib.XUnmapWindow(dpy, win)
    lib.XSync(dpy, 0)
    time.sleep(0.25)
    lib.XMapWindow(dpy, win)
    lib.XSync(dpy, 0)
    return True
