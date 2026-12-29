"""Usje retail and lodging. Reporter opening photo, 4 October 2017, shows
the blue glazed furniture store beside the PSS vehicle bay. Dron2026 defines
the joint tile roofs and separate Domus approach. Interiors are estimates."""

import math
import sys
from pathlib import Path
import numpy as np
import shapely as sh

sys.path[:0] = ["src", "tools"]
from kisela_boris import build_world, approach, DISTRICT
from kisela_dunja import glass
from kisela_works import pitched
from gazibaba_industry import Plan, Wall, Front, walls
from square_kit import write_ultra_asset

PRIMA, PSS, DOMUS = 374748420, 225863472, 674126653
SITES = {PRIMA: ("PrimaKV", "Прима мебел"), PSS: ("PSSUsje", "ПСС Усје"), DOMUS: ("DomusKV", "Домус")}
IRON = (43, 49, 56)
PALE = (226, 221, 210)
STONE = (155, 150, 143)
OAK = (137, 88, 57)
LIGHT = (255, 231, 186)
BLUE = (32, 62, 107)
RED = (154, 74, 63)
YELLOW = (240, 193, 44)


def shell(m, i, y, h, door):
    w = Wall(m, m.ring[2], m.ring[1], m.pt(door, -3))
    shop = i == PRIMA
    c = BLUE if shop else RED
    w.wall(-2, h, [(door, y, 3.18, 2.93, False)], PALE, depth=0.17)
    for a, b in [(0.22, door - 1.61), (door + 1.61, w.L - 0.21)]:
        glass(w, a, b, y + 0.14, 2.96, round((b - a) / 1.44), 1)
    for u in [door - 1.66, door + 1.66]:
        w.bar(u - 0.085, u + 0.085, y - 0.15, y + 3.16, 0, 0.25, IRON)
        w.bar(u - 0.17, u + 0.17, y + 2.99, y + 3.09, 0.61, 1.04, LIGHT, light=m.pane())
    w.bar(door - 2.2, door + 2.2, y + 3.07, y + 3.26, 0.03, 1.36, IRON)
    if shop:
        for u in np.linspace(0.13, w.L - 0.13, 4):
            w.bar(u - 0.13, u + 0.13, y - 0.36, h, 0.11, 0.44, BLUE)
        glass(w, 0.29, w.L - 0.36, y + 4.41, 2.9, 14, 2)
        w.bar(0.15, w.L - 0.18, y + 3.35, y + 4.26, 0.03, 0.24, YELLOW)
        w.bar(w.L * 0.26, w.L * 0.76, h - 0.61, h + 0.87, 0.28, 0.49, YELLOW)
    else:
        for v in [4.21, 7.37]:
            for u in [1.73, 4.92, 8.34, 11.44]:
                glass(w, u - 1.08, u + 1.08, y + v, 1.96, 2, int(u), True)
            w.bar(0.06, w.L - 0.06, y + v - 0.28, y + v - 0.13, 0.02, 0.22, RED)
        w.bar(0.13, w.L - 0.15, y + 3.27, y + 3.62, 0.02, 0.26, IRON)
    w.bar(0, w.L, h - 0.69, h + 0.26, 0, 0.28, c)
    for j, w in enumerate(walls(m, m.ring)):
        if j == 1:
            continue
        w.quad(0, w.L, -2.14, h, 0, PALE)
        w.bar(0, w.L, -2.25, 0.48, 0, 0.056, STONE)
        w.bar(0, w.L, h - 0.32, h + 0.11, 0, 0.21, c)
        if j == 2 and shop:
            continue
        count = round(w.L / 3.91)
        for k in range(count):
            u = (k + 0.5) * w.L / count
            for v in [1.42, 5.08] if shop else [1.05, 4.28, 7.37]:
                glass(w, u - 1.18, u + 1.18, y + v, 1.94, 2, k)
            if k % 3 == 0:
                w.m.pipe(w.at(u - 1.51, -1.62, 0.14), w.at(u - 1.51, h, 0.14), 0.07, 0.07, IRON, n=7)
            if not shop and k % 2 == 1:
                w.bar(u - 0.52, u + 0.52, y + 6.53, y + 7.13, 0.04, 0.47, (179, 172, 164))
                for v in np.arange(6.6, 7.08, 0.085):
                    w.quad(u - 0.38, u + 0.36, y + v, y + v + 0.037, 0.49, IRON)
    m.slab(m.area, h - 0.04, PALE)
    if shop:
        pitched(m, 0.44, 19.74, 0, 25.55, h, 1.86, RED)
    else:
        for u in [4.8, 7.12]:
            m.frame.box(u, u + 1.7, h, h + 0.61, 7.58, 9.43, STONE)
            for a in np.arange(u + 0.11, u + 1.57, 0.14):
                m.frame.box(a, a + 0.074, h + 0.61, h + 0.67, 7.71, 9.33, IRON)


def service(m, h):
    for j, w in enumerate(walls(m, m.ring)):
        w.quad(0, w.L, -2.12, h, 0, STONE)
        w.bar(0, w.L, h - 0.31, h + 0.09, 0, 0.17, RED)
        if j in [1, 3]:
            w.bar(0.49, w.L - 0.49, -0.31, h - 1, 0, 0.17, IRON)
            for v in np.arange(0.13, h - 1.12, 0.29):
                w.quad(0.6, w.L - 0.58, v, v + 0.25, 0.21, (99, 106, 109))
            for u in np.arange(1.13, w.L - 1, 0.98):
                w.quad(u, u + 0.83, 1.72, 2.13, 0.24, (66, 82, 92), mat=2, light=m.pane())
            w.bar(0.28, w.L - 0.28, h - 1, h - 0.79, 0, 1.47, IRON)
            for x in [0.68, w.L - 0.92]:
                for k in range(6):
                    w.bar(x, x + 0.22, k * 0.25, k * 0.25 + 0.25, 0.17, 0.28, YELLOW if k % 2 else IRON)
        elif j == 0:
            for u in np.arange(0.71, w.L - 3, 3.82):
                glass(w, u, u + 3.13, h - 2.26, 1.53, 3, int(u))
    m.slab(m.area, h - 0.04, STONE)
    pitched(m, 0, 8.73, 0, 25.5, h, 1.13, RED)


def suite(f, x, d, tone):
    # Upholstered sofa, armrests, cushions, coffee table and reading lamp.
    f.box(x - 1.32, x + 1.32, 0.08, 0.42, d - 0.54, d + 0.46, tone)
    for u in [x - 0.77, x, x + 0.77]:
        f.box(u - 0.363, u + 0.363, 0.42, 0.54, d - 0.54, d + 0.26, tone)
        f.box(u - 0.36, u + 0.36, 0.51, 1.07, d + 0.23, d + 0.41, tone)
    for u in [x - 1.23, x + 1.23]:
        f.box(u - 0.086, u + 0.086, 0.41, 0.76, d - 0.53, d + 0.45, tone)
    f.box(x - 0.68, x + 0.68, 0.43, 0.51, d - 1.69, d - 1.02, OAK)
    for u in [x - 0.56, x + 0.56]:
        f.box(u - 0.05, u + 0.05, 0.02, 0.46, d - 1.63, d - 1.11, IRON)
    f.box(x - 0.35, x - 0.11, 0.51, 0.558, d - 1.56, d - 1.18, PALE)
    f.box(x + 0.14, x + 0.29, 0.51, 0.69, d - 1.49, d - 1.32, STONE)


def public_room(q, i, door, y, out_root):
    shop = i == PRIMA
    m = Plan(q, i)
    m.lit = True
    f = Front(m, 0, 0, (1, 0), (0, 1), y)
    a, b, end = (1.34, 19.34, 21.43) if shop else (1.84, 11.53, 9.31)
    area = sh.box(a, 0, b, end)
    m.slab(area, y, (177, 151, 121))
    m.slab(area, y + 3.58, PALE, -1)
    for u, v in [(a, door - 1.59), (door + 1.59, b)]:
        f.box(u, v, 0, 3.58, 0.01, 0.17, (88, 103, 112))
    f.box(door - 1.59, door + 1.59, 2.93, 3.58, 0.01, 0.17, IRON)
    for x in [a, b - 0.17]:
        f.box(x, x + 0.17, 0, 3.58, 0.01, end, PALE)
    f.box(a, b, 0, 3.58, end - 0.17, end, OAK)
    for p, r in [((a, 0), (a, end)), ((b, 0), (b, end)), ((a, end), (b, end))]:
        for x, d in np.linspace(p, r, math.ceil(math.dist(p, r) / 0.29) + 1):
            m.solid(*m.pt(x, d), 0.14, y, y + 3.58)
    for x in np.arange(a + 1.02, b - 0.52, 2.49):
        for d in np.arange(1, end - 1, 2.66):
            f.box(x - 0.18, x + 0.18, 3.45, 3.57, d, d + 0.81, LIGHT)
    if shop:
        for x in [5.67, 14.94]:
            for d, c in [(6.34, (97, 105, 109)), (11.02, (169, 134, 94)), (15.32, (81, 109, 108))]:
                suite(f, x, d, c)
        for u in [1.63, 18.42]:
            for d in np.arange(1.12, 19.3, 1.61):
                f.box(u, u + 0.61, 0.03, 2.48, d, d + 1.55, OAK)
                for v in [d + 0.12, d + 0.86]:
                    f.box(u - 0.04, u + 0.65, 0.12, 2.37, v, v + 0.66, PALE)
                    f.box(u - 0.11, u + 0.72, 0.96, 1.19, v + 0.45, v + 0.49, IRON)
    else:
        suite(f, 3.59, 5.45, (136, 91, 67))
        for u in [4.86, 5.53, 6.2, 6.87, 7.54]:
            f.box(u, u + 0.53, 1.41, 2.56, end - 0.26, end - 0.17, IRON)
            for v in np.arange(1.52, 2.53, 0.21):
                f.box(u + 0.07, u + 0.44, v, v + 0.12, end - 0.33, end - 0.25, PALE)
    depth = end - 2.39
    f.box(door - 1.93, door + 1.93, 0, 1.06, depth - 0.39, depth + 0.39, OAK)
    f.box(door - 2.02, door + 2.02, 1.06, 1.18, depth - 0.49, depth + 0.49, PALE)
    f.box(door - 0.95, door - 0.32, 1.18, 1.61, depth - 0.12, depth + 0.07, IRON)
    f.box(door - 0.89, door - 0.38, 1.21, 1.56, depth + 0.07, depth + 0.09, (87, 125, 149))
    x, z = m.pt(door, depth + 1.26)
    shops = (
        [
            dict(
                x=x,
                z=z,
                y=y,
                h=math.atan2(-m.n[1], -m.n[0]),
                kind="gradezen",
                seller=24,
                name="Прима мебел",
                at=m.pt(door, depth - 1.68),
                seats=[],
            )
        ]
        if shop
        else []
    )
    route = (
        [(8.64, 2.43), (11.98, 2.43), (11.98, 16.61), (8.64, 16.61)]
        if shop
        else [(6.41, 1.86), (9.81, 1.86), (9.81, 4.71), (6.41, 4.71)]
    )
    room = [m.pt(u, v) for u, v in area.exterior.coords[:-1]]
    plan = dict(
        floors=[y],
        ceilings=[y + 3.58],
        rooms=[[room]],
        voids=[],
        lanes=[[[*m.pt(u, v), y] for u, v in route]],
        shops=shops,
        doors=[[*m.pt(door, 0), *(-m.n)]],
        moving=[],
        perches=[],
        lighting=[*m.o, *m.t, [[a, -end, b, 0]]],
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
        status="Usje",
        elevation_mode="absolute",
        extra=dict(
            inside=True,
            hall=plan,
            solids=m.solids,
            dig=[[list(sh.Polygon(room).buffer(-0.27).exterior.coords)[:-1], y - 0.31]],
        ),
    )
    print(i, y, [m.pt(door, d) for d in [-16, -4, 0, 2, depth - 1.68]])


def generate(out_root=Path("assets/buildings")):
    W, sites = build_world(SITES)
    for i, q in sites.items():
        assert len(q) == 4
        k = {PSS: 2, PRIMA: 3, DOMUS: 0}[i]
        q = q[k:] + q[:k]
        m = Plan(q, i)
        base = float(W.th_v(*np.array(q).T).mean())
        gates = []

        def rect(a, b, u, v):
            return sh.Polygon([m.pt(x, d) for x, d in [(a, u), (a, v), (b, v), (b, u)]])

        if i == PSS:
            service(m, 5.66)
        else:
            door = 10.14 if i == PRIMA else 7.07
            y = float(W.th(*m.pt(door, 0)) + 0.062)
            h = y - base + (8.31 if i == PRIMA else 10.37)
            shell(m, i, y - base, h, door)
            public_room(q, i, door, y, out_root)
            gates = [[m.pt(door + s, d) for s, d in [(-1.54, -1), (1.54, -1), (1.54, 1), (-1.54, 1)]]]
            pads = (
                [rect(-2, 20, -4.88, 0.01), rect(8, 12, -14, -4), rect(-2.51, 0.02, -4.1, 25)]
                if i == PRIMA
                else [rect(-0.42, 12.88, -4.55, 0.09), rect(5.7, 9.14, -15.27, -3)]
            )
            approach(m, W, sh.union_all(pads) - sh.Polygon(sites[PSS]).buffer(0.05), SITES[i], out_root)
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
            status="Usje",
        )


if __name__ == "__main__":
    generate()
