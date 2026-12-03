"""Crimson ink renderer: 3-tone gothic xerox eye made of tiny glyphs."""
import math
import numpy as np


def rgb(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], np.float32)


BAYER4 = np.array([[0, 8, 2, 10],
                   [12, 4, 14, 6],
                   [3, 11, 1, 9],
                   [15, 7, 13, 5]], np.float32) / 16.0

# трещины по «коже» вокруг глаза (x в долях W, y в долях Hh)
SKIN_CRACKS = [
    [(-1.02, -0.55), (-1.22, -1.30), (-1.08, -2.05), (-1.34, -2.75)],
    [(1.00, -0.80), (1.28, -1.45), (1.12, -2.15), (1.38, -2.85)],
    [(-0.72, 1.05), (-0.92, 1.75), (-0.70, 2.35), (-0.96, 3.00)],
    [(0.64, 1.15), (0.48, 1.85), (0.74, 2.45), (0.54, 3.05)],
    [(-0.18, -1.00), (-0.04, -1.65), (0.10, -2.20)],
    [(0.35, 0.95), (0.55, 1.45), (0.42, 1.95)],
    [(-0.55, -0.95), (-0.70, -1.35)],
]

# вены на склере
VEINS = [
    [(-0.95, 0.10), (-0.70, 0.22), (-0.48, 0.12), (-0.30, 0.20)],
    [(0.94, -0.12), (0.72, -0.22), (0.52, -0.10), (0.36, -0.18)],
    [(-0.85, 0.55), (-0.62, 0.48), (-0.45, 0.58)],
    [(0.88, 0.50), (0.66, 0.42), (0.50, 0.52)],
]


class RendererInk:
    def __init__(self, cols, rows, atlas, p, brightness=1.0):
        self.cols, self.rows, self.atlas, self.p = cols, rows, atlas, p
        self.cw, self.ch = atlas.cw, atlas.ch
        cw, ch = self.cw, self.ch
        rr, cc = np.mgrid[0:rows, 0:cols]
        self.rr, self.cc = rr.astype(np.int32), cc.astype(np.int32)
        self.X = ((cc + 0.5) * cw - cols * cw / 2).astype(np.float32)
        self.Y = ((rr + 0.5) * ch - rows * ch / 2).astype(np.float32)
        self.W = p.get("size_frac", 0.9) * cols * cw / 2
        self.Hh = self.W * p.get("aspect", 0.36)
        self.R = p.get("iris_frac", 0.8) * self.Hh
        self.pal = {k: rgb(v) for k, v in p["palette"].items()}
        self.brightness = brightness
        self.rng = np.random.default_rng(11)
        self.u = self.rng.random((rows, cols)).astype(np.float32)
        self.u2 = self.rng.random((rows, cols)).astype(np.float32)
        self.u3 = self.rng.random((rows, cols)).astype(np.float32)
        self.bit = self.rng.integers(0, 2, (rows, cols)).astype(np.int8)

        d = np.hypot(self.X / (cols * cw / 2), self.Y / (rows * ch / 2))
        self.vig = np.clip(1 - p.get("vignette", 0.25) * d ** 2, 0, 1).astype(np.float32)

        self.g = {c: atlas.index[c] for c in "#@*=-.%:" if c in atlas.index}
        self.dig = atlas.idx("01")
        self.ramp_idx = atlas.idx(p.get("ink_ramp", p["ramp"]))
        self.glitch_amt = float(p.get("glitch", 0.5))
        self.dither = np.tile(BAYER4, (rows // 4 + 1, cols // 4 + 1))[:rows, :cols]
        # та же атласная маска в uint16 — чтобы не конвертировать её каждый кадр
        self.atlas_u16 = atlas.atlas.astype(np.uint16)

        # мягкое затухание к краям канвы: шов с чёрным окном не виден
        fade = float(p.get("edge_fade", 0.06))
        if fade > 0.001:
            fx = np.clip(np.minimum(np.arange(cols), cols - 1 - np.arange(cols))
                         / (fade * cols), 0.0, 1.0)
            fy = np.clip(np.minimum(np.arange(rows), rows - 1 - np.arange(rows))
                         / (fade * rows), 0.0, 1.0)
            m = np.minimum(fx[None, :], fy[:, None])
            self.fade = (m * m * (3.0 - 2.0 * m)).astype(np.float32)
        else:
            self.fade = None

        self.buf = np.zeros((rows * ch, cols * cw, 4), np.uint8)
        bg = rgb(p["palette"]["bg"])
        self.buf[..., :3] = bg[::-1].astype(np.uint8)
        self.buf[..., 3] = 255
        self.blank = self.buf.copy()
        self.v = self.buf.reshape(rows, ch, cols, cw, 4).transpose(0, 2, 1, 3, 4)

        # --- precomputed static fields (saves per-frame work) ---
        self.ax = np.abs(self.X / self.W)
        self.inx = self.ax < 1
        self.ylim1 = self.Hh * (1 - self.ax ** 2)
        self.sph = np.clip(1 - (self.X / self.W) ** 2 - 0.5 * (self.Y / self.Hh) ** 2, 0, 1)
        self.scl_base = 0.40 + 0.60 * self.sph ** 1.15
        self.skin_zone = np.clip(1.0 - (self.X / (self.W * 1.55)) ** 2
                                 - (self.Y / (self.Hh * 4.6)) ** 2, 0, 1) ** 0.7
        self.grain = self.u * 0.65 + self.u2 * 0.35
        self.crack_cells = [self._cells_of(pts, self.W, self.Hh) for pts in SKIN_CRACKS]
        self.vein_cells = [self._cells_of(pts, self.W, self.Hh) for pts in VEINS]
        self.amb_phase = (self.cc * 0.73 + self.rr * 1.91)
        self.amb_n = (np.sin(self.amb_phase)
                      + np.cos(self.cc * 1.37)
                      + np.sin(self.rr * 0.62))
        self.amb_a0 = 0.5 + 0.5 * np.sin(self.cc * 0.2)
        self.ember_phase = self.u3 * 20.0
        self.G_skin, self.C_skin = self._build_skin()

    def _build_skin(self):
        """Static maroon stipple + cracks, computed once."""
        pal = self.pal
        rows, cols = self.rows, self.cols
        G = np.zeros((rows, cols), np.int32)
        C = np.zeros((rows, cols, 3), np.float32)
        inside0 = self.inx & (np.abs(self.Y) < self.ylim1)
        base = (~inside0) & (self.skin_zone > 0.06) & (self.grain < (0.66 + 0.30 * self.skin_zone))
        tone = 0.10 + 0.20 * self.u3
        idx = self._ramp(tone)
        G[base] = idx[base]
        C[base] = pal.get("skin", pal["outline"])
        C[base] *= (0.45 + 0.55 * self.skin_zone[base])[:, None]
        fleck = (~inside0) & (self.skin_zone > 0.02) & \
            (self.u < (0.035 + 0.14 * self.skin_zone * (0.4 + 0.6 * self.u2)))
        tone = 0.40 + 0.55 * self.u3
        idx = self._ramp(tone)
        G[fleck] = idx[fleck]
        C[fleck] = pal.get("skin_hi", pal["crack"])
        C[fleck] *= (0.45 + 0.55 * self.skin_zone[fleck])[:, None]
        for cx, cy, cg in self.crack_cells:
            keep = ~inside0[cy, cx]
            cx, cy, cg = cx[keep], cy[keep], cg[keep]
            if len(cx):
                G[cy, cx] = cg
                C[cy, cx] = pal.get("crack", pal["outline"]) * \
                    (0.55 + 0.45 * self.rng.random(len(cx)))[:, None]
        return G, C

    # ---------- helpers ----------
    def _ramp(self, b):
        n = len(self.ramp_idx)
        arr = np.asarray(b, dtype=np.float32)
        if arr.ndim == 2:
            arr = arr + (self.dither - 0.5) * 0.22   # ordered dither breaks bands
        if n == 0:
            return np.zeros(arr.shape, np.int32)
        return self.ramp_idx[np.clip((arr * n).astype(np.int32), 0, n - 1)]

    def _cells_of(self, pts, xmul, ymul):
        xs, ys, gl = [], [], []
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            dx, dy = (x1 - x0) * xmul, (y1 - y0) * ymul
            n = max(2, int(math.hypot(dx, dy) / (self.ch * 0.7)))
            if abs(dy) > 2 * abs(dx):
                ch_ = "|"
            elif abs(dx) > 2 * abs(dy):
                ch_ = "-"
            else:
                ch_ = "\\" if dx * dy > 0 else "/"
            for i in range(n):
                f = i / n
                xs.append(x0 + (x1 - x0) * f)
                ys.append(y0 + (y1 - y0) * f)
                gl.append(ch_)
        cx = np.floor(np.array(xs) * xmul / self.cw + self.cols / 2).astype(int)
        cy = np.floor(np.array(ys) * ymul / self.ch + self.rows / 2).astype(int)
        ok = (cx >= 0) & (cx < self.cols) & (cy >= 0) & (cy < self.rows)
        cx, cy = cx[ok], cy[ok]
        gidx = np.array([self.atlas.index[c] for c in gl if c in self.atlas.index], np.int32)
        gidx = gidx[ok]
        return cx, cy, gidx

    def _pupil_r(self, xs, ys, dil):
        shape = self.p.get("pupil_shape", "round")
        if shape == "slit":
            t = np.clip(np.abs(ys) / (0.85 * self.R), 0, 1)
            pv = np.abs(xs) / (0.17 * self.R * dil * (1 - t ** 2) + 1e-3)
            return np.where(np.abs(ys) > 0.85 * self.R, 9.0, pv)
        if shape == "diamond":
            return np.abs(xs) / (0.30 * self.R * dil) + np.abs(ys) / (0.62 * self.R * dil)
        return np.hypot(xs, ys) / (0.32 * self.R * dil)

    # ---------- frame ----------
    def render(self, st, t):
        cw, ch, X, Y, W, Hh, R = self.cw, self.ch, self.X, self.Y, self.W, self.Hh, self.R
        pal, rows, cols = self.pal, self.rows, self.cols

        def put(m, g, color, k=1.0):
            if m is None:
                return
            if not m.any():
                return
            if isinstance(g, np.ndarray) and g.ndim > 0:
                G[m] = g[m]
            else:
                G[m] = int(g)
            if isinstance(color, np.ndarray) and color.ndim == 3:
                C[m] = color[m]
            else:
                C[m] = color
            if isinstance(k, np.ndarray):
                C[m] *= k[m][:, None]
            else:
                C[m] *= k

        xn = X / W
        ax = self.ax
        inx = self.inx
        ylim = self.ylim1 * st.lid
        ay = np.abs(Y)
        inside = inx & (ay < ylim)
        ylim_e = np.maximum(ylim, ch * 0.5)

        # ================= SKIN (precomputed static layer) =================
        G = self.G_skin.copy()
        C = self.C_skin.copy()
        G[inside] = 0
        C[inside] = 0

        # ================= SCLERA =================
        b = self.scl_base.copy()
        # тень у верхнего века
        b *= 0.82 + 0.18 * np.clip((Y / Hh) * 0.5 + 0.5, 0, 1)
        shadow = np.exp(-((ay - ylim_e) / (ch * 2.2)) ** 2)
        b = b * (1 - 0.55 * shadow * (Y < 0))
        b = np.clip(b + 0.03, 0, 1)
        put(inside, self._ramp(b), pal["sclera"], 1.0)

        # вены на склере
        for cx, cy, cg in self.vein_cells:
            if len(cx) == 0:
                continue
            keep = inside[cy, cx]
            cx, cy, cg = cx[keep], cy[keep], cg[keep]
            if len(cx):
                G[cy, cx] = cg
                C[cy, cx] = pal.get("vein", pal["crack"]) * (0.30 + 0.30 * self.rng.random(len(cx)))[:, None]

        # ================= IRIS =================
        gx, gy = st.gaze
        ix, iy = gx * W * 0.50, gy * Hh * 0.38
        sx = max(0.58, math.sqrt(max(0.0, 1 - (gx * 0.8) ** 2)))
        sy = max(0.58, math.sqrt(max(0.0, 1 - (gy * 0.65) ** 2)))
        xs, ys = (X - ix) / sx, (Y - iy) / sy
        rad = np.hypot(xs, ys) / R
        iris = inside & (rad < 1.0)
        th = np.arctan2(ys, xs)

        # радиальные волокна + кольца
        fib = 0.5 + 0.5 * np.sin(th * 95 + rad * 10 + 1.2 * np.sin(th * 17 + 0.7))
        fib2 = 0.5 + 0.5 * np.sin(th * 33 - rad * 20)
        ring = 0.5 + 0.5 * np.sin(rad * 28)
        tone = 0.42 + 0.45 * fib + 0.10 * fib2 + 0.06 * ring + 0.10 * (1 - rad)
        limbal = np.exp(-((rad - 0.31) / 0.040) ** 2)
        rim = np.clip((rad - 0.84) / 0.16, 0, 1)
        tone = tone * (1 - 0.55 * limbal) * (1 - 0.50 * rim) * (1 - 0.18 * rad ** 3)
        tone = np.clip(tone, 0, 1)
        mix = np.clip(0.62 + 0.60 * fib, 0, 1)[..., None]
        icol = pal["iris_inner"][None, None, :] * (1 - mix) + pal["iris_outer"][None, None, :] * mix
        put(iris, self._ramp(tone), icol, 0.85 + 0.30 * tone)

        # ================= PUPIL =================
        pv = self._pupil_r(xs, ys, st.dil)
        pup = inside & (pv < 1.0)
        edge = pup & (pv > 0.82)
        core = pup & (pv <= 0.82)
        put(core, 0, pal["pupil_core"])
        put(edge, self._ramp(0.25 + 0.25 * st.glitch), pal["pupil_edge"], 0.5)

        # блик
        gx0, gy0 = ix - 0.42 * R * sx, iy - 0.40 * R * sy
        glint = inside & (np.abs(X - gx0) < cw * 1.4) & (np.abs(Y - gy0) < ch * 1.0)
        put(glint, self.g.get("*", self.ramp_idx[-1]), pal["glint"], 1.0)
        # маленькие искры на радужке
        spark = iris & (self.u < 0.006) & (tone > 0.5)
        put(spark, self.g.get("*", self.ramp_idx[-1]), pal["glint"], 0.5 + 0.4 * self.u2)

        # ================= LIDS / LASHES =================
        # контур века (толстая тёмная линия)
        edge_lid = inx & (np.abs(ay - ylim_e) < ch * 1.0)
        kk = (0.50 + 0.50 * (1 - ax)).astype(np.float32)
        put(edge_lid & (Y < 0), self.g.get("=", 1), pal["outline"], kk)
        put(edge_lid & (Y >= 0), self.g.get("-", 1), pal["outline"], kk * 0.8)
        lid2 = inx & (Y < 0) & (np.abs(ay - (ylim_e + ch * 1.1)) < ch * 0.9)
        put(lid2, self._ramp(0.18), pal["outline"], 0.55)
        # ресницы сверху
        lashes = inx & (Y < 0) & (np.abs(ay - ylim_e * 1.07 - ch * 0.4) < ch * 0.8) & (np.sin(X / W * 31) > 0.35)
        put(lashes, self.g.get("/", 1), pal["outline"], 0.6)
        # складка века
        crease = inx & (Y < 0) & (np.abs(ay - (ylim_e * 1.34 + Hh * 0.10)) < ch * 0.9) & (np.sin(X / W * 19 + 1) > -0.1)
        put(crease, self.ramp_idx[int(np.clip(0.35 * len(self.ramp_idx), 0, len(self.ramp_idx) - 1))], pal.get("skin_hi", pal["crack"]), 0.40)
        # нижняя складка
        crease2 = inx & (Y > 0) & (np.abs(ay - ylim_e * 1.20) < ch * 0.7) & (np.sin(X / W * 23) > 0.2)
        put(crease2, self.g.get("-", 1), pal["outline"], 0.22)

        # ================= AMBIENT DUST / DEBRIS =================
        if self.p.get("ambient", True):
            empty = (G == 0) & (~inside)
            dust = empty & (self.u2 < (0.010 + 0.020 * st.glitch))
            if dust.any():
                put(dust, self._ramp(0.25 + 0.5 * self.u3), pal.get("digits", pal["crack"]), 0.18 + 0.18 * self.u)
            # редкие искры-угольки
            ember = empty & (self.u < 0.0025) & (np.sin(t * 2.0 + self.u3 * 20) > 0.2)
            if ember.any():
                put(ember, self.g.get("*", self.ramp_idx[-1]), pal.get("skin_hi", pal["crack"]), 0.5)

        # ================= COMPOSE =================
        gain = self.vig * self.brightness
        if self.fade is not None:
            gain = gain * self.fade
        C *= gain[..., None]
        Ci = np.clip(C, 0, 255).astype(np.uint8)
        rr, cc = np.nonzero(G > 0)
        if len(rr):
            tiles = self.atlas_u16[G[rr, cc]]
            px = (tiles[..., None].astype(np.uint16) * Ci[rr, cc][:, None, None, :].astype(np.uint16)) >> 8
            np.copyto(self.buf, self.blank)
            self.v[rr, cc, :, :, :3] = px[..., ::-1].astype(np.uint8)
        else:
            np.copyto(self.buf, self.blank)

        if self.glitch_amt > 0.01:
            self._apply_glitch(st, t)

    # ---------- breaker glitch ----------
    def _apply_glitch(self, st, t):
        g = max(0.0, min(1.0, st.glitch * self.glitch_amt))
        if g <= 0.01:
            return
        h, w = self.buf.shape[:2]
        rng = self.rng
        bands = int(3 + 16 * g)
        for _ in range(bands):
            if rng.random() > 0.4 + 0.45 * g:
                continue
            y0 = int(rng.integers(0, h))
            bh = int(rng.integers(1, max(2, int(h * (0.015 + 0.07 * g)))))
            y1 = min(h, y0 + bh)
            dx = int(rng.integers(-int(w * 0.16 * g) - 3, int(w * 0.16 * g) + 4))
            if dx:
                self.buf[y0:y1, :, :3] = np.roll(self.buf[y0:y1, :, :3], dx, axis=1)

        if g > 0.2:
            for _ in range(int(1 + 4 * g)):
                if rng.random() > 0.3 * g:
                    continue
                x0 = int(rng.integers(0, w))
                bw = int(rng.integers(1, max(2, int(w * 0.025 * g))))
                x1 = min(w, x0 + bw)
                dy = int(rng.integers(-int(h * 0.06 * g) - 1, int(h * 0.06 * g) + 2))
                if dy:
                    self.buf[:, x0:x1, :3] = np.roll(self.buf[:, x0:x1, :3], dy, axis=0)

        blocks = int(2 + 8 * g)
        for _ in range(blocks):
            if rng.random() > 0.3 + 0.5 * g:
                continue
            bw = int(rng.integers(8, max(9, int(w * 0.18 * g))))
            bh = int(rng.integers(4, max(5, int(h * 0.10 * g))))
            bw, bh = min(bw, w - 1), min(bh, h - 1)
            x0 = int(rng.integers(0, max(1, w - bw)))
            y0 = int(rng.integers(0, max(1, h - bh)))
            sx = int(np.clip(x0 + rng.integers(-70, 71), 0, w - bw))
            sy = int(np.clip(y0 + rng.integers(-35, 36), 0, h - bh))
            block = self.buf[sy:sy + bh, sx:sx + bw, :3].copy()
            rmode = rng.random()
            if rmode < 0.40:
                block = 255 - block
            elif rmode < 0.62:
                src_y = int(rng.integers(0, max(1, bh)))
                block[:] = block[src_y:src_y + 1, :, :]
            elif rmode < 0.80:
                block[..., 2] = np.clip(block[..., 2].astype(np.int16) + int(rng.integers(-50, 70)), 0, 255).astype(np.uint8)
                block[..., 1] = np.clip(block[..., 1].astype(np.int16) - int(rng.integers(0, 40)), 0, 255).astype(np.uint8)
            self.buf[y0:y0 + bh, x0:x0 + bw, :3] = block

        if g > 0.03:
            lines = rng.random(h) < (0.02 + 0.14 * g)
            dark = int(120 + 100 * (1 - g))
            self.buf[lines, :, :3] = (self.buf[lines, :, :3].astype(np.uint16) * dark // 255).astype(np.uint8)
            hot = rng.random(h) < (0.008 + 0.03 * g)
            if hot.any():
                noise = rng.integers(0, 255, size=(int(hot.sum()), w, 3), dtype=np.uint8)
                self.buf[hot, :, :3] = (self.buf[hot, :, :3].astype(np.uint16) // 2 + noise.astype(np.uint16) // 2).astype(np.uint8)

        if g > 0.1:
            shift = int(1 + 5 * g)
            self.buf[:, :, 0] = np.roll(self.buf[:, :, 0], shift, axis=1)
            self.buf[:, :, 2] = np.roll(self.buf[:, :, 2], -shift, axis=1)
