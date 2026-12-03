import os
import subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFont

LINUX_FONTS = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
    "/usr/share/fonts/TTF/DejaVuSansMono.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf",
    "/usr/share/fonts/truetype/ubuntu/UbuntuMono-R.ttf",
]
LINUX_RUNE_FONTS = [
    "/usr/share/fonts/truetype/noto/NotoSansRunic-Regular.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansSymbols2-Regular.ttf",
]


def _fc_match(name, charset=None):
    query = f"{name}:charset={charset}" if charset else name
    try:
        out = subprocess.run(["fc-match", "-f", "%{file}", query],
                             capture_output=True, text=True, timeout=3).stdout.strip()
        if out and os.path.exists(out):
            return out
    except Exception:
        pass
    return None


def find_font(name, charset=None):
    """Файл шрифта по имени; charset (hex кодпоинта) гарантирует наличие символа."""
    out = _fc_match(name, charset)
    if out:
        return out
    # Windows fallback (для превью)
    fonts = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")
    candidates = LINUX_RUNE_FONTS if charset else LINUX_FONTS
    win = [
        os.path.join(fonts, "NotoSansRunic-Regular.ttf") if charset
        else os.path.join(fonts, "consola.ttf"),
        os.path.join(fonts, "seguisym.ttf") if charset
        else os.path.join(fonts, "lucon.ttf"),
        os.path.join(fonts, "consola.ttf"),
    ]
    for c in candidates + win:
        if c and os.path.exists(c):
            return c
    return LINUX_FONTS[0]


class GlyphAtlas:
    """Маски символов (N, ch, cw), uint8. Индекс 0 = пробел."""

    def __init__(self, chars, cw, ch, mono_font, rune_font):
        self.cw, self.ch = cw, ch
        self.chars = [" "] + [c for c in dict.fromkeys(chars) if c != " "]
        self.index = {c: i for i, c in enumerate(self.chars)}
        size = max(4, int(ch * 0.95))
        fm = ImageFont.truetype(mono_font, size)
        fr = ImageFont.truetype(rune_font or mono_font, size)
        atlas = np.zeros((len(self.chars), ch, cw), np.uint8)
        for i, c in enumerate(self.chars):
            if c == " ":
                continue
            font = fr if 0x16A0 <= ord(c) <= 0x16FF else fm
            l, t, r, b = font.getbbox(c)
            gw, gh = max(r - l, 1), max(b - t, 1)
            tmp = Image.new("L", (gw, gh), 0)
            ImageDraw.Draw(tmp).text((-l, -t), c, fill=255, font=font)
            k = min(1.0, (cw - 1) / gw, ch / gh)       # руны шире ячейки — ужимаем
            if k < 1.0:
                tmp = tmp.resize((max(1, int(gw * k)), max(1, int(gh * k))), Image.LANCZOS)
            img = Image.new("L", (cw, ch), 0)
            img.paste(tmp, ((cw - tmp.width) // 2, (ch - tmp.height) // 2))
            atlas[i] = np.asarray(img)
        self.atlas = atlas

    def idx(self, s):
        return np.array([self.index[c] for c in s if c != " " and c in self.index], np.int32)
