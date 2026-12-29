"""Simulates the flags' cloth in a changing wind and writes assets/flag_motion.npz, which src/flagcloth.py plays on every pole.
The wind itself is saved with it: the trees and the grass sway in the same one (src/wind.py).

Cloth of 120 g/m2 held along the hoist: weight, air pressure across it, drag along it, stiffness, the pole, and its own folds in the way.
The wind has gusts, lulls and shifts of direction, with turbulence that drifts along the cloth. The recording is a loop that starts and
ends in a lull. Run it again after changing a number here (about 2 minutes): python tools/make_flag_motion.py
"""
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.spatial import cKDTree

ROOT = Path(__file__).resolve().parents[1]
LOOP, FPS, STEPS = 100, 20, 600                         # seconds, recorded frames and simulated steps per second
WARM, BLEND = 12, 3                                     # seconds before the loop, and of the seam that is faded
HOISTS = (1.3, 2.4)                                     # the ordinary flag and the large one
NU, NV = 40, 20                                         # cells of the simulated cloth; every second node is recorded
MASS, AIR_MASS, RHO, G = .12, .06, 1.2, 9.81            # kg/m2 of cloth and of the air that moves with it, kg/m3, m/s2
PRESSURE, DRAG = 1.6, .08
POLE = .045
UNIT = .002                                             # metres per step of the stored numbers
# second, wind in m/s, direction in degrees from the usual one
WIND = [(0, .4, 20), (5, .3, 35), (8, 3, 10), (12, 5, -8), (17, 5.8, -15), (22, 4, 5), (27, 5, 18), (33, 2.5, 30), (38, 1, 48), (45, .4, 25),
        (49, 2.5, -10), (53, 4.5, -25), (58, 6.6, -12), (62, 5.2, 0), (68, 6.2, 12), (74, 4.5, 2), (79, 5, -18), (85, 3, -30), (90, 1.5, -12), (96, .4, 8)]


def wind_table():
    k = np.array(WIND, float)
    k = np.concatenate([k - (LOOP, 0, 0), k, k + (LOOP, 0, 0)])
    return PchipInterpolator(k[:, 0], k[:, 1]), PchipInterpolator(k[:, 0], np.radians(k[:, 2]))


def gusts():
    """The wind at each second, for the trees and the grass (src/wind.py)."""
    t = np.arange(LOOP)
    return np.stack([f(t) for f in wind_table()], 1)


class Turbulence:
    """Eddies carried along the cloth; whole cycles per loop, so the wind repeats exactly."""

    def __init__(self, rng, n=26):
        cyc = np.unique(np.round(np.geomspace(.12, 2.2, n) * LOOP))
        self.w = 2 * np.pi * cyc / LOOP
        a = (cyc / LOOP) ** -.33
        self.a = a / np.sqrt((a * a).sum() / 2)
        self.ph = rng.uniform(0, 2 * np.pi, (3, len(cyc)))
        self.kv = rng.normal(0, .5, (3, len(cyc))) * self.w / 4

    def at(self, t, s, y):
        arg = self.w * (t - s[..., None] / 4.)
        return np.stack([(self.a * np.sin(arg + self.ph[c] + self.kv[c] * y[..., None])).sum(-1) for c in range(3)], -1)


def pull(a, b, wa, wb, rest, soft):
    d = b - a
    n = np.sqrt((d * d).sum(-1, keepdims=True)) + 1e-9
    d *= (n - rest) / (n * (wa + wb + soft + 1e-9))
    a += wa * d
    b -= wb * d


def simulate(h):
    rng = np.random.default_rng(242)
    strength, bearing = wind_table()
    eddy = Turbulence(rng)
    ds, dt = h / NV, 1. / STEPS
    x = np.zeros((NV + 1, NU + 1, 3))
    x[..., 1] = -ds * np.arange(NV + 1)[:, None]
    x[..., 0] = ds * .8 * np.arange(NU + 1)
    x[..., 2] = ds * .6 * np.arange(NU + 1) + .3 * ds * np.sin(np.arange(NU + 1))
    held = x[:, 0].copy()
    held[:, (0, 2)] = 0
    x[:, 0] = held
    v = np.zeros_like(x)
    w = np.ones((NV + 1, NU + 1, 1))
    w[:, 0] = 0
    mass = (MASS + AIR_MASS) * ds * ds
    soft = {k: c / (dt * dt) * mass for k, c in (("weave", 0.), ("shear", 2e-3), ("fold", 2.5))}
    links = []

    def link(sa, sb, rest, s):
        links.append((sa, sb, rest, soft[s]))
    al = slice(None)
    for o in (0, 1):
        link((al, slice(o, NU, 2)), (al, slice(o + 1, NU + 1, 2)), ds, "weave")
        link((slice(o, NV, 2), al), (slice(o + 1, NV + 1, 2), al), ds, "weave")
        link((slice(0, NV), slice(o, NU, 2)), (slice(1, NV + 1), slice(o + 1, NU + 1, 2)), ds * 2 ** .5, "shear")
        link((slice(1, NV + 1), slice(o, NU, 2)), (slice(0, NV), slice(o + 1, NU + 1, 2)), ds * 2 ** .5, "shear")
    for o in range(4):
        link((al, slice(o, NU - 1, 4)), (al, slice(o + 2, NU + 1, 4)), 2 * ds, "fold")
        link((slice(o, NV - 1, 4), al), (slice(o + 2, NV + 1, 4), al), 2 * ds, "fold")
    ii, jj = np.meshgrid(np.arange(NU + 1), np.arange(NV + 1))
    ii, jj = ii.ravel(), jj.ravel()
    thick, pairs = .8 * ds, None
    along, down = ds * np.arange(NU + 1)[None].repeat(NV + 1, 0), -ds * np.arange(NV + 1)[:, None].repeat(NU + 1, 1)
    out = []
    total = (WARM + LOOP + BLEND) * STEPS
    for k in range(total):
        t = k * dt - WARM
        if k % (STEPS // FPS) == 0 and t >= -1e-9:
            out.append(x[::2, ::2].copy())
        if k % 4 == 0:
            u, b = float(strength(t % LOOP)), float(bearing(t % LOOP))
            e = eddy.at(t, along, down) * (np.array([.12, .09, .19]) * (u + .25))
            c, s = np.cos(b), np.sin(b)
            air = np.stack([(u + e[..., 0]) * c - e[..., 2] * s, e[..., 1], (u + e[..., 0]) * s + e[..., 2] * c], -1)
        n = np.cross(np.gradient(x, axis=1), np.gradient(x, axis=0))
        n /= np.sqrt((n * n).sum(-1, keepdims=True)) + 1e-9
        rel = air - v
        speed = np.sqrt((rel * rel).sum(-1, keepdims=True))
        across = (rel * n).sum(-1, keepdims=True)
        f = .5 * RHO * speed * (PRESSURE * across * n + DRAG * (rel - across * n))
        f[..., 1] -= MASS * G
        v += w * f * (dt / (MASS + AIR_MASS))
        old = x.copy()
        x += v * dt
        for sa, sb, rest, s in links + links[:8]:                        # the weave twice: it hardly stretches
            pull(x[sa], x[sb], w[sa], w[sb], rest, s)
        flat = x.reshape(-1, 3)
        if k % 6 == 0:
            p = cKDTree(flat).query_pairs(thick * 1.5, output_type="ndarray")
            far = np.maximum(abs(ii[p[:, 0]] - ii[p[:, 1]]), abs(jj[p[:, 0]] - jj[p[:, 1]])) > 2
            pairs = p[far & (ii[p[:, 0]] > 0) & (ii[p[:, 1]] > 0)]
        if len(pairs):
            d = flat[pairs[:, 1]] - flat[pairs[:, 0]]
            q = np.sqrt((d * d).sum(1)) + 1e-9
            near = q < thick
            d = d[near] * ((thick - q[near]) / q[near] * .25)[:, None]
            np.add.at(flat, pairs[near, 1], d)
            np.subtract.at(flat, pairs[near, 0], d)
        r = np.hypot(x[:, 1:, 0], x[:, 1:, 2]) + 1e-9
        push = np.maximum(1., POLE / r)
        x[:, 1:, 0] *= push
        x[:, 1:, 2] *= push
        x[:, 0] = held
        v = (x - old) / dt
        if k % (10 * STEPS) == 0:
            print(f"hoist {h}: {t:.0f} s, stretch {np.linalg.norm(np.diff(x, axis=1), axis=-1).max() / ds:.3f}", flush=True)
    out = np.array(out)
    m, b = LOOP * FPS, BLEND * FPS
    f = np.arange(b)[:, None, None, None] / b
    f = f * f * (3 - 2 * f)
    out[:b] = out[m:m + b] * (1 - f) + out[:b] * f
    return out[:m] / h


def main():
    with ProcessPoolExecutor(len(HOISTS)) as ex:
        takes = list(ex.map(simulate, HOISTS))
    data = {"hoists": np.array(HOISTS), "fps": np.array(FPS), "unit": np.array(UNIT), "wind": gusts()}
    for k, take in enumerate(takes):
        q = np.round(take / UNIT).astype(np.int16)
        data[f"take{k}"] = np.diff(q, axis=0, prepend=np.zeros_like(q[:1]))       # steps between frames pack smaller than places
    dest = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "assets" / "flag_motion.npz"
    np.savez_compressed(dest, **data)
    print(dest, dest.stat().st_size // 1024, "KB")


if __name__ == "__main__":
    main()
