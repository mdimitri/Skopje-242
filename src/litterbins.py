"""Litter bins on the pavements and footpaths of the whole city, on top of the plain ones baked into the world.

They are ordinary light collision points (World.pgrid), so cars, kicks, blasts and other players break them through
World.break_point, which tells `LitterBins.knock`: the bin leaves its place and tumbles as one of Chaos.bins."""
import math
import random
import time

import numpy as np
import shapely as sh

import startcache

RADIUS, HEIGHT = 0.26, 1.05       # (0.25 is the baked bins' radius, by which dogs.py finds them)
STREETS = ("primary", "secondary", "tertiary", "residential", "living_street", "unclassified", "service")
PATHS = ("footway", "pedestrian", "path", "cycleway")
SPACING, APART = (32.0, 55.0), 20.0   # metres between two bins of a street, and between any two
SEE, CELL = 90.0, 48.0
STYLES = 3
SPILLS = 40


def make_sites(w):
    """-> [(x, y, style, yaw)]: the same in every game on this world (multiplayer sends only the position)."""
    grid = {}

    def crowd(x, y, r):
        n = int(r // APART) + 1
        cx, cy = int(x // APART), int(y // APART)
        return any((x - a) ** 2 + (y - b) ** 2 < r * r for i in range(cx - n, cx + n + 1) for j in range(cy - n, cy + n + 1)
                   for a, b in grid.get((i, j), ()))

    def add(x, y):
        grid.setdefault((int(x // APART), int(y // APART)), []).append((x, y))

    lines = [sh.LineString(e["pts"]) for e in w.edges]
    half = np.array([0.0 if e["bridge"] or e.get("tunnel") else e["w"] / 2 + 0.3 for e in w.edges])
    tree = sh.STRtree(lines)

    def blocked(x, y):
        """On another road or path, or against a wall."""
        p = sh.Point(x, y)
        near = tree.query(p, predicate="dwithin", distance=12.0)
        return (len(lots.query(p, predicate="dwithin", distance=0.8)) > 0 or any(sh.distance(p, lines[i]) < half[i] for i in near)
                or any(sh.distance(p, sh.LineString((wall[:2], wall[2:4]))) < 0.6 for wall in w.edges_near(x, y, 0.6)))

    for p in w.posts:
        if abs(p[2] - 0.25) < 0.005:
            add(p[0], p[1])
    solid = {}                                                   # parked cars and waste containers
    for q in [*w.parked, *((s["x"], s["y"]) for s in w.garbage_sites)]:
        solid.setdefault((int(q[0] // 4), int(q[1] // 4)), []).append((q[0], q[1]))
    sites, lots = [], []                                         # the courtyards have theirs between the benches
    for kind, lot, corner, along in getattr(w, "_yard_stops", ()):
        lots.append(sh.from_wkb(lot))
        if kind in ("bin", "bench pair"):
            front = np.array([along[1], -along[0]])
            x, y = map(float, corner + (along * 0.25 + front * 0.25 if kind == "bin" else along * 2.1 + front * 0.3))
            add(x, y)
            sites.append((x, y, 0 if kind == "bin" else 2, math.atan2(along[1], along[0])))
    lots = sh.STRtree(lots)
    for ei, e in enumerate(w.edges):
        cls = e["cls"].replace("_link", "")
        if e["bridge"] or e.get("tunnel") or e.get("worn") or e["len"] < 24 or not e["walk"]:
            continue
        street = e["drive"] and cls in STREETS
        if not street and (e["drive"] or cls not in PATHS):
            continue
        r = random.Random(242 * 100003 + ei)
        s = r.uniform(9.0, SPACING[1] * 0.6)
        style = r.choice((0, 0, 0, 1, 2)) if street else r.choice((0, 0, 1, 2, 2))
        side = r.choice((1, -1))
        while s < e["len"] - 9.0:
            x, y, dx, dy = w.edge_point(e, s)
            s += r.uniform(*SPACING)
            side = -side
            for sd in (side, -side):
                off = e["w"] / 2 + (0.6 if street else 0.8)
                px, py = x + dy * sd * off, y - dx * sd * off
                if (crowd(px, py, APART) or w.kerb(px, py) != street or w.surface(px, py) == 1 or blocked(px, py)
                        or w.on_zebra(px, py) or w.on_island(px, py) or w.wet(px, py, w.th(px, py))):
                    continue
                if any(math.hypot(q[0] - px, q[1] - py) < q[2] + 0.75 for q in w.points_near(px, py, 1.6)):
                    continue
                if any((a - px) ** 2 + (b - py) ** 2 < 9.0 for i in (-1, 0, 1) for j in (-1, 0, 1)
                       for a, b in solid.get((int(px // 4) + i, int(py // 4) + j), ())):
                    continue
                add(px, py)
                sites.append((px, py, style, math.atan2(dy, dx) + (0.0 if sd > 0 else math.pi)))
                break
    return sites[::2]  # Thin before collision and knock-over registration.


def model_arrays(style):
    """(positions, colours, material family) of one bin, its foot at the origin."""
    pos, col = [], []

    def lathe(x, z, profile, color, sides=12):
        for (r0, y0), (r1, y1) in zip(profile, profile[1:]):
            up = (r0 - r1) / (math.hypot(r1 - r0, y1 - y0) or 1.0)
            for i in range(sides):
                a, b = 2 * math.pi * i / sides, 2 * math.pi * (i + 1) / sides
                p = [(x + math.cos(t) * r, y, z + math.sin(t) * r) for t, r, y in ((a, r0, y0), (b, r0, y0), (b, r1, y1), (a, r1, y1))]
                k = 0.8 + 0.2 * up + 0.12 * math.cos((a + b) / 2 + 0.8)
                pos.extend((p[0], p[1], p[2], p[0], p[2], p[3]))
                col.extend([(*(min(255, c * k) for c in color), 255)] * 6)

    if style == 0:                                               # green sheet-metal bin hung on a pole
        green, dark = (34, 92, 58), (22, 26, 24)
        lathe(-.12, 0, ((.035, 0), (.035, 1.0), (0, 1.03)), (70, 76, 74), 8)
        lathe(.08, 0, ((0, .34), (.13, .34), (.165, .82), (.18, .83), (.18, .85), (.15, .85), (.14, .76), (0, .76)), green)
        lathe(.08, 0, ((0, .77), (.139, .77)), dark)
        lathe(.08, 0, ((.17, .94), (.17, .96), (.06, 1.02), (0, 1.02)), green)
        for dz in (-.13, .13):
            lathe(.08, dz, ((.012, .84), (.012, .96)), green, 4)
        family = "metal"
    elif style == 1:                                             # washed-concrete drum with a steel insert
        lathe(0, 0, ((.2, 0), (.24, .05), (.26, .72), (.24, .78), (.17, .78), (.17, .7), (0, .7)), (158, 150, 136), 14)
        lathe(0, 0, ((0, .71), (.168, .71)), (30, 32, 32), 14)
        family = "concrete"
    else:                                                        # steel drum with upright slats
        lathe(0, 0, ((.05, 0), (.05, .16)), (52, 56, 60), 8)
        lathe(0, 0, ((0, .14), (.18, .14), (.18, .8), (0, .8)), (44, 48, 52))
        for i in range(12):
            t = 2 * math.pi * i / 12
            lathe(.2 * math.cos(t), .2 * math.sin(t), ((.026, .14), (.026, .84), (0, .85)), (112, 72, 42), 5)
        lathe(0, 0, ((.225, .84), (.225, .88), (.16, .88), (.15, .81)), (60, 64, 68))
        family = "metal"
    return np.array(pos, np.float32), np.array(col).astype(np.uint8), family


def spill_arrays(w, x, y, dx, dy):
    """(positions, colours) of the rubbish around (x, y): crumpled paper, cans, bottles, a banana peel and a torn bag."""
    rng, pos, col = random.Random(int(x * 37 + y * 91)), [], []
    g0 = w.ground_y(x, y)

    def put(points, faces, color, px, py):
        """Convex or flat piece: triangles seen from both sides, shaded by their slope."""
        q = np.array(points, np.float32)
        q = q @ np.array(((math.cos(a := rng.uniform(0, 6.28)), 0, math.sin(a)), (0, 1, 0), (-math.sin(a), 0, math.cos(a))), np.float32)
        q += (px, w.ground_y(x + px, y + py) - g0 + 0.012, py)
        for f in faces:
            t = q[list(f)]
            n = np.cross(t[1] - t[0], t[2] - t[0])
            k = 0.72 + 0.28 * abs(n[1]) / (float(np.linalg.norm(n)) or 1.0)
            pos.extend((*t, *t[::-1]))
            col.extend([(*(min(255, c * k) for c in color), 255)] * 6)

    def tube(profile, color, px, py, sides=7):
        """A can or bottle lying on its side: (radius, distance along it) pairs."""
        r = max(p[0] for p in profile)
        ring = [(s, r + math.sin(t) * p, math.cos(t) * p) for p, s in profile for t in (2 * math.pi * i / sides for i in range(sides))]
        put(ring, [f for k in range(len(profile) - 1) for i in range(sides) for j in ((i + 1) % sides,)
                   for f in ((k * sides + i, k * sides + j, (k + 1) * sides + j), (k * sides + i, (k + 1) * sides + j, (k + 1) * sides + i))],
            color, px, py)

    def sheet(s, h, color, px, py):
        p = [((i - 1) * s * rng.uniform(0.7, 1.2), rng.uniform(0, h), (j - 1) * s * rng.uniform(0.7, 1.2)) for i in range(3) for j in range(3)]
        put(p, [f for i in (0, 1) for j in (0, 1) for f in ((3 * i + j, 3 * i + j + 1, 3 * i + j + 4), (3 * i + j, 3 * i + j + 4, 3 * i + j + 3))],
            color, px, py)

    for i in range(26):
        d, side = 0.25 + 1.9 * rng.random() ** 1.4, rng.gauss(0, 0.45)
        px, py = dx * d - dy * side, dy * d + dx * side
        k = i % 13
        if k < 6:
            sheet(rng.uniform(0.05, 0.11), 0.05, rng.choice(((228, 224, 212), (214, 206, 186), (170, 140, 100), (196, 60, 48), (70, 120, 170))), px, py)
        elif k < 9:
            tube(((0, 0), (0.033, 0.004), (0.033, 0.112), (0, 0.116)), rng.choice(((190, 34, 32), (190, 194, 198), (36, 110, 60), (210, 160, 40))), px, py)
        elif k < 11:
            tube(((0, 0), (0.034, 0.005), (0.036, 0.15), (0.013, 0.2), (0.014, 0.225), (0, 0.23)), rng.choice(((130, 170, 190), (60, 96, 50), (110, 70, 36))), px, py)
        elif k == 11:
            sheet(0.07, 0.03, (206, 176, 50), px, py)
        else:
            sheet(0.2, 0.16, rng.choice(((34, 36, 42), (226, 228, 230))), px * 0.5, py * 0.5)
    return np.array(pos, np.float32), np.array(col).astype(np.uint8)


class LitterBins:
    def __init__(self, sim):
        self.sim, w = sim, sim.w
        if getattr(w, "litter_sites", None) is None:
            w.litter_sites = startcache.cached(w, "litterbins", (make_sites, STREETS, PATHS, SPACING, (APART,)), lambda: make_sites(w),
                                               getattr(w, "_yard_signature", None))
            for x, y, *_ in w.litter_sites:
                g = w.th(x, y)
                w.pgrid.setdefault((int(x // w.cg), int(y // w.cg)), []).append((x, y, RADIUS, g - 0.4, g + HEIGHT))
        self.style = {(s[0], s[1]): s for s in w.litter_sites}
        for b in w.broken:                                       # knocked over earlier on this world
            self.style.pop((b[0], b[1]), None)
        self.cells = {}
        for s in self.style.values():
            self.cells.setdefault((int(s[0] // CELL), int(s[1] // CELL)), []).append(s)
        self.trash = []
        w.litter = self

    def knock(self, x, y, vx, vy):
        """World.break_point: the bin at (x, y) was hit at (vx, vy) m/s.  -> True when it is one of ours."""
        s = self.style.pop((x, y), None)
        if s is None:
            return False
        self.cells[int(x // CELL), int(y // CELL)].remove(s)
        k = math.hypot(vx, vy)
        sp = min(max(k * 0.9, 3.0), 16.0) / (k or 1.0)
        rng, g = self.sim.chaos.rng, self.sim.w.ground_y(x, y)
        bins = self.sim.chaos.bins
        bins.append([x, y, g + HEIGHT / 2, vx * sp, vy * sp, 2.0 + k * sp * 0.25, 0.0, rng.uniform(250, 500), 0.5, 0.44, None,
                     34.0, s[2], math.atan2(vy, vx)])
        if len(bins) > 40:
            bins.pop(0)
        return True

    def spill(self, x, y, dx, dy):
        """The rubbish of a broken bin lies on the ground, strewn towards (dx, dy), until SPILLS newer ones replace it."""
        self.trash.append((x, y, self.sim.w.ground_y(x, y), time.monotonic(), spill_arrays(self.sim.w, x, y, dx, dy)))
        del self.trash[:-SPILLS]
        self.sim.ev("litter_spill", x=x, y=y)

    def near(self, x, y, r=SEE):
        for i in range(int((x - r) // CELL), int((x + r) // CELL) + 1):
            for j in range(int((y - r) // CELL), int((y + r) // CELL) + 1):
                for s in self.cells.get((i, j), ()):
                    if (s[0] - x) ** 2 + (s[1] - y) ** 2 < r * r:
                        yield s
