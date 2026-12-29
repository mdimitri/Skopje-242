"""Čair, Kosta Abrašević. Rebuild the public court and maternity reception.

Dron2026 mosaic, Denes Magazin school tournament photographs, Telma's
27 July 2021 hospital coverage, Derveni entrance elevation and Albiz's
emergency ward report. The internal plans and gym exterior are inferred.
"""

from pathlib import Path
import math, json, sys, pickle, mmap
import numpy as np
import shapely as sh

sys.path[:0] = ["src", "tools"]
import geo, world, ultrabld
from gazibaba_commerce import Model
from cair_george import clear_paving, paving_asset
from centar_carsija import Frame
from centar_mosques import rect
from centar_facade import Wall
from centar_gtc_inside import Front
from square_kit import write_ultra_asset

IVORY = (230, 225, 209)
STEEL = (125, 133, 138)
IRON = (49, 56, 60)
GLASS = (58, 78, 87)
CLAY = (157, 75, 60)
CORAL = (206, 122, 105)
WHITE = (245, 244, 238)
BLUE = (40, 92, 155)
RED = (165, 48, 53)
OAK = (165, 123, 78)
STONE = (155, 151, 145)
GLOW = (253, 248, 207)
TEAL = (70, 133, 134)
SITES = {175905539: ("Maternity", "Мајка Тереза"), 175905540: ("Idrizi", "Енвер Идризи")}


def city():
    w = world.World.__new__(world.World)
    for k in ("meta", "chunks", "buildings", "surf", "terrain", "props"):
        with open("data/cache/world/" + k + ".pkl", "rb") as f:
            vars(w).update(pickle.load(f))
    terrain = w.terrain
    w.tnx, w.tny, w.tstep = terrain["nx"], terrain["ny"], terrain["step"]
    w.tgrid = np.frombuffer(terrain["grid"], np.float32).reshape(w.tny, w.tnx)
    w.tl = w.tgrid.ravel()
    w.hilly = True
    w._load_quays(terrain)
    w._rs_last = (None, None)
    w._road_surface_cache = {}
    return w


def pitched(m, x0, x1, z0, z1, h, rise, col, along=True):
    # Folded metal roofing, raised seams and ridge cap.
    def at(x, y, z):
        return m.front.at(x, h + y, z) if along else m.front.at(z, h + y, x)

    if not along:
        x0, x1, z0, z1 = z0, z1, x0, x1
    mid = (x0 + x1) / 2
    for edge in (x0, x1):
        m.face([at(edge, 0, z0), at(edge, 0, z1), at(mid, rise, z1), at(mid, rise, z0)], col, (0, 1, 0), mat=1)
        for t in np.arange(z0 + 0.22, z1, 0.87):
            m.pipe(at(edge, 0, t), at(mid, rise, t), 0.024, 0.024, col, n=4)
    for z, sign in [(z0, -1), (z1, 1)]:
        u, v = (m.f.t if along else m.f.s) * sign
        m.face([at(x0, 0, z), at(x1, 0, z), at(mid, rise, z)], col, (u, 0, v))
    m.pipe(at(mid, rise, z0), at(mid, rise, z1), 0.093, 0.093, col, n=8)


def railing(m, a, b, ya, yb):
    n = math.ceil(math.dist(a, b) / 1.31)

    def point(t, h):
        x, z = np.add(a, np.subtract(b, a) * t)
        return m.front.at(x, ya + (yb - ya) * t + h, z)

    for t in np.linspace(0, 1, n + 1):
        m.pipe(point(t, -0.12), point(t, 0.99), 0.037, 0.037, IRON, n=7)
    for h in (0.48, 0.99):
        m.pipe(point(0, h), point(1, h), 0.037, 0.037, IRON, n=7)
    m.bar(a, b, min(ya, yb) - 0.12, max(ya, yb) + 1, 0.06)


def steps(m, g, count, run, landing=1.66):
    b = g.box
    b(-2.2, 2.2, -2.16, 0, 0, landing, STONE)
    for k in range(count):
        z = landing + k * run
        h = -(k + 1) * 0.157
        b(-2.2, 2.2, -2.1, h, z, z + run, IVORY)
        b(-2.2, 2.2, h, h + 0.008, z + run - 0.07, z + run - 0.02, STEEL)

    def local(x, z):
        a, b = g.at(x, 0, z)[::2] - m.f.o
        return (a, b) @ np.column_stack([m.f.s, m.f.t])

    for u in (-2.15, 2.15):
        railing(m, local(u, landing), local(u, landing + run * count), 0, -count * 0.157)
    b(-2.37, 2.37, 3.22, 3.37, 0, 2.24, STEEL)
    b(-2.32, 2.32, 3.16, 3.22, 0, 2.19, WHITE)
    for x in (-1.32, 1.32):
        b(x - 0.32, x + 0.32, 3.12, 3.16, 0.85, 1.14, GLOW, light=1)
        m.shine(*g.at(x, 3.08, 0.97))


def exterior(m, r, a, b, inside, gym, door=None):
    f = m.f
    w = f.wall(m, a, b, inside)
    y = m.front.y
    h = 9.27 if gym else 7.55
    apertures = []
    if door is not None:
        apertures.append((door, y, 2.92, 2.99, False))
    if gym:
        if w.L > 35:
            for c in np.linspace(3.21, w.L - 3.21, 6):
                apertures.append((c, y + 5.23, 5.08, 2.61, False))
    else:
        n = max(1, round(w.L / 3.5))
        for k in range(n):
            c = (k + 0.5) * w.L / n
            width = min(2.24, w.L / n - 0.66)
            for floor in range(2):
                if floor == 0 and door is not None and abs(c - door) < 1.9 + width / 2:
                    continue
                apertures.append((c, y + 0.86 + 3.46 * floor, width, 2.14, False))
    w.wall(y - 3.23, y + h, apertures, IVORY, depth=0.24)
    w.bar(0, w.L, y - 0.38, y - 0.03, 0, 0.052, STONE)
    for q in apertures:
        c, v, width, hh, _ = q
        if c == door and v == y:
            continue
        w.window(q, 0.24, cols=5 if gym else 2, rows=(0.74,), frame=WHITE, glass=GLASS)
        if not gym:
            w.bar(c - width / 2 - 0.06, c + width / 2 + 0.06, v - 0.086, v, -0.24, 0.104, STEEL)
            if int(c * 13 + v) % 5 in [0, 2]:
                w.quad(c - width / 2, c + width / 2, v + hh - 1.09, v + hh, -0.12, (198, 198, 181))
    if gym:
        for x in np.arange(0.11, w.L - 0.17, 1.25):
            w.quad(x, x + 0.02, y, y + 5.14, 0.005, STEEL)
        w.bar(0, w.L, y + 4.88, y + 5.14, 0, 0.079, BLUE)
    else:
        w.bar(0, w.L, y + 3.08, y + 4.22, 0, 0.036, CORAL)
        for x in np.arange(0.31, w.L, 12):
            w.m.pipe(w.at(x, y - 0.68, 0.105), w.at(x, y + h, 0.105), 0.072, 0.072, CLAY, n=7)
    w.bar(-0.1, w.L + 0.1, y + h - 0.24, y + h, 0, 0.19, STEEL if gym else CLAY)
    if not (gym or door is not None):
        return
    rev = Wall(r, w.at(0, 0, -0.38)[::2], w.at(w.L, 0, -0.38)[::2], f(*inside))
    height = 9.11 if gym else 3.48
    level = r.front.y
    holes = [(c, v - y + level, d, u, False) for c, v, d, u, _ in apertures if v - y < height]
    rev.wall(level - 0.04, level + height, holes, IVORY, depth=0.14)
    for hole in holes:
        if hole[0] != door:
            rev.window(
                hole,
                0.14,
                cols=5 if gym else 2,
                rows=(0.72,),
                frame=WHITE,
                glass=BLUE if gym else GLASS,
                lit=False,
            )
    if door is None:
        return
    for wall, h0 in ((w, y), (rev, level)):
        for edge in (door - 1.4, door + 1.4):
            wall.bar(edge - 0.057, edge + 0.057, h0, h0 + 2.99, -0.14, 0.078, WHITE)
        wall.bar(door - 1.46, door + 1.46, h0 + 2.84, h0 + 2.99, -0.14, 0.078, WHITE)


def flat_room(r, limits, height, tone, routes):
    a, b, c, d = limits
    y = r.front.y
    r.cube(a, b, -0.29, 0, c, d, tone)
    r.cube(a + 0.3, b - 0.3, height, height + 0.07, c + 0.31, d - 0.31, IVORY)
    return dict(
        rooms=[[rect(r.f, a, b, c, d)]],
        floors=[y],
        ceilings=[y + height],
        shops=[],
        voids=[],
        lighting=[*r.f.o, *r.f.s, [[a + 0.38, c + 0.38, b - 0.38, d - 0.38]]],
        lanes=[[[x, z, y] for x, z in rect(r.f, *lane)] for lane in routes],
    )


def sports(m, r, W):
    f = r.f
    S, T = f.S, f.T
    sides = [(0, 0), (S, 0), (S, T), (0, T)]
    for i, (a, b) in enumerate(zip(sides, sides[1:] + sides[:1])):
        exterior(m, r, a, b, (15, 20), True, 4.35 if i == 0 else None)
    pitched(m, -0.37, S + 0.37, -0.29, T + 0.29, 9.27, 2.1, (187, 191, 191))

    hall = flat_room(r, (0, S, 0, T), 9.11, (51, 101, 166), [(4.2, 19.5, 8, 33)])
    g = Front(r, *f(4.35, 0), f.s, -f.t, r.front.y)
    steps(r, g, 9, 0.62)
    name = Front(m, *f(4.35, 0), f.s, f.t, m.front.y)
    name.box(-2.87, 2.87, 3.57, 4.53, -0.115, -0.04, BLUE)
    name.words("ЕНВЕР ИДРИЗИ", 0, 3.81, 0.49, -0.13, WHITE, 5.23)
    b = r.cube
    for z in np.linspace(1, T - 1, 8):
        b(0.38, S - 0.38, 8.04, 8.21, z - 0.08, z + 0.08, STEEL)
        for k in range(12):
            x = 0.48 + k * 2.39
            r.pipe(r.front.at(x, 8.16, z), r.front.at(x + 1.195, 9.04, z), 0.055, 0.055, STEEL, n=5)
            r.pipe(r.front.at(x + 1.195, 9.04, z), r.front.at(x + 2.39, 8.16, z), 0.055, 0.055, STEEL, n=5)
        for x in (4, 13, 22):
            r.downlight(x, z, 8.04)
    # Tournament photo: red apron and metal crowd barrier, blue court, white and yellow lines.
    b(23, 29.52, 0, 0.54, 3, 38, RED)
    for k in range(5):
        x = 23.69 + k * 1.12
        b(x, x + 1.12, 0.54, 0.91 + k * 0.48, 3, 38, STEEL)
        for j in range(48):
            if j % 12 in [0, 1]:
                continue
            u = 3.12 + j * 0.718
            col = (172, 50, 53) if (j // 12 + k) % 2 else IVORY
            b(x + 0.18, x + 0.66, 0.91 + k * 0.48, 1.08 + k * 0.48, u, u + 0.53, col)
            b(x + 0.64, x + 0.72, 1.08 + k * 0.48, 1.51 + k * 0.48, u, u + 0.53, col)
    for x in (23.11, 29.31):
        railing(r, (x, 3), (x, 38), 0.53, 0.53)
    for z in (3, 38):
        r.bar((23, z), (29.46, z), 0, 3.8)
    for a, c in ((1.24, 21.54), (21.54, 21.61)):
        for z in (3, 38):
            b(a, c, 0.002, 0.009, z, z + 0.08, WHITE)
    for x in (1.24, 21.54):
        b(x, x + 0.071, 0.002, 0.01, 3, 38, WHITE)
    b(1.24, 21.6, 0.01, 0.015, 20.47, 20.56, (243, 205, 64))
    for z in (3.03, 20.5, 38):
        alpha, beta = ((0, math.pi) if z < 10 else (math.pi, 2 * math.pi)) if z != 20.5 else (0, 2 * math.pi)
        radius = 5.52 if z != 20.5 else 3.03
        arc = np.linspace(alpha, beta, 57)
        for a, c in zip(arc, arc[1:]):
            r.face(
                [
                    r.front.at(11.4 + d * math.cos(u), 0.012, z + d * math.sin(u))
                    for d, u in [(radius, a), (radius, c), (radius + 0.08, c), (radius + 0.08, a)]
                ],
                WHITE,
                (0, 1, 0),
            )
    for side in (-1, 1):
        z = 20.5 + 17.45 * side
        for x in (9.89, 12.89):
            for k in range(8):
                b(x - 0.05, x + 0.05, k * 0.25, k * 0.25 + 0.25, z - 0.054, z + 0.054, RED if k % 2 else WHITE)
            r.bar((x, z), (x, z + side * 0.96), 0, 2)
        b(9.84, 12.94, 1.97, 2.07, z - 0.05, z + 0.05, RED)
        v = z + side * 0.94
        for x in np.arange(9.9, 12.94, 0.145):
            r.pipe(r.front.at(x, 0, v), r.front.at(x, 2, z), 0.009, 0.009, IVORY, n=4)
        for h in np.arange(0.1, 2, 0.15):
            u = v + (z - v) * h / 2
            r.pipe(r.front.at(9.89, h, u), r.front.at(12.89, h, u), 0.009, 0.009, IVORY, n=4)
        r.bar((9.89, v), (12.89, v), 0, 2)
        wall = f.wall(r, (5, z + side * 2.35), (17, z + side * 2.35), (11, z + side * 3.1))
        for x in (1, 11):
            for y in np.arange(0.28, 2.85, 0.22):
                wall.bar(x - 0.55, x + 0.55, y, y + 0.044, 0, 0.074, OAK)
            for u in (-0.57, 0.57):
                wall.bar(x + u - 0.05, x + u + 0.05, 0, 2.94, 0, 0.11, OAK)
    # South school link and west apron to the existing public route.
    area = sh.Polygon(rect(f, -2, 7, -9, -1.62))
    area |= sh.LineString([f(4.35, -8), f(4.35, -18), f(-19, -18)]).buffer(1.36)
    area |= sh.Polygon(rect(f, -14, -0.03, -5, T + 0.46))
    area |= sh.LineString([f(-7, -4), f(-7, -9.5), f(40, -9.5)]).buffer(1.35)
    return rect(f, 0, S, 0, T), rect(f, 3.02, 5.68, -1, 1.4), hall, area


def clinic(m, r, W):
    f = r.f
    shell = [
        (0, 0),
        (8.2, 0),
        (8.2, 21),
        (43, 21),
        (43, -6.8),
        (62.2, -6.8),
        (62.2, 21.6),
        (66.2, 21.6),
        (64.3, 29.3),
        (60.5, 35),
        (52.7, 35),
        (52.7, 84),
        (0, 84),
    ]
    for i, (a, b) in enumerate(zip(shell, shell[1:] + shell[:1])):
        x, z = np.mean([a, b], axis=0)
        t = np.subtract(b, a)
        inside = (x - t[1] * 0.03, z + t[0] * 0.03)
        exterior(m, r, a, b, inside, False, 26.25 if i == 10 else None)
    for a, b in [(35, 52), (55, 74)]:
        courtyard = [(18, a), (34, a), (34, b), (18, b)]
        for x, z in zip(courtyard, courtyard[1:] + courtyard[:1]):
            u, v = np.mean([x, z], axis=0)
            p, t = np.subtract(z, x)
            exterior(m, r, x, z, (u + t * 0.15, v - p * 0.15), False)
    for x0, x1, z0, z1, along, rise in [
        (0, 8.2, 0, 21, True, 1.08),
        (43, 62.2, -6.8, 21, True, 1.73),
        (0, 52.7, 21, 35, False, 1.87),
        (0, 18, 35, 74, True, 1.99),
        (34, 52.7, 35, 74, True, 2.13),
        (18, 34, 52, 55, False, 0.63),
        (0, 52.7, 74, 84, False, 1.26),
    ]:
        pitched(m, x0, x1, z0, z1, 7.55, rise, CLAY, along)
    for x in np.arange(10, 49, 2.83):
        m.face(
            [
                m.front.at(u, 9.52 - (t - 28) * 0.267, t)
                for u, t in [(x, 28.28), (x + 2.76, 28.28), (x + 2.76, 32.66), (x, 32.66)]
            ],
            (56, 73, 91),
            (0, 1, 0),
            mat=2,
        )
    for a, b in zip(shell[6:10], shell[7:11]):
        m.face(
            [m.front.at(52.7, 8.46, 21), m.front.at(a[0], 7.56, a[1]), m.front.at(b[0], 7.56, b[1])],
            CLAY,
            (0, 1, 0),
        )
    m.face([m.front.at(52.7, 8.46, 21), m.front.at(62.2, 7.56, 21), m.front.at(62.2, 7.56, 21.6)], CLAY, (0, 1, 0))
    m.cube(52.7, 62.2, 7.43, 7.54, 21, 22.07, CLAY)
    hall = flat_room(r, (34, 52.7, 35, 74), 3.48, (200, 210, 198), [(41.4, 47.2, 40, 67.1)])
    b = r.cube
    b(34.27, 34.43, 0, 3.48, 35, 74, WHITE)
    for z in [35, 74]:
        b(34.15, 52.38, 0, 3.48, z - 0.14, z + 0.14, IVORY)
        b(34.3, 52.34, 0.08, 0.23, z - 0.17, z + 0.17, STEEL)
        b(42.43, 44.66, 0, 2.52, z - 0.18, z + 0.18, TEAL)
        for x in (42.54, 43.66):
            b(x, x + 0.91, 1.31, 2.25, z - 0.22, z + 0.22, GLASS)
            b(x + 0.31, x + 0.48, 1.02, 1.13, z - 0.23, z + 0.23, IRON)
        r.bar((34.2, z), (52.38, z), 0, 3.46, 0.16)
    r.bar((34.36, 35), (34.36, 74), 0, 3.46, 0.16)
    for x in np.arange(35, 52, 1.25):
        b(x, x + 0.014, 0, 0.005, 35.16, 73.84, STONE)
    for z in np.arange(36, 74, 1.25):
        b(34.49, 52.3, 0, 0.005, z, z + 0.016, STONE)
    for z in range(38, 74, 5):
        for x in (37.5, 44, 50):
            r.downlight(x, z, 3.48)
    # Waiting chairs, check-in screens and shared desk. Clinical rooms are closed.
    for z in (38, 45, 52, 66):
        for x in (36.2, 50.43):
            direction = 1 if x > 40 else -1
            for t in (z + 0.32, z + 3.32):
                b(x - 0.13, x + 0.15, 0, 0.41, t, t + 0.081, STEEL)
                b(x - 0.32, x + 0.32, 0, 0.06, t, t + 0.09, IRON)
            b(x - 0.13, x + 0.15, 0.35, 0.42, z, z + 3.72, STEEL)
            for k in range(6):
                v = z + k * 0.62
                b(x - 0.27, x + 0.27, 0.41, 0.49, v, v + 0.57, TEAL)
                u = x + direction * 0.22
                b(u - 0.05, u + 0.05, 0.49, 0.98, v, v + 0.57, TEAL)
            r.bar((x, z + 0.19), (x, z + 3.51), 0, 0.99, 0.32)
    b(37.24, 38.04, 0, 1.08, 58, 64, TEAL)
    b(37.18, 38.11, 1.08, 1.15, 57.96, 64.04, IVORY)
    r.bar((37.64, 58.4), (37.64, 63.6), 0, 1.17, 0.44)
    for z in (59, 61.1, 63.2):
        b(37.53, 37.64, 1.15, 1.43, z - 0.04, z + 0.04, IRON)
        b(37.52, 37.61, 1.34, 1.68, z - 0.31, z + 0.31, IRON)
        for i in range(4):
            b(37.75, 38.01, 1.15, 1.156 + i * 0.008, z + 0.16 + i * 0.022, z + 0.49 + i * 0.022, WHITE)
    for z in (39, 46, 53, 60, 67):
        b(34.43, 34.49, 1.34, 2.52, z, z + 2, BLUE)
        for k in range(6):
            b(34.49, 34.51, 1.53 + k * 0.14, 1.58 + k * 0.14, z + 0.17, z + 1.65 - (k % 2) * 0.34, WHITE)
    g = Front(r, *f(52.7, 61.25), f.t, f.s, r.front.y)
    steps(r, g, 5, 0.62, landing=2.57)
    name = Front(m, *f(52.7, 57), -f.t, -f.s, m.front.y)
    name.box(-4.52, 4.52, 3.16, 4.19, -0.135, -0.054, WHITE)
    name.box(-4.52, 4.52, 3.14, 3.24, -0.151, -0.13, BLUE)
    name.words("МАЈКА ТЕРЕЗА", -2.22, 3.59, 0.39, -0.15, BLUE, 3.99)
    name.words("NËNË TEREZË", 2.22, 3.59, 0.39, -0.15, BLUE, 3.99)
    # Sloped side of the entrance landing, bounded by the two dark steel rails.
    for i in range(18):
        t = 59.05 - i * 0.6
        drop = (i + 1) * 0.034
        b(52.7, 55.27, -1, -drop, t - 0.6, t, STONE)
    for x in [52.82, 55.21]:
        railing(r, (x, 59.05), (x, 48.25), 0, -0.612)
    for z in (44, 54, 67):
        x = 56.41
        u, v = f(x, z)
        h = W.th(u, v)
        r.pipe((u, h - 0.11, v), (u, h + 3.28, v), 0.064, 0.044, STEEL, n=8)
        r.pipe((u, h + 3.24, v), (u, h + 3.53, v), 0.21, 0.17, GLOW, n=12, light=1)
        r.solid(u, v, 0.072, h, h + 3.43)
        r.shine(u, h + 3.47, v)
    paving = sh.Polygon(rect(f, 52.71, 61, 38, 72))
    return [f(*p) for p in shell], rect(f, 51.2, 54.3, 59.92, 62.58), hall, paving


def source_rings(sites):
    with (
        open("data/osm/buildings.json", "rb") as source,
        mmap.mmap(source.fileno(), 0, access=mmap.ACCESS_READ) as data,
    ):
        raw = {}
        for osm in sites:
            start = data.find(f'{{"type": "way", "id": {osm},'.encode())
            assert start >= 0
            item, _ = json.JSONDecoder().raw_decode(data[start : start + 16384].decode("utf-8", errors="ignore"))
            raw[osm] = [geo.project(p["lat"], p["lon"]) for p in item["geometry"][:-1]]

    return raw


def generate(out=Path("tmp/cair_next/buildings")):
    W = city()
    raw = source_rings(SITES)
    for i, _, idx, dx, dz, _ in ultrabld._matches(W, [(i, dict(ring=q)) for i, q in raw.items()]):
        assert dx == dz == 0
        gym = i == 175905540
        a = raw[i]
        f = Frame(a[1], a[2], a[3]) if gym else Frame(a[0], a[-1], a[1])
        q = list(W.buildings[idx]["ring"])
        base = float(W.th_v(*np.array(q).T).mean())
        level = 13.68 if gym else 13.12
        m = Model(q, f, level - base)
        r = Model(q, f, level)
        walls, gate, hall, area = (sports if gym else clinic)(m, r, W)
        name, address = SITES[i]
        key = "osm_square_cair_" + name.lower()
        label = dict(address=address, district="Чаир", status="Cair")
        paving_asset(clear_paving(W, area), out, key + "_walk", (m.cx, m.cz), label, (176, 172, 165))
        # Clear generated objects on the new stairs without hiding the street beyond.
        apron = rect(f, 1.67, 7.02, -7.39, -0.06) if gym else rect(f, 52.74, 58.74, 58.96, 63.58)
        for folder, obj, free, extra in [
            (
                f"osm_{i}_Cair{name}",
                m,
                False,
                dict(noStairs=True, noSkirt=True, solids=m.solids, walls=walls, gates=[gate]),
            ),
            (
                key + "_inside",
                r,
                True,
                dict(inside=True, solids=r.solids, hall=hall, hide=[dict(ring=apron, above=0.14)]),
            ),
        ]:
            write_ultra_asset(
                obj,
                folder,
                m.cx,
                m.cz,
                q,
                **label,
                out_root=out,
                freestanding=free,
                extra=extra,
                lamps=obj.lamps,
                elevation_mode="absolute" if free else "terrain_mean",
                night_attr="_FIXTURE_ID" if free else "_WINDOW_ID",
            )


if __name__ == "__main__":
    generate()
