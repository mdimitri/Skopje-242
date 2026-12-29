"""South Kisela Voda work sites. Dron2026 supports roof layouts and paths.
Makprimat's production gallery confirms clerestory daylight and low trusses.
Street elevations and the LTH use are uncertain. Exteriors only.
"""

import json
import pickle
import sys
from pathlib import Path
import numpy as np
import shapely as sh

sys.path[:0] = ["src", "tools"]
import geo, world, ultrabld, paving
from gazibaba_industry import Plan, industrial_wall, Wall, walls
from kisela_dunja import glass
from centar_ground import triangles, polygons
from square_kit import write_ultra_asset, MeshBuilder

MAK, ENERGY, LTH = 1454909782, 284540687, 37618433
SITES = {
    MAK: ("Makprimat", "Макпримат"),
    ENERGY: ("EnergoSistem", "Енерго Систем"),
    LTH: ("LTHSkopje", "Димо Хаџи Димов"),
}
DISTRICT = "Кисела Вода"
STEEL = (61, 70, 76)
GREY = (145, 147, 143)
PALE = (219, 217, 207)
TILE = (148, 91, 74)


def pitched(m, a, b, lo, hi, y, rise, col, rotate=False):
    mid = (a + b) / 2

    def p(x, v, d):
        return (d, v, x) if rotate else (x, v, d)

    for x, s in [(a, -1), (b, 1)]:
        tint = col if s > 0 else tuple(int(v * 0.89) for v in col)
        m.pane([p(x, y, lo), p(x, y, hi), p(mid, y + rise, hi), p(mid, y + rise, lo)], tint, (0, 1, 0), mat=1)
        for u in np.arange(lo + 0.5, hi - 0.11, 1.52):
            m.pane(
                [
                    p(x, y + 0.04, u),
                    p(x, y + 0.04, u + 0.047),
                    p(mid, y + rise + 0.04, u + 0.047),
                    p(mid, y + rise + 0.04, u),
                ],
                GREY,
                (0, 1, 0),
            )
    for d, sign in [(lo, -1), (hi, 1)]:
        m.pane([p(a, y, d), p(mid, y + rise, d), p(b, y, d)], col, p(0, 0, sign))


def factory(m, h):
    # Production halls and the narrow north administration wing.
    for d, e in [(0, 44), (45, 93), (94, 108)]:
        if d == 45:
            for a, b, col in [
                (0.42, 20, GREY),
                (20, 28, PALE),
                (28, 39, GREY),
                (39, 47, PALE),
                (47, 64, GREY),
                (64, 81.62, GREY),
            ]:
                pitched(m, a, b, d, e, h, 1.28, col)
        elif d == 0:
            for lo, hi, c in [(0, 8, PALE), (8, 40, (200, 197, 187)), (40, 71, GREY), (71, 81.5, PALE)]:
                pitched(m, d, e, lo, hi, h, 1.78, c, True)
        else:
            m.frame.box(0.42, 81.5, h - 0.02, h + 2.55, d, e, PALE)
            for j in np.arange(2, 79, 3.8):
                m.frame.box(j, j + 2.88, h + 0.38, h + 2.05, e, e + 0.093, STEEL)
                m.frame.box(j + 1.4, j + 1.47, h + 0.38, h + 2.05, e + 0.1, e + 0.18, GREY)
            m.frame.box(0.38, 81.76, h + 2.54, h + 2.68, d - 0.17, e + 0.13, GREY)
    for x in np.arange(9, 39.3, 1.08):
        for j in range(3 if x < 26 else 2):
            d = 20.72 - j * 1.61
            y = h + d * 1.78 / 22 + 0.12
            m.pane(
                [(x, y, d), (x + 1.02, y, d), (x + 1.02, y + 0.124, d + 1.53), (x, y + 0.124, d + 1.53)],
                (43, 63, 82),
                (0, 1, 0),
                mat=2,
            )
    for x in np.arange(43, 70, 4.14):
        m.frame.box(x, x + 1.37, h + 0.21, h + 1.12, 35.8, 40.5, PALE)
        m.frame.box(x + 0.09, x + 1.27, h + 1.12, h + 1.21, 35.91, 40.4, (111, 140, 151))


def energy(m, h):
    # Rusted segmented roof, clipped along the baked south service road.
    rng = np.random.default_rng(197)
    for a, b, deep in [(0, 14.7, 21.54), (14.78, 59.7, 25.25), (59.78, 74.06, 22.58)]:
        for lo, hi in [(0.06, deep / 2), (deep / 2 + 0.03, deep)]:
            pitched(m, lo, hi, a, b, h, 0.81, (107, 107, 99), True)
            for x in np.arange(a + 0.45, b - 0.6, 1.26):
                for j in range(2):
                    d = lo + rng.uniform(0.25, (hi - lo) * 0.31)
                    e = d + rng.uniform(0.83, 1.98)
                    if j:
                        d, e = hi - (d - lo), hi - (e - lo)
                    y = h + 0.047 + min(d - lo, hi - d) * 1.62 / (hi - lo)
                    v = h + 0.047 + min(e - lo, hi - e) * 1.62 / (hi - lo)
                    w = float(rng.uniform(0.18, 0.48))
                    m.pane(
                        [(x, y, d), (x + w, y, d), (x + w, v, e), (x, v, e)],
                        TILE if rng.random() < 0.54 else GREY,
                        (0, 1, 0),
                    )
        for x in np.arange(a + 0.18, b - 0.3, 7.44):
            m.frame.box(x, x + 0.22, h, h + 0.86, 0.03, deep, TILE)
    m.frame.box(0.02, 74, h + 0.01, h + 0.25, 10.22, 10.86, PALE)


def office(m, w, h, base, W, door=False):
    offset = max(0, h - 7.34)
    w.quad(0, w.L, -2.5, h, 0, PALE)
    w.bar(0, w.L, -2.54, 0.34 + offset, 0, 0.053, STEEL)
    w.bar(0, w.L, h - 0.16, h + 0.045, 0, 0.23, GREY)
    width = w.L / round(w.L / 4.18)
    for j in range(round(w.L / width)):
        x = width * (j + 0.5)
        if door and j == 2:
            y = W.th(*w.at(x, 0, 1)[::2]) - base + 0.074
            glass(w, x - 1.42, x + 1.42, y, 2.88, 3, 2)
            w.bar(x - 1.78, x + 1.78, y - 0.49, y, 0, 1.42, GREY)
            w.bar(x - 1.85, x + 1.85, y + 3.1, y + 3.29, -0.01, 1.73, STEEL)
            for u in [x - 0.37, x + 0.37]:
                w.bar(u, u + 0.053, y + 0.76, y + 1.38, 0.13, 0.21, PALE)
            print("Door", w.at(x, y + base, 0), w.n)
        else:
            glass(w, x - 1.36, x + 1.36, 1.04 + offset, 1.84, 3, j, True)
        glass(w, x - 1.36, x + 1.36, 4.26 + offset, 1.84, 3, j + 1)
        if j % 3 == 0:
            w.m.pipe(
                w.at(x - width * 0.46, -1.7, 0.136), w.at(x - width * 0.46, h, 0.136), 0.068, 0.068, GREY, n=7
            )
        if j % 4 == 1:
            w.bar(x - 0.47, x + 0.48, 3.39 + offset, 4 + offset, 0, 0.48, (196, 191, 177))
            for y in np.arange(3.47 + offset, 3.94 + offset, 0.085):
                w.quad(x - 0.38, x + 0.18, y, y + 0.047, 0.49, STEEL)


def path(m, i, W, out_root):
    def rect(a, b, u, v):
        return sh.Polygon([m.pt(x, z) for x, z in [(a, u), (a, v), (b, v), (b, u)]])

    if i == LTH:
        # Connect the shaded west frontage to the park path and north lane.
        area = sh.union_all(
            [
                rect(-4, 42, -3.3, -0.03),
                rect(40, 42, -2.2, 8),
                sh.LineString([m.pt(41, 7), m.pt(47, 7), m.pt(53, 5)]).buffer(0.97),
            ]
        )
    elif i == MAK:
        area = sh.union_all(
            [rect(-3.2, 81.7, -3.34, -0.03), rect(-3.2, -0.08, -1, 110.9), rect(-2.2, 17.4, 108.1, 111.05)]
        )
    else:
        area = sh.union_all(
            [rect(-4.83, 74, -3.82, -0.04), rect(-16.5, -0.3, 6.6, 13), rect(-5.41, -0.26, -3.82, 20.9)]
        )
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
        "osm_square_" + SITES[i][0].lower() + "_walk",
        m.cx,
        m.cz,
        list(area.envelope.exterior.coords)[:-1],
        out_root=out_root,
        elevation_mode="conform",
        extra=dict(pave=outline),
        address=SITES[i][1],
        district=DISTRICT,
        status="Kisela Voda paving",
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
    for i, (name, address) in SITES.items():
        raw = next(e["geometry"] for e in elements if e["id"] == i)
        ring = [geo.project(p["lat"], p["lon"]) for p in raw[:-1]]
        ((_, _, idx, dx, dz, _),) = ultrabld._matches(W, [(i, dict(ring=ring))])
        source = list(W.buildings[idx]["ring"])
        print(i, idx, dx, dz)
        if i == ENERGY:
            # Nearly-collinear vertices created at the road cut create tiny slivers.
            assert len(source) == 19
            q = [source[-1], source[0], *source[12:-1]]
        else:
            assert len(source) == 4
            k = 2 if i == MAK else 1
            q = source[k:] + source[:k]
        m = Plan(q, i)
        base = float(W.th_v(*np.array(source).T).mean())
        h = {MAK: 7.34, ENERGY: 9.41, LTH: 6.97}[i]
        for j, w in enumerate(walls(m, q)):
            if i == LTH or (i == ENERGY and j == 2) or (i == MAK and j == 3):
                office(m, w, h, base, W, j == {LTH: 1, ENERGY: 2, MAK: 3}[i])
            else:
                industrial_wall(m, w, W, base, h, (181, 176, 163), 8.6, j == 1)
        m.slab(m.area, h - 0.04, GREY)
        if i == MAK:
            factory(m, h)
        elif i == ENERGY:
            energy(m, h)
        else:
            pitched(m, 0, 16.14, 0, 39.45, h, 1.76, GREY, True)
        m.ring = source
        path(m, i, W, out_root)
        write_ultra_asset(
            m,
            f"osm_{i}_{name}",
            m.cx,
            m.cz,
            source,
            out_root=out_root,
            freestanding=False,
            night_attr="_WINDOW_ID",
            extra=dict(noStairs=True, noSkirt=True, solids=m.solids),
            address=address,
            district=DISTRICT,
            status="Kisela Voda works",
        )


if __name__ == "__main__":
    generate()
