import math
import random

BLINK_DUR = 0.24


class EyeState:
    """Состояние существа: взгляд (пружина), веко, зрачок, глитч."""

    def __init__(self, p):
        self.k = p.get("follow_stiffness", 70.0)
        self.rune_speed = p.get("rune_speed", 0.6)
        self.glitch_cfg = float(p.get("glitch", 0.4))
        self.t = 0.0
        self.gaze = [0.0, 0.0]
        self.vel = [0.0, 0.0]
        self.alert = 0.0
        self.dil = 1.0
        self.lid = 1.0
        self.lid_cap = 1.0
        self.rot = 0.0
        self.scatter = 0.0
        self.blink_p = None
        self.next_blink = random.uniform(2, 7)
        self.was_double = False
        self.click = 0.0
        self.look = None
        self.next_look = 0.0
        # extra life/glitch
        self.glitch = 0.0
        self.next_glitch = random.uniform(0.8, 3.0)
        self.glitch_dur = 0.18
        self.glitch_t = 0.0
        self.twitch = [0.0, 0.0]
        self.next_twitch = random.uniform(0.4, 2.0)
        self.pulse = 0.0
        self.next_pulse = random.uniform(2.0, 6.0)
        self.rot_wobble = 0.0

    def update(self, dt, inp):
        self.t += dt
        tx, ty = inp.nx, inp.ny
        # idle: глаз сам осматривается
        if inp.idle > 8:
            if self.t >= self.next_look:
                self.look = (random.uniform(-0.8, 0.8), random.uniform(-0.5, 0.5))
                self.next_look = self.t + random.uniform(1.5, 4)
            if self.look:
                tx, ty = self.look
        else:
            self.look = None
        # слежение с инерцией (пружина с демпфированием)
        c = 2 * math.sqrt(self.k) * 0.85
        for i, tg in enumerate((tx, ty)):
            a = self.k * (tg - self.gaze[i]) - c * self.vel[i]
            self.vel[i] += a * dt
            self.gaze[i] = max(-1.0, min(1.0, self.gaze[i] + self.vel[i] * dt))
        # настроение: настороженный / спокойный / сонный
        self.alert += (min(1.0, inp.speed / 1500.0) - self.alert) * min(1.0, dt * 6)
        calm = min(1.0, max(0.0, (inp.idle - 3) / 6))
        tdil = 1 + 0.07 * math.sin(self.t * 1.7) + 0.45 * calm - 0.5 * self.alert
        self.dil += (tdil - self.dil) * min(1.0, dt * 5)
        sleepy = min(1.0, max(0.0, (inp.idle - 30) / 60))
        self.lid_cap += ((1 - 0.6 * sleepy) - self.lid_cap) * min(1.0, dt * 2)
        # моргание: раз в 2–7 с, иногда двойное
        if self.blink_p is None:
            if self.t >= self.next_blink:
                self.blink_p = 0.0
        else:
            self.blink_p += dt / BLINK_DUR
            if self.blink_p >= 1.0:
                self.blink_p = None
                if not self.was_double and random.random() < 0.25:
                    self.was_double = True
                    self.next_blink = self.t + 0.12
                else:
                    self.was_double = False
                    self.next_blink = self.t + random.uniform(2, 7)
        bl, bs = 1.0, 0.0
        if self.blink_p is not None:
            bl = abs(math.cos(math.pi * self.blink_p))
            bs = 0.9 * math.sin(math.pi * self.blink_p) ** 2   # рассыпание в 0/1
        self.lid = min(bl, self.lid_cap)
        # клик = короткий глитч
        if inp.clicked:
            self.click = 1.0
            self.glitch = max(self.glitch, 0.9)
            self.glitch_t = 0.0
            self.glitch_dur = 0.22
        self.click = max(0.0, self.click - dt / 0.4)

        # случайные глитч-всплески
        if self.t >= self.next_glitch:
            strength = self.glitch_cfg * random.uniform(0.35, 1.0)
            self.glitch = max(self.glitch, strength)
            self.glitch_t = 0.0
            self.glitch_dur = random.uniform(0.08, 0.28)
            self.next_glitch = self.t + random.uniform(0.5, 3.5) / max(0.2, self.glitch_cfg)
        if self.glitch > 0.01:
            self.glitch_t += dt
            self.glitch = max(0.0, self.glitch - dt / max(0.08, self.glitch_dur))
        else:
            self.glitch = 0.0

        # случайные микро-движения / твич
        if self.t >= self.next_twitch:
            j = 0.18 * self.glitch_cfg
            self.vel[0] += random.uniform(-j, j) * 18
            self.vel[1] += random.uniform(-j, j) * 12
            self.next_twitch = self.t + random.uniform(0.25, 2.2)
        # редкий пульс зрачка/радужки
        if self.t >= self.next_pulse:
            self.pulse = 1.0
            self.next_pulse = self.t + random.uniform(2.5, 7.0)
        self.pulse = max(0.0, self.pulse - dt / 0.7)
        self.dil += (-0.18 * self.pulse) * min(1.0, dt * 10)

        self.scatter = max(bs, 0.6 * self.click ** 2, 0.55 * self.glitch ** 1.5)
        self.rot_wobble += (random.uniform(-1, 1) * 0.3 - self.rot_wobble) * min(1.0, dt * 2)
        self.rot += dt * self.rune_speed * (1.0 + 0.25 * math.sin(self.t * 0.7) + 0.35 * self.rot_wobble + 0.8 * self.glitch)
