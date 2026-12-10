"""Skopje weather cycle: clear -> overcast -> rain -> drying, plus cheap 2D rain streaks, lightning and haze."""
import math
import random

import numpy as np
import pyray as rl

# (name, duration_s, target_cloud, target_rain)
_PHASES = (
    ("clear", 150.0, 0.0, 0.0),
    ("overcast", 45.0, 0.72, 0.0),
    ("rain", 95.0, 1.0, 0.85),
    ("drying", 55.0, 0.25, 0.0),
)
_CYCLE_LEN = sum(p[1] for p in _PHASES)


class Weather:
    """Smooth weather state (cloud, rain, wetness in 0..1) with zero per-frame allocation."""

    def __init__(self, start_t=0.0):
        self.t = float(start_t)
        self.cloud = 0.0
        self.rain = 0.0
        self.wetness = 0.0
        self.phase = "clear"
        self.flash = 0.0
        self._flash_t = 0.0
        self._flash_dur = 0.0
        self._bolt = None
        self._thunder_cd = 6.0
        self._boom = None
        self._rng = random.Random(242)

    def reset(self, mode=1):
        if mode == 2:
            self.cloud, self.rain, self.wetness, self.phase = 1.0, 0.85, 1.0, "rain"
            self._thunder_cd = self._rng.uniform(2.5, 6.0)
        elif mode == 0:
            self.cloud = self.rain = self.wetness = 0.0
            self.phase = "clear"
            self.flash = 0.0
            self._bolt = None
            self._boom = None

    def update(self, dt, mode=1, time_mult=0.5, dark=0.0):
        """mode: 0 = off (clear), 1 = automatic cycle, 2 = always rain."""
        dt = max(0.0, min(0.25, float(dt)))
        if mode == 0:
            rate = 1.0
            tgt_c, tgt_r, self.phase = 0.0, 0.0, "clear"
        elif mode == 2:
            rate = 1.0
            tgt_c, tgt_r, self.phase = 1.0, 0.85, "rain"
        else:
            # Advance with game time (clamped so 0x clock still drifts gently, fast clock doesn't strobe)
            rate = max(0.35, min(4.0, time_mult * 2.0))
            self.t = (self.t + dt * rate) % _CYCLE_LEN
            acc = 0.0
            tgt_c = tgt_r = 0.0
            for name, dur, tc, tr in _PHASES:
                if self.t < acc + dur:
                    self.phase = name
                    tgt_c, tgt_r = tc, tr
                    break
                acc += dur

        # Smooth transitions (fast ramp when forced to Always Rain in menu)
        k = min(1.0, dt * (1.2 if mode == 2 else 0.34))
        self.cloud += (tgt_c - self.cloud) * k
        self.rain += (tgt_r - self.rain) * min(1.0, dt * (1.5 if mode == 2 else 0.48))
        if self.rain > 0.03:
            # Puddles start forming quickly after rain begins and scale with weather cycle speed
            wet_rate = 0.85 if mode == 2 else 0.095 * max(1.0, rate)
            self.wetness = min(1.0, self.wetness + dt * wet_rate * (0.55 + 0.45 * self.rain))
        else:
            # Sun dries puddles faster by day; at night they dry ~3x slower
            if mode == 0:
                dry = 0.85
            else:
                dry = 0.045 * max(0.8, rate * 0.65) * (1.0 - 0.45 * self.cloud) * (1.0 - 0.70 * float(dark))
            self.wetness = max(0.0, self.wetness - dt * dry)

        if self.cloud < 0.002:
            self.cloud = 0.0
        if self.rain < 0.002:
            self.rain = 0.0
        if self.wetness < 0.002:
            self.wetness = 0.0

        # Heavy rain -> occasional lightning strikes and delayed thunder
        if self.rain >= 0.55 and mode != 0:
            self._thunder_cd -= dt
            if self._thunder_cd <= 0.0:
                heavy = max(0.0, min(1.0, (self.rain - 0.55) / 0.30))
                self._thunder_cd = self._rng.uniform(7.5, 17.0) * (1.15 - 0.35 * heavy)
                ang = self._rng.uniform(0.0, math.tau)
                dist = self._rng.uniform(45.0, 210.0)
                dx, dy = math.cos(ang) * dist, math.sin(ang) * dist
                self._flash_t = 0.0
                self._flash_dur = 0.36
                self._bolt = [dx, dy, self._rng.randrange(1 << 20), 0.26]
                self._boom = [0.22 + dist / 340.0, dx, dy, dist]
        else:
            self._thunder_cd = min(self._thunder_cd, 4.0)

        if self._flash_dur > 0.0:
            u = self._flash_t / self._flash_dur
            if u >= 1.0:
                self.flash = 0.0
                self._flash_dur = 0.0
            else:
                # Double-flicker envelope: sharp initial spike + secondary restrike
                p1 = max(0.0, 1.0 - u / 0.28)
                p2 = 0.72 * max(0.0, 1.0 - abs(u - 0.36) / 0.18) if 0.18 < u < 0.54 else 0.0
                tail = max(0.0, 0.35 * (1.0 - (u - 0.54) / 0.46)) if u >= 0.54 else 0.0
                self.flash = max(p1, p2, tail)
                self._flash_t += dt
        else:
            self.flash = 0.0

        if self._bolt is not None:
            self._bolt[3] -= dt
            if self._bolt[3] <= 0.0:
                self._bolt = None

    def pop_thunder(self):
        """Return (dx, dy, dist) when a delayed thunderclap should sound, else None."""
        if self._boom is None:
            return None
        if self._boom[0] > 0.0:
            return None
        _, dx, dy, dist = self._boom
        self._boom = None
        return dx, dy, dist

    def advance_thunder(self, dt):
        if self._boom is not None:
            self._boom[0] -= dt


_RAIN_BG = tuple((
    ((i * 2654435761) & 0xFFFF) / 65535.0,
    (((i * 2246822519) ^ 0x5A5A) & 0xFFFF) / 65535.0,
    0.45 + 0.35 * (((i * 3266489917) & 0xFF) / 255.0),
) for i in range(280))
_RAIN_FG = tuple((
    (((j + 4096) * 2654435761) & 0xFFFF) / 65535.0,
    ((((j + 4096) * 2246822519) ^ 0xA5A5) & 0xFFFF) / 65535.0,
    0.85 + 0.55 * ((((j + 4096) * 3266489917) & 0xFF) / 255.0),
) for j in range(180))
_RAIN_DROPS = tuple((
    0.04 + 0.92 * ((((i + 9001) * 2654435761) & 0xFFFF) / 65535.0),
    ((((i + 9001) * 2246822519) ^ 0x3C3C) & 0xFFFF) / 65535.0,
    (((i + 9001) * 3266489917) & 0xFF) / 255.0,
) for i in range(36))


_RAIN3D = tuple((((i * 2654435761) & 0xFFFF) / 65535.0, (((i * 2246822519) ^ 0x1F1F) & 0xFFFF) / 65535.0,
                (((i * 3266489917) ^ 0x77) & 0xFFFF) / 65535.0, 0.55 + 1.1 * (((i * 40503) & 0xFF) / 255.0)) for i in range(1400))


_RAIN_STATE = {"t": None, "ph": 0.0}


_R_ARR = np.array(_RAIN3D, dtype=np.float64)                  # the same drops as columns: h1, h2, h3, speed
_R_V = (_R_ARR[:, 0] * 13.7 + _R_ARR[:, 1] * 7.3) % 1.0           # per-drop brightness / streak-length variation
_R_SL = 0.5 + 1.1 * ((_R_ARR[:, 1] * 5.1 + _R_ARR[:, 2] * 3.3) % 1.0)   # per-drop wind slant factor


def draw_rain3d(cam, ground_y, t, rain, dark):
    """Rain as real 3D streaks falling straight down in a box that wraps around the view focus: perspective (they fan out from the
    vanishing point when looking down), camera motion and speed all come from the world, in every view (top-down, chase, cabin)."""
    import raylib as RL
    tx, tz = cam.target.x, cam.target.z
    dist = math.sqrt((cam.position.x - tx) ** 2 + (cam.position.y - cam.target.y) ** 2 + (cam.position.z - tz) ** 2)
    half = min(260.0, max(22.0, dist * 0.85))                  # street cameras: a small box around the car; top-down: wide
    # Keep the rain volume over the ego's elevation in every camera, including roofs and top view.
    base_y = cam.target.y
    top = 22.0
    n = min(len(_RAIN3D), int((420 + 700 * rain) * (0.5 + 0.5 * min(1.0, 60.0 / max(60.0, half)) ** 0.5)))
    fall = 19.0 + 6.0 * rain                                   # faster: the speed of each drop is this times its own 0.55..1.65
    slant = -1.6 - 1.2 * rain                                    # a little wind, in world metres per second
    st = _RAIN_STATE
    dt_ = 0.0 if st["t"] is None else max(0.0, min(0.1, t - st["t"]))
    st["t"] = t
    if dist > 60.0:                                              # top-down: rain falls straight; it stays world-fixed as the ego moves
        slant = 0.0
    st["ph"] += dt_
    ln = 1.0 + 0.05 * dist + 0.6 * rain                         # metres a drop travels while the shutter is open
    r_c, g_c, b_c = (205, 220, 238) if dark < 0.5 else (148, 174, 210)
    a = int(min(235, (120 + 120 * rain) * (1.0 - 0.15 * dark)))
    x0, z0 = tx - half, tz - half
    w2 = 2.0 * half
    rl.begin_mode_3d(cam)
    RL.rlSetTexture(0)
    RL.rlDisableDepthMask()
    RL.rlBegin(RL.RL_LINES)
    RL.rlColor4ub(r_c, g_c, b_c, a)
    v3 = RL.rlVertex3f
    c4 = RL.rlColor4ub
    h1, h2, h3, sp = _R_ARR[:n, 0], _R_ARR[:n, 1], _R_ARR[:n, 2], _R_ARR[:n, 3]          # the whole drop field in one array pass
    v_ = _R_V[:n]
    ys = base_y + top - (h3 * top + st["ph"] * fall * sp) % top
    sls = slant * _R_SL[:n]
    xs = x0 + (h1 * w2 - x0 + t * sls * sp) % w2             # world-fixed columns wrap around the ego; ego motion moves past the rain
    zs = z0 + (h2 * w2 - z0) % w2
    xe = xs - sls * ln * sp / fall
    ye = ys + ln * sp * (0.7 + 0.6 * v_)
    al = np.where(v_ < 0.9, np.minimum(255, (a * (0.35 + 0.9 * v_)).astype(np.int64)), np.minimum(255, int(a * 1.35)))
    for al_, x, y, z, x2, y2 in zip(al.tolist(), xs.tolist(), ys.tolist(), zs.tolist(), xe.tolist(), ye.tolist()):
        c4(r_c, g_c, b_c, al_)
        v3(x, y, z)
        v3(x2, y2, z)
    RL.rlEnd()
    RL.rlEnableDepthMask()
    rl.end_mode_3d()


def draw_rainbow(cam, hour, dark, rain, cloud, wetness):
    """Draw a faint depth-tested rainbow after a wet daytime rain clears."""
    if rain > 0.02 or cloud > 0.32 or wetness < 0.42 or dark > 0.20:
        return
    import raylib as RL
    import sunshadow
    sun, elev = sunshadow.sun_at(hour)
    if elev < 0.16:
        return
    anti = np.array((-sun[0], -sun[1], -sun[2]), dtype=np.float64)
    ref = np.array((0.0, 1.0, 0.0))
    right = np.cross(anti, ref)
    right /= np.linalg.norm(right) + 1e-9
    up = np.cross(right, anti)
    center = np.array((cam.target.x, cam.target.y, cam.target.z), dtype=np.float64)
    colors = ((255, 75, 58), (255, 160, 50), (255, 228, 70), (92, 207, 100),
              (72, 152, 255), (90, 90, 230), (172, 92, 215))
    radius, distance = math.radians(42.0), 520.0
    rl.begin_mode_3d(cam)
    RL.rlSetTexture(0)
    RL.rlBegin(RL.RL_LINES)
    for band, color in enumerate(colors):
        RL.rlColor4ub(*color, int(62 * min(1.0, wetness)))
        r = radius * (1.0 - band * 0.025)
        for i in range(40):
            a0, a1 = math.tau * i / 40, math.tau * (i + 1) / 40
            p0 = anti * math.cos(r) + (right * math.cos(a0) + up * math.sin(a0)) * math.sin(r)
            p1 = anti * math.cos(r) + (right * math.cos(a1) + up * math.sin(a1)) * math.sin(r)
            for p in (p0, p1):
                RL.rlVertex3f(*(center + p * distance).tolist())
    RL.rlEnd()
    rl.end_mode_3d()


def draw_rain(sw, sh, t, rain, cloud, dark, cam=None, ground_y=None):
    """Rain streaks (real 3D when the camera is given, else batched 2D) + sliding camera-lens water droplets."""
    if rain <= 0.02:
        return
    import raylib as RL
    if cam is not None and ground_y is not None:
        draw_rain3d(cam, ground_y, t, rain, dark)
        _lens_drops(sw, sh, t, rain)
        return
    # Two depth layers of rain streaks batched into one RL_LINES call
    bg_n = min(len(_RAIN_BG), int(90 + 170 * rain))
    fg_n = min(len(_RAIN_FG), int(50 + 110 * rain))
    r_c, g_c, b_c = (205, 220, 238) if dark < 0.5 else (148, 174, 210)
    a_bg = min(135, int((48 + 68 * rain) * (1.0 - 0.18 * dark)))
    a_fg = min(195, int((85 + 95 * rain) * (1.0 - 0.15 * dark)))
    spd = 1150.0 + 420.0 * rain
    dx = -11.0 - 9.0 * rain
    dy = 36.0 + 26.0 * rain
    t_spd = t * spd
    t_spd_sl = t_spd * (dx / dy)
    sh60, sw40 = sh + 60.0, sw + 40.0
    sh80, sw50 = sh + 80.0, sw + 50.0
    rlVertex2f = RL.rlVertex2f

    RL.rlSetTexture(0)
    RL.rlBegin(RL.RL_LINES)
    RL.rlColor4ub(r_c, g_c, b_c, a_bg)
    for h1, h2, d in _RAIN_BG[:bg_n]:
        y = (h2 * sh + t_spd * d) % sh60 - 30.0
        x = (h1 * sw + t_spd_sl * d) % sw40 - 20.0
        rlVertex2f(x, y)
        rlVertex2f(x + dx * d, y + dy * d)
    RL.rlColor4ub(min(255, r_c + 20), min(255, g_c + 20), min(255, b_c + 15), a_fg)
    t_spd_fg = t_spd * 1.18
    t_spd_fg_sl = t_spd_sl * 1.18
    for h1, h2, d in _RAIN_FG[:fg_n]:
        y = (h2 * sh + t_spd_fg * d) % sh80 - 40.0
        x = (h1 * sw + t_spd_fg_sl * d) % sw50 - 25.0
        rlVertex2f(x, y)
        rlVertex2f(x + dx * d, y + dy * d)
    RL.rlEnd()

    _lens_drops(sw, sh, t, rain)


def _lens_drops(sw, sh, t, rain):
    # Camera-lens water droplets: slowly slide down and fade out
    drops = min(len(_RAIN_DROPS), int(10 + 22 * rain))
    for rx, h2, h3 in _RAIN_DROPS[:drops]:
        life = 3.2 + 2.8 * h3
        ph = ((t + h2 * life) % life) / life
        fade = (min(1.0, ph / 0.12) * max(0.0, 1.0 - max(0.0, ph - 0.65) / 0.35)) * rain
        if fade <= 0.03:
            continue
        x = int(rx * sw)
        y = int((0.06 + 0.72 * h2) * sh + ph * ph * (55.0 + 75.0 * h3))
        rad = (3.5 + 5.5 * h3) * (0.75 + 0.25 * fade)
        body_a = int(38 * fade)
        rim_a = int(105 * fade)
        rl.draw_circle(x, y, rad, rl.Color(175, 196, 222, body_a))
        rl.draw_circle_lines(x, y, rad, rl.Color(210, 228, 248, int(52 * fade)))
        rl.draw_circle(int(x - rad * 0.28), int(y - rad * 0.30), max(1.2, rad * 0.28), rl.Color(240, 248, 255, rim_a))


def draw_lightning(cam, wx, fx, fy, ground_y, sw, sh, dark):
    """Draw active 3D lightning bolt + ground glow, and return flash alpha (0..1)."""
    bolt = getattr(wx, "_bolt", None)
    if bolt is None:
        return
    import raylib as RL
    dx, dy, seed, ttl = bolt
    k = min(1.0, max(0.0, ttl / 0.26))
    bx, bz = fx + dx, fy + dy
    gy = ground_y(bx, bz)
    top_y = gy + 115.0
    rng = random.Random(seed)
    pts = [(bx, top_y, bz)]
    segs = 11
    cx, cz = bx, bz
    for i in range(1, segs):
        f = i / segs
        cx = bx + rng.uniform(-7.5, 7.5) * (1.0 - 0.5 * f)
        cz = bz + rng.uniform(-7.5, 7.5) * (1.0 - 0.5 * f)
        pts.append((cx, top_y + (gy - top_y) * f, cz))
    pts.append((bx, gy, bz))

    branches = []
    for i in range(2, segs - 2, 3):
        px, py, pz = pts[i]
        bpts = [(px, py, pz)]
        bdx, bdz = rng.uniform(-12.0, 12.0), rng.uniform(-12.0, 12.0)
        for j in range(1, 4):
            bpts.append((px + bdx * (j / 3.0) + rng.uniform(-2.0, 2.0),
                         py - 12.0 * j,
                         pz + bdz * (j / 3.0) + rng.uniform(-2.0, 2.0)))
        branches.append(bpts)

    rl.begin_mode_3d(cam)
    RL.rlSetTexture(0)
    RL.rlDisableDepthMask()
    RL.rlBegin(RL.RL_LINES)
    a_glow = int(170 * k)
    a_core = int(255 * k)
    for ox, oz in ((0.0, 0.0), (0.35, 0.0), (-0.35, 0.0), (0.0, 0.35), (0.0, -0.35)):
        RL.rlColor4ub(160, 205, 255, a_glow if (ox or oz) else a_core)
        for i in range(len(pts) - 1):
            p0, p1 = pts[i], pts[i + 1]
            RL.rlVertex3f(p0[0] + ox, p0[1], p0[2] + oz)
            RL.rlVertex3f(p1[0] + ox, p1[1], p1[2] + oz)
    RL.rlColor4ub(185, 220, 255, int(190 * k))
    for bpts in branches:
        for i in range(len(bpts) - 1):
            p0, p1 = bpts[i], bpts[i + 1]
            RL.rlVertex3f(p0[0], p0[1], p0[2])
            RL.rlVertex3f(p1[0], p1[1], p1[2])
    RL.rlEnd()
    rl.draw_cylinder(rl.Vector3(bx, gy + 0.08, bz), 5.5, 5.5, 0.05, 16, rl.Color(190, 225, 255, int(120 * k)))
    RL.rlEnableDepthMask()
    rl.end_mode_3d()


def draw_flash(sw, sh, flash, dark):
    if flash <= 0.01:
        return
    a = int((75 + 45 * dark) * min(1.0, flash))
    rl.draw_rectangle(0, 0, sw, sh, rl.Color(215, 232, 255, a))


def _pn_hash(ix, iz):
    v = math.sin(ix * 127.1 + iz * 311.7) * 43758.5453
    return v - math.floor(v)


def _pn_val(x, z):
    ix, iz = math.floor(x), math.floor(z)
    fx, fz = x - ix, z - iz
    fx = fx * fx * (3.0 - 2.0 * fx)
    fz = fz * fz * (3.0 - 2.0 * fz)
    a = _pn_hash(ix, iz) + (_pn_hash(ix + 1, iz) - _pn_hash(ix, iz)) * fx
    b = _pn_hash(ix, iz + 1) + (_pn_hash(ix + 1, iz + 1) - _pn_hash(ix, iz + 1)) * fx
    return a + (b - a) * fz


def _smoothstep(e0, e1, x):
    t = max(0.0, min(1.0, (x - e0) / (e1 - e0)))
    return t * t * (3.0 - 2.0 * t)


def puddle_at(x, z, wet):
    """Exact CPU mirror of GLSL SOLID_FS road puddle core (0..1) so cars only splash strongly in puddles."""
    if wet <= 0.02:
        return 0.0
    macro = _pn_val(x * 0.0018 + 3.7, z * 0.0018 - 5.1) * 0.65 + _pn_val(x * 0.0062 - 8.3, z * 0.0062 + 4.4) * 0.35
    scale = 0.15
    basin = _pn_val(x * (scale * 0.42) + 4.1, z * (scale * 0.42) - 7.3)
    stagger = _pn_val(x * (scale * 0.58) + 19.4, z * (scale * 0.58) - 13.7)
    raw = (_pn_val(x * scale, z * scale) * 0.50
           + _pn_val(x * (scale * 2.3) + 11.3, z * (scale * 2.3) + 11.3) * 0.30
           + _pn_val(x * (scale * 5.4) + 27.9, z * (scale * 5.4) + 27.9) * 0.14
           + _pn_val(x * (scale * 12.0) + 51.2, z * (scale * 12.0) + 51.2) * 0.06)
    pockets = _smoothstep(0.18, 0.84, raw)
    n = pockets * 0.68 + basin * 0.32 + (stagger - 0.5) * 0.22
    w = max(0.0, min(1.0, wet)) ** 0.72
    t = 0.87 - 0.40 * w + (0.5 - macro) * 0.12
    return _smoothstep(t, t + 0.042, n) * _smoothstep(0.02, 0.08, wet)
