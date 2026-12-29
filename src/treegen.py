"""Runtime tree & shrub meshes: 38 authentic Skopje tree species + 20 Skopje shrubs,
sinuous Hermite boughs with root buttresses & branch collars, 4-tri curved fronds,
baked directional canopy self-shadowing, and four levels of detail generated on demand.

tree_mesh(species, lvl, seed) -> (solid, cards): two (pos, uv, col) triangle arrays, origin at trunk foot, y up, metres.
`solid` = trunk, roots, limbs, crown shadow proxies (vertex colours); `cards` = alpha-tested foliage fronds (atlas()).
"""
import math, random
from functools import lru_cache
import numpy as np
from pathlib import Path
from PIL import Image


def unit(v):
    v = np.asarray(v, dtype=np.float64)
    return v / (np.linalg.norm(v) + 1e-9)


def hermite_curve(p0, t0, p1, t1, n_samples):
    """Smooth cubic Hermite spline from p0 (tangent t0) to p1 (tangent t1)."""
    pts = []
    for i in range(n_samples + 1):
        s = i / n_samples
        s2, s3 = s * s, s * s * s
        pts.append((2 * s3 - 3 * s2 + 1) * p0 + (s3 - 2 * s2 + s) * t0 + (-2 * s3 + 3 * s2) * p1 + (s3 - s2) * t1)
    return pts


def jit(c, rnd, a=0.12):
    return tuple(max(0, min(255, int(v * rnd.uniform(1 - a, 1 + a)))) for v in c)


def mix(a, b, t):
    return tuple(int(x + (y - x) * t) for x, y in zip(a, b))


class M:
    def __init__(self):
        self.t = []       # (p0, p1, p2, c0, c1, c2) solid triangles
        self.card = []    # (verts_3x2_or_4, key, cols, is_vfold)
        self.ncard = 0
        self.pads = []    # (center, radius) spheres for baked directional canopy self-shadowing

    def tri(self, a, b, c, col, cb=None, cc=None):
        self.t.append((
            np.asarray(a, dtype=np.float64),
            np.asarray(b, dtype=np.float64),
            np.asarray(c, dtype=np.float64),
            col,
            col if cb is None else cb,
            col if cc is None else cc,
        ))

    def n(self):
        return len(self.t) + self.ncard


def card(m, c, right, up, t, col):
    """Flat 2-triangle alpha-tested card (used for LOD 1 impostors)."""
    c, right, up = np.asarray(c, dtype=np.float64), np.asarray(right, dtype=np.float64), np.asarray(up, dtype=np.float64)
    q = [c - right, c + right, c + right + up * 2, c - right + up * 2]
    m.card.append((q, t, (col, col, col, col), False))
    m.ncard += 2


def vfold_frond(m, origin, right, up, key, crown_center, crown_scale, rnd,
                tint=(240, 246, 232), ao_base=0.64, fold=0.20, droop=0.12, flip_u=False, hang_from_top=False, curved=True):
    """Curved 4-triangle V-folded 3D foliage frond (LOD 3-4) or 2-tri quad (LOD 2) with dome-proxy AO shading."""
    origin = np.asarray(origin, dtype=np.float64)
    right = np.asarray(right, dtype=np.float64)
    up = np.asarray(up, dtype=np.float64)
    fwd = unit(np.cross(right, up))
    if np.linalg.norm(fwd) < 1e-5:
        fwd = np.array([0.0, 1.0, 0.0])
    w_len, h_len = np.linalg.norm(right), np.linalg.norm(up)

    def _shade(p):
        rel = (p - crown_center) / np.maximum(crown_scale, 0.5)
        r_norm = min(1.35, float(np.linalg.norm(rel)))
        # Dome-proxy vertical + radial AO gradient (darker cool interior, brighter sunlit outer crown)
        ao = np.clip(ao_base + 0.35 * r_norm + 0.22 * max(-0.5, rel[1]), 0.38, 1.12)
        return (
            int(np.clip(tint[0] * ao, 0, 255)),
            int(np.clip(tint[1] * ao, 0, 255)),
            int(np.clip(tint[2] * ao, 0, 255)),
        )

    if not curved:
        q = [origin - right, origin + right, origin + right + up, origin - right + up]
        cols = tuple(_shade(p) for p in q)
        m.card.append((q, (key, flip_u, hang_from_top), cols, False))
        m.ncard += 2
        return

    pts, cols = [], []
    for vf in (0.0, 1.0):
        for uf in (0.0, 0.5, 1.0):
            sx = (uf - 0.5) * 2.0
            # Keep the stem on its branch. Only the free end curls forward.
            vfold = vf * (1.0 - abs(sx)) * fold * w_len
            tip_bow = vf * droop * h_len
            p = origin + right * sx + up * vf + fwd * (vfold + tip_bow)
            pts.append(p)
            cols.append(_shade(p))
    m.card.append((pts, (key, flip_u, hang_from_top), cols, True))
    m.ncard += 4


def anchor_fronds(m, origin, d, size, kind, crown_center, crown_scale, rnd,
                  tint=(240, 246, 232), n=2, ao_base=0.64, spread=0.40, variant=None, curved=True):
    """Place n crossed curved 3D foliage fronds radiating from a branch node."""
    d = unit(d)
    ref = np.array([0.0, 1.0, 0.0]) if abs(d[1]) < 0.88 else np.array([1.0, 0.0, 0.0])
    r1 = unit(np.cross(d, ref))
    r2 = unit(np.cross(d, r1))
    a0 = rnd.uniform(0.0, math.pi)
    m.pads.append((np.asarray(origin, dtype=np.float64) + d * (size * 0.5), size * 0.45))
    for i in range(n):
        ang = a0 + math.pi * i / n + rnd.uniform(-0.26, 0.26)
        side = r1 * math.cos(ang) + r2 * math.sin(ang)
        dd = unit(d + r1 * rnd.uniform(-spread, spread) + r2 * rnd.uniform(-spread, spread))
        sz = size * rnd.uniform(0.82, 1.18)
        warm = rnd.uniform(-0.05, 0.07)
        jt = (
            int(np.clip(tint[0] * (1.0 + warm) * rnd.uniform(0.92, 1.06), 0, 255)),
            int(np.clip(tint[1] * (1.0 + warm * 0.5) * rnd.uniform(0.93, 1.06), 0, 255)),
            int(np.clip(tint[2] * (1.0 - warm * 0.5) * rnd.uniform(0.90, 1.05), 0, 255)),
        )
        v_idx = rnd.randrange(4) if variant is None else variant
        vfold_frond(
            m, origin, side * sz * 0.54, dd * sz * 1.02, (kind, v_idx),
            crown_center, crown_scale, rnd, tint=jt, ao_base=ao_base,
            fold=rnd.uniform(0.14, 0.26), droop=rnd.uniform(0.06, 0.16),
            flip_u=(rnd.random() < 0.5), curved=curved,
        )


def cyl(m, p0, p1, r0, r1, n, col):
    """Simple tapered cylinder (used for shadow proxies and deadwood)."""
    p0, p1 = np.asarray(p0, dtype=np.float64), np.asarray(p1, dtype=np.float64)
    d = p1 - p0
    d /= np.linalg.norm(d) + 1e-9
    u = np.cross(d, (1, 0, 0) if abs(d[0]) < 0.9 else (0, 0, 1))
    u /= np.linalg.norm(u)
    v = np.cross(d, u)
    for i in range(n):
        a0, a1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
        q = [p0 + (u * math.cos(a) + v * math.sin(a)) * r0 for a in (a0, a1)] + [p1 + (u * math.cos(a) + v * math.sin(a)) * r1 for a in (a1, a0)]
        m.tri(q[0], q[1], q[2], col)
        m.tri(q[0], q[2], q[3], col)


def add_tube(m, pts, radii, sides, bark_col, root_flare=False, collar=False, noise_amp=0.035):
    """Sinuous organic bark tube with parallel-transport frames, swollen branch collars, and ground-moss AO."""
    n_pts = len(pts)
    if n_pts < 2:
        return
    d0 = unit(pts[1] - pts[0])
    ref = np.array([1.0, 0.0, 0.0]) if abs(d0[0]) < 0.85 else np.array([0.0, 0.0, 1.0])
    u = unit(np.cross(d0, ref))
    v = unit(np.cross(d0, u))
    prev_d = d0
    rings = []
    for k in range(n_pts):
        d = unit(pts[1] - pts[0]) if k == 0 else (unit(pts[-1] - pts[-2]) if k == n_pts - 1 else unit(pts[k + 1] - pts[k - 1]))
        axis = np.cross(prev_d, d)
        sin_a = np.linalg.norm(axis)
        if sin_a > 1e-6:
            axis /= sin_a
            ang = math.atan2(sin_a, float(np.clip(np.dot(prev_d, d), -1.0, 1.0)))
            u = unit(u * math.cos(ang) + np.cross(axis, u) * math.sin(ang) + axis * np.dot(axis, u) * (1.0 - math.cos(ang)))
            v = unit(np.cross(d, u))
        prev_d = d
        t_frac = k / max(1, n_pts - 1)
        ring = []
        for i in range(sides):
            ang = math.tau * i / sides
            dir_r = u * math.cos(ang) + v * math.sin(ang)
            r = radii[k] * (1.0 + noise_amp * math.sin(ang * 3.0 + k * 1.4))
            if collar and t_frac < 0.26:
                r *= 1.0 + 0.38 * ((1.0 - t_frac / 0.26) ** 2)
            if root_flare and k <= 2:
                r *= 1.0 + 0.30 * (1.0 - k / 2.6) * math.sin(ang * 5.0 + 0.4)
            ring.append(pts[k] + dir_r * r)
        rings.append(ring)

    for k in range(n_pts - 1):
        t0, t1 = k / max(1, n_pts - 1), (k + 1) / max(1, n_pts - 1)
        y0, y1 = pts[k][1], pts[k + 1][1]
        ao0 = (0.58 + 0.42 * min(1.0, y0 / 1.8)) * (0.74 + 0.26 * min(1.0, t0 / 0.22) if collar else 1.0)
        ao1 = (0.58 + 0.42 * min(1.0, y1 / 1.8)) * (0.74 + 0.26 * min(1.0, t1 / 0.22) if collar else 1.0)
        moss0 = max(0.0, 1.0 - y0 / 0.9) * 0.18
        moss1 = max(0.0, 1.0 - y1 / 0.9) * 0.18
        c0 = (int(bark_col[0] * ao0 * (1.0 - moss0 * 0.4)), int(bark_col[1] * ao0 * (1.0 + moss0 * 0.22)), int(bark_col[2] * ao0 * (1.0 - moss0 * 0.5)))
        c1 = (int(bark_col[0] * ao1 * (1.0 - moss1 * 0.4)), int(bark_col[1] * ao1 * (1.0 + moss1 * 0.22)), int(bark_col[2] * ao1 * (1.0 - moss1 * 0.5)))
        for i in range(sides):
            j = (i + 1) % sides
            m.tri(rings[k][i], rings[k][j], rings[k + 1][j], c0, c0, c1)
            m.tri(rings[k][i], rings[k + 1][j], rings[k + 1][i], c0, c1, c1)


def add_root_buttresses(m, r_base, bark_col, rnd):
    """5 sculpted 3D surface roots flaring out of the lower trunk into the ground (LOD 4 only)."""
    a0 = rnd.uniform(0.0, math.tau)
    for i in range(5):
        ang = a0 + math.tau * i / 5.0 + rnd.uniform(-0.22, 0.22)
        d = np.array([math.cos(ang), 0.0, math.sin(ang)])
        r_len = r_base * rnd.uniform(1.55, 2.15)
        p0 = d * (r_base * 0.35) + np.array([0.0, r_base * 1.55, 0.0])
        p1 = d * r_len + np.array([0.0, -0.05, 0.0])
        t0 = unit(d * 0.55 + np.array([0.0, -1.0, 0.0])) * r_len * 0.8
        t1 = unit(d * 1.0 + np.array([0.0, -0.25, 0.0])) * r_len * 0.7
        pts = hermite_curve(p0, t0, p1, t1, 4)
        rads = [r_base * (0.42 * (1.0 - k / 4.0) ** 1.1 + 0.04) for k in range(5)]
        add_tube(m, pts, rads, 4, bark_col, noise_amp=0.05)


def sinuous_trunk(m, h_trunk, r_base, r_top, lean, bark_col, rnd, lvl):
    sides = (4, 6, 8, 10)[lvl - 1]
    segs = (2, 4, 6, 8)[lvl - 1]
    p0 = np.array([0.0, 0.0, 0.0])
    p1 = np.array([lean[0], h_trunk, lean[1]])
    sway = np.array([rnd.uniform(-0.30, 0.30), 0.0, rnd.uniform(-0.30, 0.30)])
    t0 = unit(np.array([0.0, 1.0, 0.0]) + sway * 0.32) * h_trunk * 1.04
    t1 = unit(np.array([lean[0] * 0.5, h_trunk, lean[1] * 0.5]) - sway * 0.40) * h_trunk * 1.04
    pts = hermite_curve(p0, t0, p1, t1, segs)
    rads = []
    for i in range(segs + 1):
        t = i / segs
        flare = 1.62 if i == 0 else (1.24 if i == 1 else (1.08 if i == 2 else 1.0))
        rads.append((r_base * (1.0 - t) + r_top * t) * flare)
    add_tube(m, pts, rads, sides, bark_col, root_flare=(lvl >= 3), noise_amp=0.04 if lvl >= 3 else 0.0)
    if lvl == 4:
        add_root_buttresses(m, r_base, bark_col, rnd)
    return pts, unit(pts[-1] - pts[-2])


def sinuous_bough(m, p0, parent_dir, target_dir, length, r0, r1, sides, bark_col, rnd, segs=5, droop_end=0.0, gnarl=0.14):
    p0 = np.asarray(p0, dtype=np.float64)
    d_start = unit(unit(parent_dir) * 0.42 + unit(target_dir) * 0.58)
    d_end = unit(unit(target_dir) + np.array([rnd.uniform(-gnarl, gnarl), droop_end, rnd.uniform(-gnarl, gnarl)]))
    p1 = p0 + unit(target_dir) * length + np.array([rnd.uniform(-gnarl, gnarl), droop_end * 0.5, rnd.uniform(-gnarl, gnarl)]) * length * 0.42
    pts = hermite_curve(p0, d_start * length * 0.94, p1, d_end * length * 0.94, segs)
    for i in range(1, segs):
        w = math.sin(math.pi * i / segs)
        pts[i] = pts[i] + np.array([rnd.uniform(-gnarl, gnarl), rnd.uniform(-gnarl * 0.5, gnarl * 0.5), rnd.uniform(-gnarl, gnarl)]) * (length * 0.12 * w)
    rads = [r0 * (1.0 - (i / segs) ** 0.85) + r1 * ((i / segs) ** 0.85) for i in range(segs + 1)]
    add_tube(m, pts, rads, sides, bark_col, collar=(sides >= 5), noise_amp=0.025)
    return pts, unit(pts[-1] - pts[-2])


def add_fine_twigs(m, origin, base_dir, length, bark_col, rnd, count=3):
    """Fine 4th-order dark woody twigs fanning into foliage pads (LOD 4 only)."""
    dark_twig = tuple(int(c * 0.78) for c in bark_col)
    tips = []
    for _ in range(count):
        ang = rnd.uniform(0.0, math.tau)
        spread = rnd.uniform(0.35, 0.85)
        td = unit(base_dir * math.cos(spread) + np.array([math.cos(ang), rnd.uniform(0.0, 0.48), math.sin(ang)]) * math.sin(spread))
        tl = length * rnd.uniform(0.65, 1.12)
        p1 = origin + td * (tl * 0.55) + np.array([rnd.uniform(-0.10, 0.10), rnd.uniform(-0.05, 0.08), rnd.uniform(-0.10, 0.10)])
        p2 = p1 + unit(td + np.array([rnd.uniform(-0.18, 0.18), rnd.uniform(-0.08, 0.16), rnd.uniform(-0.18, 0.18)])) * (tl * 0.48)
        add_tube(m, [origin, p1, p2], [0.015, 0.009, 0.004], 3, dark_twig, noise_amp=0.0)
        tips.append((p2, unit(p2 - p1)))
    return tips


def ico(sub):
    t = (1 + 5 ** 0.5) / 2
    V = [(-1, t, 0), (1, t, 0), (-1, -t, 0), (1, -t, 0), (0, -1, t), (0, 1, t), (0, -1, -t), (0, 1, -t), (t, 0, -1), (t, 0, 1), (-t, 0, -1), (-t, 0, 1)]
    F = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)]
    V = [np.array(v, float) / np.linalg.norm(v) for v in V]
    for _ in range(sub):
        nf = []
        for a, b, c in F:
            ids = []
            for x, y in ((a, b), (b, c), (c, a)):
                w = V[x] + V[y]
                V.append(w / np.linalg.norm(w))
                ids.append(len(V) - 1)
            nf += [(a, ids[0], ids[2]), (b, ids[1], ids[0]), (c, ids[2], ids[1]), (ids[0], ids[1], ids[2])]
        F = nf
    return V, F


SEA = {"on": False}


def blob(m, c, rx, ry, rz, sub, col, rnd, noise=0.0):
    if SEA["on"]:
        if rnd.random() < SEA["drop"]:
            return
        col = jit(mix(col, rnd.choice(SEA["cols"]), SEA["t"] * rnd.uniform(0.6, 1.0)), rnd, 0.06)
    V, F = ico(sub)
    P = [np.array(c) + np.array([v[0] * rx * (1 + rnd.uniform(-noise, noise)), v[1] * ry * (1 + rnd.uniform(-noise, noise)), v[2] * rz * (1 + rnd.uniform(-noise, noise))]) for v in V]
    for a, b, d in F:
        cy = (V[a][1] + V[b][1] + V[d][1]) / 3
        sh = 0.72 + 0.4 * (cy * 0.5 + 0.5)
        cc = tuple(min(255, int(x * sh * rnd.uniform(0.94, 1.06))) for x in col)
        m.tri(P[a], P[b], P[d], cc)


def tiers(m, x, z, y0, y1, rad, n_t, sides, col, rnd, droop=0.0, ripple=0.0, spikes=0):
    for t in range(n_t):
        f = t / (n_t - 1 if n_t > 1 else 1)
        yb = y0 + (y1 - y0) * f * 0.82
        yt = yb + (y1 - y0) * (1.0 / n_t) * 1.9 + 0.3 if t < n_t - 1 else y1
        r = rad * (1 - f * 0.82)
        top = (x, yt, z)
        for i in range(sides):
            a0, a1 = 2 * math.pi * i / sides, 2 * math.pi * (i + 1) / sides
            r0 = r * (1 + rnd.uniform(-ripple, ripple))
            r1 = r * (1 + rnd.uniform(-ripple, ripple))
            p0 = (x + math.cos(a0) * r0, yb - droop * r0, z + math.sin(a0) * r0)
            p1 = (x + math.cos(a1) * r1, yb - droop * r1, z + math.sin(a1) * r1)
            sh = 0.8 + 0.3 * math.cos(a0 + 0.8)
            lo = tuple(min(255, int(c * sh * 0.75)) for c in col)
            hi = tuple(min(255, int(c * sh * 1.12)) for c in col)
            m.tri(p0, p1, top, hi)
            m.tri(p1, p0, (x, yb - 0.2, z), lo)


BARK = (92, 70, 50)
GREENS = [(84, 140, 62), (70, 128, 58), (96, 150, 64), (110, 140, 52), (62, 114, 54), (124, 150, 70)]
AUTUMN = [(196, 120, 40), (210, 170, 50), (170, 70, 40)]

# 38 authentic Skopje / Gradski Park / Vardar Quay / Vodno tree species + dead + bush.
# Palette tints are natural neutral-warm/cool botanical multipliers over the full-colour foliage sprites.
SPECIES = {
    # --- Core Skopje conifers & columnar trees (Vodno, Gazi Baba, parks, Vardar) ---
    "spruce":        dict(kind="conifer", bark=(86, 66, 48), pal=[(178, 212, 178), (168, 206, 184), (188, 218, 182)], h=(8, 14), rad=(2.2, 3.2), tiers=(8, 11), droop=(0.15, 0.30)),
    "bluespruce":    dict(kind="conifer", bark=(84, 68, 56), pal=[(156, 204, 212), (148, 196, 208)], h=(7, 13), rad=(2.0, 3.0), tiers=(8, 11), droop=(0.10, 0.24)),
    "fir":           dict(kind="conifer", bark=(96, 86, 76), pal=[(164, 204, 172), (172, 210, 178)], h=(9, 15), rad=(2.3, 3.3), tiers=(8, 11), droop=(0.08, 0.20)),
    "blackpine":     dict(kind="conifer", bark=(76, 58, 46), pal=[(164, 198, 166), (176, 206, 172)], h=(9, 16), rad=(2.4, 3.5), tiers=(6, 9), droop=(0.0, 0.12)),
    "scotspine":     dict(kind="umbrella", bark=(128, 82, 54), pal=[(180, 212, 176), (192, 218, 184)], h=(9, 15), rad=(3.0, 4.2), ry=0.36, tf=0.58, lumps=(5, 7), spread=(0.9, 1.3), leaf="needles"),
    "oldpine":       dict(kind="umbrella", bark=(94, 70, 52), pal=[(176, 208, 174), (186, 214, 180)], h=(10, 15), rad=(3.5, 4.8), ry=0.32, tf=0.56, lumps=(5, 7), spread=(1.0, 1.3), leaf="needles"),  # Mature flat-topped Vodno Black Pine (Pinus nigra)
    "cedar":         dict(kind="conifer", bark=(90, 70, 56), pal=[(166, 208, 194), (176, 216, 204)], h=(9, 15), rad=(3.2, 4.4), tiers=(5, 7), droop=(0.28, 0.48)),
    "atlascedar":    dict(kind="conifer", bark=(92, 76, 62), pal=[(158, 204, 210), (168, 212, 214)], h=(10, 16), rad=(3.0, 4.2), tiers=(6, 8), droop=(0.20, 0.38)),
    "cypress":       dict(kind="column", bark=(100, 80, 60), pal=[(162, 202, 168), (172, 210, 174)], h=(8, 14), rad=(0.8, 1.3), tf=0.08),
    "poplar":        dict(kind="column", bark=(102, 92, 80), pal=[(204, 232, 186), (214, 238, 194)], h=(12, 19), rad=(1.1, 1.8), tf=0.20),
    "whitepoplar":   dict(kind="broad", bark=(172, 168, 156), pal=[(206, 232, 196), (216, 238, 204)], h=(11, 17), rad=(3.6, 5.0), ry=0.78, tf=0.34, lumps=(6, 8), spread=(0.9, 1.2), fall=[(220, 196, 70)], leaf="lobed"),

    # --- Iconic Skopje boulevard & Gradski Park deciduous trees ---
    "plane":         dict(kind="broad", bark=(152, 144, 124), pal=[(222, 238, 202), (232, 244, 212)], h=(12, 20), rad=(4.4, 6.0), ry=0.64, tf=0.33, lumps=(6, 8), spread=(1.0, 1.25), fall=[(210, 162, 62), (186, 130, 50)], leaf="palmate"),
    "linden":        dict(kind="broad", bark=(90, 76, 62), pal=[(214, 238, 192), (224, 244, 202)], h=(10, 16), rad=(3.2, 4.6), ry=0.84, tf=0.30, lumps=(6, 8), spread=(0.85, 1.1), fall=[(220, 192, 68)], leaf="ovate"),
    "chestnut":      dict(kind="broad", bark=(84, 66, 52), pal=[(190, 224, 176), (202, 232, 184)], h=(10, 15), rad=(3.6, 5.0), ry=0.80, tf=0.30, lumps=(6, 8), spread=(0.9, 1.15), fall=[(204, 126, 48)], leaf="palmcomp"),
    "locust":        dict(kind="broad", bark=(74, 62, 52), pal=[(222, 242, 194), (232, 246, 204)], h=(10, 16), rad=(3.0, 4.3), ry=0.72, tf=0.38, lumps=(5, 7), spread=(0.9, 1.2), fall=[(228, 208, 78)], leaf="pinnate"),
    "ailanthus":     dict(kind="broad", bark=(112, 102, 90), pal=[(212, 236, 192), (222, 242, 200)], h=(8, 14), rad=(3.0, 4.4), ry=0.70, tf=0.36, lumps=(5, 7), spread=(1.0, 1.25), fall=[(212, 180, 68)], leaf="pinnate"),
    "maple":         dict(kind="broad", bark=(92, 80, 68), pal=[(214, 238, 190), (224, 244, 198)], h=(8, 13), rad=(3.0, 4.2), ry=0.80, tf=0.33, lumps=(5, 7), spread=(0.85, 1.1), fall=[(206, 72, 44), (224, 126, 48)], leaf="palmate"),
    "sycamore":      dict(kind="broad", bark=(114, 104, 92), pal=[(204, 232, 184), (214, 238, 192)], h=(10, 16), rad=(3.5, 4.8), ry=0.78, tf=0.34, lumps=(6, 8), spread=(0.9, 1.15), fall=[(216, 174, 58)], leaf="palmate"),
    "norwaymaple":   dict(kind="broad", bark=(86, 76, 66), pal=[(206, 234, 182), (218, 240, 192)], h=(9, 15), rad=(3.4, 4.6), ry=0.76, tf=0.32, lumps=(6, 8), spread=(0.9, 1.15), fall=[(228, 190, 56)], leaf="palmate"),
    "fieldmaple":    dict(kind="broad", bark=(98, 86, 72), pal=[(212, 236, 188), (222, 242, 196)], h=(6, 10), rad=(2.6, 3.6), ry=0.82, tf=0.28, lumps=(5, 7), spread=(0.85, 1.1), fall=[(226, 196, 64)], leaf="palmate"),
    "ash":           dict(kind="broad", bark=(104, 98, 88), pal=[(210, 236, 190), (220, 242, 198)], h=(11, 17), rad=(3.6, 5.0), ry=0.76, tf=0.36, lumps=(6, 8), spread=(0.95, 1.2), fall=[(222, 200, 74)], leaf="pinnate"),
    "mannaash":      dict(kind="broad", bark=(116, 110, 100), pal=[(216, 238, 198), (226, 244, 206)], h=(7, 11), rad=(2.8, 3.8), ry=0.80, tf=0.32, lumps=(5, 7), spread=(0.9, 1.15), fall=[(218, 182, 76)], leaf="pinnate"),
    "sophora":       dict(kind="broad", bark=(88, 80, 68), pal=[(214, 238, 192), (224, 244, 202)], h=(9, 14), rad=(3.5, 4.8), ry=0.68, tf=0.32, lumps=(6, 8), spread=(1.0, 1.25), fall=[(220, 200, 78)], leaf="pinnate"),
    "catalpa":       dict(kind="broad", bark=(106, 94, 80), pal=[(220, 242, 194), (230, 246, 204)], h=(8, 13), rad=(3.4, 4.6), ry=0.72, tf=0.30, lumps=(5, 7), spread=(0.95, 1.2), fall=[(212, 192, 72)], leaf="round"),
    "paulownia":     dict(kind="broad", bark=(114, 102, 88), pal=[(216, 238, 194), (224, 244, 202)], h=(9, 15), rad=(3.6, 4.8), ry=0.74, tf=0.34, lumps=(5, 7), spread=(0.95, 1.2), fall=[(206, 178, 70)], leaf="round"),
    "hackberry":     dict(kind="broad", bark=(122, 116, 108), pal=[(204, 232, 186), (214, 238, 194)], h=(10, 16), rad=(3.8, 5.2), ry=0.74, tf=0.32, lumps=(6, 8), spread=(0.95, 1.2), fall=[(218, 196, 68)], leaf="ovate"),

    # --- Vodno / Skopje native forest & hill broadleaves ---
    "oak":           dict(kind="broad", bark=(82, 64, 48), pal=[(206, 232, 186), (218, 238, 192)], h=(9, 14), rad=(4.0, 5.6), ry=0.64, tf=0.28, lumps=(6, 8), spread=(1.0, 1.25), fall=[(188, 126, 48), (168, 104, 44)], leaf="lobed"),
    "turkeyoak":     dict(kind="broad", bark=(74, 60, 48), pal=[(200, 228, 182), (212, 234, 188)], h=(10, 16), rad=(3.8, 5.2), ry=0.70, tf=0.32, lumps=(6, 8), spread=(0.95, 1.2), fall=[(184, 118, 46)], leaf="lobed"),
    "pubescentoak":  dict(kind="broad", bark=(88, 74, 58), pal=[(204, 230, 188), (214, 236, 194)], h=(7, 12), rad=(3.4, 4.8), ry=0.66, tf=0.26, lumps=(5, 7), spread=(1.0, 1.25), fall=[(190, 134, 54)], leaf="lobed"),
    "hornbeam":      dict(kind="broad", bark=(128, 124, 118), pal=[(208, 234, 188), (218, 240, 196)], h=(8, 13), rad=(3.0, 4.2), ry=0.80, tf=0.28, lumps=(5, 7), spread=(0.85, 1.1), fall=[(220, 184, 62)], leaf="serrate"),
    "beech":         dict(kind="broad", bark=(146, 142, 136), pal=[(206, 234, 186), (216, 240, 194)], h=(11, 17), rad=(4.0, 5.4), ry=0.76, tf=0.34, lumps=(6, 8), spread=(0.95, 1.2), fall=[(206, 134, 46)], leaf="ovate"),

    # --- Skopje parks, courtyards & flowering ornamentals ---
    "walnut":        dict(kind="broad", bark=(96, 88, 78), pal=[(208, 234, 186), (218, 240, 194)], h=(9, 14), rad=(4.0, 5.5), ry=0.74, tf=0.30, lumps=(6, 8), spread=(1.0, 1.2), fall=[(210, 178, 64)], leaf="pinnate"),
    "judas":         dict(kind="broad", bark=(76, 60, 52), pal=[(214, 236, 196), (234, 184, 214)], h=(5, 8), rad=(2.4, 3.4), ry=0.80, tf=0.28, lumps=(4, 6), spread=(0.9, 1.2), fall=[(224, 196, 74)], leaf="round"),
    "mulberry":      dict(kind="broad", bark=(98, 84, 70), pal=[(216, 240, 192), (226, 244, 200)], h=(6, 10), rad=(3.0, 4.2), ry=0.82, tf=0.28, lumps=(5, 7), spread=(0.85, 1.15), fall=[(224, 204, 72)], leaf="round"),
    "birch":         dict(kind="broad", bark=(224, 222, 214), pal=[(218, 242, 196), (228, 248, 204)], h=(8, 13), rad=(2.4, 3.3), ry=0.90, tf=0.36, lumps=(4, 6), spread=(0.75, 1.0), fall=[(232, 202, 64)], leaf="serrate"),
    "cherry":        dict(kind="broad", bark=(108, 78, 66), pal=[(218, 240, 196), (242, 206, 218)], h=(6, 9), rad=(2.8, 3.8), ry=0.78, tf=0.30, lumps=(5, 7), spread=(0.9, 1.15), fall=[(220, 142, 54)], leaf="serrate"),
    "crabapple":     dict(kind="broad", bark=(94, 78, 66), pal=[(212, 236, 190), (238, 198, 210)], h=(5, 8), rad=(2.6, 3.6), ry=0.80, tf=0.28, lumps=(4, 6), spread=(0.9, 1.15), fall=[(216, 168, 58)], leaf="ovate"),
    "willow":        dict(kind="weep", bark=(84, 70, 52), pal=[(226, 240, 204), (234, 244, 212)], h=(9, 13), rad=(3.2, 4.4), tf=0.36, fall=[(212, 192, 74)]),

    # --- Deadwood & Shrubs ---
    "dead":          dict(kind="dead", bark=(80, 66, 54), h=(5, 9), rad=(1.6, 2.6), tf=0.50),
    "bush":          dict(kind="bush", bark=BARK, pal=[(214, 234, 196), (224, 240, 206)], h=(0.6, 1.1), rad=(0.5, 1.0)),
}

# 20 authentic Skopje shrub species (JP Parkovi i Zelenilo hedges, Gradski Park ornamentals & Vodno scrub)
BUSH_SPECIES = (
    # (name, height, radius, leaf_kind, base_tint)
    ("privet",          1.12, 0.92, "ovate",   (212, 238, 190)),
    ("boxwood",         0.86, 0.78, "round",   (194, 228, 178)),
    ("cherrylaurel",    1.32, 1.08, "ovate",   (184, 224, 176)),
    ("photinia",        1.26, 1.02, "serrate", (224, 192, 178)),
    ("spirea",          1.15, 1.04, "serrate", (226, 240, 202)),
    ("forsythia",       1.35, 1.14, "ovate",   (238, 234, 164)),
    ("firethorn",       1.28, 1.06, "round",   (212, 232, 186)),
    ("cotoneaster",     0.72, 1.12, "round",   (196, 226, 182)),
    ("burningbush",     1.22, 1.00, "ovate",   (218, 234, 188)),
    ("mahonia",         0.94, 0.88, "pinnate", (188, 222, 176)),
    ("rose",            0.96, 0.86, "serrate", (214, 236, 192)),
    ("lilac",           1.48, 1.16, "round",   (208, 232, 194)),
    ("hibiscus",        1.38, 1.02, "lobed",   (212, 236, 194)),
    ("creepingjuniper", 0.58, 1.16, "bough",   (176, 216, 196)),
    ("savinjuniper",    0.84, 1.08, "bough",   (170, 212, 188)),
    ("vodnosage",       0.82, 0.92, "narrow",  (204, 226, 206)),
    ("dogwood",         1.34, 1.10, "ovate",   (212, 236, 190)),
    ("hawthorn",        1.42, 1.14, "lobed",   (204, 232, 186)),
    ("blackthorn",      1.24, 1.04, "serrate", (196, 226, 184)),
    ("elderberry",      1.52, 1.22, "pinnate", (216, 238, 192)),
)


def params(species, seed):
    """Everything that varies between two trees of one species, drawn from the seed (same for every LOD)."""
    sp = SPECIES[species]
    r = random.Random(seed * 7919 + 13)
    u = lambda ab: r.uniform(*ab)
    p = dict(sp)
    p["H"] = u(sp["h"])
    p["R"] = u(sp["rad"])
    p["lean"] = (r.uniform(-0.08, 0.08) * p["H"], r.uniform(-0.08, 0.08) * p["H"])
    p["col"] = jit(r.choice(sp.get("fall", AUTUMN)) if sp["kind"] in ("broad", "weep") and r.random() < 0.08 else (r.choice(sp["pal"]) if "pal" in sp else BARK), r, 0.07)
    p["bark"] = jit(sp["bark"], r, 0.10)
    p["asym"] = (r.uniform(-0.22, 0.22) * p["R"], r.uniform(-0.22, 0.22) * p["R"])
    p["aspect"] = r.uniform(0.88, 1.16)
    p["nl"] = r.randint(*sp["lumps"]) if "lumps" in sp else 0
    p["spr"] = u(sp["spread"]) if "spread" in sp else 1.0
    p["ntier"] = r.randint(*sp["tiers"]) if "tiers" in sp else 0
    p["dr"] = u(sp["droop"]) if "droop" in sp else 0.0
    p["seed"] = r.randint(0, 99999)
    return p


FALL = {0: None, 1: dict(t=0.45, drop=0.0), 2: dict(t=0.95, drop=0.0), 3: dict(t=1.0, drop=0.3)}
FALLCOLS = [(196, 120, 40), (210, 170, 50), (170, 70, 40), (184, 140, 44), (150, 60, 36)]


def _build_broadleaf(m, species, p, lvl, rnd):
    """Option B sinuous open-crown broadleaf: curved Hermite trunk/boughs, swollen collars, fine twigs & airy fronds."""
    H, R, col, bark = p["H"], p["R"], p["col"], p["bark"]
    th = H * p["tf"]
    lean = (p["lean"][0] * 0.55, p["lean"][1] * 0.55)
    r_base = 0.26 + 0.015 * R
    r_top = r_base * 0.58
    t_pts, trunk_dir = sinuous_trunk(m, th, r_base, r_top, lean, bark, rnd, lvl)

    crown_center = np.array([lean[0], th + R * p["ry"] * 0.82, lean[1]])
    crown_scale = np.array([R * 1.1, R * p["ry"] * 1.15, R * 1.1])
    leaf_kind = p.get("leaf", "ovate")
    curved = lvl >= 3
    gnarl = 0.22 if species in ("oak", "turkeyoak", "pubescentoak") else 0.15

    def grow(origin, p_dir, t_dir, length, rad, depth):
        segs = (5 if lvl == 4 else 3) if depth == 2 else (4 if lvl == 4 else 2)
        sides = (6 if lvl == 4 else 5) if depth == 2 else (4 if lvl == 4 else 4)
        if depth >= 3 - (lvl - 1):
            pts, end_d = sinuous_bough(m, origin, p_dir, t_dir, length, rad, rad * 0.54, sides, bark, rnd, segs=segs, droop_end=0.14 if depth == 2 else 0.05, gnarl=gnarl)
        else:
            p1 = origin + unit(t_dir) * length
            pts, end_d = [origin, p1], unit(t_dir)

        if depth == 1:
            if lvl >= 3 and rnd.random() < 0.72:
                idx_p = len(pts) // 2
                shoot = pts[idx_p] - crown_center
                shoot[1] = max(0.25, shoot[1] + 0.35)
                anchor_fronds(m, pts[idx_p], unit(shoot),
                              R * rnd.uniform(0.43, 0.56), leaf_kind, crown_center, crown_scale, rnd,
                              tint=col, n=1 if lvl == 3 else 2, ao_base=0.58, curved=curved)
        if depth == 0:
            if lvl == 4:
                tips = add_fine_twigs(m, pts[-1], end_d, R * 0.19, bark, rnd, count=2)
                for tp, td in tips:
                    anchor_fronds(m, tp - td * 0.15, unit(td + (tp - crown_center) * 0.18 + np.array([0.0, 0.20, 0.0])),
                                  R * rnd.uniform(0.40, 0.55), leaf_kind, crown_center, crown_scale, rnd,
                                  tint=col, n=2, ao_base=0.68, curved=True)
            else:
                # LOD 2-3: larger, fewer fronds preserving exact silhouette
                sc = 1.51 if lvl == 2 else 1.28
                anchor_fronds(m, pts[-1], unit(end_d + (pts[-1] - crown_center) * 0.20 + np.array([0.0, 0.22, 0.0])),
                              R * rnd.uniform(0.42, 0.54) * sc, leaf_kind, crown_center, crown_scale, rnd,
                              tint=col, n=1 if lvl == 2 else 2, ao_base=0.66, curved=curved)
            return

        n_kids = 3 if depth == 2 else (3 if lvl == 4 else 2)
        a0 = rnd.uniform(0.0, math.tau)
        for k in range(n_kids):
            ang = a0 + math.tau * k / n_kids + rnd.uniform(-0.32, 0.32)
            attach_i = len(pts) - 1 if k < 2 else max(1, len(pts) - 2)
            loc_pdir = unit(pts[min(len(pts) - 1, attach_i + 1)] - pts[max(0, attach_i - 1)])
            spread = rnd.uniform(0.56, 1.06)
            nd = unit(loc_pdir * math.cos(spread) + np.array([math.cos(ang), (0.32 if k else -0.28), math.sin(ang)]) * math.sin(spread))
            # A low fork turns back toward daylight before the next flush of leaves.
            if pts[attach_i][1] < th + .35 * R:
                nd[1] = max(.26, nd[1])
                nd = unit(nd)
            grow(pts[attach_i], loc_pdir, nd, length * rnd.uniform(0.40 if k == 0 else 0.56, 0.78), rad * 0.56, depth - 1)

    n_primary = min(6, max(4, p["nl"] - 1))
    n_t = len(t_pts) - 1
    for i in range(n_primary):
        ang = math.tau * i / n_primary + rnd.uniform(-0.24, 0.24)
        t_idx = max(1, int(n_t * (0.68 if i % 3 == 0 else (0.84 if i % 3 == 1 else 1.0))))
        # Lower scaffold limbs spread outward, upper leaders grow towards the light.
        elev = rnd.uniform(0.30, 0.50) + .16 * (i % 3)
        d = unit([math.cos(ang) * math.cos(elev), math.sin(elev) + 0.14, math.sin(ang) * math.cos(elev)])
        # Use the same dominant growth direction in every detail ring.
        bias = (p["asym"][0] * d[0] + p["asym"][1] * d[2]) / R
        reach = R * rnd.uniform(0.50, 0.70) * (0.98 + 0.55 * bias)
        grow(t_pts[t_idx], trunk_dir, d, reach, r_top * 0.74, depth=2)

    # Central upper leader (fills crown dome naturally without hollow V-gap!)
    grow(t_pts[-1], trunk_dir, unit([rnd.uniform(-0.14, 0.14), 1.0, rnd.uniform(-0.14, 0.14)]), R * 0.58, r_top * 0.76, depth=2)


def _build_umbrella_pine(m, p, lvl, rnd):
    """Mature flat-topped Vodno Black Pine / Scots Pine: sinuous trunk + spreading umbrella boughs + needle pads."""
    H, R, col, bark = p["H"], p["R"], p["col"], p["bark"]
    th = H * p["tf"]
    lean = (p["lean"][0] * 0.5, p["lean"][1] * 0.5)
    t_pts, trunk_dir = sinuous_trunk(m, th, 0.34, 0.20, lean, bark, rnd, lvl)
    crown_center = np.array([lean[0], th + R * 0.52, lean[1]])
    crown_scale = np.array([R * 1.15, R * 0.44, R * 1.15])
    curved = lvl >= 3
    n_t = len(t_pts) - 1

    for i in range(6):
        ang = math.tau * i / 6.0 + rnd.uniform(-0.20, 0.20)
        d0 = unit([math.cos(ang) * 0.84, 0.58 + rnd.uniform(-0.08, 0.10), math.sin(ang) * 0.84])
        t_idx = max(1, int(n_t * (0.76 if i % 2 == 0 else 0.94)))
        pts, end_d = sinuous_bough(m, t_pts[t_idx], trunk_dir, d0, R * rnd.uniform(0.70, 0.88), 0.14, 0.05, 6 if lvl == 4 else 4, bark, rnd, segs=5 if lvl == 4 else 3, droop_end=0.16, gnarl=0.20)
        for k in range(3 if lvl >= 3 else 2):
            ka = ang + (k - 1) * 0.55 + rnd.uniform(-0.14, 0.14)
            kd = unit([math.cos(ka) * 0.72, 0.70, math.sin(ka) * 0.72])
            s_pts, s_end = sinuous_bough(m, pts[-1] if k != 1 else pts[max(1, len(pts) - 2)], end_d, kd, R * rnd.uniform(0.30, 0.42), 0.052, 0.020, 4, bark, rnd, segs=3 if lvl == 4 else 2, droop_end=0.18, gnarl=0.16)
            sc = 1.38 if lvl == 2 else (1.14 if lvl == 3 else 1.0)
            anchor_fronds(m, s_pts[-1] - np.array([0.0, 0.14, 0.0]), unit([math.cos(ka) * 0.24, 1.0, math.sin(ka) * 0.24]),
                          R * rnd.uniform(0.44, 0.58) * sc, "needles", crown_center, crown_scale, rnd,
                          tint=col, n=2 if lvl >= 3 else 1, ao_base=0.66, spread=0.42, curved=curved)

    for i in range(3):
        ang = math.tau * i / 3.0 + rnd.uniform(-0.28, 0.28)
        pts, _ = sinuous_bough(m, t_pts[-1], trunk_dir, unit([math.cos(ang) * 0.36, 1.0, math.sin(ang) * 0.36]), R * 0.60, 0.11, 0.036, 5 if lvl == 4 else 4, bark, rnd, segs=4 if lvl == 4 else 2, droop_end=0.10, gnarl=0.16)
        sc = 1.35 if lvl == 2 else 1.05
        anchor_fronds(m, pts[-1] - np.array([0.0, 0.14, 0.0]), np.array([0.0, 1.0, 0.0]),
                      R * rnd.uniform(0.50, 0.64) * sc, "needles", crown_center, crown_scale, rnd,
                      tint=col, n=2, ao_base=0.72, spread=0.44, curved=curved)


def _build_willow(m, p, lvl, rnd):
    """Vardar Weeping Willow: sinuous gnarled trunk + smooth rounded dome of arching boughs + airy cascading curtains."""
    H, R, col, bark = p["H"], p["R"], p["col"], p["bark"]
    th = H * p["tf"]
    lean = (p["lean"][0] * 0.45, p["lean"][1] * 0.45)
    t_pts, trunk_dir = sinuous_trunk(m, th, 0.38, 0.22, lean, bark, rnd, lvl)
    crown_center = np.array([lean[0], th + R * 0.65, lean[1]])
    crown_scale = np.array([R * 1.12, R * 0.92, R * 1.12])
    curved = lvl >= 3
    n_t = len(t_pts) - 1

    rings = ((4, 0.44, 0.92, 0.35), (8 if lvl >= 3 else 6, 0.84, 0.56, 0.22))
    for ring_idx, (n_l, rad_k, rise_k, drop_k) in enumerate(rings):
        for i in range(n_l):
            ang = math.tau * i / n_l + ring_idx * 0.4 + rnd.uniform(-0.18, 0.18)
            p0 = t_pts[n_t if ring_idx == 0 else max(1, int(n_t * (0.72 if i % 3 == 0 else 0.92)))]
            p_end = p0 + np.array([math.cos(ang) * R * rad_k, R * (rise_k - drop_k), math.sin(ang) * R * rad_k])
            t0 = unit(trunk_dir * 0.45 + np.array([math.cos(ang) * 0.35, 1.0, math.sin(ang) * 0.35])) * R * (1.25 if ring_idx == 0 else 1.15)
            t1 = unit(np.array([math.cos(ang) * 0.80, -0.60, math.sin(ang) * 0.80])) * R * 0.85
            segs = 6 if lvl == 4 else 3
            pts = hermite_curve(p0, t0, p_end, t1, segs)
            rads = [0.135 * (1.0 - k / segs) ** 0.9 + 0.022 for k in range(segs + 1)]
            add_tube(m, pts, rads, 5 if lvl >= 3 else 4, bark, collar=(lvl >= 3))

            stations = ((segs // 2, 1.18, 0.50, 0.72), (segs, 1.24, 0.52, 0.76)) if lvl == 2 else (
                (max(1, segs // 2), 1.15, 0.48, 0.70), (max(1, (segs * 3) // 4), 1.34, 0.52, 0.72), (segs, 1.36, 0.50, 0.76)
            )
            for idx_p, dk, wk, ao_b in stations:
                anchor = pts[idx_p] + np.array([0.0, 0.24, 0.0])
                m.pads.append((anchor + np.array([0.0, -R * dk * 0.35, 0.0]), R * 0.40))
                cnt = 2 if (lvl == 4 and idx_p >= (segs * 3) // 4) else 1
                sc = 1.25 if lvl == 2 else 1.0
                for k in range(cnt):
                    ca = ang + (k - 0.5) * 1.0 + rnd.uniform(-0.22, 0.22)
                    right = np.array([-math.sin(ca), 0.0, math.cos(ca)]) * (R * wk * sc * rnd.uniform(0.84, 1.16))
                    down = np.array([math.cos(ang) * 0.14, -1.0, math.sin(ang) * 0.14]) * (R * dk * rnd.uniform(0.86, 1.14))
                    jt = jit(mix(col, (106, 145, 105), 0.48 if ring_idx == 0 else 0.28), rnd, 0.07)
                    vfold_frond(m, anchor, right, down, ("narrow", rnd.randrange(4)), crown_center, crown_scale, rnd,
                                tint=jt, ao_base=ao_b, fold=0.18, droop=0.12, flip_u=(rnd.random() < 0.5), hang_from_top=True, curved=curved)


def upright_crown(m, species, p, lvl, rnd):
    """Conifers & columnar trees: sinuous leader, root buttresses (LOD 4), golden-angle curved boughs & self-shadows."""
    H, R, col, bark = p["H"], p["R"], p["col"], p["bark"]
    column = p["kind"] == "column"
    start = p.get("tf", 0.28 if species == "blackpine" else 0.15)
    lean = (p["lean"][0] * 0.32, p["lean"][1] * 0.32)
    t_pts, _ = sinuous_trunk(m, H * 0.96, 0.17 if column else 0.25, 0.018, lean, bark, rnd, lvl)
    crown_center = np.array([lean[0], H * (0.5 + start * 0.4), lean[1]])
    crown_scale = np.array([R * 1.05, H * 0.46, R * 1.05])

    variant = {"spruce": 0, "bluespruce": 0, "fir": 0, "blackpine": 1, "cedar": 2, "atlascedar": 2, "cypress": 3}.get(species)
    kind = "round" if species == "poplar" else "bough"
    curved = lvl >= 3
    count = (48 if column else p["ntier"] * 6)
    if lvl == 2:
        count = max(18, count // 2)
    elif lvl == 3:
        count = max(28, int(count * 0.72))

    n_t = len(t_pts) - 1
    for i in range(count):
        f = (i + rnd.uniform(0.15, 0.85)) / count
        tf = min(0.999, start + (0.96 - start) * f) * n_t
        idx = int(tf)
        frac = tf - idx
        base = t_pts[idx] * (1.0 - frac) + t_pts[min(idx + 1, n_t)] * frac

        ang = i * 2.39996 + rnd.uniform(-0.24, 0.24)
        width = (1.0 - 0.70 * (f ** 3)) if column else (1.0 - f * 0.88) ** (0.48 if species == "blackpine" else 0.72)
        reach = R * width * rnd.uniform(0.76, 1.16)
        rise = (1.42 if column else (0.46 * f - p["dr"])) * reach
        limb = np.array([math.cos(ang) * reach, min(H - base[1], rise), math.sin(ang) * reach])

        if lvl >= 3 and reach > 0.35:
            add_tube(m, [base, base + limb * 0.66], [0.048 * (1.0 - f) + 0.012, 0.012], 4, bark, collar=(lvl == 4))

        bl = max(0.68, float(np.linalg.norm(limb))) * (1.22 if lvl == 2 else 1.08)
        side = np.array([-math.sin(ang), 0.0, math.cos(ang)])
        m.pads.append((base + limb * 0.52, bl * 0.36))
        rolls = (0.0, 0.44) if (lvl == 4 and (i % 2 == 0 or f > 0.65)) else (0.0,)
        v_idx = rnd.randrange(4) if variant is None else variant
        for k, roll in enumerate(rolls):
            sv = unit(side * math.cos(roll) + np.array([0.0, 1.0, 0.0]) * math.sin(roll))
            jt = jit(col, rnd, 0.07)
            vfold_frond(m, base, sv * bl * 0.54, unit(limb) * bl, (kind, v_idx), crown_center, crown_scale, rnd,
                        tint=jt, ao_base=0.54 + 0.28 * f, fold=0.18, droop=-0.14 if not column else 0.10, flip_u=(k == 1), curved=curved)


FAR_TYPES = ("broad", "pine", "column", "willow")
BUSH_TYPES = ("privet", "sage", "spirea", "juniper")
FAR_VARIANTS = 5
VARIANTS = 4  # model seeds per live species (38 Skopje species x 4 seeds = 152 unique tree silhouettes)


@lru_cache(None)
def silhouette(species, seed):
    if species == "bush":
        _, height, rad, _, _ = BUSH_SPECIES[seed % len(BUSH_SPECIES)]
        return rad, height, (seed // FAR_VARIANTS) % len(BUSH_TYPES), FAR_VARIANTS + (seed % FAR_VARIANTS)
    height, width = extent(species, seed % VARIANTS, 2)
    index = CAPTURE_SPECIES.index(species) * VARIANTS + seed % VARIANTS
    row, col = divmod(index, CAPTURE_COLS // 2)
    return width * 1.04, height * 1.04, col * 2, row


def tree(species, lvl, seed=7, season=0, cards=True):
    p = params(species, seed)
    ever = p["kind"] in ("conifer", "column", "umbrella") and species not in ("poplar",)
    f = FALL[season] if not ever else None
    SEA.update(on=bool(f))
    if f:
        r0 = random.Random(seed * 31 + 5)
        fc = p.get("fall") or FALLCOLS
        base = r0.choice(fc)
        SEA.update(f, cols=[base, mix(base, r0.choice(fc), 0.5), r0.choice(fc)])
    rnd = random.Random(p["seed"])
    m = M()
    k = p["kind"]
    H, R, col, bark = p["H"], p["R"], p["col"], p["bark"]
    lx, lz = p["lean"]
    ax, az = p["asym"]
    ns = (4, 6, 8, 8)[lvl - 1]

    if lvl == 1 and cards and k != "dead":
        width, height, column, row = silhouette(species, seed)
        for side, right in enumerate(((width, 0, 0), (0, 0, width))):
            card(m, (0, 0, 0), right, (0, height * 0.5, 0), ("capture", column + side, row), (255, 255, 255))
    elif cards and lvl >= 2 and k in ("conifer", "column"):
        upright_crown(m, species, p, lvl, rnd)
    elif cards and lvl >= 2 and k == "umbrella":
        _build_umbrella_pine(m, p, lvl, rnd)
    elif cards and lvl >= 2 and k == "weep":
        _build_willow(m, p, lvl, rnd)
    elif cards and lvl >= 2 and k == "broad":
        _build_broadleaf(m, species, p, lvl, rnd)
    elif k == "conifer":
        th = H * 0.18
        cyl(m, (0, 0, 0), (lx * 0.3, th + 1, lz * 0.3), 0.22, 0.1, ns, bark)
        tiers(m, lx, lz, th - 0.4, H, R, max(2, p["ntier"] // 2), 7, col, rnd)
    elif k == "column":
        th = H * p["tf"]
        top = H - th
        cyl(m, (0, 0, 0), (lx * 0.4, th + 1, lz * 0.4), 0.15, 0.08, ns, bark)
        blob(m, (lx, th + top / 2, lz), R * 0.8, top / 2, R * 0.8, 0, col, rnd)
    elif k == "weep":
        th = H * p["tf"]
        cyl(m, (0, 0, 0), (lx, th, lz), 0.3, 0.16, ns, bark)
        blob(m, (lx, th + R * 0.45, lz), R, R * 0.9, R, 0, col, rnd)
    elif k == "dead":
        th = H * p["tf"]
        cyl(m, (0, 0, 0), (lx, th + H * 0.2, lz), 0.2, 0.06, ns, bark)
        nb = (3, 5, 7, 10)[lvl - 1]
        for _ in range(nb):
            a = rnd.uniform(0, 6.28)
            y = th * rnd.uniform(0.5, 1.0) + H * 0.15
            ln = R * rnd.uniform(0.7, 1.2)
            e = (lx + math.cos(a) * ln, y + ln * 0.8, lz + math.sin(a) * ln)
            cyl(m, (lx * 0.8, y, lz * 0.8), e, 0.1, 0.02, 4 if lvl < 3 else 6, bark)
            if lvl == 4:
                e2 = (e[0] + math.cos(a + 0.6) * ln * 0.5, e[1] + ln * 0.35, e[2] + math.sin(a + 0.6) * ln * 0.5)
                cyl(m, e, e2, 0.05, 0.01, 5, bark)
    else:  # shadow proxy for broad / umbrella
        th = H * p["tf"]
        cr = R
        ch = cr * p["ry"] * p["aspect"]
        cyl(m, (0, 0, 0), (lx, th, lz), 0.17, 0.12, ns, bark)
        blob(m, (lx + ax * 0.3, th + ch * 0.85, lz + az * 0.3), cr * 0.88, ch * 0.88, cr * 0.88, 1, col, rnd)
    return m


# ------------------------------------------------------------------ game interface
LEAF_KINDS = ["palmate", "palmcomp", "ovate", "round", "lobed", "pinnate", "serrate", "narrow", "needles", "bough"]
CAPTURE_SPECIES = tuple(sp for sp in SPECIES if sp not in ("dead", "bush"))
CAPTURE_N, CAPTURE_COLS = 96, 10
CAPTURE_START = len(LEAF_KINDS) + 2 * FAR_VARIANTS + 1
ATLAS_N = 256
CAPTURE_ROWS = math.ceil(len(CAPTURE_SPECIES) * VARIANTS * 2 / CAPTURE_COLS)
ATLAS_ROWS = CAPTURE_START + math.ceil(CAPTURE_ROWS * CAPTURE_N / ATLAS_N) + 1
BRANCH_DIR = Path(__file__).resolve().parents[1] / "assets" / "trees"
_ATLAS = {}


def _dilate_rgba(rgba_u8):
    """Interior-eroded RGB edge dilation so mipmaps never show white/dark halos."""
    arr = rgba_u8.astype(np.float32)
    rgb = arr[:, :, :3].copy()
    alpha = arr[:, :, 3] / 255.0
    h, w = alpha.shape
    min_c = rgb.min(axis=2)
    chroma = rgb.max(axis=2) - min_c
    core = (alpha > 0.82) & ~((min_c > 210.0) & (chroma < 26.0))
    eroded = core.copy()
    eroded[1:-1, 1:-1] = core[1:-1, 1:-1] & core[:-2, 1:-1] & core[2:, 1:-1] & core[1:-1, :-2] & core[1:-1, 2:]
    valid = eroded | ((alpha > 0.68) & (min_c < 145.0))
    for _ in range(12):
        if valid.all():
            break
        acc = np.zeros_like(rgb)
        cnt = np.zeros((h, w, 1), dtype=np.float32)
        for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            sy0, sy1 = max(0, -dy), min(h, h - dy)
            sx0, sx1 = max(0, -dx), min(w, w - dx)
            ty0, ty1 = max(0, dy), min(h, h + dy)
            tx0, tx1 = max(0, dx), min(w, w + dx)
            vs = valid[sy0:sy1, sx0:sx1][..., None]
            acc[ty0:ty1, tx0:tx1] += rgb[sy0:sy1, sx0:sx1] * vs
            cnt[ty0:ty1, tx0:tx1] += vs
        newly = (~valid) & (cnt[..., 0] > 0)
        rgb[newly] = acc[newly] / cnt[newly]
        valid |= newly
    out = np.zeros((h, w, 4), dtype=np.uint8)
    out[:, :, :3] = np.clip(rgb, 0, 255).astype(np.uint8)
    out[:, :, 3] = np.clip(alpha * 255.0, 0, 255).astype(np.uint8)
    return out


def _make_pbr(alb_u8):
    """Derive tangent micro-normals (RG), translucency (B), and micro-AO (A) from the foliage atlas."""
    rgb = alb_u8[:, :, :3].astype(np.float32)
    lum = (rgb[:, :, 0] * 0.2126 + rgb[:, :, 1] * 0.7152 + rgb[:, :, 2] * 0.0722) / 255.0
    dx = np.zeros_like(lum)
    dy = np.zeros_like(lum)
    dx[:, 1:-1] = (lum[:, 2:] - lum[:, :-2]) * 2.8
    dy[1:-1, :] = (lum[2:, :] - lum[:-2, :]) * 2.8
    nlen = np.sqrt(dx * dx + dy * dy + 1.0) + 1e-6
    nx = (-dx / nlen) * 0.5 + 0.5
    ny = (-dy / nlen) * 0.5 + 0.5
    greenness = np.clip((rgb[:, :, 1] - np.maximum(rgb[:, :, 0] * 0.88, rgb[:, :, 2])) / 50.0, 0.0, 1.0)
    trans = np.clip(greenness * (0.45 + 0.55 * lum), 0.0, 1.0)
    ao = np.clip(0.52 + 0.54 * lum, 0.34, 1.0)
    out = np.empty_like(alb_u8)
    out[:, :, 0] = np.clip(nx * 255.0, 0, 255).astype(np.uint8)
    out[:, :, 1] = np.clip(ny * 255.0, 0, 255).astype(np.uint8)
    out[:, :, 2] = np.clip(trans * 255.0, 0, 255).astype(np.uint8)
    out[:, :, 3] = np.clip(ao * 255.0, 0, 255).astype(np.uint8)
    return out


def atlas(baking=False):
    """Full-colour botanical foliage atlas with RGB edge dilation (preserves twig/leaf depth while allowing species tint)."""
    if baking or "img" not in _ATLAS:
        n = ATLAS_N
        img = np.zeros((n * ATLAS_ROWS, n * 4, 4), np.uint8)
        img[-n:] = 255  # opaque white for trunks, limbs and solid crowns
        for r, kind in enumerate(LEAF_KINDS):
            row = img[r * n:(r + 1) * n]
            for v in range(4):
                with Image.open(BRANCH_DIR / f"{kind}_{v + 1}.png") as branch:
                    sprite = branch.convert("RGBA").resize((n, n), Image.LANCZOS)
                dil = _dilate_rgba(np.asarray(sprite, np.uint8))
                # Gently lift overall brightness so vertex species tints (around 0.80-0.96) preserve natural twig/leaf hues
                rgb = dil[:, :, :3].astype(np.float32)
                dil[:, :, :3] = np.clip(rgb * 1.18 + 14.0, 0, 255).astype(np.uint8)
                row[:, v * n:(v + 1) * n] = dil
        for block, (prefix, names) in enumerate((("far", FAR_TYPES), ("bush", BUSH_TYPES))):
            for v in range(FAR_VARIANTS):
                r = len(LEAF_KINDS) + block * FAR_VARIANTS + v
                for i, name in enumerate(names):
                    with Image.open(BRANCH_DIR / f"{prefix}_{name}_{v + 1}.png") as sprite:
                        img[r * n:(r + 1) * n, i * n:(i + 1) * n] = _dilate_rgba(np.asarray(sprite.convert("RGBA").resize((n, n), Image.LANCZOS), np.uint8))
        for i, name in enumerate(BUSH_TYPES):
            with Image.open(BRANCH_DIR / f"bush_{name}_top.png") as sprite:
                img[(CAPTURE_START - 1) * n:CAPTURE_START * n, i * n:(i + 1) * n] = _dilate_rgba(np.asarray(sprite.convert("RGBA").resize((n, n), Image.LANCZOS), np.uint8))
        if baking:
            return img
        lod_path = BRANCH_DIR / "lod.png"
        if lod_path.exists():
            with Image.open(lod_path) as sheet:
                sh = np.asarray(sheet.convert("RGBA"), np.uint8)
                h_copy = min(sh.shape[0], img.shape[0] - CAPTURE_START * n - n)
                w_copy = min(sh.shape[1], img.shape[1])
                img[CAPTURE_START * n:CAPTURE_START * n + h_copy, :w_copy] = sh[:h_copy, :w_copy]
        _ATLAS["img"] = img
        _ATLAS["pbr"] = _make_pbr(img)
    return _ATLAS["img"]


def pbr_atlas():
    """Companion PBR atlas (RG = micro-normals, B = translucency, A = micro-AO)."""
    if "pbr" not in _ATLAS:
        atlas()
    return _ATLAS["pbr"]


def far_uv(column, variant):
    """Top left of a whole-tree sprite in the shared atlas."""
    return column / 4, (len(LEAF_KINDS) + variant) / ATLAS_ROWS


def capture_uv(column, row):
    return column * CAPTURE_N / (4 * ATLAS_N), (CAPTURE_START + row * CAPTURE_N / ATLAS_N) / ATLAS_ROWS


def _uv_rect(key):
    if key[0] == "capture":
        _, column, row = key
        u0, v0 = capture_uv(column, row)
        u1, v1 = capture_uv(column + 1, row + 1)
        return u0, v0, u1, v1
    if key[0] == "far":
        u0, v0 = far_uv(*key[1:])
    else:
        kind, v = key
        u0, v0 = v / 4, LEAF_KINDS.index(kind) / ATLAS_ROWS
    return u0 + 0.002, v0 + 0.002 / ATLAS_ROWS, u0 + 0.248, v0 + 0.998 / ATLAS_ROWS


def _uv(key):
    u0, v0, u1, v1 = _uv_rect(key)
    return (u0, v1), (u1, v1), (u1, v0), (u0, v0)


_MESH = {}
BUSH_KIND = 255
BUSH_VARIANTS = len(BUSH_SPECIES)


def shrub(seed, lvl):
    """Twig-and-leaf 3D Skopje shrub: sinuous woody basal stems + curved airy foliage sprays (zero checkerboard dithering)."""
    m = M()
    name, height, rad, leaf_kind, base_tint = BUSH_SPECIES[seed % len(BUSH_SPECIES)]
    rnd = random.Random(seed * 733 + 19)
    crown_center = np.array([0.0, height * 0.46, 0.0])
    crown_scale = np.array([rad, height * 0.56, rad])
    bark = (78, 62, 48)
    curved = lvl >= 3

    n_stems = (2, 3, 4, 6, 8)[min(4, max(0, lvl))]
    low = name in ("cotoneaster", "creepingjuniper", "savinjuniper")
    upright = name in ("lilac", "forsythia", "dogwood", "cherrylaurel")
    for i in range(n_stems):
        ang = math.tau * i / n_stems + rnd.uniform(-0.22, 0.22)
        elev = rnd.uniform(0.20, 0.48) if low else rnd.uniform(0.68, 1.15) if upright else rnd.uniform(0.45, 0.92)
        d = unit([math.cos(ang) * math.cos(elev), math.sin(elev), math.sin(ang) * math.cos(elev)])
        if lvl >= 3:
            pts, end_d = sinuous_bough(m, (0.0, 0.0, 0.0), (0.0, 1.0, 0.0), d, rad * rnd.uniform(0.42, 0.66), 0.022, 0.006, 4, bark, rnd, segs=3, droop_end=-0.08, gnarl=0.14)
            anchor = pts[1] if i % 2 else pts[2]
            tip = pts[-1]
        else:
            anchor = np.array([math.cos(ang) * rad * 0.16, 0.02, math.sin(ang) * rad * 0.16])
            tip = anchor + d * (rad * 0.52)
            end_d = d
        sz = max(height, rad) * (1.15 if lvl == 1 else (0.95 if lvl == 2 else 0.78))
        # Dark older interior shoots, brighter tips. Keep the existing card count.
        sz *= 0.96 + 0.12 * math.sin(ang + seed)
        anchor_fronds(m, anchor, unit(end_d + np.array([0.0, 0.25, 0.0])), sz, leaf_kind, crown_center, crown_scale, rnd,
                      tint=base_tint, n=1 if lvl <= 2 else 2, ao_base=0.54, spread=0.45, curved=curved)
        if lvl == 4:
            anchor_fronds(m, tip, end_d, sz * 0.85, leaf_kind, crown_center, crown_scale, rnd,
                          tint=base_tint, n=2, ao_base=0.72, spread=0.45, curved=True)
    return m


def _apply_self_shadow(sol, crd, pads):
    """Zero-FPS-cost baked directional canopy self-shadowing (upper leaf pads shadow inner crown & trunk)."""
    if not pads:
        return sol, crd
    centers = np.asarray([s[0] for s in pads], dtype=np.float32)
    rads = np.asarray([s[1] for s in pads], dtype=np.float32)
    sd = np.array([0.48, 0.72, 0.50], dtype=np.float32)
    sd /= np.linalg.norm(sd)

    def _occ(arrs, is_leaf):
        pos, uv, col = arrs
        if not len(pos):
            return arrs
        col = col.copy()
        occ = np.zeros(len(pos), dtype=np.float32)
        for i in range(0, len(pos), 1024):
            P = pos[i:i + 1024]
            diff = centers[None, :, :] - P[:, None, :]
            proj = np.einsum("bmk,k->bm", diff, sd)
            dist2 = np.einsum("bmk,bmk->bm", diff, diff) - proj * proj
            hit = (proj > (0.50 if is_leaf else 0.30)) & (dist2 < (rads[None, :] ** 2))
            occ[i:i + 1024] = np.clip(hit.sum(axis=1) * (0.12 if is_leaf else 0.11), 0.0, 0.50)
        shade = 1.0 - occ
        col[:, 0] = np.clip(col[:, 0].astype(np.float32) * (shade * 0.96), 0, 255).astype(np.uint8)
        col[:, 1] = np.clip(col[:, 1].astype(np.float32) * (shade * 0.99), 0, 255).astype(np.uint8)
        col[:, 2] = np.clip(col[:, 2].astype(np.float32) * np.minimum(1.0, shade * 1.05), 0, 255).astype(np.uint8)
        return (pos, uv, col)

    return _occ(sol, False), _occ(crd, True)


def tree_mesh(species, lvl, seed, shadow=False):
    """Cached (solid, cards) arrays for one tree; each is (pos float32 Nx3, uv float32 Nx2, col uint8 Nx4), triangle lists."""
    key = (species, lvl, seed, shadow)
    if key not in _MESH:
        if species == "bush":
            m = M() if shadow else shrub(seed, lvl)
        else:
            m = tree(species, lvl, seed, cards=not shadow)
        if m.t:
            pos = np.array([[t[0], t[1], t[2]] for t in m.t], np.float32).reshape(-1, 3)
            col = np.array([[*t[3 + k][:3], 255] for t in m.t for k in range(3)], np.uint8)
            sol = (pos, np.full((len(pos), 2), (0.5, 1.0 - 0.5 / ATLAS_ROWS), np.float32), col)
        else:
            sol = (np.zeros((0, 3), np.float32), np.zeros((0, 2), np.float32), np.zeros((0, 4), np.uint8))

        P, U, C = [], [], []
        for pts, tk, cols, is_vfold in m.card:
            if not is_vfold:
                if isinstance(tk, tuple) and len(tk) == 3 and isinstance(tk[1], bool):
                    base_key, flip_u, hang_top = tk
                    u0, v0, u1, v1 = _uv_rect(base_key)
                    ul, ur = (u1, u0) if flip_u else (u0, u1)
                    vb, vt = (v0, v1) if hang_top else (v1, v0)
                    uv = ((ul, vb), (ur, vb), (ur, vt), (ul, vt))
                else:
                    uv = _uv(tk)
                for a, b, d in ((0, 1, 2), (0, 2, 3)):
                    P += [pts[a], pts[b], pts[d]]
                    U += [uv[a], uv[b], uv[d]]
                    C += [(*cols[a][:3], 255), (*cols[b][:3], 255), (*cols[d][:3], 255)]
            else:
                base_key, flip_u, hang_top = tk
                u0, v0, u1, v1 = _uv_rect(base_key)
                us = (u1, 0.5 * (u0 + u1), u0) if flip_u else (u0, 0.5 * (u0 + u1), u1)
                vs = (v0, v1) if hang_top else (v1, v0)
                uvs = [(us[0], vs[0]), (us[1], vs[0]), (us[2], vs[0]), (us[0], vs[1]), (us[1], vs[1]), (us[2], vs[1])]
                for c_idx in range(2):
                    a, b, d, e = c_idx, c_idx + 1, c_idx + 3, c_idx + 4
                    for tri_i in ((a, b, e), (a, e, d)):
                        for vi in tri_i:
                            P.append(pts[vi])
                            U.append(uvs[vi])
                            C.append((*cols[vi][:3], 255))

        crd = (np.array(P, np.float32).reshape(-1, 3), np.array(U, np.float32).reshape(-1, 2), np.array(C, np.uint8).reshape(-1, 4))
        if lvl >= 3 and m.pads and not shadow:
            sol, crd = _apply_self_shadow(sol, crd, m.pads)

        ys = np.concatenate([a[0][:, 1] for a in (sol, crd) if len(a[0])] or [np.zeros(1)])
        h = max(2.0, float(ys.max()))
        give = min(1., max(.3, h / 8.))                      # a bush bends less far than a tree
        for arrs, flag in ((sol, 0), (crd, 128)):
            if len(arrs[0]):
                arrs[2][:, 3] = (flag + np.clip(arrs[0][:, 1] / h, 0, 1) ** 1.6 * 127 * give).astype(np.uint8)
        _MESH[key] = (sol, crd)
    return _MESH[key]


# Weighted Skopje urban & Vodno forest species pools (100% authentic to Skopje!)
URBAN = [
    ("plane", 6), ("linden", 6), ("chestnut", 3), ("locust", 4), ("ailanthus", 3),
    ("maple", 3), ("sycamore", 3), ("norwaymaple", 3), ("fieldmaple", 2),
    ("ash", 3), ("mannaash", 2), ("sophora", 2), ("catalpa", 2), ("paulownia", 2), ("hackberry", 2),
    ("mulberry", 2), ("judas", 2), ("birch", 2), ("cherry", 2), ("crabapple", 2),
    ("walnut", 1), ("oak", 1), ("willow", 2), ("poplar", 2), ("whitepoplar", 1),
    ("cypress", 2), ("blackpine", 2), ("spruce", 1), ("bluespruce", 1), ("cedar", 2), ("atlascedar", 1), ("oldpine", 1),
]
FOREST = [
    ("blackpine", 7), ("scotspine", 3), ("oldpine", 3), ("spruce", 4), ("fir", 2), ("cedar", 1),
    ("oak", 5), ("turkeyoak", 4), ("pubescentoak", 4), ("hornbeam", 3), ("beech", 3),
    ("mannaash", 2), ("locust", 2), ("birch", 1), ("fieldmaple", 1),
]


def pick(x, y, r, kind):
    """(species, variant, yaw, scale, tint) of the tree at (x, y) from a hash of its position: the same tree every run."""
    h = (int(x * 73856093) ^ int(y * 19349663) ^ (int(r * 1000) * 83492791)) & 0x7FFFFFFF
    rr = random.Random(h)
    if int(kind) == BUSH_KIND:
        patch = (math.floor(x / 12) * 73856093) ^ (math.floor(y / 12) * 19349663)
        variant = (patch ^ (patch >> 8)) % BUSH_VARIANTS
        if rr.random() < 0.20:
            variant = rr.randrange(BUSH_VARIANTS)
        return "bush", variant, rr.uniform(0, 6.2832), min(1.5, max(0.75, r / 0.85)), rr.uniform(0.92, 1.08)
    pool = FOREST if r >= 5.0 else URBAN
    sp = rr.choices([p[0] for p in pool], [p[1] for p in pool])[0]
    return sp, rr.randrange(VARIANTS), rr.uniform(0, 6.2832), rr.uniform(0.85, 1.15) * min(1.6, max(0.7, r / 2.8)), rr.uniform(0.92, 1.08)


_EXT = {}
_GRATES = {}
GRATE_STYLES = ("iron_grate", "stone_pit", "round_grate")


def _box_tris(m, x0, y0, z0, x1, y1, z1, col_top, col_side=None):
    """Axis-aligned bevelled/crisp box into M (top + 4 sides, open bottom)."""
    cs = col_top if col_side is None else col_side
    # Top face
    m.tri((x0, y1, z0), (x1, y1, z0), (x1, y1, z1), col_top)
    m.tri((x0, y1, z0), (x1, y1, z1), (x0, y1, z1), col_top)
    # 4 sides
    for a, b, c, d in (
        ((x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)),
        ((x1, y0, z0), (x0, y0, z0), (x0, y1, z0), (x1, y1, z0)),
        ((x1, y0, z1), (x1, y0, z0), (x1, y1, z0), (x1, y1, z1)),
        ((x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0)),
    ):
        m.tri(a, b, c, cs)
        m.tri(a, c, d, cs)


def _ring_tris(m, r0, r1, y0, y1, segs, col_top, col_side=None):
    """Annular ring (stone curb or cast-iron collar) with top and outer/inner walls."""
    cs = col_top if col_side is None else col_side
    for i in range(segs):
        a0, a1 = math.tau * i / segs, math.tau * (i + 1) / segs
        c0, s0, c1, s1 = math.cos(a0), math.sin(a0), math.cos(a1), math.sin(a1)
        i0, i1 = (c0 * r0, y1, s0 * r0), (c1 * r0, y1, s1 * r0)
        o0, o1 = (c0 * r1, y1, s0 * r1), (c1 * r1, y1, s1 * r1)
        m.tri(i0, o0, o1, col_top)
        m.tri(i0, o1, i1, col_top)
        # Outer wall
        ob0, ob1 = (c0 * r1, y0, s0 * r1), (c1 * r1, y0, s1 * r1)
        m.tri(ob0, ob1, o1, cs)
        m.tri(ob0, o1, o0, cs)
        # Inner wall
        ib0, ib1 = (c0 * r0, y0, s0 * r0), (c1 * r0, y0, s1 * r0)
        m.tri(ib1, ib0, i0, cs)
        m.tri(ib1, i0, i1, cs)


def grate_mesh(style="iron_grate"):
    """Cached (pos, uv, col) triangle array for a Skopje sidewalk/plaza tree grate, surround, or cast-iron grille.
    Origin at the finished pavement surface (y = 0); skirts extend down 6 cm to seat cleanly on slopes."""
    if style not in _GRATES:
        m = M()
        soil = (64, 52, 40)
        soil_dark = (48, 39, 30)
        iron_hi = (52, 56, 62)
        iron_lo = (36, 40, 46)
        stone_hi = (168, 164, 156)
        stone_lo = (128, 124, 118)

        if style == "iron_grate":
            # Skopje Center / Macedonia St cast-iron slotted boulevard grille in a granite curb frame
            # Recessed dark soil bed
            _box_tris(m, -0.72, -0.06, -0.72, 0.72, 0.008, 0.72, soil, soil_dark)
            # Outer bevelled granite frame (4 strips forming a 1.62 m square surround)
            for bx0, bz0, bx1, bz1 in (
                (-0.81, -0.81, 0.81, -0.70), (-0.81, 0.70, 0.81, 0.81),
                (-0.81, -0.70, -0.70, 0.70), (0.70, -0.70, 0.81, 0.70),
            ):
                _box_tris(m, bx0, -0.06, bz0, bx1, 0.036, bz1, stone_hi, stone_lo)
            # Outer cast-iron square rim
            for bx0, bz0, bx1, bz1 in (
                (-0.70, -0.70, 0.70, -0.64), (-0.70, 0.64, 0.70, 0.70),
                (-0.70, -0.64, -0.64, 0.64), (0.64, -0.64, 0.70, 0.64),
            ):
                _box_tris(m, bx0, 0.006, bz0, bx1, 0.026, bz1, iron_hi, iron_lo)
            # Inner trunk collar + concentric cast-iron ring
            _ring_tris(m, 0.36, 0.42, 0.006, 0.026, 12, iron_hi, iron_lo)
            _ring_tris(m, 0.52, 0.56, 0.006, 0.024, 12, iron_hi, iron_lo)
            # 8 radial iron ribs spanning from collar to outer frame
            for i in range(8):
                a = math.tau * i / 8.0
                ca, sa = math.cos(a), math.sin(a)
                reach = 0.66 / max(abs(ca), abs(sa), 0.72)
                px, pz = -sa * 0.022, ca * 0.022
                p0x, p0z = ca * 0.38, sa * 0.38
                p1x, p1z = ca * min(reach, 0.86), sa * min(reach, 0.86)
                y = 0.025
                m.tri((p0x - px, y, p0z - pz), (p1x - px, y, p1z - pz), (p1x + px, y, p1z + pz), iron_hi)
                m.tri((p0x - px, y, p0z - pz), (p1x + px, y, p1z + pz), (p0x + px, y, p0z + pz), iron_hi)
        elif style == "stone_pit":
            # Classic Skopje boulevard raised granite/concrete tree-pit curb surround with dark soil bed
            _box_tris(m, -0.68, -0.06, -0.68, 0.68, 0.022, 0.68, soil, soil_dark)
            # Raised 11 cm granite curb walls (1.56 m outer square)
            for bx0, bz0, bx1, bz1 in (
                (-0.78, -0.78, 0.78, -0.65), (-0.78, 0.65, 0.78, 0.78),
                (-0.78, -0.65, -0.65, 0.65), (0.65, -0.65, 0.78, 0.65),
            ):
                _box_tris(m, bx0, -0.06, bz0, bx1, 0.105, bz1, stone_hi, stone_lo)
                # Subtle bright bevel cap strip
                _box_tris(m, bx0 + 0.015, 0.105, bz0 + 0.015, bx1 - 0.015, 0.115, bz1 - 0.015, (182, 178, 170), stone_hi)
        else:  # "round_grate"
            # Plaza / Vardar Promenade circular granite surround + 12-spoke cast-iron sunburst grille
            _ring_tris(m, 0.02, 0.78, -0.06, 0.008, 16, soil, soil_dark)
            _ring_tris(m, 0.76, 0.90, -0.06, 0.048, 18, stone_hi, stone_lo)
            _ring_tris(m, 0.36, 0.42, 0.006, 0.028, 14, iron_hi, iron_lo)
            _ring_tris(m, 0.56, 0.60, 0.006, 0.026, 16, iron_hi, iron_lo)
            _ring_tris(m, 0.72, 0.76, 0.006, 0.028, 16, iron_hi, iron_lo)
            for i in range(12):
                a = math.tau * i / 12.0
                ca, sa = math.cos(a), math.sin(a)
                px, pz = -sa * 0.018, ca * 0.018
                p0x, p0z = ca * 0.38, sa * 0.38
                p1x, p1z = ca * 0.75, sa * 0.75
                y = 0.027
                m.tri((p0x - px, y, p0z - pz), (p1x - px, y, p1z - pz), (p1x + px, y, p1z + pz), iron_hi)
                m.tri((p0x - px, y, p0z - pz), (p1x + px, y, p1z + pz), (p0x + px, y, p0z + pz), iron_hi)

        pos = np.array([[t[0], t[1], t[2]] for t in m.t], np.float32).reshape(-1, 3)
        pos[:, 0] *= 1.18
        pos[:, 2] *= 1.18
        uv = np.full((len(pos), 2), (0.5, 1.0 - 0.5 / ATLAS_ROWS), np.float32)
        # Vertex alpha = 0 (zero wind sway, solid non-leaf)
        col = np.array([[*t[3 + k][:3], 0] for t in m.t for k in range(3)], np.uint8)
        _GRATES[style] = (pos, uv, col)
    return _GRATES[style]


def grate_style_at(x, z, is_plaza=False):
    """Consistent Skopje tree-grate style per ~40 m street block (plazas favour circular stone/iron grilles)."""
    if is_plaza:
        return "round_grate" if ((int(x // 36) ^ int(z // 36)) & 3) != 0 else "iron_grate"
    h = (math.floor(x / 40) * 73856093) ^ (math.floor(z / 40) * 19349663)
    return GRATE_STYLES[(h ^ (h >> 7)) % len(GRATE_STYLES)]


def extent(sp, v, lvl=4):
    """(height, crown radius) of a tree mesh in model space."""
    k = (sp, v, lvl)
    if k not in _EXT:
        sol, crd = tree_mesh(sp, lvl, v)
        pts = np.concatenate([a[0] for a in (sol, crd) if len(a[0])])
        _EXT[k] = (float(pts[:, 1].max()), float(np.abs(pts[:, [0, 2]]).max()))
    return _EXT[k]


def leaf_col(x, y, r, kind):
    """A leaf colour of the tree at (x, y) (for the leaves a crash shakes off it)."""
    sp = pick(x, y, r, kind)[0]
    pal = SPECIES[sp].get("pal") or GREENS
    c = random.choice(pal)
    return (int(c[0] * 0.45), int(c[1] * 0.62), int(c[2] * 0.34))


def place(trees, lvl, shadow=False):
    """Mesh of all `trees` ((x, y, r, kind) rows, y = ground height as 5th item) at detail `lvl`:
    (solid arrays, card arrays), concatenated in world coordinates."""
    S, C = [[], [], []], [[], [], []]
    for t in trees:
        x, z, r, kind = t[0], t[1], t[2], t[3]
        gy = t[4] if len(t) > 4 else 0.0
        sp, v, yaw, sc, tint = pick(x, z, r, kind)
        if len(t) > 5 and t[5]:
            sol, crd = tree_mesh(sp, max(lvl, 3), v)[0], None
        else:
            sol, crd = tree_mesh(sp, lvl, v, shadow)
        ca, sa = math.cos(yaw), math.sin(yaw)
        for arrs, out in ((sol, S), (crd, C)):
            if arrs is None or not len(arrs[0]):
                continue
            p = arrs[0] * sc
            q = np.empty_like(p)
            q[:, 0] = p[:, 0] * ca - p[:, 2] * sa + x
            q[:, 2] = p[:, 0] * sa + p[:, 2] * ca + z
            q[:, 1] = p[:, 1] + gy
            c = arrs[2].copy()
            if tint != 1.0:
                c[:, :3] = np.clip(c[:, :3] * tint, 0, 255).astype(np.uint8)
            out[0].append(q)
            out[1].append(arrs[1])
            out[2].append(c)
        if lvl >= 3 and len(t) > 6 and t[6] is not None and not shadow:
            g_style, g_y = t[6]
            g_pos, g_uv, g_col = grate_mesh(g_style)
            g_sc = min(1.35, max(0.85, sc * 0.92))
            gp = g_pos * g_sc
            gp[:, 0] += x
            gp[:, 1] += g_y
            gp[:, 2] += z
            S[0].append(gp)
            S[1].append(g_uv)
            S[2].append(g_col)

    def cat(o):
        return (np.concatenate(o[0]).astype(np.float32), np.concatenate(o[1]).astype(np.float32), np.concatenate(o[2]).astype(np.uint8)) if o[0] else None

    return cat(S), cat(C)


def _disk_cache_path(levels):
    """Invalidate cached meshes and atlas when code, levels or branch textures change."""
    import hashlib, os
    digest = hashlib.sha1(Path(__file__).read_bytes() + repr(levels).encode())
    for path in sorted(BRANCH_DIR.glob("*.png")):
        stat = path.stat()
        digest.update(f"{path.name}:{stat.st_size}:{stat.st_mtime_ns}".encode())
    h = digest.hexdigest()[:12]
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "cache", f"treegen-{h}.pkl")


def warm(levels=(1, 2, 3, 4)):
    """Pre-build every species / variant mesh and PBR atlas on the loading screen (cached on disk)."""
    import os, pickle
    path = None
    try:
        path = _disk_cache_path(levels)
        with open(path, "rb") as f:
            data = pickle.load(f)
        if len(data) == 3:
            mesh, img, pbr = data
            _MESH.update(mesh)
            _ATLAS["img"] = img
            _ATLAS["pbr"] = pbr
            return
    except Exception:  # noqa: BLE001
        pass
    atlas()
    for sp in SPECIES:
        for v in range(BUSH_VARIANTS if sp == "bush" else VARIANTS):
            tree_mesh(sp, 1, v, shadow=True)
            for lv in levels:
                tree_mesh(sp, lv, v)
    if path:
        try:
            tmp = f"{path}.{os.getpid()}.tmp"
            with open(tmp, "wb") as f:
                pickle.dump(({k: _MESH[k] for k in _MESH}, _ATLAS["img"], _ATLAS["pbr"]), f, 5)
            os.replace(tmp, path)
        except Exception:  # noqa: BLE001
            pass
