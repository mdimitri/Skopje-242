"""Skopje weather cycle: clear -> overcast -> rain -> drying, plus cheap 2D rain streaks, lightning and haze."""
import math
import random

import numpy as np
import pyray as rl
import renderer_v2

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


_RAIN_N = 6000                                                  # drops in the static GPU mesh; rain intensity picks how many are alive
_RAIN_VS = """#version 330
""" + ("#define SK242_V2\n" if renderer_v2.ENABLED else "") + """
in vec3 vertexPosition;      // per-drop random seed (h1, h2, h3)
in vec2 vertexTexCoord;      // x: 0 head / 1 tail, y: -1 / +1 side of the streak
in vec4 vertexColor;         // r: speed factor, g: variation, b: alive threshold
uniform mat4 mvp;
uniform vec4 box;            // centre x, centre z, half size, base y
uniform vec4 par;            // top (m), fall speed (m/s), phase (s), streak length (m)
uniform vec4 wind;           // wind x, wind z, rain 0..1, pixel width in NDC y
uniform vec2 view;           // viewport w, h
out float vA;
void main() {
    float sp = 0.55 + 1.1 * vertexColor.r;
    float v = vertexColor.g;
    float w2 = 2.0 * box.z;
    vec3 s = vertexPosition;
    float y = box.w + par.x - mod(s.z * par.x + par.z * par.y * sp, par.x);
    float drift = 0.5 + 1.1 * fract(s.y * 5.1 + s.z * 3.3);
    float x0 = box.x - box.z, z0 = box.y - box.z;
    float x = x0 + mod(s.x * w2 - x0 + par.z * wind.x * drift * sp, w2);
    float z = z0 + mod(s.y * w2 - z0 + par.z * wind.y * drift * sp, w2);
    vec3 head = vec3(x, y, z);
    // the streak follows the real velocity: fall + wind, so it is exact in every view, including straight down
    vec3 vel = vec3(wind.x * drift, -par.y, wind.y * drift) * sp;
    vec3 tail = head - vel / par.y * par.w * sp * (0.7 + 0.6 * v);
    vec4 ph = mvp * vec4(head, 1.0), pt = mvp * vec4(tail, 1.0);
    vec4 p = vertexTexCoord.x < 0.5 ? ph : pt;
    // a hair-thin quad in screen space
    vec2 a = ph.xy / max(ph.w, 0.01), b = pt.xy / max(pt.w, 0.01);
    vec2 d = (b - a) * view;
#ifdef SK242_V2
    // d is twice the projected displacement in pixels. Shorten in clip space.
    float k = min(1.0, view.y * 0.03 / max(length(d),0.001));
    if (vertexTexCoord.x > 0.5) p = mix(ph,pt,k*ph.w/max(mix(pt.w,ph.w,k),0.001));
#endif
    vec2 n = normalize(vec2(-d.y, d.x) + vec2(1e-5)) * (wind.w) / view * 2.0;
    p.xy += n * vertexTexCoord.y * p.w;
    bool alive = vertexColor.b < wind.z;
    float fade = 0.35 + 0.9 * v;
    vA = alive ? (v < 0.9 ? min(1.0, fade) : 1.0) : 0.0;
    gl_Position = alive ? p : vec4(2.0, 2.0, 2.0, 1.0);
}
"""
_RAIN_FS = """#version 330
in float vA;
uniform vec4 col;
out vec4 finalColor;
void main() { finalColor = vec4(col.rgb, col.a * vA); }
"""
_RAIN_GPU = {"model": None, "shader": None, "ok": None}
_RAIN_STATE = {"t": None, "ph": 0.0}


def _rain_gpu_init():
    import gl3d
    g = _RAIN_GPU
    g["ok"] = False
    n = _RAIN_N
    rng = np.random.default_rng(242)
    seed = rng.random((n, 3)).astype(np.float32)
    spd, var, thr = rng.random(n), rng.random(n), (np.arange(n) + 0.5) / n
    pos = np.repeat(seed, 6, axis=0)
    corner = np.array([(0, -1), (0, 1), (1, -1), (0, 1), (1, 1), (1, -1)], np.float32)
    uv = np.tile(corner, (n, 1))
    col = np.repeat(np.stack([spd * 255, var * 255, thr * 255, np.full(n, 255.0)], 1), 6, axis=0).astype(np.uint8)
    g["model"] = gl3d.make_model(pos, uv, col)
    sh = rl.load_shader_from_memory(_RAIN_VS, _RAIN_FS)
    if g["model"] is None or not rl.is_shader_valid(sh):
        return
    g["shader"] = sh
    g["loc"] = {k: rl.get_shader_location(sh, k) for k in ("box", "par", "wind", "view", "col")}
    g["model"].materials[0].shader = sh
    g["ok"] = True


def _setv(sh, loc, vals):
    rl.set_shader_value(sh, loc, rl.ffi.new("float[%d]" % len(vals), list(vals)),
                        rl.SHADER_UNIFORM_VEC4 if len(vals) == 4 else rl.SHADER_UNIFORM_VEC2)


def draw_rain3d(cam, ground_y, t, rain, dark):
    """GPU rain: one static mesh of 6000 camera-facing hairline streaks; the vertex shader wraps every drop through a box that
    follows the view focus, so there is no per-frame Python per drop. Drops fall from camera height to the ground, so from
    above they rush toward the lens and fan out from the nadir in true perspective."""
    g = _RAIN_GPU
    if g["ok"] is None:
        _rain_gpu_init()
    if not g["ok"]:
        return
    import raylib as RL
    tx, tz = cam.target.x, cam.target.z
    dist = math.sqrt((cam.position.x - tx) ** 2 + (cam.position.y - cam.target.y) ** 2 + (cam.position.z - tz) ** 2)
    top_view = dist > 60.0
    half = 22.0 if not top_view else (64.0 if dist < 90.0 else 128.0 if dist < 190.0 else 256.0)   # fixed steps: a box that rescales with the camera drags every drop with it
    base_y = cam.target.y - 1.0
    top = 22.0 if not top_view else (60.0 if half < 100.0 else 90.0)
    fall = 19.0 + 6.0 * rain
    wx = 0.0 if top_view else -1.6 - 1.2 * rain
    st = _RAIN_STATE
    dt_ = 0.0 if st["t"] is None else max(0.0, min(0.1, t - st["t"]))
    st["t"] = t
    st["ph"] = (st["ph"] + dt_) % 3600.0
    ln = (1.0 + 0.05 * dist + 0.6 * rain) * (0.55 if dist > 60.0 else 1.0)
    r_c, g_c, b_c = (205, 220, 238) if dark < 0.5 else (148, 174, 210)
    a = min(0.8, (0.3 + 0.4 * rain) * (1.0 - 0.15 * dark))
    if renderer_v2.ENABLED:
        ln = 0.36 + 0.18 * rain
        a *= 0.45
    # alive fraction: the same density law as before, scaled to the box area so the top view is not a blizzard or a desert
    frac = (0.12 + 0.12 * rain) if not top_view else (0.16 + 0.2 * rain) * (half / 128.0) ** 0.5
    sh = g["shader"]
    loc = g["loc"]
    _setv(sh, loc["box"], (tx, tz, half, base_y))
    _setv(sh, loc["par"], (top, fall, st["ph"], ln))
    _setv(sh, loc["wind"], (wx, 0.0, frac, 1.15 if not top_view else 1.0))
    _setv(sh, loc["view"], (float(rl.get_screen_width()), float(rl.get_screen_height())))
    _setv(sh, loc["col"], (r_c / 255.0, g_c / 255.0, b_c / 255.0, a))
    rl.begin_mode_3d(cam)
    RL.rlSetTexture(0)
    RL.rlDisableDepthMask()
    rl.rl_disable_backface_culling()
    rl.draw_model(g["model"], rl.Vector3(0, 0, 0), 1.0, rl.WHITE)
    rl.rl_enable_backface_culling()
    RL.rlEnableDepthMask()
    rl.end_mode_3d()


_BOW = ((255, 70, 60), (255, 150, 50), (255, 225, 80), (110, 215, 110), (70, 160, 255), (110, 90, 235), (180, 100, 220))


def _bow_color(u):
    """Spectrum colour at u in 0..1 (red outside, violet inside)."""
    f = min(max(u, 0.0), 1.0) * (len(_BOW) - 1)
    i = min(int(f), len(_BOW) - 2)
    k = f - i
    return [_BOW[i][j] + (_BOW[i + 1][j] - _BOW[i][j]) * k for j in range(3)]


def draw_rainbow(cam, hour, dark, rain, cloud, wetness):
    """Wide soft depth-tested rainbow (plus a faint reversed secondary bow) opposite the sun after a wet daytime rain clears."""
    if rain > 0.02 or cloud > 0.32 or wetness < 0.30 or dark > 0.20:
        return
    import raylib as RL
    import sunshadow
    sun, elev = sunshadow.sun_at(hour)
    if elev < 0.16:
        return
    anti = np.array((-sun[0], -sun[1], -sun[2]), dtype=np.float64)
    right = np.cross(anti, np.array((0.0, 1.0, 0.0)))
    right /= np.linalg.norm(right) + 1e-9
    up = np.cross(right, anti)
    center = np.array((cam.target.x, cam.target.y, cam.target.z), dtype=np.float64)
    fade = min(1.0, (wetness - 0.30) / 0.4) * min(1.0, (0.32 - cloud) / 0.15) * min(1.0, (elev - 0.16) / 0.15)
    distance = 700.0
    NA, NR = 90, 12
    th = np.linspace(0.0, math.tau, NA + 1)
    ring = right[None, :] * np.cos(th)[:, None] + up[None, :] * np.sin(th)[:, None]
    rl.begin_mode_3d(cam)
    RL.rlSetTexture(0)
    RL.rlDisableDepthMask()
    RL.rlDisableBackfaceCulling()
    rl.begin_blend_mode(rl.BLEND_ADDITIVE)
    RL.rlBegin(RL.RL_TRIANGLES)
    for r0, r1, peak, rev in ((59.0, 68.0, 0.75, False), (75.0, 82.0, 0.22, True)):
        radii = np.radians(np.linspace(r0, r1, NR + 1))
        pts = anti[None, None, :] * np.cos(radii)[None, :, None] + ring[:, None, :] * np.sin(radii)[None, :, None]
        pts = center + pts * distance                      # (NA+1, NR+1, 3)
        h = (pts[:, :, 1] - center[1]) / distance          # sky height of every vertex
        edge = np.sin(np.linspace(0.0, math.pi, NR + 1)) ** 1.5
        alpha = peak * fade * edge[None, :] * np.clip(h * 6.0 + 0.1, 0.0, 1.0)
        cols = [_bow_color(1.0 - j / NR if rev else j / NR) for j in range(NR + 1)]
        def vert(i, j):
            c = cols[j]
            RL.rlColor4ub(int(c[0]), int(c[1]), int(c[2]), int(255 * min(1.0, alpha[i, j])))
            RL.rlVertex3f(*pts[i, j].tolist())
        for i in range(NA):
            if alpha[i].max() <= 0.004 and alpha[i + 1].max() <= 0.004:
                continue
            for j in range(NR):
                for (ii, jj) in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j), (i + 1, j + 1), (i, j + 1)):
                    vert(ii, jj)
    RL.rlEnd()
    rl.end_blend_mode()
    RL.rlEnableBackfaceCulling()
    RL.rlEnableDepthMask()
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
