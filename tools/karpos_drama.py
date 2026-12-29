"""Šekspirova, Karpoš II. Exterior-only studies. Dron2026 coverage and OSM footprints.
Hotel Karpoš corner and visibility ramp from Risteski survey p.25 and AEK 2025
practical information p.3, CityHotel entrance image. Street furniture from
Karpoš Bulletin 345, 2019, p.12. Theatre is the 1965 prefabricated building,
not the unbuilt replacement. Unseen elevations, equipment and openings inferred.
"""

from pathlib import Path
import math
import sys
import numpy as np
import shapely as sh

sys.path[:0] = ["src", "tools"]
import paving
from karpos_arena import site, door, stair, glazing, IVORY, SEAM, METAL, SLAB, BLACK
from karpos_campus import Plot, solar, sash, vent, hip, RED, SMOKE, STONE, SAGE
from centar_ministries import walls
from centar_river import Part
from centar_ground import polygons, triangles
from square_kit import MeshBuilder, write_ultra_asset

LABEL = dict(district="Карпош", address="Шекспирова", status="Karposh II")
BLOCKS = {
    8656: (123273648, "KarposHotel"),
    9830: (174144804, "Drama"),
    14508: (174144792, "TinexDrama"),
    14672: (123273633, "Orce"),
}
LEMON = (222, 196, 139)
BRASS = (179, 139, 78)
MOSS = (57, 98, 81)
WOOD = (119, 72, 48)


def entrance(p, w, c, width, n=2, landing=1.6):
    run = 0.59
    start = w.at(c, 0, landing + n * run + 0.41)[::2]
    h = p.w.th(*w.at(c, 0, landing + n * run)[::2]) - p.base + 0.04 + n * 0.158
    stair(w, c - width / 2, c + width / 2, landing, n, h, run, rail=True)
    door(w, c - width * 0.377, c + width * 0.377, h, 0.31)
    print(BLOCKS[p.k][1], np.round(start, 2), np.round(w.at(c, 0, 1.08)[::2], 2), round(h + p.base, 2))
    return h


def word(w, string, width, y, d, col):
    # An upright five-by-seven face with only the actual sign glyphs.
    bits = {
        "H": [17, 17, 17, 31, 17, 17, 17],
        "O": [14, 17, 17, 17, 17, 17, 14],
        "T": [31, 4, 4, 4, 4, 4, 4],
        "E": [31, 16, 16, 30, 16, 16, 31],
        "L": [16, 16, 16, 16, 16, 16, 31],
        "K": [17, 18, 20, 24, 20, 18, 17],
        "A": [14, 17, 17, 31, 17, 17, 17],
        "R": [30, 17, 17, 30, 20, 18, 17],
        "P": [30, 17, 17, 30, 16, 16, 16],
        "S": [15, 16, 16, 14, 1, 1, 30],
        "I": [14, 4, 4, 4, 4, 4, 14],
        "N": [17, 25, 25, 21, 19, 19, 17],
        "X": [17, 17, 10, 4, 10, 17, 17],
    }
    t = width / (len(string) * 6 - 1)
    for i, letter in enumerate(string):
        for j, row in enumerate(bits[letter]):
            for k in range(5):
                if row & (16 >> k):
                    x = w.L * 0.5 + width * 0.5 - (i * 6 + k + 1) * t
                    w.quad(x, x + t, y + (6 - j) * t, y + (7 - j) * t, d, col)
                    w.quad(x, x + t, y + (6 - j) * t, y + (7 - j) * t, d - 0.09, col)


def hotel(p):
    m = p.m
    fac = list(walls(m, p.q))
    for i, w in enumerate(fac):
        l = w.L
        bow = i in (4, 5, 6)
        top = 11.11 if bow else 13.82
        w.quad(0, l, -1, top, 0, LEMON)
        w.bar(0, l, -1, 0.29, -0.13, 0.14, SEAM)
        if bow:
            glazing(w, 0, l, 0.27, 4.36, 0.16, 1.35)
            w.bar(0, l, 4.26, 4.55, -0.12, 0.33, IVORY)
            for y in (5.16, 8.47):
                for x in np.linspace(0.92, l - 0.92, 2 if i == 5 else 3):
                    w.quad(x - 0.72, x + 0.72, y - 0.09, y + 1.94, 0.04, BRASS)
                    w.quad(x - 0.63, x + 0.63, y, y + 1.82, 0.077, (111, 132, 147), mat=2, light=m.pane())
                    w.bar(x - 0.77, x + 0.77, y - 0.09, y, 0.052, 0.23, IVORY)
            for h, d in [(10.79, 0.16), (11.01, 0.31), (11.23, 0.51)]:
                w.bar(0, l, h, h + 0.23, -0.21, d, LEMON)
            w.bar(-0.52, l + 0.52, 3.98, 4.08, 0.12, 2.4, SMOKE)
            for u in np.arange(0.08, l, 0.74):
                w.bar(u, u + 0.06, 3.85, 4, 0.09, 2.39, BLACK)
            for d in (0.5, 1.12, 1.72, 2.38):
                w.bar(-0.41, l + 0.41, 3.87, 4, d - 0.07, d, BLACK)
            if i == 5:
                h = entrance(p, w, l / 2, 4.03, 2, 2.01)
                word(w, "HOTEL", 3.52, 4.13, 2.42, (58, 74, 89))
                for u in (0.29, l - 0.29):
                    w.bar(u - 0.18, u + 0.18, h, h + 0.68, 1.09, 1.49, SEAM)
                    x, z = w.at(u, 0, 1.29)[::2]
                    m.solid(x, z, 0.24, h, h + 0.92)
                    m.pipe(w.at(u, h + 0.65, 1.29), w.at(u, h + 0.86, 1.29), 0.32, 0.19, (222, 176, 45), n=11)
            elif i == 4:
                word(w, "KARPOS", 4.25, 4.13, 2.42, (58, 74, 89))
            else:
                h = p.w.th(*fac[5].at(2.2, 0, 3.19)[::2]) - p.base + 0.356
                bottom = p.w.th(*w.at(l, 0, 1)[::2]) - p.base + 0.039
                m.face(
                    [w.at(t, v, d) for t, v, d in [(0, h, 0), (0, h, 2), (l, bottom, 2), (l, bottom, 0)]],
                    SLAB,
                    (0, 1, 0),
                )
                for d in (0.13, 1.92):
                    m.pipe(w.at(0, h + 0.89, d), w.at(l, bottom + 0.89, d), 0.034, 0.034, SEAM, n=7)
                    for t in np.linspace(0, l, 16):
                        y = h + (bottom - h) * t / l
                        m.solid(*w.at(t, 0, d)[::2], 0.042, y, y + 0.88)
                        if round(15 * t / l) % 3 == 0:
                            m.pipe(w.at(t, y, d), w.at(t, y + 0.89, d), 0.042, 0.042, SEAM, n=7)
        else:
            a, b = (0, l - 3.54) if i == 3 else (3.54, l) if i == 7 else (0, l)
            if i in (3, 7):
                aa, bb = (b, l) if i == 3 else (0, a)
                glazing(w, aa, bb, 0.25, 13.69, 0.14, 1.15)
            w.bar(a, b, 4.21, 11.02, -0.18, 0.54, LEMON)
            for y in (0.91, 5.08, 8.36, 11.48):
                n = round((b - a) / 2.86)
                for j, u in enumerate(np.linspace(a + 1.54, b - 1.54, n)):
                    sash(w, u, y, 1.64, 1.89, 0.59 if 4 < y < 10 else 0.078, 11 + i + j)
            w.bar(0, l, 13.71, 14, -0.17, 0.23, IVORY)
            if i == 0:
                for u in (3, 9, 14, 18, 27):
                    vent(w, u, 7.23, 0.77)
    for tri in sh.get_parts(sh.constrained_delaunay_triangles(sh.Polygon(p.q))):
        m.face([(x, 13.69, z) for x, z in list(tri.exterior.coords)[:3]], SAGE, (0, 1, 0))
    arc = fac[4:7]
    for w in arc:
        w.bar(0, w.L, 11.41, 13.73, -0.08, 0.05, BRASS)
        glazing(w, 0.08, w.L - 0.08, 11.53, 13.51, 0.1, 1.46)
    w = p.wall(0)
    for u in (2, 6, 10):
        w.bar(u, u + 2.01, 13.55, 14.74, -6.1, -3.3, SEAM)
        vent(w, u + 0.97, 14, -3.3)
    for a, b, v, rows in [(17, 31, -16.2, 8), (9, 31, -30.91, 8), (3, 9, -24, 4)]:
        solar(w, a, b, v, rows, 14.06)


def theatre(p):
    m = p.m
    fac = list(walls(m, p.q))
    for i, w in enumerate(fac):
        l = w.L
        w.quad(0, l, -1.4, 4.52, 0, (208, 202, 183))
        w.bar(0, l, -1, 0.54, -0.055, 0.16, SEAM)
        w.bar(0, l, 4.24, 4.54, -0.056, 0.38, METAL)
        for t in np.arange(0.21, l, 0.97):
            w.quad(t, t + 0.044, 0.55, 4.23, 0.035, (168, 164, 151))
        if i == 1:
            for a, b in [(1.31, 13.07), (29.51, l - 1.42)]:
                glazing(w, a, b, 0.85, 3.8, 0.207, 1.56)
                for t in np.arange(a + 0.28, b - 0.3, 3.24):
                    w.bar(t - 0.14, t + 0.14, -0.27, 4.32, 0.16, 0.41, SEAM)
            # Pitched porch and twin glazed poster cases facing the garden.
            w.bar(13.13, 29.42, 0.09, 4.36, 0.06, 0.22, SMOKE)
            y = entrance(p, w, 21.38, 8.66, 3, 2.38)
            w.bar(12.49, 30.23, y + 3.46, y + 3.72, 0.05, 3.62, RED)
            for u in (14.76, 27.88):
                w.bar(u - 0.13, u + 0.13, -0.37, y + 3.49, 3.16, 3.43, METAL)
                m.solid(*w.at(u, 0, 3.29)[::2], 0.176, -0.38, y + 3.52)
                for t in (u - 0.7, u + 0.7):
                    w.bar(t - 0.67, t + 0.67, y + 0.64, y + 2.86, 0.24, 0.373, BRASS)
                    w.quad(t - 0.6, t + 0.6, y + 0.73, y + 2.77, 0.41, RED if t > u else SMOKE)
                    for h in np.arange(y + 0.95, y + 1.35, 0.094):
                        w.quad(t - 0.43, t + 0.25, h, h + 0.047, 0.427, IVORY)
                    w.quad(t - 0.42, t + 0.49, y + 2.32, y + 2.46, 0.425, IVORY)
                    w.bar(t - 0.49, t + 0.5, y + 2.86, y + 2.94, 0.37, 0.45, IVORY, light=m.pane())
        elif i == 12:
            w.bar(10.47, 18.42, -0.22, 4.32, 0.1, 0.22, SEAM)
            for t in np.arange(0.2, 4.27, 0.39):
                w.quad(10.63, 18.26, t, t + 0.32, 0.26, METAL)
            door(w, 26, 28, 0.32, 0.27)
        elif l > 8:
            for n, u in enumerate(np.arange(2.26, l - 1.97, 4.31)):
                if i == 0 and 24 < u < 46:
                    continue
                sash(w, u, 1.41, 2.78, 1.49, 0.12, i + n, SMOKE)
                if n % 4 == 3:
                    vent(w, u, 3.26, 0.109)
        if l > 6:
            m.pipe(w.at(0.43, 0.11, 0.29), w.at(0.43, 4.42, 0.29), 0.083, 0.083, SMOKE, n=8)

    def roof(a, b, c, d, base, rise, col):
        q = [p.p(x, z) for x, z in [(a, c), (b, c), (b, d), (a, d)]]
        for w in walls(m, q):
            w.quad(0, w.L, 4.26, base, 0, col)
            w.bar(0, w.L, base - 0.17, base, -0.12, 0.19, SEAM)
        hip(m, q, base, rise, col)

    # Prefab wings and planted light court, raised stage and fly loft.
    for a, b, c, d, base, rise in [
        (0, 13, 3, 46.47, 4.56, 1.26),
        (13, 23, 3, 11.3, 4.56, 1.25),
        (13, 23, 25.9, 46.47, 4.56, 1.17),
        (23, 29.3, 3, 46.47, 4.59, 1.17),
        (29.3, 46.23, 1, 7, 5.08, 1.32),
        (29.3, 46.23, 7, 29.7, 11.58, 2.12),
        (29.3, 46.23, 29.7, 40.5, 8.35, 1.3),
        (29.3, 46.23, 40.5, 46.47, 4.56, 0.91),
        (46.23, 52.2, 3.6, 46.45, 5.1, 0.86),
        (52.2, 69.4, 0, 10.3, 4.56, 1.18),
        (52.2, 63.3, 10.3, 46.45, 4.56, 1.18),
    ]:
        roof(a, b, c, d, base, rise, (180, 182, 178) if base < 6 else (202, 201, 194))
    w = p.wall(0)
    w.bar(13, 23, 0.32, 0.46, -26, -11.3, SAGE)
    for u in np.linspace(29.4, 45.9, 12):
        w.bar(u, u + 0.11, 5.57, 11.61, -7, -6.84, SEAM)
    for t in (31, 40.2):
        w.bar(t, t + 2.37, 10.4, 11, -6.94, -6.57, SMOKE)
        for y in np.arange(10.43, 11, 0.097):
            w.quad(t, t + 2.33, y, y + 0.044, -6.55, METAL)


def store(p):
    m = p.m
    for i in range(4):
        w = p.wall(i)
        l = w.L
        w.quad(0, l, -1.24, 5.43, 0, IVORY)
        w.bar(0, l, -1, 0.3, 0, 0.18, SEAM)
        w.bar(0, l, 3.79, 5.23, -0.063, 0.35, BLACK)
        w.bar(0, l, 5.23, 5.48, -0.17, 0.43, (224, 129, 54))
        if i == 2:
            glazing(w, 0.42, 7.23, 0.37, 3.69, 0.13)
            glazing(w, 16.87, l - 0.31, 0.37, 3.69, 0.13)
            entrance(p, w, l / 2, 7.37, 1, 1.14)
            w.bar(0.06, l - 0.06, 3.59, 3.76, 0.08, 3.02, SEAM)
            for t in np.arange(0.31, l, 0.93):
                if abs(t - l / 2) < 2.66:
                    continue
                m.pipe(w.at(t, 3.65, 2.94), w.at(t, 4.74, 0.34), 0.032, 0.032, METAL, n=7)
            word(w, "TINAKS", 5.04, 3.92, 0.39, IVORY)
        elif i == 0:
            w.bar(4.31, 11.28, 0.05, 3.71, 0.12, 0.19, SEAM)
            for y in np.arange(0.18, 3.7, 0.28):
                w.quad(4.35, 11.24, y, y + 0.23, 0.22, METAL)
            door(w, 15, 17, 0.03)
        else:
            glazing(w, 1, l - 1, 2.39, 3.52, 0.11, 1.4)
            for t in np.arange(1, l, 3.43):
                w.bar(t, t + 0.16, 0, 3.78, 0.11, 0.32, SEAM)
            for t in (3, 5, 7, 11):
                vent(w, t, 1.56, 0.21)
    hip(m, [p.p(0, 0), p.p(p.X, 0), p.p(p.X, p.Z), p.p(0, p.Z)], 5.43, 1.69, (186, 189, 190))
    for s in (1, 3):
        w = p.wall(s)
        for j in range(6):
            a = 2.3 + j * 1.52
            for u in np.arange(13 - j * 1.25, 28 + j * 1.25, 1.65):
                m.face(
                    [
                        w.at(t, 7.39 - r * 0.149, -r)
                        for t, r in [(u, a), (u + 1.56, a), (u + 1.56, a + 1.47), (u, a + 1.47)]
                    ],
                    (49, 67, 86),
                    (0, 1, 0),
                )


def preschool(p):
    m = p.m
    for i, w in enumerate(walls(m, p.q)):
        l = w.L
        w.quad(0, l, -1.76, 4.26, 0, (225, 203, 159))
        w.bar(0, l, -1.1, 0.38, -0.16, 0.19, STONE)
        w.bar(0, l, 4.07, 4.36, -0.17, 0.47, RED)
        if i == 0:
            entrance(p, w, 15.95, 4.66, 2)
            w.bar(12.68, 19.18, 3.74, 4.09, 0.06, 2.62, RED)
        if l > 6:
            for j, u in enumerate(np.linspace(2.45, l - 2.45, round(l / 3.91))):
                if i == 0 and abs(u - 15.95) < 4.01:
                    continue
                sash(w, u, 0.93, 2.69, 2.04, 0.132, j + i)
                w.bar(u - 1.62, u + 1.62, 0.39, 0.79, 0.07, 0.17, [RED, SAGE, BRASS][(j + i) % 3])
            m.pipe(w.at(0.21, 0.03, 0.24), w.at(0.21, 4.34, 0.24), 0.078, 0.078, SMOKE, n=7)
    for a, b, c, d in [(0, 15.7, 5.3, 18.4), (15.7, 25.1, 0, 18.4), (0.16, 17.92, 18.4, 51.47)]:
        hip(m, [p.p(x, z) for x, z in [(a, c), (b, c), (b, d), (a, d)]], 4.24, 1.85, (174, 73, 71))
    for z in (21.5, 32.13, 44):
        m.pipe(p.xyz(7.46, 5.21, z), p.xyz(7.46, 6.69, z), 0.23, 0.23, SEAM, n=7)
        m.pipe(p.xyz(7.46, 6.68, z), p.xyz(7.46, 6.93, z), 0.34, 0.34, BLACK, n=7)


def landscape(out, w, plots):
    m = Part(-1650, -562)
    h, t, s, k = (plots[j] for j in BLOCKS)
    front = list(walls(m, t.q))[1]
    hotelwall = list(walls(m, h.q))[5]
    tinex = s.wall(2, m)
    kindergarten = list(walls(m, k.q))[0]

    def box(w, a, b, c, d):
        return sh.Polygon([w.at(u, 0, v)[::2] for u, v in [(a, c), (b, c), (b, d), (a, d)]])

    area = sh.union_all(
        [
            box(front, -3, 44, 0, 3.8),
            box(front, 16, 27, 3, 23),
            box(front, -3, 44, 10, 13),
            box(front, 37, 42, 3, 22),
            sh.Polygon(h.q).buffer(3.21, join_style=2),
            box(hotelwall, -3, 7, 1, 10),
            box(tinex, -1, 25, 0, 4.35),
            box(tinex, 0, 3, 4, 24),
            box(tinex, 22, 25, 4, 22),
            box(kindergarten, 13.4, 18.43, 0, 9.3),
        ]
    )
    for b in w.buildings:
        if math.dist(b["ring"][0], (-1650, -562)) < 220:
            area -= sh.Polygon(b["ring"]).buffer(0)
    x0, z0, x1, z1 = area.bounds
    ix, iz = (
        np.mgrid[math.floor(x0 * 2) : math.ceil(x1 * 2), math.floor(z0 * 2) : math.ceil(z1 * 2)].reshape(2, -1)
        / 2.0
    )
    keep = sh.contains_xy(area.buffer(0.46), ix, iz)
    ix, iz = ix[keep], iz[keep]
    active = [bool(w._road_surface_height(x + 0.25, z + 0.25)) for x, z in zip(ix, iz)]
    streets = sh.union_all(sh.box(ix[active], iz[active], ix[active] + 0.5, iz[active] + 0.5))
    area -= streets
    occupied = []
    for x, z, radius, _ in w.trees:
        if x0 - 6 < x < x1 + 6 and z0 - 6 < z < z1 + 6:
            area -= sh.Point(x, z).buffer(max(0.33, radius * 0.48), quad_segs=5)
            occupied.append((x, z, min(1.3, radius)))
    occupied.extend((x, z, r) for x, z, r, *_ in w.posts if x0 - 5 < x < x1 + 5 and z0 - 5 < z < z1 + 5)

    # Renewal of the garden in front of Dramski, Karpoš district bulletin 345.
    for u in (3.4, 6.39, 9.42, 12.41, 29.3, 32.31, 35.28):
        x, z = front.at(u, 0, 10.52)[::2]
        if any(math.hypot(x - a, z - b) < 1.6 + r for a, b, r in occupied):
            continue
        if not area.contains(box(front, u - 1.11, u + 1.11, 10.07, 10.94)):
            continue
        y = w.th(x, z)
        for t in (u - 0.78, u + 0.78):
            q = [(9.96, -0.24), (9.96, 0.52), (10.1, 0.69), (10.74, 0.69), (10.9, 0.55), (10.9, -0.21)]
            for (d, a), (e, b) in zip(q, q[1:]):
                m.pipe(front.at(t, y + a, d), front.at(t, y + b, e), 0.048, 0.048, MOSS, n=7)
            m.pipe(front.at(t, y + 0.31, 10.26), front.at(t, y + 0.86, 10.14), 0.034, 0.034, MOSS, n=7)
        for v in (10.22, 10.36, 10.5, 10.64):
            front.bar(u - 0.89, u + 0.89, y + 0.44, y + 0.51, v, v + 0.118, WOOD)
        for v in (0.64, 0.77):
            front.bar(u - 0.89, u + 0.89, y + v, y + v + 0.109, 10.18, 10.22, WOOD)
        for t in (u - 0.62, u, u + 0.62):
            m.solid(*front.at(t, 0, 10.47)[::2], 0.32, y - 0.23, y + 0.85)
    for wall, u, dep in [
        (front, 15.11, 12),
        (front, 27.61, 12),
        (front, 38.17, 4.1),
        (tinex, 1.3, 3.2),
        (tinex, 22.69, 3.2),
        (hotelwall, -1, 3.31),
        (hotelwall, 5.66, 3.31),
        (kindergarten, 14.05, 4),
    ]:
        x, z = wall.at(u, 0, dep)[::2]
        if not area.contains(sh.Point(x, z).buffer(0.26)):
            continue
        if any(math.hypot(x - a, z - b) < s + 0.45 for a, b, s in occupied):
            continue
        y = w.th(x, z) + 0.04
        m.solid(x, z, 0.12, y - 0.1, y + 4.56)
        m.pipe((x, y - 0.1, z), (x, y + 4.0, z), 0.096, 0.069, MOSS, n=8)
        m.light += 1
        m.pipe((x, y + 4, z), (x, y + 4.51, z), 0.14, 0.33, (255, 239, 188), light=m.light, n=10)
        m.pipe((x, y + 4.51, z), (x, y + 4.65, z), 0.41, 0.18, SEAM, n=10)
        m.shine(x, y + 4.26, z)
    walk = sh.set_precision(area, 0.01)
    mat = MeshBuilder()
    inset = walk.buffer(-0.16, join_style=2)
    for slab, color in [(inset, (184, 181, 173)), (walk - inset, (132, 129, 124))]:
        for poly in polygons(slab, 0.05):
            t = triangles(poly, 1.5).reshape(-1, 3, 2)
            v = t[np.abs(np.linalg.det(t[:, 1:] - t[:, :1])) > 1e-4].reshape(-1, 2) - [m.cx, m.cz]
            if len(v):
                pos = np.column_stack([v[:, 0], np.full(len(v), paving.LIFT / 100), v[:, 1]])
                mat.add_mesh(pos, np.arange(len(v)).reshape(-1, 3), color, light=100)
    outline = [[list(rr.coords) for rr in (p.exterior, *p.interiors)] for p in polygons(walk)]
    ring = list(walk.envelope.exterior.coords)[:-1]
    print(
        "Court",
        walk.area,
        len(m.flags),
        "flags",
        len(m.lamps),
        "lamps",
        len(m.solids),
        "solids",
        walk.intersection(streets).area,
    )
    write_ultra_asset(
        mat,
        "osm_square_drama_paths",
        m.cx,
        m.cz,
        ring,
        out_root=out,
        elevation_mode="conform",
        extra={"pave": outline},
        **LABEL,
    )
    # Remove the discarded sofa obscuring the public lobby apron.
    hide = [dict(ring=list(sh.box(-1694.8, -557.14, -1693.13, -554.18).exterior.coords)[:-1], above=-0.1)]
    write_ultra_asset(
        m,
        "osm_square_drama_benches",
        m.cx,
        m.cz,
        ring,
        out_root=out,
        elevation_mode="absolute",
        lamps=m.lamps,
        extra=dict(solids=m.solids, hide=hide),
        **LABEL,
    )


def generate(out):
    w = site()
    plots = {k: Plot(w, k) for k in BLOCKS}
    for (k, p), draw in zip(plots.items(), (hotel, theatre, store, preschool)):
        code, label = BLOCKS[k]
        print(k, np.round(p.origin, 2), np.round((p.X, p.Z), 1))
        assert (
            math.dist(
                p.origin, {8656: (-1707, -528), 9830: (-1683, -575), 14508: (-1667, -649), 14672: (-1625, -640)}[k]
            )
            < 1.1
        )
        draw(p)
        write_ultra_asset(
            p.m,
            f"osm_{code}_{label}",
            p.m.cx,
            p.m.cz,
            p.q,
            out_root=out,
            freestanding=False,
            night_attr="_WINDOW_ID",
            extra=dict(noStairs=True, noSkirt=True, solids=p.m.solids),
            **LABEL,
        )
    landscape(out, w, plots)


if __name__ == "__main__":
    generate(Path(sys.argv[1]) if len(sys.argv) > 1 else Path("assets/buildings"))
