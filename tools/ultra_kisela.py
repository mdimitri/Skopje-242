"""Pelagonija student residence on Bozidar Adzija in Kisela Voda.

Run from the game root using the city cache. Pre-renovation front from
Wikimedia Commons (Студентски дом Пелагонија.jpg) and Meta.mk's fire report.
Dron2026 defines the three roof volumes. Rear joinery and heights are estimates.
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
from centar_ground import polygons, triangles
from centar_ministries import walls
from square_kit import MeshBuilder, write_ultra_asset

OSM = 1517855529
CREAM = (224, 220, 207)
TRIM = (241, 236, 225)
IRON = (48, 46, 46)
BASE = (157, 147, 133)
GLASS = (62, 79, 85)
METAL = (144, 65, 58)
RAIL = (102, 59, 48)
ATTIC = 21.8
DISTRICT = "Кисела Вода"


def rooms(w, bays, first, top, short=False):
    span = w.L / bays
    # Deep painted window reveals, three lights and slim transom.
    for f in range(first, top):
        y = 0 if f == 0 else 0.8 + 3 * f
        v = y + (0.87 if f else 0.67)
        sy = 1.84 if f else 2.67
        holes = []
        for i in range(bays):
            x = (i + 0.5) * span
            width = min(span * 0.64, 2.77) if not short or i % 3 == 1 else 1.15
            a, b = x - width / 2, x + width / 2
            holes.append((x, v, width, sy, False))
            w.quad(a, b, v, v + sy, -0.23, CREAM)
            n = 3 if width > 1.5 else 1
            color = [GLASS, (79, 91, 92), (98, 108, 109), (114, 123, 122)][(f * 7 + i * 13 + i * f) % 4]
            light = w.m.pane()
            for u in range(n):
                left = a + width * u / n + 0.064
                right = a + width * (u + 1) / n - 0.064
                w.quad(left, right, v + 0.068, v + sy - 0.08, -0.185, color, mat=2, light=light)
            w.quad(a, b, v + sy - 0.53, v + sy - 0.45, -0.145, TRIM)
            if f and n == 3:
                for h in (0.06, 0.19):
                    w.bar(a - 0.04, b + 0.04, v + h, v + h + 0.065, 0.04, 0.13, RAIL, ends=False)
                for u in [a + 0.17, b - 0.17]:
                    w.quad(u - 0.035, u + 0.035, v - 0.08, v + 0.28, 0.08, RAIL)
        w.wall(y if f else -1.65, y + 3 if f else 3.8, holes, CREAM, depth=0.23)
        w.quad(0, w.L, y + 2.81, y + 3 if f else 3.16, 0.038, TRIM)
    for i in range(bays + 1):
        u = i * span
        w.bar(
            max(0, u - 0.22),
            min(w.L, u + 0.22),
            3.8 if first else -0.95,
            0.8 + top * 3,
            0,
            0.088,
            TRIM,
            ends=False,
        )
    if first == 0:
        w.bar(0, w.L, -1.7, 0.32, 0, 0.11, BASE)
    if top > 3:
        for i in [0, bays // 2]:
            u = i * span + 0.31
            w.m.pipe(w.at(u, -0.85, 0.19), w.at(u, ATTIC, 0.19), 0.084, 0.084, RAIL, n=8, mat=1)


def tower(m, q, n):
    ws = list(walls(m, q))
    for j, w in enumerate(ws):
        count = [n, 4, n, 4][j]
        # The end walls above the low connecting structures are only visible above them.
        rooms(w, count, 2 if j == 3 and n == 9 or j == 0 and n == 6 else 0, 7, j % 2 == 1)
        if (j == 3 and n == 9) or (j == 0 and n == 6):
            w.quad(0, w.L, 5.67, 6.8, 0, CREAM)
        w.bar(-0.52, w.L + 0.52, ATTIC - 0.17, ATTIC, -0.03, 0.54, IRON, mat=1)
        attic = (
            [((k + 0.5) * w.L / count, ATTIC + 0.91, 2.39, 1.52, False) for k in range(count)]
            if j % 2 == 0
            else []
        )
        w.wall(ATTIC, ATTIC + 3.26, attic, METAL, -0.52, w.L + 0.52, depth=0.64, d=0.52)
        for x, y, b, h, _ in attic:
            w.quad(x - b / 2, x + b / 2, y, y + h, -0.12, GLASS, mat=2, light=m.pane())
            w.quad(x - 0.05, x + 0.05, y, y + h, -0.07, CREAM)
        for x in np.arange(-0.4, w.L + 0.5, 0.245):
            for lo, hi in [(0, 0.91), (2.43, 3.26)] if any(abs(x - a[0]) < 1.23 for a in attic) else [(0, 3.26)]:
                w.quad(x, x + 0.046, ATTIC + lo, ATTIC + hi, 0.564, (118, 53, 49))
    roof(ws[0], ws[1].L, ATTIC + 3.26, 1.44, 0.55, (166, 92, 81), n)


def roof(w, depth, y, rise, overhang, paint, n):
    a, b = -overhang, w.L + overhang
    for start in [-depth - overhang, overhang]:
        mid = -depth / 2
        w.m.face(
            [w.at(a, y, start), w.at(b, y, start), w.at(b, y + rise, mid), w.at(a, y + rise, mid)],
            paint,
            (0, 1, 0),
            mat=1,
        )
        for u in [a, b]:
            w.m.face(
                [w.at(u, y, start), w.at(u, y + rise, mid), w.at(u, y, mid)],
                paint,
                np.subtract(w.at(u, 0), w.at(w.L / 2, 0)),
            )
        for x in np.arange(a + 0.25, b - 0.05, 0.92):
            w.m.face(
                [
                    w.at(u, h + 0.046, d)
                    for u, h, d in [
                        (x, y, start),
                        (x + 0.043, y, start),
                        (x + 0.043, y + rise, mid),
                        (x, y + rise, mid),
                    ]
                ],
                tuple(int(c * 0.83) for c in paint),
                (0, 1, 0),
            )
        for x in np.linspace(3.3, w.L - 3.3, n // 2 + 1):
            d = (start + mid) / 2
            w.bar(x - 0.55, x + 0.55, y + 0.49, y + 1.52, d - 0.54, d + 0.54, BASE)
            w.bar(x - 0.64, x + 0.64, y + 1.52, y + 1.69, d - 0.61, d + 0.61, IRON)
    w.bar(a, b, y + rise - 0.02, y + rise + 0.12, -depth / 2 - 0.16, -depth / 2 + 0.16, BASE, mat=1)


def porch(w, level):
    # The open entrance has a pair of steel lattice canopies. Keep the centre clear.
    def beam(a, b, r=0.04):
        w.m.pipe(w.at(*a), w.at(*b), r, r, IRON, n=6, mat=1, cap0=False, cap1=False)

    for a, b, n, h in [(0, 7.65, 3.85, 4.24), (1.72, 5.93, 8.48, 3.46)]:
        c = (a + b) / 2
        start = 0.03 if not a else 3.75
        for u in [a, b]:
            for d in [start + 0.23, n - 0.32]:
                for t in [-0.14, 0.14]:
                    beam((u + t, level(u, d) - 0.14, d), (u + t, h, d), 0.054)
                    px, _, pz = w.at(u + t, 0, d)
                    w.m.solid(px, pz, 0.085, level(u, d) - 0.12, h)
                for k in range(4):
                    v0 = level(u, d)
                    y = v0 + (h - v0) * k / 4
                    t = 0.14 * (-1) ** k
                    beam((u - t, y, d), (u + t, y + (h - v0) / 4, d), 0.028)
            beam((u, h - 0.37, start), (u, h - 0.37, n), 0.047)
            beam((u, h, start), (u, h, n), 0.057)
            for k in range(8):
                beam(
                    (u, h - 0.37 * (k % 2), start + (n - start) * k / 8),
                    (u, h - 0.37 * ((k + 1) % 2), start + (n - start) * (k + 1) / 8),
                    0.025,
                )
            for d in np.linspace(start, n, 4):
                beam((u, h, d), (c, h + 0.78, d), 0.062)
            pts = [w.at(u, h, start), w.at(u, h, n), w.at(c, h + 0.78, n), w.at(c, h + 0.78, start)]
            w.m.face(pts, (139, 144, 141), (0, 1, 0), mat=1)
            w.m.face([np.subtract(v, [0, 0.06, 0]) for v in pts], (117, 114, 106), (0, -1, 0))
        beam((c, h + 0.78, start), (c, h + 0.78, n), 0.064)
        w.bar(c - 0.68, c + 0.68, h + 0.4, h + 0.49, n - 1.42, n - 1.22, TRIM, light=w.m.pane())


def grounds(W, m, q, base, out_root):
    front = Wall(m, q[7], q[6], q[7] + np.array([3, 5]))
    center = 36.46

    def point(u, d):
        return front.at(u, 0, d)[::2]

    def height(u, d):
        return W.th(*point(u, d)) - base + paving.LIFT / 100

    door = Wall(m, point(center - 3.825, 0), point(center + 3.825, 0), point(center, 3))
    porch(door, lambda u, d: height(u + center - 3.825, d))
    floor = height(center, 0.2)
    door.quad(0, 7.65, -1.71, 5.68, -0.18, BASE)
    door.window((3.825, floor, 6.12, 3.17, False), 0.14, cols=6, rows=(0.83,), frame=IRON, glass=GLASS)
    for u in [3.65, 4.0]:
        door.bar(u - 0.035, u + 0.035, floor + 0.79, floor + 1.57, -0.16, 0.02, IRON)
    door.bar(-0.07, 7.72, 5.68, 5.91, -0.21, 0.28, BASE)
    # Picket fence runs parallel with the road inside the property.
    for a, b in [(1.2, 33.6), (39.32, 86.9)]:
        for i in range(round((b - a) / 2)):
            x = a + i * (b - a) / round((b - a) / 2)
            r = x + (b - a) / round((b - a) / 2)
            y = height((x + r) / 2, 6)
            front.bar(x, r, y - 0.24, y + 0.19, 5.84, 6.14, BASE, ends=False)
            for h in [0.36, 1.01]:
                front.bar(x, r, y + h, y + h + 0.064, 5.94, 6.04, CREAM, ends=False)
            for k in range(10):
                u = x + (r - x) * k / 10
                front.bar(u - 0.028, u + 0.028, y + 0.17, y + 1.23, 6, 6.09, TRIM, ends=False)
                px, pz = point(u, 6)
                m.solid(px, pz, 0.074, y - 0.1, y + 1.24)
    area = sh.Polygon(
        [
            point(center + u, d)
            for u, d in [
                (-3.85, 0),
                (3.85, 0),
                (3.85, 3.8),
                (2.74, 4.6),
                (2.74, 9.85),
                (-2.74, 9.85),
                (-2.74, 4.6),
                (-3.85, 3.8),
            ]
        ]
    )
    xmin, zmin, xmax, zmax = area.bounds
    cells = [
        sh.box(i / 2, j / 2, i / 2 + 0.5, j / 2 + 0.5)
        for i in range(int(xmin * 2), int(xmax * 2) + 1)
        for j in range(int(zmin * 2), int(zmax * 2) + 1)
        if W._road_surface_height(i / 2 + 0.25, j / 2 + 0.25)
    ]
    area = area - sh.union_all(cells)
    paving_mesh = MeshBuilder()
    core = area.buffer(-0.24)
    for s, col in [(core, (190, 184, 169)), (area - core, (126, 119, 109))]:
        for poly in polygons(s, 0.001):
            t = triangles(poly, 1.0).reshape(-1, 2)
            v = np.column_stack([t[:, 0] - m.cx, np.full(len(t), paving.LIFT / 100), t[:, 1] - m.cz])
            paving_mesh.add_mesh(v, np.arange(len(t)).reshape(-1, 3), col, light=161)
    outline = [[list(r.coords) for r in (poly.exterior, *poly.interiors)] for poly in polygons(area)]
    write_ultra_asset(
        paving_mesh,
        "osm_square_pelagonija_walk",
        m.cx,
        m.cz,
        list(area.envelope.exterior.coords)[:-1],
        out_root=out_root,
        address="Приод до студентскиот дом",
        district=DISTRICT,
        status="Kisela Voda paving",
        elevation_mode="conform",
        extra={"pave": outline},
    )


def generate(out_root=Path("assets/buildings")):
    W = world.World.__new__(world.World)
    for key in ("meta", "terrain", "props", "buildings", "surf", "roads", "chunks"):
        with open("data/cache/world/" + key + ".pkl", "rb") as f:
            vars(W).update(pickle.load(f))
    W._load_terrain()
    W._road_surface_cache = {}
    W._rs_last = (None, None)
    data = json.loads(Path("data/osm/buildings.json").read_text(encoding="utf8"))
    elem = next(e for e in data["elements"] if e["id"] == OSM)
    raw = [geo.project(p["lat"], p["lon"]) for p in elem["geometry"][:-1]]
    ((_, _, idx, _, _, _),) = ultrabld._matches(W, [(OSM, dict(ring=raw))])
    q = list(W.buildings[idx]["ring"])
    assert len(q) == 8
    m = Building(q)
    base = float(W.th_v(*np.array(q).T).mean())
    front = Wall(m, q[7], q[6], q[7] + np.array([3, 5]))

    def p(x, d):
        return front.at(x, 0, d)[::2]

    tower(m, [p(40.285, 0), q[6], q[5], q[4]], 9)
    tower(m, [q[1], q[4], q[3], q[2]], 6)
    hall = [q[7], p(32.635, 0), p(32.635, -21.04), q[0]]
    hallwalls = list(walls(m, hall))
    for j, w in enumerate(hallwalls):
        if j == 2:
            w.quad(24.81, w.L, -1.7, 6.8, 0, CREAM)
        elif j == 1:
            w.quad(0, w.L, 5.69, 6.8, 0, CREAM)
        else:
            rooms(w, 7 if j == 0 else 4, 0, 2)
    roof(hallwalls[0], 21.04, 6.8, 1.75, 0.22, (126, 114, 100), 3)
    front.bar(32.63, 40.31, 5.47, 5.81, -21.04, -0.11, BASE)
    grounds(W, m, q, base, out_root)
    write_ultra_asset(
        m,
        f"osm_{OSM}_Pelagonija",
        m.cx,
        m.cz,
        q,
        out_root=out_root,
        address="Божидар Аџија 12",
        district=DISTRICT,
        status="Kisela Voda student residence",
        freestanding=False,
        extra={"noStairs": True, "noSkirt": True, "solids": m.solids},
        night_attr="_WINDOW_ID",
    )


if __name__ == "__main__":
    generate()
