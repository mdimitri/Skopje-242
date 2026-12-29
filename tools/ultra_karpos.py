"""Karpoš retail pilot. Run from game root with the terrain and road cache.
Municipal Dron2026 defines the roof and forecourt, Torax the cladding and
west gallery, Polet LED the later corner screen. No business marks.
"""

import json, pickle, sys
from pathlib import Path
import numpy as np
import shapely as sh

sys.path[:0] = ["src", "tools"]
import geo, world, ultrabld, paving
import karpos_inside
from centar_facade import Building
from centar_ministries import walls
from centar_river import Part
from centar_ground import polygons, triangles
from square_kit import MeshBuilder, write_ultra_asset

OSM = 189429723
DISTRICT = "Карпош"
IVORY = (207, 205, 193)
GRAPHITE = (43, 48, 54)
JADE = (107, 126, 113)
RED = (164, 28, 44)
STEEL = (138, 146, 153)
GLASS = (44, 70, 83)
TOP = 20.6


def curtain(w, start, end, lo, hi, d=0):
    """Floor-height panes with inset transoms and aluminum mullions."""
    n = max(1, round((end - start) / 2.12))
    size = (end - start) / n
    for i in range(n):
        a, b = start + i * size, start + (i + 1) * size
        w.quad(a, b, lo, hi, d, GLASS, mat=2, light=w.m.pane())
        w.bar(a, a + 0.082, lo, hi, d - 0.02, d + 0.088, GRAPHITE, ends=False)
    for y in np.arange(hi - 1.6, lo, -1.6):
        w.quad(start, end, y, y + 0.07, d + 0.112, GRAPHITE)


def panel(w, a, b, lo, hi, col, d=0.13):
    w.bar(a, b, lo, hi, d - 0.22, d, col)
    for x in np.arange(a + 2.35, b - 0.05, 2.35):
        w.quad(x, x + 0.029, lo, hi, d + 0.039, tuple(v * 0.68 for v in col))
    for y in np.arange(hi - 1.3, lo, -1.3):
        w.quad(a, b, y, y + 0.027, d + 0.036, tuple(v * 0.71 for v in col))


def gate_glazing(w, hi):
    u=w.L/2
    curtain(w, 0, u-2.35, -2, hi)
    curtain(w, u+2.35, w.L, -2, hi)
    curtain(w, u-2.35, u+2.35, 3.8, hi)


def entry(w, u, floor):
    for sign in (-1, 1):
        a = u + sign * 2.35
        w.bar(a - 0.095, a + 0.095, floor, floor + 3.16, 0, 0.24, STEEL)
    w.bar(u - 2.46, u + 2.46, floor + 3.15, 3.8, -0.01, 0.22, STEEL)
    for i in range(7):
        x = u - 4.8 + i * 1.6
        w.bar(x - 0.058, x + 0.058, 4.16, 4.32, 0.08, 3.8, GRAPHITE)
        w.m.pipe(w.at(x, 4.33, 3.62), w.at(x, 5.75, 0.15), 0.041, 0.041, STEEL, n=6, mat=1)
    w.bar(u - 4.93, u + 4.93, 4.32, 4.41, 0, 3.85, (77, 102, 115), mat=2)
    w.bar(u - 4.94, u + 4.94, 4.09, 4.32, 3.71, 3.9, GRAPHITE)
    w.bar(u - 4.79, u + 4.79, 4.04, 4.10, 3.75, 3.84, IVORY, light=w.m.pane())


def street(w):
    # A canted band of fritted glass wraps the boulevard elevation.
    l = w.L
    curtain(w, 0, l, -2, 5.1)
    panel(w, 0, l, 5.1, TOP, JADE)
    for i in np.arange(2, l, 7.3):
        w.bar(i - 0.23, i + 0.23, -2, 5.3, -0.08, 0.38, GRAPHITE)
    panel(w, 0, l, TOP - 1.67, TOP, IVORY, 1.3)
    for top, bottom, d, e, col in [
        (5.9, 4.9, 1.2, 0.15, GRAPHITE),
        (8, 5.9, 1.88, 1.2, JADE),
        (16.7, 8, 0.78, 1.88, (120, 146, 146)),
        (18.9, 16.7, 0.58, 0.78, JADE),
    ]:

        def point(u, f):
            return w.at(u, top + f * (bottom - top), d + f * (e - d))

        norm = [w.n[0], 0, w.n[1]]
        count = 7 if top == 16.7 else 2
        for r in range(count):
            for i in range(39):
                a = 0.7 + (l - 1.4) * i / 39
                b = a + (l - 1.4) / 39 - 0.038
                f, g = r / count, (r + 0.96) / count
                w.m.face(
                    [point(a, f), point(b, f), point(b, g), point(a, g)],
                    tuple(v * (0.93 + 0.024 * ((i + r) % 4)) for v in col),
                    norm,
                    mat=2 if count == 7 else 1,
                )
    for x in np.arange(3, l - 1, 4.8):
        w.bar(x - 1.5, x + 1.5, 4.83, 4.91, 0.56, 1, IVORY, light=w.m.pane())


def corner(w):
    l = w.L
    panel(w, 0, l, 4.68, TOP, IVORY)
    # Vertical burgundy slots in the stone surround.
    for i in range(5):
        a = 3.0 + i * 2.87
        w.bar(a, a + 1.78, 5.5, 18.3, 0.15, 0.235, (87, 19, 30))
        w.quad(a + 0.12, a + 1.68, 5.68, 18.19, 0.28, RED)
    panel(w, l - 7.5, l, 5, 18.43, RED, 0.48)
    curtain(w, 0, l, -2, 4.68)
    for i in [1.5, 7.3, 14, 20, 24.6]:
        w.bar(i - 0.21, i + 0.21, -2, 4.78, -0.03, 0.22, STEEL)
    # Freestanding cafe roof, frame and mesh windbreak.
    for u in np.linspace(3, 18.7, 5):
        w.m.pipe(w.at(u, 4.22, 0.05), w.at(u, 3.01, 5.4), 0.088, 0.088, GRAPHITE, n=8)
        w.bar(u - 0.065, u + 0.065, -2, 3.03, 5.21, 5.36, GRAPHITE)
        x, _, z = w.at(u, 0, 5.28)
        w.m.solid(x, z, 0.09, -2, 3.05)
    for k in range(4):
        a = 3 + 3.925 * k
        for j in range(2):
            h = 4.26 - 0.6 * j
            dep = 0.12 + j * 2.65
            w.m.face(
                [
                    w.at(t, v, b)
                    for t, v, b in [
                        (a, h, dep),
                        (a + 3.91, h, dep),
                        (a + 3.91, h - 0.59, dep + 2.64),
                        (a, h - 0.59, dep + 2.64),
                    ]
                ],
                (67, 71, 81),
                (0, 1, 0),
            )
    w.bar(2.89, 18.84, 2.83, 3.09, 5.15, 5.51, GRAPHITE)


def display(w):
    gate_glazing(w, 5.1)
    panel(w, 0, w.L, 5.1, TOP, RED)
    w.bar(0, w.L, 19, TOP, 0, 1.27, IVORY)
    w.bar(0.41, w.L - 0.41, 6.1, 15.9, 0.13, 0.69, GRAPHITE)
    # Unbranded abstract colour bands in the outdoor display.
    light = w.m.pane()
    palette = [(42, 72, 112), (63, 136, 157), (203, 142, 87), (172, 64, 78), (105, 61, 95)]
    for i in range(24):
        a = 0.72 + i * (w.L - 1.44) / 24
        b = a + (w.L - 1.44) / 24
        h = 10.1 + 2.33 * np.sin(i * 0.27)
        for lo, hi, c in [(6.33, h, 0), (h, h + 1.2, 2), (h + 1.2, 15.61, 3)]:
            w.quad(a, b, lo, hi, 0.761, palette[c + i // 12], light=light)


def balcony(w, side):
    l = w.L
    curtain(w, 0, l, -2, TOP)
    for a, b in [(4.68, 6.2), (11.47, 12.76), (18.2, TOP)]:
        w.bar(0, l, a, b, -0.06, 0.79, JADE)
    for h in (6.2, 12.76):
        w.quad(0, l, h, h + 1.09, 0.73, (103, 129, 130), mat=2)
        w.bar(0, l, h + 1.09, h + 1.15, 0.62, 0.8, STEEL)
    if side in (28, 30, 32):
        w.bar(0.06, 0.45, 4.72, 18.29, 0, 0.65, IVORY)


def roof(m, q, ws):
    for tri in sh.get_parts(sh.constrained_delaunay_triangles(sh.Polygon(q))):
        m.face([(x, TOP - 0.64, z) for x, z in list(tri.exterior.coords)[:3]], (145, 139, 125), (0, 1, 0))
    # Positions from municipal orthophoto. The two skylight rows taper
    # towards the middle of the central atrium.
    for side in (-1, 1):
        for i in range(16):
            x = -3052 + 7.58 * i
            z = (-816 + 0.043 * (x + 3052)) if side == -1 else (-774 + 0.19 * (x + 3052))
            length = 5.1 + ((i - 7.5) / 7.5) ** 2 * 7.5
            points = np.array(
                [
                    [x - 3.15, z],
                    [x + 3.15, z + 0.45],
                    [x + 3.15, z + 0.45 - side * length],
                    [x - 3.15, z - side * length],
                ]
            )
            for w in walls(m, points.tolist()):
                w.bar(0, w.L, TOP - 0.69, TOP + 0.32, -0.15, 0.07, IVORY)
            m.face([(a, TOP + 0.22, b) for a, b in points], (53, 78, 94), (0, 1, 0), mat=2)
    for x, z, n in [
        (-3047, -838, 9),
        (-3010, -791, 5),
        (-3042, -747, 3),
        (-2988, -740, 3),
        (-2947, -791, 3),
        (-2952, -894, 5),
    ]:
        for i in range(n):
            a = x + i * 4.32
            w = next(walls(m, [(a, z), (a + 3.9, z + 0.66), (a + 2.9, z + 5), (a - 1, z + 4.34)]))
            w.bar(0, 3.87, TOP - 0.68, TOP + 1.29, -4.24, 0, STEEL)
            m.face(
                [
                    w.at(t, v, -4.24)
                    for t, v in [(0, TOP - 0.68), (3.87, TOP - 0.68), (3.87, TOP + 1.29), (0, TOP + 1.29)]
                ],
                STEEL,
                (-w.n[0], 0, -w.n[1]),
            )
            for s in np.arange(TOP - 0.48, TOP + 1.2, 0.26):
                w.quad(0.15, 3.73, s, s + 0.12, 0.06, GRAPHITE)
            for u in (1.04, 2.88):
                m.pipe(w.at(u, TOP + 1.29, -2), w.at(u, TOP + 1.49, -2), 0.82, 0.82, GRAPHITE, n=12)
    w = ws[12]
    for u in (7, 31):
        w.bar(u, u + 21, TOP - 0.7, TOP + 2.35, -42, -4, (184, 184, 179))
        m.face(
            [
                w.at(t, v, -42)
                for t, v in [(u, TOP - 0.7), (u + 21, TOP - 0.7), (u + 21, TOP + 2.35), (u, TOP + 2.35)]
            ],
            (184, 184, 179),
            (-w.n[0], 0, -w.n[1]),
        )
        for t in np.arange(u + 0.5, u + 21, 1.26):
            w.bar(t, t + 0.066, TOP + 2.35, TOP + 2.47, -42, -4, STEEL)


def mall(q, W):
    m = Building(q)
    ws = list(walls(m, q))
    base = float(W.th_v(*np.array(q).T).mean())
    for i, w in enumerate(ws):
        l = w.L
        if i == 24:
            street(w)
        elif i == 21:
            corner(w)
        elif i == 22:
            display(w)
        elif i in range(28, 34):
            balcony(w, i)
        elif i in [17, 25, 37]:
            curtain(w, 0, l, -2, 4.9)
            panel(w, 0, l, 4.9, TOP, JADE if i == 17 else IVORY)
            for h in (6.43, 13.07):
                w.bar(1, l - 1, h, h + 4.83, 0.14, 0.41, (58, 85, 72))
                curtain(w, 1.3, l - 1.3, h + 0.25, h + 4.5, 0.48)
                for k in np.arange(1.3, l - 1, 4.3):
                    w.bar(k, k + 0.24, h, h + 4.83, 0.46, 1.15, STEEL)
        elif i==27:
            gate_glazing(w,19.1)
            w.bar(0,l,19.1,TOP,-.15,.26,IVORY)
        elif i in (18, 19, 20, 23, 26, 33, 34, 35, 36):
            curtain(w, 0, l, -2, 19.1)
            w.bar(0, l, 19.1, TOP, -0.15, 0.26, IVORY)
        elif i in [2, 4, 6, 9, 10, 12]:
            panel(w, 0, l, -2, TOP, (156, 160, 156))
            for h in (5.8, 11.31, 16.9):
                w.quad(0.7, l - 0.7, h, h + 1.48, 0.21, GRAPHITE)
                for k in np.arange(0.8, l - 0.7, 1.4):
                    w.quad(k, k + 0.076, h, h + 1.48, 0.26, STEEL)
            for k in np.arange(4, l - 3, 11):
                w.bar(k - 2.01, k + 2.01, -2, 4, 0.13, 0.28, GRAPHITE)
                for h in np.arange(-1.5, 3.94, 0.28):
                    w.quad(k - 1.88, k + 1.88, h, h + 0.21, 0.34, STEEL)
        else:
            panel(w, 0, l, -2, TOP, JADE if i in (0, 1) else IVORY)
        w.bar(0, l, TOP, TOP + 0.16, -0.37, 0.31, STEEL)
        n = [-w.n[0], 0, -w.n[1]]
        w.m.face([w.at(u, h, -0.16) for u, h in [(0, TOP - 0.67), (l, TOP - 0.67), (l, TOP), (0, TOP)]], STEEL, n)
        if i in (22, 27):
            x, z = w.at(l / 2, 0)[::2]
            entry(w, l / 2, W.th(x, z) + 0.04 - base)
            print("Approach", i, np.round(w.at(l / 2, W.th(x, z) + 1.7, 10), 2), "target", x, z)
    roof(m, q, ws)
    write_ultra_asset(
        m,
        f"osm_{OSM}_Karpos",
        m.cx,
        m.cz,
        q,
        address="Партизански одреди",
        district=DISTRICT,
        status="Karpos retail",
        freestanding=False,
        extra={"noStairs": True, "noSkirt": True, "solids": m.solids, "gates":karpos_inside.doors(ws)},
        night_attr="_WINDOW_ID",
    )

    karpos_inside.build(W,ws)

def forecourt(q, W):
    fixtures = Part(-3010, -760)
    ws = list(walls(fixtures, q))
    site = sh.Polygon(q)
    area = site.buffer(11.6, join_style=2).intersection(sh.box(-3086, -823, -2907, -698)) - site
    w = ws[21]
    patch = sh.Polygon([w.at(u, 0, d)[::2] for u, d in [(-3, 0), (w.L + 3, 0), (w.L + 3, 18), (-3, 18)]])
    area = (area | patch) - site
    x0, z0, x1, z1 = area.bounds
    # Keep road cells entirely in the road renderer.
    cells = [
        (x / 2, z / 2)
        for x in range(int(x0 * 2) - 1, int(x1 * 2) + 1)
        for z in range(int(z0 * 2) - 1, int(z1 * 2) + 1)
        if W._road_surface_height(x / 2 + 0.25, z / 2 + 0.25)
    ]
    if cells:
        xx, zz = np.array(cells).T
        area -= sh.union_all(sh.box(xx, zz, xx + 0.5, zz + 0.5))
    for b in W.buildings:
        x, z = b["ring"][0]
        if x0 - 120 < x < x1 + 120 and z0 - 120 < z < z1 + 120:
            area -= sh.Polygon(b["ring"]).buffer(0)
    for x, z, r, _ in W.trees:
        if x0 - 4 < x < x1 + 4 and z0 - 4 < z < z1 + 4:
            area -= sh.Point(x, z).buffer(max(0.5, r * 0.57), quad_segs=6)
    # The tapering corner directory doubles as a landmark. Abstract
    # inset strips replace the retail logos.
    u = w.L * 0.55
    dep = 13.45
    x, z = w.at(u, 0, dep)[::2]
    h = W.th(x, z) + 0.04
    if area.contains(sh.Point(x, z).buffer(1.3)):
        for t in np.arange(-0.92, 1.01, 0.26):
            px, pz = w.at(u + t, 0, dep)[::2]
            fixtures.solid(px, pz, 0.5, h - 0.2, h + 12)
        w.prism(
            [(u - 1, h - 0.22), (u + 1, h - 0.22), (u + 2.42, h + 15), (u - 2.42, h + 12.6)],
            dep - 0.47,
            dep + 0.47,
            GRAPHITE,
        )
        fixtures.face(
            [
                w.at(t, v, dep - 0.47)
                for t, v in [(u - 1, h - 0.22), (u + 1, h - 0.22), (u + 2.42, h + 15), (u - 2.42, h + 12.6)]
            ],
            GRAPHITE,
            (-w.n[0], 0, -w.n[1]),
        )
        for k in range(7):
            a = 1 + k * 0.115
            y = h + 4.41 + k * 1.03
            w.quad(u - a, u + a, y, y + 0.53, dep + 0.55, [STEEL, JADE, RED][k % 3])
        fixtures.light += 1
        w.quad(u - 1.6, u + 1.6, h + 12, h + 12.25, dep + 0.57, IVORY, light=fixtures.light)
    lamps = []
    for j, u, dep in [(24, 18, 8.6), (24, 49, 8.6), (24, 77, 8.6), (21, 3, 14), (27, 1.5, 6)]:
        w = ws[j]
        x, z = w.at(u, 0, dep)[::2]
        if not area.contains(sh.Point(x, z).buffer(0.4)):
            continue
        h = W.th(x, z) + 0.04
        fixtures.solid(x, z, 0.13, h - 0.1, h + 4.49)
        fixtures.pipe((x, h - 0.15, z), (x, h + 4.3, z), 0.14, 0.073, GRAPHITE, n=8)
        fixtures.light += 1
        fixtures.pipe((x, h + 4.3, z), (x, h + 4.65, z), 0.21, 0.34, IVORY, n=10, light=fixtures.light)
        fixtures.pipe((x, h + 4.65, z), (x, h + 4.79, z), 0.39, 0.14, GRAPHITE, n=10)
        lamps.append((x, z, h + 4.47 - 6.5))
    area = sh.set_precision(area, 0.01)
    ring = list(area.envelope.exterior.coords)[:-1]
    core = area.buffer(-0.21, join_style=2)
    m = MeshBuilder()
    for part, col in [(core, (172, 168, 158)), (area - core, (119, 123, 124))]:
        for poly in polygons(part, 0.001):
            t = triangles(poly, 1.25).reshape(-1, 2)
            v = np.column_stack([t[:, 0] - fixtures.cx, np.full(len(t), paving.LIFT / 100), t[:, 1] - fixtures.cz])
            m.add_mesh(v, np.arange(len(t)).reshape(-1, 3), col, light=100)
    outline = [[list(r.coords) for r in (p.exterior, *p.interiors)] for p in polygons(area)]
    write_ultra_asset(
        m,
        "osm_square_karpos_plaza",
        fixtures.cx,
        fixtures.cz,
        ring,
        address="Пешачка патека",
        district=DISTRICT,
        status="Karpos paving",
        elevation_mode="conform",
        extra={"pave": outline},
    )
    write_ultra_asset(
        fixtures,
        "osm_karpos_plaza_lights",
        fixtures.cx,
        fixtures.cz,
        ring,
        address="Светилки",
        district=DISTRICT,
        status="Karpos plaza",
        elevation_mode="absolute",
        lamps=lamps,
        extra={"solids": fixtures.solids},
    )


def generate():
    W = world.World.__new__(world.World)
    for k in ("meta", "terrain", "props", "buildings", "surf", "roads", "chunks"):
        with open("data/cache/world/" + k + ".pkl", "rb") as f:
            vars(W).update(pickle.load(f))
    W._load_terrain()
    W._road_surface_cache = {}
    W._rs_last = (None, None)
    data = json.loads(Path("data/osm/buildings.json").read_text(encoding="utf8"))
    item = next(e for e in data["elements"] if e["id"] == OSM)
    ring = [geo.project(p["lat"], p["lon"]) for p in item["geometry"][:-1]]
    ((_, _, index, dx, dz, _),) = ultrabld._matches(W, [(OSM, dict(ring=ring))])
    q = list(W.buildings[index]["ring"])
    assert len(q) == 39 and np.linalg.norm(np.subtract(q[0], [-3082.1, -814.9])) < 0.3
    mall(q, W)
    forecourt(q, W)


if __name__ == "__main__":
    generate()
