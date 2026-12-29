"""Serbia Boulevard towers, retail podium, car park and pedestrian aprons.

Run from the root with a baked city. OSM gives the four 136 m envelopes.
Dron2026 defines the tower shoulders, roof plant, skylights and vent hoods.
MARH's opening gallery and apartment listings 50126885 and 715618254935518206
show the V canopy, loggias, glazed slots and stepped penthouses. Bay widths,
rear doors and night lighting estimated. Original, unbranded mural geometry.
"""

import json, sys, pickle, math
from pathlib import Path
import numpy as np
import shapely as sh

sys.path[:0] = ["src", "tools"]
import geo, world, ultrabld, paving
from centar_facade import Building, Wall
from centar_ministries import walls
from centar_river import Part
from centar_ground import polygons, triangles
from square_kit import MeshBuilder, write_ultra_asset

IDS = [
    604418672,
    604418675,
    604418673,
    604418674,
    1289766262,
    1301560203,
    1350813125,
    1496142866,
    1496142867,
    1496142868,
]
DISTRICT = "Аеродром"
WHITE = (239, 237, 228)
PEARL = (205, 208, 206)
FRAME = (106, 117, 129)
BLUE = (46, 68, 95)
IRON = (48, 53, 61)
SILVER = (164, 170, 174)
PITCH = 3.12
LOBBY = 8
SHOULDER = LOBBY + 17 * PITCH
CROWN = LOBBY + 32 * PITCH


def cap(m, q, y, col):
    for tri in sh.get_parts(sh.constrained_delaunay_triangles(sh.Polygon(q))):
        m.face([(x, y, z) for x, z in list(tri.exterior.coords)[:3]], col, (0, 1, 0))


def rod(w, p, q, r, col):
    w.m.pipe(w.at(*p), w.at(*q), r, r, col, n=8, mat=1)


def glazing(w, a, b, lo, hi, cols, rows, lit=True):
    for i in range(cols):
        l = a + (b - a) * i / cols
        r = l + (b - a) / cols
        for j in range(rows):
            v = lo + (hi - lo) * j / rows
            w.quad(l, r, v, v + (hi - lo) / rows, -0.083, BLUE, mat=2, light=w.m.pane() if lit else 0)
        w.bar(l, l + 0.085, lo, hi, -0.09, 0.025, IRON, ends=False)
    for v in np.linspace(lo, hi, rows + 1):
        w.bar(a, b, v - 0.065, v + 0.04, -0.12, 0.05, IRON)


def lobby(w, W, base, door):
    x = w.L / 2
    glazing(w, 0, w.L, -1.55, LOBBY, max(1, round(w.L / 2.1)), 3)
    for u in np.linspace(0.11, w.L - 0.11, max(2, round(w.L / 5) + 1)):
        if door and abs(u - x) < 2.4:
            continue
        w.bar(u - 0.11, u + 0.11, -1.55, LOBBY, -0.12, 0.12, PEARL)
    w.bar(0, w.L, 7.36, 8.06, -0.13, 0.19, WHITE)
    if not door:
        return
    y = W.th(*w.at(x, 0, 0)[::2]) - base + 0.04
    for j in range(-2, 3):
        u = x + j * 1.12
        w.bar(u - 0.05, u + 0.05, y, y + 3.46, -0.1, 0.09, SILVER)
        if j in (-1, 1):
            for s in (-0.15, 0.15):
                rod(w, (u + s, y + 0.75, 0.12), (u + s, y + 1.79, 0.12), 0.036, PEARL)
    w.bar(x - 2.32, x + 2.32, y + 3.35, y + 3.53, -0.11, 0.1, IRON)
    w.bar(x - 4, x + 4, y + 3.67, y + 3.96, -0.13, 3.8, PEARL)
    w.bar(x - 4, x + 4, y + 3.76, y + 3.89, 3.78, 3.85, IRON)
    for s in [-1, 1]:
        u = x + s * 3.54
        rod(w, (u, y + 3.96, 3.58), (u, y + 5.73, 0), 0.054, FRAME)
        w.bar(u - 0.29, u + 0.29, y + 0.96, y + 1.77, 0.1, 0.24, IRON)
        for k in range(4):
            w.quad(u - 0.2, u + 0.2, y + 1.12 + 0.135 * k, y + 1.18 + 0.135 * k, 0.28, SILVER)
        w.bar(u - 0.8, u + 0.8, y + 3.59, y + 3.68, 2.77, 3.02, WHITE, light=w.m.pane())


def grid(w, a, b, lo, n, cols, rng, narrow=False):
    # Continuous setback for glass, with projecting slab edges and concrete fins.
    width = (b - a) / cols
    end = lo + PITCH * n
    jamb = min(0.48 if narrow else 0.31, 0.21 * width)
    for i in range(cols + 1):
        u = a + i * width
        w.bar(max(a, u - jamb), min(b, u + jamb), lo, end, -0.35, 0.04, WHITE, ends=True)
    for j in range(n):
        v = lo + j * PITCH
        w.bar(a, b, v, v + 0.92, -0.34, 0.005, WHITE)
        w.quad(a, b, v + 0.92, v + PITCH, -0.32, FRAME)
        for i in range(cols):
            l = a + i * width + jamb + 0.055
            r = a + (i + 1) * width - jamb - 0.055
            color = rng.choice([(53, 74, 96), (55, 68, 85), (71, 88, 102), (46, 62, 81)])
            w.quad(l, r, v + 1.02, v + PITCH - 0.1, -0.28, color, mat=2, light=w.m.pane())
            if width > 2.42:
                u = l + 0.62 * (r - l)
                w.quad(u - 0.042, u + 0.042, v + 0.96, v + PITCH - 0.04, -0.21, PEARL)
            if rng.random() < 0.14:
                w.quad(l, r, v + rng.uniform(1.43, 2.68), v + PITCH - 0.09, -0.18, (143, 150, 155))
    w.bar(a, b, end - 0.14, end, -0.36, 0.15, WHITE)


def loggias(w):
    # Paired bowed stacks hung above level 19, with cut-back glazing.
    for s in [-1, 1]:
        c = w.L / 2 + 6.84 * s
        for k in range(17, 32):
            v = LOBBY + k * PITCH
            for a, b in zip(np.linspace(-4.3, 4.3, 7)[:-1], np.linspace(-4.3, 4.3, 7)[1:]):

                def pt(u, h):
                    return w.at(c + u, v + h, 0.24 + 1.68 * (1 - (u / 4.3) ** 2))

                nx, nz = w.normal(c)
                for low, high, col in [(-0.29, 0.49, WHITE), (0.49, 1.08, (72, 94, 113)), (1.08, 1.16, PEARL)]:
                    w.m.face(
                        [pt(a, low), pt(b, low), pt(b, high), pt(a, high)],
                        col,
                        (nx, 0, nz),
                        mat=2 if low == 0.49 else 0,
                    )
                for h, up in [(-0.29, -1), (0.12, 1)]:
                    w.m.face([pt(a, h), pt(b, h), w.at(c + b, v + h), w.at(c + a, v + h)], PEARL, (0, up, 0))
                w.m.pipe(pt(a, 0.44), pt(a, 1.13), 0.032, 0.032, IRON, n=5, mat=1)


def tower_shape(ring, i):
    q = list(ring)
    if i == 0:
        q.pop(1)
    if i == 3:
        q = q[16:] + q[:16]
    return q


def tower(m, q, W, base, i):
    rng = np.random.default_rng(2026 + i)
    ws = list(walls(m, q))
    back = ws[0]
    L = back.L

    def at(u, d):
        return back.at(u, 0, -d)[::2]

    for j, w in enumerate(ws):
        lobby(w, W, base, j == 0)
        if j == 0:
            for a, b, n, cols in [
                (0, 6.45, 17, 2),
                (6.45, L / 2 - 3.5, 32, 6),
                (L / 2 + 3.5, L - 6.45, 32, 6),
                (L - 6.45, L, 17, 2),
            ]:
                grid(w, a, b, LOBBY, n, cols, rng)
            glazing(w, L / 2 - 3.5, L / 2 + 3.5, LOBBY, CROWN, 5, 32, False)
            for u in (L / 2 - 3.55, L / 2 + 3.55):
                w.bar(u - 0.29, u + 0.29, LOBBY, CROWN, -0.33, 0.68, WHITE)
        elif j in (1, 2, 16, 17):
            grid(w, 0, w.L, LOBBY, 17, 3 if j in (1, 17) else 2, rng, True)
        elif j in (3, 15):
            w.bar(0, w.L, LOBBY, CROWN, -0.36, 0.1, WHITE)
        else:
            grid(w, 0, w.L, LOBBY, 32, 8 if j == 9 else 1, rng)
            if j == 9:
                loggias(w)
    for a, b in [(0, 6.5), (L - 6.5, L)]:
        cap(m, [at(a, 0), at(b, 0), at(b, 10.5), at(a, 10.5)], SHOULDER, SILVER)
        u = 6.45 if a == 0 else L - 6.45
        side = Wall(m, at(u, 0), at(u, 10.55), at(a if a == 0 else b, 5))
        grid(side, 0, side.L, SHOULDER, 15, 3, rng, True)
    cap(m, [at(6.45, 0), at(L - 6.45, 0), *q[3:16]], CROWN, SILVER)
    # High rectangular spine with recessed glazed slots on both sides.
    outline = [
        at(x, z)
        for x, z in [
            (6.45, 0),
            (L - 6.45, 0),
            (L - 6.45, 10.55),
            (L - 10, 10.55),
            (L - 16, 10.55),
            (L - 16, 21.3),
            (16, 21.3),
            (16, 10.55),
            (10, 10.55),
            (6.45, 10.55),
        ]
    ]
    for j, w in enumerate(walls(m, outline)):
        if j in (2, 8):
            w.bar(0, w.L, CROWN, CROWN + 8 * PITCH, -0.27, 0.07, WHITE)
        elif j in (3, 7):
            glazing(w, 0, w.L, CROWN, CROWN + 8 * PITCH, 5, 8, False)
        elif j == 5:
            glazing(w, 0, w.L, CROWN, CROWN + 8 * PITCH, 14, 8)
            for k in range(9):
                h = CROWN + k * PITCH
                w.bar(0, w.L, h - 0.13, h + 0.85, -0.13, 0.33, WHITE)
            for u in [0, w.L / 2, w.L]:
                w.bar(u - 0.32, u + 0.32, CROWN, CROWN + 8 * PITCH, -0.16, 0.41, WHITE)
        else:
            grid(w, 0, w.L, CROWN, 8, max(2, round(w.L / 3.2)), rng, True)
        w.bar(0, w.L, 133.12, 134.18, -0.34, 0.15, WHITE)
    cap(m, outline, 133.43, FRAME)
    back.bar(20, L - 20, 133.39, 135.88, -14, -4, PEARL)
    for u in np.arange(21, L - 20, 1.3):
        back.quad(u, u + 0.77, 134, 135.39, -3.93, IRON)
    for u in [15, 39]:
        rod(back, (u, 133.39, -5), (u, 135.82, -5), 0.084, IRON)
        rod(back, (u - 2.3, 135.63, -5), (u + 2.3, 135.63, -5), 0.075, WHITE)


def artwork(w, a, b, lo, hi, seed):
    # Geometric panels in the observed palette. Separate layers for the arcs.
    palette = [(235, 102, 65), (242, 185, 93), (94, 183, 161), (19, 92, 98), (234, 226, 205), (33, 46, 57)]
    count = max(1, round((b - a) / 4.3))
    for i in range(count):
        left = a + i * (b - a) / count
        right = left + (b - a) / count
        ix = (i + seed) % 6
        w.quad(left, right, lo, hi, 0.08, palette[ix])
        h = hi - lo
        for j in range(2 if h > 5 else 1):
            cx = (left + right) / 2
            cy = lo + h * (0.29 + 0.43 * j if h > 5 else 0.5)
            r = min(0.46 * (right - left), 0.217 * h if h > 5 else 0.39 * h)
            if r < 0.08:
                continue
            color = palette[(ix + 2 + j) % 6]
            angles = np.linspace(0, math.tau if (ix + j) % 3 else math.pi, 17) + (ix % 4) * math.pi / 2
            w.prism([(cx + r * math.cos(v), cy + r * math.sin(v)) for v in angles[:-1]], 0.084, 0.13, color)
            if ix % 2:
                w.prism(
                    [
                        (cx + r * 0.39 * math.cos(v), cy + r * 0.39 * math.sin(v))
                        for v in np.arange(10) * math.tau / 10
                    ],
                    0.131,
                    0.176,
                    palette[(ix + 4) % 6],
                )


def mall(m, q, door=None):
    roof = 18.6
    for j, w in enumerate(walls(m, q)):
        L = w.L
        if j == 4 and door is not None:
            for a,b in [(0,door-1.86),(door+1.86,L)]:
                glazing(w,a,b,-1.4,3.2,max(1,round((b-a)/1.53)),1)
            glazing(w,0,L,3.2,roof,round(L/1.53),5)
        elif j in (3, 4):
            glazing(w, 0, L, -1.4, roof, round(L / 1.53), 6)
            for u in np.arange(0.1, L, 1.8):
                w.bar(u, u + 0.06, -1.4, roof, -0.11, 0.1, FRAME)
            for u in np.arange(1, L, 2.4):
                w.bar(u - 0.055, u + 0.055, -0.5, 4.2, -0.08, 0.24, PEARL)
            w.bar(0, L, 4.12, 4.4, -0.14, 0.28, IRON)
        elif j == 13:
            glazing(w, 0, L, -1.4, roof, round(L / 2.1), 6)
            for u in np.arange(0.12, L, 5.1):
                w.bar(u - 0.12, u + 0.12, -1.4, roof, -0.25, 0.19, PEARL)
        else:
            w.quad(0, L, -1.4, 3.8, 0, IRON)
            for u in np.arange(0.11, L, 2):
                w.quad(u - 0.024, u + 0.024, -1.4, 3.8, 0.044, FRAME)
            artwork(w, 0, L, 3.8, 13.3, j + 3)
            glazing(w, 0, L, 13.3, 15.95, max(1, round(L / 1.62)), 1)
            artwork(w, 0, L, 15.95, roof, j)
            if j == 9:
                w.bar(L - 35, L - 9, 8.1, 10.8, 0.09, 0.26, IRON)
                for u in np.arange(L - 34, L - 9, 6.1):
                    w.bar(u, u + 0.48, 8.1, 10.8, 0.24, 0.4, PEARL)
                rod(w, (L - 35, 8.92, 0.47), (L - 9, 8.92, 0.47), 0.064, SILVER)
            if L > 8:
                for u in np.arange(1, L - 4, 28):
                    for ofs, r, c in [(0, 0.38, IRON), (0.14, 0.28, PEARL)]:
                        rod(w, (u, 0.1, 0.36 + ofs), (u + 3.45, roof, 0.36 + ofs), r, c)
        w.bar(0, L, roof, roof + 0.44, -0.3, 0.24, PEARL)
    cap(m, q, roof, SILVER)
    w = list(walls(m, q))[13]
    for x, a, b in [(25, 13, 7), (73, 28, 12), (107, 10, 9)]:
        w.bar(x - a / 2, x + a / 2, roof - 0.11, roof + 0.7, -24 - b / 2, -24 + b / 2, PEARL)
        for k in range(round(a / 1.4)):
            u = x - a / 2 + k * a / round(a / 1.4)
            for v in np.arange(-24 - b / 2, -24 + b / 2 - 0.05, 1.5):
                w.bar(
                    u + 0.06,
                    u + a / round(a / 1.4) - 0.06,
                    roof + 0.62,
                    roof + 0.84,
                    v + 0.05,
                    min(v + 1.44, -24 + b / 2),
                    BLUE,
                    mat=2,
                )
    for x in [9, 20, 36, 45, 91, 105, 125, 133]:
        w.bar(x - 3, x + 3, roof - 0.1, roof + 2.25, -10, -4, PEARL)
        for u in [x - 1.42, x + 1.42]:
            rod(w, (u, roof + 2.18, -7), (u, roof + 2.48, -7), 1.09, IRON)
            rod(w, (u, roof + 2.44, -7), (u, roof + 2.51, -7), 0.38, SILVER)


def canopy(m, q, mallq):
    # The OSM roof was clipped to a sliver when baking. Reopen its ground
    # collision ring and support the full overhang with the two visible Vs.
    w = Wall(m, mallq[3], mallq[5], q[0])
    x = w.L / 2
    w.bar(x - 14, x + 14, 5.78, 6.53, -0.38, 6.45, PEARL)
    w.bar(x - 14, x + 14, 6.29, 6.52, 6.41, 6.6, (62, 153, 130))
    for u in [x - 6.1, x + 6.1]:
        for s in [-1, 1]:
            rod(w, (u, -0.28, 4.34), (u + s * 4.64, 5.86, 4.34), 0.205, WHITE)
            for d in np.arange(0, 2.05, 0.21):
                px, y, pz = w.at(u + s * d, d * 1.32 - 0.28, 4.34)
                m.solid(px, pz, 0.21, y - 0.18, y + 0.31)
    for u in np.linspace(x - 13, x + 13, 11):
        w.bar(u - 0.23, u + 0.23, 5.67, 5.8, 4.81, 5.09, WHITE, light=m.pane())
    return [list(sh.Polygon(q).buffer(0.6).envelope.exterior.coords)[:-1]]


def hood(m, q):
    p = sh.Polygon(q).minimum_rotated_rectangle
    r = list(p.exterior.coords)[:-1]
    w = max(walls(m, r), key=lambda a: a.L)
    depth = p.area / w.L
    w.bar(0, w.L, -1.3, 1.22, -depth, 0, IRON)
    for v in np.arange(1.3, 2.46, 0.17):
        for d in [0, -depth]:
            rod(w, (0, v, d), (w.L, v, d), 0.048, SILVER)
    for u in np.linspace(0.05, w.L - 0.05, round(w.L / 1.53) + 1):
        for d in [0, -depth]:
            rod(w, (u, 1.19, d), (u, 2.48, d), 0.067, FRAME)
    for k in range(10):

        def arc(u, j):
            a = j * math.pi / 10
            return w.at(u, 2.47 + 1.33 * math.sin(a), depth * 0.5 * (math.cos(a) - 1))

        m.face([arc(0, k), arc(w.L, k), arc(w.L, k + 1), arc(0, k + 1)], FRAME, (0, 1, 0))
        for u in np.linspace(0.02, w.L - 0.02, round(w.L / 1.53) + 1):
            m.pipe(arc(u, k), arc(u, k + 1), 0.059, 0.059, SILVER, n=6, mat=1)


def garage(m, q):
    cap(m, q, 12.7, (139, 139, 135))
    for j, w in enumerate(walls(m, q)):
        n = round(w.L / 6)
        w.quad(0, w.L, -1.55, 12.68, -0.44, (35, 38, 39))
        for u in np.linspace(0.25, w.L - 0.25, n + 1):
            w.bar(u - 0.23, u + 0.23, -1.55, 13.53, -0.48, -0.02, STONE)
        for k in range(5):
            h = k * 3.18
            w.bar(0, w.L, h - 0.32 if k else -1.55, h + 0.85, -0.54, 0.06, STONE)
            if k < 4:
                for v in [h + 1.08, h + 1.35]:
                    rod(w, (0, v, 0.04), (w.L, v, 0.04), 0.038, FRAME)
                for u in np.arange(0.2, w.L, 1.54):
                    w.quad(u, u + 0.058, h + 0.86, h + 1.4, 0.046, FRAME)


STONE = (178, 174, 164)


def site(W, rings):
    fixtures = Part(3130, 1900)
    lamps = []
    pads = []
    for i, q in enumerate(rings[:6]):
        pads.append(sh.Polygon(q).buffer(6 if i != 4 else 8.6, join_style=2))
        if i < 4:
            w = next(walls(fixtures, tower_shape(q, i)))
            pads.append(sh.LineString([w.at(w.L / 2, 0, d)[::2] for d in (0, 15)]).buffer(3.2))
    # Aerial shows glazed link roofs between A/B and B/C.
    for a, b, depth in [((3070, 1896), (3088, 1898), 8), ((3165, 1894), (3163, 1915), 10)]:
        w = Wall(fixtures, a, b, (3102, 1840))
        y = -4.1
        w.bar(0, w.L, y - 0.34, y, -depth / 2, depth / 2, SILVER)
        for k in range(1, round(w.L)):
            w.bar(k - 0.91, k - 0.06, y - 0.05, y + 0.14, -depth / 2 + 0.24, depth / 2 - 0.24, BLUE, mat=2)
        for x in [0.36, w.L - 0.36]:
            for depth0 in [-depth / 2 + 0.4, depth / 2 - 0.4]:
                px, pz = w.at(x, 0, depth0)[::2]
                rod(w, (x, W.th(px, pz) - 0.15, depth0), (x, y, depth0), 0.26, PEARL)
                fixtures.solid(px, pz, 0.26, W.th(px, pz) - 0.2, y)
                pads.append(sh.Point(px, pz).buffer(3))
    area = sh.union_all(pads)
    # Preserve the cached road and sidewalk cells verbatim.
    x0, z0, x1, z1 = area.bounds
    cells = [
        (x / 2, z / 2)
        for x in range(int(x0 * 2), int(x1 * 2) + 1)
        for z in range(int(z0 * 2), int(z1 * 2) + 1)
        if W._road_surface_height(x / 2 + 0.25, z / 2 + 0.25)
    ]
    if cells:
        xx, zz = np.array(cells).T
        area -= sh.coverage_union_all(sh.box(xx, zz, xx + 0.5, zz + 0.5))
    for b in W.buildings:
        x, z = b["ring"][0]
        if x0 - 120 < x < x1 + 120 and z0 - 120 < z < z1 + 120:
            area -= sh.Polygon(b["ring"]).buffer(0)

    area = area.union(sh.Polygon(rings[6]))
    for i, q in enumerate(rings[:5]):
        ws = list(walls(fixtures, tower_shape(q, i) if i < 4 else q))
        front = ws[0] if i < 4 else Wall(fixtures, q[3], q[5], rings[6][0])
        for sign in (-1, 1):
            for off in [5, 13, 22] if i < 4 else [16, 20]:
                px, pz = front.at(front.L / 2 + sign * off, 0, 3.8)[::2]
                if not area.contains(sh.Point(px, pz).buffer(0.48)) or W._road_surface_height(px, pz):
                    continue
                y = W.th(px, pz) + paving.LIFT / 100
                fixtures.solid(px, pz, 0.14, y - 0.14, y + 3.86)
                lamps.append((px, pz, y + 3.81 - 6.5))
                fixtures.light += 1
                shape = [
                    (-0.11, 0.16),
                    (0.32, 0.16),
                    (0.45, 0.084),
                    (3.62, 0.061),
                    (3.69, 0.24),
                    (3.94, 0.26),
                    (4.03, 0.31),
                    (4.07, 0.04),
                ]
                for (lo, r), (hi, t) in zip(shape, shape[1:]):
                    fixtures.pipe(
                        (px, y + lo, pz),
                        (px, y + hi, pz),
                        r,
                        t,
                        WHITE if lo == 3.69 else IRON,
                        n=10,
                        mat=int(lo != 3.69),
                        light=fixtures.light if lo == 3.69 else 0,
                        cap0=False,
                        cap1=hi == 4.07,
                    )
    for idx in [9, 5, 11]:
        w = list(walls(fixtures, rings[4]))[idx]
        for u in np.arange(2, w.L - 1, 2.7):
            x, z = w.at(u, 0, 5.32)[::2]
            if not area.contains(sh.Point(x, z).buffer(0.25)) or W._road_surface_height(x, z):
                continue
            y = W.th(x, z)
            fixtures.solid(x, z, 0.095, y - 0.1, y + 0.91)
            for k, (lo, hi) in enumerate(zip([-0.07, 0.55, 0.63, 0.74, 0.83], [0.55, 0.63, 0.74, 0.83, 0.94])):
                rod(w, (u, y + lo, 5.32), (u, y + hi, 5.32), 0.077, WHITE if k % 2 else (203, 71, 41))
    for x, z, r, _ in W.trees:
        if x0 - 4 < x < x1 + 4 and z0 - 4 < z < z1 + 4:
            area = area - sh.Point(x, z).buffer(max(0.52, r * 0.61), quad_segs=6)
    area = sh.set_precision(area, 0.01)
    ring = list(area.envelope.exterior.coords)[:-1]
    m = MeshBuilder()
    core = area.buffer(-0.19, join_style=2)
    for part, col in [(core, (179, 172, 156)), (area - core, (122, 119, 111))]:
        for poly in polygons(part, 0.001):
            t = triangles(poly, 1.55).reshape(-1, 2)
            v = np.column_stack([t[:, 0] - fixtures.cx, np.full(len(t), paving.LIFT / 100), t[:, 1] - fixtures.cz])
            m.add_mesh(v, np.arange(len(t)).reshape(-1, 3), col, light=140)
    outline = [[list(r.coords) for r in (p.exterior, *p.interiors)] for p in polygons(area)]
    write_ultra_asset(
        m,
        "osm_square_sky_walk",
        fixtures.cx,
        fixtures.cz,
        ring,
        address="Пешачка патека",
        district=DISTRICT,
        status="Istok paving",
        elevation_mode="conform",
        extra={"pave": outline},
    )
    write_ultra_asset(
        fixtures,
        "osm_sky_court",
        fixtures.cx,
        fixtures.cz,
        ring,
        address="Настрешници и светилки",
        district=DISTRICT,
        status="Istok furniture",
        elevation_mode="absolute",
        lamps=lamps,
        extra={"solids": fixtures.solids},
    )


def generate():
    W = world.World.__new__(world.World)
    for k in ("meta", "terrain", "props", "buildings", "chunks", "surf", "roads"):
        with open("data/cache/world/" + k + ".pkl", "rb") as f:
            vars(W).update(pickle.load(f))
    W._load_terrain()
    data = json.loads(Path("data/osm/buildings.json").read_text(encoding="utf8"))
    sites = [
        (e["id"], dict(ring=[geo.project(p["lat"], p["lon"]) for p in e["geometry"][:-1]]))
        for e in data["elements"]
        if e["id"] in IDS
    ]
    matches = {i: index for i, _, index, _, _, _ in ultrabld._matches(W, sites)}
    assert matches.keys() == set(IDS)
    W._road_surface_cache = {}
    W._rs_last = (None, None)

    rings = [list(W.buildings[matches[i]]["ring"]) for i in IDS]
    for i, (osm, q) in enumerate(zip(IDS, rings)):
        m = Building(q)
        base = float(W.th_v(*np.array(q).T).mean())
        extra = {"noSkirt": True, "noStairs": True, "solids": m.solids}
        if i < 4:
            # A has a mid-edge kink in the baked ring, 33 cm in front of the straight lobby.
            if i == 0:
                extra["walls"] = tower_shape(q, i)
            tower(m, tower_shape(q, i), W, base, i)
        elif i == 4:
            mall(m, q)
        elif i == 5:
            garage(m, q)
        elif i == 6:
            extra["gates"] = canopy(m, q, rings[4])
        else:
            hood(m, q)
        address = "Булевар Србија " + str([20, 22, 24, 28][i]) if i < 4 else "Булевар Србија"
        write_ultra_asset(
            m,
            f"osm_{osm}_Sky",
            m.cx,
            m.cz,
            q,
            address=address,
            district=DISTRICT,
            status="Istok Sky",
            freestanding=False,
            extra=extra,
            night_attr="_WINDOW_ID",
        )
    site(W, rings)


if __name__ == "__main__":
    generate()
    from istok_retail import cevahir, load, CEV
    w, rings = load([CEV])
    cevahir(w, rings[CEV])
