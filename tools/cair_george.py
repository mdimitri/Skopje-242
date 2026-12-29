"""St George's Church in Čair. Generate from the city cache at the game root.

Volan's 2009 exterior series, Dron2026, the 2022 and 2023 Premin Portal
liturgy galleries. The nave dimensions and ornament are reconstructions.
"""

import json
import math
import pickle
import sys
from pathlib import Path
import numpy as np
import shapely as sh

sys.path[:0] = ["src", "tools"]
import geo, world, ultrabld, paving
from centar_facade import Building, Wall
from centar_carsija import Frame
from centar_river import Part
from centar_ground import polygons, triangles
from square_kit import MeshBuilder, write_ultra_asset

OSM = 175671949
LABEL = dict(address="Св. Ѓорѓи", district="Чаир", status="Cair")
WHITE = (229, 226, 213)
ASH = (160, 158, 150)
ZINC = (113, 116, 112)
TILE = (167, 86, 56)
GOLD = (207, 158, 71)
BRASS = (161, 107, 48)
HAIR = (57, 38, 27)
WINE = (115, 32, 31)
WALNUT = (77, 49, 34)
BLUE = (39, 63, 79)
WARM = (255, 247, 218)


def column(m, x, z, profile, color, n=12, **kw):
    for (a, r), (b, s) in zip(profile, profile[1:]):
        m.pipe((x, a, z), (x, b, z), r, s, color, n=n, **kw)


def cross(m, x, y, z, axis, h):
    r = 0.055 * h
    m.pipe((x, y, z), (x, y + h, z), r, r, GOLD, n=8, mat=1)
    a, b = axis * 0.34 * h
    m.pipe((x - a, y + 0.66 * h, z - b), (x + a, y + 0.66 * h, z + b), r, r, GOLD, n=8, mat=1)


def lancet(w, h):
    w.window(h, 0.25, cols=2, rows=(0.66,), frame=WHITE, glass=(59, 72, 76))
    w.archivolt(h, WHITE, 0.14, 0.12)
    w.bar(h[0] - h[2] / 2 - 0.14, h[0] + h[2] / 2 + 0.14, h[1] - 0.12, h[1], 0, 0.23, ZINC)


def lantern(m, f, x, y):
    # Octagonal drum with deep arched louvres and a shallow folded metal cap.
    z = f.T / 2
    cx, cz = f(x, z)
    ring = [f(x + 2.42 * math.cos(a), z + 2.42 * math.sin(a)) for a in np.arange(8) * math.pi / 4 + math.pi / 8]
    for a, b in zip(ring, ring[1:] + ring[:1]):
        w = Wall(m, a, b, np.add(a, b) - [cx, cz])
        h = w.L / 2, y + 2.01, 0.92, 2.52, True
        w.wall(y - 1.6, y + 5.23, [h], WHITE, depth=0.34)
        w.window(h, 0.34, cols=1, rows=(), glass=(35, 35, 34), frame=ASH, lit=False)
        for k in range(10):
            w.quad(h[0] - 0.43, h[0] + 0.43, h[1] + k * 0.19, h[1] + k * 0.19 + 0.065, -0.19, (66, 59, 48))
        w.bar(-0.1, w.L + 0.1, y + 1.79, y + 1.92, 0, 0.12, ASH)
        w.bar(-0.11, w.L + 0.11, y + 5.04, y + 5.26, 0, 0.22, (67, 62, 54))
        m.face(
            [w.at(-0.11, y + 5.26, 0.22), w.at(w.L + 0.11, y + 5.26, 0.22), (cx, y + 6.61, cz)],
            ZINC,
            (0, 1, 0),
            mat=1,
        )
        m.pipe(w.at(-0.11, y + 5.27, 0.22), (cx, y + 6.61, cz), 0.048, 0.033, ASH, n=6)
    cross(m, cx, y + 6.58, cz, f.t, 1.22)


def gable(m, f, a, b, c, radius, eave, rise):
    for side in (-1, 1):

        def at(x, t, dy=0):
            u, v = f(x, c + side * radius * t)
            return u, eave + rise * (1 - t) + dy, v

        m.face([at(a, 0), at(b, 0), at(b, 1), at(a, 1)], TILE, (0, 1, 0))
        m.face([at(a, 0, -0.12), at(b, 0, -0.12), at(b, 1, -0.12), at(a, 1, -0.12)], WHITE, (0, -1, 0))
        for x in [a, b]:
            m.pipe(at(x, 0), at(x, 1), 0.115, 0.115, WHITE, n=7)
        for x in np.arange(a + 0.15, b, 0.265):
            m.pipe(at(x, 0, 0.016), at(x, 1, 0.016), 0.046, 0.048, (185, 101, 70), n=5, cap0=False, cap1=False)
        m.pipe(at(a, 1), at(b, 1), 0.117, 0.117, ZINC, n=8)
    m.pipe(at(a, 0), at(b, 0), 0.125, 0.125, TILE, n=8)


def figure(w, c, v, d, scale, k):
    # Original low relief, with an engraved gold nimbus and two-colour mantle.
    def glyph(pts, h, color):
        w.prism([(c + a * scale, v + b * scale) for a, b in pts], d + h - 0.032, d + h, color)

    def oval(y, rx, ry, h, color):
        glyph([(rx * math.cos(t), y + ry * math.sin(t)) for t in np.arange(14) * math.tau / 14], h, color)

    tint = [WINE, BLUE, (68, 93, 76), (120, 72, 41)][k % 4]
    oval(1.37, 0.335, 0.34, 0.036, GOLD)
    oval(1.37, 0.295, 0.3, 0.071, (231, 190, 103))
    glyph([(-0.46, 0), (0.46, 0), (0.39, 0.89), (0.12, 1.13), (-0.13, 1.13), (-0.37, 0.91)], 0.097, tint)
    glyph([(-0.43, 0.04), (0.13, 0.04), (0.37, 0.84), (0.16, 1.07)], 0.132, (174, 112, 55))
    oval(1.31, 0.207, 0.28, 0.119, HAIR)
    oval(1.33, 0.154, 0.193, 0.158, (201, 150, 106))
    for sign in (-1, 1):
        x = sign * 0.064
        glyph([(x - 0.03, 1.36), (x + 0.03, 1.36), (x + 0.02, 1.385), (x - 0.025, 1.385)], 0.19, HAIR)
    glyph([(-0.12, 0.54), (0.16, 0.54), (0.16, 0.87), (-0.12, 0.87)], 0.174, BRASS)
    glyph([(-0.085, 0.57), (0.13, 0.57), (0.13, 0.835), (-0.085, 0.835)], 0.205, WHITE)


def shell(m, inside, f, level, y):
    S, T = f.S, f.T
    c = T / 2
    for j, (a, b) in enumerate([((0, 0), (S, 0)), ((S, 0), (S, T)), ((0, T), (S, T)), ((0, 0), (0, T))]):
        w = f.wall(m, a, b, (S / 2, c))
        if j == 3:
            holes = [(c + t, y + 0.8, 2.28, 3.05, True) for t in [-7.2, -3.65, 3.65, 7.2]]
            holes += [(c + t, y + 5.65, 1.41, 2.24, True) for t in [-7.2, -3.65, 3.65, 7.2]]
        elif j == 1:
            holes = [(c + t, y + 5.76, 1.11, 2.34, True) for t in [-6, -1.7, 0, 1.7, 6]]
        else:
            holes = [(x, y + 2.0, 1.7, 3.57, True) for x in [12.4, 15.2, 18, 22.4, 26.2]]
            holes += [(x, y + 0.78, 2.23, 3.02, True) for x in [2, 5.35, 8.48]]
            holes += [(x, y + 5.49, 1.35, 2.34, True) for x in [2, 5.35, 8.48]]
        door = [(c, y - 0.065, 2.92, 3.95, True)] if j == 3 else []
        w.wall(y - 1.13, y + 9.16, holes + door, WHITE, depth=0.25)
        for h in holes:
            lancet(w, h)
        # Reversed lining with corresponding openings. Let the daylight panes show both ways.
        rev = Wall(inside, w.at(0, 0, -0.39)[::2], w.at(w.L, 0, -0.39)[::2], f(S / 2, c))
        cuts = [(x, v - y + level, width, h, r) for x, v, width, h, r in holes + door]
        rev.wall(level - 0.04, level + 9.09, cuts, (220, 207, 181), depth=0.14)
        for h in cuts[: len(holes)]:
            rev.window(h, 0.13, cols=2, rows=(0.66,), glass=(167, 179, 174), frame=ASH, lit=False)
        if j == 3:
            w.archivolt(door[0], ASH, 0.16, 0.13)
            for a, b in [(0, c - 1.46), (c + 1.46, T)]:
                w.bar(a, b, y - 1.08, y + 0.64, -0.14, 0.051, (125, 123, 115))
            w.bar(0, T, y + 4.45, y + 4.63, 0, 0.18, ASH)
            w.bar(c - 1.16, c + 1.16, y + 5.31, y + 8.45, 0, 0.08, (153, 138, 101))
            figure(w, c, y + 5.42, 0.08, 1.65, 1)
            cross(m, *w.at(c, y + 8.54, 0.21), f.t, 1.26)
            for u in [c - 2.24, c + 2.24]:
                x, h, z = w.at(u, y, 2.68)
                column(m, x, z, [(y - 0.41, 0.11), (y + 3.1, 0.11)], WHITE)
                m.solid(x, z, 0.11, y - 0.3, y + 3.1)
            gable(m, f, -3.1, 0.03, c, 2.47, y + 3.05, 1.13)
        else:
            w.bar(0, w.L, y - 1.13, y + 0.6, 0, 0.09, (129, 127, 121))
        w.cornice(y + 8.74, [(0.18, 0.16), (0.11, 0.29), (0.17, 0.43)], ASH)
        if j in (1, 3):
            pts = [(0, y + 9.16), (T, y + 9.16), (c, y + 11.82)]
            w.prism(pts, -0.27, 0.02, WHITE)
        for x in np.arange(0.61, w.L - 0.4, 0.89):
            arch = w.arch(x, y + 8.38, 0.83, 6)
            for a, b in zip(arch, arch[1:]):
                m.pipe(w.at(*a, 0.046), w.at(*b, 0.046), 0.042, 0.042, WHITE, n=5, cap0=False, cap1=False)
    gable(m, f, -0.44, S + 0.44, c, c + 0.38, y + 9.21, 2.74)
    for x in [3.1, 16.3]:
        lantern(m, f, x, y + 11.65)
    # Semicircular sanctuary at the east end.
    p = [(S + 2.46 * math.cos(a), c + 4.25 * math.sin(a)) for a in np.linspace(-math.pi / 2, math.pi / 2, 12)]
    for i, (a, b) in enumerate(zip(p, p[1:])):
        w = f.wall(m, a, b, (S, c))
        holes = [(w.L / 2, y + 1.36, 0.63, 2.35, True)] if i in (2, 5, 8) else []
        w.wall(y - 1, y + 5.14, holes, WHITE, depth=0.18)
        for h in holes:
            lancet(w, h)
        w.bar(0, w.L, y + 4.91, y + 5.21, 0, 0.15, ZINC)
        m.face(
            [w.at(0, y + 5.2, 0.15), w.at(w.L, y + 5.2, 0.15), (f(S, c)[0], y + 5.57, f(S, c)[1])], ZINC, (0, 1, 0)
        )
    return [f(x, z) for x, z in [(0, 0), (S, 0), *p, (S, T), (0, T)]]


def chandelier(m, f, u, c, y):
    def pt(t, r, h):
        x, z = f(u + r * math.cos(t), c + r * math.sin(t))
        return x, y + h, z

    x, z = f(u, c)
    column(
        m,
        x,
        z,
        [(4, 0.06), (4.25, 0.25), (4.48, 0.15), (4.92, 0.47), (5.09, 0.24), (5.44, 0.095), (9.05, 0.036)],
        GOLD,
        16,
        mat=1,
    )
    for n, r, h in [(16, 1.31, 4.52), (10, 0.82, 5.25)]:
        for i in range(n):
            t = math.tau * i / n
            m.pipe(pt(t, r, h), pt(t + math.tau / n, r, h), 0.067, 0.067, BRASS, n=8)
            m.pipe(pt(t, 0.12, h + 0.32), pt(t, r, h), 0.032, 0.04, GOLD, n=6)
            m.pipe(pt(t, r, h - 0.24), pt(t, r, h + 0.16), 0.048, 0.079, GOLD, n=8)
            m.pipe(pt(t, r, h + 0.18), pt(t, r, h + 0.46), 0.055, 0.084, WARM, n=8, light=1)
            m.pipe(pt(t, r, h + 0.46), pt(t, r, h + 0.55), 0.084, 0.018, WARM, n=8, light=1)


def nave(m, f, y):
    S, T = f.S, f.T
    c = T / 2

    def tile(x, a, b, z, v, col, up=1):
        m.face([(pt[0], y + v, pt[1]) for pt in [f(x, b), f(a, b), f(a, z), f(x, z)]], col, (0, up, 0))

    tile(-0.18, S, 0, T, 0, (160, 155, 147))
    tile(0, S, 0, T, 9.02, (214, 203, 177), -1)
    for i in range(25):
        for j in range(18):
            tile(
                S * i / 25 + 0.012,
                S * (i + 1) / 25 - 0.012,
                T * j / 18 + 0.012,
                T * (j + 1) / 18 - 0.012,
                0.028,
                [(190, 185, 173), (198, 195, 186)][(i + j) % 2],
            )
    tile(0.39, 21.7, c - 1.42, c + 1.42, 0.057, WINE)
    for sign in (-1, 1):
        t = c + sign * 1.21
        for r in [-0.12, 0.12]:
            tile(0.39, 21.67, t + r - 0.026, t + r + 0.026, 0.089, GOLD)
        for u in np.arange(0.61, 21.54, 0.41):
            m.face(
                [
                    (f(x, b)[0], y + 0.09, f(x, b)[1])
                    for x, b in [(u - 0.13, t), (u, t - 0.08), (u + 0.13, t), (u, t + 0.08)]
                ],
                GOLD,
                (0, 1, 0),
            )
    for z in [6.24, T - 6.24]:
        for u in [4.1, 9.56, 15.02, 20.48]:
            x, d = f(u, z)
            m.solid(x, d, 0.52, y, y + 9.04)
            column(
                m,
                x,
                d,
                [
                    (y, 0.64),
                    (y + 0.21, 0.64),
                    (y + 0.34, 0.5),
                    (y + 0.6, 0.41),
                    (y + 7.86, 0.365),
                    (y + 7.99, 0.43),
                    (y + 8.4, 0.61),
                    (y + 9.04, 0.61),
                ],
                (217, 186, 123),
                16,
            )
            for h in [0.56, 7.88, 8.35]:
                column(m, x, d, [(y + h, 0.48), (y + h + 0.12, 0.51)], GOLD, 16, mat=1)
    for u in [6.79, 12.25, 17.71]:
        chandelier(m, f, u, c, y)
    # Panelling, side benches and west-facing gallery balustrade.
    for z in [0.41, T - 0.41]:
        w = f.wall(m, (0, z), (S, z), (S / 2, z * 2 - c))
        w.bar(0.44, 26, y, y + 0.76, 0, 0.11, WALNUT)
        for u in [3.7, 8.65, 13.6, 18.55]:
            w.bar(u - 2.03, u + 2.03, y + 0.43, y + 0.53, 0.12, 0.76, WALNUT)
            w.bar(u - 2.03, u + 2.03, y + 0.53, y + 1.21, 0.13, 0.21, WALNUT)
            for p in (u - 1.85, u, u + 1.85):
                w.bar(p - 0.12, p + 0.12, y, y + 0.43, 0.12, 0.74, BRASS)
        for u in [10.5, 20.2, 24.3]:
            w.bar(u - 0.77, u + 0.77, y + 1.77, y + 4.77, 0, 0.12, BLUE)
            figure(w, u, y + 1.96, 0.12, 1.49, int(u))
    west = f.wall(m, (3.39, 0.42), (3.39, T - 0.42), (1, c))
    west.bar(0, west.L, y + 4.22, y + 4.59, -3, 0.02, WALNUT)
    west.bar(0, west.L, y + 5.42, y + 5.53, -0.16, 0.045, BRASS)
    for u in np.arange(0.11, west.L - 0.12, 0.225):
        west.bar(u - 0.032, u + 0.032, y + 4.59, y + 5.42, -0.11, 0, WALNUT)
    # Public nave ends at the chancel screen. The altar remains behind it.
    wall = f.wall(m, (24, 0), (24, T), (26, c))
    for k in range(3):
        wall.bar(0.46, T - 0.46, y - 0.05, y + 0.54 - k * 0.17, k * 0.69, (k + 1) * 0.69, [ZINC, ASH, ZINC][k])
    wall.bar(0.46, T - 0.46, y + 0.53, y + 7.26, -0.46, 0.01, WALNUT)
    for u in np.arange(0.62, T - 0.44, 0.18):
        x, _, z = wall.at(u, y, 0)
        m.solid(x, z, 0.083, y + 0.49, y + 7.3)
    pitch = (T - 1.02) / 11
    for k in range(11):
        u = 0.51 + (k + 0.5) * pitch
        for h, width in [(0.64, 1.42), (4.58, 1.45)]:
            wall.bar(
                u - width / 2, u + width / 2, y + h, y + h + 1.9, 0.016, 0.097, BLUE if k % 2 else (144, 105, 66)
            )
            figure(wall, u, y + h + 0.09, 0.098, 1, k + int(h))
        wall.bar(u - 0.78, u + 0.78, y + 2.58, y + 4.44, 0.01, 0.093, (185, 145, 78))
        figure(wall, u, y + 2.61, 0.094, 1.03, k + 3)
        for p in (u - pitch / 2,):
            x, _, z = wall.at(p, y, 0.18)
            column(
                m,
                x,
                z,
                [(y + 0.56, 0.15), (y + 0.86, 0.106), (y + 4.23, 0.094), (y + 4.47, 0.139), (y + 6.5, 0.098)],
                BRASS,
            )
        for h in [2.52, 4.47, 6.51]:
            arch = wall.arch(u, y + h - 0.3, 1.57, 9)
            for a, b in zip(arch, arch[1:]):
                m.pipe(wall.at(*a, 0.149), wall.at(*b, 0.149), 0.04, 0.04, GOLD, n=6)
    for h in [0.68, 4.49, 6.88, 7.12]:
        wall.bar(0.45, T - 0.45, y + h, y + h + 0.096, 0.04, 0.32, GOLD)
    cross(m, *wall.at(c, y + 7.18, 0.03), f.t, 1.46)
    room = [f(0.39, 0.39), f(23.95, 0.39), f(23.95, T - 0.39), f(0.39, T - 0.39)]
    lane = [
        (*f(x, z), y + 0.04) for x, z in [(3.5, c - 1.76), (19.75, c - 1.76), (19.75, c + 1.76), (3.5, c + 1.76)]
    ]
    return dict(
        rooms=[[room]],
        floors=[y + 0.04],
        ceilings=[y + 9.02],
        lanes=[lane],
        shops=[],
        voids=[],
        lighting=[*f.o, *f.s, [[0.45, 0.45, S - 0.45, T - 0.45]]],
    )


def grounds(W, f, m):
    c = f.T / 2
    # Bell tower stands on the north side of the west approach.
    x, z = f(-5, 0.98)
    y = W.th(x, z)
    column(
        m,
        x,
        z,
        [(y - 0.59, 1.77), (y + 1.35, 1.77), (y + 1.43, 1.67), (y + 13.41, 1.67), (y + 13.66, 1.94)],
        WHITE,
        8,
    )
    m.solid(x, z, 1.72, y - 0.56, y + 13.6)
    for a in np.arange(8) * math.pi / 4:
        column(
            m, x + 1.66 * math.cos(a), z + 1.66 * math.sin(a), [(y + 13.63, 0.244), (y + 17.27, 0.244)], WHITE, 8
        )
    column(
        m,
        x,
        z,
        [(y + 14.28, 0.83), (y + 14.59, 0.66), (y + 15.36, 0.41), (y + 15.56, 0.14), (y + 17.18, 0.08)],
        BRASS,
        20,
    )
    column(m, x, z, [(y + 17.22, 2.1), (y + 17.48, 2.1), (y + 18.19, 0.07)], ZINC, 8)
    cross(m, x, y + 18.18, z, f.t, 1.56)
    gate = f.wall(m, (-29, c - 2.23), (-29, c + 2.23), (-28, c))
    h = W.th(*f(-29, c))
    for u in [0.22, 4.24]:
        gate.bar(u - 0.22, u + 0.22, h - 0.21, h + 2.81, -0.24, 0.22, WHITE)
        back = f.wall(m, (-29, c - 2.23), (-29, c + 2.23), (-30, c))
        back.quad(u - 0.22, u + 0.22, h - 0.21, h + 2.81, 0.24, WHITE)
        m.solid(*gate.at(u, h, 0)[::2], 0.27, h - 0.3, h + 2.82)
    for v in [-0.23, 0.23]:
        for a, b in zip(gate.arch(2.23, h + 2.74, 4.02, 20), gate.arch(2.23, h + 2.74, 4.02, 20)[1:]):
            m.pipe(gate.at(*a, v), gate.at(*b, v), 0.253, 0.253, WHITE, n=8)
    cross(m, *gate.at(2.23, h + 4.86), f.t, 1.23)
    for u, t in [(-29, c + 3.16), (-4, c + 3.19), (-4, c - 3.19)]:
        x, z = f(u, t)
        y = W.th(x, z)
        column(m, x, z, [(y - 0.12, 0.11), (y + 0.36, 0.11), (y + 3.2, 0.051)], ZINC)
        column(
            m, x, z, [(y + 3.19, 0.084), (y + 3.33, 0.219), (y + 3.53, 0.219), (y + 3.69, 0.048)], WARM, light=1
        )
        m.shine(x, y + 3.43, z)
        m.solid(x, z, 0.09, y, y + 3.2)
    # Small stone drinking fountain and timber seat on the court's northern edge.
    tap = f.wall(m, (-10, 3.8), (-7.3, 3.8), (-8, 2))
    h = W.th(*f(-8.65, 3.8))
    tap.bar(0.04, 2.66, h - 0.11, h + 0.48, -0.28, 0.97, (156, 139, 112))
    tap.bar(0.51, 2.19, h + 0.48, h + 1.79, -0.23, 0.12, (188, 159, 112))
    tap.prism(tap.arch(1.35, h + 1.79, 1.68, 16), -0.23, 0.12, (191, 161, 119))
    back = f.wall(m, (-10, 3.8), (-7.3, 3.8), (-8, 4))
    back.quad(0.04, 2.66, h - 0.11, h + 0.48, 0.28, (156, 139, 112))
    back.quad(0.51, 2.19, h + 0.48, h + 1.79, 0.23, (188, 159, 112))
    back.prism(back.arch(1.35, h + 1.79, 1.68, 16), 0.23, 0.27, (191, 161, 119))
    tap.bar(0.94, 1.76, h + 1.18, h + 1.86, 0.12, 0.19, BLUE)
    cross(m, *tap.at(1.35, h + 1.24, 0.222), f.s, 0.53)
    for u in [0.71, 1.35, 1.99]:
        m.pipe(tap.at(u, h + 0.99, 0.095), tap.at(u, h + 0.99, 0.48), 0.035, 0.035, BRASS, n=8)
        m.pipe(tap.at(u, h + 0.99, 0.48), tap.at(u, h + 0.89, 0.48), 0.035, 0.035, BRASS, n=8)
    for x in np.linspace(-9.45, -7.85, 7):
        m.solid(*f(x, 3.8), 0.19, h - 0.05, h + 1.8)
    cross(m, *tap.at(1.35, h + 2.6, 0.02), f.s, 0.44)
    seat = f.wall(m, (-3.9, 3.6), (-1.6, 3.6), (-2.8, 2))
    h = W.th(*f(-2.75, 3.6))
    for u in [0.23, 2.07]:
        seat.bar(u - 0.073, u + 0.073, h - 0.12, h + 0.51, -0.24, 0.27, ZINC)
    for k in range(4):
        t = -0.22 + k * 0.155
        seat.bar(0, 2.3, h + 0.46, h + 0.54, t, t + 0.13, WALNUT)
    # Only new pedestrian stone. The existing road and sidewalk keep their own heights.
    square = sh.Polygon([f(-11, -1), f(0.06, -1), f(0.06, f.T), f(-11, f.T)])
    area = square | sh.LineString([f(-38, c), f(-5, c)]).buffer(1.62)
    area |= sh.Polygon([f(0, 0), f(f.S, 0), f(f.S, f.T), f(0, f.T)]).exterior.buffer(1.59, join_style=2)
    area -= sh.Polygon([f(0.02, 0), f(f.S, 0), f(f.S, f.T), f(0.02, f.T)])
    return clear_paving(W, area)


def clear_paving(W, area):
    x0, z0, x1, z1 = area.bounds
    tiles = [
        (a / 2, b / 2)
        for a in range(math.floor(x0 * 2), math.ceil(x1 * 2))
        for b in range(math.floor(z0 * 2), math.ceil(z1 * 2))
        if W._road_surface_height(a / 2 + 0.25, b / 2 + 0.25)
    ]
    if tiles:
        x, z = np.asarray(tiles).T
        area -= sh.union_all(sh.box(x, z, x + 0.5, z + 0.5))
    for x, z, r, _ in W.trees:
        if x0 - 4 < x < x1 + 4 and z0 - 4 < z < z1 + 4:
            area -= sh.Point(x, z).buffer(max(0.61, r * 0.74))
    return sh.set_precision(area, 0.01)


def paving_asset(
    area, out, name="osm_square_cair_george_walk", centre=(1293, -1618), label=LABEL, tone=(186, 180, 167)
):
    cx, cz = centre
    ring = list(area.envelope.exterior.coords)[:-1]
    core = area.buffer(-0.21, join_style=2)
    m = MeshBuilder()
    for part, col in [(core, tone), (area - core, (126, 122, 113))]:
        for poly in polygons(part, 0.001):
            t = triangles(poly, 1.0).reshape(-1, 2)
            v = np.column_stack([t[:, 0] - cx, np.full(len(t), paving.LIFT / 100), t[:, 1] - cz])
            tri = v.reshape(-1, 3, 3)
            valid = np.linalg.norm(np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]), axis=1) > 0.0001
            if valid.any():
                m.add_mesh(
                    tri[valid].reshape(-1, 3), np.arange(int(valid.sum()) * 3).reshape(-1, 3), col, light=163
                )
    outline = [[list(r.coords) for r in (p.exterior, *p.interiors)] for p in polygons(area)]
    write_ultra_asset(
        m,
        name,
        cx,
        cz,
        ring,
        **label,
        elevation_mode="conform",
        extra={"pave": outline},
        out_root=out,
    )


def generate(out_root=Path("assets/buildings")):
    W = world.World.__new__(world.World)
    for k in ("meta", "terrain", "props", "buildings", "surf", "roads", "chunks"):
        with open("data/cache/world/" + k + ".pkl", "rb") as fp:
            vars(W).update(pickle.load(fp))
    W._load_terrain()
    W._road_surface_cache = {}
    W._rs_last = (None, None)
    data = json.loads(Path("data/osm/buildings.json").read_text(encoding="utf8"))
    elem = next(e for e in data["elements"] if e["id"] == OSM)
    raw = [geo.project(p["lat"], p["lon"]) for p in elem["geometry"][:-1]]
    ((_, _, idx, dx, dz, _),) = ultrabld._matches(W, [(OSM, dict(ring=raw))])
    assert dx == dz == 0
    q = list(W.buildings[idx]["ring"])
    f = Frame(*q[:3])
    base = float(W.th_v(*np.array(q).T).mean())
    level = math.ceil((W.th(*f(0, f.T / 2)) + 0.12) * 25) / 25
    m = Building(q)
    inside = Part(m.cx, m.cz)
    walls = shell(m, inside, f, level, level - base)
    gate = [f(x, f.T / 2 + t) for x, t in [(-1, -1.46), (-1, 1.46), (1, 1.46), (1, -1.46)]]
    hall = nave(inside, f, level)
    yard = Part(m.cx, m.cz)
    area = grounds(W, f, yard)
    for name, obj, free, extra in [
        (
            "osm_175671949_CairGeorge",
            m,
            False,
            dict(noStairs=True, noSkirt=True, solids=m.solids, walls=walls, gates=[gate]),
        ),
        ("osm_square_cair_george_inside", inside, True, dict(inside=True, solids=inside.solids, hall=hall)),
        ("osm_square_cair_george_yard", yard, True, dict(solids=yard.solids)),
    ]:
        write_ultra_asset(
            obj,
            name,
            m.cx,
            m.cz,
            q,
            **LABEL,
            out_root=out_root,
            freestanding=free,
            extra=extra,
            lamps=obj.lamps,
            elevation_mode="absolute" if free else "terrain_mean",
            night_attr="_FIXTURE_ID" if free else "_WINDOW_ID",
        )
    paving_asset(area, out_root)
    return W, f, level


if __name__ == "__main__":
    generate()
