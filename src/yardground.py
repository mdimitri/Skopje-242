"""Open ground between apartment blocks: slab promenades along the footpaths, trees and patchy lawns.

courtyards.prepare works the layout out once per world, a chunk at a time, on its loading workers.  Everything is picked
from world coordinates, so neighbouring chunks agree.  Coordinates are (east, south), as in courtyards.py."""
import math
import os
import pickle
import random
from pathlib import Path
import zlib

import numpy as np
import shapely as sh
from shapely.geometry.polygon import orient

import treegen
import yardart

REACH = 30.0                    # metres from a block that count as its grounds
SLAB = 20                       # pavement height in centimetres, the same as the footpaths of the road builder
TREE_CELL = 8.5
CONIFERS = {"spruce", "bluespruce", "cedar", "atlascedar", "blackpine", "cypress"}
BROAD = {"linden", "plane", "birch", "maple", "norwaymaple", "ash", "chestnut", "cherry", "crabapple", "sophora", "hackberry"}


PROMENADE = ("bench", "bench pair", "hedge wall", "planter", "bin", "cypresses", "cube seats")
WEIGHTS = (30, 14, 22, 12, 9, 7, 6)
SIZES = {"bench": (1.9, .7), "bench pair": (4.2, .7), "hedge wall": (4.4, .5), "planter": (1.5, 1.5), "bin": (.5, .5),
         "cypresses": (4.4, .8), "cube seats": (2.6, .55)}


def blocks(w):
    """Search tree of the apartment blocks (three floors and up)."""
    if not hasattr(w, "_yard_blocks"):
        w._yard_blocks = sh.STRtree([sh.Polygon(b["ring"]).buffer(0) for b in w.buildings
                                     if b["h"] >= 9 and 180 <= b["area"] <= 6000])
    return w._yard_blocks


def near_blocks(w, box, reach=REACH):
    tree = blocks(w)
    return tree.geometries[tree.query(box, predicate="dwithin", distance=reach)]


def _hash(ix, iz, salt):
    h = (ix * 73856093) ^ (iz * 19349663) ^ (salt * 83492791)
    h &= 0xffffffff
    h = (h ^ (h >> 13)) * 1274126177 & 0xffffffff
    return ((h ^ (h >> 16)) & 0xffff) / 65535


def noise(x, z, size, salt):
    """Smooth value noise in 0..1 with features of `size` metres."""
    x, z = np.asarray(x) / size, np.asarray(z) / size
    ix, iz = np.floor(x).astype(np.int64), np.floor(z).astype(np.int64)
    u, v = x - ix, z - iz
    u, v = u * u * (3 - 2 * u), v * v * (3 - 2 * v)
    a, b, c, d = (_hash(ix + i, iz + j, salt) for j in (0, 1) for i in (0, 1))
    return (a + (b - a) * u) * (1 - v) + (c + (d - c) * u) * v


def wear(x, z):
    """0 sound .. 1 neglected paving: some stretches are good, others are not.  gl3d.OBJECT_FS computes the same."""
    return np.clip((.6 * noise(x, z, 17., 31) + .4 * noise(x, z, 5., 32) - .28) / .44, 0, 1)


def sink(x, z, e, k):
    """How far worn paving has sunk (m), `e` metres from its edge."""
    return (.035 * noise(x, z, 2.6, 33) + .055 * np.clip(1 - e / .5, 0, 1) * noise(x, z, 1.4, 34)) * (.35 + .65 * k)


def footpaths(w, key, bounds):
    ids = sorted({j for c in _near(w, bounds) for j, _ in c.get("r", [])})
    for j in ids:
        r = w.roads[j]
        if (r["cls"] in ("footway", "pedestrian", "path") and r["walk"] and not r["drive"] and not r["bridge"]
                and not r.get("tunnel") and not r.get("worn") and not r.get("layer")):
            yield j, r


def _near(w, bounds):
    import courtyards
    return courtyards.nearby(w, bounds)


def layout(w, key):
    """(slabs as WKB, tree rows, furniture as (kind, lot, corner, direction)) of one chunk."""
    import courtyards
    x, z = (k * w.chunk for k in key)
    box = sh.box(x, z, x + w.chunk, z + w.chunk)
    homes = near_blocks(w, box)
    if not len(homes):
        return [], [], []
    grounds = sh.union_all(sh.buffer(homes, REACH, quad_segs=4))
    hard = courtyards.obstacles(w, None, box, 6, paths=True)
    ids = sorted({j for c in _near(w, box.buffer(6).bounds) for j in c.get("b", [])})
    # Garden walls and hedges need this much room in front of every house.
    walls = sh.union_all([courtyards.footprint(w, j).buffer(3.6, quad_segs=2) for j in ids]) if ids else sh.Polygon()
    ti = np.array(sorted({j for c in _near(w, box.bounds) for j in c.get("t", [])}), int)
    old = w.trees[ti[w.tree_keep[ti]]] if len(ti) else w.trees[:0]

    strips, ribbons = [], []
    for j, r in footpaths(w, key, box.buffer(8).bounds):
        line = sh.LineString(r["pts"])
        ribbons.append(line.buffer(r["w"] / 2 - .12, cap_style="flat", quad_segs=2))
        near = line.intersection(grounds)
        if near.length > 6:
            strips.append(near.buffer(r["w"] / 2 + (1.3, 1.8, 2.4, 2.9)[j * 7 % 4], cap_style="flat", join_style="mitre", mitre_limit=1.6))
    slabs = []
    if strips:
        area = sh.union_all(strips).intersection(box.buffer(3)).difference(walls)
        cut = hard.geometries[hard.query(area, predicate="intersects")]
        # Do not cut the slabs around lamp posts and trunks here: only big things interrupt them.
        area = area.difference(sh.union_all([g for g in cut if g.area > 1.2 or g.length > 9]).buffer(.15, quad_segs=1))
        area = area.buffer(-.55, join_style="mitre").buffer(.55, join_style="mitre").intersection(box)
        if len(old):
            area = area.difference(sh.union_all([sh.box(a - .7, b - .7, a + .7, b + .7) for a, b in old[:, :2]]))
        pavement = sh.union_all(list(courtyards.street_cells(w, box.buffer(3).bounds, pavement=True)))
        # Only paths the road builder raised have a surface of their own: the slabs run over the others.
        paths = sh.union_all(ribbons).intersection(pavement.buffer(.5, join_style="mitre"))
        # The raised cells follow a path only to half a metre, so ignore them along it, but keep whole pavements beside it.
        other = pavement.difference(paths.buffer(.8, quad_segs=2)).buffer(-.3, join_style="mitre")
        other = other.buffer(1.3, join_style="mitre").intersection(pavement.buffer(-.2, join_style="mitre"))
        area = area.difference(paths).difference(other)
        slabs = [p for p in courtyards.parts(area) if p.area > 4 and p.area / p.length > .3]
    paved = sh.union_all(slabs + ribbons)
    furniture = [(kind, sh.to_wkb(lot), corner, along) for _, kind, lot, corner, along in stops(w, key, slabs)]
    return [sh.to_wkb(p) for p in slabs], _trees(w, key, homes, walls, hard, paved, old), furniture


def _trees(w, key, homes, walls, hard, paved, old):
    x, z = (k * w.chunk for k in key)
    n = range(int(x // TREE_CELL), int((x + w.chunk) // TREE_CELL) + 1), range(int(z // TREE_CELL), int((z + w.chunk) // TREE_CELL) + 1)
    rows = []
    shape = sh.union_all(homes)
    sh.prepare(paved)
    for i in n[0]:
        for j in n[1]:
            rng = random.Random(i * 100003 + j * 541 + 77)
            a, b = (i + .5 + rng.uniform(-.24, .24)) * TREE_CELL, (j + .5 + rng.uniform(-.24, .24)) * TREE_CELL
            roll, bush = rng.random(), rng.random()
            if math.floor(a / w.chunk) != key[0] or math.floor(b / w.chunk) != key[1]:
                continue
            grove = float(noise(a, b, 24, 5))                       # clearings stay open for playgrounds and seats
            tall = roll < 1.25 * grove - .05
            if not tall and bush > .16:
                continue
            p = sh.Point(a, b)
            if p.distance(shape) > REACH - 3 or walls.dwithin(p, 1.8 if tall else .5) or paved.dwithin(p, 1.0 if tall else .8):
                continue
            if len(hard.query(p, predicate="dwithin", distance=1.7)):
                continue
            if len(old) and np.hypot(old[:, 0] - a, old[:, 1] - b).min() < 5.5:
                continue
            if not tall:
                rows.append((a, b, rng.uniform(.65, 1.2), treegen.BUSH_KIND))
                continue
            r = rng.uniform(2.5, 4.4)
            want = CONIFERS if rng.random() < .27 else BROAD
            for _ in range(24):                                     # the species follows from the position: nudge it until it suits
                if treegen.pick(a, b, r, 1)[0] in want:
                    break
                a, b = a + rng.uniform(-.05, .05), b + rng.uniform(-.05, .05)
            rows.append((a, b, r, 1))
    return rows


# ------------------------------------------------------------ one saved layout per world
def _file(w):
    return Path(w.path) / "start_yardground.pkl"


def load(w, signature=None):
    try:
        with _file(w).open("rb") as f:
            sig, data = pickle.load(f)
    except (OSError, ValueError, EOFError, pickle.UnpicklingError):
        return None
    return data if signature is None or sig == signature else None


def save(w, signature, data):
    tmp = _file(w).with_suffix(f".{os.getpid()}.tmp")
    try:
        with tmp.open("wb") as f:
            pickle.dump((signature, data), f, 5)
        os.replace(tmp, _file(w))
    finally:
        tmp.unlink(missing_ok=True)


def pave(w, data):
    """Walkers, cars and grass see the slabs through the half-metre pavement map."""
    tiles = {}
    for key, (slabs, *_) in data.items():
        for p in map(sh.from_wkb, slabs):
            x0, z0, x1, z1 = np.floor(np.array(p.bounds) * 2).astype(int)
            gx, gz = np.meshgrid(np.arange(x0, x1 + 1), np.arange(z0, z1 + 1))
            hit = sh.contains_xy(p, (gx + .5) / 2, (gz + .5) / 2)
            gx, gz = gx[hit], gz[hit]
            for t in set(zip((gx // 600).tolist(), (gz // 600).tolist())):
                own = (gx // 600 == t[0]) & (gz // 600 == t[1])
                if t not in tiles:
                    raw = w.road_surface_tiles.get(t)
                    tiles[t] = (np.frombuffer(zlib.decompress(raw), "B").copy() if raw else np.zeros(360000, "B")).reshape(600, 600)
                a, b = gz[own] - t[1] * 600, gx[own] - t[0] * 600
                old = tiles[t][a, b]
                tiles[t][a, b] = np.where(old == 0, SLAB, old)
    for t, cells in tiles.items():
        w.road_surface_tiles[t] = zlib.compress(cells.tobytes(), 1)
    w._road_surface_cache = {}
    w._rs_last = (None, None)
    w._ground_y_cache, w._ground_y_prev = {}, {}
    w._ped_ground_cache, w._ped_ground_prev = {}, {}


def apply(w, data):
    """Adds the slabs and the trees to a loaded world."""
    w._yard_slabs = {key: [sh.from_wkb(p) for p in slabs] for key, (slabs, *_) in data.items() if slabs}
    w._yard_stops = [stop for _, (*_, furniture) in sorted(data.items()) for stop in furniture]
    pave(w, data)
    rows = [(key, r) for key, (_, trees, _) in sorted(data.items()) for r in trees]
    if not rows:
        return
    first = len(w.trees)
    for i, (key, (x, z, r, kind)) in enumerate(rows, first):
        ch = w.chunks[key]
        ch.setdefault("t", []).append(i)
        g = float(w.th(x, z))
        shrub = kind == treegen.BUSH_KIND
        cell = int(x // w.cg), int(z // w.cg)
        w.pgrid.setdefault(cell, []).append((x, z, .55 if shrub else (.5 if r < 3.5 else .65), g - 1., g + (2.2 if shrub else 9.)))
    w.trees = np.vstack((w.trees, np.array([r for _, r in rows], np.float64)))
    w.tree_keep = np.r_[w.tree_keep, np.ones(len(rows), bool)]


# ------------------------------------------------------------ slabs and street furniture in the courtyard mesh
def furnish(w, key, mesh):
    """Draw the slabs of one chunk with their kerbs, then line them with benches, walls, planters and fences."""
    from courtyards import Bay

    class Raised(Bay):
        def point(self, x, h, z):
            a, h, b = super().point(x, h, z)
            return a, h + SLAB / 100, b

    barriers(w, key, mesh)
    slabs = getattr(w, "_yard_slabs", {}).get(key)
    if not slabs:
        return
    area = random.Random((key[0] // 3) * 7919 + (key[1] // 3) * 104729)     # neighbouring chunks share one kind of slab
    mesh.sample(area, range(15))
    mesh.palette[0], mesh.palette[1] = 16 * area.choice((0, 0, 36)), 1 + 16
    top = SLAB / 100 - .01                                    # just under the pavements they overlap
    walks = [(sh.LineString(r["pts"]), r["w"]) for _, r in footpaths(w, key, sh.box(*sh.total_bounds(slabs)).buffer(4).bounds)]
    x, z = (k * w.chunk for k in key)
    seam = sh.box(x, z, x + w.chunk, z + w.chunk).boundary.buffer(.02)

    def inland(xy):                                         # no step where the next chunk carries on
        return np.clip(np.minimum(xy - (x, z), (x + w.chunk, z + w.chunk) - xy).min(1) / 2, 0, 1)
    for p in slabs:                                         # the slabs follow the longest walk beside them, across chunks too
        lengths = [line.buffer(width / 2 + 1).intersection(p).area for line, width in walks]
        a, b = max(zip(*(lambda c: (c, c[1:]))(np.asarray(walks[int(np.argmax(lengths))][0].coords))), key=lambda e: math.dist(*e))
        p = sh.segmentize(p, 2.5)
        rim = p.boundary.difference(seam)

        def worn(xy):
            edge = sh.distance(sh.points(xy), rim) if not rim.is_empty else np.ones(len(xy))
            return edge, sink(*xy.T, 1., wear(*xy.T)) * inland(xy)
        core = sh.segmentize(p.buffer(-.6, join_style="mitre"), 2.5)       # short edges follow the terrain
        for part in (core, p.difference(core)):
            mesh.paving(part, 0, top, math.atan2(b[1] - a[1], b[0] - a[0]), worn)
    # Segmentizing a narrow neck can split a valid slab into multiple islands.
    for p in sh.get_parts(sh.segmentize(slabs, 2.5)):
        p = orient(p)
        for ring in (p.exterior, *p.interiors):
            c = np.asarray(ring.coords)
            high = top - sink(*c.T, 1., wear(*c.T)) * inland(c)
            for a, b, ha, hb in zip(c, c[1:], high, high[1:]):
                m = (a + b) / 2 - np.multiply(key, w.chunk)
                if .01 < m[0] < w.chunk - .01 and .01 < m[1] < w.chunk - .01:       # no kerb where the next chunk carries on
                    mesh.face([(b[0], -.12, b[1]), (a[0], -.12, a[1]), (a[0], ha, a[1]), (b[0], hb, b[1])], 1)

    for rng, kind, _, corner, along in stops(w, key, slabs):
        length, depth = SIZES[kind]
        mesh.sample(rng, (2, 4, 5))
        mesh.palette[1] = 1 + 16 * rng.choice((1, 36, 37, 43))
        yardart.promenade(Raised(mesh, corner, along), kind, length, depth, rng)


def stops(w, key, slabs):
    """Yield (rng, kind, lot, corner, direction) of the furniture on the slabs of one chunk; litterbins.py stands the bins."""
    if not slabs:
        return
    x, z = (k * w.chunk for k in key)
    box = sh.box(x, z, x + w.chunk, z + w.chunk)
    paved = sh.union_all(slabs).buffer(.02)
    sh.prepare(paved)
    taken = []
    for j, r in footpaths(w, key, box.bounds):
        line = sh.LineString(r["pts"])
        n = int(line.length // 5.5)
        for k in range(n):
            rng = random.Random(j * 65537 + k)
            s = (k + rng.uniform(.3, .7)) * line.length / n
            a, b = (np.asarray(line.interpolate(max(0, min(line.length, s + d))).coords[0]) for d in (-.6, .6))
            d = (b - a) / max(1e-6, math.dist(a, b))
            side = rng.choice((-1, 1))
            out = np.array([d[1], -d[0]]) * side
            kind = rng.choices(PROMENADE, WEIGHTS)[0]
            length, depth = SIZES[kind]
            for reach in (2.7, 2.2, 1.7, 1.3):                  # as far from the walk as the slabs allow
                mid = (a + b) / 2 + out * (r["w"] / 2 + reach - depth / 2 - .1)
                front = -out
                along = np.array([-front[1], front[0]])
                corner = mid - along * length / 2 - front * depth / 2
                lot = sh.Polygon([corner, corner + along * length, corner + along * length + front * depth, corner + front * depth])
                if box.covers(lot) and paved.covers(lot) and not any(lot.dwithin(t, 1.1) for t in taken):
                    taken.append(lot)
                    yield rng, kind, lot, corner, along
                    break


def barriers(w, key, mesh):
    """Folding barriers in some of the free spaces beside parked cars."""
    from courtyards import Bay
    lots = [sh.Polygon(w.areas[j]["outer"]).buffer(-1.6) for j in {j for j, _ in w.chunks[key].get("a", [])} if w.areas[j]["kind"] == "parking"]
    if not lots:
        return
    lots = sh.union_all(lots)
    sh.prepare(lots)
    x, z = (k * w.chunk for k in key)
    cars = [q for q in w.parked if x - 5 < q[0] < x + w.chunk + 5 and z - 5 < q[1] < z + w.chunk + 5]
    for q in cars:
        rng = random.Random(round(q[0] * 10) * 2654435761 ^ round(q[1] * 10))
        if rng.random() < .3:
            c, s = math.cos(q[2]), math.sin(q[2])
            a, b = q[0] - s * 2.6, q[1] + c * 2.6
            if (math.floor(a / w.chunk), math.floor(b / w.chunk)) == key and lots.contains(sh.Point(a, b)) \
                    and all(math.hypot(o[0] - a, o[1] - b) > 2.3 for o in cars):
                yardart.folding_barrier(Bay(mesh, (a + s * .43, b - c * .43), (-s, c)), 0, 0)


# ------------------------------------------------------------ the painted ground under it
LAWN, PAVED = (158, 196, 118), (176, 172, 166)      # area colours the ground shader knows as meadow and as paving


def pixels(w, ox, oy, span, res=.5):
    """RGBA picture of the lawns (and the slabs, for the view from afar) of one ground texture, or None."""
    box = sh.box(ox, oy, ox + span, oy + span)
    homes = near_blocks(w, box, REACH + 6)
    if not len(homes):
        return None
    n = int(span / res)
    c = np.arange(0, span + 4, 4.)
    gx, gz = np.meshgrid(ox + c, oy + c)
    far = sh.distance(sh.union_all(homes), sh.points(gx, gz))
    p = (np.arange(n) + .5) * res
    k = np.minimum((p / 4).astype(int), len(c) - 2)
    f = p / 4 - k
    rows = far[k] * (1 - f)[:, None] + far[k + 1] * f[:, None]
    far = rows[:, k] * (1 - f) + rows[:, k + 1] * f
    x, z = np.meshgrid(ox + p, oy + p)
    edge = np.clip((REACH + 8 * (noise(x, z, 9, 1) - .5) - far) / 2.5, 0, 1)
    wear = .55 * noise(x, z, 7.5, 2) + .3 * noise(x, z, 2.3, 3) + .15 * noise(x, z, .9, 4)
    out = np.zeros((n, n, 4), "B")
    out[..., :3] = LAWN
    out[..., 3] = 255 * edge * np.clip((.62 - wear) / .09, 0, 1)
    for i in range(math.floor(ox / w.chunk), math.floor((ox + span) / w.chunk) + 1):
        for j in range(math.floor(oy / w.chunk), math.floor((oy + span) / w.chunk) + 1):
            for slab in getattr(w, "_yard_slabs", {}).get((i, j), ()):
                x0, z0, x1, z1 = slab.bounds
                a, b = max(0, int((x0 - ox) / res)), max(0, int((z0 - oy) / res))
                A, B = min(n, int((x1 - ox) / res) + 1), min(n, int((z1 - oy) / res) + 1)
                if a < A and b < B:
                    hit = sh.contains_xy(slab, x[b:B, a:A], z[b:B, a:A])
                    out[b:B, a:A][hit] = (*PAVED, 255)
    return out
