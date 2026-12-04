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

        # Smooth transitions
        k = min(1.0, dt * 0.28)
        self.cloud += (tgt_c - self.cloud) * k
        self.rain += (tgt_r - self.rain) * min(1.0, dt * 0.35)
        if self.rain > 0.05:
            # Ground wets quickly during rain
            self.wetness = min(1.0, self.wetness + dt * 0.14 * self.rain)
        else:
            # Ground dries more slowly after rain stops (faster when forced off)
            dry = 0.55 if mode == 0 else 0.035
            self.wetness = max(0.0, self.wetness - dt * dry)

        if self.cloud < 0.002:
            self.cloud = 0.0
        if self.rain < 0.002:
            self.rain = 0.0
        if self.wetness < 0.002:
            self.wetness = 0.0


def draw_rain(sw, sh, t, rain, cloud, dark):
    """Cheap 2D atmospheric haze and rain streaks (skipped completely when dry)."""
    if cloud > 0.02:
        # Cool overcast / rainy atmospheric tint
        a = min(72, int((26.0 * cloud + 24.0 * rain) * (1.0 - 0.35 * dark)))
        if a > 0:
            c = (95, 108, 126) if dark < 0.5 else (28, 36, 52)
            rl.draw_rectangle(0, 0, sw, sh, rl.Color(c[0], c[1], c[2], a))
    if rain <= 0.02:
        return
    # Deterministic screen-space rain streaks: ~140 lines max, <0.05 ms on GPU
    count = int(45 + 115 * rain)
    alpha = min(165, int((70 + 85 * rain) * (1.0 - 0.25 * dark)))
    col = rl.Color(195, 212, 232, alpha) if dark < 0.5 else rl.Color(145, 168, 200, alpha)
    speed = 1150.0 + 350.0 * rain
    dx = -10.0 - 8.0 * rain
    dy = 34.0 + 22.0 * rain
    for i in range(count):
        # Fast integer hash for x, y phase, and depth scale
        h1 = ((i * 2654435761) & 0xFFFF) / 65535.0
        h2 = (((i * 2246822519) ^ 0x5A5A) & 0xFFFF) / 65535.0
        depth = 0.65 + 0.55 * (((i * 3266489917) & 0xFF) / 255.0)
        y = (h2 * sh + t * speed * depth) % (sh + 60.0) - 30.0
        x = (h1 * sw + (t * speed * depth * (dx / dy))) % (sw + 40.0) - 20.0
        rl.draw_line(int(x), int(y), int(x + dx * depth), int(y + dy * depth), col)
