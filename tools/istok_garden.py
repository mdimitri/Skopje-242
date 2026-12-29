"""Urban Garden, Treta Makedonska Brigada. Run from game root with city cache.
Street elevations from Golden Art, Mega Akustik and listing 106001 on
Starokupujem. Dron2026 for roof and garden layout. Rear doors and steps inferred.
"""

import json, sys, pickle
from pathlib import Path
import numpy as np
import shapely as sh

sys.path[:0] = ["src", "tools"]
import geo, world, ultrabld, paving
from centar_facade import Building
from centar_ministries import walls
from centar_river import Part
from centar_ground import polygons, triangles
from square_kit import MeshBuilder, write_ultra_asset

# Across the boulevard elevation, starting each ring at the west front corner.
IDS = {
    907724158: [1, 2, 4, 0],
    1462026874: [0, 1, 2, 3],
    907724159: [5, 0, 2, 3],
    1462026873: [0, 1, 2, 3],
    907724160: [4, 0, 1, 2],
}
IRON = (40, 43, 47)
WHITE = (234, 230, 218)
GLASS = (49, 67, 81)
ZINC = (145, 151, 154)
STONE = (155, 150, 143)
DISTRICT = "Аеродром"
FLOOR = 3.05


def apartments(w, y0, side, seed):
    # B is a loggia, P a paired window and S a single window.
    rhythm = ("BPBPSB" if w.L < 27 else "BPBPPSB") if side % 2 == 0 else "BSPBPPBBPPBPSB"
    n = len(rhythm)
    unit = w.L / n
    rng = np.random.default_rng(seed)
    top = y0 + 8 * FLOOR
    for i, kind in enumerate(rhythm):
        x = unit * (i + 0.5)
        balcony = kind == "B"
        width = unit * 0.86 if balcony else (2.13 if kind == "P" else 1.26)
        a, b = x - width / 2, x + width / 2
        depth = 1.21 if balcony else 0.21
        for k in range(8):
            y = y0 + k * FLOOR
            sill, h = (y + 0.13, 2.64) if balcony else (y + 0.87, 1.63)
            hole = (x, sill, width, h, False)
            w.wall(
                y,
                y + FLOOR,
                [hole],
                WHITE,
                i * unit,
                (i + 1) * unit,
                depth=depth,
                reveal=(137, 95, 74) if balcony else None,
            )
            w.quad(a, b, sill, sill + h, -depth, IRON)
            start = a + (0.44 if balcony else 0.085)
            end = b - (0.44 if balcony else 0.085)
            mid = start + 0.48 * (end - start)
            pane = w.m.pane()
            for l, r in [(start, end)] if kind == "S" else [(start, mid - 0.04), (mid + 0.04, end)]:
                w.quad(l, r, sill + 0.08, sill + h - 0.08, 0.047 - depth, GLASS, mat=2, light=pane)
            if balcony:
                w.bar(a - 0.13, b + 0.13, y - 0.16, y + 0.32, -0.02, 0.52, WHITE)
                w.quad(a - 0.09, b + 0.09, y + 0.32, y + 1.12, 0.47, (89, 105, 116), mat=2)
                w.bar(a - 0.12, b + 0.12, y + 1.12, y + 1.19, 0.42, 0.55, IRON)
                for u in (a - 0.08, x, b + 0.08):
                    w.quad(u - 0.022, u + 0.022, y + 0.32, y + 1.12, 0.51, IRON)
                for u in (a - 0.09, b + 0.09):
                    pts = [
                        w.at(u, v, d)
                        for v, d in [(y + 0.32, 0), (y + 0.32, 0.47), (y + 1.12, 0.47), (y + 1.12, 0)]
                    ]
                    w.m.face(pts, (84, 99, 108), np.subtract(w.at(u, 0), w.at(x, 0)), mat=2)
            elif rng.random() < 0.23:
                w.quad(
                    a + 0.06,
                    b - 0.06,
                    sill + h - rng.choice([0.57, 1.04, 1.57]),
                    sill + h - 0.04,
                    -0.095,
                    (63, 66, 69),
                )
        if i in ([2] if side % 2 == 0 else [3, 7, 10]):
            u = i * unit
            w.bar(u - 0.81, u + 0.12, y0, top, 0, 0.62, (29, 30, 33))
            for v in np.arange(y0, top - 0.07, 0.165):
                w.quad(u - 0.81, u + 0.12, v, v + 0.058, 0.66, (73, 73, 71))
    w.bar(-0.21, w.L + 0.21, top - 0.17, top + 0.51, 0, 0.59, WHITE)
    w.bar(-0.24, w.L + 0.24, top + 0.51, top + 0.62, 0, 0.64, ZINC, mat=1)


def stairs(w, threshold):
    x = w.L / 2
    for d, e, h in [(0, 1.28, threshold), (1.28, 2, threshold - 0.16)]:
        w.bar(x - 1.42, x + 1.42, h - 0.67, h, d, e, STONE)
        w.quad(x - 1.41, x + 1.41, h - 0.05, h - 0.012, e + 0.034, WHITE)
    for u in [x - 1.25, x + 1.25]:

        def rail(d, h):
            return w.at(u, threshold + h - 0.16 * max(0, d - 1.16) / 0.76, d)

        for d in np.linspace(0.08, 1.92, 14):
            px, y, pz = rail(d, 0)
            w.m.solid(px, pz, 0.064, y - 0.08, y + 1)
        for d in [0.08, 1.16, 1.92]:
            w.m.pipe(rail(d, -0.035), rail(d, 0.98), 0.047, 0.047, IRON, n=8, mat=1)
        for h in (0.48, 0.98):
            for d, e in [(0.08, 1.16), (1.16, 1.92)]:
                w.m.pipe(rail(d, h), rail(e, h), 0.037, 0.037, ZINC, n=8, mat=1)


def shops(w, W, base, deck, side, start=0, end=None):
    if end is None:
        end = w.L
    count = 2 * round((end - start) / 6.7) + 1
    pitch = (end - start) / count
    for k in range(count):
        x = start + (k + 0.5) * pitch
        a, b = x - pitch / 2, x + pitch / 2
        door = side % 2 == 0 and k == count // 2
        sill = W.th(*w.at(x, 0, 2 if door else 0)[::2]) - base + 0.04
        if door and side == 2:
            sill += 0.32
            stairs(w, sill)
        w.quad(a, b, -2, deck, -0.19, IRON)
        w.bar(a, a + 0.12, -2, deck, -0.18, 0.03, IRON)
        if k == count - 1:
            w.bar(b - 0.12, b, -2, deck, -0.18, 0.03, IRON)
        lo = sill if door else sill + 0.21
        cuts = [lo, lo + 2.55, deck - 1.36, deck - 0.23]
        light = w.m.pane()
        for v, t in zip(cuts, cuts[1:]):
            w.quad(a + 0.1, b - 0.1, v, t - 0.07, -0.127, GLASS, mat=2, light=light)
            w.bar(a + 0.1, b - 0.1, t - 0.07, t, -0.16, -0.03, IRON)
        w.bar(x - 0.035, x + 0.035, lo, deck - 0.23, -0.14, -0.024, IRON)
        if k % 2 == 0:
            w.bar(a - 0.04, a + 0.28, -2, deck, -0.15, 0.095, (51, 53, 56))
        if door:
            for sign in [-1, 1]:
                u = x + sign * 0.16
                w.m.pipe(w.at(u, lo + 0.85, 0.01), w.at(u, lo + 1.73, 0.01), 0.032, 0.032, ZINC, n=8, mat=1)
                u = x + sign * 1.14
                w.bar(u - 0.045, u + 0.045, lo, lo + 2.52, -0.14, 0, IRON)
            w.bar(x - 1.85, x + 1.85, lo + 2.72, lo + 2.86, -0.1, 1.61, IRON)
            w.bar(x - 1.69, x + 1.69, lo + 2.65, lo + 2.72, 1.22, 1.35, WHITE, light=w.m.pane())
    w.bar(start, end, deck - 0.23, deck, -0.19, 0.1, IRON)


def roof(m, q, ws, y):
    a, b, c, d = np.array(q)

    def pt(p, h):
        return (p[0], y + h, p[1])

    ridge = [(a + b) * 0.4 + (d + c) * 0.1, (d + c) * 0.4 + (a + b) * 0.1]
    for j, w in enumerate(ws):
        pts = [pt(q[j], 0.56), pt(q[(j + 1) % 4], 0.56)]
        if j % 2:
            pts.extend(pt(ridge[i], 2.08) for i in ([1, 0] if j == 1 else [0, 1]))
        else:
            pts.append(pt(ridge[j // 2], 2.08))
        m.face(pts, [(175, 181, 187), (195, 199, 201), (167, 172, 178), (182, 186, 190)][j], (0, 1, 0), mat=1)
        # Raised flashings along hip joints and ridge.
        m.pipe(pts[0], pts[-1], 0.097, 0.097, (116, 127, 137), n=6, mat=1)
        if j == 1:
            m.pipe(pts[2], pts[3], 0.134, 0.134, ZINC, n=6, mat=1)
        if j % 2:
            for x in np.arange(6, w.L - 3, 11.9):
                w.bar(x - 1, x + 1, y + 0.63, y + 1.58, -2.62, -1, ZINC)
                w.bar(x - 1.06, x + 1.06, y + 1.58, y + 1.69, -2.68, -0.94, IRON)
    for s in np.linspace(0, 1, 11):
        p = ridge[0] * (1 - s) + ridge[1] * s
        m.pipe(pt(p, 1.94), pt(p, 2.99), 0.24, 0.24, ZINC, n=8, mat=1)
        m.pipe(pt(p, 2.99), pt(p, 3.14), 0.32, 0.32, IRON, n=8, mat=1)


def terrace(m, q, ws, y):
    m.face([(x, y, z) for x, z in q], (201, 193, 172), (0, 1, 0))
    for w in ws[::2]:
        w.bar(0, w.L, y, y + 0.68, -0.32, 0.06, WHITE)
        for u in [2, w.L - 2]:
            w.bar(u - 1.23, u + 1.23, y - 0.06, y + 0.29, -23, -3, STONE)
            for k in range(10):
                w.bar(
                    u - 1.11,
                    u + 1.11,
                    y + 0.23,
                    y + 0.48 + 0.075 * (k % 3),
                    -22.9 + 2 * k,
                    -21 + 2 * k,
                    (79 + k % 4 * 6, 92 + k % 3 * 8, 49),
                )
        for u in [w.L / 2 - 1.44, w.L / 2 + 1.44]:
            for t in range(5, 23, 3):
                w.bar(u - 0.76, u + 0.76, y - 0.07, y + 0.28, -t - 1, -t + 1, ZINC)
                w.bar(u - 0.65, u + 0.65, y + 0.22, y + 0.45, -t - 0.89, -t + 0.89, (93, 120, 136), mat=2)


def approaches(rings, W):
    fixtures = Part(2368, 1886)
    lamps = []
    site = sh.union_all([sh.Polygon(q) for q in rings])
    area = site.convex_hull.buffer(5.1, join_style=2) - site
    # Preserve the cached road and sidewalk cells verbatim.
    x0, z0, x1, z1 = area.bounds
    cells = [
        (x / 2, z / 2)
        for x in range(int(x0 * 2), int(x1 * 2) + 1)
        for z in range(int(z0 * 2), int(z1 * 2) + 1)
        if W._road_surface_height(x / 2 + 0.25, z / 2 + 0.25)
    ]
    if cells:
        xx, zz = np.array(cells).T
        area -= sh.union_all(sh.box(xx, zz, xx + 0.5, zz + 0.5))
    for b in W.buildings:
        x, z = b["ring"][0]
        if x0 - 120 < x < x1 + 120 and z0 - 120 < z < z1 + 120:
            area -= sh.Polygon(b["ring"]).buffer(0)
    for i, q in enumerate(rings):
        for j, w in enumerate(walls(fixtures, q)):
            if j % 2:
                continue
            u = w.L / 2
            # Leave a central opening to each lobby and a cross path behind it.
            if i % 2 and j == 2:
                for a in [u - 3.54, u + 3.54]:
                    bed = sh.Polygon(
                        [
                            w.at(a + t, 0, d)[::2]
                            for t, d in [(-1.43, 2.7), (1.43, 2.7), (1.43, 7.88), (-1.43, 7.88)]
                        ]
                    )
                    if not area.contains(bed):
                        continue
                    area -= bed
                    for k in range(7):
                        depth = 3.08 + k * 0.74
                        x, z = w.at(a, 0, depth)[::2]
                        y = W.th(x, z)
                        for t in [-1.4, 1.4]:
                            w.bar(
                                a + t - 0.07, a + t + 0.07, y - 0.12, y + 0.19, depth - 0.37, depth + 0.37, STONE
                            )
                        for t in [-1, 1]:
                            x, z = w.at(a + t * 0.93, 0, depth)[::2]
                            fixtures.solid(x, z, 0.49, y - 0.09, y + 1.05)
                            fixtures.pipe(
                                (x, y - 0.08, z),
                                (x, y + 0.56 + 0.09 * (k % 3), z),
                                0.49,
                                0.4,
                                (67, 87 + k % 4 * 6, 48),
                                n=7,
                            )
            x, z = w.at(u + 3.2, 0, 2.27)[::2]
            if not area.contains(sh.Point(x, z).buffer(0.2)):
                continue
            y = W.th(x, z) + paving.LIFT / 100
            fixtures.solid(x, z, 0.15, y - 0.1, y + 3.38)
            lamps.append((x, z, y + 3.12 - 6.5))
            fixtures.light += 1
            shape = [
                (-0.11, 0.16),
                (0.32, 0.16),
                (0.45, 0.074),
                (2.93, 0.055),
                (3, 0.24),
                (3.25, 0.25),
                (3.32, 0.29),
                (3.41, 0.03),
            ]
            for (lo, r), (hi, t) in zip(shape, shape[1:]):
                fixtures.pipe(
                    (x, y + lo, z),
                    (x, y + hi, z),
                    r,
                    t,
                    WHITE if lo == 3 else IRON,
                    n=10,
                    mat=int(lo != 3),
                    light=fixtures.light if lo == 3 else 0,
                    cap0=False,
                    cap1=hi == 3.41,
                )
    for x, z, r, _ in W.trees:
        if area.bounds[0] - 4 < x < area.bounds[2] + 4 and area.bounds[1] - 4 < z < area.bounds[3] + 4:
            area = area - sh.Point(x, z).buffer(max(0.52, r * 0.61), quad_segs=6)
    area = sh.set_precision(area, 0.01)
    ring = list(area.envelope.exterior.coords)[:-1]
    m = MeshBuilder()
    core = area.buffer(-0.19, join_style=2)
    for part, col in [(core, (179, 172, 156)), (area - core, (122, 119, 111))]:
        for poly in polygons(part, 0.001):
            t = triangles(poly, 1.0).reshape(-1, 2)
            v = np.column_stack([t[:, 0] - fixtures.cx, np.full(len(t), paving.LIFT / 100), t[:, 1] - fixtures.cz])
            m.add_mesh(v, np.arange(len(t)).reshape(-1, 3), col, light=140)
    outline = [[list(r.coords) for r in (p.exterior, *p.interiors)] for p in polygons(area)]
    write_ultra_asset(
        m,
        "osm_square_garden_walk",
        fixtures.cx,
        fixtures.cz,
        ring,
        address="Пешачка патека",
        district=DISTRICT,
        status="Istok paving",
        elevation_mode="conform",
        extra={"pave": outline},
    )
    write_ultra_asset(
        fixtures,
        "osm_garden_court",
        fixtures.cx,
        fixtures.cz,
        ring,
        address="Зеленило и светилки",
        district=DISTRICT,
        status="Istok furniture",
        elevation_mode="absolute",
        lamps=lamps,
        extra={"solids": fixtures.solids},
    )


def generate():
    W = world.World.__new__(world.World)
    for k in ("meta", "terrain", "props", "buildings", "chunks", "surf", "roads"):
        with open("data/cache/world/" + k + ".pkl", "rb") as f:
            vars(W).update(pickle.load(f))
    W._load_terrain()
    data = json.loads(Path("data/osm/buildings.json").read_text(encoding="utf8"))
    sites = [
        (e["id"], dict(ring=[geo.project(p["lat"], p["lon"]) for p in e["geometry"][:-1]]))
        for e in data["elements"]
        if e["id"] in IDS
    ]
    matches = {i: index for i, _, index, _, _, _ in ultrabld._matches(W, sites)}
    assert matches.keys() == set(IDS)
    W._road_surface_cache = {}
    W._rs_last = (None, None)
    rings = [[W.buildings[matches[osm]]["ring"][k] for k in corners] for osm, corners in IDS.items()]
    for i, osm in enumerate(IDS):
        ring = list(W.buildings[matches[osm]]["ring"])
        q = rings[i]
        m = Building(ring)
        base = float(W.th_v(*np.array(ring).T).mean())
        deck = -3.1 - base
        ws = list(walls(m, q))
        for j, w in enumerate(ws):
            if j % 2 == 0 or (i, j) in [(0, 3), (4, 1)]:
                shops(w, W, base, deck, j)
            elif i % 2 == 0:
                adjacent = rings[i + 1 if j == 1 else i - 1]
                exposed = np.linalg.norm(np.subtract(q[2 if j == 1 else 3], adjacent[3 if j == 1 else 2]))
                if j == 1:
                    shops(w, W, base, deck, j, start=w.L - exposed)
                else:
                    shops(w, W, base, deck, j, end=exposed)
            if i % 2 == 0:
                apartments(w, deck, j, osm + j)
        if i % 2:
            terrace(m, q, ws, deck)
        else:
            roof(m, q, ws, deck + 8 * FLOOR)
        write_ultra_asset(
            m,
            f"osm_{osm}_Garden",
            m.cx,
            m.cz,
            ring,
            address="Трета македонска бригада 70",
            district=DISTRICT,
            status="Istok Urban Garden",
            freestanding=False,
            extra={"noStairs": True, "noSkirt": True, "solids": m.solids},
            night_attr="_WINDOW_ID",
        )
    approaches(rings, W)


if __name__ == "__main__":
    generate()
