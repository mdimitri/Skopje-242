"""Čair, Yahya Pasha Mosque. Run from game root with a baked city.
Reference photographs: kulturenvanteri.com/en/yer/yahya-pasa-camii-uskup.
Dron2026 defines the hall, wings and court. Portal ornament is interpretive.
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
from centar_carsija import Frame, arcade, pointed, bars
from centar_facade import Building
from centar_mosques import rect, sides, tent, lid
from centar_ground import polygons, triangles
from square_kit import MeshBuilder, write_ultra_asset

HALL = 44039295
STONE = (207, 191, 157)
MARBLE = (230, 222, 204)
IRON = (48, 56, 60)
LEAD = (105, 109, 113)
CLAY = (142, 79, 63)
BRASS = (186, 145, 65)
WOOD = (84, 49, 32)
DISTRICT = "Чаир"


def column(m, x, z, points, col, n=16):
    for (a, r), (b, s) in zip(points, points[1:]):
        m.pipe((x, a, z), (x, b, z), r, s, col, n=n)


def stonework(w, lo, hi, holes, seed):
    w.wall(lo, hi, holes, (165, 151, 126), depth=0.4)
    rng = np.random.default_rng(seed)
    for k in range(math.ceil((hi - lo) / 0.42)):
        y = lo + k * 0.42
        x = 0
        while x < w.L - 0.02:
            end = min(x + rng.uniform(0.62, 1.15), w.L)
            if not any(
                y + 0.42 > v and y < v + h and end > u - s / 2 and x < u + s / 2 for u, v, s, h, _ in holes
            ):
                w.quad(
                    x,
                    end - 0.014,
                    y,
                    min(hi, y + 0.405),
                    0.032,
                    tuple(int(c * rng.uniform(0.965, 1.035)) for c in STONE),
                )
            x = end


def lintel(w, x, v):
    a = pointed(x, v, 1.98, 0.97, 6)
    b = pointed(x, v, 2.52, 1.27, 6)
    for k in range(len(a) - 1):
        w.prism([a[k], a[k + 1], b[k + 1], b[k]], 0.04, 0.115, CLAY if k % 2 else MARBLE)
    for i in range(-4, 5):
        for j in range(1, 5 - abs(i)):
            u = x + 0.19 * i
            y = v + 0.17 * j
            w.prism([(u - 0.063, y), (u, y + 0.07), (u + 0.063, y), (u, y - 0.07)], 0.04, 0.081, (130, 112, 84))


def gate(w, c, level):
    for k in range(4):
        span = 2.28 - k * 0.23
        depth = 0.12 + k * 0.082
        hi = level + 8.54 - k * 0.28
        for sign in (-1, 1):
            u = c + sign * span
            w.bar(u - 0.116, u + 0.116, level, hi, 0, depth, MARBLE)
        w.bar(c - span - 0.12, c + span + 0.12, hi, hi + 0.19, 0, depth, MARBLE)
    for row in range(7):
        n = 11 - row
        for j in range(n):
            x = c + (j - (n - 1) / 2) * 0.253
            y = level + 4.05 + row * 0.43
            w.prism(
                [(x - 0.123, y), (x, y - 0.21), (x + 0.123, y), (x + 0.123, y + 0.28), (x - 0.123, y + 0.28)],
                0.04,
                0.16 + 0.038 * row,
                MARBLE,
            )
    w.quad(c - 1.28, c + 1.28, level, level + 3.68, -0.395, WOOD)
    for k in range(14):
        x = c - 1.25 + k * 0.179
        w.quad(x, x + 0.16, level + 0.03, level + 3.58, -0.35, (99, 63 + k % 4 * 3, 40))
        for y in (0.22, 1.42, 2.84):
            w.quad(x + 0.063, x + 0.105, level + y, level + y + 0.054, -0.3, BRASS)
    for sign in (-1, 1):
        x = c + sign * 0.16
        w.bar(x - 0.035, x + 0.035, level + 1.05, level + 1.59, -0.34, -0.19, BRASS)


def hall(m, f, level):
    q = rect(f, 6, 30, 8, 31.5)
    for j, w in enumerate(sides(m, q)):
        c = w.L / 2
        rows = [
            (c + u, level + 0.83, 1.43, 2.14, False)
            for u in (-8, -4.55, 4.55, 8)
            if j == 0 or abs(u) > 6 or j == 2
        ]
        upper = [(c + u, level + 7.13, 1.24, 2.65, True) for u in ([-7, 7] if j == 0 else [-6.6, 0, 6.6])]
        holes = rows + upper
        if not j:
            holes.append((c, level, 2.56, 3.68, False))
        stonework(w, -1.15, 13, holes, 20 + j)
        for h in rows:
            x, v, width, height, _ = h
            w.quad(x - width / 2, x + width / 2, v, v + height, -0.396, (42, 49, 59), mat=2, light=m.pane())
            bars(w, h, -0.14)
            w.surround(h, MARBLE, 0.23, 0.095)
            lintel(w, h[0], h[1] + h[3] + 0.31)
        for h in upper:
            w.window(h, 0.4, cols=4, rows=(0.22, 0.44, 0.66), frame=MARBLE)
            w.archivolt(h, CLAY, 0.15, 0.13, key=False)
        if not j:
            gate(w, c, level)
        w.bar(-0.1, w.L + 0.1, 12.51, 12.82, 0, 0.24, MARBLE)
        w.bar(-0.23, w.L + 0.23, 12.82, 13.07, 0, 0.43, LEAD)
    tent(m, q, 13.05, 8.65, LEAD, 0.4)
    column(m, *f(18, 19.75), [(21.56, 0.11), (21.89, 0.23), (22.02, 0.08), (22.23, 0.16), (23.16, 0.025)], BRASS)
    for a, b in [(-1, 6), (30, 37)]:
        wing = rect(f, a, b, 8, 17)
        for j, w in enumerate(sides(m, wing)):
            if (j == 1 and a < 0) or (j == 3 and a > 0):
                continue
            w.wall(-1.15, 5.25, [], STONE)
            w.bar(0, w.L, 5, 5.3, 0, 0.16, LEAD)
        lid(m, wing, 5.27, LEAD, 0.12)
    return [f(s, t) for s, t in [(-1, 8), (37, 8), (37, 17), (30, 17), (30, 31.5), (6, 31.5), (6, 17), (-1, 17)]]


def porch(m, f, level):
    front = f.wall(m, (0, 0), (36, 0), (18, 8))
    posts = np.linspace(0.56, 35.44, 6)
    for u in posts:
        x, z = f(u, 0.46)
        column(
            m,
            x,
            z,
            [
                (level, 0.59),
                (level + 0.27, 0.59),
                (level + 0.58, 0.42),
                (5.4, 0.34),
                (5.6, 0.41),
                (6.06, 0.63),
                (6.2, 0.69),
            ],
            MARBLE,
        )
        m.solid(x, z, 0.44, level - 0.08, 6.2)
        for h in [level + 0.62, 5.34]:
            column(m, x, z, [(h, 0.435), (h + 0.1, 0.435)], (125, 132, 120))
        m.pipe(front.at(u, 6, -0.46), front.at(u, 6, -8), 0.07, 0.07, IRON, n=8)
    m.pipe(front.at(0.56, 5.99, -0.46), front.at(35.44, 5.99, -0.46), 0.08, 0.08, IRON, n=8)
    arcade(front, posts, 0, 6.15, 10.08, STONE, MARBLE, 0.9, 0.51)
    for u in [0, 36]:
        side = f.wall(m, (u, 0), (u, 8), (18, 6))
        arcade(side, [0.56, 8], 0, 6.15, 10.08, STONE, MARBLE, 0.78, 0.51)
    front.bar(0, 36, -0.97, level, -8, 0, (188, 182, 169))
    front.bar(-0.2, 36.2, 10, 10.29, -8.12, 0.31, LEAD)
    for a, b in [(0, 6), (30, 36)]:
        front.quad(a, b, level, 9.97, -7.97, STONE)
    # Continuous segmented lead barrel over the five arches.
    for angle in np.linspace(0, math.pi, 19)[:-1]:
        a, b = [(4.05 - 4.24 * math.cos(t), 10.27 + 2.01 * math.sin(t)) for t in (angle, angle + math.pi / 18)]
        pts = [front.at(s, v, -t) for s, (t, v) in [(0, a), (36, a), (36, b), (0, b)]]
        m.face(pts, LEAD, (0, 1, 0), mat=1)
        for u, sign in [(0, -1), (36, 1)]:
            m.face(
                [front.at(u, 10.25, -4), front.at(u, a[1], -a[0]), front.at(u, b[1], -b[0])], LEAD, (sign, 0, 0)
            )
    for sign in (-1, 1):
        u = 18 + sign * 1.93
        for t in np.arange(0.1, 7.99, 0.18):
            x, z = f(u, t)
            m.solid(x, z, 0.052, level, level + 1.05)
            m.pipe((x, level, z), (x, level + 1.1, z), 0.023, 0.023, IRON, n=6)
        for h in [0.14, 0.76, 1.03]:
            m.pipe(front.at(u, level + h, -0.08), front.at(u, level + h, -7.99), 0.042, 0.042, IRON, n=8)
        x, z = f(u, 0.06)
        column(m, x, z, [(level, 0.143), (level + 0.27, 0.08), (level + 2.5, 0.06), (level + 2.57, 0.14)], IRON)
        column(
            m,
            x,
            z,
            [(level + 2.54, 0.08), (level + 2.61, 0.21), (level + 2.84, 0.22), (level + 2.96, 0.06)],
            MARBLE,
        )
    for k in range(2):
        front.bar(16.13, 19.87, -0.56, level - 0.16 * k, k * 0.72, (k + 1) * 0.72, MARBLE)


def minaret(m, x, z):
    # Reuse the footprint of the baked worship model's auxiliary collider.
    column(
        m,
        x,
        z,
        [
            (-0.84, 1.79),
            (0.47, 1.79),
            (0.79, 1.66),
            (8.2, 1.66),
            (8.3, 1.76),
            (8.51, 1.76),
            (9.82, 1.25),
            (10.12, 1.32),
            (10.32, 1.25),
            (33.7, 1.06),
        ],
        STONE,
        24,
    )
    for k in range(5):
        h = 33.7 + k * 0.36
        r = 1.06 + k * 0.19
        column(m, x, z, [(h, r), (h + 0.29, r + 0.19), (h + 0.36, r + 0.19)], MARBLE, 32)
        for j in range(24):
            a = math.tau * (j + 0.5 * k) / 24
            column(
                m,
                x + (r + 0.07) * math.cos(a),
                z + (r + 0.07) * math.sin(a),
                [(h, 0.025), (h + 0.31, 0.154)],
                STONE,
                6,
            )
    column(m, x, z, [(35.5, 2.1), (35.71, 2.1), (35.75, 0.91), (42.51, 0.91), (42.66, 1.09)], STONE, 24)
    column(m, x, z, [(42.66, 1.1), (49.25, 0.04)], LEAD, 24)
    column(m, x, z, [(49.17, 0.075), (49.45, 0.19), (49.65, 0.046), (50, 0.02)], BRASS)
    for j in range(36):
        a, b = [math.tau * k / 36 for k in (j, j + 1)]

        def pt(t, h):
            return x + 1.97 * math.cos(t), h, z + 1.97 * math.sin(t)

        m.pipe(pt(a, 35.65), pt(a, 36.86), 0.097, 0.097, MARBLE, n=8)
        for h in [35.86, 36.77]:
            m.pipe(pt(a, h), pt(b, h), 0.142, 0.142, MARBLE, n=8)
        m.pipe(pt(a, 35.93), pt(b, 36.76), 0.046, 0.046, MARBLE, n=6)


def fountain(m):
    x, z = m.cx, m.cz
    column(
        m,
        x,
        z,
        [(-0.64, 1.95), (0.54, 1.95), (0.65, 1.86), (0.7, 1.51), (1.8, 1.51), (2.09, 1.72), (2.26, 1.63)],
        MARBLE,
        12,
    )
    column(m, x, z, [(3.76, 5.23), (3.99, 5.23), (5.91, 0.12)], CLAY, 8)
    column(m, x, z, [(5.79, 0.084), (6.03, 0.185), (6.54, 0.02)], BRASS)
    for j in range(8):
        a = math.tau * j / 8

        def p(r, y):
            return x + r * math.cos(a), y, z + r * math.sin(a)

        px, _, pz = p(4.32, 0)
        m.solid(px, pz, 0.19, -0.4, 3.8)
        column(
            m,
            px,
            pz,
            [(-0.43, 0.28), (0.51, 0.28), (0.68, 0.16), (3.35, 0.16), (3.74, 0.35), (3.84, 0.35)],
            MARBLE,
        )
        m.pipe(p(5.2, 4.01), p(0.08, 5.94), 0.055, 0.046, (194, 120, 87), n=8)
        m.pipe(p(1.46, 1.04), p(1.8, 1.04), 0.047, 0.047, BRASS, n=8)
        m.pipe(p(1.8, 1.04), p(1.8, 0.89), 0.047, 0.047, BRASS, n=8)
    return [(x + 1.95 * math.cos(t), z + 1.95 * math.sin(t)) for t in np.arange(12) * math.tau / 12]


def court(W, f, well, out):
    court = sh.Polygon(rect(f, 10, 26, -13, 0.07)) | sh.Point(*well).buffer(6.72)
    for x, z in [(1194, -1164), (1137, -1151)]:
        court |= sh.LineString([f(18, -7), (x, z)]).buffer(1.17)
    for x, z, r, _ in W.trees:
        if abs(x - 1160) < 48 and abs(z + 1155) < 35:
            court -= sh.Point(x, z).buffer(max(0.61, r * 0.74))
    x0, z0, x1, z1 = court.bounds
    tiles = [
        (a / 2, b / 2)
        for a in range(math.floor(x0 * 2), math.ceil(x1 * 2))
        for b in range(math.floor(z0 * 2), math.ceil(z1 * 2))
        if W._road_surface_height(a / 2 + 0.25, b / 2 + 0.25)
    ]
    if tiles:
        x, z = np.asarray(tiles).T
        court -= sh.union_all(sh.box(x, z, x + 0.5, z + 0.5))
    area = sh.set_precision(court, 0.01)
    ring = list(area.envelope.exterior.coords)[:-1]
    core = area.buffer(-0.21, join_style=2)
    m = MeshBuilder()
    for part, col in [(core, (186, 180, 167)), (area - core, (126, 122, 113))]:
        for poly in polygons(part, 0.001):
            t = triangles(poly, 1.0).reshape(-1, 2)
            v = np.column_stack([t[:, 0] - 1162, np.full(len(t), paving.LIFT / 100), t[:, 1] + 1153])
            # Snapped outlines can leave near-collinear slivers at the court border.
            tri = v.reshape(-1, 3, 3)
            valid = np.linalg.norm(np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]), axis=1) > 0.0001
            if valid.any():
                m.add_mesh(
                    tri[valid].reshape(-1, 3), np.arange(int(valid.sum()) * 3).reshape(-1, 3), col, light=148
                )
    outline = [[list(r.coords) for r in (p.exterior, *p.interiors)] for p in polygons(area)]
    write_ultra_asset(
        m,
        "osm_square_cair_court",
        1162,
        -1153,
        ring,
        address="Двор",
        district=DISTRICT,
        status="Čair paving",
        elevation_mode="conform",
        extra={"pave": outline},
        out_root=out,
    )


def generate(out=Path("assets/buildings")):
    W = world.World.__new__(world.World)
    for k in ("meta", "terrain", "props", "buildings", "surf", "roads", "chunks"):
        with open("data/cache/world/" + k + ".pkl", "rb") as fp:
            vars(W).update(pickle.load(fp))
    W._load_terrain()
    W._road_surface_cache = {}
    W._rs_last = (None, None)
    pavilion = 175901833
    data = json.loads(Path("data/osm/buildings.json").read_text(encoding="utf8"))
    sites = [
        (e["id"], dict(ring=[geo.project(p["lat"], p["lon"]) for p in e["geometry"][:-1]]))
        for e in data["elements"]
        if e["id"] in (HALL, pavilion)
    ]
    matches = {i: index for i, _, index, _, _, _ in ultrabld._matches(W, sites)}
    assert len(matches) == 2, matches
    q = list(W.buildings[matches[HALL]]["ring"])
    f = Frame(q[6], q[7], q[8])
    m = Building(q)
    base = float(W.th_v(*np.array(q).T).mean())
    level = W.th(*f(18, -1.45)) - base + 0.36
    walls = hall(m, f, level)
    porch(m, f, level)
    spike = min(
        (b for b in W.buildings if abs(b["area"] - 13) < 0.5), key=lambda b: math.dist(b["ring"][0], f(-4, 2))
    )
    x, z = np.mean(spike["ring"], 0)
    assert math.dist((x, z), f(-4, 2)) < 2
    minaret(m, x, z)

    def write(mesh, key, ring, collision):
        write_ultra_asset(
            mesh,
            key,
            mesh.cx,
            mesh.cz,
            ring,
            address="Јахја-пашина џамија",
            district=DISTRICT,
            status="Čair",
            freestanding=False,
            extra={"noStairs": True, "noSkirt": True, "walls": collision, "solids": mesh.solids},
            night_attr="_WINDOW_ID",
            out_root=out,
        )

    write(m, "osm_44039295_Cair", q, walls)
    outline = list(W.buildings[matches[pavilion]]["ring"])
    well = Building(outline)
    write(well, "osm_175901833_Cair", outline, fountain(well))
    court(W, f, (well.cx, well.cz), out)
    return W, f, base + level


if __name__ == "__main__":
    generate()
