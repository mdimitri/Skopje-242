"""Boris Trajkovski 62 and 72. Lobby and phone shop inferred from their uses.
Dron2026 defines the long hip roof, green barrel roof and paired rear canopies.
Antoris's 2021 photograph shows the medical centre's dark steel portal, pale
fascia, shallow threshold and two storeys of strip glazing.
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
from gazibaba_industry import Plan, Wall, Front, walls
from kisela_dunja import glass
from centar_ground import triangles, polygons
from square_kit import write_ultra_asset, MeshBuilder

NIKOB, PROMO = 301761698, 674127523
SITES = {NIKOB: ("Nikob", "Борис Трајковски 62"), PROMO: ("Promo", "Борис Трајковски 72")}
DISTRICT = "Кисела Вода"
STEEL = (60, 68, 76)
IRON = (42, 48, 53)
GREY = (145, 147, 143)
PALE = (219, 217, 207)
GREEN = (127, 169, 141)
TEAL = (49, 132, 132)
LIGHT = (255, 247, 222)
OAK = (165, 117, 86)


def build_world(ids):
    W = world.World.__new__(world.World)
    for key in ("meta", "buildings", "surf", "terrain", "props", "chunks"):
        with open("data/cache/world/" + key + ".pkl", "rb") as f:
            vars(W).update(pickle.load(f))
    W._road_surface_cache = {}
    W._rs_last = (None, None)
    W._load_terrain()
    elements = json.loads(Path("data/osm/buildings.json").read_text(encoding="utf8"))["elements"]
    sites = [
        (e["id"], dict(ring=[geo.project(p["lat"], p["lon"]) for p in e["geometry"][:-1]]))
        for e in elements
        if e["id"] in ids
    ]
    matches = {i: idx for i, _, idx, _, _, _ in ultrabld._matches(W, sites)}
    assert matches.keys() == ids.keys()
    return W, {i: list(W.buildings[idx]["ring"]) for i, idx in matches.items()}


def approach(m, W, area, label, out_root):
    name, address = label
    area -= sh.Polygon(m.ring).buffer(0.03)
    x0, z0, x1, z1 = area.bounds
    for x, z, r, _ in W.trees:
        if x0 - 2 < x < x1 + 2 and z0 - 2 < z < z1 + 2:
            area -= sh.Point(x, z).buffer(max(0.5, r * 0.31), quad_segs=6)
    tiles = [
        sh.box(u / 2, v / 2, u / 2 + 0.5, v / 2 + 0.5)
        for u in range(int(x0 * 2), int(x1 * 2) + 1)
        for v in range(int(z0 * 2), int(z1 * 2) + 1)
        if W._road_surface_height(u / 2 + 0.25, v / 2 + 0.25)
    ]
    area = sh.set_precision(sh.set_precision(area - sh.union_all(tiles), 0.02), 0)
    core = area.buffer(-0.208)
    ground = MeshBuilder()
    for part, col in [(core, (160, 155, 147)), (area - core, (126, 119, 111))]:
        for poly in polygons(part, 0.001):
            pts = triangles(poly, 1.44).reshape(-1, 2)
            v = np.column_stack([pts[:, 0] - m.cx, np.full(len(pts), paving.LIFT / 100), pts[:, 1] - m.cz])
            faces = np.arange(len(v)).reshape(-1, 3)
            A, B, C = v.astype(np.float32)[faces].transpose(1, 0, 2)
            keep = np.abs(np.cross(B - A, C - A)[:, 1]) > 1e-5
            if keep.any():
                ground.add_mesh(v, faces[keep], col, light=148)
    outline = [[list(r.coords) for r in (p.exterior, *p.interiors)] for p in polygons(area)]
    write_ultra_asset(
        ground,
        "osm_square_" + name.lower() + "_walk",
        m.cx,
        m.cz,
        list(area.envelope.exterior.coords)[:-1],
        out_root=out_root,
        elevation_mode="conform",
        extra=dict(pave=outline),
        address=address,
        district=DISTRICT,
        status="Kisela Voda paving",
    )


def roofs(m, h, clinic):
    m.slab(m.area, h - 0.04, GREY)
    f = m.frame
    if clinic:
        for d in [0, 36.8]:
            m.pane([(0, h, d), (70, h, d), (53, h + 3.46, 18.4), (17, h + 3.46, 18.4)], PALE, (0, 1, 0), mat=1)
        for x, v in [(0, 17), (70, 53)]:
            m.pane([(x, h, 0), (x, h, 36.8), (v, h + 3.46, 18.4)], (192, 190, 185), (0, 1, 0), mat=1)
        for x in np.arange(17.2, 52.9, 1.22):
            for d in [0, 36.8]:
                m.pane(
                    [(x, h + 0.04, d), (x + 0.04, h + 0.04, d), (x + 0.04, h + 3.5, 18.4), (x, h + 3.5, 18.4)],
                    GREY,
                    (0, 1, 0),
                )
        for x, d in [(29, 19), (31, 19), (33, 19), (41, 15), (49, 13)]:
            f.box(x, x + 1.91, h + 1, h + 3.73, d, d + 1.63, GREY)
            f.box(x + 0.15, x + 1.76, h + 3.73, h + 3.78, d + 0.19, d + 1.46, STEEL)
            for u in np.arange(x + 0.18, x + 1.74, 0.19):
                f.box(u, u + 0.06, h + 3.78, h + 3.82, d + 0.24, d + 1.43, GREY)
    else:
        # Green standing seams and exposed half-round rear shelters.
        def y(x):
            return h + 2.03 * (1 - ((x - 11.28) / 11.28) ** 2)

        for a, b in zip(np.linspace(0, 22.56, 25)[:-1], np.linspace(0, 22.56, 25)[1:]):
            m.pane([(a, y(a), 0), (a, y(a), 27.14), (b, y(b), 27.14), (b, y(b), 0)], GREEN, (0, 1, 0), mat=1)
            for d, s in [(0, -1), (27.14, 1)]:
                m.pane([(a, h - 0.06, d), (a, y(a), d), (b, y(b), d), (b, h - 0.06, d)], GREEN, (0, 0, s))
            f.box(a, a + 0.032, y(a), y(a) + 0.045, 0, 27.14, STEEL)
        for x in [5.24, 17.1]:
            for a in np.arange(0, 16):

                def p(k):
                    return (
                        x + 5.23 * math.cos(k * math.pi / 16),
                        h - 0.91,
                        27.1 + 6.46 * math.sin(k * math.pi / 16),
                    )

                m.pane([(x, h + 0.64, 27.1), p(a), p(a + 1)], GREEN, (0, 1, 0))
        xx, zz = m.pt(7, 6)
        m.pipe((xx, h + 1, zz), (xx, h + 5.23, zz), 0.11, 0.062, STEEL, n=8)
        for d in [1.1, 2.4, 3.8]:
            f.box(6.26, 7.74, h + d + 1, h + d + 1.08, 5.94, 6.12, STEEL)


def facade(m, clinic, y, h, door):
    w = Wall(m, m.ring[2], m.ring[1], m.pt(door, -3))
    w.wall(-2, h, [(door, y, 3.36, 3.11, False)], PALE, depth=0.17)
    for a, b in [(0.2, door - 1.72), (door + 1.72, w.L - 0.2)]:
        count = round((b - a) / 1.52)
        glass(w, a, b, y + 0.14, 3.65, count, 1)
        for u in np.linspace(a, b, count + 1):
            w.bar(u - 0.035, u + 0.035, y + 0.06, y + 3.97, 0.107, 0.166, IRON)
        w.bar(a, b, y + 2.86, y + 2.95, 0.104, 0.175, IRON)
    w.bar(0, w.L, y + 3.97, y + 5.35, 0, 0.24, STEEL if clinic else TEAL)
    w.bar(door - 7.7, door + 7.7, y + 3.94, y + 5.42, 0.24, 0.31, PALE)
    w.bar(door - 3.46, door + 3.46, y + 3.75, y + 3.94, 0.04, 1.8, IRON)
    for u in [door - 1.78, door + 1.78]:
        w.bar(u - 0.095, u + 0.095, y - 0.25, y + 3.94, 0.03, 0.35, IRON)
        w.bar(u - 0.4, u + 0.4, y + 3.68, y + 3.77, 0.57, 1.29, LIGHT, light=m.pane())
    for floor in range(1 if clinic else 2):
        ty = y + 5.76 + floor * 3.13
        cuts = np.linspace(0.33, w.L - 0.33, round(w.L / 6) + 1)
        for j, (a, b) in enumerate(zip(cuts, cuts[1:])):
            glass(w, a + 0.13, b - 0.13, ty, 1.87, 4, j)
    for j, w in enumerate(walls(m, m.ring)):
        if j == 1:
            continue
        w.quad(0, w.L, -2.62, h, 0, PALE)
        w.bar(0, w.L, -2.68, 0.56, 0.01, 0.082, STEEL)
        w.bar(0, w.L, h - 0.17, h + 0.08, 0, 0.2, GREY)
        count = round(w.L / 5)
        for k in range(count):
            a = k * w.L / count
            if j == 3 and k == count // 2:
                glass(w, a + 0.18, a + 4.35, y + 0.05, 3.3, 4, 0)
                w.bar(a - 0.13, a + 4.65, y + 3.52, y + 3.71, 0.04, 2.08, IRON)
            else:
                glass(w, a + 0.28, a + 3.81, y + 1.25, 2.07, 3, j + k)
            for floor in range(1 if clinic else 2):
                glass(w, a + 0.28, a + 3.81, y + 5.58 + floor * 3.13, 1.98, 3, k)
            if k % 3 == 0:
                m.pipe(w.at(a + 0.11, -2, 0.136), w.at(a + 0.11, h, 0.136), 0.07, 0.07, GREY, n=7)


def furnishing(f, door, clinic):
    if clinic:
        for x in [door - 4.8, door + 4.8]:
            for j in range(3):
                d = 4.2 + j * 0.81
                f.box(x - 0.36, x + 0.36, 0.43, 0.55, d, d + 0.77, TEAL)
                f.box(x - 0.24, x + 0.24, 0.03, 0.43, d + 0.17, d + 0.59, STEEL)
                xx = x + (-0.37 if x < door else 0.37)
                f.box(xx - 0.06, xx + 0.06, 0.42, 1.17, d, d + 0.77, TEAL)
                f.box(x - 0.33, x + 0.33, 0.62, 0.68, d, d + 0.06, STEEL)
        for x in [door - 8.1, door + 7.1]:
            f.box(x, x + 1.18, 0.92, 2.84, 12.67, 12.99, PALE)
            for v in [1.28, 1.68, 2.08, 2.48]:
                f.box(x + 0.13, x + 0.98, v, v + 0.076, 12.66, 12.68, TEAL)
    else:
        for x in [5.97, 14.31]:
            for d in [5.47, 10]:
                f.box(x - 1.32, x + 1.32, 0, 0.84, d - 0.46, d + 0.46, PALE)
                f.box(x - 1.39, x + 1.39, 0.84, 0.96, d - 0.53, d + 0.53, OAK)
                for j in range(6):
                    u = x - 1.09 + j * 0.411
                    f.box(u - 0.069, u + 0.069, 0.96, 1.08, d - 0.08, d + 0.08, GREY)
                    f.box(u - 0.078, u + 0.078, 1, 1.24, d - 0.11, d - 0.067, IRON)
                    f.box(
                        u - 0.062,
                        u + 0.062,
                        1.03,
                        1.23,
                        d - 0.12,
                        d - 0.11,
                        [TEAL, (94, 114, 186), (205, 133, 93)][j % 3],
                    )
        for x in [1.09, 20.54]:
            for z in np.arange(1, 14.7, 0.76):
                for v in np.arange(0.74, 2.4, 0.51):
                    f.box(x - 0.18, x + 0.18, v, v + 0.06, z, z + 0.74, PALE)
                    f.box(
                        x - 0.12,
                        x + 0.12,
                        v + 0.06,
                        v + 0.41,
                        z + 0.07,
                        z + 0.34,
                        GREY if int(z) % 2 else STEEL,
                    )


def indoor(q, i, y, door, out_root):
    clinic = i == NIKOB
    a, b, end, height = (24, 46, 13.2, 3.94) if clinic else (0.74, 20.99, 18.2, 4.18)
    hall = Plan(q, i)
    hall.lit = True
    f = Front(hall, 0, 0, (1, 0), (0, 1), y)
    area = sh.box(a, 0, b, end)
    hall.slab(area, y, (162, 163, 160) if clinic else (184, 181, 173))
    hall.slab(area, y + height, PALE, -1)
    for u, v in [(a, door - 1.68), (door + 1.68, b)]:
        f.box(u, v, 0, height, 0.01, 0.17, (96, 115, 126))
        for x in np.arange(u + 0.36, v, 0.97):
            f.box(x, x + 0.05, 0, height, 0.17, 0.23, STEEL)
    f.box(door - 1.68, door + 1.68, 3.11, height, 0.01, 0.17, STEEL)
    for u in [a, b - 0.19]:
        f.box(u, u + 0.19, 0, height, 0, end, PALE)
    f.box(a, b, 0, height, end - 0.17, end, TEAL)
    for p, r in [((a, 0), (a, end)), ((b, 0), (b, end)), ((a, end), (b, end))]:
        for x, d in np.linspace(p, r, math.ceil(math.dist(p, r) / 0.29) + 1):
            hall.solid(*hall.pt(x, d), 0.14, y, y + height)
    for x in np.arange(a + 1, b - 1, 2.84):
        for d in np.arange(1, end - 1, 2.71):
            f.box(x - 0.3, x + 0.3, height - 0.087, height - 0.02, d, d + 1.03, LIGHT)
    furnishing(f, door, clinic)
    depth = end - 2.64
    f.box(door - 2, door + 2, 0, 1.04, depth - 0.39, depth + 0.39, OAK)
    f.box(door - 2.09, door + 2.09, 1.04, 1.16, depth - 0.45, depth + 0.45, PALE)
    f.box(door - 0.95, door - 0.32, 1.16, 1.61, depth - 0.12, depth + 0.07, IRON)
    f.box(door - 0.89, door - 0.38, 1.21, 1.56, depth + 0.07, depth + 0.09, (87, 125, 149))
    x, z = hall.pt(door, depth + 1.27)
    shops = (
        []
        if clinic
        else [
            dict(
                x=x,
                z=z,
                y=y,
                h=math.atan2(-hall.n[1], -hall.n[0]),
                kind="tech",
                seller=24,
                name="Промо",
                at=hall.pt(door, depth - 1.36),
                seats=[],
            )
        ]
    )
    tip = 8.37 if clinic else 13.42
    lanes = [[[*hall.pt(u, v), y] for u, v in [(a + 2, 2.4), (b - 2, 2.4), (b - 2, tip), (a + 2, tip)]]]
    room = [hall.pt(u, v) for u, v in area.exterior.coords[:-1]]
    plan = dict(
        floors=[y],
        ceilings=[y + height],
        rooms=[[room]],
        voids=[],
        lanes=lanes,
        shops=shops,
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
        status="Kisela Voda reception",
        elevation_mode="absolute",
        extra=dict(inside=True, hall=plan, solids=hall.solids),
    )
    print(i, y, [hall.pt(door, d) for d in [-18, -4, 0, 2, depth - 1.36]])


def generate(out_root=Path("assets/buildings")):
    W, sites = build_world(SITES)
    for i, q in sites.items():
        clinic = i == NIKOB
        assert len(q) == 4
        if clinic:
            q = q[2:] + q[:2]
        m = Plan(q, i)
        base = float(W.th_v(*np.array(q).T).mean())
        door = 35 if clinic else 9.76
        y = float(W.th(*m.pt(door, 0)) + 0.062)
        h = y - base + (8.41 if clinic else 11.32)
        facade(m, clinic, y - base, h, door)
        roofs(m, h, clinic)
        indoor(q, i, y, door, out_root)
        gates = [[m.pt(door + s, d) for s, d in [(-1.6, -1), (1.6, -1), (1.6, 1), (-1.6, 1)]]]

        def rect(a, b, u, v):
            return sh.Polygon([m.pt(x, d) for x, d in [(a, u), (a, v), (b, v), (b, u)]])

        pads = (
            [
                rect(-2.2, 72.7, -8.8, 0.12),
                rect(-2.4, 0, -1, 39),
                rect(70.15, 72.7, -1, 39),
                rect(-1, 71, 36.8, 40.5),
            ]
            if clinic
            else [
                rect(-2.5, 24.7, -9, 0.12),
                rect(6, 14, -23, -7),
                rect(-2.5, 0, -1, 29),
                rect(22.65, 24.7, -1, 29),
            ]
        )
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
            status="Kisela Voda businesses",
        )


if __name__ == "__main__":
    generate()
