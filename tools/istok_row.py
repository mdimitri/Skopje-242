"""Generate the five mapped eastern apartment blocks and their pedestrian approaches.

Run from the game root with the cached city. Dron2026 defines the red gables
and approach layout. Storeys and joinery are estimates from the aerial.
"""

import json
import sys
import pickle
from pathlib import Path
import numpy as np
import shapely as sh

sys.path[:0] = ["src", "tools"]
import geo, world, ultrabld, paving
from centar_facade import Building
from centar_ministries import walls
from centar_river import Part
from centar_ground import triangles, polygons
from square_kit import MeshBuilder, write_ultra_asset

IDS = range(1388758582, 1388758587)
IRON = (60, 72, 74)
ZINC = (140, 149, 150)
CREAM = (226, 221, 202)
STONE = (155, 149, 134)
WOOD = (144, 89, 51)
PLASTER = [(215, 194, 163), (214, 206, 182), (213, 185, 158), (199, 201, 181), (219, 203, 179)]
DISTRICT = "Аеродром"


def rod(w, a, b, r=0.03, col=IRON):
    w.m.pipe(w.at(*a), w.at(*b), r, r, col, n=8, mat=1)


def entrance(w, base, ground):
    x = w.L / 2
    # Treads use the mesh height map. Continuous handrails need closer
    # collision samples than the automatic posts on the angled flight.
    # Broad treads avoid sharing a diagonal 25 cm collision cell at the centre.
    run = 0.72
    top = 0.32
    n = max(2, round((base + top - ground) / 0.16))
    rise = (base + top - ground) / n
    end = 1.28 + (n - 1) * run
    for k in range(n):
        d = 1.28 + k * run
        y = top - rise * k
        a = -0.04 if k == 0 else d - run
        w.bar(x - 1.36, x + 1.36, -0.56, y, a, d, STONE)
        w.quad(x - 1.33, x + 1.33, y - 0.054, y - 0.012, d + 0.036, CREAM)
    for sign in (-1, 1):
        u = x + sign * 1.22
        for d in np.linspace(0.11, end - 0.08, round(end / 0.16) + 1):
            py = top - rise * (n - 1) * max(0, d - 1.17) / (end - 1.25)
            px, _, pz = w.at(u, py, d)
            w.m.solid(px, pz, 0.064, py - 0.08, py + 1)
        for d, y in [(0.14, top), (1.17, top), (end - 0.08, top - rise * (n - 1))]:
            rod(w, (u, y - 0.025, d), (u, y + 0.95, d), 0.048)
            rod(w, (u, y, d), (u, y + 0.09, d), 0.085, ZINC)
        for h in (0.46, 0.95):
            rod(w, (u, top + h, 0.08), (u, top + h, 1.17), 0.036)
            rod(w, (u, top + h, 1.17), (u, top + h - rise * (n - 1), end - 0.08), 0.036)
        rod(w, (x + sign * 0.13, 1.14, -0.2), (x + sign * 0.13, 1.84, -0.082), 0.028, ZINC)
        rod(w, (u, 2.96, 1.19), (u, 3.54, 0.02), 0.036)
        for k in range(3):
            a = x + sign * 1.24
            w.bar(a - 0.145, a + 0.145, 1.25 + k * 0.205, 1.435 + k * 0.205, 0, 0.15, IRON)
            w.quad(a - 0.104, a + 0.104, 1.37 + k * 0.205, 1.398 + k * 0.205, 0.185, ZINC)
    w.bar(x - 1.56, x + 1.56, 2.95, 3.11, -0.03, 1.5, IRON)
    w.bar(x - 1.61, x + 1.61, 3.07, 3.19, -0.04, 1.57, ZINC, mat=1)
    w.bar(x - 0.38, x + 0.38, 2.84, 2.96, 0.28, 0.54, CREAM, light=w.m.pane())


def roof(m, q, red):
    a, b, c, d = map(np.asarray, q)

    def pt(t, s, h=0):
        v = (a * (1 - t) + b * t) * (1 - s) + (d * (1 - t) + c * t) * s
        return v[0], 6.42 + 1.89 * (1 - abs(2 * s - 1)) + h, v[1]

    length = np.linalg.norm(b - a)
    for s, u in [(-0.035, 0.5), (0.5, 1.035)]:

        def sheet(l, r, h, col):
            m.face([pt(l, s, h), pt(r, s, h), pt(r, u, h), pt(l, u, h)], col, (0, 1, 0), mat=1)

        sheet(-0.016, 1.016, 0, red)
        sheet(-0.016, 1.016, -0.095, (116, 90, 77))
        for t in np.arange(-0.012, 1.014, 0.57 / length):
            sheet(t, t + 0.044 / length, 0.041, tuple(v * 0.78 for v in red))
        for t in [-0.016, 1.016]:
            m.face(
                [pt(t, s), pt(t, u), pt(t, u, -0.095), pt(t, s, -0.095)],
                red,
                ((b[0] - a[0]) * (t - 0.5), 0, (b[1] - a[1]) * (t - 0.5)),
            )
    m.pipe(pt(-0.019, 0.5), pt(1.019, 0.5), 0.103, 0.103, red, n=8)
    for s in (-0.035, 1.035):
        m.pipe(pt(-0.017, s, -0.054), pt(1.017, s, -0.054), 0.102, 0.102, ZINC, n=8, mat=1)


def block(q, i, W):
    m = Building(q)
    ring = np.array(q)
    base = ultrabld.edge_ground(W, ring, np.roll(ring, -1, 0))[1].max()
    red = (177 + i * 4, 78 + i * 3, 67 + i * 2)
    for j, w in enumerate(walls(m, q)):
        x = w.L / 2
        n = 6 if j % 2 == 0 else 3
        holes = []
        for f in range(2):
            for k in range(n):
                u = (k + 0.5) * w.L / n
                door = j == 1 and k == 1 and f == 0
                sill = 0.34 if door else 1.15 + f * 3
                width = 1.94 if door else 1.72 if k % 3 != 1 else 1.39
                h = 2.36 if door else 1.46
                hole = (u, sill, width, h, False)
                holes.append(hole)
                trim = IRON if door else CREAM
                w.window(
                    hole,
                    0.21,
                    cols=2,
                    rows=(0.79,) if door else (),
                    frame=trim,
                    glass=(52, 72 + 4 * ((i + k) % 3), 87),
                )
                if door:
                    for side in (-1, 1):
                        a = x + side * 0.48
                        w.bar(a - 0.368, a + 0.368, 0.45, 0.86, -0.2, -0.103, IRON)
                    continue
                a, b = u - width / 2, u + width / 2
                w.bar(a - 0.09, b + 0.09, sill - 0.115, sill - 0.019, -0.02, 0.16, STONE)
                w.bar(a - 0.08, b + 0.08, sill + h + 0.02, sill + h + 0.19, -0.015, 0.11, trim)
                if (i + k * 3 + j + f) % 5 == 0:
                    for l in range(6):
                        v = sill + h - 0.08 - l * 0.089
                        w.bar(a + 0.047, b - 0.047, v, v + 0.078, -0.12, -0.04, (163, 166, 153))
                if f and (k + i + j) % 4 == 0 and j != 1:
                    w.bar(u - 0.42, u + 0.42, sill - 0.78, sill - 0.24, -0.01, 0.36, (194, 195, 182))
                    for v in np.arange(sill - 0.71, sill - 0.27, 0.072):
                        w.quad(u - 0.34, u + 0.14, v, v + 0.033, 0.398, IRON)
        w.wall(0, 6.42, holes, PLASTER[i], depth=0.21)
        w.bar(0.012, w.L - 0.012, -0.01, 0.31, -0.02, 0.06, (124, 117, 107))
        w.bar(0, w.L, 3.33, 3.465, -0.02, 0.078, CREAM)
        w.bar(0, w.L, 6.04, 6.21, -0.02, 0.24, CREAM)
        if j % 2:
            normal = w.normal(x)
            m.face([w.at(0, 6.42), w.at(x, 8.31), w.at(w.L, 6.42)], PLASTER[i], (normal[0], 0, normal[1]))
            w.bar(x - 0.47, x + 0.47, 6.76, 7.36, 0, 0.06, IRON)
            for v in np.arange(6.83, 7.34, 0.1):
                w.bar(x - 0.418, x + 0.418, v, v + 0.044, 0.06, 0.114, ZINC)
        else:
            for u in (0.24, w.L - 0.24):
                rod(w, (u, -0.45, 0.14), (u, 5.78, 0.14), 0.068, ZINC)
                rod(w, (u, 5.78, 0.14), (u, 6.25, 0.408), 0.069, ZINC)
                for v in (0.54, 3.01, 5.61):
                    rod(w, (u, v, 0.14), (u, v + 0.085, 0.14), 0.088)
        if j == 1:
            px, _, pz = w.at(x, 0, 2.25)
            entrance(w, base, W.th(px, pz) + paving.LIFT / 100)
            front = w
    roof(m, q, red)
    write_ultra_asset(
        m,
        f"osm_{IDS[i]}_Istok",
        m.cx,
        m.cz,
        q,
        address="Станбен блок " + str(i + 1),
        district=DISTRICT,
        status="Istok apartments",
        freestanding=False,
        extra={"noStairs": True, "solids": m.solids},
        night_attr="_WINDOW_ID",
    )
    return front


def offset(w, u, d):
    x, _, z = w.at(w.L / 2 + u, 0, d)
    return x, z


def approaches(fronts, W):
    # The existing footpath reaches the north-east end. Leave it and the
    # carriageways in the baked road network in charge beyond this junction.
    c = [offset(w, 0, d) for w, d in zip(fronts, [5.45, 5.75, 5.45, 7.36, 7.52])]
    axis = sh.LineString([offset(fronts[0], 6, 5.45), *c, (5435.6, 1647.12)])
    pads = [axis.buffer(1.86, cap_style="flat")]
    fixtures = Part(5405, 1665)
    lamps = []
    for i, w in enumerate(fronts):
        pads.append(sh.LineString([offset(w, 0, 0.92), c[i]]).buffer(1.46, cap_style="flat"))
        # Side pads keep street furniture out of the three-metre entry path.
        u = 3.64 if i % 2 == 0 else -3.64
        if i == 1:
            u -= 0.54
        if i == 2:
            u += 0.48  # leave room to walk between the bins and the flight
        pads.append(
            sh.Polygon(
                [offset(w, u + a, d) for a, d in [(-1.38, 1.88), (1.38, 1.88), (1.38, 6.18), (-1.38, 6.18)]]
            )
        )
        x, z = offset(w, u, 2.52)
        y = W.th(x, z) + paving.LIFT / 100
        if i in (0, 2, 4):
            px, pz = offset(w, -u, 2.96)
            h = W.th(px, pz)
            lamps.append((px, pz, h - 2.21))
            fixtures.light += 1
            # Place the light source at the lens, 6.5 m above its virtual base.
            profile = [
                (-0.12, 0.18),
                (0.24, 0.18),
                (0.39, 0.088),
                (4.08, 0.063),
                (4.17, 0.24),
                (4.42, 0.26),
                (4.51, 0.32),
                (4.65, 0.04),
            ]
            for (lo, r), (hi, t) in zip(profile, profile[1:]):
                lit = lo == 4.17
                fixtures.pipe(
                    (px, h + lo, pz),
                    (px, h + hi, pz),
                    r,
                    t,
                    CREAM if lit else IRON,
                    n=10,
                    mat=0 if lit else 1,
                    light=fixtures.light if lit else 0,
                    cap0=False,
                    cap1=hi == 4.65,
                )
        # Reuse the entrance's tangent frame at absolute heights.
        fw = list(walls(fixtures, w.m.ring))[1]
        a = w.L / 2 + u

        # Free-standing furniture needs a rear face too.
        def piece(l, r, b, t, d, e, col):
            fw.bar(l, r, b, t, d, e, col)
            nx, nz = fw.normal(l)
            fixtures.face([fw.at(j, k, d) for j, k in [(l, b), (r, b), (r, t), (l, t)]], col, (-nx, 0, -nz))

        if i == 2:
            for t in (a - 0.56, a + 0.56):
                piece(t - 0.47, t + 0.47, y - 0.05, y + 1.02, 2.08, 2.94, (62, 99, 89))
                piece(t - 0.5, t + 0.5, y + 0.98, y + 1.11, 2.04, 2.98, IRON)
                piece(t - 0.22, t + 0.22, y + 0.79, y + 0.84, 2.94, 3.04, ZINC)
        else:
            for t in (a - 0.72, a + 0.72):
                piece(t - 0.055, t + 0.055, y - 0.11, y + 0.87, 2.25, 2.34, IRON)
                piece(t - 0.055, t + 0.055, y - 0.11, y + 0.42, 2.68, 2.77, IRON)
            for k in range(4):
                d = 2.32 + 0.127 * k
                piece(a - 0.96, a + 0.96, y + 0.414, y + 0.48, d, d + 0.109, WOOD)
            for k in range(3):
                v = y + 0.54 + k * 0.128
                piece(a - 0.96, a + 0.96, v, v + 0.108, 2.3, 2.38, WOOD)
    area = sh.union_all(pads)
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
        "osm_square_istok_row_walk",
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
        "osm_istok_row_furniture",
        fixtures.cx,
        fixtures.cz,
        ring,
        address="Клупи и светилки",
        district=DISTRICT,
        status="Istok furniture",
        elevation_mode="absolute",
        lamps=lamps,
        # Residual suspended cables from the former taller shells and
        # a tuft crossing the path. Only original MAT_SOLID is clipped.
        hide_boxes=[
            [5371, -8.4, 1660, 5383, 10, 1677],
            [5399.99, -8.4, 1639, 5419.7, 10.2, 1656.3],
            [5400, -17.08, 1672.5, 5401.9, -16.3, 1675],
        ],
    )


def generate():
    W = world.World.__new__(world.World)
    for k in ("meta", "terrain", "props", "buildings", "chunks"):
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
    fronts = []
    for i, osm in enumerate(IDS):
        q = list(W.buildings[matches[osm]]["ring"])
        # Start at the north corner so the second edge faces the lane.
        start = min(range(len(q)), key=lambda k: q[k][1])
        fronts.append(block(q[start:] + q[:start], i, W))
    approaches(fronts, W)


if __name__ == "__main__":
    generate()
