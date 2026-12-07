"""Visual effects: particles (smoke, sparks, fire, debris, leaves), floating text pop-ups, speech bubbles."""
from texts import TXT
import math
import random

import pyray as rl
import font   # noqa: E402

QUADS = rl.RL_QUADS
GROUND = None            # callable (x, z) -> terrain height; set by main so effects sit on the hill, not inside it


def _gy(x, z):
    return GROUND(x, z) if GROUND else 0.0


def flat_quad(kind, grow):
    """True for particles drawn as a plain coloured square (sparks, bits); smoke, rings and glows are soft textures."""
    return not (kind == "w" or kind == "s" or grow > 1.0 or kind in _GLOW)


class Particles:
    """Flat camera-facing quads (the camera is top-down). One immediate-mode batch per frame."""
    __slots__ = ("p", "rng", "max")

    def __init__(self, rng=None, max_particles=1500):
        self.p = []
        self.rng = rng or random.Random(3)
        self.max = max_particles

    def emit(self, kind, x, z, y=0.6, vx=0.0, vz=0.0, vy=0.0, n=1, size=0.5, life=1.0, col=(255, 255, 255), spread=1.0, grow=1.0, grav=0.0):
        r = self.rng
        gy = _gy(x, z)
        g0 = gy + 0.05
        for _ in range(n):
            if len(self.p) >= self.max:
                self.p.pop(0)
            self.p.append([x + r.uniform(-spread, spread) * 0.3, y + gy, z + r.uniform(-spread, spread) * 0.3,
                           vx + r.uniform(-spread, spread), vy + r.uniform(0, spread * 0.5) if vy == 0 else vy + r.uniform(-.3, .3),
                           vz + r.uniform(-spread, spread), life * r.uniform(0.7, 1.2), life, size * r.uniform(0.7, 1.3), col, grow, grav, r.uniform(0, 6.28), kind, g0])

    def smoke(self, x, z, dark=0.0, n=1, y=0.8, vx=0, vz=0, big=1.0):
        c = int(210 - 170 * dark)
        self.emit("s", x, z, y, vx * 0.2, vz * 0.2, 1.2, n, 0.7 * big, 1.6 + dark, (c, c, c), 0.6, 2.4)

    def splash(self, x, z, car_vx=0.0, car_vz=0.0, side_x=0.0, side_z=0.0, speed=10.0, dark=0.0, wet=1.0, in_puddle=True):
        """Water spray cloud kicked up by car wheels: velocity relative to car speed, strong only in puddles."""
        if not in_puddle:
            # Wet asphalt outside a puddle: faint fine tyre mist only at higher speeds
            c = int(205 - 95 * dark)
            self.emit("p", x, z, 0.18, car_vx * 0.45, car_vz * 0.45, 0.5 + 0.04 * speed, 1,
                      0.22 + 0.012 * speed, 0.22, (int(c * 0.92), int(c * 0.96), min(255, int(c * 1.04))),
                      0.35, 1.8, -2.5)
            return
        s = min(2.0, max(0.25, (speed - 3.0) / 14.0)) * wet
        c = int(230 - 110 * dark)
        col = (int(c * 0.90), int(c * 0.96), min(255, int(c * 1.08)))
        # Splash carries forward momentum relative to the car + outward/upward kick proportional to speed
        vx = car_vx * 0.55 + side_x * (0.95 + 0.17 * speed)
        vz = car_vz * 0.55 + side_z * (0.95 + 0.17 * speed)
        vy = 1.0 + 0.21 * speed * wet
        n = 2 if (s > 0.55 or self.rng.random() < 0.5) else 1
        self.emit("p", x, z, 0.24, vx, vz, vy, n, (0.34 + 0.46 * s) * 1.25, 0.36 + 0.40 * s,
                  col, (0.45 + 0.95 * s) * 1.25, 2.7, -4.2)

    def sparks(self, x, z, n=8, y=0.8):
        self.emit("k", x, z, y, 0, 0, 2.5, n, 0.14, 0.45, (255, 220, 120), 5.0, 0.6, -9.0)

    def fire(self, x, z, n=2, y=1.0, big=1.0):
        # licking flames: hot yellow core fading to red as they rise, plus the odd ember
        self.emit("f", x, z, y, 0, 0, 2.6, n, 0.9 * big, 0.75, (255, 150, 30), 0.9, 0.5)
        if self.rng.random() < 0.25 * n:
            self.emit("k", x, z, y + 0.5, 0, 0, 3.0, 1, 0.1, 1.2, (255, 170, 60), 1.2, 0.5, 0.8)

    def stink(self, x, z, y=1.2, n=1):
        """A wavy green-yellow wisp of rubbish stink, rising from a bin and spreading."""
        self.emit("g", x, z, y, 0, 0, 0.55, n, 0.5, 2.8, (160, 175, 40), 0.35, 2.6)

    def debris(self, x, z, col, n=6, y=0.6):
        self.emit("d", x, z, y, 0, 0, 4.0, n, 0.26, 1.4, col, 6.0, 0.9, -9.0)

    def leaves(self, x, z, n=8):
        self.emit("l", x, z, 3.0, 0, 0, 1.0, n, 0.22, 1.3, (84, 140, 60), 3.5, 1.0, -2.2)

    def leaf_burst(self, x, z, col, n=60, y=4.0, rad=0.3, speed=(1.5, 7.0), yspan=(-1.5, 2.5)):
        """A tree shaken hard: leaves fly off its crown in every direction and flutter down."""
        r, e = self.rng, self.emit
        for _ in range(n):
            a, sp = r.uniform(0, 6.2832), r.uniform(*speed)
            c = tuple(max(0, min(255, int(v * r.uniform(.8, 1.15)))) for v in col)
            q = r.uniform(0, rad) if rad else 0.0
            e("l", x + math.cos(a) * q, z + math.sin(a) * q, y + r.uniform(*yspan), math.cos(a) * sp, math.sin(a) * sp, r.uniform(0.5, 4.0) if speed[1] > 3 else r.uniform(-0.2, 0.6), 1, 0.24, r.uniform(1.6, 2.8), c, 0.4, 1.0, -2.2)

    def explosion(self, x, z, big=1.0):
        e = self.emit
        e("b", x, z, 1.2, 0, 0, 0.0, 1, 16.0 * big, 0.18, (255, 245, 210), 0.0, 40.0)             # white-hot flash
        e("w", x, z, 0.2, 0, 0, 0.0, 1, 2.0, 0.55, (255, 200, 120), 0.0, 85.0 * big)             # shockwave ring
        for _ in range(40):                                                                       # fireball: fast outward, then rising
            a, v = self.rng.uniform(0, 6.28), self.rng.uniform(1.0, 9.0) * big
            e("f", x, z, 0.8, math.cos(a) * v, math.sin(a) * v, self.rng.uniform(2.0, 5.0), 1, 5.0 * big, 1.1, (255, 170, 40), 0.3, 3.5)
        for _ in range(20):                                                                       # black smoke column, lightens as it cools
            a, v = self.rng.uniform(0, 6.28), self.rng.uniform(0.5, 3.5) * big
            e("s", x, z, 1.5, math.cos(a) * v, math.sin(a) * v, self.rng.uniform(2.5, 5.0), 1, 4.5 * big, 3.4, (38, 34, 32), 0.5, 3.5)
        for _ in range(28):                                                                       # glowing sparks / embers
            a, v = self.rng.uniform(0, 6.28), self.rng.uniform(4.0, 16.0)
            e("k", x, z, 1.0, math.cos(a) * v, math.sin(a) * v, self.rng.uniform(3.0, 9.0), 1, 0.13, 1.4, (255, 190, 80), 0.0, 0.5, -9.0)
        for _ in range(12):                                                                       # charred metal chunks
            a, v = self.rng.uniform(0, 6.28), self.rng.uniform(3.0, 11.0)
            e("d", x, z, 1.0, math.cos(a) * v, math.sin(a) * v, self.rng.uniform(4.0, 9.0), 1, 0.3, 1.6, (52, 48, 46), 0.0, 0.9, -12.0)

    def update(self, dt):
        out = []
        for q in self.p:
            q[6] -= dt
            if q[6] <= 0:
                continue
            q[0] += q[3] * dt
            q[1] += q[4] * dt
            q[2] += q[5] * dt
            if q[13] == "g":                                    # stink: rises in a lazy sideways wave
                wv = (q[7] - q[6]) * 3.1 + q[12]
                q[0] += math.sin(wv) * 0.55 * dt
                q[2] += math.cos(wv * 0.8) * 0.45 * dt
            q[4] += q[11] * dt
            damp = 1.0 - 1.2 * dt
            q[3] *= damp
            q[5] *= damp
            if q[11] < 0.0 or q[4] < 0.0:
                g0 = q[14]
                if q[1] < g0:
                    q[1] = g0
                    q[4] = 0
            q[8] += q[10] * dt * 0.5
            out.append(q)
        self.p = out

    def draw(self, cam=None):
        if cam is not None:
            rl.begin_mode_3d(cam)
        try:
            self._draw()
        finally:
            if cam is not None:
                rl.end_mode_3d()

    def _draw(self):
        if not self.p:
            return
        global _SOFT, _RING
        if _SOFT is None:
            _SOFT = _soft_texture()
            _RING = _soft_texture(ring=True)
        rl.rl_draw_render_batch_active()                                # flush whatever the 3D passes left queued
        rl.rl_active_texture_slot(0)                                    # a shader pass may leave slot 3 active: the puff texture would then miss the default shader (solid squares)
        rl.rl_disable_depth_mask()
        buckets = {}
        for q in self.p:
            k = q[13]
            tex = 0 if flat_quad(k, q[10]) else (_RING.id if k == "w" else _SOFT.id)
            buckets.setdefault((k in _GLOW, tex), []).append(q)
        import raylib as RL
        c4, tc, v3 = RL.rlColor4ub, RL.rlTexCoord2f, RL.rlVertex3f
        cos_, sin_ = math.cos, math.sin
        for (add, tex), qs in sorted(buckets.items(), key=lambda kv: kv[0][0]):
            rl.begin_blend_mode(rl.BLEND_ADDITIVE if add else rl.BLEND_ALPHA)   # explicit: never inherit the night passes' blend state
            RL.rlSetTexture(tex)
            RL.rlBegin(QUADS)
            for x, y, z, _vx, _vy, _vz, life, life0, size, col, _g, _gr, rot, k, _g0 in qs:
                f = min(1.0, max(0.0, life / life0))
                age = 1.0 - f
                if k == "f":                                    # flame ramp: white-yellow -> orange -> deep red, shrinking
                    r_, g_, b_ = 255, int(235 - 190 * min(1.0, age * 1.6)), int(170 - 160 * min(1.0, age * 3.0))
                    a = int(255 * min(1.0, f * 2.0) * 0.9)
                    size *= 0.35 + 0.65 * f
                elif k == "b":
                    r_, g_, b_, a = col[0], col[1], col[2], int(255 * f)
                elif k == "w":
                    r_, g_, b_, a = col[0], col[1], col[2], int(160 * f * f)
                elif k == "p":                                  # water spray: soft low-alpha mist so overlapping puffs show no quad edges
                    r_, g_, b_ = col[0], col[1], col[2]
                    a = int(255 * math.sin(math.pi * min(1.0, max(0.0, age))) * 0.44)
                elif k == "s":                                  # smoke lightens as it cools
                    lift = int(70 * age)
                    r_, g_, b_ = min(255, col[0] + lift), min(255, col[1] + lift), min(255, col[2] + lift)
                    a = int(255 * min(1.0, f * 1.6) * 0.7)
                elif k == "g":                                  # stink: sickly green-yellow, fades in and out, spreads as it rises
                    r_, g_, b_ = int(168 + 50 * age), int(208 - 10 * age), 70
                    a = int(255 * math.sin(math.pi * min(1.0, max(0.0, age))) * 0.30)
                elif k == "k":
                    r_, g_, b_ = 255, int(col[1] * (0.5 + 0.5 * f)), int(col[2] * f)
                    a = int(255 * min(1.0, f * 2.0))
                else:
                    r_, g_, b_ = col[0], col[1], col[2]
                    a = int(255 * min(1.0, f * 1.6) * (0.85 if col[0] > 200 and col[1] < 200 else 0.7))
                c4(int(r_), int(g_), int(b_), a)
                h = size * 0.5
                c, s = cos_(rot) * h, sin_(rot) * h
                tc(0.0, 0.0); v3(x - c - s, y, z - s + c)
                tc(1.0, 0.0); v3(x + c - s, y, z + s + c)
                tc(1.0, 1.0); v3(x + c + s, y, z + s - c)
                tc(0.0, 1.0); v3(x - c + s, y, z - s - c)
            RL.rlEnd()
            rl.end_blend_mode()
        rl.rl_set_texture(0)
        rl.rl_enable_depth_mask()


_GLOW = frozenset("fbwk")     # kinds drawn additively
_RING = None
_SOFT = None


def _soft_texture(ring=False):
    """64x64 white disc whose alpha falls smoothly to 0 at the rim, so puffs have no square edges."""
    n = 64
    img = rl.gen_image_color(n, n, rl.Color(255, 255, 255, 0))
    for j in range(n):
        for i in range(n):
            d = math.hypot((i + 0.5) / n * 2 - 1, (j + 0.5) / n * 2 - 1)
            t = max(0.0, 1.0 - abs(d - 0.8) / 0.2) if ring else max(0.0, 1.0 - d)
            rl.image_draw_pixel(img, i, j, rl.Color(255, 255, 255, int(255 * t * t * (3 - 2 * t))))
    tex = rl.load_texture_from_image(img)
    rl.unload_image(img)
    rl.set_texture_filter(tex, rl.TEXTURE_FILTER_BILINEAR)
    return tex


def soft_id():
    """Texture id of the shared soft disc (also used for ground blobs)."""
    return soft_tex().id


def soft_tex():
    """Shared soft radial disc Texture2D (created lazily on first use)."""
    global _SOFT, _RING
    if _SOFT is None:
        _SOFT = _soft_texture()
        _RING = _soft_texture(ring=True)
    return _SOFT


def read_time(text, secs):
    """Show time grows with the text length: about 14 characters a second plus a pause, never shorter than asked, a bit longer in general."""
    return max(secs * 1.3, 1.4 + len(text) * 0.075)


class Popups:
    """Floating comic text at world positions (speech bubbles, +1 burek, KABOOM ...)."""

    def __init__(self):
        self.items = []     # [text, x, y(height), z, ttl, ttl0, color, size, followed object, height above ground]
        self.street = False # street-level camera: fewer bubbles
        self.t = 0.0
        self.last = -9.0

    def add(self, text, x, z, y=3.0, ttl=2.4, color=(255, 255, 255), size=22, obj=None, prio=False):
        ttl = read_time(text, ttl)
        # avoid piling identical text on one spot
        for it in self.items:
            if it[0] == text and abs(it[1] - x) < 3 and abs(it[3] - z) < 3:
                return
        if self.street and not prio:              # seen from the street they fill the screen: one every 2.5 s, three at most
            if self.t - self.last < 2.5 or len(self.items) >= 3:
                return
            self.last = self.t
        self.items.append([text, x, y + _gy(x, z), z, ttl, ttl, color, size, obj, y])
        if len(self.items) > 24:
            self.items.pop(0)

    def update(self, dt):
        self.t += dt
        for it in self.items:
            it[4] -= dt
            it[9] += dt * 0.6
            if it[8] is not None:                 # stays over the head of whoever said it
                it[1], it[3] = it[8].x, it[8].y
            it[2] = it[9] + _gy(it[1], it[3])
        self.items = [i for i in self.items if i[4] > 0]

    def draw(self, cam, hide=None):
        """hide: (x, z) of the player's car in the street view: no bubbles on or right round it."""
        p, q = cam.position, cam.target
        used = []                                     # boxes drawn this frame: a bubble that would cover one moves up above it
        for text, x, y, z, ttl, ttl0, col, size, _o, _h in self.items:
            if (x - p.x) * (q.x - p.x) + (y - p.y) * (q.y - p.y) + (z - p.z) * (q.z - p.z) <= 0:
                continue                          # behind the camera
            if hide is not None and (x - hide[0]) ** 2 + (z - hide[1]) ** 2 < 36.0:
                continue
            sp = rl.get_world_to_screen(rl.Vector3(x, y, z), cam)
            a = int(255 * min(1.0, ttl / 0.5, (ttl0 - ttl) / 0.12 + 0.2))
            w = font.measure_text(text, size)
            px, py = int(sp.x - w / 2), int(sp.y)
            for _ in range(4):
                hit = next((u for u in used if px < u[0] + u[2] and u[0] < px + w + 16 and py < u[1] + u[3] and u[1] < py + size + 10), None)
                if hit is None:
                    break
                py = hit[1] - size - 14
            used.append((px, py, w + 16, size + 10))
            rl.draw_rectangle_rounded(rl.Rectangle(px - 8, py - 5, w + 16, size + 10), 0.4, 6, rl.Color(20, 20, 24, int(a * 0.72)))
            tx_, ty_ = px + w / 2, py + size + 5                                  # little tail pointing down at the speaker
            for tri in ((rl.Vector2(tx_ - 6, ty_ - 1), rl.Vector2(tx_, ty_ + 8), rl.Vector2(tx_ + 6, ty_ - 1)),):
                rl.draw_triangle(tri[0], tri[1], tri[2], rl.Color(20, 20, 24, int(a * 0.72)))
                rl.draw_triangle(tri[0], tri[2], tri[1], rl.Color(20, 20, 24, int(a * 0.72)))
            font.draw_text(text, px, py, size, rl.Color(col[0], col[1], col[2], a))


class Gains:
    """+N ден. numbers that pop up where you earned them, wiggle, then fly into the money counter with a coin trail."""

    def __init__(self):
        self.items = []     # [amount, world x, world z, age, screen start (x, y) or None, seed]
        self.pulse = 0.0    # the counter swells when money lands

    def add(self, amount, x, z):
        for it in self.items:                      # merge rapid gains at the same spot (machine-gun fire)
            if it[3] < 0.35 and abs(it[1] - x) < 4 and abs(it[2] - z) < 4:
                it[0] += amount
                return
        self.items.append([amount, x, z, 0.0, None, random.random() * 6.28])
        if len(self.items) > 30:
            self.items.pop(0)

    def update(self, dt):
        for it in self.items:
            it[3] += dt
        n0 = len(self.items)
        self.items = [i for i in self.items if i[3] < 1.6]
        if len(self.items) < n0:
            self.pulse = 1.0
        self.pulse = max(0.0, self.pulse - dt * 2.5)

    def draw(self, cam, target):
        tx, ty = target
        for it in self.items:
            amt, x, z, age, start, seed = it
            if start is None:
                sp = rl.get_world_to_screen(rl.Vector3(x, 2.0 + _gy(x, z), z), cam)
                start = it[4] = (sp.x, sp.y)
            if age < 0.55:                               # pop + wiggle on the spot
                k = age / 0.55
                px = start[0] + math.sin(age * 38 + seed) * 6 * (1 - k)
                py = start[1] - 34 * math.sin(k * 1.57)
                big = min(18.0, amt ** 0.5 * 1.6)                                      # bigger pay, bigger number
                over = 1.0 + 0.45 * math.sin(min(1.0, age / 0.3) * 3.14) * (1 - k)     # overshoot "pop" that settles
                size = int((20 + big + 18 * math.sin(min(1.0, age / 0.18) * 1.57)) * over - 6 * k)
                if age < 0.4:                                                          # burst of sparks around the hit
                    kb = age / 0.4
                    for j in range(8):
                        an = seed + j * 0.785
                        r0, r1 = 10 + 26 * kb, 18 + 40 * kb
                        rl.draw_line_ex(rl.Vector2(px + math.cos(an) * r0, py + math.sin(an) * r0),
                                        rl.Vector2(px + math.cos(an) * r1, py + math.sin(an) * r1), 3 * (1 - kb) + 1,
                                        rl.Color(255, 230, 120, int(230 * (1 - kb))))
            else:                                        # swoop into the counter on a curve
                k = min(1.0, (age - 0.55) / 1.0)
                e = k * k * (3 - 2 * k)
                sx, sy = start[0], start[1] - 34
                cx, cy = (sx + tx) / 2 + 120 * math.sin(seed), min(sy, ty) - 80
                px = (1 - e) ** 2 * sx + 2 * (1 - e) * e * cx + e * e * tx
                py = (1 - e) ** 2 * sy + 2 * (1 - e) * e * cy + e * e * ty
                py += math.sin(age * 22 + seed) * 4 * (1 - e)
                size = int(30 - 14 * e)
                for j in range(1, 4):                    # coin trail
                    e2 = max(0.0, e - j * 0.06)
                    qx = (1 - e2) ** 2 * sx + 2 * (1 - e2) * e2 * cx + e2 * e2 * tx
                    qy = (1 - e2) ** 2 * sy + 2 * (1 - e2) * e2 * cy + e2 * e2 * ty
                    rl.draw_circle(int(qx), int(qy), 6 - j, rl.Color(250, 210, 60, 200 - j * 50))
            txt = (f'+{amt}' + TXT("fx.0001"))
            w = font.measure_text(txt, size, True)
            a = 255 if age < 1.4 else int(255 * (1.6 - age) / 0.2)
            font.draw_text(txt, int(px - w / 2) + 2, int(py) + 2, size, rl.Color(0, 0, 0, a // 2), bold=True)
            hot = min(1.0, amt / 60.0)                                                  # small pay is gold, big pay glows orange-red
            font.draw_text(txt, int(px - w / 2), int(py), size, rl.Color(255, int(215 - 110 * hot), int(70 - 30 * hot), a), bold=True)
