"""Open ground between apartment blocks: slab promenades along the footpaths, trees and patchy lawns.

courtyards.prepare works the layout out once per world, a chunk at a time, on its loading workers.  Everything is picked
from world coordinates, so neighbouring chunks agree.  Coordinates are (east, south), as in courtyards.py."""
from contextlib import contextmanager
from functools import lru_cache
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


def _grid_noise(xs, zs, size, salt):
    # Evaluate each lattice corner once. Interpolate horizontally on the
    # lattice rows before expanding to all output rows, in noise() order.
    x, z = xs / size, zs / size
    ix, iz = np.floor(x).astype(np.int64), np.floor(z).astype(np.int64)
    u, v = x - ix, z - iz
    u, v = u*u*(3-2*u), v*v*(3-2*v)
    values = _hash(np.arange(ix[0],ix[-1]+2),np.arange(iz[0],iz[-1]+2)[:,None],salt)
    i, j = ix-ix[0], iz-iz[0]
    left = values[:,i]
    rows = left + (values[:,i+1]-left)*u
    return rows[j]*(1-v[:,None]) + rows[j+1]*v[:,None]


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


QUARTER = 3                     # chunks along the side of a neighbourhood
COURT = 23.0                    # blocks up to twice this far apart share a garden
FRONT, WALK = 3.9, 2.1          # fenced strip in front of a house, then the footpath between it and the garden
CORNERS = dict(join_style="mitre", mitre_limit=1.5)
GARDEN = ("seating", "garden", "pergola", "planters", "sand", "bench")


@lru_cache(None)
def gardened(i, j):
    """Half of the neighbourhoods fill the space between their rows of blocks with gardens."""
    return _hash(i, j, 80) < .5


def gardens(w, key):
    """Gardens of the neighbourhood around a chunk: (shape, [(kind, corner, direction)], tree rows).

    A garden fills what lies between facing blocks, except for a fenced strip and a footpath along every block.
    """
    import courtyards
    quarter = tuple(k // QUARTER for k in key)
    if not gardened(*quarter):
        return []
    if not hasattr(w, "_yard_gardens"):
        w._yard_gardens = {}
    if quarter in w._yard_gardens:
        return w._yard_gardens[quarter]
    found = w._yard_gardens[quarter] = []
    size = QUARTER * w.chunk
    area = sh.box(quarter[0] * size, quarter[1] * size, (quarter[0] + 1) * size, (quarter[1] + 1) * size)
    homes = near_blocks(w, area, 0)
    if len(homes) < 2:
        return found
    shape = sh.union_all(homes)
    between = shape.buffer(COURT, quad_segs=6).buffer(-COURT, quad_segs=6).intersection(area.buffer(-WALK))
    between = between.difference(shape.buffer(FRONT + WALK, **CORNERS))
    if between.is_empty:
        return found
    hard = courtyards.obstacles(w, None, between, 6, paths=True)
    cut = [g.buffer(WALK, quad_segs=2) for g in hard.geometries if g.area > 1.2 or g.length > 9]
    cut += [sh.LineString(r["pts"]).buffer(r["w"] / 2 + 1.8, quad_segs=2) for _, r in footpaths(w, key, between.buffer(6).bounds)]
    cut += list(courtyards.street_cells(w, between.buffer(3).bounds, pavement=True))
    free = between.difference(sh.union_all(cut))
    ids = sorted({j for c in _near(w, area.bounds) for j in c.get("t", []) if w.tree_keep[j]})
    old = [tuple(p) for p in w.trees[ids, :2]] if ids else []
    for p in courtyards.parts(free.buffer(-1.9, join_style="mitre").buffer(1.9, **CORNERS)):
        ring = np.asarray(p.minimum_rotated_rectangle.exterior.coords)
        a, b, c = max((ring[:3], ring[1:4]), key=lambda e: math.dist(e[0], e[1]))
        length = math.dist(a, b)
        n = max(1, round(length / 24))                      # a walk across after every 24 metres or so
        walks = [sh.LineString([a + (b - a) * k / n, c + (a - b) * (1 - k / n)]) for k in range(1, n)]
        for bed in courtyards.parts(p.difference(sh.union_all([q.buffer(WALK / 2) for q in walks])) if walks else p):
            bed = orient(bed.simplify(.3))
            if bed.area > 30 and not bed.buffer(-1.7).is_empty:
                found.append(_garden(bed, (b - a) / length, old))
    return found


def _garden(bed, along, old):
    middle = np.array(bed.centroid.coords[0])
    rng = random.Random(round(middle[0]) * 65537 + round(middle[1]))
    out = np.array([along[1], -along[0]])
    lots, taken, rows = [], [], []

    def claim(kind, size, corner, u, room, gap):
        v = np.array([u[1], -u[0]])
        lot = sh.Polygon([corner, corner + u * size[0], corner + u * size[0] + v * size[1], corner + v * size[1]])
        if room.covers(lot) and not any(lot.dwithin(t, gap) for t in taken) and not any(lot.dwithin(sh.Point(t), .7) for t in old):
            taken.append(lot)
            lots.append((kind, tuple(corner), tuple(u)))
            return True

    inside = bed.buffer(-.5)
    reach = int(bed.length / 4)
    for s in sorted(range(-reach, reach + 1, 2), key=lambda s: (abs(s) % 12, s)):   # a corner to sit in every 12 metres
        kind = rng.choices(GARDEN, (6, 4, 2, 2, 1, 4))[0]
        for kind, size in ((kind, (6, 4.5)), ("bench", (4, 2.5))):
            spot = middle + along * s
            rim = bed.exterior.interpolate(bed.exterior.project(sh.Point(spot))).coords[0]
            v = max((out, -out, along, -along), key=lambda v: np.dot(rim - spot, v))      # look at the nearest footpath
            u = np.array([-v[1], v[0]])
            if any(claim(kind, (4, 2.5) if kind == "bench" else size, spot + v * ahead - (u * size[0] + v * size[1]) / 2, u, inside, 5.5)
                   for ahead in (1.2, .6, 0)):
                break
    ring = np.asarray(bed.exterior.coords)
    for a, b in zip(ring, ring[1:]):                        # benches along the rim look at the footpath
        n = int(math.dist(a, b) // 7)
        for k in range(n):
            if rng.random() < .6:
                u = (b - a) / math.dist(a, b)
                mid = a + (b - a) * (k + .5) / n
                claim("rim bench", (1.9, .7), mid - u * .95 - np.array([u[1], -u[0]]) * .8, u, bed.buffer(.01), .8)
    x0, z0, x1, z1 = bed.bounds
    sites = [(x, z) for x in np.arange(x0 + 1, x1, 1.7) for z in np.arange(z0 + 1, z1, 1.7)]
    rng.shuffle(sites)
    standing = list(old)
    inner = bed.buffer(-1.3)
    for x, z in sites:
        p = sh.Point(x, z)
        near = min((math.hypot(x - a, z - b) for a, b in standing), default=99)
        if near < 2.4 or not inner.covers(p) or any(t.dwithin(p, 1.) for t in taken):
            continue
        tall = near > 5.2 and rng.random() < .8
        if tall:
            rows.append(_species(rng, x, z, rng.uniform(2.3, 3.8), .3))
        elif rng.random() < .12:
            rows.append((x, z, rng.uniform(.6, 1.05), treegen.BUSH_KIND))
        else:
            continue
        standing.append((x, z))
    return bed, lots, rows


def _species(rng, a, b, r, conifers):
    want = CONIFERS if rng.random() < conifers else BROAD
    for _ in range(24):                                     # the species follows from the position: nudge it until it suits
        if treegen.pick(a, b, r, 1)[0] in want:
            break
        a, b = a + rng.uniform(-.05, .05), b + rng.uniform(-.05, .05)
    return a, b, r, 1


def layout(w, key):
    """(slabs as WKB, tree rows, furniture as (kind, lot, corner, direction), gardens as (WKB, lots)) of one chunk."""
    import courtyards
    x, z = (k * w.chunk for k in key)
    box = sh.box(x, z, x + w.chunk, z + w.chunk)
    homes = near_blocks(w, box)
    if not len(homes):
        return [], [], [], []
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
    green = [g for g in gardens(w, key) if g[0].dwithin(box, 6)]
    beds = sh.union_all([bed for bed, *_ in green])
    strips.extend(bed.buffer(WALK, **CORNERS) for bed, *_ in green)
    slabs = []
    if strips:
        area = sh.union_all(strips).intersection(box.buffer(3)).difference(walls).difference(beds)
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
    planted = [row for *_, rows in green for row in rows if (row[0] // w.chunk, row[1] // w.chunk) == key]
    furniture = [(kind, sh.to_wkb(lot), corner, along) for _, kind, lot, corner, along in stops(w, key, slabs)]
    trees = planted + _trees(w, key, homes, walls, hard, paved.union(beds), old)
    return [sh.to_wkb(p) for p in slabs], trees, furniture, [(sh.to_wkb(bed), lots) for bed, lots, _ in green if bed.intersects(box)]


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
            rows.append(_species(rng, a, b, rng.uniform(2.5, 4.4), .27))
    return rows


# ------------------------------------------------------------ one saved layout per world
def folder(w):
    # The world builder replaces the entire world directory on every rebake.
    path = Path(w.path)
    return path.with_name(path.name + ".yards")


def read(path, default):
    try:
        with path.open("rb") as f:
            return pickle.load(f)
    except (OSError, ValueError, EOFError, pickle.UnpicklingError):
        return default


def load(w):
    return read(folder(w) / "layouts.pkl", ({}, None))[1]


def _headers(root):
    """(size, time, key) of every saved courtyard.  Only files that changed since the last start are opened: on Windows each open
    waits for the virus scanner, 42 s for the city.  (Not in courtyards.py: its text is part of every key.)"""
    from concurrent.futures import ThreadPoolExecutor
    index = root / "pages.pkl"
    known, found = read(index, {}), {}
    with os.scandir(root) as entries:
        disk = {e.name: (e.stat().st_size, e.stat().st_mtime_ns) for e in entries if e.name.startswith("start_yards_") and e.name.endswith(".bin")}

    def header(name):
        try:
            with (root / name).open("rb") as f:
                raw = f.read(36)
        except OSError:
            return None
        size = disk[name][0]
        return raw[:32] if len(raw) == 36 and size == 36 + 24 * int.from_bytes(raw[32:], "little") else None
    changed = []
    for name, stamp in disk.items():
        if name in known and known[name][:2] == stamp:
            found[name] = known[name]
        else:
            changed.append(name)
    with ThreadPoolExecutor(16) as readers:
        found.update((name, (*disk[name], key)) for name, key in zip(changed, readers.map(header, changed)))
    if found != known:
        save(index, found)
    return found


@contextmanager
def _indexed(root):
    """courtyards.prepare() takes the keys of the saved pages from the index."""
    import courtyards as c
    plain, found = c._read, _headers(root) if root.is_dir() else {}

    def check(w, key, check=False):
        page = found.get(c._path(w, key).name) if check else None
        if page and page[2] is not None and page[2] == w._yard_keys.get(key):
            return True
        return plain(w, key, check) if not check or key in w._yard_imports else None
    c._read = check
    try:
        yield
    finally:
        c._read = plain
    if root.is_dir():
        _headers(root)                                  # the pages just built


def prepare_city(w, progress, pool, point, stage, log):
    """Reuse the last validated courtyard set. Any change goes through per-page repair."""
    import courtyards as c
    import startcache

    def prepare():
        with _indexed(root):
            return c.prepare(w, progress, pool, point, stage, log)

    root = folder(w)
    if not getattr(w, "ultra_key", None) or os.environ.get("SK242_STARTCACHE") == "0":
        return prepare()
    path = Path(w.path) / "start_yard_index.pkl"
    traffic = Path(w.path) / "start_yardtiles.pkl"

    def stamp():
        stat = traffic.stat()
        return startcache.folder_key(root), stat.st_mtime_ns, stat.st_size

    poi = c.poi_path()
    modules = ("courtyards", "world", "kerbparking", "paving", "istrail", "firestairs")
    try:
        key = (w.ultra_key, tuple(map(startcache.source_key, modules)),
               c._digest(w.parked, w.lamps, w.tree_keep), c._digest(poi.read_bytes()) if poi.is_file() else None)
        previous = read(path, None)
        valid = isinstance(previous, tuple) and len(previous) == 4 and previous[0] == key and previous[1] == stamp()
    except OSError:
        return prepare()
    if valid:
        ground = load(w)
        tiles = read(traffic, None)
        if ground is not None and tiles is not None:
            w._yard_keys, w._yard_signature = previous[2:]
            w._yard_pages = set(w._yard_keys)
            w._yard_imports = read(root / "imported.pkl", {})
            if ground:
                apply(w, ground, tiles)
            progress(0, 0)
            log(f"[load] yards cached={len(w._yard_keys)} rebuilt=0")
            return 0
    done = prepare()
    if hasattr(w, "_yard_signature") and traffic.is_file():
        try:
            before = stamp()
            with _indexed(root):
                whole = all(c._read(w, k, check=True) for k in w._yard_pages)
            if whole and before == stamp():
                save(path, (key, before, w._yard_keys, w._yard_signature))
        except OSError as exc:
            log(f"[yards] index not saved: {exc}")
    return done


def save(path, data):
    tmp = path.with_suffix(f".{os.getpid()}.tmp")
    try:
        with tmp.open("wb") as f:
            pickle.dump(data, f, 5)
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def raster(slabs):
    """Flat half-metre cell indices per road tile, independent of the underlying road."""
    tiles = {}
    for p in map(sh.from_wkb, slabs):
        x0, z0, x1, z1 = np.floor(np.array(p.bounds) * 2).astype(int)
        gx, gz = np.meshgrid(np.arange(x0, x1 + 1), np.arange(z0, z1 + 1))
        hit = sh.contains_xy(p, (gx + .5) / 2, (gz + .5) / 2)
        gx, gz = gx[hit], gz[hit]
        for t in set(zip((gx // 600).tolist(), (gz // 600).tolist())):
            own = (gx // 600 == t[0]) & (gz // 600 == t[1])
            tiles.setdefault(t, []).append((gz[own] % 600 * 600 + gx[own] % 600).astype(np.int32))
    return {t: zlib.compress(np.concatenate(rows).tobytes(), 1) for t, rows in tiles.items()}


def paving(w, data, reuse, report):
    import hashlib
    import startcache
    path = folder(w) / "paving.pkl"
    version = startcache.code_key(raster, overlay, SLAB)
    old, masks, bases, tiles = read(path, ({}, {}, {}, {})) if reuse else ({}, {}, {}, {})
    keys = {k: hashlib.sha256(pickle.dumps((version, slabs))).digest()
            for k, (slabs, *_) in data.items() if slabs}
    pending = [k for k in keys if keys[k] != old.get(k) or k not in masks]
    report(0, len(pending))
    masks = {k: masks[k] for k in keys if k in masks}
    for i, k in enumerate(pending, 1):
        masks[k] = raster(data[k][0])
        report(i, len(pending))
    by_tile = {}
    for k in sorted(masks):
        for t, indices in masks[k].items():
            by_tile.setdefault(t, []).append(indices)
    current = {t: hashlib.sha256(pickle.dumps((version, w.road_surface_tiles.get(t), rows))).digest()
               for t, rows in by_tile.items()}
    changed = [t for t in current if bases.get(t) != current[t] or t not in tiles]
    tiles = {t: tiles[t] for t in current if t in tiles}
    for t in changed:
        tiles[t] = overlay(w.road_surface_tiles.get(t), by_tile[t])
    if pending or changed or keys != old or current != bases:
        save(path, (keys, masks, current, tiles))
    return tiles, len(pending), len(changed)


def overlay(raw, rows):
    cells = np.frombuffer(zlib.decompress(raw), "B").copy() if raw else np.zeros(360000, "B")
    for row in rows:
        ids = np.frombuffer(zlib.decompress(row), np.int32)
        cells[ids[cells[ids] == 0]] = SLAB
    return zlib.compress(cells.tobytes(), 1)


def install(w, tiles):
    if tiles:
        w.road_surface_tiles.update(tiles)
    w._road_surface_cache = {}
    w._rs_last = (None, None)
    w._ground_y_cache, w._ground_y_prev = {}, {}
    w._ped_ground_cache, w._ped_ground_prev = {}, {}


def apply(w, data, tiles=None):
    """Adds the slabs and the trees to a loaded world."""
    w._yard_slabs = {key: [sh.from_wkb(p) for p in slabs] for key, (slabs, *_) in data.items() if slabs}
    w._yard_stops = [stop for _, (_, _, furniture, *_) in sorted(data.items()) for stop in furniture]
    w._yard_beds = {key: [(sh.from_wkb(bed), lots) for bed, lots in beds[0]] for key, (_, _, _, *beds) in data.items() if beds and beds[0]}
    if tiles is None:
        tiles = dict(w.road_surface_tiles)
        for slabs, *_ in data.values():
            for t, row in raster(slabs).items():
                tiles[t] = overlay(tiles.get(t), [row])
    install(w, tiles)
    rows = [(key, r) for key, (_, trees, *_) in sorted(data.items()) for r in trees]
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
    plant(w, key, mesh)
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
        # The ring around a garden may touch no walk: then its own length leads.
        c = np.asarray(walks[int(np.argmax(lengths))][0].coords if any(lengths) else sh.oriented_envelope(p).exterior.coords)
        a, b = max(zip(c, c[1:]), key=lambda e: math.dist(*e))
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


def _ahead(w, lot, x=.95, z=1.6, step=1, reach=1):
    """How near the paving in front of this bench is: `reach` right there, 0 none within that many steps."""
    import courtyards
    bay = courtyards.Bay(None, *lot[1:])
    for k in range(reach):
        a, _, b = bay.point(x, 0, z + k * step)
        if any(True for _ in courtyards.street_cells(w, (a, b, a, b), pavement=True)):
            return reach - k
    return 0


def _turned(w, lot):
    """The same place, turned around if only its back has a path nearby."""
    from courtyards import Bay
    kind, corner, along = lot
    width, depth = (4, 2.5) if kind == "bench" else (6, 4.5)
    if kind == "rim bench" or _ahead(w, lot, width / 2, depth / 2, 1, 9) + 2 >= _ahead(w, lot, width / 2, depth / 2, -1, 9):
        return lot
    return kind, Bay(None, corner, along).point(width, 0, depth)[::2], (-along[0], -along[1])


def plant(w, key, mesh):
    """Rims, benches and corners to sit in of the gardens of one chunk."""
    from courtyards import Bay
    for bed, lots in getattr(w, "_yard_beds", {}).get(key, ()):
        lots = [_turned(w, lot) for lot in lots if lot[0] != "rim bench" or _ahead(w, lot)]
        x, z = bed.centroid.coords[0]
        rng = random.Random(round(x) * 7919 + round(z))
        mesh.sample(rng, range(15))
        hedge, fence = rng.random() < .45, rng.randrange(10)
        paint = rng.choice(((68, 80, 72), (67, 68, 71), (113, 74, 54)))
        ring = np.asarray(sh.segmentize(bed.exterior, 2.4).coords)
        open_ = [sh.Point(Bay(mesh, corner, along).point(*at)[::2]).buffer(reach) for kind, corner, along in lots
                 for at, reach in [(((.95, 0, .5), 1.5) if kind == "rim bench" else ((3, 0, 2), 4.2))]]
        for a, b in zip(ring, ring[1:]):
            m, step = (a + b) / 2, math.dist(a, b)
            if (m[0] // w.chunk, m[1] // w.chunk) != key or step < .3:
                continue
            bay = Bay(mesh, a, (b - a) / step)
            if any(gap.contains(sh.Point(m)) for gap in open_):
                continue
            if hedge:
                bay.box(0, -.55, step, .45, 0, .62, 2, (190, 212, 180))
            else:                                           # a knee-high rail
                for h in (.3, .52):
                    bay.box(0, -.2, step, .05, h, h + .05, 15, paint)
                bay.box(0, -.21, .07, .07, 0, .6, 15, paint)
        for kind, corner, along in lots:
            bay = Bay(mesh, corner, along)
            m = bay.point(1, 0, .5)
            if (m[0] // w.chunk, m[2] // w.chunk) == key:
                lot = random.Random(round(m[0] * 10) * 31 + round(m[2] * 10))
                mesh.sample(lot, range(15))
                if kind == "rim bench":
                    yardart.park_bench(bay, .02, .06)
                else:
                    bay.common(kind, lot)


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
                if kind.startswith("bench") and paved.contains(sh.Point(mid - front * (depth / 2 + .8))):
                    continue                                # its back would be turned to a path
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
    xs, zs = ox+p, oy+p
    x, z = np.meshgrid(xs, zs, copy=False)
    edge = np.clip((REACH + 8 * (_grid_noise(xs, zs, 9, 1) - .5) - far) / 2.5, 0, 1)
    wear = .55 * _grid_noise(xs, zs, 7.5, 2) + .3 * _grid_noise(xs, zs, 2.3, 3) + .15 * _grid_noise(xs, zs, .9, 4)
    out = np.zeros((n, n, 4), "B")
    out[..., :3] = LAWN
    out[..., 3] = 255 * edge * np.clip((.62 - wear) / .09, 0, 1)
    for i in range(math.floor(ox / w.chunk), math.floor((ox + span) / w.chunk) + 1):
        for j in range(math.floor(oy / w.chunk), math.floor((oy + span) / w.chunk) + 1):
            beds = [(bed, LAWN) for bed, _ in getattr(w, "_yard_beds", {}).get((i, j), ())]
            for slab, color in beds + [(slab, PAVED) for slab in getattr(w, "_yard_slabs", {}).get((i, j), ())]:
                x0, z0, x1, z1 = slab.bounds
                a, b = max(0, int((x0 - ox) / res)), max(0, int((z0 - oy) / res))
                A, B = min(n, int((x1 - ox) / res) + 1), min(n, int((z1 - oy) / res) + 1)
                if a < A and b < B:
                    hit = sh.contains_xy(slab, x[b:B, a:A], z[b:B, a:A])
                    out[b:B, a:A][hit] = (*color, 255)
    return out
