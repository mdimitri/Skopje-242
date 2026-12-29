"""East Gate Mall. Public two-level circuit adapted from the developer's
brochure, pp 19, 21. Cladding from torax.mk/portfolio/east-gate-mall-skopje/.
Shop interiors, fixed stair runs and retail assignments are interpretations.
"""

import json, pickle, sys
from pathlib import Path

sys.path[:0] = ["src", "tools"]
import world, geo, ultrabld, paving
from centar_facade import Building
from centar_ministries import walls
from centar_ground import polygons, triangles
from square_kit import MeshBuilder
from ultra_karpos import panel, curtain
import math
import random

import numpy as np
import shapely as sh

from square_kit import write_ultra_asset
from ultra_biser import shop_kit
from centar_river import Part


OSM = 28221187
ORIGIN = (2000.0, -40.0)
C, S = 0.99996438, -0.00844067
BASIS = np.array([[C, S], [-S, C]])
FLOORS = (-3.1, 3.0)
CEILINGS = tuple(y + 5.63 for y in FLOORS)
RIM = (239, 235, 223)
TILE = (202, 195, 181)
STEEL = (130, 144, 145)
BLACK = (43, 47, 51)
GLOW = (252, 236, 190)
WOOD = (149, 86, 52)

TOP = 15.6
IVORY = (217, 209, 196)
COPPER = (151, 76, 45)
DISTRICT = "Гази Баба"
LABEL = dict(address="Беласица", district=DISTRICT, status="East Gate Mall", elevation_mode="absolute")
BANKS = [(-22, n, 1) for n in (-54, 29)] + [(44.4, n, -1) for n in (-54, 29)]
WELLS = [sh.box(min(x, x + 12.4 * d), n - 4, max(x, x + 12.4 * d), n + 4) for x, n, d in BANKS]
WELLS.extend([sh.box(-5, n - 4, 27, n + 4) for n in (-54, 29)])
WELLS.extend([sh.box(-23, -17, 9, -11), sh.box(15, -17, 48, -11)])
PORTALS = [
    ((-101.2, -14.4), (-80, -14.4), (-1, 0), 12),
    ((132, -14.4), (108, -14.4), (1, 0), 12),
    ((-20, 86.8), (-20, 67), (0, 1), 10),
]
GATES = [sh.box(-102.5, -20.4, -100, -8.4), sh.box(131, -20.4, 133, -8.4), sh.box(-25, 86, -15, 88)]
COURT = sh.union_all(
    [
        sh.box(-41, -63, 69, -46),
        sh.box(-41, 20, 69, 42),
        sh.box(-41, -46, -28, 20),
        sh.box(53, -46, 69, 20),
        sh.box(-28, -20.4, 53, -8.4),
    ]
)
GROUND = sh.union_all(
    [COURT, sh.box(-80, -20.4, -41, -8.4), sh.box(69, -20.4, 108, -8.4), sh.box(-25, 42, -15, 67)]
)


def pt(a, n):
    return ORIGIN + np.array([a * C - n * S, a * S + n * C])


def rings(poly):
    return [[[round(v, 3) for v in pt(*p)] for p in r.coords[:-1]] for r in (poly.exterior, *poly.interiors)]


def barrier(m, a, b, y, h):
    for p in np.linspace(a, b, math.ceil(math.dist(a, b) / 0.32) + 1):
        m.solid(*pt(*p), 0.076, y, y + h)


def interior_kit():
    # The GTC shop painters are bound to an isolated local plan by shop_kit.
    k = shop_kit()
    k.plan.C, k.plan.CA, k.plan.SA, k.plan.to_world = ORIGIN, C, S, pt
    k.FLOORS = (*FLOORS, 9.1)
    k.CEILS = tuple(y + 4.12 for y in FLOORS)
    return k


def screen(k, m, p, q, y, h, colour):
    e = np.subtract(q, p) / math.dist(p, q)
    f = k.Front(m, *p, e, (-e[1], e[0]), y)
    f.box(0, math.dist(p, q), 0, h, -0.09, 0.09, colour, "tb")
    barrier(m, p, q, y, h)


def portals(k, m, W):
    wings, exits, openings = [], [], []
    for centre, inner, n, width in PORTALS:
        sideways = np.array([n[1], -n[0]]) * width * 0.5
        a, b = centre + sideways, centre - sideways
        c, d = inner + sideways, inner - sideways
        wing = sh.Polygon([a, b, d, c])
        wings.append(wing)
        openings.append(sh.LineString([c, d]))
        p = pt(*centre)
        h = W.th(*p) + 0.04
        exits.append([*p, *(BASIS.T @ n)])
        for u, v in [(a, c), (b, d)]:
            screen(k, m, u, v, h - 0.27, CEILINGS[0] - h + 0.27, RIM)
        m.plate(wing, CEILINGS[0], RIM, -1)
        for t in range(10):
            i, j = t / 10, (t + 1) / 10
            m.pane(
                [
                    (x, h + v * (FLOORS[0] - h), z)
                    for start, end, v in [(a, c, i), (b, d, i), (b, d, j), (a, c, j)]
                    for x, z in [start * (1 - v) + v * end]
                ],
                TILE,
                (0, 1, 0),
            )
            if t % 2 == 1:
                screenlight = k.Front(m, *(a * (1 - i) + c * i), -sideways / (width * 0.5), n, CEILINGS[0])
                screenlight.box(1, width - 1, -0.12, 0, -0.08, 0.08, GLOW, "t")
    return wings, exits, openings


def stores(k, level):
    kinds = (
        "books",
        "shoes",
        "clothes",
        "phones",
        "jewels",
        "pharmacy",
        "bakery",
        "barber",
        "gifts",
        "cafe",
        "optics",
        "exchange",
        "market",
        "sport",
        "toys",
        "flowers",
    )
    rows = []
    for z, lo, hi, num, sign in [
        (-63, -41, 69, 10, -1),
        (-46, -28, 53, 7, 1),
        (-20.4, -28, 53, 7, -1),
        (-8.4, -28, 53, 7, 1),
        (20, -28, 53, 7, -1),
        (42, -15, 47, 6, 1),
    ]:
        wid = (hi - lo) / num
        rows.extend((lo + wid * i, z, (1, 0), (0, sign), wid, 8.0) for i in range(num))
    for x, sign in [(-41, -1), (69, 1)]:
        for z in (-45, -33, -8, 5):
            rows.append((x, z, (0, 1), (sign, 0), 12.0, 8.0))
    if not level:
        for x in (-77, -65, 80, 92):
            for z, sign in [(-20.4, -1), (-8.4, 1)]:
                rows.append((x, z, (1, 0), (0, sign), 12.0, 8.0))
    for i, row in enumerate(rows):
        kind = kinds[(i + 5 * level) % len(kinds)]
        name = k.KINDS[kind][0][0]
        if i >= len(kinds):
            name += " " + k.WORDS[i % len(k.WORDS)]
        yield level, *row, kind, name


def shop_row(k, m, goods, level):
    y = FLOORS[level]
    sold = []
    areas = []
    fronts = []
    for i, s in enumerate(stores(k, level)):
        _, a, n, along, inward, width, depth, kind, name = s
        local = k.Front(m, a, n, along, inward, y)
        pts = [np.array(local.at(u, 0, d))[[0, 2]] for u, d in [(0, 0), (width, 0), (width, depth), (0, depth)]]
        for p, q in zip(pts, pts[1:]):
            barrier(m, p, q, y, 4.12)
        fronts.append(sh.LineString(pts[:2]))
        areas.append(sh.Polygon(pts))
        k.store(m, s)
        k.furnish(goods, s, random.Random(6111 + 83 * i + level))
        local.box(0, width, 4.12, 5.63, -0.12, 0.14, RIM, "lrt")
        local.box(0.15, width - 0.15, 4.16, 4.23, -0.16, -0.12, GLOW, "tb")
        x, z, h, at, seats = k.stand(s, 0)
        if kind in ("flowers", "pharmacy", "optics"):
            at = list(np.subtract(at, 0.68 * (BASIS.T @ along)))
            h = math.atan2(at[1] - z, at[0] - x)
        sold.append(
            dict(x=x, z=z, y=y, h=round(h, 3), kind=kind, name=name, seller=k.KINDS[kind][4], at=at, seats=seats)
        )
    return sold, areas, fronts


def stair_pair(k, m, steps, start, centre, direction, treads):
    for z in (centre - 1.42, centre + 1.42):
        y = FLOORS[0]
        end = start + direction * 12.4
        f = k.Front(steps, start, z, (0, 1), (direction, 0), y)
        run = 12.4 / 32
        for i in range(32):
            h = (i + 1) * 6.1 / 32
            d = run * i
            f.box(-1.11, 1.11, h - 0.193, h, d, d + run, STEEL, "k")
            f.sheet(-1.105, 1.105, h - 0.065, h - 0.015, d - 0.019, (198, 155, 63))
            treads.append(
                [
                    *pt(start + direction * (d + run / 2), z),
                    direction * C,
                    direction * S,
                    run / 2 + 0.0001,
                    1.11,
                    y + h,
                ]
            )
        for edge in (-1.085, 1.085):
            a, b = pt(start, z + edge)
            c, d = pt(end, z + edge)
            for h, r, col in ((1.06, 0.07, BLACK), (-0.21, 0.17, STEEL)):
                steps.pipe((a, y + h, b), (c, y + 6.1 + h, d), r, r, col, n=8, mat=1, light=1)
            for i in range(33):
                t = i / 32
                u, v = pt(start + t * (end - start), z + edge)
                h = y + t * 6.1
                m.solid(u, v, 0.08, h - 0.24, h + 1.1)
                if i % 4 == 0:
                    steps.pipe((u, h - 0.23, v), (u, h + 1.04, v), 0.044, 0.044, BLACK, n=6, light=1)
            steps.pane(
                [f.at(edge, h, e) for h, e in [(-0.22, 0), (0.14, 0), (6.24, 12.4), (5.88, 12.4)]],
                BLACK,
                f.out(edge, 0, 0),
                double_sided=True,
            )
        barrier(m, (end, z - 1.11), (end, z + 1.11), y, 5.05)


def guards(k, m, level):
    y = FLOORS[level]
    for hole in WELLS:
        for a, b in zip(hole.exterior.coords, hole.exterior.coords[1:]):
            t = np.subtract(b, a) / math.dist(a, b)
            f = k.Front(m, *a, t, (-t[1], t[0]), y)
            openings = []

            if a[0] == b[0]:
                for start, centre, direction in BANKS:
                    if math.isclose(a[0], start + direction * 12.4) and abs(a[1] - centre) <= 4.01:
                        openings = [centre - 1.42, centre + 1.42]
            edge = sh.LineString([a, b])
            for z in openings:
                edge -= sh.box(a[0] - 0.12, z - 1.11, a[0] + 0.12, z + 1.11)
            for part in sh.get_parts(edge):
                p, q = part.coords
                u, v = sorted(np.dot(np.subtract(c, a), t) for c in (p, q))
                f.box(u, v, -0.47, 0, -0.09, 0.09, RIM, "tb")
                f.box(u, v, 0.96, 1.055, -0.05, 0.05, BLACK)
                f.box(u, v, 0, 0.1, -0.05, 0.05, STEEL)
                for x in np.linspace(u + 0.015, v - 0.015, math.ceil((v - u) / 1.45) + 1):
                    f.box(x - 0.019, x + 0.019, 0, 0.96, -0.024, 0.024, STEEL, "tb")
                barrier(m, p, q, y, 1.08)


def furniture(m, f, y):
    # Circular planted seats in the wider atria, with timber plank reveals.
    for n in (-54, 29):
        for a in (2, 18):
            x, z = pt(a, n)
            m.solid(x, z, 1.52, y, y + 1.15)
            for lo, hi, r, c in [
                (0, 0.38, 1.45, STEEL),
                (0.38, 0.49, 1.57, WOOD),
                (0.49, 0.93, 0.91, RIM),
                (0.93, 1.13, 0.86, (71, 103, 63)),
            ]:
                m.pipe((x, y + lo, z), (x, y + hi, z), r, r, c, n=18, light=1)
            for i in range(7):
                t = i * math.tau / 7
                m.pipe(
                    (x, y + 1.11, z),
                    (x + 0.84 * math.sin(t), y + 1.64, z + 0.84 * math.cos(t)),
                    0.21,
                    0.04,
                    (94, 134, 64),
                    n=5,
                    light=1,
                )
        for a in (6, 12, 16):
            x, z = pt(a, n)
            m.pipe((x, 4, z), (x, 8.52, z), 0.032, 0.032, STEEL, n=6, light=1)
            for i in range(10):
                h = 4 + (i - 5) * 0.24
                m.pipe(
                    (x, h, z),
                    (x, h + 0.24, z),
                    0.92 * math.sin(i * math.pi / 10) + 0.02,
                    0.92 * math.sin((i + 1) * math.pi / 10) + 0.02,
                    (246, 185, 87),
                    n=14,
                    light=1,
                )


def dig_mask(rooms):
    # Keep the approach ramps connected to their unmodified street elevations.
    inner = sh.Polygon(rings(sh.box(-88, -76, 115, 73))[0])
    area = sh.Polygon(rooms[0][0]).buffer(1.0, join_style=2) & inner
    return [[list(area.exterior.coords)[:-1], FLOORS[0] - 0.31]]


def inside(W):
    k = interior_kit()
    m = k.Room(0)
    steps = k.Room(0)
    wings, exits, openings = portals(k, m, W)
    f = k.Front(m, 0, 0, (1, 0), (0, 1), 0)
    void = sh.union_all(WELLS)
    bounds = rings(sh.box(-102, -72, 133, 87))[0]
    treads, shops, rooms, lanes = [], [], [], []
    for x, n, d in BANKS:
        stair_pair(k, m, steps, x, n, d, treads)
    for level, y in enumerate(FLOORS):
        goods = k.Room(0)
        sold, areas, fronts = shop_row(k, m, goods, level)
        shops.extend(sold)
        core = COURT if level else GROUND
        walk = core - void if level else core
        if level:
            guards(k, m, level)
        if not level:
            furniture(m, f, y)
        trim = walk & sh.union_all(
            [sh.box(-80, n, 108, n + 0.17) for n in (-61.7, -47.48, -19.67, -9.27, 21.5, 40.5)]
            + [sh.box(a, -63, a + 0.16, 42) for a in (-39, -30, 55, 67)]
        )
        m.plate(walk - trim, y, TILE)
        m.plate(trim, y, (119, 105, 95))
        rooms.append(rings(sh.union_all([walk, *areas, *(wings if level == 0 else [])], grid_size=0.001)))
        for top, bottom in [(-60.5, -18.68), (-9.96, 38)]:
            lanes.append([[*pt(x, z), y] for x, z in [(-34, top), (61, top), (61, bottom), (-34, bottom)]])
        boundary = core.boundary - sh.union_all(fronts + ([] if level else openings)).buffer(
            0.005, cap_style="flat"
        )
        for seg in sh.get_parts(boundary):
            for a, b in zip(seg.coords, seg.coords[1:]):
                if math.dist(a, b) > 0.005:
                    screen(k, m, a, b, y, 5.63, RIM)
        m.plate(core - void, CEILINGS[level], RIM, -1)
        for n in (-61, -48, -19, -9.6, 22, 38):
            for x in range(-78, 107, 4):
                if core.contains(sh.Point(x, n).buffer(1.71)):
                    f.box(
                        x - 1.6, x + 1.6, CEILINGS[level] - 0.088, CEILINGS[level], n - 0.09, n + 0.09, GLOW, "t"
                    )
        for x in (-38, -31, 56, 66):
            for z in (-54, -32, 7, 29):
                u, v = pt(x, z)
                m.pipe((u, y, v), (u, CEILINGS[level], v), 0.51, 0.51, IVORY, n=14, light=1)
                m.pipe((u, y, v), (u, y + 0.19, v), 0.53, 0.53, STEEL, n=14, light=1)
                m.solid(u, v, 0.51, y, CEILINGS[level])
            for z in range(-45, 20, 4):
                if z < -23 or z > -6:
                    f.box(x - 0.08, x + 0.08, CEILINGS[level] - 0.09, CEILINGS[level], z - 1.6, z + 1.6, GLOW, "t")
        write_ultra_asset(
            goods,
            f"osm_square_eastgate_goods_{level}",
            *ORIGIN,
            bounds,
            extra=dict(inside=True, solids=goods.solids),
            **LABEL,
        )
    for hole in WELLS:
        x0, z0, x1, z1 = hole.bounds
        y = CEILINGS[-1]
        m.plate(hole, y + 0.15, (175, 201, 218), -1)
        for x in np.linspace(x0, x1, math.ceil((x1 - x0) / 1.8) + 1):
            f.box(x - 0.045, x + 0.045, y - 0.16, y + 0.14, z0, z1, STEEL, "t")
        for z in np.linspace(z0, z1, 4):
            f.box(x0, x1, y - 0.19, y + 0.14, z - 0.05, z + 0.05, STEEL, "t")
    holes = [rings(p)[0] for p in WELLS]
    hall = dict(
        floors=FLOORS,
        ceilings=CEILINGS,
        shops=shops,
        perches=[],
        moving=[],
        doors=exits,
        treads=treads,
        rooms=rooms,
        voids=[holes],
        lanes=lanes,
        lighting=[*ORIGIN, C, S, [[-49, -71, 77, 50], [-101, -21, 132, -8], [-25, 50, -15, 87]]],
    )
    write_ultra_asset(steps, "osm_square_eastgate_steps", *ORIGIN, bounds, extra=dict(noShape=True), **LABEL)
    write_ultra_asset(
        m,
        "osm_square_eastgate_inside",
        *ORIGIN,
        bounds,
        extra=dict(inside=True, hall=hall, solids=m.solids, dig=dig_mask(rooms)),
        **LABEL,
    )


def canopy(m, W, base, centre, n, width):
    # Portal glass truss. Open span at grade and beams clear of all exits.
    p = pt(*centre)
    t = BASIS.T @ np.array([n[1], -n[0]])
    normal = BASIS.T @ n
    h = W.th(*p) + 0.04 - base
    half = width / 2

    def at(u, y, d):
        x, z = p + t * u + normal * d
        return (x, y, z)

    for u in (-half, half):
        m.pipe(at(u, h - 0.4, 0.46), at(u, TOP + 1, 0.46), 0.25, 0.25, IVORY, n=10)
        m.solid(*at(u, h, 0.46)[::2], 0.255, h + base - 0.4, TOP + base + 1)
    for a, b, y in [(-half, half, h + 3.83), (-half, half, TOP + 0.89)]:
        m.pipe(at(a, y, 0.46), at(b, y, 0.46), 0.21, 0.21, IVORY, n=10)
    if n[1]:
        return
    for v in range(8):
        x = -half + 1.5 * v
        m.pipe(at(x, h + 3.8, 0.46), at(x, TOP + 0.9, 0.46), 0.076, 0.076, IVORY, n=6)
        for i in range(4):
            y = h + 3.85 + (TOP + 0.88 - h - 3.85) * i / 4
            end = y + (TOP + 0.88 - h - 3.85) / 4
            m.pipe(at(x, y, 0.46), at(x + 1.5, y, 0.46), 0.08, 0.08, IVORY, n=6)
            m.pipe(
                at(x, y if (v + i) % 2 else end, 0.46),
                at(x + 1.5, end if (v + i) % 2 else y, 0.46),
                0.046,
                0.046,
                IVORY,
                n=6,
            )
        m.pipe(at(x, h + 3.81, 0.46), at(x, h + 3.81, 2.4), 0.065, 0.065, STEEL, n=6)
    m.face(
        [at(u, h + 3.84, d) for u, d in [(-half, 0.04), (half, 0.04), (half, 2.4), (-half, 2.4)]],
        (111, 157, 167),
        (0, 1, 0),
        double_sided=True,
    )
    m.pipe(at(-half, h + 3.84, 2.4), at(half, h + 3.84, 2.4), 0.14, 0.14, IVORY, n=8)


def roof(m, q):
    for tri in sh.get_parts(sh.constrained_delaunay_triangles(sh.Polygon(q))):
        m.face([(x, TOP - 0.57, z) for x, z in list(tri.exterior.coords)[:3]], (152, 143, 130), (0, 1, 0))

    def corner(x, n, y):
        a, b = pt(x, n)
        return a, y, b

    for a, b, z0, z1 in [(-101, 131, -20, -9), (-32, 50, -59, -49), (-32, 50, 24, 34)]:
        for i, j in [(z0, (z1 + z0) / 2), ((z1 + z0) / 2, z1)]:
            m.face(
                [
                    corner(x, z, TOP + 0.08 if z in (z0, z1) else TOP + 0.85)
                    for x, z in [(a, i), (a, j), (b, j), (b, i)]
                ],
                (52, 82, 97),
                (0, 1, 0),
                mat=2,
            )
            for x in np.linspace(a, b, math.ceil((b - a) / 2.4)):
                m.pipe(
                    corner(x, i, TOP + 0.11 if i == z0 else TOP + 0.88),
                    corner(x, j, TOP + 0.11 if j == z1 else TOP + 0.88),
                    0.083,
                    0.083,
                    IVORY,
                    n=5,
                )
        for w in walls(m, [pt(*c).tolist() for c in [(a, z0), (b, z0), (b, z1), (a, z1)]]):
            w.bar(0, w.L, TOP - 0.6, TOP + 0.12, -0.14, 0.14, IVORY)
    for x, z, count in [(-63, -76, 11), (36, -77, 14), (-89, 57, 9), (-54, 69, 8), (80, 29, 7), (-75, -40, 4)]:
        for i in range(count):
            u, v = pt(x + 5.25 * i, z)
            m.block(u, TOP + 0.16, v, 4.6, 1.48, 5, STEEL)
            for t in (-1.12, 1.12):
                m.pipe((u + t, TOP + 0.9, v), (u + t, TOP + 1.14, v), 0.94, 0.94, BLACK, n=14)
                m.pipe((u + t, TOP + 1.14, v), (u + t, TOP + 1.21, v), 0.31, 0.31, STEEL, n=8)


def mall(q, W):
    m = Building(q)
    base = float(W.th_v(*np.array(q).T).mean())
    local = (q - np.array(ORIGIN)) @ BASIS.T
    for i, w in enumerate(walls(m, q)):
        l = w.L
        edge = sh.LineString([local[i], local[(i + 1) % len(q)]])
        for seg in sh.get_parts(edge - sh.union_all(GATES)):
            a, b = sorted(edge.project(sh.Point(c)) for c in seg.coords)
            if b - a < 0.02:
                continue
            if i in (0, 1, 35, 36, 37, 54):
                panel(w, a, b, -2, TOP, COPPER)
                for y in np.arange(2, TOP - 1, 2.03):
                    w.bar(a, b, y, y + 0.78, 0.14, 0.41, BLACK)
                    for h in (y + 0.13, y + 0.48):
                        w.bar(a, b, h, h + 0.11, 0.41, 0.69, (181, 98, 56))
            elif i in (48, 49, 50, 53):
                panel(w, a, b, -2, 5.25, (122, 118, 113))
                for u in np.arange(a + 4, b - 4, 9):
                    w.bar(u - 2.21, u + 2.21, -1.7, 3.98, 0.14, 0.23, BLACK)
                    for h in np.arange(-1.5, 3.86, 0.42):
                        w.quad(u - 2.12, u + 2.12, h, h + 0.31, 0.28, STEEL)
                # Chamfered ceramic panel seams catch light at different angles.
                parts = np.linspace(a, b, math.ceil((b - a) / 6) + 1)
                for u, v in zip(parts, parts[1:]):
                    mid = w.at((u + v) / 2, 10.4, 0.91)
                    p = [w.at(t, h, 0.1) for t, h in [(u, 5.25), (v, 5.25), (v, TOP), (u, TOP)]]
                    for j in range(4):
                        m.face([p[j], p[(j + 1) % 4], mid], IVORY, (w.n[0], 0, w.n[1]))
            elif i in (40, 41, 51, 42, 43, 39, 44, 45, 46, 47, 38):
                curtain(w, a, b, -2, 5.6)
                panel(w, a, b, 5.6, TOP, IVORY if i in (38, 39, 43, 44, 45, 46) else BLACK)
                if i in (40, 41, 51):
                    for x in np.arange(a + 0.4, b - 0.15, 0.72):
                        w.bar(x - 0.071, x + 0.071, 5.6, TOP, 0.14, 0.53, COPPER)
                if i in (42, 43, 38) and b - a > 9:
                    w.bar(a + 0.29, b - 0.29, 5.91, 15.2, 0.15, 0.41, BLACK)
                    light = m.pane()
                    for j in range(18):
                        x = a + 0.61 + j * (b - a - 1.22) / 18
                        h = 10.4 + 2.3 * math.sin(j * 0.35)
                        for lo, hi, c in [
                            (6.16, h, (127, 35, 32)),
                            (h, h + 1, (247, 163, 74)),
                            (h + 1, 14.87, (193, 62, 54)),
                        ]:
                            w.quad(x, x + (b - a - 1.22) / 18, lo, hi, 0.45, c, light=light)
            else:
                w.quad(a, b, -2, TOP, 0, COPPER)
        for seg in sh.get_parts(edge & sh.union_all(GATES)):
            if seg.length < 0.01:
                continue
            a, b = sorted(edge.project(sh.Point(c)) for c in seg.coords)
            x, z = w.at((a + b) / 2, 0)[::2]
            curtain(w, a, b, W.th(x, z) - base + 3.89, TOP + 0.74)
        w.bar(0, l, TOP, TOP + 0.17, -0.41, 0.19, STEEL)
    for centre, inner, n, width in PORTALS:
        canopy(m, W, base, centre, n, width)
    roof(m, q)
    write_ultra_asset(
        m,
        f"osm_{OSM}_EastGate",
        m.cx,
        m.cz,
        q,
        address="Беласица",
        district=DISTRICT,
        status="East Gate Mall",
        freestanding=False,
        extra={"noStairs": True, "noSkirt": True, "solids": m.solids, "gates": [rings(g)[0] for g in GATES]},
        night_attr="_WINDOW_ID",
    )


def forecourt(q, W):
    fixtures = Part(*ORIGIN)
    ws = list(walls(fixtures, q))
    site = sh.Polygon(q)
    area = (site.buffer(15, join_style=2) & sh.box(1874, -83, 1930, -9)) - site
    x0, z0, x1, z1 = area.bounds
    # Keep road cells entirely in the road renderer.
    cells = [
        (x / 2, z / 2)
        for x in range(int(x0 * 2) - 1, int(x1 * 2) + 1)
        for z in range(int(z0 * 2) - 1, int(z1 * 2) + 1)
        if W._road_surface_height(x / 2 + 0.25, z / 2 + 0.25)
    ]
    if cells:
        xx, zz = np.array(cells).T
        area -= sh.union_all(sh.box(xx, zz, xx + 0.5, zz + 0.5))
    for b in W.buildings:
        x, z = b["ring"][0]
        if x0 - 120 < x < x1 + 120 and z0 - 120 < z < z1 + 120:
            area -= sh.Polygon(b["ring"]).buffer(0)
    for x, z, r, _ in W.trees:
        if x0 - 4 < x < x1 + 4 and z0 - 4 < z < z1 + 4:
            area -= sh.Point(x, z).buffer(max(0.5, r * 0.57), quad_segs=6)
    lamps = []
    for j, u, dep in [(40, 6, 9), (40, 22, 9), (43, 7, 10), (43, 21, 10), (38, 24, 7), (39, 1, 6)]:
        w = ws[j]
        x, z = w.at(u, 0, dep)[::2]
        if not area.contains(sh.Point(x, z).buffer(0.4)):
            continue
        h = W.th(x, z) + 0.04
        fixtures.solid(x, z, 0.13, h - 0.1, h + 4.49)
        fixtures.pipe((x, h - 0.15, z), (x, h + 4.3, z), 0.14, 0.073, BLACK, n=8)
        fixtures.light += 1
        fixtures.pipe((x, h + 4.3, z), (x, h + 4.65, z), 0.21, 0.34, IVORY, n=10, light=fixtures.light)
        fixtures.pipe((x, h + 4.65, z), (x, h + 4.79, z), 0.39, 0.14, BLACK, n=10)
        lamps.append((x, z, h + 4.47 - 6.5))
    area = sh.set_precision(area, 0.01)
    ring = list(area.envelope.exterior.coords)[:-1]
    core = area.buffer(-0.21, join_style=2)
    m = MeshBuilder()
    for part, col in [(core, (172, 168, 158)), (area - core, (119, 123, 124))]:
        for poly in polygons(part, 0.001):
            cells = triangles(poly, 1.25).reshape(-1, 3, 2)
            # Trim zero-area slivers where the road grid meets the bevelled edge.
            span = cells[:, 1:] - cells[:, :1]
            t = cells[np.abs(np.linalg.det(span)) > 1e-4].reshape(-1, 2)
            if not len(t):
                continue
            v = np.column_stack([t[:, 0] - fixtures.cx, np.full(len(t), paving.LIFT / 100), t[:, 1] - fixtures.cz])
            m.add_mesh(v, np.arange(len(t)).reshape(-1, 3), col, light=100)
    outline = [[list(r.coords) for r in (p.exterior, *p.interiors)] for p in polygons(area)]
    write_ultra_asset(
        m,
        "osm_square_eastgate_plaza",
        fixtures.cx,
        fixtures.cz,
        ring,
        address="Пешачка патека",
        district=DISTRICT,
        status="East Gate paving",
        elevation_mode="conform",
        extra={"pave": outline},
    )
    write_ultra_asset(
        fixtures,
        "osm_eastgate_plaza_lights",
        fixtures.cx,
        fixtures.cz,
        ring,
        address="Светилки",
        district=DISTRICT,
        status="East Gate plaza",
        elevation_mode="absolute",
        lamps=lamps,
        extra={"solids": fixtures.solids},
    )


def generate():
    W = world.World.__new__(world.World)
    for k in ("meta", "terrain", "props", "buildings", "surf", "roads", "chunks"):
        with open("data/cache/world/" + k + ".pkl", "rb") as f:
            vars(W).update(pickle.load(f))
    W._load_terrain()
    W._road_surface_cache = {}
    W._rs_last = (None, None)
    data = json.loads(Path("data/osm/buildings.json").read_text(encoding="utf8"))
    item = next(e for e in data["elements"] if e["id"] == OSM)
    ring = [geo.project(p["lat"], p["lon"]) for p in item["geometry"][:-1]]
    ((_, _, index, dx, dz, _),) = ultrabld._matches(W, [(OSM, dict(ring=ring))])
    q = list(W.buildings[index]["ring"])
    assert len(q) == 55 and abs(q[0][0] - 2053.5) < 0.3
    inside(W)
    mall(q, W)
    forecourt(q, W)


if __name__ == "__main__":
    generate()
