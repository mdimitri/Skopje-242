"""Biser mall on Jane Sandanski. Run from the game root with a baked city.
The municipal aerial fixes the roof, axis and stair position. Two street
photographs (Top Rated and Pazar3) show the curved glass and the open
gallery. The internal arcade follows the game's GTC shop conventions.
"""

import importlib.util
import json
import math
import pickle
import random
import sys
from pathlib import Path
from types import SimpleNamespace
import numpy as np
import shapely as sh

sys.path[:0] = ["src", "tools"]
import geo, world, ultrabld
from centar_facade import Building
from centar_ministries import walls
from square_kit import write_ultra_asset

OSM = 189887862
NAME = "osm_189887862_Retail_centre_189887862"
DISTRICT = "Аеродром"
ORIGIN = (3129.33498968, 1348.6268484)
BASIS = np.array([[0.8, 0.6], [-0.6, 0.8]])
FLOORS = (-7.33, -3.13)
CEILS = (-3.48, 0.46)
IRON = (64, 65, 68)
RED = (165, 48, 54)
STONE = (187, 183, 170)
WHITE = (230, 227, 217)
RUST = (168, 88, 74)
GLASS = (57, 87, 105)


def project(x, z):
    return tuple(ORIGIN + np.array((x, z)) @ BASIS)


def ring(p):
    return [[round(v, 3) for v in project(x, z)] for x, z in list(p.exterior.coords)[:-1]]


def shop_kit():
    # Bind an independent copy of the GTC drawing helpers to this hall.
    spec = importlib.util.spec_from_file_location("biser_shops", Path("tools/centar_gtc_inside.py"))
    kit = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(kit)
    kit.plan = SimpleNamespace(C=ORIGIN, CA=0.8, SA=0.6, to_world=project)
    kit.FLOORS = FLOORS + (CEILS[1] + 0.35,)
    kit.CEILS = CEILS

    class Room(kit.Room):
        def add_mesh(self, verts, tris, col, mat=0, light=0, normals=None):
            # Some curved goods provide outward normals and reverse indices.
            if normals is not None:
                tris = np.array(tris, copy=True)
                p = np.asarray(verts)[tris]
                wrong = (np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]) * np.asarray(normals)[tris[:, 0]]).sum(
                    1
                ) < 0
                tris[wrong] = tris[wrong, ::-1]
            return super().add_mesh(verts, tris, col, mat, light, normals)

    kit.Room = Room
    return kit


def roof(m, area, y, col):
    for tri in sh.get_parts(sh.constrained_delaunay_triangles(area)):
        m.face([(x, y, z) for x, z in ring(tri)], col, (0, 1, 0), mat=1)


def shell(q, base, footprint):
    m = Building(q)
    # Open only the forecourt gallery and the rear doors. The rest of
    # the OSM perimeter remains in the game's normal city wall mesh.
    front = sh.box(-14.18, -0.7, 12.18, 1)
    rear = sh.box(0.44, 44, 8.56, 47)
    H = 5.96 - base
    gallery = 0.46 - base
    y0, y1 = [f - base for f in FLOORS]
    for j, w in enumerate(walls(m, q)):
        L = w.L
        if j <= 9 or j == 22:
            w.bar(0, L, gallery - 0.17, gallery, -0.15, 0.22, IRON)
            count = max(1, round(L / 1.29))
            for k in range(count):
                a = k * L / count
                b = (k + 1) * L / count
                for level in range(3):
                    y = gallery + level * (H - gallery) / 3
                    w.quad(a, b, y, y + (H - gallery) / 3, 0.01, GLASS, mat=2, light=m.pane() if k % 4 == 1 else 0)
                    w.quad(a, b, y, y + 0.056, 0.069, IRON)
                w.bar(a, a + 0.055, gallery, H, 0, 0.108, IRON, ends=False)
            w.bar(0, L, H, H + 0.19, -0.22, 0.19, IRON)
        else:
            w.quad(0, L, gallery, H, 0, (196, 188, 171))
            for k in np.arange(1, L - 1, 2.4):
                w.quad(k - 0.66, k + 0.66, gallery + 0.88, gallery + 3.69, 0.06, IRON)
                w.quad(k - 0.58, k + 0.58, gallery + 0.95, gallery + 3.6, 0.13, GLASS, mat=2, light=m.pane())
            w.bar(0, L, H, H + 0.19, -0.24, 0.18, STONE)
        a, b = np.array([q[j], q[(j + 1) % len(q)]]) - ORIGIN
        line = sh.LineString([a @ BASIS.T, b @ BASIS.T])
        for seg in sh.get_parts(line - front - rear):
            if seg.length < 0.05:
                continue
            u, v = sorted(line.project(sh.Point(c)) for c in seg.coords)
            for level, y in enumerate([y0, y1]):
                hi = gallery - 0.19 if level else y1 - 0.25
                lo = y if level else -2.2
                n = max(1, round((v - u) / 2.75))
                for i in range(n):
                    t = u + i * (v - u) / n
                    e = u + (i + 1) * (v - u) / n
                    w.quad(t, e, lo, hi, 0, GLASS, mat=2, light=m.pane())
                    w.bar(t, t + 0.12, lo, hi, -0.05, 0.11, IRON, ends=False)
                    w.quad(t, e, hi - 0.71, hi - 0.64, 0.14, IRON)
                w.bar(u, v, hi, hi + (0.19 if level else 0.25), -0.14, 0.22, RED if not level else IRON)
                if j == 14:
                    w.m.face(
                        [w.at(t, h, -0.16) for t, h in [(u, lo), (v, lo), (v, hi), (u, hi)]],
                        STONE,
                        [-w.n[0], 0, -w.n[1]],
                    )
    stripe = footprint & sh.box(-30, 0.32, 30, 12.4)
    sky = sh.box(-7.7, 15.2, 1.9, 28.8)
    roof(m, footprint - stripe - sky, H, (143, 143, 130))
    roof(m, stripe, H, RUST)
    roof(m, sky, H, (99, 124, 134))
    for k in np.arange(-29.8, 29.8, 1.18):
        for a, b in [(k, k + 0.054)]:
            if stripe.contains(sh.Point(k, 5)):
                roof(m, sh.box(a, 0.5, b, 12.16), H + 0.039, (119, 67, 61))
    for x in np.linspace(-7.7, 1.84, 8):
        roof(m, sh.box(x, 15.2, x + 0.06, 28.8), H + 0.054, IRON)
    for z in np.linspace(15.23, 28.68, 15):
        roof(m, sh.box(-7.7, z, 1.9, z + 0.073), H + 0.1, IRON)
    for x in [-23, -14, -4, 6, 16, 25]:
        a, b = project(x, 6)
        m.pipe((a, H, b), (a, H + 0.81, b), 0.21, 0.19, IRON, n=9)
        m.pipe((a, H + 0.81, b), (a, H + 0.98, b), 0.33, 0.33, STONE, n=9)
    write_ultra_asset(
        m,
        NAME,
        m.cx,
        m.cz,
        q,
        address="Јане Сандански",
        district=DISTRICT,
        status="Aerodrom retail",
        freestanding=False,
        night_attr="_WINDOW_ID",
        extra={"noStairs": True, "noSkirt": True, "gates": [ring(front), ring(rear)]},
    )


def shops(k):
    kinds = ["books", "clothes", "shoes", "pharmacy", "cafe", "jewels", "phones", "bakery", "sport", "barber"]
    for level in range(2):
        rows = [(x, 1.1 + 8 * i, (0, 1), (s, 0), 8, 7.6) for x, s in [(-14, -1), (12, 1)] for i in range(4)]
        rows.extend([(-13.95, 8, (1, 0), (0, -1), 5.28, 6.2), (3.1, 8, (1, 0), (0, -1), 8.83, 6.2)])
        for i, row in enumerate(rows):
            kind = kinds[(i + level * 4) % len(kinds)]
            yield (level, *row, kind, k.KINDS[kind][0][0])


def line(m, x1, z1, x2, z2, y, h, r=0.086):
    for t in np.linspace(0, 1, max(2, math.ceil(math.hypot(x2 - x1, z2 - z1) / 0.32) + 1)):
        m.solid(*project(x1 + t * (x2 - x1), z1 + t * (z2 - z1)), r, y, y + h)


def rail(m, x, z, b, c, y, red=False):
    L = math.hypot(b - x, c - z)
    col = RED if red else IRON

    def at(t, h):
        u, v = project(x + t * (b - x), z + t * (c - z))
        return u, y + h, v

    for h in (0.13, 1.06):
        m.pipe(at(0, h), at(1, h), 0.042, 0.042, col, n=6, light=1)
    for i, t in enumerate(np.linspace(0, 1, round(L / 0.24) + 1)):
        r = 0.044 if i % 7 == 0 else 0.019
        m.pipe(at(t, 0.1 if i % 7 else 0), at(t, 1.06), r, r, col, n=5, light=1)
    line(m, x, z, b, c, y, 1.08, 0.056)


def stairs(m, f, x, start, end, lo, hi, width, count, outer=False):
    # Horizontal treads are the collision surfaces. The solids on the
    # sloped sides prevent shortcuts from the lower gallery.
    bounds = np.linspace(start, end, count + 1)
    bounds[count // 2 :] += 0.48
    bounds[count // 2 + 1 :] = np.linspace(bounds[count // 2], end, count // 2 + 1)[1:]
    for i, (z, b) in enumerate(zip(bounds, bounds[1:])):
        y = lo + (hi - lo) * (i + 1) / count
        half = width / 2
        if outer and i < 4:
            half += (4 - i) * 0.19
        f.box(x - half, x + half, lo - 0.28, y, z, b, STONE, "b")
        f.box(x - half, x + half, y - 0.068, y - 0.015, z - 0.032, z, (135, 136, 135), "tb")
        for sign in (-1, 1):
            u = x + sign * (width / 2 - 0.06)
            if outer:
                f.box(u - 0.127, u + 0.127, y, y + 0.79, z, b, WHITE, "b")
            else:
                f.box(u - 0.038, u + 0.038, y, y + 0.98, z + 0.13, z + 0.21, IRON, "tb")
            line(m, u, z, u, b, lo - 0.18, y - lo + 1.18, 0.103 if outer else 0.054)
    for sign in (-1, 1):
        a, b = project(x + sign * (width / 2 - 0.06), start)
        c, d = project(x + sign * (width / 2 - 0.06), end)
        m.pipe((a, lo + 1.03, b), (c, hi + 1.03, d), 0.071, 0.071, RED, n=8, light=1)


def room_walls(m, k, level):
    y = FLOORS[level]
    top = CEILS[level]
    for a, z, b, c in [
        (-14, 0.12, -14, 1.1),
        (12, 0.12, 12, 1.1),
        (-14, 33.1, 0.5, 33.1),
        (8.5, 33.1, 12, 33.1),
        (0.5, 33.1, 0.5, 45.68),
        (8.5, 33.1, 8.5, 45.48),
        (-14, 0.12, -8.67, 0.12),
        (3.1, 0.12, 12, 0.12),
    ]:
        length = math.hypot(b - a, c - z)
        direction = ((b - a) / length, (c - z) / length)
        wall = k.Front(m, a, z, direction, (-direction[1], direction[0]), y)
        if z == 0.12 and c == 0.12:
            wall.box(0, length, 0, top - y, -0.08, 0.08, GLASS, "tb", mat=2)
            for u in np.arange(0.05, length, 1.41):
                wall.box(u, u + 0.08, 0, top - y, -0.134, 0.14, IRON, "tb")
        else:
            wall.box(0, length, 0, top - y, -0.08, 0.08, STONE, "tb")
        line(m, a, z, b, c, y, top - y)
    if level:
        f = k.Front(m, 0, 0, (1, 0), (0, 1), y)
        f.box(0.45, 8.6, 0, top - y, 45.35, 45.53, GLASS, "tb", mat=2)
        line(m, 0.5, 45.42, 8.5, 45.42, y, top - y)


def split_stair(m, f):
    """The broad marble stair lands between two shorter transverse flights."""
    y, top = FLOORS
    landing = y + 2.8
    for i in range(16):
        z = 19 + i * 0.46
        h = y + (i + 1) * 0.175
        half = 1.65 + max(0, 3 - i) * 0.18
        f.box(-1 - half, -1 + half, y - 0.1, h, z, z + 0.46, WHITE, "b")
        f.box(-1 - half, -1 + half, h - 0.064, h - 0.028, z - 0.035, z, (129, 123, 119), "tb")
        for a in [-2.64, 0.64]:
            f.box(a - 0.022, a + 0.022, h, h + 1, z + 0.13, z + 0.18, RED, "tb")
            line(m, a, z, a, z + 0.46, y, h - y + 1, 0.055)
    f.box(-2.65, 0.65, y - 0.1, landing, 26.36, 29, STONE)
    line(m, -2.65, 29, 0.65, 29, y, landing - y)
    rail(m, -2.65, 29, 0.65, 29, landing, True)
    for sign, edge, outer in [(-1, -2.65, -8), (1, 0.65, 5.6)]:
        f.box(edge - 0.2, edge + 0.2, y, y + 1.57, 20.05, 20.55, STONE)
        x, z = project(edge, 20.29)
        m.ball((x, y + 1.74, z), (0, 1, 0), 0.176, 0.176, 0.176, WHITE, st=6, sl=10, light=1)
        a, b = project(edge, 20.47)
        c, d = project(edge, 26.36)
        m.pipe((a, y + 1.59, b), (c, landing + 1, d), 0.048, 0.048, RED, n=8, light=1)
        for i in range(8):
            left, right = sorted([edge + (outer - edge) * i / 8, edge + (outer - edge) * (i + 1) / 8])
            h = landing + (i + 1) * (top - landing) / 8
            f.box(left, right, h - 0.43, h, 26.36, 29, STONE)
            for t in (26.4, 28.96):
                for a in (left + 0.11, right - 0.11):
                    f.box(a - 0.024, a + 0.024, h, h + 1, t - 0.024, t + 0.024, RED, "tb")
                line(m, left, t, right, t, h - 0.45, 1.51, 0.055)
        for t in (26.4, 28.96):
            a, b = project(edge, t)
            c, d = project(outer, t)
            m.pipe((a, landing + 1, b), (c, top + 1, d), 0.048, 0.048, RED, n=8, light=1)


def gallery(m, k, f):
    for y, ceiling in zip(FLOORS, CEILS):
        for a in [-8.35, 5.95]:
            for n in (15, 20.4, 25.9):
                x, z = project(a, n)
                m.pipe((x, y, z), (x, ceiling, z), 0.31, 0.31, (196, 172, 140), n=14, light=1)
                m.solid(x, z, 0.31, y, ceiling)
                f.box(a - 0.46, a + 0.46, ceiling - 0.31, ceiling, n - 0.46, n + 0.46, (200, 184, 157), "t")
        for a in [-13.48, 11.44]:
            for n in (9.1, 17.1, 25.1):
                f.box(a - 0.46, a + 0.46, ceiling - 0.74, ceiling - 0.11, n - 0.18, n + 0.18, (218, 213, 201))
                for v in [-1, 1]:
                    x, z = project(a - 0.12, n + 0.185 * v)
                    m.pipe(
                        (x, ceiling - 0.45, z),
                        (x + 0.023 * v, ceiling - 0.45, z - 0.03 * v),
                        0.228,
                        0.228,
                        IRON,
                        n=14,
                        light=1,
                    )
                for i in range(6):
                    x = a - 0.33 + i * 0.084
                    f.box(x, x + 0.016, ceiling - 0.68, ceiling - 0.21, n - 0.23, n + 0.23, STONE)
    split_stair(m, f)


def inside(q, W, footprint):
    k = shop_kit()
    m = k.Room(0)
    f = k.Front(m, 0, 0, (1, 0), (0, 1), 0)
    ground, upper = FLOORS
    area = sh.union_all([sh.box(-14, -0.11, 12, 33.1), sh.box(0.5, 33.1, 8.5, 45.68)])
    opening = sh.box(-8, 15, 5.6, 29)
    skylight = sh.box(-7.7, 15.2, 1.9, 28.8)
    rooms, lanes, sold = [], [], []
    all_stores = list(shops(k))
    for level, y in enumerate(FLOORS):
        walk = area if level == 0 else area - opening
        retail = []
        for s in all_stores:
            lv, a, n, along, inward, width, depth, kind, name = s
            if lv != level:
                continue
            local = k.Front(m, a, n, along, inward, y)

            def pt(u, d):
                return np.array(local.at(u, 0, d))[[0, 2]]

            points = [pt(u, d) for u, d in [(0, 0), (width, 0), (width, depth), (0, depth)]]
            retail.append(sh.Polygon(points))
            for p, r in zip(points, points[1:]):
                line(m, *p, *r, y, CEILS[level] - y)
            k.store(m, s)
            x, z, h, at, seats = k.stand(s, 0)
            sold.append(
                dict(
                    x=x, z=z, y=y, h=round(h, 3), kind=kind, name=name, seller=k.KINDS[kind][4], at=at, seats=seats
                )
            )
        shops_area = sh.union_all(retail)
        footprint_level = sh.union_all([walk, shops_area])
        rooms.append(
            [ring(sh.Polygon(r)) for p in sh.get_parts(footprint_level) for r in (p.exterior, *p.interiors)]
        )
        lanes.append([(*project(u, v), y) for u, v in [(-11.1, 10.8), (-11.1, 31.1), (9.0, 31.1), (9.0, 10.8)]])
        walk -= shops_area
        if not level:
            trim = (sh.box(-6.48, 12.05, 4.52, 18.86) - sh.box(-5.94, 12.59, 3.98, 18.32)) | (
                sh.box(-6.48, 20, 4.52, 28.75) - sh.box(-5.94, 20.54, 3.98, 28.21)
            )
            m.plate(trim, y, (70, 70, 72))
            walk -= trim
        for a in range(-14, 12, 2):
            for z in range(-1, 46, 2):
                block = walk & sh.box(a, z, a + 2, z + 2)
                if block.area > 0.005:
                    m.plate(block, y, (192, 184, 172) if (a + z) % 4 == 1 else (180, 176, 168))
        m.plate(walk - opening if level == 0 else walk - skylight, CEILS[level], WHITE, -1)
        room_walls(m, k, level)
        for u in (-11, -6, -1, 4, 9):
            for v in range(10, 33, 4):
                if not opening.buffer(0.95).contains(sh.Point(u, v)):
                    f.box(u - 0.76, u + 0.76, CEILS[level] - 0.08, CEILS[level], v - 0.14, v + 0.14, k.GLOW, "t")
    # Open gallery along both sides of the well with a stair on the east.
    for a, z, b, c in [(-8, 15, -8, 26.36), (-8, 15, 5.6, 15), (-8, 29, 5.6, 29), (5.6, 15, 5.6, 26.36)]:
        rail(m, a, z, b, c, upper, True)
        f.box(
            min(a, b) - 0.07, max(a, b) + 0.07, upper - 0.35, upper, min(z, c) - 0.07, max(z, c) + 0.07, RED, "tb"
        )
    gallery(m, k, f)
    # Mirror the glazed roof opening on the ceiling above the well.
    m.plate(skylight, CEILS[1] + 0.15, (149, 185, 203), -1)
    for z in np.arange(15.21, 28.8, 1.2):
        f.box(-7.72, 1.93, CEILS[1] - 0.12, CEILS[1] + 0.17, z, z + 0.09, IRON, "t")
    for x in (-7.68, -4.55, -1.44, 1.85):
        f.box(x, x + 0.12, CEILS[1] - 0.125, CEILS[1] + 0.14, 15.19, 28.83, IRON, "t")
    # Cross the forecourt between the two extant commercial pavilions.
    for a, b in [(-9.0, -5.8), (-1.2, 2.55)]:
        m.pane(
            [(a, -8.55, -16), (b, -8.55, -16), (b, ground, -0.11), (a, ground, -0.11)], (186, 187, 182), (0, 1, 0)
        )
    stairs(m, f, -3.5, -16, -0.11, -8.55, upper, 4.6, 30, True)
    f.box(-5.8, -1.2, -8.68, upper - 0.1, -0.12, -0.05, STONE)
    line(m, -5.8, -0.095, -1.2, -0.095, -8.62, upper + 8.54)
    # Balcony guards, edge fascia and paired globe lamps.
    for a, b in [(-14, -5.76), (-1.24, 12)]:
        rail(m, a, -0.08, b, -0.08, upper, True)
        f.box(a, b, upper - 0.35, upper, -0.175, 0.04, RED, "tb")
    for a in (-12.3, -9.6, -6.1, -0.9, 3.16, 7.42, 11.38):
        x, z = project(a, 0.52)
        m.pipe((x, ground, z), (x, CEILS[1], z), 0.19, 0.19, (202, 181, 151), n=10, light=1)
        m.solid(x, z, 0.19, ground, CEILS[1])
    for a in (-8.32, 1.69):
        x, z = project(a, -0.08)
        m.pipe((x, upper, z), (x, upper + 1.66, z), 0.063, 0.059, RED, n=8, light=1)
        m.ball((x, upper + 1.84, z), (0, 1, 0), 0.21, 0.21, 0.21, k.GLOW, st=6, sl=10, light=1)
    # Close exposed edges under the arcade slab.
    f.box(-8.67, 3.1, ground - 0.99, ground, -0.13, -0.09, STONE, "tb")
    f.box(0.5, 8.5, ground - 0.62, ground, 45.65, 45.7, STONE, "tb")
    hall = dict(
        lighting=[*ORIGIN, .8, .6, [[-21.6, 1.1, 19.6, 33.1], [-14, -.1, 12, 1.1], [.5, 33.1, 8.5, 45.7]]],
        floors=list(FLOORS),
        ceilings=list(CEILS),
        rooms=rooms,
        voids=[[ring(opening)]],
        moving=[],
        lanes=lanes,
        shops=sold,
        perches=[],
        doors=[
            [*project(a, z), *direction]
            for a, z, direction in [(1, 0, (0.6, -0.8)), (-7.5, 0, (0.6, -0.8)), (4.5, 45.56, (-0.6, 0.8))]
        ],
    )
    mask = ring(footprint.buffer(-0.44, join_style=2))
    bounds = ring(sh.box(-27, -17, 24, 46))
    write_ultra_asset(
        m,
        "osm_square_biser_inside",
        m.cx,
        m.cz,
        bounds,
        address="Трговски центар",
        district=DISTRICT,
        status="Aerodrom interior",
        elevation_mode="absolute",
        extra={"inside": True, "hall": hall, "solids": m.solids, "dig": [[mask, ground - 0.31]]},
    )
    for level in range(2):
        goods = k.Room(0)
        for i, s in enumerate(all_stores):
            if s[0] == level:
                k.furnish(goods, s, random.Random(3781 + i * 31))
        write_ultra_asset(
            goods,
            f"osm_square_biser_goods_{level}",
            goods.cx,
            goods.cz,
            bounds,
            address="Дуќани",
            district=DISTRICT,
            status="Aerodrom shop fittings",
            elevation_mode="absolute",
            extra={"inside": True, "solids": goods.solids},
        )


def generate():
    W = world.World.__new__(world.World)
    for key in ("meta", "terrain", "buildings", "chunks"):
        with open("data/cache/world/" + key + ".pkl", "rb") as f:
            vars(W).update(pickle.load(f))
    W._load_terrain()
    item = next(
        e
        for e in json.loads(Path("data/osm/buildings.json").read_text(encoding="utf8"))["elements"]
        if e["id"] == OSM
    )
    mapped = [geo.project(p["lat"], p["lon"]) for p in item["geometry"][:-1]]
    ((_, _, index, dx, dz, _),) = ultrabld._matches(W, [(OSM, dict(ring=mapped))])
    q = list(W.buildings[index]["ring"])
    assert len(q) == 23 and np.linalg.norm(np.subtract(q[5], ORIGIN)) < 0.05
    footprint = sh.Polygon((np.array(q) - ORIGIN) @ BASIS.T)
    base = float(W.th_v(*np.array(q).T).mean())
    shell(q, base, footprint)
    inside(q, W, footprint)


if __name__ == "__main__":
    generate()
