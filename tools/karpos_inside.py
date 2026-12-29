"""Public arcade and three shopping levels inside the Karpoš mall.

The west court and the corner entrance are on the two surveyed facade
segments. The glazed roof and bridges use the Laguarda Low and Torax
interior photographs. Shop assignments and circulation are interpreted.
"""

import math
import random

import numpy as np
import shapely as sh

from square_kit import write_ultra_asset
from ultra_biser import shop_kit
from centar_river import Part

ORIGIN = (-3000.0, -788.0)
C, S = math.cos(math.radians(10)), math.sin(math.radians(10))
BASIS = np.array([[C, S], [-S, C]])
FLOORS = (5.55, 11.35, 17.15)
CEILINGS = tuple(h + 5.33 for h in FLOORS)
RIM = (239, 235, 223)
TILE = (202, 195, 181)
STEEL = (130, 144, 145)
BLACK = (43, 47, 51)
GLOW = (252, 236, 190)
WOOD = (149, 86, 52)
WELLS = [sh.box(x, 4, round(x + 12.4, 1), 15) for x in (-37, -16.4, 4, 24.6)]
CORE = sh.box(-45, -1, 53, 24.8)
LABEL = dict(address="Партизански одреди", district="Карпош", status="Karpos gallery", elevation_mode="absolute")


def pt(a, n):
    return ORIGIN + np.array([a * C - n * S, a * S + n * C])


def rings(poly):
    return [[[round(v, 3) for v in pt(*p)] for p in r.coords[:-1]] for r in (poly.exterior, *poly.interiors)]


def barrier(m, a, b, y, h):
    for p in np.linspace(a, b, math.ceil(math.dist(a, b) / 0.32) + 1):
        m.solid(*pt(*p), 0.076, y, y + h)


def doors(ws):
    return [
        [list(w.at(w.L / 2 + u, 0, d)[::2]) for u, d in [(-2.27, -0.8), (2.27, -0.8), (2.27, 0.8), (-2.27, 0.8)]]
        for w in (ws[22], ws[27])
    ]


def interior_kit():
    # The GTC shop painters are bound to an isolated local plan by shop_kit.
    k = shop_kit()
    k.plan.C, k.plan.CA, k.plan.SA, k.plan.to_world = ORIGIN, C, S, pt
    k.FLOORS = FLOORS
    k.CEILS = tuple(y + 4.12 for y in FLOORS)
    return k


def screen(k, m, p, q, y, h, colour):
    e = np.subtract(q, p) / math.dist(p, q)
    f = k.Front(m, *p, e, (-e[1], e[0]), y)
    f.box(0, math.dist(p, q), 0, h, -0.09, 0.09, colour, "tb")
    barrier(m, p, q, y, h)


def portals(k, m, W, ws):
    wings = []
    exits = []
    # Connect the level arcade to two different road elevations. The
    # shell wall and the floor meet at the real, slightly skew edge.
    for i, inner in [(22, [(43, 24.8), (31, 24.8)]), (27, [(-45, 23.8), (-45, 14)])]:
        w = ws[i]
        centre = w.L / 2
        x, z = w.at(centre, 0)[::2]
        exits.append([x, z, *w.n])
        h = W.th(x, z) + 0.04

        def local(u, d):
            return (np.array(w.at(centre + u, 0, d)[::2]) - ORIGIN) @ BASIS.T

        jambs = [local(u, -0.03) for u in (-2.32, 2.32)]
        flat = [local(u, -7.3) for u in (-4.2, 4.2)]
        if i == 22:
            flat = [(43, 46), (31, 46)]
        for t in (0, 1):
            screen(k, m, inner[t], flat[t], FLOORS[0] - 0.08, 5.47, RIM)
            screen(k, m, flat[t], jambs[t], h - 0.23, CEILINGS[0] - h + 0.23, RIM)
        lobby = sh.Polygon([*inner, *flat[::-1]])
        ramp = sh.Polygon([*flat, *jambs[::-1]])
        full = lobby | ramp
        wings.append(full)
        m.plate(lobby, FLOORS[0], TILE)
        m.plate(full, CEILINGS[0], RIM, -1)
        for t in range(10):
            a, b = t / 10, (t + 1) / 10
            m.pane(
                [
                    (x, h + v * (FLOORS[0] - h), n)
                    for j, v in [(0, a), (1, a), (1, b), (0, b)]
                    for x, n in [jambs[j] * (1 - v) + v * np.array(flat[j])]
                ],
                TILE,
                (0, 1, 0),
            )
        for d in np.arange(2, math.dist(inner[0], flat[0]), 3.2):
            x, n = np.mean(inner, axis=0) + (np.mean(flat, axis=0) - np.mean(inner, axis=0)) * d / math.dist(
                inner[0], flat[0]
            )
            k.Front(m, x, n, (1, 0), (0, 1), CEILINGS[0]).box(-0.94, 0.94, -0.08, 0, -0.14, 0.14, GLOW, "t")
        # Double-height mullions only read through the gate from indoors.
        screen(k, m, *jambs, h + 3.26, CEILINGS[0] - h - 3.26, BLACK)
    return wings, exits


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
    rows = [(-45 + 9.8 * i, -1, (1, 0), (0, -1), 9.8, 8.2) for i in range(10)]
    rows.extend([(-45 + 9.5 * i, 24.8, (1, 0), (0, 1), 9.5, 8.2) for i in range(8)])
    rows.append((43, 24.8, (1, 0), (0, 1), 10, 8.2))
    if level:
        rows.append((31, 24.8, (1, 0), (0, 1), 12, 8.2))
    for i, row in enumerate(rows):
        kind = kinds[(i + 5 * level) % len(kinds)]
        name = k.KINDS[kind][0][0]
        if i >= len(kinds):
            name += " " + k.WORDS[5 * level + i]
        yield level, *row, kind, name


def shop_row(k, m, goods, level):
    y = FLOORS[level]
    sold = []
    areas = []
    for i, s in enumerate(stores(k, level)):
        _, a, n, along, inward, width, depth, kind, name = s
        local = k.Front(m, a, n, along, inward, y)
        pts = [np.array(local.at(u, 0, d))[[0, 2]] for u, d in [(0, 0), (width, 0), (width, depth), (0, depth)]]
        for p, q in zip(pts, pts[1:]):
            barrier(m, p, q, y, 4.12)
        areas.append(sh.Polygon(pts))
        k.store(m, s)
        k.furnish(goods, s, random.Random(6111 + 83 * i + level))
        local.box(0, width, 4.12, 5.33, -0.12, 0.14, RIM, "lrt")
        local.box(0.15, width - 0.15, 4.16, 4.23, -0.16, -0.12, GLOW, "tb")
        x, z, h, at, seats = k.stand(s, 0)
        if kind in ("flowers", "pharmacy", "optics"):
            # Stand clear of the right-hand display shelf on the collision grid.
            at = list(np.subtract(at, 0.68 * np.array([C, S])))
            h = math.atan2(at[1] - z, at[0] - x)
        sold.append(
            dict(x=x, z=z, y=y, h=round(h, 3), kind=kind, name=name, seller=k.KINDS[kind][4], at=at, seats=seats)
        )
    return sold, areas


def stair_pair(k, m, steps, sign, treads):
    # The two opposed stepped banks share the same central bridge.
    # Exact platforms avoid the half-metre collision bake merging risers.
    for level, z in enumerate([8.05, 11.0]):
        y = FLOORS[level]
        start, end = (sign * 16.4, sign * 4) if level == 0 else (sign * 4, sign * 16.4)
        direction = 1 if end > start else -1
        f = k.Front(steps, start, z, (0, 1), (direction, 0), y)
        run = 12.4 / 32
        for i in range(32):
            h = (i + 1) * 5.8 / 32
            d = run * i
            f.box(-1.11, 1.11, h - 0.185, h, d, d + run, STEEL, "k")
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
                steps.pipe((a, y + h, b), (c, y + 5.8 + h, d), r, r, col, n=8, mat=1, light=1)
            for i in range(33):
                t = i / 32
                u, v = pt(start + t * (end - start), z + edge)
                h = y + t * 5.8
                m.solid(u, v, 0.08, h - 0.24, h + 1.1)
                if i % 4 == 0:
                    steps.pipe((u, h - 0.23, v), (u, h + 1.04, v), 0.044, 0.044, BLACK, n=6, light=1)
            steps.pane(
                [f.at(edge, h, e) for h, e in [(-0.22, 0), (0.14, 0), (5.94, 12.4), (5.58, 12.4)]],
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
            if a[0] == b[0] and abs(a[0]) in (4, 16.4):
                if abs(a[0]) == 4 and level == 1:
                    openings = [8.05, 11.0]
                if abs(a[0]) == 16.4 and level == 2:
                    openings = [11.0]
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


def build(W, ws):
    k = interior_kit()
    m = k.Room(0)
    steps = k.Room(0)
    wings, exits = portals(k, m, W, ws)
    f = k.Front(m, 0, 0, (1, 0), (0, 1), 0)
    void = sh.union_all(WELLS)
    bounds = rings(sh.box(-58, -10, 54, 58))[0]
    treads, shops, rooms, lanes = [], [], [], []
    for sign in (-1, 1):
        stair_pair(k, m, steps, sign, treads)
    for level, y in enumerate(FLOORS):
        goods = k.Room(0)
        sold, areas = shop_row(k, m, goods, level)
        shops.extend(sold)
        walk = CORE
        if level:
            walk = CORE - void
            guards(k, m, level)
        trim = sh.union_all([sh.box(-45, n, 53, n + 0.17) for n in (1, 19.86, 22.58)])
        m.plate(walk - trim, y, TILE)
        m.plate(trim, y, (118, 111, 105))
        rooms.append(rings(sh.union_all([walk, *areas, *(wings if level == 0 else [])], grid_size=0.001)))
        for a, b in [(-42, -1), (1, 50)]:
            lanes.append([[*pt(x, z), y] for x, z in [(a, 1.52), (b, 1.52), (b, 20.7), (a, 20.7)]])
        for a, b in [(-1, 14), (23.8, 24.8)] if level == 0 else [(-1, 24.8)]:
            screen(k, m, (-45, a), (-45, b), y, 5.33, RIM)
        screen(k, m, (53, -1), (53, 24.8), y, 5.33, RIM)
        m.plate(CORE - void, CEILINGS[level], RIM, -1)
        for n in (0.25, 16.84, 23.42):
            for x in range(-43, 52, 4):
                f.box(x - 1.81, x + 1.81, CEILINGS[level] - 0.088, CEILINGS[level], n - 0.09, n + 0.09, GLOW, "t")
        # Timber reveals, pale piers and a thin band of light under each bridge.
        for x in (-38.4, -20.4, 20.4, 38.4):
            for z in (4.38, 14.61):
                f.box(x - 0.37, x + 0.37, y, CEILINGS[level], z - 0.37, z + 0.37, WOOD, "tb")
                f.box(x - 0.41, x + 0.41, y, y + 0.18, z - 0.41, z + 0.41, STEEL, "b")
                m.solid(*pt(x, z), 0.485, y, CEILINGS[level])
        write_ultra_asset(
            goods,
            f"osm_square_karpos_goods_{level}",
            *ORIGIN,
            bounds,
            extra=dict(inside=True, solids=goods.solids),
            **LABEL,
        )
    for hole in WELLS:
        x0, z0, x1, z1 = hole.bounds
        y = CEILINGS[-1]
        m.plate(hole, y + 0.15, (175, 201, 218), -1)
        for x in np.linspace(x0, x1, 12):
            f.box(x - 0.045, x + 0.045, y - 0.16, y + 0.14, z0, z1, STEEL, "t")
        for z in (4, 8, 11, 15):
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
        voids=[holes, holes],
        lanes=lanes,
        lighting=[*ORIGIN, C, S, [[-45, -9.2, 53, 33], [-56.3, 14, -45, 24], [31, 33, 43, 56.9]]],
    )
    write_ultra_asset(steps, "osm_square_karpos_steps", *ORIGIN, bounds, extra=dict(noShape=True), **LABEL)
    write_ultra_asset(
        m,
        "osm_square_karpos_inside",
        *ORIGIN,
        bounds,
        extra=dict(inside=True, hall=hall, solids=m.solids),
        **LABEL,
    )
