"""Skopje weather cycle: clear -> overcast -> rain -> drying, plus cheap 2D rain streaks and haze."""
import math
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

    def reset(self, mode=1):
        if mode == 2:
            self.cloud, self.rain, self.wetness, self.phase = 1.0, 0.85, 1.0, "rain"
        elif mode == 0:
            self.cloud = self.rain = self.wetness = 0.0
            self.phase = "clear"

    def update(self, dt, mode=1, time_mult=0.5):
        """mode: 0 = off (clear), 1 = automatic cycle, 2 = always rain."""
        dt = max(0.0, min(0.25, float(dt)))
        if mode == 0:
            tgt_c, tgt_r, self.phase = 0.0, 0.0, "clear"
        elif mode == 2:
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
        k = min(1.0, dt * (1.2 if mode == 2 else 0.28))
        self.cloud += (tgt_c - self.cloud) * k
        self.rain += (tgt_r - self.rain) * min(1.0, dt * (1.5 if mode == 2 else 0.35))
        if self.rain > 0.05:
            # Ground wets quickly during rain
            wet_rate = 0.85 if mode == 2 else 0.22
            self.wetness = min(1.0, self.wetness + dt * wet_rate * self.rain)
        else:
            # Ground dries more slowly after rain stops (faster when forced off)
            dry = 0.85 if mode == 0 else 0.035
            self.wetness = max(0.0, self.wetness - dt * dry)

        if self.cloud < 0.002:
            self.cloud = 0.0
        if self.rain < 0.002:
            self.rain = 0.0
        if self.wetness < 0.002:
            self.wetness = 0.0


def draw_rain(sw, sh, t, rain, cloud, dark):
    """Batched 2D rain streaks (1 draw call) + sliding camera-lens water droplets."""
    if rain <= 0.02:
        return
    import raylib as RL
    # Two depth layers of rain streaks batched into one RL_LINES call
    bg_n = int(90 + 170 * rain)
    fg_n = int(50 + 110 * rain)
    r_c, g_c, b_c = (205, 220, 238) if dark < 0.5 else (148, 174, 210)
    a_bg = min(135, int((48 + 68 * rain) * (1.0 - 0.18 * dark)))
    a_fg = min(195, int((85 + 95 * rain) * (1.0 - 0.15 * dark)))
    spd = 1150.0 + 420.0 * rain
    dx = -11.0 - 9.0 * rain
    dy = 36.0 + 26.0 * rain
    slope = dx / dy

    RL.rlSetTexture(0)
    RL.rlBegin(RL.RL_LINES)
    RL.rlColor4ub(r_c, g_c, b_c, a_bg)
    for i in range(bg_n):
        h1 = ((i * 2654435761) & 0xFFFF) / 65535.0
        h2 = (((i * 2246822519) ^ 0x5A5A) & 0xFFFF) / 65535.0
        d = 0.45 + 0.35 * (((i * 3266489917) & 0xFF) / 255.0)
        y = (h2 * sh + t * spd * d) % (sh + 60.0) - 30.0
        x = (h1 * sw + t * spd * d * slope) % (sw + 40.0) - 20.0
        RL.rlVertex2f(x, y)
        RL.rlVertex2f(x + dx * d, y + dy * d)
    RL.rlColor4ub(min(255, r_c + 20), min(255, g_c + 20), min(255, b_c + 15), a_fg)
    for j in range(fg_n):
        i = j + 4096
        h1 = ((i * 2654435761) & 0xFFFF) / 65535.0
        h2 = (((i * 2246822519) ^ 0xA5A5) & 0xFFFF) / 65535.0
        d = 0.85 + 0.55 * (((i * 3266489917) & 0xFF) / 255.0)
        y = (h2 * sh + t * spd * 1.18 * d) % (sh + 80.0) - 40.0
        x = (h1 * sw + t * spd * 1.18 * d * slope) % (sw + 50.0) - 25.0
        RL.rlVertex2f(x, y)
        RL.rlVertex2f(x + dx * d, y + dy * d)
    RL.rlEnd()

    # Camera-lens water droplets: slowly slide down and fade out
    drops = int(10 + 22 * rain)
    for i in range(drops):
        seed = i + 9001
        h1 = ((seed * 2654435761) & 0xFFFF) / 65535.0
        h2 = (((seed * 2246822519) ^ 0x3C3C) & 0xFFFF) / 65535.0
        h3 = ((seed * 3266489917) & 0xFF) / 255.0
        life = 3.2 + 2.8 * h3
        ph = ((t + h2 * life) % life) / life
        fade = (min(1.0, ph / 0.12) * max(0.0, 1.0 - max(0.0, ph - 0.65) / 0.35)) * rain
        if fade <= 0.03:
            continue
        x = int((0.04 + 0.92 * h1) * sw)
        y = int((0.06 + 0.72 * h2) * sh + ph * ph * (55.0 + 75.0 * h3))
        rad = (3.5 + 5.5 * h3) * (0.75 + 0.25 * fade)
        # Soft translucent body + bright top-left lens glint
        body_a = int(38 * fade)
        rim_a = int(105 * fade)
        rl.draw_circle(x, y, rad, rl.Color(175, 196, 222, body_a))
        rl.draw_circle_lines(x, y, rad, rl.Color(210, 228, 248, int(52 * fade)))
        rl.draw_circle(int(x - rad * 0.28), int(y - rad * 0.30), max(1.2, rad * 0.28), rl.Color(240, 248, 255, rim_a))
