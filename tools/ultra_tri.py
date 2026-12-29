"""Tri Biseri on Jane Sandanski. Replaces the original retail centre in place.
Marh's Tri Biseri gallery and Dron2026 inform the three-level core, lower
wings and rooflines. The shop mix, gallery and stair layout are inferred.
Run at the game root after building the city.
"""

import json, math, pickle, sys
from pathlib import Path
import numpy as np
import shapely as sh

sys.path[:0] = ["src", "tools"]
import geo, world, ultrabld
from centar_facade import Building
from centar_ministries import walls
from centar_river import Part
from centar_gtc_inside import Front, KINDS
from square_kit import write_ultra_asset

OSM = 38002609
SHELL = "osm_38002609_Jane_Sandanski_retail_centre"
FLOORS = (-7.76, -3.96, -0.16)
H = 3.48
CREAM = (222, 216, 198)
WHITE = (239, 237, 226)
STEEL = (142, 151, 154)
DARK = (47, 52, 54)
GLASS = (49, 69, 76)
BLUE = (67, 101, 119)
RED = (155, 74, 60)
WOOD = (164, 118, 82)
GLOW = (248, 233, 193)
COURT = sh.box(8.55, 7, 12.45, 9.95)
WELLS = [sh.box(x - 1.11, 2.65, x + 1.11, 10.25) for x in [2.2, 4.6]]
LABEL = dict(address="Булевар Јане Сандански", district="Аеродром", status="Tri Biseri")


class Arcade(Part):
    def __init__(self, q):
        super().__init__(*np.mean(q, 0))
        self.start = np.array(q[0])
        self.t = np.subtract(q[1], q[0])
        self.t /= np.linalg.norm(self.t)
        self.n = np.array([-self.t[1], self.t[0]])
        self.outline = sh.Polygon(np.subtract(q, self.start) @ np.column_stack([self.t, self.n]))
        self.core = self.outline.intersection(sh.box(-0.65, -0.2, 16.08, 16.75))
        self.shops = []
        self.doors = []
        self.gates = []

    def pt(self, x, d):
        return (self.start + x * self.t + d * self.n).tolist()

    def loc(self, x, y, d):
        a, b = self.pt(x, d)
        return a, y, b

    def pane(self, pts, col, out, light=1, **kw):
        a, b = self.t * out[0] + self.n * out[2]
        self.face([self.loc(*p) for p in pts], tuple(int(v) for v in col), (a, out[1], b), light=light, **kw)

    def loops(self, poly):
        return [[self.pt(x, d) for x, d in r.coords[:-1]] for r in (poly.exterior, *poly.interiors)]

    def slab(self, shape, y, color, up=1):
        for tri in sh.constrained_delaunay_triangles(shape).geoms:
            if tri.area < 1e-5:
                continue
            self.pane([(x, y, d) for x, d in tri.exterior.coords[:3]], color, (0, up, 0))

    def barrier(self, a, b, y, h, r=0.061):
        for x, d in np.linspace(a, b, math.ceil(math.dist(a, b) / 0.19) + 1):
            self.solid(*self.pt(x, d), r, y, y + h)

    def banister(self, a, b, y, end=None):
        end = y if end is None else end

        def rail(t, dy):
            x, d = np.add(a, np.subtract(b, a) * t)
            return self.loc(x, y + (end - y) * t + dy, d)

        for t in np.linspace(0, 1, math.ceil(math.dist(a, b) / 0.18) + 1):
            x, v, z = rail(t, 0)
            self.solid(x, z, 0.067, v - 0.12, v + 1.06)
        for t in np.linspace(0, 1, math.ceil(math.dist(a, b) / 1.16) + 1):
            self.pipe(rail(t, -0.12), rail(t, 1.08), 0.041, 0.041, DARK, n=6, mat=1)
        for h in [0.36, 0.71, 1.06]:
            self.pipe(rail(0, h), rail(1, h), 0.043, 0.043, STEEL if h < 1 else WOOD, n=8, mat=1)

    def stairs(self, k, steps):
        x = [2.2, 4.6][k]
        y = FLOORS[k]
        a, b = (2.65, 10.25) if k == 0 else (10.25, 2.65)
        f = Front(steps, x, a, (1, 0), (0, 1 if k == 0 else -1), y)
        # Open treads on steel stringers keep the lower flight clear under the upper slab.
        for u in [-0.9, 0.9]:
            steps.pipe(self.loc(x + u, y - 0.07, a), self.loc(x + u, y + 3.73, b), 0.084, 0.084, DARK, n=8)
        for i in range(20):
            h = (i + 1) * 0.19
            start = 0.38 * i
            sign = 1 if k == 0 else -1
            centre = self.pt(x, a + sign * (start + .19))
            self.treads.append([*centre, *(sign * self.n), .1901, 1.11, y + h])
            f.box(-1.11, 1.11, h - 0.072, h, start, start + 0.38, CREAM)
            f.sheet(-1.11, 1.11, h - 0.052, h - 0.01, start - 0.03, WOOD)
        for u in [x - 1.05, x + 1.05]:
            self.banister((u, a), (u, b), y, FLOORS[k + 1])
        self.banister((x - 1.05, a), (x + 1.05, a), FLOORS[k + 1])
        for u in [x - 1.05, x + 1.05]:
            self.banister((u, a), (u, b), FLOORS[k + 1])
        # Prevent walking headfirst beneath the high half of the flight.
        self.barrier((x - 1.1, b), (x + 1.1, b), y, 3.54)

    def shop(self, level, a, d, along, inward, w, depth, kind):
        y = FLOORS[level]
        f = Front(self, a, d, along, inward, y)
        names, wall, floor, board, seller = KINDS[kind]
        name = names[0]

        def p(u, v):
            x, _, z = f.at(u, 0, v)
            return x, z

        def line(u, v, s, t, h=H):
            self.barrier(p(u, v), p(s, t), y, h)

        # Clear passage through the centre with glazed displays to both sides.
        for u in (0, w):
            f.box(u - 0.047, u + 0.047, 0, H, 0, depth, wall, "tb")
            line(u, 0, u, depth)
        f.box(0, w, 0, H, depth - 0.08, depth, wall, "tb")
        line(0, depth, w, depth)
        m = w / 2
        for lo, hi in [(0, m - 0.99), (m + 0.99, w)]:
            f.box(lo, hi, 0, 0.4, -0.08, 0.41, floor, "b")
            f.box(lo, hi, 2.42, 2.56, -0.075, 0.095, STEEL)
            for u in [lo + 0.04, hi - 0.04]:
                f.box(u - 0.04, u + 0.04, 0.4, 2.44, -0.06, 0.08, DARK)
            line(lo, 0, hi, 0, 2.52)
        f.box(0, w, 2.55, H, -0.12, 0.13, board, "t")
        f.words(name, m, 2.79, 0.4, -0.16, WHITE, w - 0.35)
        f.box(0.6, w - 0.6, 3.29, 3.41, 1.33, 1.56, GLOW)
        # Counter and the two walkable places registered for its clerk and buyer.
        r = depth - 1.23
        f.box(m - 0.9, m + 0.9, 0, 0.94, r - 0.26, r + 0.26, board, "b")
        f.box(m - 0.96, m + 0.96, 0.94, 1.03, r - 0.32, r + 0.32, WOOD)
        f.box(m + 0.28, m + 0.62, 1.03, 1.25, r - 0.12, r + 0.13, DARK)
        line(m - 0.86, r, m + 0.86, r, 1)
        x, z = self.pt(*p(m, r + 0.68))
        at = self.pt(*p(m, r - 0.92))
        self.shops.append(
            dict(
                x=x,
                z=z,
                y=y,
                h=math.atan2(at[1] - z, at[0] - x),
                seller=seller,
                at=at,
                seats=[],
                name=name,
                kind=kind,
            )
        )
        rng = np.random.default_rng(len(self.shops) * 111)
        for u in [0.12, w - 0.54]:
            for h in [0.28, 0.96, 1.64, 2.32]:
                f.box(u, u + 0.42, h, h + 0.055, 0.65, depth - 0.25, WOOD)
                for t in np.arange(0.73, depth - 0.59, 0.33):
                    top = h + rng.uniform(0.26, 0.55)
                    tint = tuple(rng.integers(65, 218, 3))
                    f.box(u + 0.04, u + 0.38, h + 0.055, top, t, t + 0.256, tint, "b")
                    if kind == "books":
                        f.box(u + 0.027, u + 0.4, h + 0.124, h + 0.18, t, t + 0.256, WHITE, "tb")
            line(u + 0.21, 0.66, u + 0.21, depth - 0.22, 2.66)

    def build(self, steps):
        self.treads = []
        rooms = []
        voids = []
        lanes = []
        for level, y in enumerate(FLOORS):
            plan = self.core if level == 2 else self.outline
            under = plan.difference(sh.union_all([COURT, WELLS[level - 1]])) if level else plan
            self.slab(under, y, (211, 204, 186))
            rooms.append(self.loops(under))
            if level < 2:
                self.stairs(level, steps)
                voids.append([self.loops(p)[0] for p in (COURT, WELLS[level])])
                self.slab(plan - sh.union_all([COURT, WELLS[level]]), y + H, WHITE, -1)
            else:
                self.slab(plan, y + H, WHITE, -1)
            if level:
                for a, b in zip(COURT.exterior.coords, COURT.exterior.coords[1:]):
                    self.banister(a, b, y)
                    v = np.subtract(b, a)
                    f = Front(self, *a, v / np.linalg.norm(v), [v[1], -v[0]], y)
                    f.sheet(0, np.linalg.norm(v), -0.32, 0, 0, BLUE)
            lanes.append([[*self.pt(x, d), y] for x, d in [(7, 5.5), (14, 5.5), (14, 11.45), (7, 11.45)]])
            for x, d in [(7, 5.5), (14, 5.5), (7, 11.45), (14, 11.45), (3.45, 1.35), (3.45, 11.6)]:
                Front(self, x, d, (1, 0), (0, 1), y).box(-0.59, 0.59, 3.35, 3.46, -0.19, 0.19, GLOW)
            self.shop(level, 10.12, 4.02, (1, 0), (0, -1), 5.46, 3.67, ["pharmacy", "phones", "books"][level])
            self.shop(level, 1.14, 12.84, (1, 0), (0, 1), 4.77, 3.52, ["shoes", "gifts", "jewels"][level])
            if level != 2:
                self.shop(level, 17.92, 0.34, (0, 1), (1, 0), 7.69, 4.84, ["market", "sport"][level])
                self.shop(level, -1.34, 15.08, (0, 1), (-1, 0), 8.83, 4.96, ["bakery", "clothes"][level])
        return dict(
            floors=FLOORS,
            ceilings=[y + H for y in FLOORS],
            rooms=rooms,
            voids=voids,
            lanes=lanes,
            shops=self.shops,
            doors=self.doors,
            moving=[],
            perches=[],
        )


def fascia(m, w, y, start, end, gate=None, top=False):
    span = end - start
    if span < 0.01:
        return
    segments = [(start, end)]
    if gate is not None:
        segments = [(start, gate - 1.52), (gate + 1.52, end)]
        w.bar(gate - 1.54, gate + 1.54, y + 2.72, y + 3.18, -0.21, 0.1, DARK)
        for t in [-1, 1]:
            x = gate + 1.54 * t
            w.bar(x - 0.086, x + 0.086, y, y + 2.77, -0.18, 0.13, STEEL)
    # Continuous blue glass bands and the horizontal porcelain spandrels.
    for a, b in segments:
        if b - a < 0.08:
            continue
        w.bar(a, b, y - 0.32, y + 0.41, -0.09, 0.12, BLUE if not top else DARK)
        cuts = np.linspace(a, b, 1 + max(1, round((b - a) / 1.44)))
        for x, z in zip(cuts, cuts[1:]):
            w.quad(x, z, y + 0.41, y + 2.84, -0.044, GLASS, mat=2, light=m.pane())
            w.bar(x, x + 0.074, y + 0.41, y + 2.84, -0.04, 0.073, DARK, mat=1)
        w.bar(a, b, y + 2.25, y + 2.31, -0.02, 0.08, DARK)
    w.bar(start, end, y + 2.84, y + 3.48, -0.09, 0.15, DARK if top else BLUE)
    w.bar(start, end, y + 3.38, y + 3.5, 0.12, 0.19, STEEL)


def canopy(w, start, end, y, length):
    w.bar(start, end, y + 2.76, y + 2.91, 0, length, (182, 162, 136))
    for x in np.arange(start + 0.04, end - 0.085, 0.53):
        w.bar(x, x + 0.074, y + 2.68, y + 2.99, 0.1, length + 0.09, WOOD, mat=1)
    w.bar(start, end, y + 2.64, y + 2.77, length - 0.06, length + 0.07, DARK)
    for x in np.arange(start + 0.64, end - 0.36, 2.4):
        w.bar(x - 0.21, x + 0.21, y + 2.65, y + 2.74, 0.65, 0.94, WHITE, light=w.m.pane())


def shell(m, inside, q, base):
    zero = FLOORS[0] - base
    for j, w in enumerate(walls(m, q)):
        gate = {0: 8, 4: w.L / 2}.get(j)
        w.bar(0, w.L, zero - 1.24, zero - 0.02, -0.09, 0.07, STEEL)
        for k in range(2):
            fascia(m, w, zero + 3.8 * k, 0, w.L, gate if k == 0 else None)
        if gate is not None:
            inside.gates.append(
                [w.at(gate + u, 0, d)[::2] for u, d in [(-1.5, -1), (1.5, -1), (1.5, 1), (-1.5, 1)]]
            )
            inside.doors.append([*w.at(gate, 0)[::2], *w.normal(gate)])
            for u in [-1.7, 1.7]:
                w.bar(gate + u - 0.125, gate + u + 0.125, zero - 0.52, zero + 3.72, -0.09, 0.22, CREAM)
            # One broad granite step between the ground slab and the approach.
            w.bar(
                gate - 1.61, gate + 1.61, zero - 0.86, zero - 0.155 if j == 4 else zero - 0.22, -0.04, 1.02, STEEL
            )
        if j == 4:
            canopy(w, 0, w.L, zero, 1.68)
        if j == 3:
            canopy(w, 0.07, w.L, zero, 1.52)
        if j == 0:
            canopy(w, gate - 2.28, gate + 2.28, zero, 1.12)
        for u in np.linspace(0.18, w.L - 0.18, 1 + max(1, round(w.L / 5.6))):
            if gate is not None and abs(gate - u) < 1.9:
                continue
            w.bar(u - 0.134, u + 0.134, zero - 0.85, zero + 7.61, -0.05, 0.184, CREAM)
        for a, b in [(0, w.L)] if gate is None else [(0, gate - 1.52), (gate + 1.52, w.L)]:
            if b - a < 0.12:
                continue
            # The glass wall is opaque outside. Its inner skin closes every room.
            for k in range(2):
                v = zero + 3.8 * k
                pts = [w.at(u, h, -0.153) for u, h in [(a, v), (b, v), (b, v + H), (a, v + H)]]
                nx, nz = w.normal(a)
                m.face(pts, CREAM, (-nx, 0, -nz))
        if gate is not None:
            nx, nz = w.normal(gate)
            for k in range(2):
                y = zero + 3.8 * k
                m.face(
                    [
                        w.at(u, h, -0.153)
                        for u, h in [
                            (gate - 1.52, y + (2.72 if k == 0 else 0)),
                            (gate + 1.52, y + (2.72 if k == 0 else 0)),
                            (gate + 1.52, y + H),
                            (gate - 1.52, y + H),
                        ]
                    ],
                    CREAM,
                    (-nx, 0, -nz),
                )
            inside.barrier((8 - 1.54, 0), (8 + 1.54, 0), FLOORS[1], H) if j == 0 else inside.barrier(
                (9.18, 16.75), (12.26, 16.75), FLOORS[1], H
            )
    topq = inside.loops(inside.core.simplify(0.25))[0]
    for j, w in enumerate(walls(m, topq)):
        fascia(m, w, zero + 7.6, 0, w.L, None, True)
        a, b = topq[j], topq[(j + 1) % len(topq)]
        for x, z in np.linspace(a, b, math.ceil(w.L / 0.18) + 1):
            inside.solid(x, z, 0.079, FLOORS[2], FLOORS[2] + H)
        nx, nz = w.normal(0.2)
        m.face(
            [w.at(u, zero + h, -0.142) for u, h in [(0, 7.6), (w.L, 7.6), (w.L, 11.08), (0, 11.08)]],
            (102, 131, 136),
            (-nx, 0, -nz),
            mat=2,
        )
    for p in sh.get_parts(inside.outline - inside.core):
        if p.area > 1:
            inside.slab(p, FLOORS[2] - 0.03, RED)
    # Low hipped sheet roof and mechanical units above the central upper floor.
    ridge = inside.loc(7.7, zero + 13.03, 8.35)
    for a, b in zip(topq, topq[1:] + topq[:1]):
        A, B = [(x, zero + 11.05, z) for x, z in [a, b]]
        m.face([A, B, ridge], RED, (0, 1, 0), mat=1)
        m.pipe(A, ridge, 0.076, 0.076, (119, 56, 48), n=6)
    w = list(walls(m, q))[0]
    for x in [5, 10]:
        w.bar(x - 0.68, x + 0.68, zero + 11.8, zero + 13.21, -7.2, -6.2, STEEL)
        w.bar(x - 0.78, x + 0.78, zero + 13.21, zero + 13.34, -7.29, -6.1, DARK)


def generate(out_root=Path("assets/buildings")):
    W = world.World.__new__(world.World)
    for key in ("meta", "terrain", "props", "buildings", "chunks"):
        with open("data/cache/world/" + key + ".pkl", "rb") as f:
            vars(W).update(pickle.load(f))
    W._load_terrain()
    data = json.loads(Path("data/osm/buildings.json").read_text(encoding="utf8"))
    elem = next(e for e in data["elements"] if e["id"] == OSM)
    raw = [geo.project(p["lat"], p["lon"]) for p in elem["geometry"][:-1]]
    ((_, _, idx, dx, dz, _),) = ultrabld._matches(W, [(OSM, dict(ring=raw))])
    assert dx == dz == 0
    q = list(W.buildings[idx]["ring"])
    assert len(q) == 10
    m = Building(q)
    base = float(W.th_v(*np.array(q).T).mean())
    inside = Arcade(q)
    shell(m, inside, q, base)
    # The half-metre collision bake can merge adjacent nosings into a wall.
    steps = Arcade(q)
    hall = inside.build(steps)
    hall["lighting"] = [*inside.start, *inside.t, [
        [0, 0, 23.1, 8.4], [-.5, 8.4, 15.7, 16.7], [-6.5, 14.7, 5.4, 24.2]]]
    hall["treads"] = inside.treads
    for label, model, freestanding, extras in [
        (SHELL, m, False, dict(noStairs=True, noSkirt=True, gates=inside.gates)),
        ("osm_square_tri_steps", steps, True, dict(noShape=True)),
        ("osm_square_tri_inside", inside, True, dict(inside=True, solids=inside.solids, hall=hall)),
    ]:
        write_ultra_asset(
            model,
            label,
            m.cx,
            m.cz,
            q,
            out_root=out_root,
            freestanding=freestanding,
            extra=extras,
            elevation_mode="absolute" if freestanding else "terrain_mean",
            night_attr="_FIXTURE_ID" if freestanding else "_WINDOW_ID",
            **LABEL,
        )
    print("Doors:", inside.doors)
    for x in [2.2, 4.6]:
        print("Stair", x, [inside.pt(x, z) for z in [1.32, 2.65, 10.25, 11.55]])


if __name__ == "__main__":
    generate()
