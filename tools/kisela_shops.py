"""Kisela Voda street retail. The two attached red hips on Narodni Heroi,
distinct east canopies, and the separate silver roof by Dunja are from
Dron2026. Street glazing, fixtures, tenant layout and heights are inferred.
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

DM, KIT, TIN = 120656727, 223381752, 844278429
SITES = {DM: ("DMKV", "Дрогерија ДМ"), KIT: ("KitGoKV", "Кит Го"), TIN: ("TinexKV", "Тинекс")}
TRIM = {DM: (54, 87, 135), KIT: (172, 58, 51), TIN: (213, 115, 41)}
STEEL = (56, 65, 68)
IRON = (42, 48, 53)
STONE = (157, 153, 146)
CREAM = (235, 229, 218)
LIGHT = (255, 247, 222)
OAK = (165, 117, 86)


def roof(m, i, h):
    m.slab(m.area, h - 0.04, STONE)
    if i == TIN:
        for a, b, y, rise in [(-10.2, -1.7, h, 1.12), (-1.7, 17.7, h + 0.69, 1.66), (17.7, 26.24, h, 1.12)]:
            pitched(m, a, b, 0, 23, y, rise, (182, 190, 192))
            if y > h:
                m.frame.box(a, b, h - 0.12, y, 0, 23, STEEL)
        m.frame.box(-9.68, -1.02, h - 0.58, h - 0.43, 23, 30.4, STONE)
        return
    width = m.area.bounds[2] - 0.1
    depth = m.area.bounds[3]
    top = h + (3.42 if i == DM else 2.61)
    peak = (width * 0.5, top, depth * 0.5)
    vertices = [(0, h, 0), (width, h, 0), (width, h, depth), (0, h, depth)]
    for j, (a, b) in enumerate(zip(vertices, vertices[1:] + vertices[:1])):
        m.pane([a, b, peak], (134 + j * 7, 61 + j * 6, 56 + j * 5), (0, 1, 0))
        m.pipe(m.loc(*a), m.loc(*peak), 0.104, 0.094, (182, 111, 92), n=7)
        for t in np.arange(0.05, 0.98, 0.054):
            low = np.array(a) * (1 - t) + np.array(b) * t
            high = low * 0.17 + np.array(peak) * 0.83
            m.pipe(m.loc(*low), m.loc(*high), 0.026, 0.018, (112, 64, 58), n=5)
    if i == KIT:
        m.frame.box(11, 14, h + 1.93, h + 2.86, 3, 6, STEEL)
        for j in np.arange(11.04, 13.88, 0.18):
            m.frame.box(j, j + 0.084, h + 2.86, h + 2.94, 3.05, 5.92, STONE)


def outside(m, i, h, y, door):
    w = Wall(m, m.ring[2], m.ring[1], m.pt(door, -3))
    w.wall(-2, h, [(door, y, 3.31, 2.95, False)], STONE, depth=0.17)
    for a, b in [(0.21, door - 1.74), (door + 1.74, w.L - 0.19)]:
        if b - a > 0.44:
            glass(w, a, b, y + 0.25, 2.91, max(1, round((b - a) / 1.44)), 2)
            w.quad(a, b, y + 0.87, y + 1.02, 0.16, TRIM[i])
    w.bar(0, w.L, y + 3.32, h, 0.02, 0.28, TRIM[i])
    w.bar(0, w.L, y + 3.21, y + 3.32, 0.03, 0.35, CREAM)
    for x in np.arange(0.68, w.L - 0.1, 1.32):
        w.quad(x, x + 0.02, y + 3.36, h - 0.04, 0.292, STEEL)
    a, b = max(0.02, door - 3.23), min(w.L - 0.02, door + 3.23)
    w.bar(a, b, y + 3.12, y + 3.28, 0.01, 2.55, STONE)
    w.bar(a, b, y + 3.24, y + 3.47, 2.42, 2.65, CREAM)
    for u in [door - 1.74, door + 1.74]:
        w.bar(u - 0.083, u + 0.083, y - 0.21, y + 3.16, 0, 0.24, IRON)
        w.bar(u - 0.26, u + 0.26, y + 3.02, y + 3.13, 1.23, 1.69, LIGHT, light=m.pane())
    for j, w in enumerate(walls(m, m.ring)):
        if j == 1:
            continue
        w.quad(0, w.L, -2.16, h, 0, CREAM)
        w.bar(0, w.L, -2.21, 0.41, 0, 0.075, STEEL)
        w.bar(0, w.L, h - 0.31, h + 0.046, 0.02, 0.19, TRIM[i])
        for u in np.arange(0.26, w.L - 0.2, 1.27):
            w.quad(u, u + 0.023, 0.41, h - 0.3, 0.029, STONE)
        if i == DM and j == 0 or i == TIN and j == 2:
            glass(w, 0.25, w.L - 0.26, y + 0.23, 2.97, round(w.L / 1.53), 1)
            w.bar(0.19, w.L - 0.12, y + 3.24, y + 3.46, 0.01, 2.13, STONE)
        elif j == 3:
            x = w.L * 0.5
            w.bar(x - 1.84, x + 1.84, y - 0.54, y + 3.66, 0, 0.21, STEEL)
            for v in np.arange(0.21, 3.54, 0.22):
                w.quad(x - 1.7, x + 1.7, y + v, y + v + 0.18, 0.22, STONE)
            w.bar(x - 2, x + 2, y + 3.73, y + 3.95, 0.01, 1.42, STEEL)
        for x in np.arange(0.2, w.L - 0.13, 8):
            m.pipe(w.at(x, -1.62, 0.17), w.at(x, h, 0.17), 0.07, 0.07, STEEL, n=7)


def stock(f, x, d, count, i):
    c = TRIM[i]
    f.box(x - 0.28, x + 0.28, 0, 1.81, d, d + count * 0.52, CREAM)
    colors = (
        [CREAM, (119, 172, 174), (183, 138, 169), (193, 177, 133), STONE]
        if i == DM
        else [(199, 147, 72), (163, 87, 59), (101, 128, 64), (211, 180, 51), CREAM]
    )
    for row in range(4):
        y = 0.12 + row * 0.43
        f.box(x - 0.59, x + 0.59, y, y + 0.056, d, d + count * 0.52, STEEL)
        for j in range(count):
            u = d + 0.52 * j
            col = colors[(j * 3 + row + int(x)) % 5]
            f.box(x - 0.54, x + 0.54, y + 0.06, y + 0.35 + (j % 3) * 0.035, u + 0.027, u + 0.49, col, "b")
            for side in [-1, 1]:
                a = x + side * 0.55
                f.box(a - 0.007, a + 0.007, y + 0.13, y + 0.22, u + 0.12, u + 0.38, CREAM, "tb")
    f.box(x - 0.61, x + 0.61, 1.81, 1.95, d - 0.032, d + count * 0.52 + 0.032, c)


def inside(q, i, door, y, out_root):
    a, b, end = {DM: (0.26, 25.19, 21.5), KIT: (0.26, 27.93, 23), TIN: (-9.16, 25.98, 20.8)}[i]
    m = Plan(q, i)
    m.lit = True
    f = Front(m, 0, 0, (1, 0), (0, 1), y)
    area = sh.box(a, 0, b, end)
    m.slab(area, y, (202, 193, 179) if i == DM else (169, 164, 151))
    m.slab(area, y + 3.94, CREAM, -1)
    for u, v in [(a, door - 1.655), (door + 1.655, b)]:
        f.box(u, v, 0, 3.94, 0.01, 0.17, (96, 115, 126))
        for x in np.arange(u + 0.36, v, 0.97):
            f.box(x, x + 0.05, 0, 3.94, 0.17, 0.23, STEEL)
    f.box(door - 1.655, door + 1.655, 2.95, 3.94, 0.01, 0.17, STEEL)
    for x in [a, b - 0.19]:
        f.box(x, x + 0.19, 0, 3.94, 0, end, CREAM)
    f.box(a, b, 0, 3.94, end - 0.17, end, TRIM[i])
    for p, r in [((a, 0), (a, end)), ((b, 0), (b, end)), ((a, end), (b, end))]:
        for x, d in np.linspace(p, r, math.ceil(math.dist(p, r) / 0.29) + 1):
            m.solid(*m.pt(x, d), 0.14, y, y + 3.94)
    for x in np.arange(a + 1, b - 1, 2.94):
        for d in np.arange(1, end - 1, 3.3):
            f.box(x - 0.12, x + 0.12, 3.81, 3.93, d, d + 2.18, LIGHT)
    rows = {
        DM: [4.96, 9.21, 16.58, 20.83],
        KIT: [5.37, 9.84, 14.31, 22.94],
        TIN: [-4.14, 6.11, 10.32, 14.53, 18.74],
    }[i]
    for x in rows:
        stock(f, x, 4.91, 8, i)
        stock(f, x, 11.86, 9 if i == KIT else 6, i)
    for x in np.arange(a + 1.05, b - 2, 1.97):
        if abs(x - door + 0.9) < 4.03:
            continue
        f.box(x, x + 1.94, 0, 2.52, end - 1.23, end - 0.22, STEEL)
        f.box(x + 0.07, x + 1.87, 0.21, 2.23, end - 1.27, end - 1.22, (76, 104, 115))
        f.box(x, x + 1.94, 2.32, 2.44, end - 1.29, end - 1.22, LIGHT)
        for u in [x + 0.85, x + 1.08]:
            f.box(u, u + 0.061, 0.82, 1.54, end - 1.35, end - 1.24, STONE)
    depth = end - 2.41
    f.box(door - 2, door + 2, 0, 1.02, depth - 0.39, depth + 0.39, OAK if i == DM else TRIM[i])
    f.box(door - 2.09, door + 2.09, 1.02, 1.13, depth - 0.44, depth + 0.44, STEEL)
    f.box(door - 0.95, door - 0.32, 1.13, 1.61, depth - 0.12, depth + 0.07, IRON)
    f.box(door - 0.89, door - 0.38, 1.21, 1.56, depth + 0.07, depth + 0.09, (87, 125, 149))
    x, z = m.pt(door, depth + 1.21)
    shop = dict(
        x=x,
        z=z,
        y=y,
        h=math.atan2(-m.n[1], -m.n[0]),
        kind="drugstore" if i == DM else "market",
        seller=24,
        name=SITES[i][1],
        at=m.pt(door, depth - 1.63),
        seats=[],
    )
    lanes = [[[*m.pt(u, v), y] for u, v in [(a + 2, 2.4), (b - 2, 2.4), (b - 2, 10.47), (a + 2, 10.47)]]]
    room = [m.pt(u, v) for u, v in area.exterior.coords[:-1]]
    plan = dict(
        floors=[y],
        ceilings=[y + 3.94],
        rooms=[[room]],
        voids=[],
        lanes=lanes,
        shops=[shop],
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
        status="Kisela Voda shop",
        elevation_mode="absolute",
        extra=dict(
            inside=True,
            hall=plan,
            solids=m.solids,
            dig=[[list(sh.Polygon(room).buffer(-0.27, join_style="mitre").exterior.coords)[:-1], y - 0.31]],
        ),
    )
    print(i, y, [m.pt(door, d) for d in [-18, -4, 0, 2, depth - 1.63]])


def generate(out_root=Path("assets/buildings")):
    W, sites = build_world(SITES)
    prev = None
    for i in [DM, KIT, TIN]:
        q = sites[i]
        assert len(q) == (6 if i == TIN else 4)
        k = 2 if i == DM else 3
        q = q[k:] + q[:k]
        m = Plan(q, i)
        base = float(W.th_v(*np.array(q).T).mean())
        door = {DM: 12.94, KIT: 18.9, TIN: 2.41}[i]
        y = float(W.th(*m.pt(door, 0)) + 0.062)
        h = y - base + {DM: 5.22, KIT: 5.4, TIN: 5.73}[i]
        outside(m, i, h, y - base, door)
        roof(m, i, h)
        inside(q, i, door, y, out_root)
        gates = [[m.pt(door + s, d) for s, d in [(-1.6, -1), (1.6, -1), (1.6, 1), (-1.6, 1)]]]

        def rect(a, b, u, v):
            return sh.Polygon([m.pt(x, d) for x, d in [(a, u), (a, v), (b, v), (b, u)]])

        if i == TIN:
            area = sh.union_all(
                [
                    rect(-12, 27, -4, 0.04),
                    rect(0.12, 4.6, -18, -3),
                    rect(-13, -10.4, -3, 26),
                    rect(-11, 24, 24.3, 27.7),
                ]
            )
        elif i == DM:
            area = sh.union_all(
                [rect(-1.45, 29.3, -4.36, 0), rect(25.71, 29.3, -1, 25.4), rect(10.49, 15.46, -11, -4)]
            )
            prev = area
        else:
            area = sh.union_all([rect(0.01, 30, -4.12, 0), rect(16.42, 21.22, -11, -4)]) - prev.buffer(0.041)
        for other in sites.values():
            area -= sh.Polygon(other).buffer(0.033)
        approach(m, W, area, SITES[i], out_root)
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
            status="Kisela Voda street retail",
        )


if __name__ == "__main__":
    generate()
