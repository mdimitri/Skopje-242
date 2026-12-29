"""Kisela Voda, Dunja primary school and Kokiche. Exterior public approaches.

MARH's June 2025 survey anchors the white school, two-storey canopy, panels
and play court. The subsequent school extension was still under construction.
Use Dron2026's complete roofs. Kokiche's elevations are inferred from glazing
visible in the municipality's August 2026 pictures and the roof outline.
"""

import json
import pickle
import sys
from pathlib import Path
import numpy as np
import shapely as sh

sys.path[:0] = ["src", "tools"]
import geo, paving, ultrabld, world
from centar_facade import Building, Wall
from centar_ministries import walls
from centar_ground import polygons, triangles
from square_kit import MeshBuilder, write_ultra_asset

SCHOOL, CHILDCARE = 977448202, 179790306
SITES = {SCHOOL: ("Dunja", "ООУ Невена Георгиева-Дуња"), CHILDCARE: ("Kokiche", "Градинка Кокиче")}
STONE = (218, 215, 205)
SILL = (159, 159, 154)
ZINC = (94, 98, 102)
STEEL = (72, 81, 87)
BLINDS = [(134, 168, 126), (168, 122, 114), (164, 145, 113)]
GLASS = [(57, 78, 91), (58, 72, 80), (69, 84, 89), (49, 66, 75)]
TRIM = [(67, 166, 152), (214, 174, 78), (200, 159, 132), (189, 193, 179)]


def glass(w, a, b, y, h, count, key, blind=False):
    w.bar(a, b, y, y + h, 0, 0.068, STEEL)
    step = (b - a) / count
    for k in range(count):
        x = a + step * k
        col = GLASS[(k + key) % 4]
        w.quad(x + 0.043, x + step - 0.043, y + 0.061, y + h - 0.055, 0.074, col, mat=2, light=w.m.pane())
        if blind and (k + key) % 4:
            w.quad(
                x + 0.044,
                x + step - 0.044,
                y + 0.6 + 0.2 * (key % 3),
                y + h - 0.057,
                0.082,
                BLINDS[(key + k) % 3],
            )
        w.bar(x, x + 0.043, y, y + h, 0.062, 0.118, SILL)
    w.bar(a - 0.04, b + 0.04, y - 0.08, y, 0.01, 0.198, SILL)
    w.bar(a, b, y + 0.43, y + 0.49, 0.07, 0.111, SILL)


def portal(w, y):
    # One low platform, two risers, a handrail on each side of the middle flight.
    mid = w.L / 2
    w.bar(0, w.L, y - 0.65, 9.37, -0.09, 0.035, (200, 198, 193))
    for bottom, high in [(y, 2.95), (y + 3.99, 3.55)]:
        glass(w, 1, w.L - 1, bottom, high, 10, 0)
    w.bar(0.87, w.L - 0.87, y + 3, y + 3.94, 0.04, 0.2, STONE)
    for x in [1.01, mid - 3.5, mid + 3.5, w.L - 1.08]:
        w.bar(x - 0.077, x + 0.077, y, 7.77, 0.071, 0.22, STONE)
    for x in [1.16, 2.17, w.L - 2.37, w.L - 1.33]:
        w.bar(x, x + 0.036, y + 0.88, y + 1.35, 0.118, 0.205, STEEL)
    w.bar(0.36, w.L - 0.36, 7.7, 7.79, -0.08, 2.42, SILL, mat=1)
    for x in np.linspace(0.42, w.L - 0.42, 18):
        w.bar(x - 0.042, x + 0.042, 7.56, 7.85, 0.035, 2.65, STEEL, mat=1)
    w.bar(0.48, w.L - 0.48, y - 0.58, y, 0.01, 2.18, (153, 146, 136))
    w.bar(0.48, w.L - 0.48, y - 0.52, y - 0.142, 2.18, 2.65, (126, 121, 119))
    for x in [mid - 1.5, mid + 1.5]:
        for d in [1.41, 2.12, 2.63]:
            w.m.pipe(w.at(x, y - 0.22, d), w.at(x, y + 0.91, d), 0.035, 0.035, STEEL, n=6)
            a, _, b = w.at(x, 0, d)
            w.m.solid(a, b, 0.083, y - 0.22, y + 0.96)
        w.m.pipe(w.at(x, y + 0.94, 1.35), w.at(x, y + 0.94, 2.73), 0.04, 0.04, STEEL, n=8)
    for x in [2.4, mid, w.L - 2.4]:
        w.bar(x - 0.27, x + 0.27, 7.56, 7.69, 1.02, 1.33, (251, 242, 213), light=w.m.pane())


def facades(m, school, ground):
    ws = list(walls(m, m.ring))
    if school:
        w = Wall(m, m.ring[4], m.ring[6], ws[4].at(0, 0, 2)[::2])
        portal(w, ground(w, w.L / 2, 2.58) + 0.282)
    for j, w in enumerate(ws):
        h = 8.24 if school else 4.76
        if school and j in [4, 5]:
            continue
        col = STONE if school else (235, 222, 193)
        w.quad(0, w.L, -1.7, h, 0, col)
        w.bar(0, w.L, -1.72, 0.34, -0.012, 0.045, STEEL)
        w.bar(0, w.L, h - 0.12, h + 0.06, -0.22, 0.13, ZINC)
        if school:
            w.bar(0, w.L, 3.96, 4.11, 0, 0.24, SILL)
        if w.L < 3.12:
            continue
        count = max(1, round(w.L / (5.35 if school else 4.23)))
        span = w.L / count
        for i in range(count):
            x = (i + 0.5) * span
            width = min(3.92, span - 0.84)
            if not school and ((j == 6 and i == 3) or (j == 1 and i == 2)):
                y = ground(w, x, 0.5) + 0.058
                glass(w, x - 1.29, x + 1.29, y, 2.65, 3, 2)
                w.bar(x - 1.68, x + 1.68, y + 2.79, y + 2.97, 0, 1.59, (94, 139, 145))
                w.bar(x - 1.52, x + 1.52, y - 0.25, y, 0, 0.95, SILL)
                for a in [x - 0.39, x + 0.39]:
                    w.bar(a - 0.023, a + 0.023, y + 0.8, y + 1.35, 0.08, 0.2, STEEL)
                continue
            for f in range(2 if school else 1):
                y = 1.09 + 3.83 * f if school else ground(w, x, 0.2) + 0.81
                slim = school and (j in [7, 20] and f or j in [2, 17] and i == 1)
                width1 = 1.04 if slim else width
                if school and j in [2, 17] and f and i != 1:
                    width1 -= 0.9
                    for side in [-1, 1]:
                        a = x + side * (width1 / 2 + 0.5)
                        w.bar(a - 0.39, a + 0.39, 4.13, 7.53, 0, 0.103, TRIM[(j + i + side) % 4])
                glass(
                    w,
                    x - width1 / 2,
                    x + width1 / 2,
                    y,
                    2.21,
                    1 if slim else 3,
                    i + j + f,
                    j in [2, 17] and f == 0,
                )
                if school and (i + 2 * f + j) % 4 == 1:
                    a = x - 0.49
                    w.bar(a, a + 0.93, y - 0.79, y - 0.19, 0.06, 0.47, (194, 189, 174))
                    for v in np.arange(y - 0.71, y - 0.24, 0.082):
                        w.quad(a + 0.07, a + 0.73, v, v + 0.042, 0.482, STEEL)
            if w.L > 8 and i % 3 == 0:
                w.m.pipe(
                    w.at(span * i + 0.18, -1, 0.18), w.at(span * i + 0.18, h, 0.18), 0.072, 0.072, SILL, n=6
                )
    y = 8.12 if school else 4.71
    for tri in sh.get_parts(sh.constrained_delaunay_triangles(sh.Polygon(m.ring))):
        m.face([(x, y, z) for x, z in list(tri.exterior.coords)[:3]], ZINC, (0, 1, 0))
    if school:
        # Raised metal roof over the glazed vestibule and the central rooflight.
        w = Wall(m, m.ring[4], m.ring[6], ws[4].at(0, 0, 2)[::2])
        w.bar(0, w.L, 8, 9.32, -22.43, -0.02, STONE)
        w.quad(0, w.L, 8, 9.32, -22.43, SILL)
        for x in np.arange(0.16, w.L - 0.05, 0.68):
            w.bar(x, x + 0.04, 9.3, 9.39, -22.44, 0.02, SILL)
        ws[15].bar(11, 19, 8.06, 8.66, -13, -9, STEEL)
        for x in np.arange(11.04, 18.9, 1):
            ws[15].bar(x, x + 0.92, 8.65, 8.69, -12.86, -9.12, (49, 73, 81), mat=2)
    else:
        w = ws[2]
        mid, edge = 6.4, 12.85
        for a, b in [(0, mid), (edge, mid)]:
            m.face(
                [w.at(0, 4.84, -a), w.at(w.L, 4.84, -a), w.at(w.L, 6.51, -b), w.at(0, 6.51, -b)],
                (153, 93, 81),
                (0, 1, 0),
            )
        for x in [0, w.L]:
            m.face(
                [w.at(x, 4.84, 0), w.at(x, 6.51, -mid), w.at(x, 4.84, -edge)],
                STONE,
                (w.t[0], 0, w.t[1]) if x else (-w.t[0], 0, -w.t[1]),
            )
        for k in np.arange(1, 22, 2.24):
            for a in np.arange(1, 18, 4):
                ws[1].bar(k, k + 1.98, 4.78, 4.92, -a - 3.72, -a, STEEL)
                ws[1].bar(k + 0.08, k + 1.9, 4.9, 4.96, -a - 3.62, -a - 0.1, (66, 69, 82), mat=2)


def court(W, school, kinder, out_root):
    a, b = school.ring[:2]
    t = np.subtract(b, a)
    t /= np.linalg.norm(t)
    n = np.array([-t[1], t[0]])

    def pt(x, d):
        return (a + t * x + n * d).tolist()

    def pad(x1, x2, d1, d2):
        return sh.Polygon([pt(x, d) for x, d in [(x1, d1), (x2, d1), (x2, d2), (x1, d2)]])

    # Two axes enter from the north sidewalk. The east walk serves Kokiche.
    area = (
        sh.union_all(
            [
                pad(-2.2, 9.3, -59, 20.8),
                pad(5, 31, -38.5, -35.7),
                pad(28, 36, -59, -12),
                pad(3, 68.9, -18.4, 1),
                pad(67.5, 73, -15, 6.7),
                pad(-2, 23, 9.4, 17.2),
                pad(89.4, 103, -58, -47),
                pad(90.5, 97, -29.3, 14),
                pad(85.9, 95, 11, 20.1),
            ]
        )
        - sh.Polygon(school.ring)
        - sh.Polygon(kinder.ring)
    )
    x0, z0, x1, z1 = area.bounds
    for x, z, r, _ in W.trees:
        if x0 - 1 < x < x1 + 1 and z0 - 1 < z < z1 + 1:
            area -= sh.Point(x, z).buffer(max(0.5, r * 0.28), quad_segs=6)
    road = []
    for j in range(int(z0 * 2), int(z1 * 2) + 1):
        start = None
        end = int(x1 * 2) + 1
        for i in range(int(x0 * 2), end + 1):
            if i < end and W._road_surface_height(i / 2 + 0.25, j / 2 + 0.25):
                if start is None:
                    start = i
            elif start is not None:
                road.append(sh.box(start / 2, j / 2, i / 2, j / 2 + 0.5))
                start = None
    area = sh.set_precision(area - sh.union_all(road), 0.02)
    area = sh.set_precision(sh.union_all(polygons(area, 0.26)), 0)
    core = area.buffer(-0.21)
    ground = MeshBuilder()
    cx, cz = pt(46, -17)
    for part, col in [(core, (177, 169, 152)), (area - core, (128, 119, 107))]:
        for p in polygons(part, 0.001):
            pts = triangles(p, 1.8).reshape(-1, 2)
            v = np.column_stack([pts[:, 0] - cx, np.full(len(pts), paving.LIFT / 100), pts[:, 1] - cz])
            faces = np.arange(len(v)).reshape(-1, 3)
            A, B, C = v.astype(np.float32)[faces].transpose(1, 0, 2)
            keep = np.abs(np.cross(B - A, C - A)[:, 1]) > 1e-5
            if keep.any():
                ground.add_mesh(v, faces[keep], col, light=148)
    outline = [[list(r.coords) for r in (p.exterior, *p.interiors)] for p in polygons(area)]
    write_ultra_asset(
        ground,
        "osm_square_dunja_walk",
        cx,
        cz,
        list(area.envelope.exterior.coords)[:-1],
        out_root=out_root,
        elevation_mode="conform",
        extra={"pave": outline},
        address=SITES[SCHOOL][1],
        district="Кисела Вода",
        status="Dunja court",
    )
    # Benches facing the walk, with slatted seats and steel armrests.
    base = W.th_v(*np.array(school.ring).T).mean()
    for x, d, side in [(27.76, -46, 1), (36.24, -39, -1), (27.76, -29, 1), (36.24, -25, -1)]:
        w = Wall(school, pt(x, d - 1), pt(x, d + 1), pt(x + side, d))
        y = W.th(*pt(x, d)) - base
        for j in range(4):
            w.bar(0, 2, y + 0.406, y + 0.46, j * 0.13, j * 0.13 + 0.11, (139 + j * 7, 74 + j * 3, 50))
        for v in [0.63, 0.78]:
            w.bar(0, 2, y + v, y + v + 0.106, 0, 0.057, (152, 76, 53))
        for u in [0.13, 1.87]:
            w.bar(u, u + 0.06, y - 0.18, y + 0.87, -0.04, 0.02, STEEL)
            w.bar(u, u + 0.06, y - 0.18, y + 0.62, 0.42, 0.48, STEEL)
            w.bar(u, u + 0.06, y + 0.59, y + 0.64, 0.01, 0.46, STEEL)
        for u in np.linspace(0.18, 1.82, 5):
            xx, _, zz = w.at(u, 0, 0.21)
            school.solid(xx, zz, 0.24, y, y + 0.88)
    print(
        "School gate, steps, court, street",
        *[pt(x, d) for x, d in [(36, -10.4), (36, -13.6), (31, -21), (31, -56)]],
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
    models = {}
    for i in SITES:
        raw = next(e["geometry"] for e in elements if e["id"] == i)
        source = [geo.project(p["lat"], p["lon"]) for p in raw[:-1]]
        ((_, _, idx, dx, dz, _),) = ultrabld._matches(W, [(i, dict(ring=source))])
        assert dx == dz == 0
        q = list(W.buildings[idx]["ring"])
        assert len(q) == (21 if i == SCHOOL else 8)
        m = models[i] = Building(q)
        base = float(W.th_v(*np.array(q).T).mean())

        def ground(w, u, d):
            return W.th(*w.at(u, 0, d)[::2]) - base

        facades(m, i == SCHOOL, ground)
        print(i, idx, base)
    court(W, models[SCHOOL], models[CHILDCARE], out_root)
    for i, m in models.items():
        slug, name = SITES[i]
        write_ultra_asset(
            m,
            f"osm_{i}_{slug}",
            m.cx,
            m.cz,
            m.ring,
            out_root=out_root,
            freestanding=False,
            night_attr="_WINDOW_ID",
            extra=dict(noStairs=True, noSkirt=True, solids=m.solids),
            address=name,
            district="Кисела Вода",
            status="Kisela Voda schools",
        )


if __name__ == "__main__":
    generate()
