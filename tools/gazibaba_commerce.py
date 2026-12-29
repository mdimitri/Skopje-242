"""Gazi Baba office block and disused media workshops, built from the city cache.

Premium Center lobby/gallery, Alukoenigstahl facade case study, Dron2026,
Brif's 2015 A1 exterior and 2017 Tocka interior coverage. Workshop identity
is inferred from OSM. Public routes, fixtures and tenant layouts reconstructed.
"""

import json, math, pickle, sys
from pathlib import Path
import numpy as np
import shapely as sh
from cair_george import clear_paving, paving_asset

sys.path[:0] = ["src", "tools"]
import geo, world, ultrabld
from centar_facade import Building, Wall
from centar_carsija import Frame
from centar_mosques import rect
from centar_gtc_inside import Front
from square_kit import write_ultra_asset

SAND = (214, 203, 185)
GLASS = (47, 81, 87)
DARK = (39, 46, 49)
ZINC = (131, 138, 141)
STONE = (153, 149, 141)
OAK = (136, 88, 57)
MILK = (229, 226, 217)
WARM = (255, 241, 192)
RUST = (152, 79, 55)
BLUE = (91, 136, 157)


class Model(Building):
    def __init__(self, q, f, y):
        super().__init__(q)
        self.f = f
        self.front = Front(self, *f.o, f.s, f.t, y)
        self.cube = self.front.box

    def pane(self, pts=None, col=None, out=None, **kw):
        if pts is None:
            return super().pane()
        self.face(pts, col, out, **kw)

    def bar(self, a, b, y, h, r=0.1):
        for x, z in np.linspace(a, b, 1 + math.ceil(math.dist(a, b) / 0.23)):
            self.solid(*self.f(x, z), r, self.front.y + y, self.front.y + h)

    def downlight(self, x, z, h):
        self.cube(x - 0.7, x + 0.7, h - 0.08, h - 0.02, z - 0.14, z + 0.14, DARK)
        self.cube(x - 0.64, x + 0.64, h - 0.09, h - 0.08, z - 0.1, z + 0.1, WARM, light=1)
        self.shine(*self.front.at(x, h - 0.16, z))


def facade(m, room, business, H):
    f = m.f
    S, T = f.S, f.T
    sides = [(0, 0), (S, 0), (S, T), (0, T)]
    y = m.front.y
    for j, (a, b) in enumerate(zip(sides, sides[1:] + sides[:1])):
        w = f.wall(m, a, b, (S / 2, T / 2))
        u = w.L / 2
        door = bool(j % 2) if business else j == 0
        reverse = Wall(room, w.at(0, 0, -0.38)[::2], w.at(w.L, 0, -0.38)[::2], f(S / 2, T / 2))
        step = w.L / (15 if j % 2 else 5) if business else w.L / (13 if j % 2 else 9)
        N = round(w.L / step)
        # Recessed curtain-wall grid. The lower level has wider storefronts.
        holes = []
        if door:
            holes.append((u, 0, 3.8, 3.65, False))
        n = 4 if business and j % 2 else N // 2
        span = (u - (2.4 if door else 0.14)) / n
        for sign in (-1, 1):
            for i in range(n):
                c = u + sign * (u - (i + 0.5) * span)
                holes.append(
                    (
                        c,
                        0.16 if business else 1.15,
                        span - (0.69 if business else 0.94),
                        H - (0.48 if business else 2.05),
                        False,
                    )
                )
        for face, level, depth in [(w, y, 0.26), (reverse, room.front.y, 0.12)]:
            apertures = [(x, level + v, d, h, False) for x, v, d, h, _ in holes]
            face.wall(
                level - (1.85 if face is w else 0.05),
                level + H,
                apertures,
                SAND if business else STONE,
                depth=depth,
            )
            for x, v, d, h, _ in apertures:
                if door and x == u:
                    for side in (-1, 1):
                        edge = x + side * 1.86
                        face.bar(edge - 0.06, edge + 0.06, v, v + h, -depth, 0.02, DARK)
                    face.bar(x - 1.92, x + 1.92, v + h - 0.08, v + h, -depth, 0.02, DARK)
                else:
                    face.window(
                        (x, v, d, h, False),
                        depth,
                        cols=4 if d > 5 else 3,
                        rows=(0.72,),
                        frame=DARK,
                        glass=GLASS if business else (55, 63, 65),
                        lit=business and face is w,
                    )
        if door:
            w.bar(u - 3.1, u + 3.1, y + 3.72, y + 3.89, 0, 1.88, DARK)
            w.bar(u - 3.06, u + 3.06, y + 3.77, y + 3.86, 1.88, 1.91, ZINC)
        if business:
            for k in range(6):
                lo = y + H + k * 3.83
                for i in range(N):
                    c = (i + 0.5) * step
                    if door and i == N // 2:
                        w.quad(i * step, (i + 1) * step, lo, lo + 3.83, -0.06, GLASS, mat=2, light=m.pane())
                        for t in range(4):
                            pos = i * step + t * step / 4
                            w.bar(pos, pos + 0.065, lo, lo + 3.83, -0.06, 0.06, DARK)
                        for t in (0, 1.92):
                            w.bar(i * step, (i + 1) * step, lo + t, lo + t + 0.07, 0, 0.07, DARK)
                        continue
                    w.wall(
                        lo,
                        lo + 3.83,
                        [(c, lo + 0.39, step - 0.75, 3.1, False)],
                        SAND,
                        u0=i * step,
                        u1=(i + 1) * step,
                        depth=0.34,
                    )
                    w.window(
                        (c, lo + 0.39, step - 0.75, 3.1, False), 0.34, cols=3, rows=(), frame=DARK, glass=GLASS
                    )
                    for dy in (1.34, 2.4):
                        w.bar(c - 0.68, c + 0.68, lo + dy, lo + dy + 0.072, -0.34, -0.24, DARK)
                    w.quad(i * step, i * step + 0.021, lo, lo + 3.83, 0.012, STONE)
                    w.quad(i * step, (i + 1) * step, lo + 0.14, lo + 0.16, 0.012, STONE)
            top = y + H + 6 * 3.83
            w.bar(-0.1, w.L + 0.1, top, top + 0.41, -0.03, 0.1, SAND)
            w.bar(-0.13, w.L + 0.13, top + 0.41, top + 0.5, -0.05, 0.13, ZINC)
        else:
            lo = y + H
            for i in range(N):
                c = (i + 0.5) * step
                centre = j == 0 and 3 <= i <= 5
                opening = c, lo + 0.58, step - 0.58, 2.94 if centre else 2.24, False
                w.wall(
                    lo,
                    lo + 4.18,
                    [opening],
                    (93, 101, 104) if centre else RUST,
                    u0=i * step,
                    u1=(i + 1) * step,
                    depth=0.26,
                )
                w.window(
                    opening,
                    0.26,
                    cols=5,
                    rows=(0.75,),
                    frame=ZINC if i % 3 else DARK,
                    glass=(55, 69, 76),
                    lit=False,
                )
                w.bar(i * step, i * step + 0.24, lo, lo + 4.18, -0.03, 0.04, STONE)
                if i % 3 == 0:
                    for sx in (-1, 1):
                        edge = c + sx * 1.37
                        w.bar(edge - 0.04, edge + 0.04, lo - 0.55, lo + 0.16, 0, 0.56, DARK)
                    w.bar(c - 1.47, c + 1.47, lo - 0.18, lo + 0.12, 0.04, 0.62, (192, 189, 174))
                    for t in range(4):
                        w.quad(c - 1.36, c + 1.36, lo - 0.16 + t * 0.06, lo - 0.13 + t * 0.06, 0.63, DARK)
            w.bar(-0.1, w.L + 0.1, lo + 3.93, lo + 4.21, -0.05, 0.13, ZINC)
            w.bar(-0.1, w.L + 0.1, lo - 0.14, lo + 0.14, -0.05, 0.12, (195, 189, 171))
            for x in np.arange(2, w.L, 15):
                m.pipe(w.at(x, y - 0.88, 0.1), w.at(x, lo + 4, 0.1), 0.093, 0.093, ZINC, n=8)


def roof(m, business, h):
    S, T = m.f.S, m.f.T
    b = m.cube
    if business:
        b(0, S, h - 0.19, h, 0, T, (161, 163, 158))
        b(5, S - 5, h, h + 3.38, T / 2 - 5, T / 2 + 5, SAND)
        b(4.88, S - 4.88, h + 3.38, h + 3.53, T / 2 - 5.12, T / 2 + 5.12, ZINC)
        for i in range(13):
            b(6, 11, h + 0.49 + i * 0.16, h + 0.6 + i * 0.16, T / 2 - 5.08, T / 2 - 5.01, DARK)
        for z in [8, 13, 51, 56]:
            for x in [6, 12]:
                b(x, x + 4, h, h + 1.23, z, z + 3, MILK)
                for k in (1, 3):
                    m.pipe(
                        m.front.at(x + k, h + 1.23, z + 1.5),
                        m.front.at(x + k, h + 1.36, z + 1.5),
                        0.82,
                        0.82,
                        DARK,
                        n=12,
                    )
    else:
        # Weathered open frame over the two stripped rear workshops.
        b(0, S, h - 4, h - 3.78, 0, T, (95, 91, 82))
        for a, c, d, e, col in [
            (0, 15, 0, 17, BLUE),
            (15, 29, 0, T, MILK),
            (29, S, 0, 17, BLUE),
            (0, 15, 17, 48, MILK),
            (0, 15, T - 3, T, BLUE),
            (29, S, T - 3, T, BLUE),
        ]:
            b(a, c, h - 0.24, h, d, e, col)
            for x in np.arange(a + 0.13, c, 0.68):
                b(x, x + 0.05, h, h + 0.055, d, e, ZINC)
        for x0, x1, z in [(0, 15, 48), (29, S, 17)]:
            for t in np.arange(z, T - 3, 6):
                b(x0, x1, h - 0.47, h - 0.19, t, t + 0.37, STONE)
                for x in (x0, x1 - 0.43):
                    b(x, x + 0.43, h - 3.78, h - 0.47, t, t + 0.4, STONE)
            for x in (x0, x1 - 0.12):
                b(x, x + 0.12, h - 3.78, h - 0.24, z, T - 3, STONE)
            for k in range(35):
                x = x0 + 1 + (k * 1.38) % (x1 - x0 - 3)
                t = z + 1 + (k * 3.23) % (T - z - 6)
                b(x, x + 1, h - 3.78, h - 3.72 + k * 0.008, t, t + 0.38, [STONE, RUST, DARK][k % 3])


def lobby(r):
    b = r.cube
    # Four closed lift portals on the timber core and a row of access gates.
    b(6, 18, 0, 4.7, 21, 24, OAK)
    for z in (21, 24):
        r.bar((6, z), (18, z), 0, 4.7)
    for x in (6, 18):
        r.bar((x, 21), (x, 24), 0, 4.7)
    for x in np.arange(6.1, 18, 0.25):
        b(x, x + 0.032, 0.1, 4.6, 24, 24.023, (94, 61, 38))
    for x in (7.5, 10.5, 13.5, 16.5):
        b(x - 1, x + 1, 0, 2.77, 24.03, 24.1, DARK)
        for off in (-0.9, 0.012):
            b(x + off, x + off + 0.89, 0, 2.61, 24.1, 24.16, ZINC, mat=1)
        b(x - 0.25, x + 0.25, 2.89, 3.04, 24.05, 24.13, WARM, light=1)
    for x in (8, 10, 12, 14, 16):
        b(x - 0.13, x + 0.13, 0, 1.05, 26.49, 27.87, ZINC, mat=1)
        b(x - 0.14, x + 0.14, 1.05, 1.12, 26.45, 27.91, DARK)
        b(x - 0.08, x + 0.08, 1.12, 1.14, 27.37, 27.63, (100, 227, 151), light=1)
        r.bar((x, 26.54), (x, 27.82), 0, 1.13, 0.14)
    # Faceted oak reception and suspended linear luminaires in the centre of the lobby.
    for k in range(4):
        ring = [(9, 31), (15, 31), (15, 31.72), (9, 31.72)]
        lo = [(9.6, 31.12), (14.4, 31.12), (14.4, 31.63), (9.6, 31.63)]

        def pt(p, y):
            return r.front.at(p[0], y, p[1])

        j = (k + 1) % 4
        low = pt(lo[k], 0)
        high = pt(ring[j], 1.12)
        n = np.subtract(np.mean([low, high], 0), r.front.at(12, 0.56, 31.36))
        r.face([low, pt(lo[j], 0), high], OAK, n)
        r.face([low, high, pt(ring[k], 1.12)], (158, 112, 81), n)
    b(9, 15, 1.12, 1.18, 31, 31.72, SAND)
    r.bar((9.38, 31.36), (14.62, 31.36), 0, 1.18, 0.38)
    for x in (9.5, 14.5):
        b(x, x + 0.02, 3.55, 4.7, 31.33, 31.35, ZINC)
    b(9.2, 14.8, 3.42, 3.55, 31.22, 31.48, MILK)
    b(9.24, 14.76, 3.395, 3.42, 31.26, 31.44, WARM, light=1)
    r.shine(*r.front.at(12, 3.36, 31.35))
    z = 49
    b(9, 15, 0, 1.04, z, z + 0.72, OAK)
    b(8.92, 15.08, 1.04, 1.12, z - 0.04, z + 0.76, SAND)
    r.bar((9.3, z + 0.36), (14.7, z + 0.36), 0, 1.12, 0.39)
    for x in np.arange(9, 15, 0.16):
        b(x, x + 0.07, 0.04, 0.99, z - 0.025, z + 0.75, (167, 115, 74))
    for x in (9.6, 13.5):
        b(x, x + 0.1, 1.12, 1.42, z + 0.3, z + 0.4, ZINC)
        b(x - 0.25, x + 0.35, 1.29, 1.67, z + 0.29, z + 0.42, DARK)
    b(8, 16, 0, 3.2, 51.25, 52, OAK)
    r.bar((8.3, 51.64), (15.7, 51.64), 0, 3.2, 0.39)
    for y in [1.01, 1.74, 2.46]:
        b(8, 16, y, y + 0.06, 50.96, 51.25, DARK)
        for i in range(19):
            x = 8.42 + i * 0.38
            r.pipe(
                r.front.at(x, y + 0.06, 51.12),
                r.front.at(x, y + 0.28, 51.12),
                0.085,
                0.06,
                [OAK, SAND, GLASS][i % 3],
                n=7,
            )
    for z in [54, 59, 64]:
        for x in (5, 11, 17):
            b(x - 0.7, x + 0.7, 0.72, 0.81, z - 0.52, z + 0.52, OAK)
            b(x - 0.19, x + 0.19, 0, 0.72, z - 0.19, z + 0.19, DARK)
            r.bar((x - 0.3, z), (x + 0.3, z), 0, 0.81, 0.52)
            for sign in (-1, 1):
                t = z + sign * 1.23
                b(x - 0.33, x + 0.33, 0, 0.45, t - 0.33, t + 0.33, DARK)
                b(x - 0.33, x + 0.33, 0.45, 0.9, t + sign * 0.3 - 0.04, t + sign * 0.3 + 0.04, OAK)
                r.solid(*r.f(x, t), 0.37, r.front.y, r.front.y + 0.9)
    x, z = r.f(12, 50.42)
    at = r.f(12, 48.08)
    return [
        dict(
            name="Кафе бар",
            kind="cafe",
            at=at,
            seats=[],
            x=x,
            z=z,
            h=math.atan2(at[1] - z, at[0] - x),
            y=r.front.y,
            seller=63,
        )
    ]


def studio(r):
    b = r.cube
    for z in (15, 35, 55):
        for x in (8, 16, 31, 39):
            b(x - 0.33, x + 0.33, 0, 4.32, z - 0.33, z + 0.33, STONE)
            r.solid(*r.f(x, z), 0.4, r.front.y, r.front.y + 4.32)
        b(0.38, 46.56, 3.78, 4.31, z - 0.38, z + 0.38, (161, 156, 147))
    for z in [12, 25, 48]:
        for a, e in [(1, 14), (33, 46)]:
            b(a, e, 0, 1.11, z, z + 0.21, STONE)
            b(a, e, 1.11, 3.32, z + 0.05, z + 0.16, (74, 84, 86))
            b(a, e, 3.32, 4.3, z, z + 0.21, (192, 187, 172))
            for x in np.arange(a, e, 0.81):
                b(x, x + 0.06, 1.11, 3.32, z - 0.019, z + 0.25, ZINC)
            r.bar((a, z + 0.1), (e, z + 0.1), 0, 4.3)
    for x in (5, 41):
        for z in (5, 21, 39, 58):
            b(x, x + 2.35, 0.76, 0.84, z, z + 1, OAK)
            for u in (x + 0.12, x + 2):
                b(u, u + 0.14, 0, 0.76, z, z + 1, DARK)
            r.bar((x + 0.41, z + 0.5), (x + 1.94, z + 0.5), 0, 0.85, 0.52)
            for k in range(6):
                b(
                    x + 0.1 + k * 0.17,
                    x + 0.55 + k * 0.17,
                    0.84,
                    0.86 + k * 0.008,
                    z + 0.14,
                    z + 0.61,
                    [SAND, MILK][k % 2],
                )
    # Plaster chips and piles of abandoned papers along the side offices.
    rng = np.random.default_rng(37995832)
    for z in (12, 25, 48):
        for x in (6, 38):
            for _ in range(55):
                u = x + rng.uniform(-4, 4)
                t = z + rng.uniform(-1.5, 1.5)
                w = rng.uniform(0.06, 0.32)
                h = rng.uniform(0.015, 0.062)
                b(u, u + w, 0, h, t, t + w * 0.68, [STONE, RUST, MILK, DARK, SAND][int(rng.integers(5))], skip="b")
    b(13, 34, 0, 0.16, 60, 67, DARK)
    for k in range(60):
        b(13 + k * 0.35, 13.32 + k * 0.35, 0.16, 3.96, 66.4, 66.8, (57 + 6 * (k % 2), 56, 59))
    r.bar((13, 66.58), (34, 66.58), 0, 4, 0.21)
    return []


def entrances(r, business):
    f = r.f
    S, T = f.S, f.T
    gates = []
    for edge, sign in [(0, -1), (S, 1)] if business else [(0, -1)]:
        mid = T / 2 if business else S / 2

        def p(u, v):
            return (edge + sign * v, mid + u) if business else (mid + u, edge + sign * v)

        g = Front(r, *f(*p(0, 0)), f.t if business else f.s, sign * (f.s if business else f.t), r.front.y)
        gates.append([f(*p(u, v)) for u, v in [(-1.78, -1.7), (-1.78, 1.7), (1.78, 1.7), (1.78, -1.7)]])
        half = mid - 0.22 if business else 9
        g.box(-half, half, -1.82, 0, 0, 2.4, STONE)
        for u in np.arange(-half + 0.8, half, 1.2):
            g.box(u, u + 0.023, 0, 0.006, 0.02, 2.39, ZINC)
        stairs = [-19, 0, 19] if business and sign == 1 else [0]
        for c in stairs:
            # The eastern lot falls by over a metre along the terrace.
            count = {-19: 2, 0: 5, 19: 10}[c]
            run = count * 0.62
            drop = count * 0.145
            for i in range(count):
                d = 2.4 + i * 0.62
                h = -0.145 * (i + 1)
                g.box(c - 2.5, c + 2.5, -1.84, h, d, d + 0.62, SAND if business else STONE)
                g.box(c - 2.5, c + 2.5, h, h + 0.009, d + 0.54, d + 0.6, DARK)
            for u in (c - 2.46, c + 2.46):
                for v in np.linspace(2.4, 2.4 + run, math.ceil(run / 1.25) + 1):
                    h = 0.99 - drop * (v - 2.4) / run
                    r.pipe(g.at(u, h - 1.22, v), g.at(u, h, v), 0.048, 0.048, ZINC, n=8)
                for h in (0.56, 0.99):
                    r.pipe(g.at(u, h, 2.4), g.at(u, h - drop, 2.4 + run), 0.05, 0.05, ZINC, n=8)
                r.bar(p(u, 2.4), p(u, 2.4 + run), -drop - 0.1, 1)
        for a, b in zip([-half] + [c + 2.5 for c in stairs], [c - 2.5 for c in stairs] + [half]):
            for x in np.linspace(a, b, 1 + math.ceil((b - a) / 1.62)):
                r.pipe(g.at(x, 0, 2.34), g.at(x, 1.04, 2.34), 0.043, 0.043, ZINC, n=7)
            for h in (0.35, 0.7, 1.04):
                r.pipe(g.at(a, h, 2.34), g.at(b, h, 2.34), 0.045, 0.045, DARK, n=8)
            r.bar(p(a, 2.34), p(b, 2.34), -1, 1.05)
        for c in (-6, 6):
            g.box(c - 1.1, c + 1.1, 0, 0.57, 0.53, 1.24, STONE)
            g.box(c - 1.15, c + 1.15, 0.57, 0.63, 0.48, 1.29, SAND)
            g.box(c - 1, c + 1, 0.63, 0.96, 0.58, 1.19, (84, 105, 66))
            r.bar(p(c - 0.78, 0.87), p(c + 0.78, 0.87), 0, 0.97, 0.4)
        for u in (-1.24, 1.24):
            r.downlight(*p(u, 0.95), 3.72)
    return gates


def approaches(W, r, business, kind, address, out):
    # Connect each stair to the existing walk, excluding street surfaces and trees.
    f = r.f
    S, T = f.S, f.T

    def patch(x0, x1, z0, z1):
        return sh.Polygon(rect(f, x0, x1, z0, z1))

    if business:
        area = patch(-8.1, -2.36, T / 2 - 3.1, T / 2 + 3.1)
        area |= patch(S + 2.36, S + 14.1, 3, T - 3)
        tone = (203, 198, 186)
    else:
        area = patch(1, S - 1, -11.8, -2.36) | patch(S / 2 - 4, S / 2 + 4, -18, -11.6)
        tone = (147, 145, 137)
        # Iron fence with spear finials along the edge of the old media yard.
        for start, end in ((1, S / 2 - 4.2), (S / 2 + 4.2, S - 1)):
            for a, b in zip(
                np.arange(start, end - 0.001, 2), np.minimum(np.arange(start, end - 0.001, 2) + 2, end)
            ):
                A, B = f(a, -12), f(b, -12)
                lo, hi = W.th(*A), W.th(*B)
                for height in (0.21, 1.05, 1.25):
                    r.pipe((A[0], lo + height, A[1]), (B[0], hi + height, B[1]), 0.033, 0.033, DARK, n=6)
                for k, x in enumerate(np.linspace(a, b, 1 + math.ceil((b - a) / 0.23))):
                    u, v = f(x, -12)
                    h = W.th(u, v)
                    size = 0.052 if k == 0 else 0.022
                    r.pipe((u, h - 0.05, v), (u, h + 1.32, v), size, size, DARK, n=5)
                    r.pipe((u, h + 1.32, v), (u, h + 1.45, v), 0.048, 0.005, DARK, n=5)
                    r.solid(u, v, 0.047, h, h + 1.45)
    area = clear_paving(W, area)
    label = dict(address=address, district="Гази Баба", status="Gazi Baba")
    paving_asset(area, out, f"osm_square_gazi_{kind}_walk", (r.cx, r.cz), label, tone)


def generate(out_root=Path("assets/buildings")):
    W = world.World.__new__(world.World)
    for k in ("meta", "terrain", "props", "buildings", "surf", "roads", "chunks"):
        with open("data/cache/world/" + k + ".pkl", "rb") as fp:
            vars(W).update(pickle.load(fp))
    W._load_terrain()
    data = json.loads(Path("data/osm/buildings.json").read_text(encoding="utf8"))
    for osm, suffix, kind, address in [
        (929607481, "GaziBusiness", "business", "Деловен центар"),
        (37995832, "GaziOffice", "office", "Студио"),
    ]:
        business = kind == "business"
        elem = next(e for e in data["elements"] if e["id"] == osm)
        raw = [geo.project(p["lat"], p["lon"]) for p in elem["geometry"][:-1]]
        ((_, _, idx, dx, dz, _),) = ultrabld._matches(W, [(osm, dict(ring=raw))])
        assert dx == dz == 0
        q = list(W.buildings[idx]["ring"])
        if not business:
            q = q[-1:] + q[:-1]
        f = Frame(*q[:3])
        S, T = f.S, f.T
        base = float(W.th_v(*np.array(q).T).mean())
        level, H = (-9.54, 4.7) if business else (-16.82, 4.3)
        m, r = Model(q, f, level - base), Model(q, f, level)
        facade(m, r, business, H)
        roof(m, business, level - base + H + (6 * 3.83 if business else 4.18))
        r.cube(0, S, -0.42, 0, 0, T, SAND if business else STONE)
        r.cube(0.35, S - 0.35, H, H + 0.07, 0.35, T - 0.35, MILK)
        for x in np.arange(1, S, 1.8):
            r.cube(x, x + 0.016, 0, 0.004, 0.4, T - 0.4, STONE if business else ZINC)
        for z in np.arange(1, T, 1.8):
            r.cube(0.4, S - 0.4, 0, 0.004, z, z + 0.016, STONE if business else ZINC)
        for x in np.linspace(4, S - 4, 3 if business else 5):
            for z in range(5, 68, 8 if business else 12):
                r.downlight(x, z, H)
        gates = entrances(r, business)
        approaches(W, r, business, kind, address, out_root)
        shops = lobby(r) if business else studio(r)
        routes = [(4, 20, 33.6, 44), (4, 20, 7, 18)] if business else [(19, 28, 5, 57)]
        hall = dict(
            rooms=[[rect(f, 0, S, 0, T)]],
            floors=[level],
            ceilings=[level + H],
            lanes=[[[x, z, level] for x, z in rect(f, *route)] for route in routes],
            shops=shops,
            voids=[],
            lighting=[*f.o, *f.s, [[0.4, 0.4, S - 0.4, T - 0.4]]],
        )
        for name, obj, free, extra in [
            (
                f"osm_{osm}_{suffix}",
                m,
                False,
                dict(noStairs=True, noSkirt=True, solids=m.solids, walls=rect(f, 0, S, 0, T), gates=gates),
            ),
            (f"osm_square_gazi_{kind}_inside", r, True, dict(inside=True, solids=r.solids, hall=hall)),
        ]:
            write_ultra_asset(
                obj,
                name,
                m.cx,
                m.cz,
                q,
                address=address,
                district="Гази Баба",
                status="Gazi Baba",
                out_root=out_root,
                freestanding=free,
                extra=extra,
                lamps=obj.lamps,
                elevation_mode="absolute" if free else "terrain_mean",
                night_attr="_FIXTURE_ID" if free else "_WINDOW_ID",
            )


if __name__ == "__main__":
    generate()
