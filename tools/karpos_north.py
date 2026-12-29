"""North Karpoš III. Current Dron2026 is the source for church roof and
court, bank penthouse and hall roof. Partizan entrance from SDK 2024-04-02.
Bank volumes and finishes follow Radius/ MGF project photography. Church
elevations and unobserved entrances are interpretive. Exteriors only.
"""

import sys, math
from pathlib import Path
import numpy as np
import shapely as sh

sys.path[:0] = ["src", "tools"]
from karpos_arena import site, door, glazing, IVORY, SEAM, METAL, SLAB, BLACK
from ultra_karpos import panel
from centar_facade import Building, Wall
from centar_river import Part
from centar_ministries import walls
from centar_ground import polygons, triangles
from square_kit import MeshBuilder, write_ultra_asset
import paving

LABEL = dict(district="Карпош", status="Karpos north")
SHADOW = (48, 53, 57)
ORANGE = (177, 116, 57)
GOLD = (214, 167, 61)
SLATE = (72, 77, 80)
GLASS = (48, 74, 89)
STONE = (210, 201, 181)
SAND = (185, 161, 123)


def save(m, q, name, out, address):
    write_ultra_asset(
        m,
        name,
        m.cx,
        m.cz,
        q,
        out_root=out,
        address=address,
        freestanding=False,
        night_attr="_WINDOW_ID",
        extra=dict(noStairs=True, noSkirt=True, solids=m.solids),
        **LABEL,
    )


def cap(m, q, y, col):
    for tri in sh.get_parts(sh.constrained_delaunay_triangles(sh.Polygon(q))):
        m.face([(x, y, z) for x, z in list(tri.exterior.coords)[:3]], col, (0, 1, 0))


def window(w, c, h, width, height, d):
    a, b = c - width / 2, c + width / 2
    w.quad(a - 0.09, b + 0.09, h - 0.08, h + height + 0.08, d, SHADOW)
    w.quad(a, b, h, h + height, d + 0.025, GLASS, mat=2, light=w.m.pane())
    w.bar(a - 0.11, b + 0.11, h - 0.125, h - 0.047, d - 0.02, d + 0.115, SEAM)


def bank(out, w, q):
    m = Building(q)
    ws = list(walls(m, q))
    base = w.th_v(*np.array(q).T).mean()
    # North frontage and the upper two floors occupy only the western half.
    for i, wall in enumerate(ws):
        l = wall.L
        wall.quad(0, l, -1.7, 12.23, 0, IVORY)
        glazing(wall, 0, l, -1.45, 11.67, 0.08, 1.64)
        if i in (0, 1, 2, 7):
            for h in (4.11, 8.48):
                panel(wall, 0, l, h, h + 1.94, ORANGE, 0.94)
            wall.bar(0, l, 5.96, 6.17, 0.82, 0.96, SHADOW)
            wall.bar(0, l, 8.41, 8.59, 0.04, 0.96, SEAM)
            if i == 7:
                for t in (2, 7, 10, 16, 19):
                    wall.bar(t, t + 0.93, 5.98, 8.52, 0.11, 0.95, ORANGE)
        elif i == 3:
            panel(wall, 0, l, 3.98, 12.86, IVORY, 1.01)
            for k, c in enumerate(
                [GOLD, (208, 103, 43), (179, 44, 47), (33, 127, 81), (168, 50, 115), (43, 81, 143)]
            ):
                wall.quad(k * l / 6, (k + 1) * l / 6, 5.22, 5.48, 1.06, c)
            y = w.th(*wall.at(l / 2, 0)[::2]) - base + 0.04
            door(wall, l * 0.5 - 1.42, l * 0.5 + 1.42, y)
            for a in (l * 0.5 - 1.58, l * 0.5 + 1.37):
                wall.bar(a, a + 0.21, y - 0.17, y + 3.46, 0.11, 0.4, (176, 22, 44))
        else:
            wall.bar(0, l, 10.48, 12.86, 0.02, 0.56, IVORY)
            for u in (0, l - 0.74):
                wall.bar(u, u + 0.74, 4, 10.56, 0.04, 0.57, IVORY)
        wall.bar(0, l, 11.86, 12.27, -0.28, 0.28, IVORY)
        if i == 1:
            y = w.th(*wall.at(l * 0.71, 0)[::2]) - base + 0.04
            door(wall, l * 0.71 - 2.25, l * 0.71 + 2.25, y)
    cap(m, q, 12.12, (104, 120, 88))
    north = ws[0]
    tower = [north.at(a, 0, b)[::2] for a, b in [(0, 0), (21.64, 0), (21.64, -29.4), (0, -29.4)]]
    for i, wall in enumerate(walls(m, tower)):
        l = wall.L
        panel(wall, 0, l, 12.05, 20.36, IVORY)
        for h in (13.05, 16.76):
            if i == 3:
                for u in (2, 5.35, l - 5.35, l - 2):
                    window(wall, u, h, 1.41, 2.14, 0.2)
                wall.bar(8.42, l - 8.42, h - 0.26, h + 2.41, 0.14, 0.24, SLATE)
                glazing(wall, 8.8, l - 8.8, h, h + 2.12, 0.28)
                wall.bar(8.29, l - 8.29, h - 0.28, h + 0.18, 0.23, 0.53, IVORY)
            else:
                for j, u in enumerate(np.linspace(1.95, l - 1.95, 6 if i != 1 else 8)):
                    window(wall, u, h, 2.18 if j == 2 else 1.24, 2.08, 0.22)
        wall.bar(0, l, 20.32, 20.53, -0.19, 0.25, SEAM)
    cap(m, tower, 20.33, METAL)
    for a in (3, 10.6, 15.2):
        for v in np.arange(3, 25, 2.37):
            north.bar(a, a + 3.44, 20.38, 20.64, -v - 1.82, -v, (52, 68, 84))
            north.bar(a + 1.66, a + 1.72, 20.64, 20.69, -v - 1.82, -v, METAL)
    for a in (23, 29, 34):
        for z in (-4, -17):
            north.bar(a, a + 4, 12.13, 12.42, z - 2.24, z, SLAB)
            north.bar(a + 0.16, a + 3.84, 12.43, 12.86, z - 2, z - 0.18, (79, 109, 66))
    save(m, q, "osm_580969927_Manapo", out, "Манапо")


def partizan(out, w, q):
    m = Building(q)
    base = float(w.th_v(*np.array(q).T).mean())
    ws = list(walls(m, q))
    for j, wall in enumerate(ws):
        l = wall.L
        top = 7.68 if j in (7, 8, 9) else 10.1
        panel(wall, 0, l, -1.54, top, (159, 157, 152), 0.07)
        if l > 6:
            for y in [0.96, 4.78] if j == 9 else [5.26]:
                glazing(wall, 0.38, l - 0.38, y, y + 1.66, 0.14, 1.45)
            wall.bar(0, l, -1.54, 0.56, 0.05, 0.12, SEAM)
        wall.bar(0, l, top - 0.12, top + 0.11, -0.21, 0.2, IVORY)
        if j == 9:
            y = w.th(*wall.at(l / 2, 0)[::2]) - base + 0.04
            door(wall, l / 2 - 1.64, l / 2 + 1.64, y)
            wall.bar(l / 2 - 2.09, l / 2 + 2.09, 3.22, 4.59, 0.23, 0.43, BLACK)
            for t in range(3):
                wall.quad(
                    l / 2 - 1.6 + t * 0.18, l / 2 + 1.6 - t * 0.18, 4.18 - t * 0.31, 4.28 - t * 0.31, 0.47, IVORY
                )
        if j == 0:
            y = w.th(*wall.at(9.3, 0)[::2]) - base + 0.04
            door(wall, 7.53, 11.09, y)
    front = ws[9]
    cap(m, q, 7.63, METAL)
    rear = [
        front.at(a, 0, b)[::2]
        for a, b in [(1.24, -10), (front.L, -10), (front.L, -51.18), (20, -51.18), (20, -58.63), (1.24, -58.63)]
    ]
    cap(m, rear, 10.05, IVORY)
    front.quad(1.24, front.L, 7.52, 10.1, -10, SEAM)
    for x in np.arange(1.55, 29.3, 0.74):
        front.bar(x, x + 0.05, 10.07, 10.14, -58.53 if x < 19.94 else -51.04, -10, SEAM)
    # Opposing rows of triangular roof monitors.
    for z in np.linspace(11.9, 56.35, 11):
        for u, sign in [(1.56, 1), (19.6, -1)]:
            p = [
                front.at(u, 10.12, -z - 1.72),
                front.at(u, 10.12, -z + 1.72),
                front.at(u + sign * 4.32, 10.12, -z),
            ]
            apex = front.at(u, 11.86, -z)
            for i, c in enumerate([GLASS, METAL, IVORY]):
                m.face(
                    [p[i], p[(i + 1) % 3], apex],
                    c,
                    (-sign * front.t[0], 0.5, -sign * front.t[1]),
                    mat=2 if i == 0 else 1,
                    light=m.pane() if i == 0 else 0,
                )
    save(m, q, "osm_176353701_Partizan", out, "Љубљанска")


def dome(m, x, z, base, r):
    # Hexadecagonal drum, recessed lunettes and rolled metal seams.
    top = base + r * 0.93
    ring = [(x + r * 0.98 * math.cos(t), z + r * 0.98 * math.sin(t)) for t in np.arange(16) * math.pi / 8]
    for j, w in enumerate(walls(m, ring)):
        w.quad(0, w.L, base, top, 0, STONE)
        if j % 2 == 0:
            w.quad(
                w.L * 0.18,
                w.L * 0.82,
                base + 0.14 * r,
                top - 0.24 * r,
                0.06,
                GLASS,
                mat=2,
                light=m.pane() if isinstance(m, Building) else 0,
            )
            w.bar(0.04, w.L - 0.04, top - 0.19 * r, top - 0.12 * r, 0, 0.115, SAND)
    m.pipe((x, top - 0.1, z), (x, top + 0.08, z), r * 1.07, r * 1.07, SLATE, n=32)
    for i in range(10):
        a, b = i * math.pi / 20, (i + 1) * math.pi / 20
        y, h = top + r * math.sin(a), top + r * math.sin(b)
        s, t = r * math.cos(a), max(0.026, r * math.cos(b))
        m.pipe((x, y, z), (x, h, z), s, t, SLATE, n=32)
        for u in np.arange(0, math.tau, math.pi / 8):
            dx, dz = math.cos(u), math.sin(u)
            m.pipe((x + s * dx, y, z + s * dz), (x + t * dx, h, z + t * dz), 0.028, 0.028, SEAM, n=5)
    y = top + r
    m.pipe((x, y, z), (x, y + 1.4, z), 0.086, 0.066, GOLD, n=8)
    m.pipe((x, y + 0.94, z - 0.39), (x, y + 0.94, z + 0.39), 0.057, 0.057, GOLD, n=6)


def shrine(out, w, q):
    m = Building(q)
    base = float(w.th_v(*np.array(q).T).mean())
    ws = list(walls(m, q))
    for j, wall in enumerate(ws):
        l = wall.L
        wall.quad(0, l, -1.7, 9.82, 0, STONE)
        wall.bar(0, l, -1.7, 1.02, 0, 0.14, SAND)
        for y in (8.62, 9.04, 9.47):
            wall.bar(0, l, y, y + 0.23, 0.0, 0.24, SAND)
        if l > 3.5:
            for x in np.linspace(0.28, l - 0.28, 3 if l > 7 else 2):
                wall.bar(x - 0.16, x + 0.16, 1.02, 8.65, 0, 0.18, IVORY)
            for x in np.linspace(1.48, l - 1.48, 4 if l > 7 else 2):
                window(wall, x, 4.23, 0.67, 2.88, 0.085)
        if j == 1:
            y = w.th(*wall.at(l / 2, 0)[::2]) - base + 0.04
            wall.bar(l / 2 - 2, l / 2 + 2, y - 0.19, y + 3.74, 0, 0.21, SAND)
            for sign in (-1, 1):
                u = l / 2 + sign * 0.73
                wall.bar(u - 0.71, u + 0.71, y, y + 3.24, 0.21, 0.33, (92, 60, 37))
                for h in (0.33, 1.61):
                    wall.bar(u - 0.58, u + 0.58, y + h, y + h + 1.09, 0.33, 0.41, (114, 77, 51))
            for i in range(20):
                a, b = i * math.pi / 20, (i + 1) * math.pi / 20
                m.face(
                    [
                        wall.at(l / 2 + math.cos(t) * r, y + 3.24 + math.sin(t) * r, 0.47)
                        for t, r in [(a, 1.49), (b, 1.49), (b, 1.92), (a, 1.92)]
                    ],
                    SAND,
                    (wall.n[0], 0, wall.n[1]),
                )
    cap(m, q, 9.76, SLATE)
    x, z = -3007.64, -1110.44
    for ax in (0, 1):
        for j in range(16):
            p = []
            for e, t in [(-10.84, j), (10.84, j), (10.84, j + 1), (-10.84, j + 1)]:
                d = 4.46 * math.cos(t * math.pi / 16)
                a, b = (d, e) if ax else (e, d)
                p.append((x + a, 9.62 + 3.45 * math.sin(t * math.pi / 16), z + b))
            m.face(p, SLATE, (0, 1, 0), double_sided=True)
            for sign in (-1, 1):
                a, b = (p[1], p[2]) if sign == 1 else (p[0], p[3])
                m.face(
                    [a, b, (x if ax else x + sign * 10.84, 9.55, z + sign * 10.84 if ax else z)],
                    STONE,
                    (0 if ax else sign, 0, sign if ax else 0),
                )
    dome(m, x, z, 11.38, 4.61)
    for dx in (-5.85, 5.85):
        for dz in (-5.79, 5.79):
            u, v = x + dx, z + dz
            m.block(u, 4.24, v, 4.18, 11.0, 4.18, STONE)
            m.block(u, 9.74, v, 4.54, 0.38, 4.54, SLATE)
            m.solid(u, v, 2.11, -1.26, 9.94)
            dome(m, u, v, 9.88, 1.87)
    save(m, q, "osm_1106159705_Spasitel", out, "Љубљанска")


def paths(out, w, hall, church, bank):
    m = Part(-3008, -1027)
    front = list(walls(m, hall))[9]
    gate = list(walls(m, church))[1]
    bankwall = list(walls(m, bank))[1]

    def box(w, a, b, c, d):
        return sh.Polygon([w.at(u, 0, v)[::2] for u, v in [(a, c), (b, c), (b, d), (a, d)]])

    area = sh.union_all(
        [
            box(front, -2, 32, 0, 5),
            box(front, 12, 18, 4, 30),
            box(front, -17, 48, 18, 21),
            box(front, 33, 36, -56, 20),
            box(front, 30, 36, -11, -6),
            box(gate, -14, 22, 0, 11),
            box(gate, -1, 11, 10, 24),
            sh.Polygon(church).buffer(4.5, join_style=2),
            sh.Polygon(bank).buffer(4.3, join_style=2),
            box(bankwall, 8, 14, 2, 9),
        ]
    )
    for b in w.buildings:
        if math.dist(b["ring"][0], (-3008, -1027)) < 235:
            area -= sh.Polygon(b["ring"]).buffer(0)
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
    # Freestanding octagonal belfry to the north-west, visible in the municipal aerial.
    x, z = -3023.63, -1125.91
    y = w.th(x, z)
    m.pipe((x, y - 0.35, z), (x, y + 10.55, z), 3.29, 3.29, STONE, n=8)
    m.solid(x, z, 3.24, y - 0.32, y + 10.6)
    for h in (1.2, 9.55, 10.43):
        m.pipe((x, y + h, z), (x, y + h + 0.22, z), 3.46, 3.46, SAND, n=8)
    dome(m, x, z, y + 10.62, 2.98)
    for u in (11.94, 18.06):
        x, z = front.at(u, 0, 16.9)[::2]
        y = w.th(x, z)
        m.pipe((x, y - 0.09, z), (x, y + 2.21, z), 0.115, 0.115, SEAM, n=8)
        m.solid(x, z, 0.13, y - 0.09, y + 2.21)
        # Open yellow leaves lie parallel to the path.
        for t in np.linspace(13.86, 16.9, 17):
            x, z = front.at(u, 0, t)[::2]
            m.pipe((x, y + 0.12, z), (x, y + 1.97, z), 0.024, 0.024, GOLD, n=6)
            m.solid(x, z, 0.044, y, y + 1.97)
        for h in (0.22, 0.93, 1.81):
            m.pipe(front.at(u, y + h, 16.9), front.at(u, y + h, 13.86), 0.045, 0.045, GOLD, n=6)
    for wall, u, dep in [
        (front, 12.5, 6),
        (front, 17.4, 6),
        (front, 12.6, 22),
        (front, 17.4, 22),
        (gate, 0.1, 18),
        (gate, 9.7, 18),
        (bankwall, 12, 4),
    ]:
        x, z = wall.at(u, 0, dep)[::2]
        if not area.contains(sh.Point(x, z).buffer(0.26)):
            continue
        if any(math.hypot(x - a, z - b) < s + 0.45 for a, b, s in occupied):
            continue
        y = w.th(x, z) + 0.04
        m.solid(x, z, 0.12, y - 0.1, y + 4.56)
        m.pipe((x, y - 0.1, z), (x, y + 4.0, z), 0.096, 0.069, GOLD, n=8)
        m.light += 1
        m.pipe((x, y + 4, z), (x, y + 4.51, z), 0.14, 0.33, (255, 239, 188), light=m.light, n=10)
        m.pipe((x, y + 4.51, z), (x, y + 4.65, z), 0.41, 0.18, SEAM, n=10)
        m.shine(x, y + 4.26, z)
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
        "osm_square_karposnorth_plaza",
        m.cx,
        m.cz,
        ring,
        address="Карпош 3",
        out_root=out,
        elevation_mode="conform",
        extra={"pave": outline},
        **LABEL,
    )
    write_ultra_asset(
        m,
        "osm_square_karposnorth_fixtures",
        m.cx,
        m.cz,
        ring,
        address="Карпош 3",
        out_root=out,
        elevation_mode="absolute",
        lamps=m.lamps,
        extra=dict(solids=m.solids),
        **LABEL,
    )


def generate(out):
    w = site()
    hall, church, office = [list(w.buildings[i]["ring"]) for i in [14077, 14277, 14248]]
    assert math.dist(hall[0], (-3013.9, -943.76)) < 0.2 and math.dist(office[0], (-2921.7, -1118.69)) < 0.2
    assert math.dist(church[0], (-3012.37, -1105.25)) < 0.2
    partizan(out, w, hall)
    bank(out, w, office)
    shrine(out, w, church)
    paths(out, w, hall, church, office)


if __name__ == "__main__":
    generate(Path(sys.argv[1]) if len(sys.argv) > 1 else Path("assets/buildings"))
