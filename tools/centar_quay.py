"""The embankment of the Vardar in Centar: promenade, balustrade, straight stone wall, lower walk, stone edge.

The wall runs WALL metres from the water on both banks. The manifest's `bank` tells src/paving.py how the terrain lies on its
two sides, so ground, collision and picture follow one line; `decks` are the coping and the stairs down along the wall.
Build it before centar_ground.py and everything that stands on it, and once more after centar_ships.py (gaps for the gangways).

    python tools/centar_quay.py [--world data/cache/world]
"""
import json
import math
import random
import sys

import numpy as np
import shapely as sh

import centar_ground as ground
import centar_river as river
from centar_river import ASHLAR, COPING, Part, balustrade, resample  # (also puts src on the path)
import paving

NAME = "osm_square_0_quay"                                  # applied before the other parts of the square
WALL, SHORE = 8.2, 1.6                                      # m from the water: the wall, the lower walk
FACE, BACK = -1.15, 1.7                                     # the coping, across the wall line (+ = land)
CENTRE, HALF = .35, 1.35                                    # and the strip of it people walk on
ENDS = {"north": [((360, -79), (1, 1.05)), ((768, 185), (-1, -.36))], "south": [((412, 97), (.8, .6)), ((752, 252), (-1, -.36))]}   # x, z, way in
STAIRS = {"north": [(401, -35), (459, 25), (566, 105), (716, 164)], "south": [(503, 149), (612, 195), (690, 227)]}
EDGE = -6.1                                                 # the kerb of the lower walk
RISE, TREAD, WIDE = .15, .3, 2.1
W = None


def parts(g, least=1.):
    return ground.polygons(g, least)


def section():
    """-> water, {bank: (upper, low)}"""
    ground.W, ground.REGION = W, sh.box(290, -150, 800, 330)
    water = ground.cells([1])
    water = max(parts(water.buffer(8).buffer(-16).buffer(8)), key=lambda p: p.area)
    face = water.buffer(WALL).simplify(.3)
    old = (ground.cells([2, 3, 4, 5]) | face.buffer(4)).buffer(6).buffer(-6)
    strip = (face - water) & sh.box(305, -135, 785, 300)
    out = {}
    for bank, near in (("north", (560, 100)), ("south", (600, 190))):
        side = min(parts(strip), key=lambda p: p.distance(sh.Point(near)))
        area = side.buffer(24) - water
        for (x, z), (dx, dz) in ENDS[bank]:
            k = math.hypot(dx, dz)
            dx, dz = dx / k, dz / k
            area &= sh.Polygon([(x - dz * 400, z + dx * 400), (x + dz * 400, z - dx * 400), (x + dz * 400 + dx * 900, z - dx * 400 + dz * 900), (x - dz * 400 + dx * 900, z + dx * 400 + dz * 900)])
        area = max(parts(area & side.buffer(24)), key=lambda p: p.area)
        upper = max(parts(((old - face) & area).buffer(-1).buffer(1)), key=lambda p: p.area)
        out[bank] = sh.make_valid(upper.simplify(.2)), sh.make_valid(((face - water.buffer(SHORE)) & area).simplify(.2))
    return water, out


def wall_line(upper, low):
    """The part of the promenade's outline under which the ground falls away, with the land on its left."""
    ring = np.asarray(sh.orient_polygons(max(parts(upper), key=lambda p: p.area)).exterior.coords)       # (land on the left hand of the way round)
    pts = resample(ring, .5)[:-1]
    t = np.roll(pts, -1, 0) - np.roll(pts, 1, 0)
    t /= np.hypot(*t.T)[:, None]
    q = pts + np.column_stack((t[:, 1], -t[:, 0])) * 1.6
    if sh.contains_xy(upper, *q.T).mean() > .5:
        raise SystemExit("the outline runs the wrong way")
    falls = sh.contains_xy(low.buffer(.3), *q.T) | (W.quay_cut_v(*q.T) < -.5)
    n = len(pts)
    start = next(i for i in range(n) if not falls[i - 8:i].any() and not falls[i]) if not falls.all() else 0
    order = [(start + i) % n for i in range(n)]
    on = np.flatnonzero(falls[order])
    runs = np.split(on, np.flatnonzero(np.diff(on) > 8) + 1)
    best = max(runs, key=len)
    return resample(np.asarray(sh.LineString(pts[order][best[0]:best[-1] + 1]).simplify(.15).coords), 1.5)


class Line:
    """A wall line by distance along it (u) and across it (s, + = land)."""

    def __init__(self, pts):
        self.pts = pts
        self.u = np.r_[0, np.cumsum(np.hypot(*np.diff(pts, axis=0).T))]
        self.L = self.u[-1]
        t = np.gradient(pts, axis=0)
        t = np.column_stack([np.convolve(np.pad(c, 3, "edge"), np.hanning(9)[1:-1], "valid") for c in (t / np.hypot(*t.T)[:, None]).T])
        self.t = t / np.hypot(*t.T)[:, None]                # (even, or the edge at the water folds over in the bends)

    def at(self, u, s=0.):
        x, z, tx, tz = (np.interp(u, self.u, c) for c in (*self.pts.T, *self.t.T))
        k = math.hypot(tx, tz)
        return x - tz / k * s, z + tx / k * s

    def locate(self, x, z):
        return sh.LineString(self.pts).project(sh.Point(x, z))


def stands(deck):
    """A bridge of the map that an Ultra bridge replaces."""
    x, z = np.mean(deck["pts"], 0)
    return 380 < x < 720 and -40 < z < 240


def crossings():
    """Outlines of the bridges and gangways that end on the promenade."""
    out = [sh.LineString([(352.6, 93.6), (514.5, -52.8)]).buffer(3.6, cap_style="flat")]
    for path in sorted((river.ROOT / "assets/buildings").glob("osm_square_*/manifest.json")):
        if path.parent.name == NAME:
            continue
        a, = json.loads(path.read_text(encoding="utf-8"))
        for deck in [a["deck"], *a.get("decks", [])] if "deck" in a else a.get("decks", []):
            d = np.array(deck)
            out.append(sh.LineString(d[:, :2]).buffer(float(d[[0, -1], 3].max()) + .25, cap_style="flat"))
    for d in W.decks:
        line = sh.LineString(d["pts"])
        if line.intersects(sh.box(330, -130, 370, -50)) or line.intersects(sh.box(735, 170, 790, 270)):
            out.append(line.buffer(d["hw"] + 1., cap_style="flat"))
    return sh.union_all(out)


def runs_of(ok):
    i = np.flatnonzero(ok)
    return [r for r in np.split(i, np.flatnonzero(np.diff(i) > 1) + 1) if len(r) > 3]


def build_bank(m, bank, line, cross, rng):
    top = lambda u: W.ground_y(*line.at(u, BACK - .1)) + .05
    foot = lambda u: min(W.th(*line.at(u, s)) for s in (-1.7, -2.4))
    us = np.linspace(0, line.L, max(2, round(line.L / 1.5)) + 1)
    y = np.array([top(u) for u in us])
    y = np.convolve(np.pad(y, 2, "edge"), np.ones(5) / 5, "valid")
    level = lambda u: float(np.interp(u, us, y))
    P = lambda u, s, h: (*np.insert(line.at(u, s), 1, h),)
    out = lambda u: (lambda a, b: (a[0] - b[0], 0, a[1] - b[1]))(line.at(u, -1), line.at(u, 0))
    # stone facing in courses, plinth and coping
    for i, (a, b) in enumerate(zip(us, us[1:])):
        lo, y0, y1 = min(foot(a), foot(b)) - .5, level(a), level(b)
        rows = max(1, round((min(y0, y1) - lo) / .55))
        for r in range(rows):
            for p, q in ((a, (a + b) / 2), ((a + b) / 2, b)) if r % 2 else ((a, b),):
                yp, yq = level(p), level(q)
                k = rng.uniform(.8, .98)
                m.face([P(p, FACE, lo + (yp - lo) * r / rows), P(q, FACE, lo + (yq - lo) * r / rows), P(q, FACE, lo + (yq - lo) * (r + 1) / rows),
                        P(p, FACE, lo + (yp - lo) * (r + 1) / rows)], tuple(int(c * k) for c in ASHLAR[(i + r) % 2 + 1]), out((p + q) / 2))
        for s0, s1, d0, d1, face in ((FACE - .18, BACK, 0, 0, (0, 1, 0)), (FACE - .18, FACE - .18, -.24, 0, out(a)), (FACE - .18, FACE, -.24, -.24, (0, -1, 0)),
                                     (BACK, BACK, -.4, 0, tuple(-c for c in out(a)))):
            quad = [P(a, s0, y0 + d0), P(b, s0, y1 + d0), P(b, s1, y1 + d1), P(a, s1, y0 + d1)]
            m.face(quad, (206, 200, 188) if i % 6 else (186, 180, 168), face)
    # kerb of the lower walk and the pale stone slope into the water
    low = np.convolve(np.pad([W.ground_y(*line.at(u, -4.)) for u in us], 3, "edge"), np.ones(7) / 7, "valid") + .06
    for i, (a, b, y0, y1) in enumerate(zip(us, us[1:], low, low[1:])):
        k = rng.uniform(.94, 1.03)
        pale = tuple(int(c * k) for c in (204, 198, 186))
        for r, (s0, s1) in enumerate(((FACE, -2.8), (-2.8, -4.4), (-4.4, EDGE))):       # its slabs
            k = rng.uniform(.93, 1.02)
            m.face([P(a, s0, y0), P(b, s0, y1), P(b, s1, y1), P(a, s1, y0)], tuple(int(c * k) for c in (184, 178, 167)), (0, 1, 0))
        for (s0, d0), (s1, d1), col, face in (((EDGE, .08), (EDGE - .5, .08), (206, 197, 180) if i % 4 else (194, 185, 168), (0, 1, 0)), ((EDGE, -.1), (EDGE, .08), (196, 187, 170), tuple(-c for c in out(a))),
                                              ((EDGE - .5, .08), (EDGE - .5, -.16), (196, 187, 170), out(a)), ((EDGE - .5, -.16), (EDGE - 3., -1.75), pale, (out(a)[0], .7, out(a)[2]))):
            m.face([P(a, s0, y0 + d0), P(b, s0, y1 + d0), P(b, s1, y1 + d1), P(a, s1, y0 + d1)], col, face)
    for u in np.arange(0, line.L, .5):
        x, z = line.at(u, FACE + .12)
        m.solid(x, z, .3, foot(u) - 1, level(u) - .3)
    decks = [[(*line.at(u, CENTRE), level(u), HALF) for u in us]]
    # stairs down along the wall
    gates = []
    for x, z in STAIRS[bank]:
        u0 = line.locate(x, z)
        h, end = level(u0), u0
        for _ in range(4):
            n = max(1, math.ceil((h - foot(end)) / RISE))
            end = u0 + 1.1 + n * TREAD
        low = foot(end) + .03
        n = max(1, round((h - low) / RISE))
        rise, s0, s1 = (h - low) / n, FACE, FACE - WIDE
        base = min(foot(u) for u in np.linspace(u0 - 1.1, end, 12)) - .4
        treads = [(u0 - 1.1, u0 + 1.1, h)] + [(u0 + 1.1 + TREAD * k, u0 + 1.1 + TREAD * (k + 1), h - rise * (k + 1)) for k in range(n - 1)]
        for k, (a, b, t) in enumerate(treads):
            col = (206, 200, 188) if k % 2 else (196, 190, 178)
            m.face([P(a, s0, t), P(b, s0, t), P(b, s1 + .1, t), P(a, s1 + .1, t)], col, (0, 1, 0))
            m.face([P(a, s1, base), P(b, s1, base), P(b, s1, t), P(a, s1, t)], ASHLAR[1], out(a))
            down = np.subtract(P(b, s1, 0), P(a, s1, 0))
            m.face([P(b, s0, t - rise - .02), P(b, s1, t - rise - .02), P(b, s1, t), P(b, s0, t)], (168, 163, 153), down)
            if k == 0:
                m.face([P(a, s0, base), P(a, s1, base), P(a, s1, t), P(a, s0, t)], ASHLAR[2], -down)
        slope = lambda u: h if u < u0 + 1.1 else max(low, h - (u - u0 - 1.1) / TREAD * rise)
        mid = (s0 + s1) / 2
        decks.append([(*line.at(u, mid), slope(u), WIDE / 2 + .12) for u in (u0 - 1.1, u0 + 1.1, *np.linspace(u0 + 1.1, end, 5)[1:])])
        rail = [(u, s1 + .16) for u in np.arange(end - .4, u0 - .95, -.5)] + [(u0 - .94, s) for s in (s1 + .16, mid - .1, mid + .5, s0 - .1)]
        st = [(p := line.at(*q), slope(q[0])) for q in rail]
        for (p, h0), (q, h1) in zip(st, st[1:]):            # stone parapet
            d = np.subtract(q, p)
            if (k := math.hypot(*d)) < .05:
                continue
            nx, nz = -d[1] / k, d[0] / k
            m.sweep([(p[0], h0, p[1], nx, nz), (q[0], h1, q[1], nx, nz)], [(-.15, -.3), (.15, -.3), (.15, .82), (-.15, .82)], ASHLAR[1])
            m.sweep([(p[0], h0, p[1], nx, nz), (q[0], h1, q[1], nx, nz)], [(-.2, .82), (.2, .82), (.2, .94), (-.2, .94)], COPING)
            m.solid(*p, .2, h0 - .3, h0 + 1.)
        for u in np.arange(u0 - .6, end, .7):               # the block under the treads
            m.solid(*line.at(u, mid), .85, base, slope(u + 1.4) - .05)
        gates.append((u0 - .95, u0 + .95))
    # balustrade (north) or low stone wall (south), open at stairs, bridges and gangways
    fine = np.arange(.3, line.L - .3, .3)
    rail = lambda u: line.at(u, -.72)
    open_ = np.array([cross.distance(sh.Point(*rail(u))) < .15 or any(a - .15 < u < b + .15 for a, b in gates) for u in fine])
    height = lambda x, z: level(line.locate(x, z))
    for run in runs_of(~open_):
        pts = resample([rail(fine[i]) for i in run], .5)
        if bank == "north":
            balustrade(m, pts, height, 4.8)
        else:
            st = river.stations(resample(pts, 1.5), height)
            m.sweep(st, [(-.2, -.1), (.2, -.1), (.2, .72), (-.2, .72)], ASHLAR[2])
            m.sweep(st, [(-.27, .72), (.27, .72), (.27, .86), (-.27, .86)], COPING)
            for x, z in resample(pts, river.STEP):
                m.solid(x, z, .3, height(x, z) - .3, height(x, z) + .95)
    # lamps and benches along the promenade, benches on the walk below
    busy = cross.buffer(1.5)
    for i, u in enumerate(np.arange(8, line.L - 6, 12.)):
        if any(a - 2 < u < b + 2 for a, b in gates):
            continue
        yaw = math.atan2(*np.subtract(line.at(u + .5), line.at(u - .5))[::-1])
        for s, thing, r in ((1.0, "lamp" if i % 2 else "bench", .8), (-2.2, "low", .9)):
            x, z = line.at(u, s)
            if busy.contains(sh.Point(x, z)):
                continue
            if thing == "lamp":
                river.lamp(m, x, level(u), z, yaw + math.pi / 4)
                m.solid(x, z, .22, level(u) - .2, level(u) + 4.5)
            elif thing == "bench" or i % 3 == 0 and not any(a - 3 < u < b + 14 for a, b in gates):
                river.bench(m, x, z, yaw + math.pi, level(u) if s > 0 else None)
    return decks


def main():
    global W
    import os
    os.environ["SK242_ULTRA_BLD"] = "0"
    path = sys.argv[sys.argv.index("--world") + 1] if "--world" in sys.argv else river.ROOT / "data" / "cache" / "world"
    import world
    W = river.W = world.World(str(path))
    water, banks = section()
    lines = {k: Line(wall_line(*v)) for k, v in banks.items()}
    coords = lambda g: [[[[round(a, 2) for a in q] for q in r.coords] for r in (p.exterior, *p.interiors)] for p in parts(g)]
    bank = {"upper": sum((coords(u) for u, _ in banks.values()), []), "low": sum((coords(w) for _, w in banks.values()), []),
            "walls": [[[round(a, 2) for a in q] for q in n.pts.tolist()] for n in lines.values()]}
    area = sh.union_all([g for v in banks.values() for g in v]).buffer(1.5) - sh.union_all(
        [sh.LineString(d["pts"]).buffer(d["hw"] + 2.5) for d in W.decks if sh.box(330, -130, 790, 270).intersects(sh.LineString(d["pts"])) and not stands(d)])
    clear = [[[round(a, 1) for a in q] for q in p.simplify(.4).exterior.coords] for p in parts(area)]
    bank["clear"] = clear                                   # where the map's own furniture goes
    paving.embank(W, [{"bank": bank}])
    m, rng, cross, decks = Part(560., 80.), random.Random(5), crossings(), []
    for k, line in lines.items():
        decks += build_bank(m, k, line, cross, rng)
        print(k, f"{line.L:.0f} m of wall")
    m.write(NAME, [(340, -100), (770, -100), (770, 255), (340, 255)], "Вардарски кеј", bank=bank,
            decks=[[[round(float(v), 2) for v in p] for p in d] for d in decks],
            hide=[{"ring": r, "above": -9.} for r in clear])


if __name__ == "__main__":
    main()
