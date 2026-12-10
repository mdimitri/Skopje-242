"""Detailed wheels of the "ultra" car quality: tyre with chamfered shoulders or chevron lugs, rim with depth.
The mesh vehicles carry theirs in assets/cars_ultra; gl3d uses apc_wheel for the BTR-80, which is built in code."""
import math

import numpy as np


def wheel(R, wd, hub, rim, n=18, lugs=0, face_only=0, depth=None):
    kind, count = rim[:2]
    rr = R * (rim[2] if len(rim) == 3 else 0.66)          # rim radius (the game's own where it gives one)
    rr = min(rr, 0.70 * R)
    hub = np.asarray(hub, float)
    tyre = np.array((26.0, 26, 28))
    vs, cs = [], []
    h = wd / 2

    def tri(a, b, c, col):
        vs.extend((a, b, c))
        cs.extend([np.clip(col, 0, 255)] * 3)

    def at(r, a, z):
        return (r * math.cos(a), r * math.sin(a), z)

    def band(r0, z0, r1, z1, col, lit=False, m=n, phase=0.0):
        for i in range(m):
            a0, a1 = 2 * math.pi * (i + phase) / m, 2 * math.pi * (i + 1 + phase) / m
            am = (a0 + a1) / 2
            k = 0.62 + 0.45 * max(0.0, math.cos(am) * 0.4 + math.sin(am) * 0.9) if lit else 1.0
            p, q, s, t = at(r0, a0, z0), at(r0, a1, z0), at(r1, a1, z1), at(r1, a0, z1)
            if r0 > 1e-6:
                tri(p, q, s, col * k)
            if r1 > 1e-6:
                tri(p, s, t, col * k)

    if lugs:
        depth = depth or 0.085 * R
        base = R - depth
        shoulder = 0.78 * h
        band(base, -shoulder, base, shoulder, tyre * 0.62, True)
        lug_bars(tri, R, base, h, lugs, tyre, at)
    else:
        base = None
        shoulder = 0.70 * h
        band(0.988 * R, -shoulder, R, 0.0, tyre * 1.05, True)          # one crowned tread, highest in the middle
        band(R, 0.0, 0.988 * R, shoulder, tyre * 1.05, True)
    for s in (-1, 1):
        if lugs:
            band(base, s * shoulder, 0.86 * base, s * h, tyre * 1.30)
            band(0.86 * base, s * h, rr, s * 0.86 * h, tyre * 0.92)
        else:
            # chamfered shoulder, sidewall, bead
            band(0.988 * R, s * shoulder, 0.935 * R, s * 0.91 * h, tyre * 1.85)
            band(0.935 * R, s * 0.91 * h, 0.83 * R, s * h, tyre * 1.20)
            band(0.83 * R, s * h, rr, s * 0.86 * h, tyre * 0.90)
        if face_only and s != face_only:
            continue
        # rim: bright lip, drop into the dish
        z_lip, z_dish = s * 0.93 * h, s * 0.55 * h
        band(rr, s * 0.86 * h, 0.90 * rr, z_lip, hub * 1.12)
        band(0.90 * rr, z_lip, 0.82 * rr, z_dish, hub * 0.55)
        face = {"alloy": 0.20, "multi": 0.20, "spoked": 0.12, "truck": 0.82, "steel": 0.66, "hubcap": 0.88}.get(kind, 0.7)
        band(0.82 * rr, z_dish, 0.0, z_dish, hub * face)

        def plate(r0, a0, a1, r1, b0, b1, z, col):
            p, q, u, v = at(r0, a0, z), at(r0, a1, z), at(r1, b1, z), at(r1, b0, z)
            tri(p, v, u, col)
            tri(p, u, q, col)

        z_face = s * 0.80 * h
        if kind in ("alloy", "multi", "spoked"):
            k = min(count, 10)
            for i in range(k):
                a, st = 2 * math.pi * i / k, 2 * math.pi / k
                w0, w1 = st * 0.22, st * 0.20
                plate(0.18 * rr, a - w0, a + w0, 0.86 * rr, a - w1, a + w1, z_face, hub * 1.02)
                for side, c in ((-1, 0.6), (1, 0.75)):             # the spoke's flanks
                    p, q = at(0.18 * rr, a + side * w0, z_face), at(0.86 * rr, a + side * w1, z_face)
                    p2, q2 = at(0.18 * rr, a + side * w0, z_dish), at(0.86 * rr, a + side * w1, z_dish)
                    tri(p, q, q2, hub * c)
                    tri(p, q2, p2, hub * c)
        else:                                                      # pressed steel / truck disc: ventilation slots
            k = min(count, 10)
            z_slot = z_dish + s * 0.004
            for i in range(k):
                a = 2 * math.pi * (i + 0.5) / k
                plate(0.55 * rr, a - 0.12, a + 0.12, 0.76 * rr, a - 0.15, a + 0.15, z_slot, hub * 0.16)
        # centre: domed cap
        cap = 0.46 * rr if kind in ("hubcap", "steel", "truck") else 0.24 * rr
        z_base, z_mid, z_top = z_dish, s * 0.86 * h, s * 0.98 * h
        band(cap, z_base, 0.82 * cap, z_mid, hub * 0.80, m=8)
        band(0.82 * cap, z_mid, 0.35 * cap, z_top, hub * 1.15, m=8)
        band(0.35 * cap, z_top, 0.0, z_top, hub * 0.95, m=8)
    return np.array(vs, np.float32), np.array(cs, np.float32)


def lug_bars(tri, R, base, h, count, tyre, at):
    """Chevron lugs: on each half of the tread a raised bar runs from the centre line outward and back, and wraps over
    a chamfered shoulder onto the sidewall. The V points the way the wheel rolls (+x), the same on both sides of a car."""
    pitch = 2 * math.pi / count
    skew = 0.95 * pitch
    for half, stagger in ((-1, 0.5), (1, 0.0)):
        for i in range(count):
            a = (i + stagger) * pitch
            # sections from the centre outwards: (z, angle, top radius, half length in angle)
            sec = [(0.02 * h * half, a - skew, R, 0.17 * pitch),
                   (0.76 * h * half, a, R, 0.24 * pitch),
                   (0.96 * h * half, a + 0.18 * pitch, R - 0.55 * (R - base), 0.24 * pitch)]
            rings = []
            for z, ang, top, w in sec:
                low = min(base, top) - 0.004
                rings.append((at(low, ang - 1.35 * w, z), at(top, ang - w, z), at(top, ang + w, z), at(low, ang + 1.35 * w, z)))
            am = a - 0.5 * skew
            k = 0.7 + 0.45 * max(0.0, math.cos(am) * 0.4 + math.sin(am) * 0.9)

            def quad(p, q, u, v, col):
                if half < 0:
                    p, q, u, v = v, u, q, p
                tri(p, q, u, col)
                tri(p, u, v, col)

            for r0, r1 in zip(rings, rings[1:]):
                quad(r0[1], r0[2], r1[2], r1[1], tyre * 1.45 * k)          # top
                quad(r0[0], r0[1], r1[1], r1[0], tyre * 0.85 * k)          # flanks
                quad(r0[2], r0[3], r1[3], r1[2], tyre * 1.05 * k)
            for ring in (rings[0], rings[-1]):
                quad(ring[0], ring[3], ring[2], ring[1], tyre * 0.95)


def apc_wheel(cx, cy, cz, face=0, R=0.60, wd=0.42, army=(86, 96, 62)):
    """Drop-in replacement for gl3d._apc_wheel: aggressive chevron lugs, chamfered shoulders, green hub."""
    v, c = wheel(R, wd, np.array(army, float) * 1.04, ("truck", 8, 0.567), 20, lugs=16, face_only=face, depth=0.065)
    return v + np.array((cx, cy, cz), np.float32), c
