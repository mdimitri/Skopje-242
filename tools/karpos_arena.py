"""Boris Trajkovski sports complex. 2026 municipal aerial, Wikimedia
TrajkovskiSportsArenaSkopjeMacedonia.JPG and Trajkovskiarena-side.JPG,
official Karpoš pool image sl992.jpg. Public exterior, no ticketed rooms.
Run from repo root with optional output directory for staging.
"""

import pickle
import sys
import math
from pathlib import Path
import numpy as np
import shapely as sh

sys.path[:0] = ["src", "tools"]
import world, paving
from centar_facade import Building, Wall
from centar_river import Part
from centar_ground import polygons, triangles
from square_kit import MeshBuilder, write_ultra_asset


from centar_ministries import walls
from ultra_karpos import panel


def site():
    w = world.World.__new__(world.World)
    for k in ("meta", "buildings", "surf", "terrain", "props"):
        with open("data/cache/world/" + k + ".pkl", "rb") as f:
            vars(w).update(pickle.load(f))
    w._load_terrain()
    w._road_surface_cache = {}
    w._rs_last = (None, None)
    return w


METAL = (169, 174, 177)
SEAM = (112, 116, 117)
IVORY = (222, 220, 210)
BLACK = (39, 44, 48)
GLASS = (61, 87, 97)
GOLD = (228, 174, 43)
SLAB = (183, 174, 158)
LABEL = dict(address="8 Септември", district="Карпош", status="Boris Trajkovski sports centre")


def glazing(w, a, b, base, top, d=0, spacing=1.65):
    cuts = np.linspace(a, b, math.ceil((b - a) / spacing) + 1)
    for i, (l, r) in enumerate(zip(cuts, cuts[1:])):
        y = top((l + r) * 0.5) if callable(top) else top
        w.quad(l, r, base, y, d, GLASS if i % 3 else (72, 94, 106), mat=2, light=w.m.pane())
        w.bar(l, l + 0.068, base, y, d - 0.005, d + 0.13, IVORY, ends=False)
        for h in np.arange(base + 1.53, y - 0.08, 1.53):
            w.quad(l, r, h, h + 0.078, d + 0.172, METAL)


def door(w, a, b, y, d=0.23):
    w.bar(a - 0.17, b + 0.17, y - 0.1, y + 3.09, d - 0.21, d, BLACK)
    grid = np.linspace(a, b, max(3, round((b - a) / 1.1)) + 1)
    for i, (l, r) in enumerate(zip(grid, grid[1:])):
        w.quad(l + 0.04, r - 0.04, y + 0.1, y + 2.99, d + 0.03, GLASS, mat=2, light=w.m.pane())
        w.bar(l, l + 0.06, y, y + 3.05, d, d + 0.13, IVORY)
        x = l + 0.19 if i % 2 else r - 0.19
        w.bar(x - 0.025, x + 0.025, y + 0.9, y + 1.72, d + 0.085, d + 0.19, IVORY)
    w.bar(a - 0.27, b + 0.27, y + 3.04, y + 3.46, d - 0.15, d + 0.7, METAL)
    w.bar(a + 0.14, b - 0.14, y + 2.98, y + 3.04, d + 0.29, d + 0.49, (254, 227, 181), light=w.m.pane())


def stair(w, a, b, landing, n, top, run=0.56, rail=False):
    # Deep treads keep each rise present in the half-metre collision bake.
    w.bar(a, b, -2, top, -0.12, landing, SLAB)
    for i in range(n):
        d = landing + i * run
        y = top - 0.158 * (i + 1)
        w.bar(a, b, -2, y, d + 0.001, d + run, SLAB)
        w.quad(a, b, y - 0.055, y - 0.012, d + run + 0.012, SEAM)
    for x in (a, b):
        if not rail:
            continue
        pos = np.linspace(0, n * run, math.ceil(n * run / 1.53) + 1)
        for u in pos:
            y = top - 0.158 * u / run
            w.m.pipe(w.at(x, y - 0.2, landing + u), w.at(x, y + 1.02, landing + u), 0.045, 0.045, SEAM, n=7)
        for y in (0.63, 1.02):
            w.m.pipe(
                w.at(x, top + y, landing), w.at(x, top - 0.158 * n + y, landing + n * run), 0.045, 0.045, SEAM, n=7
            )
        for u in np.arange(0, n * run, 0.32):
            y = top - 0.158 * u / run
            w.m.solid(*w.at(x, y, landing + u)[::2], 0.062, y - 0.18, y + 1.08)


def arena(out, w, q):
    m = Building(q)
    ws = list(walls(m, q))
    base = float(w.th_v(*np.array(q).T).mean())
    # Arched longitudinal roof. At every z intersect the mapped east and west
    # wings so even the setback at the north end follows the parcel.
    origin = np.mean(q[:2], 0)
    east = ws[0].t
    south = -ws[0].n
    local = (q - origin) @ np.array([east, south]).T
    footprint = sh.Polygon(local)
    length = local[:, 1].max() + 0.41

    def height(z):
        return 24.7 - 8.8 * ((z - 52) / 75) ** 2

    def vertex(x, y, z):
        a, b = origin + east * x + south * z
        return a, y, b

    def vertexHeight(p):
        return height(np.dot(np.array(p) - origin, south))

    # Close all walls with a lower lining and use the exact same roof curve.
    for i, wall in enumerate(ws):
        l = wall.L
        pieces = np.linspace(0, l, math.ceil(l / 2.5) + 1)
        for a, b in zip(pieces, pieces[1:]):
            y = vertexHeight(wall.at(a, 0)[::2])
            h = vertexHeight(wall.at(b, 0)[::2])
            m.face(
                [wall.at(u, v) for u, v in [(a, -1.7), (b, -1.7), (b, h), (a, y)]],
                METAL,
                (wall.n[0], 0, wall.n[1]),
            )
        if i in (5, 11):
            centre = l * 0.5
            top = lambda x: vertexHeight(wall.at(x, 0)[::2]) - 1.0
            glazing(wall, 4.4, l - 4.4, 0.85, top, 0.09, 2.0)
            for lo, hi in [(4.35, 6.1), (14.6, 17.42)]:
                wall.bar(4, l - 4, lo, hi, 0.18, 0.47, METAL)
                for x in np.arange(4.5, l - 4.3, 4.2):
                    wall.quad(x, x + 0.05, lo, hi, 0.49, SEAM)
            for x, s in [(0, 1), (l, -1)]:
                m.face(
                    [wall.at(x + s * u, h, 0.55) for u, h in [(0, -0.8), (3, -0.8), (10.5, top(x)), (0, top(x))]],
                    IVORY,
                    (wall.n[0], 0, wall.n[1]),
                )
            u = l - 4.9 if i == 5 else 4.9
            m.pipe(wall.at(u, 11, 0.54), wall.at(u, 11, 0.89), 1.85, 1.85, GOLD, n=36)
            wall.bar(centre - 11, centre + 11, 1.8, 4.45, 0, 0.25, IVORY)
            y = w.th(*wall.at(centre, 0, 6)[::2]) - base + 1.36
            door(wall, centre - 8.6, centre + 8.6, y, 0.47)
            stair(wall, centre - 9, centre + 9, 2.52, 8, y, rail=True)
        elif i in (6, 10):
            glazing(wall, 0, l, 1.5, 9.3, 0.04)
            panel(wall, 0, l, 9.3, 14.61, IVORY, 0.23)
            for x in np.arange(0.15, l, 0.33):
                wall.quad(x, x + 0.07, 14.61, 16.58, 0.13, SEAM)
            wall.bar(0, l, 0.96, 1.47, 0.05, 0.35, SLAB)
        elif i == 8:
            glazing(wall, 0, l, 1.45, 19.12, 0.05)
            y = w.th(*wall.at(l / 2, 0, 7.8)[::2]) - base + 1.36
            door(wall, 0.5, l - 0.5, y, 0.31)
            stair(wall, 0, l, 3.04, 8, y, rail=True)
        elif l > 15:
            for y in (2, 6, 10, 14):
                wall.bar(0.1, l - 0.1, y, y + 1.75, 0, 0.17, IVORY)
                glazing(wall, 0.32, l - 0.32, y + 0.18, y + 1.53, 0.22, 2.38)
            if i == 0:
                door(wall, l / 2 - 4, l / 2 + 4, w.th(*wall.at(l / 2, 0)[::2]) - base)
    # Continuous eaves and raised central barrel, separated by a clerestory.
    zs = sorted(set(np.linspace(0, length, 50).tolist() + local[:, 1].tolist()))

    def bounds(z):
        z = min(z, min(local[6, 1], local[11, 1]) - 0.01)
        edge = footprint.intersection(sh.LineString([(-75, z), (75, z)]))
        return edge.bounds[0] - 1.35, edge.bounds[2] + 1.35

    for a, b in zip(zs, zs[1:]):
        if b - a < 0.025:
            continue
        xa, xb = bounds(a + 0.0001), bounds(b - 0.0001)
        # Roof returns at a recessed end continue the central span past the door.
        for X, Y, lo, hi in [(xa[0], xb[0], -14, -14), (-14, -14, 14, 14), (14, 14, xa[1], xb[1])]:
            lift = 2.3 if X == -14 else 0
            corners = [(X, a), (lo, a), (hi, b), (Y, b)]
            m.face([vertex(x, height(z) + lift, z) for x, z in corners], METAL, (0, 1, 0))
            m.face([vertex(x, height(z) + lift - 0.42, z) for x, z in corners], GOLD, (0, -1, 0))
            if lift:
                for side in (-14, 14):
                    m.face(
                        [vertex(side, height(z) + v, z) for z, v in [(a, 0), (b, 0), (b, lift), (a, lift)]],
                        SEAM,
                        (side, 0, 0),
                    )
        for sign, x, u in [(-1, xa[0], xb[0]), (1, xa[1], xb[1])]:
            m.face(
                [vertex(t, height(z) + v, z) for t, z, v in [(x, a, 0), (u, b, 0), (u, b, -0.42), (x, a, -0.42)]],
                IVORY,
                (sign, 0, 0),
            )
        for x in (-14, 14):
            m.pipe(vertex(x, height(a) + 2.36, a), vertex(x, height(b) + 2.36, b), 0.12, 0.12, IVORY, n=6)
    for z, sign in [(0.001, -1), (length - 0.001, 1)]:
        m.face(
            [vertex(x, height(z) + y, z) for x, y in [(-14, -0.34), (14, -0.34), (14, 2.3), (-14, 2.3)]],
            METAL,
            (0, 0, sign),
        )
    write_ultra_asset(
        m,
        "osm_739838113_BorisArena",
        m.cx,
        m.cz,
        q,
        out_root=out,
        freestanding=False,
        night_attr="_WINDOW_ID",
        extra=dict(noStairs=True, noSkirt=True, solids=m.solids),
        **LABEL,
    )


def pool(out, w, q):
    # The northward projecting strip in OSM is the open entrance stair.
    shell = q[:1] + q[3:]
    m = Building(q)
    ws = list(walls(m, q))
    base = float(w.th_v(*np.array(q).T).mean())
    front = Wall(m, q[19], q[4], ws[1].at(4, 0, 9)[::2])
    for j, wall in enumerate(ws):
        if j in (0, 1, 2, 3, 19):
            continue
        l = wall.L
        wall.quad(0, l, -1.7, 11.63, 0, BLACK)
        if j == 11:
            glazing(wall, 0, l, 0.34, 9.7, 0.06, 2.4)
            wall.bar(0, l, 9.76, 11.7, -0.05, 0.26, IVORY)
        elif l > 5:
            panel(wall, 0, l, 0.1, 11.67, SEAM)
            glazing(wall, 0.31, l - 0.31, 2, 5, 0.31)
            wall.bar(0, l, 10, 11.72, 0.03, 0.56, IVORY)
        else:
            wall.bar(0, l, -1.0, 11.72, -0.06, 0.14, IVORY)
    front.quad(0, front.L, -1.1, 11.7, 0, BLACK)
    for y in np.arange(0.23, 10.38, 0.83):
        front.quad(0, front.L, y, y + 0.036, 0.049, SEAM)
    for x in [1.32, 5.62, 9.92, 14.22, 25.26, 29.56, 33.86, 38.16]:
        for dx in (-0.81, 0.81):
            m.pipe(front.at(x + dx, 3.8, 0.32), front.at(x + dx, 10.67, 1.33), 0.086, 0.086, IVORY, n=6)
        for u, v, col in [(-0.81, 0.81, IVORY), (-0.58, 0.58, GLASS)]:
            m.face(
                [
                    front.at(x + t, h, d + (0.044 if col == GLASS else 0))
                    for t, h, d in [(u, 3.8, 0.32), (v, 3.8, 0.32), (v, 10.67, 1.33), (u, 10.67, 1.33)]
                ],
                col,
                (front.n[0], 0, front.n[1]),
                mat=2 if col == GLASS else 1,
            )
        front.bar(x - 0.9, x + 0.9, 3.45, 3.88, 0.0, 0.5, IVORY)
    front.bar(0, front.L, 10.3, 11.72, -0.05, 1.51, IVORY)
    y = w.th(*front.at(20, 0, 17)[::2]) - base + 1.36
    door(front, 16.3, 23.5, y + 4.1, 0.09)
    glazing(front, 15.9, 24.1, y + 7.56, 10.2, 0.19)
    stair(front, 16.45, 23.55, 2.6, 25, y + 4.1, run=0.5, rail=True)
    stair(front, 15.88, 24.12, 18.1, 8, y, rail=True)
    for x in (15.82, 24.18):
        m.pipe(front.at(x, y, 14.87), front.at(x, 11.2, 10.8), 0.37, 0.37, IVORY, n=6)
        m.face(
            [front.at(x, h, d) for h, d in [(y, 0), (y + 4.1, 0), (y + 4.1, 2.6), (y, 15.1)]],
            IVORY,
            (front.t[0], 0, front.t[1]),
            double_sided=True,
        )
    front.bar(15.49, 24.51, 9.87, 11.63, 1.52, 10.9, IVORY)
    for u in (3.4, 29):
        door(front, u, u + 6.6, y)
        stair(front, u - 1, u + 7.65, 4.7, 8, y)
    for tri in sh.get_parts(sh.constrained_delaunay_triangles(sh.Polygon(shell))):
        m.face([(x, 11.64, z) for x, z in list(tri.exterior.coords)[:3]], METAL, (0, 1, 0))
    back = ws[11]
    for i in np.arange(0.25, back.L - 1.6, 3.04):
        back.bar(i, i + 1.52, 11.65, 11.83, -14, -0.26, (80, 103, 116))
        for d in (-3, -6, -9, -12):
            back.bar(i, i + 1.52, 11.83, 11.88, d - 0.05, d + 0.05, IVORY)
    write_ultra_asset(
        m,
        "osm_28212338_KarposPool",
        m.cx,
        m.cz,
        q,
        out_root=out,
        freestanding=False,
        night_attr="_WINDOW_ID",
        extra=dict(noStairs=True, noSkirt=True, solids=m.solids, walls=shell),
        **LABEL,
    )


def sitework(out, w, q, r):
    m = Part(-1970, -1350)
    ws = list(walls(m, q))
    gate = ws[8]
    poolgate = Wall(m, r[19], r[4], r[1])

    def box(w, a, b, c, d):
        return sh.Polygon([w.at(u, 0, v)[::2] for u, v in [(a, c), (b, c), (b, d), (a, d)]])

    area = sh.union_all(
        [
            box(gate, -49, 66, 2, 52),
            sh.Polygon(q).buffer(14.1, join_style=2),
            box(poolgate, -9, 49, -2, 27),
            box(poolgate, -13, -5, 18, 24),
        ]
    )
    area -= sh.Polygon(q) | sh.Polygon(r)
    near = [b["ring"] for b in w.buildings if math.dist(b["ring"][0], (-1954, -1362)) < 185]
    for b in near:
        area -= sh.Polygon(b).buffer(0)
    # Trim exactly to existing roads, sidewalks and traffic islands.
    x0, z0, x1, z1 = area.bounds
    ix, iz = (
        np.mgrid[math.floor(x0 * 2) : math.ceil(x1 * 2), math.floor(z0 * 2) : math.ceil(z1 * 2)].reshape(2, -1)
        / 2.0
    )
    keep = sh.contains_xy(area.buffer(0.46), ix, iz)
    ix, iz = ix[keep], iz[keep]
    active = [bool(w._road_surface_height(x + 0.25, z + 0.25)) for x, z in zip(ix, iz)]
    streets = sh.union_all(sh.box(ix[active], iz[active], ix[active] + 0.5, iz[active] + 0.5))
    area -= streets
    occupied = []
    for x, z, radius, _ in w.trees:
        if x0 - 6 < x < x1 + 6 and z0 - 6 < z < z1 + 6:
            area -= sh.Point(x, z).buffer(max(0.33, radius * 0.48), quad_segs=5)
            occupied.append((x, z, min(1.3, radius)))
    occupied.extend((x, z, r) for x, z, r, *_ in w.posts if x0 - 5 < x < x1 + 5 and z0 - 5 < z < z1 + 5)

    def place(wall, u, d, r):
        x, z = wall.at(u, 0, d)[::2]
        if not area.contains(sh.Point(x, z).buffer(r)):
            return
        if any(math.hypot(x - a, z - b) < s + r + 0.22 for a, b, s in occupied):
            return
        occupied.append((x, z, r))
        return x, w.th(x, z) + 0.04, z

    for side in (-1, 1):
        for i in range(10):
            spot = place(gate, gate.L / 2 + side * (11.7 + i * 2.83), 25, 0.34)
            if spot:
                x, y, z = spot
                m.pipe((x, y - 0.17, z), (x, y + 10.2, z), 0.104, 0.053, IVORY, n=8)
                m.pipe((x, y - 0.07, z), (x, y + 0.32, z), 0.194, 0.164, SLAB, n=8)
                m.solid(x, z, 0.138, y - 0.18, y + 10.2)
                m.flag(x, y + 10.15, z, 1.32)
    for wall, u, dep in (
        [(gate, t, 40) for t in (-33, -15, 14, 32, 49)]
        + [(ws[j], t, 10) for j in (5, 11) for t in (12, 28, 58, 77)]
        + [(poolgate, t, 16.3) for t in (-4, 37)]
    ):
        spot = place(wall, u, dep, 0.42)
        if spot:
            x, y, z = spot
            m.solid(x, z, 0.145, y - 0.1, y + 7.0)
            m.pipe((x, y - 0.1, z), (x, y + 7, z), 0.142, 0.075, SEAM, n=9)
            tip = np.array(wall.at(u, y + 7.61, dep + 1.86))
            m.pipe((x, y + 6.94, z), tip, 0.082, 0.061, SEAM, n=7)
            m.light += 1
            m.block(*tip, 0.45, 0.16, 0.71, METAL)
            m.block(*(tip - [0, 0.106, 0]), 0.41, 0.054, 0.68, (253, 231, 188), light=m.light)
            m.shine(tip[0], tip[1], tip[2])
    for wall in [ws[5], ws[11]]:
        for u in (11, 16, 24, 66, 72):
            spot = place(wall, u, 6.1, 1.52)
            if spot:
                x, y, z = spot
                for a in (u - 1.11, u + 1.11):
                    wall.bar(a - 0.13, a + 0.13, y - 0.09, y + 0.4, 5.75, 6.45, SEAM)
                wall.bar(u - 1.41, u + 1.41, y + 0.37, y + 0.52, 5.78, 6.42, SLAB)
                for a in np.arange(u - 1.18, u + 1.23, 0.33):
                    m.solid(*wall.at(a, 0, 6.1)[::2], 0.28, y, y + 0.53)
    walk = sh.set_precision(area, 0.01)
    mat = MeshBuilder()
    inset = walk.buffer(-0.16, join_style=2)
    for slab, color in [(inset, (184, 181, 173)), (walk - inset, (132, 129, 124))]:
        for poly in polygons(slab, 0.05):
            t = triangles(poly, 1.5).reshape(-1, 3, 2)
            v = t[np.abs(np.linalg.det(t[:, 1:] - t[:, :1])) > 1e-4].reshape(-1, 2) - [m.cx, m.cz]
            if len(v):
                pos = np.column_stack([v[:, 0], np.full(len(v), paving.LIFT / 100), v[:, 1]])
                mat.add_mesh(pos, np.arange(len(v)).reshape(-1, 3), color, light=100)
    outline = [[list(rr.coords) for rr in (p.exterior, *p.interiors)] for p in polygons(walk)]
    ring = list(walk.envelope.exterior.coords)[:-1]
    print(
        "Court",
        walk.area,
        len(m.flags),
        "flags",
        len(m.lamps),
        "lamps",
        len(m.solids),
        "solids",
        walk.intersection(streets).area,
    )
    write_ultra_asset(
        mat,
        "osm_square_boris_plaza",
        m.cx,
        m.cz,
        ring,
        out_root=out,
        elevation_mode="conform",
        extra={"pave": outline},
        **LABEL,
    )
    write_ultra_asset(
        m,
        "osm_square_boris_fixtures",
        m.cx,
        m.cz,
        ring,
        out_root=out,
        elevation_mode="absolute",
        lamps=m.lamps,
        extra=dict(solids=m.solids),
        **LABEL,
    )


def generate(out):
    w = site()
    q = list(w.buildings[37]["ring"])
    r = list(w.buildings[14463]["ring"])
    assert len(q) == 16 and math.dist(q[0], (-2010.3, -1440.45)) < 0.2
    assert len(r) == 20 and math.dist(r[0], (-1875.58, -1321.18)) < 0.2
    arena(out, w, q)
    pool(out, w, r)
    sitework(out, w, q, r)


if __name__ == "__main__":
    generate(Path(sys.argv[1]) if len(sys.argv) > 1 else Path("assets/buildings"))
