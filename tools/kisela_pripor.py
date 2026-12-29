"""Pripor: Hotel Nais and the local water works.
Macedonian Hotels' Skopje gallery shows the high entrance stair, yellow
upper facade, green banquet storey, white reclothed chairs, blue napery
and long red table runners. Dining layout, counter and side walls estimated.
"""

import math
import sys
from pathlib import Path
import numpy as np
import shapely as sh

sys.path[:0] = ["src", "tools"]
from kisela_boris import build_world, approach, DISTRICT
from gazibaba_industry import Plan, Wall, Front, walls
from kisela_dunja import glass
from kisela_works import pitched
from square_kit import write_ultra_asset

NAIS, PUMP = 140100510, 124047331
SITES = {NAIS: ("Nais", "Хотел Наис"), PUMP: ("Pumpi", "Водоводни пумпи")}
LEVEL = 86.22
DOOR = 7.8
MINT = (175, 204, 182)
LEMON = (233, 216, 141)
IRON = (52, 57, 55)
TILE = (161, 81, 56)
CREAM = (236, 227, 209)
LIGHT = (255, 238, 202)
WOOD = (111, 70, 44)
RED = (154, 41, 46)
STONE = (155, 151, 143)


def rail(m, x, d1, d2, y1, y2):
    for t in np.linspace(0, 1, 1 + math.ceil(abs(d2 - d1) / 0.54)):
        d = d1 + t * (d2 - d1)
        y = y1 + t * (y2 - y1)
        m.pipe(m.loc(x, y - 0.16, d), m.loc(x, y + 1.02, d), 0.028, 0.028, IRON, n=7)
        m.solid(*m.pt(x, d), 0.09, y - 0.15, y + 1.08)
    for h in [0.25, 0.61, 1.04]:
        m.pipe(m.loc(x, y1 + h, d1), m.loc(x, y2 + h, d2), 0.034, 0.034, IRON, n=7)


def stairs(m):
    # A two-sided railing, continuous carpet and stone edges. Absolute
    # elevations let the street grade terminate exactly at the first riser.
    f = m.frame
    f.box(0.56, 9.74, 82.8, LEVEL - 0.12, -2.14, 0.18, MINT, "f")
    f.sheet(0.56, 5.96, 82.8, LEVEL - 0.12, -2.14, MINT)
    f.box(0.54, 9.76, LEVEL - 0.12, LEVEL, -2.19, 0.06, STONE)
    for k in range(6):
        y = LEVEL - 0.17 * k
        d = -2.16 - k * 0.36
        # Do not generate full-depth hidden risers. Their coincident faces
        # otherwise become solid columns when the collision cells are sampled.
        f.box(5.96, 9.64, y - 0.17, y, d - 0.36, d, STONE, "bk")
        for side in [5.96, 9.58]:
            f.box(side, side + 0.06, 82.82, y - 0.17, d - 0.36, d, STONE, "bt")
        f.box(6.96, 8.64, y - 0.17, y + 0.011, d - 0.372, d, RED, "bk")
    f.box(6.96, 8.64, LEVEL + 0.002, LEVEL + 0.011, -2.16, 0.03, RED)
    for x in [6.02, 9.59]:
        rail(m, x, -4.29, -2.18, LEVEL - 0.85, LEVEL)
    for x in [0.68, 9.61]:
        rail(m, x, -2.14, -0.12, LEVEL, LEVEL)
    for x in np.linspace(0.7, 5.91, 13):
        m.pipe(m.loc(x, LEVEL, -2.11), m.loc(x, LEVEL + 1.02, -2.11), 0.024, 0.024, IRON, n=6)
        m.solid(*m.pt(x, -2.11), 0.09, LEVEL, LEVEL + 1)
    for h in [0.23, 0.61, 1.04]:
        m.pipe(m.loc(0.68, LEVEL + h, -2.11), m.loc(6.02, LEVEL + h, -2.11), 0.031, 0.031, IRON, n=7)


def hotel_shell(m, y):
    front = Wall(m, m.ring[2], m.ring[1], m.pt(DOOR, -4))
    front.wall(-2, y + 7.86, [(DOOR, y, 3.22, 2.77, False)], MINT, depth=0.17)
    for a, b in [(0, 5.89), (9.68, front.L)]:
        front.bar(a, b, y + 3.26, y + 7.91, 0, 0.13, LEMON)
        for u in [a + 1.49, a + 2.85]:
            front.bar(u - 0.5, u + 0.5, y + 4.49, y + 6.44, 0.12, 0.19, CREAM)
            front.quad(u - 0.42, u + 0.42, y + 4.6, y + 6.36, 0.213, (53, 74, 83), mat=2, light=m.pane())
            front.bar(u - 0.41, u + 0.41, y + 5.97, y + 6.03, 0.21, 0.239, CREAM)
        front.bar(a, b, y + 7.84, y + 8.02, 0.04, 0.32, IRON)
    glass(front, 1.13, 3.08, y + 0.03, 2.79, 2, 0)
    glass(front, 9.8, 14.54, y + 0.59, 2.49, 5, 0, True)
    glass(front, 6, 9.58, y + 3.74, 3.36, 4, 0)
    front.bar(5.91, 9.67, y + 3.11, y + 3.68, 0, 0.79, IRON)
    for u in [5.95, 9.6]:
        front.bar(u - 0.077, u + 0.077, y - 0.23, y + 8, 0.01, 0.68, IRON)
    for u in np.linspace(6, 9.58, 13):
        front.bar(u, u + 0.034, y + 3.69, y + 4.73, 0.65, 0.71, IRON)
    front.bar(5.94, 9.67, y + 4.7, y + 4.77, 0.63, 0.74, WOOD)
    for u in [6.34, 9.21]:
        front.bar(u - 0.15, u + 0.15, y + 3.03, y + 3.12, 0.24, 0.62, LIGHT, light=m.pane())
    for j, w in enumerate(walls(m, m.ring)):
        if j == 1:
            continue
        w.quad(0, w.L, -2.19, y + 3.26, 0, MINT)
        w.quad(0, w.L, y + 3.26, y + 7.94, 0, LEMON)
        w.bar(0, w.L, y + 7.84, y + 8.08, 0.01, 0.38, IRON)
        count = round(w.L / 4.08)
        for k in range(count):
            u = (k + 0.5) * w.L / count
            glass(w, u - 1.42, u + 1.42, y + 0.81, 2.06, 3, k, True)
            glass(w, u - 0.77, u + 0.77, y + 4.64, 1.97, 2, k)
            if k % 3 == 0:
                w.m.pipe(w.at(u - 1.64, -1.7, 0.17), w.at(u - 1.64, y + 7.92, 0.17), 0.077, 0.077, STONE, n=7)
            if k % 3 == 2:
                w.bar(u - 0.45, u + 0.45, y + 3.66, y + 4.21, 0.04, 0.42, CREAM)
                for v in np.arange(3.75, 4.2, 0.09):
                    w.quad(u - 0.38, u + 0.21, y + v, y + v + 0.043, 0.438, IRON)
    # Main hip, street gable, three shallow dormers and lower rear hall.
    h = y + 8.04
    m.slab(m.area, h - 0.19, TILE)
    for x in [0, 14.9]:
        m.pane([(x, h, 0), (x, h, 23.2), (7.52, h + 2.65, 17.1), (7.52, h + 2.65, 6)], TILE, (0, 1, 0))
    for d, v in [(0, 6), (23.2, 17.1)]:
        m.pane([(0, h, d), (14.9, h, d), (7.52, h + 2.65, v)], TILE, (0, 1, 0))
    pitched(m, 0, 14.7, 23.18, 33.69, h, 1.92, (135, 71, 51))
    pitched(m, 5.8, 9.8, -0.52, 3.07, h, 1.12, IRON)
    glass(front, 5.95, 9.64, y + 6.59, 1.39, 4, 2)
    for d in [5.4, 10.2, 15]:
        pitched(m, d, d + 2.77, 10.84, 14.94, h, 1.55, TILE, True)
        m.frame.box(14.86, 14.96, h + 0.02, h + 0.76, d + 0.72, d + 2.01, IRON)


def dinner(hall, seat, x, d, count):
    f = Front(hall, x, d, (1, 0), (0, 1), LEVEL)
    end = count * 0.88
    f.box(-0.65, 0.65, 0.04, 0.77, 0, end, CREAM)
    f.box(-0.71, 0.71, 0.765, 0.813, -0.04, end + 0.04, (248, 244, 234))
    f.box(-0.21, 0.21, 0.814, 0.824, 0, end, RED if count == 5 else (100, 125, 179))
    for j in range(count):
        u = 0.44 + 0.88 * j
        for side in [-1, 1]:
            c = side * 1.03
            f.box(c - 0.26, c + 0.26, 0.045, 0.466, u - 0.26, u + 0.26, (217, 199, 173))
            v = c + side * 0.24
            f.box(v - 0.052, v + 0.052, 0.41, 1.04, u - 0.27, u + 0.27, CREAM)
            f.box(v - 0.063, v + 0.063, 0.67, 0.81, u - 0.28, u + 0.28, (185, 157, 126))
            if j in [1, 3]:
                seat.append([*hall.pt(x + c, d + u), math.atan2(-side * hall.t[1], -side * hall.t[0])])
            px = x + side * 0.43
            a, b = hall.pt(px, d + u)
            hall.pipe(
                (a, LEVEL + 0.815, b),
                (a, LEVEL + 0.843, b),
                0.128,
                0.148,
                (244, 239, 220),
                n=10,
            )
            a, b = hall.pt(x + side * 0.23, d + u + 0.19)
            hall.pipe(
                (a, LEVEL + 0.825, b),
                (a, LEVEL + 0.981, b),
                0.035,
                0.041,
                (176, 193, 201),
                n=7,
                mat=2,
            )
            f.box(side * 0.43 - 0.023, side * 0.43 + 0.023, 0.816, 0.851, u - 0.25, u - 0.171, STONE)


def banquet(q, out_root):
    m = Plan(q, NAIS)
    m.lit = True
    stairs(m)
    f = Front(m, 0, 0, (1, 0), (0, 1), LEVEL)
    area = sh.box(0.15, 0, 11.14, 10.94)
    m.slab(area, LEVEL, (110, 70, 63))
    m.slab(area, LEVEL + 3.21, CREAM, -1)
    for a, b in [(0.15, 6.19), (9.41, 11.14)]:
        f.box(a, b, 0, 3.2, 0.01, 0.14, CREAM)
    f.box(6.19, 9.41, 2.77, 3.22, 0.01, 0.14, WOOD)
    for x in [0.15, 10.96]:
        f.box(x, x + 0.18, 0, 3.21, 0, 10.9, CREAM)
        for d in np.arange(0.84, 8, 3.93):
            u = 0.35 if x < 1 else 10.78
            f.box(u, u + 0.15, 0.68, 2.74, d, d + 2.83, (113, 126, 133))
            for v in [d, d + 2.39]:
                for j in range(5):
                    f.box(
                        u - 0.054, u + 0.214, 0.26, 2.88, v + 0.091 * j, v + 0.091 * j + 0.085, (217, 197, 173)
                    )
    f.box(0.15, 11.14, 0, 3.22, 10.78, 10.94, WOOD)
    for p, r in [((0.24, 0), (0.24, 10.8)), ((11.02, 0), (11.02, 10.8)), ((0.24, 10.8), (11.02, 10.8))]:
        for x, d in np.linspace(p, r, math.ceil(math.dist(p, r) / 0.29) + 1):
            m.solid(*m.pt(x, d), 0.14, LEVEL, LEVEL + 3.22)
    for x in np.arange(1.46, 11, 2.43):
        for d in np.arange(1.25, 10, 3.06):
            f.box(x - 0.21, x + 0.21, 3.096, 3.214, d - 0.21, d + 0.21, LIGHT)
    seats = []
    dinner(m, seats, 3.07, 2.46, 5)
    dinner(m, seats, 3.07, 7.61, 3)
    f.box(5.23, 10.27, 0, 1.04, 7.86, 8.78, WOOD)
    f.box(5.14, 10.36, 1.03, 1.12, 7.78, 8.84, CREAM)
    f.box(6.16, 6.91, 1.12, 1.47, 8.21, 8.37, IRON)
    for x in np.arange(4.21, 10.8, 0.4):
        f.box(x, x + 0.18, 1.23, 1.69, 10.28, 10.53, (83, 106, 65) if int(x) % 2 else RED)
    f.box(3.84, 11.06, 1.09, 1.24, 10.15, 10.77, CREAM)
    x, z = m.pt(DOOR, 9.64)
    shop = dict(
        x=x,
        z=z,
        y=LEVEL,
        h=math.atan2(-m.n[1], -m.n[0]),
        kind="mehana",
        seller=24,
        name="Ресторан Наис",
        at=m.pt(DOOR, 6.56),
        seats=seats,
    )
    lanes = [[[*m.pt(u, v), LEVEL] for u, v in [(6.12, 2.58), (9.03, 2.58), (9.03, 5.85), (6.12, 5.85)]]]
    room = [m.pt(u, v) for u, v in area.exterior.coords[:-1]]
    plan = dict(
        floors=[LEVEL],
        ceilings=[LEVEL + 3.21],
        rooms=[[room]],
        voids=[],
        lanes=lanes,
        shops=[shop],
        doors=[[*m.pt(DOOR, 0), *(-m.n)]],
        moving=[],
        perches=[],
        lighting=[*m.o, *m.t, [[0.15, -10.94, 11.14, 0]]],
    )
    write_ultra_asset(
        m,
        "osm_square_nais_inside",
        m.cx,
        m.cz,
        room,
        out_root=out_root,
        address=SITES[NAIS][1],
        district=DISTRICT,
        status="Pripor banquet hall",
        elevation_mode="absolute",
        extra=dict(inside=True, hall=plan, solids=m.solids),
    )
    print("Walk", [(m.pt(DOOR, d), d) for d in [-13, -5, -4.32, -2.16, 0, 2.4, 6.56]])


def utility(m, base, W):
    h = 6.01
    for j, w in enumerate(walls(m, m.ring)):
        w.quad(0, w.L, -4, h, 0, STONE)
        w.bar(0, w.L, h - 0.15, h + 0.12, -0.07, 0.23, IRON)
        count = round(w.L / 4.62)
        for k in range(count):
            x = (k + 0.5) * w.L / count
            y = W.th(*w.at(x, 0, 0.24)[::2]) - base
            w.bar(x - 2, x - 1.74, y - 0.21, h, 0, 0.19, CREAM)
            if j == 3 and k in [1, 9]:
                w.bar(x - 1.41, x + 1.41, y - 0.23, y + 3.76, 0, 0.18, IRON)
                for v in np.arange(y + 0.32, y + 3.56, 0.36):
                    w.quad(x - 1.29, x + 1.29, v, v + 0.32, 0.21, (100, 114, 106))
            else:
                w.bar(x - 1.36, x + 1.36, 3.7, 5.14, 0, 0.12, IRON)
                for v in np.arange(3.74, 5, 0.155):
                    w.quad(x - 1.29, x + 1.29, v, v + 0.092, 0.148, (115, 123, 128))
    m.slab(m.area, h - 0.02, STONE)
    for a, b in [(0, 9), (9, 17.3), (17.3, 25.6), (25.6, 33.8), (33.8, 42.4), (42.4, 51.42)]:
        pitched(m, a, b, 0, 18, h, 1.19 if a in [0, 42.4] else 0.71, (180, 178, 169))


def generate(out_root=Path("assets/buildings")):
    W, sites = build_world(SITES)
    for i, q in sites.items():
        assert len(q) == 4
        if i == NAIS:
            # The photographed southeast door is beyond the baked world.
            # Mirror the entrance on the opposite end and keep the public
            # dining room on the usable side of the z=4000 boundary.
            q = q[1:] + q[:1]
        m = Plan(q, i)
        base = float(W.th_v(*np.array(q).T).mean())
        gates = []

        def rect(a, b, u, v):
            return sh.Polygon([m.pt(x, d) for x, d in [(a, u), (a, v), (b, v), (b, u)]])

        if i == NAIS:
            hotel_shell(m, LEVEL - base)
            banquet(q, out_root)
            gates = [[m.pt(DOOR + s, d) for s, d in [(-1.54, -1), (1.54, -1), (1.54, 1), (-1.54, 1)]]]
            pads = [rect(-5.4, 10.1, -6.31, -4.25), rect(-5.42, 0, -5.7, 9.02)]
        else:
            utility(m, base, W)
            pads = [rect(-1.4, 52.8, 18, 21.46), rect(5, 10, 20, 25), rect(44, 48, 20, 25)]
        approach(m, W, sh.union_all(pads), SITES[i], out_root)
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
            status="Pripor",
        )


if __name__ == "__main__":
    generate()
