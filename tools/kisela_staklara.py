"""Staklara service street and two adjoining event venues.
Vezilka's gallery shows an illuminated arcade, hedges, dark hall and layered
chandeliers. Denicija public photos show white chairs and pink ceiling washes.
Both buildings have expanded since the map survey; fit the banquet spaces and
garden to the baked parcels and mark these as inferred.
"""

import math
import sys
from pathlib import Path
import numpy as np
import shapely as sh

sys.path[:0] = ["src", "tools"]
from kisela_boris import build_world, approach, DISTRICT
from gazibaba_industry import Plan, Wall, Front, walls, industrial_wall
from square_kit import write_ultra_asset

VEZ, DEN, DAMIL, TEST = 674126648, 674126651, 674126644, 674126645
SITES = {
    VEZ: ("Vezilka", "Везилка"),
    DEN: ("Denicija", "Дениција"),
    DAMIL: ("KristinaDamil", "Кристина Дамил"),
    TEST: ("StaklaraTest", "Технички преглед Стаклара"),
}
IRON = (42, 45, 49)
PALE = (226, 221, 210)
STONE = (155, 150, 143)
BRONZE = (147, 92, 57)
LIGHT = (255, 225, 164)
GLASS = (62, 82, 92)


def arch(w, x, y, r, width, d, col):
    p = np.linspace(0, math.pi, 19)
    for a, b in zip(p, p[1:]):
        w.prism(
            [
                (x + v * math.cos(u), y + v * math.sin(u))
                for u, v in [(a, r), (b, r), (b, r + width), (a, r + width)]
            ],
            d,
            d + 0.12,
            col,
        )


def front(m, W, base, i, y, door, h):
    w = Wall(m, m.ring[2], m.ring[1], m.pt(door, -3))
    dark = i == VEZ
    paint = IRON if dark else PALE
    w.wall(-2, h, [(door, y, 3.54, 3.54, False)], paint, depth=0.17)
    for a, b in [(0.31, door - 2.24), (door + 2.24, w.L - 0.31)]:
        step = (b - a) / 3
        for j in range(3):
            x = a + step * (j + 0.5)
            r = step * 0.42
            w.prism(
                [(x - r, y + 0.36), (x + r, y + 0.36)]
                + [(x + r * math.cos(t), y + 4.09 + r * math.sin(t)) for t in np.linspace(0, math.pi, 19)],
                0.02,
                0.08,
                GLASS,
                mat=2,
                light=m.pane(),
            )
            arch(w, x, y + 4.09, r, 0.11, 0.08, BRONZE)
            for u in [x - r, x + r]:
                w.bar(u - 0.073, u + 0.073, y + 0.32, y + 4.13, 0.061, 0.19, BRONZE)
            w.bar(x - 0.035, x + 0.035, y + 0.38, y + 4.09 + r, 0.09, 0.16, IRON)
            w.bar(x - r, x + r, y + 2.86, y + 2.94, 0.09, 0.16, IRON)
        if dark:
            w.bar(a, b, y - 0.42, y + 0.44, 0.01, 1.04, STONE)
            for u in np.arange(a + 0.38, b - 0.16, 0.52):
                m.ball(
                    w.at(u, y + 0.92, 0.59),
                    (0, 1, 0),
                    0.7 + 0.05 * math.cos(u),
                    0.54,
                    0.56,
                    (57, 86 + int(u) % 12, 44),
                    st=5,
                    sl=7,
                )
                m.solid(*w.at(u, 0, 0.62)[::2], 0.42, y - 0.27, y + 1.6)
    w.bar(0, w.L, h - 0.41, h + 0.08, 0, 0.5, paint)
    w.bar(0, w.L, h - 0.49, h - 0.413, 0.13, 0.42, LIGHT, light=m.pane())
    # Free-standing bronze gateway, with a clear three metre span.
    for s in [-1, 1]:
        x = door + s * 2.08
        g = W.th(*w.at(x, 0, 2.38)[::2]) - base
        w.bar(x - 0.28, x + 0.28, g - 0.14, y + 3.26, 2.19, 2.62, BRONZE)
        w.bar(x - 0.105, x + 0.105, y + 1.5, y + 1.87, 2.62, 2.76, LIGHT, light=m.pane())
        m.solid(*w.at(x, 0, 2.41)[::2], 0.31, g - 0.13, y + 3.26)
        w.bar(door + s * 1.77 - 0.065, door + s * 1.77 + 0.065, y - 0.09, y + 3.56, 0, 0.19, BRONZE)
    arch(w, door, y + 2.41, 1.86, 0.49, 2.37, BRONZE)
    w.bar(door - 2.39, door + 2.39, y + 4.69, y + 4.95, 0.01, 2.66, BRONZE)
    for wj, wall in enumerate(walls(m, m.ring)):
        if wj == 1:
            continue
        wall.quad(0, wall.L, -2.36, h, 0, paint)
        wall.bar(0, wall.L, -2.42, 0.34, 0, 0.08, STONE)
        wall.bar(0, wall.L, h - 0.22, h + 0.08, 0, 0.24, paint)
        for u in np.arange(0.21, wall.L - 0.4, 1.28):
            wall.quad(u, u + 0.046, 0.34, h - 0.24, 0.04, STONE if dark else BRONZE)
        if wj == 3:
            wall.bar(1.46, 4.52, y - 0.61, y + 3.04, 0, 0.17, IRON)
            wall.bar(1.18, 4.79, y + 3.08, y + 3.29, 0.01, 1.21, STONE)
    m.slab(m.area, h - 0.04, PALE)


def table(m, x, d, y, seats, k):
    a, b = m.pt(x, d)
    m.pipe((a, y + 0.028, b), (a, y + 0.78, b), 0.81, 0.85, PALE, n=16)
    m.pipe((a, y + 0.78, b), (a, y + 0.814, b), 0.89, 0.89, (244, 239, 226), n=20)
    m.pipe((a, y + 0.816, b), (a, y + 1.24, b), 0.104, 0.08, BRONZE, n=8)
    m.ball((a, y + 1.31, b), (0, 1, 0), 0.12, 0.19, 0.19, (220, 167, 155), st=4, sl=7)
    for j in range(6):
        t = j * math.tau / 6
        n = np.array([math.cos(t), math.sin(t)])
        f = Front(m, x, d, (-n[1], n[0]), n, y)
        f.box(-0.25, 0.25, 0.04, 0.45, 0.91, 1.37, PALE)
        f.box(-0.228, 0.228, 0.45, 1.05, 1.31, 1.41, (190, 166, 135))
        f.box(-0.192, 0.192, 0.61, 0.97, 1.298, 1.426, PALE)
        u, v = m.pt(x + 1.13 * n[0], d + 1.13 * n[1])
        direction = -n[0] * m.t - n[1] * m.n
        if j == k % 6:
            seats.append([u, v, math.atan2(direction[1], direction[0])])
        u, v = m.pt(x + 0.64 * n[0], d + 0.64 * n[1])
        m.pipe((u, y + 0.815, v), (u, y + 0.843, v), 0.133, 0.151, (241, 240, 234), n=9)
        f.box(-0.208, -0.111, 0.816, 0.863, 0.54, 0.73, (156, 123, 128))


def interior(q, i, door, y, out_root):
    dark = i == VEZ
    m = Plan(q, i)
    m.lit = True
    f = Front(m, 0, 0, (1, 0), (0, 1), y)
    width, end, height = (24.06, 29.3, 5.86) if dark else (18.28, 15.78, 4.85)
    area = sh.box(0.31, 0, width, end)
    m.slab(area, y, (122, 103, 87) if dark else (179, 158, 142))
    m.slab(area, y + height, IRON if dark else PALE, -1)
    for a, b in [(0.31, door - 1.77), (door + 1.77, width)]:
        f.box(a, b, 0, height, 0.01, 0.17, GLASS)
    f.box(door - 1.77, door + 1.77, 3.54, height, 0.01, 0.17, IRON)
    for x in [0.31, width - 0.17]:
        f.box(x, x + 0.17, 0, height, 0.01, end, IRON if dark else PALE)
        side = 1 if x < 1 else -1
        a = x + side * 0.22
        for k in range(3):
            v = height - 1.1 + k * 0.36
            f.box(a - 0.11, a + 0.18, v, v + 0.086, 0.1, end - 0.1, LIGHT if dark else (254, 163, 188))
        for d in np.arange(1, end - 1, 2.67):
            f.box(a - 0.11, a + 0.11, 0.12, height - 1.13, d, d + 0.14, BRONZE)
    f.box(0.31, width, 0, height, end - 0.17, end, BRONZE)
    for p, r in [
        ((0.4, 0), (0.4, end)),
        ((width - 0.09, 0), (width - 0.09, end)),
        ((0.4, end), (width - 0.09, end)),
    ]:
        for x, d in np.linspace(p, r, math.ceil(math.dist(p, r) / 0.29) + 1):
            m.solid(*m.pt(x, d), 0.14, y, y + height)
    for x in np.arange(1.8, width - 1.3, 3.92):
        for d in np.arange(2.1, end - 1, 3.57):
            u, v = m.pt(x, d)
            m.pipe(
                (u, y + height - 0.08, v), (u, y + height - 0.01, v), 0.76, 0.76, STONE if dark else LIGHT, n=12
            )
    # Suspended rings and translucent-coloured light drops above the dance floor.
    for r in [1.32, 2.37, 3.11]:
        for j in range(28):
            t = j * math.tau / 28
            x, d = door + r * math.cos(t), end * 0.48 + r * math.sin(t)
            v = y + height - 1.15 - 0.37 * math.cos(3 * t + r)
            m.pipe(
                m.loc(x, v, d),
                m.loc(x, y + height, d),
                0.035,
                0.037,
                (155, 147, 223) if dark else (233, 158, 173),
                n=5,
                light=1,
            )
    seats = []
    for x in [3.18, width - 3.03]:
        for k, d in enumerate([5, 10, 15, 20, 25] if dark else [4.67, 9.76]):
            table(m, x, d, y, seats, k + int(x))
    depth = end - 2.43
    f.box(door - 2.14, door + 2.14, 0, 1.13, depth - 0.41, depth + 0.41, IRON)
    f.box(door - 2.22, door + 2.22, 1.13, 1.24, depth - 0.49, depth + 0.49, PALE)
    for u in np.arange(door - 2, door + 2, 0.18):
        f.box(u, u + 0.047, 0.06, 1.12, depth - 0.47, depth - 0.41, BRONZE)
    for u in np.arange(door - 1.94, door + 2, 0.37):
        f.box(u, u + 0.13, 1.24, 1.62, depth + 0.18, depth + 0.31, (72, 87, 64))
    x, z = m.pt(door, depth + 1.24)
    shop = dict(
        x=x,
        z=z,
        y=y,
        h=math.atan2(-m.n[1], -m.n[0]),
        kind="mehana",
        seller=24,
        name=SITES[i][1],
        at=m.pt(door, depth - 1.63),
        seats=seats,
    )
    lanes = [
        [
            [*m.pt(u, v), y]
            for u, v in [(6.47, 2.46), (width - 6.28, 2.46), (width - 6.28, depth - 2.26), (6.47, depth - 2.26)]
        ]
    ]
    room = [m.pt(u, v) for u, v in area.exterior.coords[:-1]]
    plan = dict(
        floors=[y],
        ceilings=[y + height],
        rooms=[[room]],
        voids=[],
        lanes=lanes,
        shops=[shop],
        doors=[[*m.pt(door, 0), *(-m.n)]],
        moving=[],
        perches=[],
        lighting=[*m.o, *m.t, [[0.31, -end, width, 0]]],
    )
    write_ultra_asset(
        m,
        "osm_square_" + SITES[i][0].lower() + "_inside",
        m.cx,
        m.cz,
        room,
        out_root=out_root,
        address=SITES[i][1],
        district=DISTRICT,
        status="Staklara dining",
        elevation_mode="absolute",
        extra=dict(
            inside=True,
            hall=plan,
            solids=m.solids,
            dig=[[list(sh.Polygon(room).buffer(-0.27).exterior.coords)[:-1], y - 0.31]],
        ),
    )
    print(i, y, [m.pt(door, d) for d in [-12, -4, 0, 2, depth - 1.63]])


def generate(out_root=Path("assets/buildings")):
    W, sites = build_world(SITES)
    court = []
    for i, q in sites.items():
        assert len(q) == 4
        k = 3 if i == VEZ else 0 if i == TEST else 1
        q = q[k:] + q[:k]
        m = Plan(q, i)
        base = float(W.th_v(*np.array(q).T).mean())
        gates = []

        def rect(a, b, u, v):
            return sh.Polygon([m.pt(x, d) for x, d in [(a, u), (a, v), (b, v), (b, u)]])

        if i in (VEZ, DEN):
            door = 12.34 if i == VEZ else 9.91
            y = float(W.th(*m.pt(door, 0)) + 0.062)
            h = y - base + (7.29 if i == VEZ else 6.62)
            front(m, W, base, i, y - base, door, h)
            interior(q, i, door, y, out_root)
            gates = [[m.pt(door + s, d) for s, d in [(-1.68, -1), (1.68, -1), (1.68, 1), (-1.68, 1)]]]
            court.extend([rect(-2, door * 2, -4.76, 0.02), rect(door - 2.32, door + 2.32, -8.71, -4)])
            if i == VEZ:
                # Common entry apron and central planting ring.
                court.extend([rect(-21, 14, -4.81, -0.15), rect(-22, -18, -27, -3.4)])
                a, b = m.pt(-2.87, -2.65)
                g = W.th(a, b) - base
                if all(not W._road_surface_height(a + u, b + v) for u in (-1, 0, 1) for v in (-1, 0, 1)):
                    m.pipe((a, g - 0.12, b), (a, g + 0.26, b), 1.18, 1.18, STONE, n=28)
                    m.pipe((a, g + 0.24, b), (a, g + 0.31, b), 1.04, 1.04, (75, 61, 44), n=28)
                    m.solid(a, b, 1.09, g, g + 0.65)
                    for j in range(16):
                        t = j * math.tau / 16
                        x, z = a + 0.8 * math.cos(t), b + 0.8 * math.sin(t)
                        m.ball(
                            (x, g + 0.47, z), (0, 1, 0), 0.24, 0.26, 0.25, (65, 98 + j % 5 * 5, 45), st=4, sl=7
                        )
                        m.ball((x, g + 0.72, z), (0, 1, 0), 0.064, 0.126, 0.117, (188, 67, 61), st=3, sl=6)
        else:
            h = 7.1 if i == DAMIL else 6.69
            for j, w in enumerate(walls(m, q)):
                industrial_wall(m, w, W, base, h, PALE if i == DAMIL else STONE, 7.6, j in (1, 3))
            m.slab(m.area, h - 0.04, PALE)
            if i == TEST:
                for x in [5, 13, 20]:
                    m.frame.box(x, x + 2.31, h - 0.08, h + 0.21, 2.7, 50, STONE)
                    for d in np.arange(3, 49, 2.51):
                        m.frame.box(x + 0.1, x + 2.22, h + 0.21, h + 0.29, d, d + 2.39, GLASS)
            approach(m, W, rect(0.42, 22.17, -4.53, 0.1), SITES[i], out_root)
        if i in [DAMIL, DEN, VEZ]:
            for d in np.arange(2, m.area.bounds[3] - 2, 2.28):
                for x in np.arange(1.27, m.area.bounds[2] - 1.74, 1.3):
                    if not m.area.covers(sh.box(x, d, x + 1.24, d + 2.18)):
                        continue
                    m.frame.box(x, x + 1.24, h, h + 0.14, d, d + 2.18, IRON, "b")
                    m.frame.box(
                        x + 0.04, x + 1.2, h + 0.14, h + 0.16, d + 0.05, d + 2.13, (55, 79, 103), "b", mat=2
                    )
        name, address = SITES[i]
        write_ultra_asset(
            m,
            f"osm_{i}_{name}",
            m.cx,
            m.cz,
            q,
            out_root=out_root,
            freestanding=False,
            night_attr="_WINDOW_ID",
            extra=dict(noStairs=True, noSkirt=True, solids=m.solids, gates=gates),
            address=address,
            district=DISTRICT,
            status="Staklara",
        )
    q = sites[VEZ]
    m = Plan(q[3:] + q[:3], VEZ)
    area = sh.union_all(court) - sh.Polygon(sites[DEN]).buffer(0.05)
    approach(m, W, area, SITES[VEZ], out_root)


if __name__ == "__main__":
    generate()
