"""Hristo Tatarchev commercial block. Exterior dimensions follow the local bake.
Dron2026 defines the long runs of paired grey/red sawtooth roofs. Soloprom's
Kisela Voda gallery shows the high steel windows, white fascia, glazed gable,
hardware islands and board samples. Zito's opening photo confirms the green
glazed frontage. Both shop layouts and the Prototip facade are inferred.
"""

import json
import math
import pickle
import sys
from pathlib import Path
import numpy as np
import shapely as sh

sys.path[:0] = ["src", "tools"]
import geo, world, ultrabld, paving
from gazibaba_industry import Plan, industrial_wall, Front, Wall, walls
from centar_ground import triangles, polygons
from square_kit import write_ultra_asset, MeshBuilder

ZITO, SOLO, PROTO = 120974473, 120978936, 120978440
SITES = {ZITO: ("ZitoKV", "Жито маркет"), SOLO: ("Soloprom", "Солопром"), PROTO: ("Prototip", "Прототип")}
DISTRICT = "Кисела Вода"
STEEL = (56, 62, 68)
IRON = (42, 45, 47)
GREY = (143, 148, 150)
PALE = (227, 225, 217)
GREEN = (107, 172, 46)
LIGHT = (254, 244, 214)
OAK = (165, 123, 88)
RED = (189, 48, 48)


def factory_roof(m, h, solo):
    coat = RED if solo else (149, 151, 143)
    m.slab(m.area, h, (137, 132, 126))
    for k in range(16):
        x1, x2 = (0.1, 27.2) if solo else (11.54, 34.65)
        a = 5.1 + k * 5.56
        b = a + 5.52
        m.pane(
            [(x1, h + 0.08, a), (x2, h + 0.08, a), (x2, h + 1.52, b), (x1, h + 1.52, b)], coat, (0, 1, 0), mat=1
        )
        m.pane([(x1, h + 0.05, b), (x2, h + 0.05, b), (x2, h + 1.52, b), (x1, h + 1.52, b)], STEEL, (0, 0, 1))
        for x, s in [(x1, -1), (x2, 1)]:
            m.pane([(x, h + 0.01, a), (x, h + 0.01, b), (x, h + 1.52, b)], coat, (s, 0, 0))
        for x in np.arange(x1 + 0.18, x2 - 2.1, 2.38):
            m.pane(
                [
                    (x, h + 0.29, b + 0.03),
                    (x + 2.25, h + 0.29, b + 0.03),
                    (x + 2.25, h + 1.35, b + 0.03),
                    (x, h + 1.35, b + 0.03),
                ],
                (81, 101, 110),
                (0, 0, 1),
                mat=2,
            )
    # Separate gabled retail/service wing runs the other way.
    x1, x2 = (27.3, 48.76) if solo else (0.25, 11.44)
    for lo, hi, c in [(0, 44, PALE), (44, 94, RED if solo else GREY)]:
        for x, s in [(x1, -1), (x2, 1)]:
            centre = (x1 + x2) / 2
            m.pane(
                [(x, h + 0.11, lo), (x, h + 0.11, hi), (centre, h + 2.55, hi), (centre, h + 2.55, lo)],
                c,
                (s, 1, 0),
                mat=1,
            )
            for d, sign in [(lo, -1), (hi, 1)]:
                if d == 44 and sign == -1:
                    continue
                m.pane(
                    [(x, h, d), (centre, h, d), (centre, h + 2.55, d), (x, h + 0.11, d)],
                    (73, 105, 117) if d == 0 and solo else c,
                    (0, 0, sign),
                )
    for u in range(8):
        d = 95 + 2 * u
        m.frame.box(0, x2, h, h + 0.14, d, d + 1.94, (167, 166, 154), "b")


def frontage(m, w, y, h, door, market, W, base):
    w.wall(-3, h, [(door, y, 3.2, 2.92, False)], (109, 158, 63) if market else STEEL, depth=0.17)
    for s in [-1, 1]:
        x = door + s * 1.6
        w.bar(x - 0.06, x + 0.06, y - 0.11, y + 2.97, 0.012, 0.19, IRON)
        w.bar(x - 0.14, x + 0.14, y + 0.86, y + 1.23, 0.17, 0.24, PALE)
    w.bar(door - 2.2, door + 2.2, y + 2.95, y + 3.16, 0, 1.42, IRON)
    w.bar(door - 1.42, door + 1.42, y + 2.91, y + 2.97, 0.92, 1.12, LIGHT, light=m.pane())
    if market:
        w.bar(0, w.L, y + 3.33, h + 0.2, 0, 0.35, GREEN)
        w.bar(0, w.L, y + 3.24, y + 3.34, 0.04, 0.43, (224, 198, 66), light=m.pane())
        w.bar(0, w.L, h + 0.16, h + 0.31, 0, 0.42, PALE)
        for a, b in [(0.21, door - 1.7), (door + 1.7, w.L - 0.21)]:
            w.bar(a, b, y + 0.14, y + 3.18, 0, 0.107, PALE)
            cuts = np.linspace(a, b, 11)
            for j, (u, v) in enumerate(zip(cuts, cuts[1:])):
                w.quad(u + 0.04, v - 0.04, y + 0.23, y + 2.66, 0.111, (59, 82, 86), mat=2, light=m.pane())
                w.quad(u + 0.04, v - 0.04, y + 2.72, y + 3.11, 0.111, (72, 101, 105), mat=2, light=m.pane())
                w.quad(u + 0.04, v - 0.04, y + 0.6, y + 0.87, 0.132, GREEN)
                w.bar(u, u + 0.04, y + 0.22, y + 3.11, 0.11, 0.15, PALE)
                if j % 3 == 1:
                    w.bar(u + 0.18, v - 0.18, y + 1.14, y + 2.42, 0.12, 0.19, PALE)
                    for row, c in enumerate([RED, GREEN, (235, 188, 47)]):
                        w.quad(u + 0.26, v - 0.26, y + 1.27 + 0.35 * row, y + 1.51 + 0.35 * row, 0.199, c)
    else:
        w.bar(0, 27.25, h - 1.59, h + 0.34, 0, 0.32, PALE)
        for u in np.arange(0.5, 27, 1.49):
            w.quad(u, u + 0.026, h - 1.59, h + 0.31, 0.34, GREY)
        for k in range(5):
            a = 0.57 + k * 4.52
            w.bar(a, a + 4.04, y + 1.54, y + 4.76, 0.01, 0.14, GREY)
            for j in range(4):
                for r in range(3):
                    u = a + 0.058 + j * 0.99
                    v = y + 1.6 + r * 1.036
                    w.quad(u, u + 0.927, v, v + 0.953, 0.151, (52, 72 + 4 * r, 81), mat=2, light=m.pane())
            if k == 1:
                w.bar(a, a + 4.04, y + 2.35, y + 4.83, 0.16, 0.51, (98, 110, 115))
        for a in np.arange(28.1, 48.1, 2.51):
            w.bar(a, a + 2.46, y + 0.25, h - 0.08, 0, 0.087, PALE)
            w.quad(a + 0.09, a + 2.37, y + 0.36, h - 0.23, 0.095, (63, 92, 102), mat=2, light=m.pane())
            w.bar(a, a + 2.46, y + 3.14, y + 3.27, 0.09, 0.19, PALE)
        for a in [1.71, 7.8, 14.4, 20.5, 31.8, 36.8]:
            x, z = m.pt(a, -3.18)
            if W._road_surface_height(x, z):
                continue
            floor = W.th(x, z) - base
            for lo, hi, c in [(-0.1, 0.37, RED), (0.37, 0.49, PALE), (0.49, 0.67, RED)]:
                m.pipe((x, floor + lo, z), (x, floor + hi, z), 0.055, 0.052, c, n=8)
            m.solid(x, z, 0.076, floor, floor + 0.67)
        # Clipped hedges below the factory windows.
        rng = np.random.default_rng(198)
        for u in np.arange(1, 21, 0.58):
            x, z = m.pt(u, -0.76)
            floor = W.th(x, z) - base
            m.ball(
                (x, floor + 0.71, z),
                (0, 1, 0),
                0.59,
                float(rng.uniform(0.51, 0.81)),
                0.54,
                (int(rng.integers(61, 84)), int(rng.integers(100, 127)), 42),
                st=5,
                sl=8,
            )
            m.solid(x, z, 0.38, floor, floor + 1.28)


def fixtures(f, market):
    if market:
        # Two stocked aisles with open cross walks at both ends.
        for x in [7, 11, 15, 21, 25, 29]:
            f.box(x - 0.4, x + 0.4, 0, 1.76, 4.76, 10.25, STEEL)
            for row in range(4):
                y = 0.13 + row * 0.43
                f.box(x - 0.63, x + 0.63, y, y + 0.059, 4.72, 10.31, PALE)
                for j in range(11):
                    d = 4.83 + j * 0.487
                    c = [GREEN, RED, PALE, (222, 158, 60), (92, 136, 188)][(row + j + int(x)) % 5]
                    f.box(x - 0.57, x + 0.57, y + 0.06, y + 0.31 + (j % 3) * 0.035, d, d + 0.438, c, "b")
            f.box(x - 0.64, x + 0.64, 1.76, 1.91, 4.71, 10.32, GREEN)
        for x in list(range(1, 14, 2)) + list(range(21, 33, 2)):
            f.box(x, x + 1.98, 0, 2.65, 15.2, 16.3, STEEL)
            f.box(x + 0.07, x + 1.91, 0.25, 2.3, 15.12, 15.2, (67, 92, 102))
            f.box(x, x + 1.98, 2.39, 2.54, 15.09, 15.2, LIGHT)
            for u in [x + 0.91, x + 1.072]:
                f.box(u, u + 0.032, 0.8, 1.82, 15.04, 15.12, GREY)
    else:
        # Dark stone sink plinths with inset bowls and taps.
        for x in [15, 20, 30, 35]:
            for d in [7, 12.4, 17.8]:
                f.box(x - 1.22, x + 1.22, 0, 0.92, d - 0.64, d + 0.64, IRON)
                f.box(x - 1.28, x + 1.28, 0.92, 0.99, d - 0.69, d + 0.69, STEEL)
                for u in [x - 0.55, x + 0.55]:
                    f.box(u - 0.394, u + 0.394, 0.99, 1.02, d - 0.38, d + 0.42, GREY)
                    f.box(u - 0.35, u + 0.35, 1.02, 1.031, d - 0.31, d + 0.36, IRON)
                    f.box(u - 0.031, u + 0.031, 0.99, 1.41, d + 0.45, d + 0.51, PALE)
                    f.box(u - 0.032, u + 0.032, 1.39, 1.45, d + 0.16, d + 0.5, PALE)
        for x in [17.5, 32.5]:
            for d in [9.6, 15.1]:
                f.box(x - 0.42, x + 0.42, 0, 5.25, d - 0.42, d + 0.42, OAK)
                for y in np.arange(0.31, 5, 0.59):
                    f.box(x - 0.46, x + 0.46, y, y + 0.038, d - 0.46, d + 0.46, LIGHT)
        for j in range(30):
            d = 0.41 + 0.79 * j
            for k, c in enumerate([OAK, PALE, (99, 70, 53), GREY, (195, 159, 120), (186, 95, 54)]):
                y = 0.21 + k * 0.53
                f.box(10.27, 10.48, y, y + 0.49, d, d + 0.75, c)
                f.box(39.49, 39.73, y, y + 0.49, d, d + 0.75, c)


def interior(q, i, door, y, out_root):
    market = i == ZITO
    a, b, end, height = (0.28, 33.94, 16.7, 3.68) if market else (10, 40, 25, 5.25)
    hall = Plan(q, i)
    hall.lit = True
    f = Front(hall, 0, 0, (1, 0), (0, 1), y)
    area = sh.box(a, 0, b, end)
    hall.slab(area, y, (189, 182, 168) if market else (149, 119, 108))
    hall.slab(area, y + height, PALE, -1)
    for u, v in [(a, door - 1.6), (door + 1.6, b)]:
        f.box(u, v, 0, height, 0.01, 0.15, PALE)
    f.box(door - 1.6, door + 1.6, 2.92, height, 0.01, 0.15, STEEL)
    for u in [a, b - 0.19]:
        f.box(u, u + 0.19, 0, height, 0, end, PALE if market else IRON)
    f.box(a, b, 0, height, end - 0.17, end, STEEL)
    for p, r in [((a, 0), (a, end)), ((b, 0), (b, end)), ((a, end), (b, end))]:
        for x, d in np.linspace(p, r, math.ceil(math.dist(p, r) / 0.29) + 1):
            hall.solid(*hall.pt(x, d), 0.14, y, y + height)
    for x in np.arange(a + 1, b - 1, 3.36):
        f.box(x, x + 0.16, height - 0.32, height - 0.13, 0.33, end - 0.32, STEEL)
        for d in np.arange(1, end - 1, 3.45):
            f.box(x - 0.091, x + 0.251, height - 0.391, height - 0.32, d, d + 2.12, LIGHT)
    fixtures(f, market)
    depth = end - 2.64
    f.box(door - 2, door + 2, 0, 1.04, depth - 0.39, depth + 0.39, OAK)
    f.box(door - 2.09, door + 2.09, 1.04, 1.16, depth - 0.45, depth + 0.45, STEEL)
    f.box(door - 0.95, door - 0.32, 1.16, 1.61, depth - 0.12, depth + 0.07, IRON)
    f.box(door - 0.89, door - 0.38, 1.21, 1.56, depth + 0.07, depth + 0.09, (87, 125, 149))
    x, z = hall.pt(door, depth + 1.27)
    shop = dict(
        x=x,
        z=z,
        y=y,
        h=math.atan2(-hall.n[1], -hall.n[0]),
        kind="market" if market else "gradezen",
        seller=24,
        name=SITES[i][1],
        at=hall.pt(door, depth - 1.36),
        seats=[],
    )
    tip = 12 if market else 20.25
    lanes = [[[*hall.pt(u, v), y] for u, v in [(a + 2, 2.58), (b - 2, 2.58), (b - 2, tip), (a + 2, tip)]]]
    room = [hall.pt(u, v) for u, v in area.exterior.coords[:-1]]
    plan = dict(
        floors=[y],
        ceilings=[y + height],
        rooms=[[room]],
        voids=[],
        lanes=lanes,
        shops=[shop],
        doors=[[*hall.pt(door, 0), *(-hall.n)]],
        moving=[],
        perches=[],
        lighting=[*hall.o, *hall.t, [[a, -end, b, 0]]],
    )
    write_ultra_asset(
        hall,
        "osm_square_" + SITES[i][0].lower() + "_inside",
        hall.cx,
        hall.cz,
        room,
        out_root=out_root,
        address=SITES[i][1],
        district=DISTRICT,
        status="Kisela Voda showroom",
        elevation_mode="absolute",
        extra=dict(inside=True, hall=plan, solids=hall.solids),
    )
    print(i, y, [hall.pt(door, d) for d in [-12, -4, 0, 3, depth - 1.36]])


def walk(m, W, i, out_root):
    def rect(a, b, u, v):
        return sh.Polygon([m.pt(x, z) for x, z in [(a, u), (a, v), (b, v), (b, u)]])

    area = (
        rect(0.05, 34.2, -7, 0.01)
        if i == ZITO
        else sh.union_all(
            [
                rect(0.03, 48.9, -4.35, 0.04),
                rect(22.5, 27.7, -8, -3.96),
                # The baked Soloprom block is set three metres behind Prototip.
                rect(-36.6, 3.2, -7.02, -3.27),
                rect(-41, -35.6, -7, 51),
                rect(-48, -35.5, 46, 51),
            ]
        )
    )
    area -= sh.Polygon(m.ring).buffer(0.018)
    x0, z0, x1, z1 = area.bounds
    for x, z, r, _ in W.trees:
        if x0 - 2 < x < x1 + 2 and z0 - 2 < z < z1 + 2:
            area -= sh.Point(x, z).buffer(max(0.5, r * 0.41), quad_segs=6)
    tiles = [
        sh.box(u / 2, v / 2, u / 2 + 0.5, v / 2 + 0.5)
        for u in range(int(x0 * 2), int(x1 * 2) + 1)
        for v in range(int(z0 * 2), int(z1 * 2) + 1)
        if W._road_surface_height(u / 2 + 0.25, v / 2 + 0.25)
    ]
    area = sh.set_precision(sh.set_precision(area - sh.union_all(tiles), 0.02), 0)
    core = area.buffer(-0.208)
    ground = MeshBuilder()
    for part, col in [(core, (162, 159, 153)), (area - core, (126, 119, 111))]:
        for poly in polygons(part, 0.001):
            pts = triangles(poly, 1.39).reshape(-1, 2)
            v = np.column_stack([pts[:, 0] - m.cx, np.full(len(pts), paving.LIFT / 100), pts[:, 1] - m.cz])
            faces = np.arange(len(v)).reshape(-1, 3)
            A, B, C = v.astype(np.float32)[faces].transpose(1, 0, 2)
            keep = np.abs(np.cross(B - A, C - A)[:, 1]) > 1e-5
            if keep.any():
                ground.add_mesh(v, faces[keep], col, light=148)
    outline = [[list(r.coords) for r in (p.exterior, *p.interiors)] for p in polygons(area)]
    write_ultra_asset(
        ground,
        "osm_square_" + SITES[i][0].lower() + "_walk",
        m.cx,
        m.cz,
        list(area.envelope.exterior.coords)[:-1],
        out_root=out_root,
        elevation_mode="conform",
        extra=dict(pave=outline),
        address=SITES[i][1],
        district=DISTRICT,
        status="Kisela Voda paving",
    )


def generate(out_root=Path("assets/buildings")):
    W = world.World.__new__(world.World)
    for key in ("meta", "buildings", "surf", "terrain", "props", "chunks"):
        with open("data/cache/world/" + key + ".pkl", "rb") as f:
            vars(W).update(pickle.load(f))
    W._road_surface_cache = {}
    W._rs_last = (None, None)
    W._load_terrain()
    elements = json.loads(Path("data/osm/buildings.json").read_text(encoding="utf8"))["elements"]
    for i, (name, address) in SITES.items():
        raw = next(e["geometry"] for e in elements if e["id"] == i)
        ring = [geo.project(p["lat"], p["lon"]) for p in raw[:-1]]
        ((_, _, idx, dx, dz, _),) = ultrabld._matches(W, [(i, dict(ring=ring))])
        q = list(W.buildings[idx]["ring"])
        print(i, idx, dx, dz)
        if i != SOLO:
            q = q[1:] + q[:1]
        assert len(q) == (6 if i == PROTO else 4)
        m = Plan(q, i)
        base = float(W.th_v(*np.array(q).T).mean())
        gates = []
        h = 6.92
        if i != PROTO:
            door = 18 if i == ZITO else 25
            y = float(W.th(*m.pt(door, 0)) + 0.064)
            h = y - base + (5.12 if i == ZITO else 7.08)
            w = Wall(m, q[2], q[1], m.pt(door, -3))
            frontage(m, w, y - base, h, door, i == ZITO, W, base)
            gates = [[m.pt(door + s, d) for s, d in [(-1.54, -1), (1.54, -1), (1.54, 1), (-1.54, 1)]]]
            interior(q, i, door, y, out_root)
            walk(m, W, i, out_root)
        for j, w in enumerate(walls(m, q)):
            if i != PROTO and j == 1:
                continue
            industrial_wall(
                m,
                w,
                W,
                base,
                h,
                PALE if i != SOLO else GREY,
                8.2,
                (i == PROTO and j in (1, 2)) or (i == SOLO and j == 0) or (i == ZITO and j == 3),
            )
        if i != ZITO:
            factory_roof(m, h, i == SOLO)
        else:
            m.slab(m.area, h, PALE)
            for x in np.arange(0.3, 34, 0.97):
                m.frame.box(x, x + 0.05, h, h + 0.07, 0.11, 17.42, GREY, "b")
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
            status="Kisela Voda trade",
        )


if __name__ == "__main__":
    generate()
