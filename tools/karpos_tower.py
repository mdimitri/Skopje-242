"""Northern end of the Karpoš retail block, run with the game root as cwd.
MGF and Torax front and rear photographs show the projecting green and
grey balconies, banded stair enclosure, glazed base and five-tier deck.
Torus gives a 60 m height. Parking is an exterior shell.
"""

import json
import pickle
import sys
from pathlib import Path
import numpy as np
import shapely as sh

sys.path[:0] = ["src", "tools"]
import geo, world, paving, ultrabld
from centar_facade import Building
from centar_ministries import walls
from centar_ground import polygons, triangles
from square_kit import MeshBuilder, write_ultra_asset

TOWER, DECK = 546416719, 223288691
WHITE = (224, 220, 207)
BEIGE = (188, 183, 167)
BROWN = (142, 135, 117)
GREEN = (142, 191, 70)
BLACK = (53, 58, 62)
IRON = (128, 139, 145)
GLASS = (58, 79, 98)
META = dict(district="Карпош", address="Љубљанска", status="Karpos retail block")


def roof(m, q, y, col):
    for tri in sh.get_parts(sh.constrained_delaunay_triangles(sh.Polygon(q))):
        m.face([(x, y, z) for x, z in list(tri.exterior.coords)[:3]], col, (0, 1, 0), mat=1)


def panels(w, lo, hi):
    # The side cores are solid except for a deep vertical expansion joint.
    w.quad(0, w.L, lo, hi, 0, BEIGE)
    for h in np.arange(hi - 2.16, lo, -2.16):
        w.quad(0, w.L, h, h + 0.044, 0.043, BROWN)
    x = w.L * 0.65
    w.bar(x - 0.26, x + 0.26, lo, hi, 0.014, 0.15, BLACK)
    for a in (x - 0.46, x + 0.22):
        w.bar(a, a + 0.24, lo, hi, 0, 0.33, WHITE)


def retail(w, door):
    n = max(3, round(w.L / 1.53))
    for k in range(n):
        a, b = k * w.L / n, (k + 1) * w.L / n
        for y, h in [(-1.0, 3.77), (3.77, 7.29), (7.29, 10.82), (10.82, 14.4)]:
            w.quad(a, b, y, h, 0, GLASS, mat=2, light=w.m.pane())
            w.quad(a, b, h - 0.76, h, 0.04, (95, 128, 157), mat=2)
            w.bar(a, a + 0.055, y, h, 0, 0.096, IRON, ends=False)
        if k % 6 == 0:
            w.bar(a, a + 0.23, -1, 14.4, 0, 0.19, WHITE)
    if not door:
        return
    x = w.L * 0.55
    w.bar(x - 8.6, x + 8.6, 3.54, 4.44, 0, 2.54, BLACK)
    for u in (-8.6, 7.86):
        w.bar(x + u, x + u + 0.74, 4.4, 14.4, 0, 0.27, BLACK)
    for u in [-2.4, -1.2, 0, 1.2, 2.4]:
        w.bar(x + u - 0.039, x + u + 0.039, -0.36, 3.08, 0.06, 0.24, BLACK)
    w.bar(x - 2.44, x + 2.44, 3.08, 3.26, 0.04, 0.26, IRON)
    for u in [-1, 1]:
        w.bar(x + u * 1.03, x + u * 1.03 + 0.048, 0.82, 1.65, 0.16, 0.34, IRON)
        w.bar(x + u * 4.68 - 1.42, x + u * 4.68 + 1.42, 3.44, 3.54, 1.74, 2.02, WHITE, light=w.m.pane())


def housing(w, level):
    y = 14.4 + 3.16 * level
    # Solid banded end gallery, broad cream field and central taupe panel.
    w.quad(0, 8.52, y, y + 3.16, 0, BLACK)
    w.bar(0, 8.52, y, y + 1.75, 0, 0.31, WHITE)
    if level in (4, 9):
        w.quad(0.12, 8.48, y + 1.75, y + 3.16, 0.06, GLASS, mat=2, light=w.m.pane())
    for i in range(12):
        pitch = (w.L - 8.52) / 12
        a = 8.52 + pitch * i
        b = a + pitch
        mid = a + pitch / 2
        projecting = i in (0, 3, 6, 9, 11)
        width = 1.98 if projecting else 1.74
        hole = (mid, y + 0.16 if projecting else y + 0.93, width, 2.43 if projecting else 1.38, False)
        col = WHITE if i < 2 or i > 9 else BEIGE
        if 3 <= i <= 8:
            col = BROWN
        if level == 2 and i in (4, 5):
            col = GREEN
        w.wall(y, y + 3.16, [hole], col, a, b, depth=0.24)
        w.quad(mid - width / 2, mid + width / 2, hole[1], hole[1] + hole[3], -0.24, BLACK)
        light = w.m.pane()
        for u, v in [(mid - width / 2 + 0.065, mid - 0.036), (mid + 0.036, mid + width / 2 - 0.065)]:
            w.quad(u, v, hole[1] + 0.063, hole[1] + hole[3] - 0.066, -0.184, GLASS, mat=2, light=light)
        if not projecting:
            continue
        accent = GREEN if i in (6, 9, 11) else (156, 153, 141)
        if i == 9 and level in (5, 6):
            accent = (195, 41, 48)
        if i == 9 and level == 4:
            accent = (244, 174, 49)
        r = pitch * 0.42
        w.bar(mid - r, mid + r, y - 0.06, y + 0.15, 0, 1.28, accent)
        w.bar(mid - r, mid + r, y + 0.15, y + 1.12, 1.13, 1.28, accent)
        for u in (mid - r, mid + r - 0.14):
            w.bar(u, u + 0.14, y + 0.15, y + 1.12, 0, 1.12, accent)
        w.bar(mid - r, mid + r, y + 1.12, y + 1.18, 1.08, 1.31, IRON, mat=1)
        if i in (3, 6, 9) and level % 3:
            u = mid - r if i == 3 else mid + r - 0.11
            w.bar(u, u + 0.11, y + 1.12, y + 3.08, 0, 1.27, accent)


def tower(m, q):
    faces = list(walls(m, q))
    for j, w in enumerate(faces):
        if j in (3, 7):
            panels(w, -1, 59.71)
        else:
            retail(w, j == 0)
            if j in (0, 4):
                for i in range(13):
                    housing(w, i)
            else:
                for i in range(13):
                    y = 14.4 + 3.16 * i
                    h = (w.L * 0.5, y + 0.93, 2.21, 1.41, False)
                    w.wall(y, y + 3.16, [h], BEIGE, depth=0.16)
                    w.window(h, depth=0.16, frame=BLACK, glass=GLASS, rows=())
            w.quad(0, w.L, 55.48, 59.71, 0, GLASS, mat=2)
            for u in np.arange(0.08, w.L - 0.13, 1.14):
                w.bar(u, u + 0.12, 55.48, 59.71, 0, 0.18, IRON)
            w.bar(0, w.L, 55.48, 55.84, 0, 0.33, WHITE)
        w.bar(0, w.L, 59.71, 60.0, -0.17, 0.77, WHITE)
    roof(m, q, 59.74, (145, 149, 150))
    # Mechanical screens are set back inside the roof edge.
    for a in range(7, 40, 9):
        ring = [faces[0].at(a + u, 0, d)[::2] for u, d in [(0, -6), (6, -6), (6, -12), (0, -12)]]
        for w in walls(m, ring):
            w.quad(0, w.L, 59.74, 61.32, 0, IRON)
            for h in np.arange(59.87, 61.24, 0.22):
                w.quad(0.15, w.L - 0.15, h, h + 0.1, 0.05, BLACK)
        roof(m, ring, 61.32, BEIGE)


def deck(m, q):
    shell = list(sh.Polygon(q).simplify(0.18).exterior.coords)[:-1]
    for w in walls(m, shell):
        w.quad(0, w.L, -1, 15.7, 0, (48, 54, 57))
        for i in range(5):
            y = i * 3.13
            w.bar(0, w.L, y - 0.24, y + 1.1, 0, 0.22, WHITE)
            for u in np.arange(0.63, w.L - 0.5, 0.82):
                w.quad(u, u + 0.042, y + 1.1, y + 2.89, 0.063, IRON)
            for v in [1.32, 1.58, 1.83, 2.08, 2.31]:
                w.quad(0, w.L, y + v, y + v + 0.026, 0.092, IRON)
            for u in np.arange(1, w.L - 2.5, 6):
                w.quad(u, u + 1.32, y + 2.52, y + 2.63, 0.042, WHITE, light=m.pane())
        for u in np.arange(0.03, w.L - 0.5, 6.1):
            w.bar(u, u + 0.47, -1, 15.61, 0, 0.26, WHITE)
        w.bar(0, w.L, 15.43, 16.18, -0.21, 0.26, BEIGE)
    roof(m, shell, 15.7, (139, 139, 129))
    for u in range(9, 53, 3):
        w = list(walls(m, q))[33]
        for s in (0, 20):
            pts = [w.at(u + a, 15.746, -d - s) for a, d in [(0, 3), (0.11, 3), (0.11, 8), (0, 8)]]
            m.face(pts, WHITE, (0, 1, 0))


def approach(q, W):
    # Only the street-facing tower forecourt. The access road and parking
    # circulation remain in the baked road network.
    m = MeshBuilder()
    c = np.mean(q, 0)
    w = next(walls(Building(q), q))
    area = sh.Polygon([w.at(u, 0, d)[::2] for u, d in [(0, 0), (w.L, 0), (w.L, 5), (0, 5)]])
    x0, z0, x1, z1 = area.bounds
    tiles = [
        sh.box(x / 2, z / 2, x / 2 + 0.5, z / 2 + 0.5)
        for x in range(int(x0 * 2) - 1, int(x1 * 2) + 1)
        for z in range(int(z0 * 2) - 1, int(z1 * 2) + 1)
        if W._road_surface_height(x / 2 + 0.25, z / 2 + 0.25)
    ]
    if tiles:
        area -= sh.union_all(tiles)
    for x, z, r, _ in W.trees:
        if x0 - 3 < x < x1 + 3 and z0 - 3 < z < z1 + 3:
            area -= sh.Point(x, z).buffer(max(0.5, r * 0.6))
    area = sh.set_precision(area, 0.01)
    for poly in polygons(area, 0.005):
        t = triangles(poly, 1.0).reshape(-1, 2) - c
        v = np.column_stack([t[:, 0], np.full(len(t), paving.LIFT / 100), t[:, 1]])
        m.add_mesh(v, np.arange(len(t)).reshape(-1, 3), (168, 163, 158), light=101)
    pave = [[list(r.coords) for r in (p.exterior, *p.interiors)] for p in polygons(area)]
    write_ultra_asset(
        m,
        "osm_square_karpos_tower_walk",
        *c,
        list(area.envelope.exterior.coords)[:-1],
        elevation_mode="conform",
        extra={"pave": pave},
        **META,
    )


def generate():
    W = world.World.__new__(world.World)
    for k in ("meta", "terrain", "props", "buildings", "surf", "roads", "chunks"):
        with open("data/cache/world/" + k + ".pkl", "rb") as f:
            vars(W).update(pickle.load(f))
    W._load_terrain()
    W._road_surface_cache = {}
    W._rs_last = (None, None)
    items = json.loads(Path("data/osm/buildings.json").read_text(encoding="utf8"))["elements"]
    sites = [
        (e["id"], dict(ring=[geo.project(p["lat"], p["lon"]) for p in e["geometry"][:-1]]))
        for e in items
        if e["id"] in (TOWER, DECK)
    ]
    matches = {i: index for i, _, index, _, _, _ in ultrabld._matches(W, sites)}
    for osm, paint in [(TOWER, tower), (DECK, deck)]:
        q = list(W.buildings[matches[osm]]["ring"])
        assert len(q) == (8 if osm == TOWER else 67)
        m = Building(q)
        paint(m, q)
        write_ultra_asset(
            m,
            f"osm_{osm}_Karpos",
            m.cx,
            m.cz,
            q,
            freestanding=False,
            night_attr="_WINDOW_ID",
            extra={"noStairs": True, "noSkirt": True},
            **META,
        )
        if osm == TOWER:
            approach(q, W)


if __name__ == "__main__":
    generate()
