"""Runtime world: loads the baked pickle, builds collision grid + routing graph."""
import array
import gc
import bisect
import json
import math
import os
import pickle
import time
import zlib

import sys
from frame_native import install
import numpy as np
from crosswalks import CrossingMap
from roadwidth import half_width, has_sidewalk
import flagcloth
import startcache
import vehicles


PARK_TREE_KEEP = 0.2          # share of park / wood trees that stay (performance); street trees are all kept
PARK_TREE_NEIGHBOURS = 8      # trees within the 3x3 cells (8 m) around one for it to count as a park / wood tree (park spacing 5.5 m, streets 15+ m)
_GROUND_MISS = object()
_TOPS = np.empty(16)                              # scratch of World._hsub_cell


def thin_park_trees(ta):
    """Keep mask over the (x, y, r, kind) rows: trees in dense clusters (parks, woods) keep PARK_TREE_KEEP of themselves, picked by a
    position hash, so it is stable between runs and needs no world rebuild."""
    n = len(ta)
    if not n:
        return np.ones(0, bool)
    cx, cy = np.floor(ta[:, 0] / 8.0).astype(np.int64), np.floor(ta[:, 1] / 8.0).astype(np.int64)
    key = (cx + 100000) * 200003 + (cy + 100000)
    u, cnt = np.unique(key, return_counts=True)
    tot = np.zeros(n, np.int64)
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            k2 = key + dx * 200003 + dy
            i = np.searchsorted(u, k2)
            i[i >= len(u)] = 0
            tot += np.where(u[i] == k2, cnt[i], 0)
    h = ((np.floor(ta[:, 0] * 10).astype(np.int64) * 73856093) ^ (np.floor(ta[:, 1] * 10).astype(np.int64) * 19349663)) & 0xffff
    return ~((tot >= PARK_TREE_NEIGHBOURS) & (h >= PARK_TREE_KEEP * 65536))

class WorldError(Exception):
    pass


PARTS = ["meta", "areas", "roads", "edges", "buildings", "props", "chunks", "surf", "terrain"]


def validate(path):
    """Cheap integrity check of a world directory: manifest + file sizes."""
    try:
        man = json.load(open(os.path.join(path, "manifest.json")))
        for fn, size in man["sizes"].items():
            if os.path.getsize(os.path.join(path, fn)) != size:
                return f"{fn} has the wrong size (corrupt or incomplete)"
        return None
    except Exception as e:  # noqa: BLE001
        return f"manifest unreadable: {e}"


def _read_with_progress(fn, progress, label, base, span):
    size = os.path.getsize(fn)
    with open(fn, "rb") as f:
        if progress is None:
            return pickle.load(f)

        class Reader:
            readline = staticmethod(f.readline)
            readinto = staticmethod(f.readinto)
            next_yield = 0.0

            def read(self, n):
                now = time.monotonic()
                if now >= self.next_yield:
                    self.next_yield = now + 0.008
                    pos = f.tell()
                    progress(base + span * pos / max(size, 1), f"{label}: reading {pos / 1e6:.0f}/{size / 1e6:.0f} MB")
                    time.sleep(0)                 # Pickle frame boundaries let the window thread run during large decodes.
                return f.read(n)

        return pickle.load(Reader())


class _PropGrid(dict):
    """16 m cell -> [(x, y, radius, low, high)] collision props.  Lamps, posts and signs are ordinary entries; the trees (the bulk, ~half a
    million) stay in sorted numpy arrays and a cell's list is made the first time anything asks for that cell."""

    def __init__(self, x, y, r, lo, hi, cx, cy):
        super().__init__()
        key = (cx + 1000000) * 2000003 + (cy + 1000000)
        o = np.argsort(key, kind="stable")                       # stable: the trees of a cell keep their world order
        self.k, self.cols = key[o], (x[o], y[o], r[o], lo[o], hi[o])
        self.made = set()
        self.building = True                                     # while lamps / posts are added, cells are not filled (they merge later)

    def _cell(self, key):
        if not self.building and key not in self.made:
            self.made.add(key)
            k = (key[0] + 1000000) * 2000003 + (key[1] + 1000000)
            a, b = np.searchsorted(self.k, (k, k + 1))
            if b > a:
                rows = list(zip(*(c[a:b].tolist() for c in self.cols)))
                lst = dict.get(self, key)
                dict.__setitem__(self, key, rows + lst if lst else rows)          # trees first, then lamps / posts, as before

    def get(self, key, default=None):
        self._cell(key)
        return dict.get(self, key, default)

    def __getitem__(self, key):
        self._cell(key)
        return dict.__getitem__(self, key)

    def __contains__(self, key):
        self._cell(key)
        return dict.__contains__(self, key)

    def setdefault(self, key, default=None):
        self._cell(key)
        return dict.setdefault(self, key, default)

    def _all(self):
        for k in np.unique(self.k).tolist():
            self._cell((k // 2000003 - 1000000, k % 2000003 - 1000000))

    def values(self):
        self._all()
        return dict.values(self)

    def items(self):
        self._all()
        return dict.items(self)

    def keys(self):
        self._all()
        return dict.keys(self)

    def __iter__(self):
        self._all()
        return dict.__iter__(self)

    def __len__(self):
        self._all()
        return dict.__len__(self)


class _HedgeGrid:
    """The 16 m cell -> road-segment lists that World._hsub_cell reads, built lazily one 256 m tile at a time (the eager grid held
    millions of entries and took 9 s of every start on a small map, about a minute on the real one)."""
    TILE = 16                                                   # cells per tile side

    def __init__(self, recs, boxes):
        self.recs, self.boxes, self.tiles, self.cells = recs, boxes, set(), {}
        self.arr = {}                                           # cell -> array() of it

    def array(self, key):
        """A cell's segments as one array for fastpath.ribbon_tops, or None when a road in it changes width (the Python loop does those)."""
        segs = self.get(key)
        a = None
        if all(s[12] is not None for s in segs):
            a = np.array([(*s[:9], s[12], *s[13], s[14], -1.0 if s[15] is None else s[15]) for s in segs], np.float64).reshape(-1, 14)
        self.arr[key] = a
        return a

    def get(self, key, default=()):
        t = (key[0] // self.TILE, key[1] // self.TILE)
        if t not in self.tiles:
            self._fill(*t)
        return self.cells.get(key, default)

    def warm(self, x, y, stop):
        """Fill the tiles outward from (x, y) on a background thread, a little at a time, until `stop` is set."""
        if not len(self.boxes):
            return
        s = self.TILE * 16
        tiles = [(tx, ty) for tx in range(int(self.boxes[:, 0].min() // s), int(self.boxes[:, 1].max() // s) + 1)
                 for ty in range(int(self.boxes[:, 2].min() // s), int(self.boxes[:, 3].max() // s) + 1)]
        for t in sorted(tiles, key=lambda t: ((t[0] + 0.5) * s - x) ** 2 + ((t[1] + 0.5) * s - y) ** 2):
            if stop.is_set():
                return
            if t not in self.tiles:
                t0 = time.perf_counter()
                self._fill(*t)
                time.sleep(0.002 + 3.0 * (time.perf_counter() - t0))

    def _fill(self, tx, ty):
        g = {}
        self._fill_cells(tx, ty, g)
        self.cells.update(g)                                    # (another thread may be filling too: a tile counts only when it is complete)
        self.tiles.add((tx, ty))

    def _fill_cells(self, tx, ty, g):
        n = self.TILE
        bx0, bx1, by0, by1 = tx * n * 16, (tx + 1) * n * 16, ty * n * 16, (ty + 1) * n * 16
        b = self.boxes
        hit = np.nonzero((b[:, 0] < bx1) & (b[:, 1] >= bx0) & (b[:, 2] < by1) & (b[:, 3] >= by0))[0]
        for ei in hit.tolist():
            ed, sides, sw, asp, fixed_width, reach = self.recs[ei]
            for k, ((ax, ay), (bx, by)) in enumerate(zip(ed["pts"], ed["pts"][1:])):
                dx, dy = bx - ax, by - ay
                x0, x1 = min(ax, bx) - reach, max(ax, bx) + reach
                y0, y1 = min(ay, by) - reach, max(ay, by) + reach
                if x1 < bx0 or x0 >= bx1 or y1 < by0 or y0 >= by1:
                    continue
                s0, s1 = ed["cum"][k:k + 2]
                seg = (x0, x1, y0, y1, ax, ay, dx, dy, dx * dx + dy * dy or 1e-9, ed, s0, s1 - s0,
                       fixed_width, sides, sw, asp)
                for cx in range(max(int(x0 // 16), tx * n), min(int(x1 // 16), (tx + 1) * n - 1) + 1):
                    for cy in range(max(int(y0 // 16), ty * n), min(int(y1 // 16), (ty + 1) * n - 1) + 1):
                        g.setdefault((cx, cy), []).append(seg)


class _KerbGrid(_HedgeGrid):
    """The same lazy tiles for World.kerb. Built for the whole map at once it took 6.5 s on the real city, and far longer on the
    traffic worker's slow cores: the game gave the worker up as lost and drove all the traffic itself."""

    def _fill_cells(self, tx, ty, g):
        n = self.TILE
        bx0, bx1, by0, by1 = tx * n * 16, (tx + 1) * n * 16, ty * n * 16, (ty + 1) * n * 16
        b = self.boxes
        hit = np.nonzero((b[:, 0] < bx1) & (b[:, 1] >= bx0) & (b[:, 2] < by1) & (b[:, 3] >= by0))[0]
        for ei in hit.tolist():
            e, sides, sw, fixed_width, reach = self.recs[ei]
            for i, ((ax, ay), (bx, by)) in enumerate(zip(e["pts"], e["pts"][1:])):
                x0, x1 = min(ax, bx) - reach, max(ax, bx) + reach
                y0, y1 = min(ay, by) - reach, max(ay, by) + reach
                if x1 < bx0 or x0 >= bx1 or y1 < by0 or y0 >= by1:
                    continue
                s0, s1 = e["cum"][i:i + 2]
                dx, dy = bx - ax, by - ay
                segment = (ax, ay, dx, dy, dx * dx + dy * dy or 1e-9, e, s0, s1 - s0, fixed_width, sides, sw)
                for cx in range(max(int(x0 // 16), tx * n), min(int(x1 // 16), (tx + 1) * n - 1) + 1):
                    for cy in range(max(int(y0 // 16), ty * n), min(int(y1 // 16), (ty + 1) * n - 1) + 1):
                        g.setdefault((cx, cy), []).append(segment)


def _nearby(grid, size, x, y, r):
    # Most individual collision circles touch only one cell. Always return
    # a snapshot because the caller may break a prop during iteration.
    left, right = int((x-r)//size), int((x+r)//size)
    bottom, top = int((y-r)//size), int((y+r)//size)
    if left == right and bottom == top:
        return list(grid.get((left, bottom)) or ())
    out = []
    for cx in range(left, right+1):
        for cy in range(bottom, top+1):
            items = grid.get((cx, cy))
            if items:
                out.extend(items)
    return out


class _WallTiles:
    """Lazy 256 m pages of the same clipped wall segments used by the main process."""
    def __init__(self, tiles):
        self.tiles = tiles
        self.cache = {}

    def get(self, cell):
        key = cell[0] // 16, cell[1] // 16
        page = self.cache.get(key)
        if page is None:
            data = self.tiles.get(key)
            page = pickle.loads(zlib.decompress(data)) if data else {}
            if len(self.cache) >= 64:
                self.cache.pop(next(iter(self.cache)))
            self.cache[key] = page
        return page.get(cell)


def _props(raw):
    """props.pkl as the game uses it: half a million trees as one array instead of tuples, parked cars in their everyday mix."""
    d = startcache.loads(raw)
    d["trees"] = np.asarray(d["trees"], np.float64).reshape(-1, 4)
    d["parked"] = vehicles.mix_parked(d["parked"])
    return d


class World:
    LEAN_SKIP = ("areas", "buildings", "chunks")       # not needed by the AI traffic worker (trafficproc.py)
    crossings = CrossingMap()
    ledges = {}                                         # tops of the models' steps (src/assetshape.py)

    def __init__(self, path, progress=None, on_part=None, lean=False, navigation=True, on_ultra=None, on_read=None):
        """lean: worker graph, terrain and lazy wall collision tiles."""
        gc_was = gc.isenabled()
        gc.disable()                                       # half a million long-lived objects: the collector only slows the read (3.3 s -> 1.6 s)
        try:
            self._init(path, progress, on_part, lean, navigation, on_ultra=on_ultra, on_read=on_read)
        finally:
            if gc_was:
                gc.enable()

    def _init(self, path, progress, on_part, lean, navigation, on_ultra=None, on_read=None):
        self._ground_y_cache = {}
        self._ground_y_prev = {}
        self._road_surface_cache = {}
        self._rs_last = (None, None)
        self._island_cache = {}
        self._island_prev = {}
        self._ped_ground_cache = {}
        self._ped_ground_prev = {}
        self.road_surface_tiles = None
        self.dgrid = None
        self.pg2 = None
        self.ledges, self.prop_parts, self.ultra_lamps = {}, {}, set()
        _t0 = time.perf_counter()
        P = progress or (lambda f, note="": None)
        err = validate(path)
        if err:
            raise WorldError(err)
        self.path = path
        names = [name for name in PARTS if not (lean and name in self.LEAN_SKIP)]
        n = len(names)
        try:
            # Prefetch raw .pkl bytes on a helper thread so disk I/O overlaps with CPU unpickling.
            from concurrent.futures import ThreadPoolExecutor
            def _read_bytes(p):
                with open(p, "rb") as f:
                    raw = f.read()
                if on_read:
                    on_read(n)
                return raw
            with ThreadPoolExecutor(max_workers=min(8, max(2, len(names)))) as pool:
                futs = [pool.submit(_read_bytes, os.path.join(path, name + ".pkl")) for name in names]
                for i, (name, fut) in enumerate(zip(names, futs)):
                    P(.6 * i / n, f"{name}: unpacking")
                    raw = fut.result()
                    if name == "props":
                        d = startcache.cached(self, "props", (_props,), lambda: _props(raw),
                                              (startcache.source_key("vehicles"), vehicles.SKETCHED))
                    else:
                        d = startcache.loads(raw)
                    self.__dict__.update(d)
                    if on_part:
                        on_part(name, d)
                    P((i + 1) / max(1, n) * 0.6, f"{name}: ok")
                self.stamp = os.path.getmtime(os.path.join(path, "manifest.json"))
                f_surf = pool.submit(zlib.decompress, self.surf)
                f_hgt = pool.submit(zlib.decompress, self.hgt) if getattr(self, "hgt", None) else None
                self.mesh_file = np.memmap(os.path.join(path, "meshes.bin"), dtype=np.uint8, mode="r")
                self.surf = f_surf.result()
                self.hgt = f_hgt.result() if f_hgt is not None else None
        except WorldError:
            raise
        except Exception as e:  # noqa: BLE001
            raise WorldError(f"cannot load world data: {e}") from e
        # worlds built before the plaza colour changed (same VERSION, so not rebuilt) painted squares so close to the bare
        # ground colour that the ground shader drew them as dirt, not paving
        if "plaza" in getattr(self, "area_style", {}):
            self.area_style["plaza"] = (self.area_style["plaza"][0], (176, 172, 166))
        self.hx = getattr(self, 'hx', self.half)
        self.hy = getattr(self, 'hy', self.half)
        self.ncx = int(2 * self.hx / self.cell)
        self.ncy = int(2 * self.hy / self.cell)
        _t = time.perf_counter()
        self._load_terrain()
        import assetshape
        import paving
        import ultrabld
        squares = ultrabld.paved()
        paving.embank(self, squares)
        paving.dig(self, squares)
        self.load_times = {"pickles": _t - _t0, "terrain": time.perf_counter() - _t}
        self.crossings = CrossingMap(getattr(self, "xwalks", ()), getattr(self, "junction_cores", ()))
        _t = time.perf_counter()
        self.turn_paths = {}
        self.crossings.links = {}
        nav = os.path.join(path, "navigation.pkl")
        if navigation and os.path.isfile(nav):
            with open(nav, "rb") as f:
                self.crossings.links, self.turn_paths, conflicts = pickle.load(f)
                self.turn_conflicts = conflicts
                if lean:
                    self.cg = 16.0
                    self.median_cells, tiles = pickle.load(f)
                    self.cgrid = _WallTiles(tiles)
        elif lean:
            with open(os.path.join(path, "buildings.pkl"), "rb") as f:
                self.buildings = pickle.load(f)["buildings"]
            self._build_collision(lambda *_: None, walls_only=True)
            del self.buildings
        from washlots import LOTS
        stops = {(s[0], s[1]) for s in getattr(self, "fuelsites", ())}
        self.wash_bays = {f"osm_wash_{i:03}": (x, z, a) for i, (x, z, a, ax, az) in enumerate(LOTS, 1)
                          if (ax, az) in stops}
        self.wall_offsets = {span[0] for ch in self.chunks.values() for mat, span in ch.get("m", {}).items()
                             if mat in (0, 1, 4, 5, 7, 8, 9, 10, 11)} if not lean else set()
        self.ultra_bays = set()
        self.market_rows, self.market_shells, self.market_supplies = [], set(), []
        self.market_types = []
        if not lean and os.environ.get("SK242_ULTRA_BLD", "1") != "0":
            try:
                ultrabld.apply(self, progress=lambda f, note: P(.6 + .1 * f, note), on_points=on_ultra)
            except Exception as e:  # noqa: BLE001 - the standard buildings stay
                print(f"[ultra] building models not applied: {e}")
        import firestairs
        self.ultra_decks = ultrabld.bridge_decks()
        ultra_key = getattr(self, "ultra_key", None)
        ground_key = (ultra_key, squares, startcache.code_key(
            paving.embank, paving.dig, paving.WALK, World._load_quays, World.flood, World.quay_cut_v, World.th_v))
        paving.lay(self, squares, ground_key)
        roofs = getattr(self, "ultra_roofs", {})
        firestairs.fit(self, roofs)
        self.dgrid, self.pg2 = startcache.cached(self, "surfaces" + ("_lean" if lean else ""),
                                                 (World._platforms, World._add_deck, World._deck_tops, World.th_v, World._load_quays,
                                                  firestairs.fit, firestairs.SCALE), self._platforms, (tuple(roofs.items()), self.stair_heights, self.ultra_decks, [a.get("bank") for a in squares]))
        if getattr(self, "rail_walks", None):
            # Replace both the original and the fitted hall roofs. Neither can span a stairwell.
            import istrail
            istrail.walkways(self)
        if ultra_key and getattr(self, "ultra_shapes", None):
            def obstacles():
                assetshape.install(self)
                return self.posts, self.ledges, self.prop_parts

            self.posts, self.ledges, self.prop_parts = startcache.cached(
                self, "obstacles", (assetshape.install, assetshape._climb, assetshape.BAND, World.apply_deck_heights,
                                    World.deck_h, World._platforms, World._add_deck, World._ground_y_uncached, World._road_surface_height,
                                    paving.lay, paving._paving_cells, paving.LIFT, paving.tread),
                obstacles, (ground_key, self.ultra_decks, startcache.source_key("istrail")))
        else:
            assetshape.install(self)
        if not lean:
            self._build_collision(lambda f, note="": P(0.7 + 0.1 * f, note))
        self.load_times["collision"] = time.perf_counter() - _t
        _t = time.perf_counter()
        self._build_graph(lambda f, note="": P(0.8 + 0.2 * f, note))
        if not lean:
            import kerbparking
            P(.999, "residential parking")
            extra = startcache.cached(self, "kerb_parking", (World.kerb, World._asphalt, World._walls),
                                      lambda: kerbparking.generate(self),
                                      (startcache.source_key("kerbparking"), vehicles.SKETCHED,
                                       tuple(roofs.items()), self.gates, self.market_rows, self.wash_bays))
            self.parked = self.parked + extra
        self.load_times["graph"] = time.perf_counter() - _t
        # Biser–Capitol crossing. Keep the baked start on maps without this median path.
        self.walk_spawn = None
        x, y = 3165.645, 1309.406
        near = self.nearest_walk_point(x, y, 1)
        if near and math.dist(self.edge_point(self.edges[near[0]], near[1])[:2], (x, y)) < 1:
            self.walk_spawn = (x, y, 2.23)              # facing Biser
            self.spawn = (3166.0, 1325.4, 0.65)        # right lane beyond the crossing

    # ---- GPU mesh blob -------------------------------------------------------------
    def mesh_arrays(self, off, n):
        if off >= 1 << 44:                                  # Ultra building models (src/ultrabld.py): chunk arrays held in memory
            return self._ultra.get(off)
        mm = self.mesh_file
        pos = np.frombuffer(mm[off: off + n * 12], dtype=np.float32).reshape(n, 3)
        if (boards := getattr(self, "billboards", None)) is not None:
            pos = boards.filter_furniture_mesh(off, pos)
        uv = np.frombuffer(mm[off + n * 12: off + n * 20], dtype=np.float32).reshape(n, 2)
        col = np.frombuffer(mm[off + n * 20: off + n * 24], dtype=np.uint8).reshape(n, 4)
        if off in getattr(self, "wall_offsets", ()):
            import ultrabld
            pos, uv = ultrabld.ground_walls(self, pos, uv)
        return flagcloth.without_school_cloth(self, pos, col), uv, col

    # ---- surface mask: 0 ground, 1 water, 2 bridge, 3 road
    def surface(self, x, y):
        ix = int((x + self.hx) / self.cell)
        iy = int((y + self.hy) / self.cell)
        if 0 <= ix < self.ncx and 0 <= iy < self.ncy:
            surface = self.surf[iy * self.ncx + ix]
            return 3 if surface == 0 and self.crossings.core(x, y) else surface
        return 0

    def on_zebra(self, x, y):
        return self.crossings.zebra(x, y)

    def _asphalt(self, x, y):
        if getattr(self, "road_surface_tiles", None):
            height = self._road_surface_height(x, y)
            if height and self.surface(x, y) not in (1, 2):
                return height == 6 and not self.on_zebra(x, y)
        return self.surface(x, y) == 3 and not self.kerb(x, y) and not self.on_zebra(x, y)

    MEDIAN_M = 14.0

    def on_island(self, x, y):
        """A traffic island or median: raised or grassy strip with roadway on opposite sides of it (a slip-lane triangle, the strip between carriageways).
        Pedestrians do not choose to stand there (only to cross over it)."""
        cache = getattr(self, "_island_cache", None)
        if cache is not None:
            key = (math.floor(x * 2.0), math.floor(y * 2.0))
            hit = cache.get(key)
            if hit is not None:
                return hit
            prev = getattr(self, "_island_prev", None)
            if prev:
                hit = prev.get(key)
                if hit is not None:
                    if len(cache) >= 65536:
                        self._island_prev = cache
                        cache = self._island_cache = {}
                    cache[key] = hit
                    return hit
        else:
            key = None
        res = False
        if self.kerb(x, y) or self.surface(x, y) == 0:
            for k in range(4):
                dx, dy = math.cos(k * math.pi / 4), math.sin(k * math.pi / 4)
                for r in (3.5, 5.5, 8.0):
                    if self._asphalt(x + dx * r, y + dy * r) and self._asphalt(x - dx * r, y - dy * r):
                        res = True
                        break
                if res:
                    break
        if not res and not self._asphalt(x, y) and not self.on_zebra(x, y):
            res = self._between_carriageways(x, y)
        if cache is not None:
            if len(cache) >= 65536:
                self._island_prev = cache
                cache = self._island_cache = {}
            cache[key] = res
        return res

    def _between_carriageways(self, x, y):
        """The middle of a boulevard: two one-way carriageways running opposite ways, one on each side, with at most MEDIAN_M
        between their asphalt (the ray test above misses the wide ones).  Where a zebra crosses it stays open."""
        grid = getattr(self, "_oneway_grid", None)
        if grid is None:
            grid = self._oneway_grid = {}
            for e in self.edges:
                if not e["ow"] or e["bridge"] or e["tunnel"]:
                    continue
                for (ax, ay), (bx, by) in zip(e["pts"], e["pts"][1:]):
                    r = e["w"] / 2 + self.MEDIAN_M
                    for cx in range(int((min(ax, bx) - r) // 32), int((max(ax, bx) + r) // 32) + 1):
                        for cy in range(int((min(ay, by) - r) // 32), int((max(ay, by) + r) // 32) + 1):
                            grid.setdefault((cx, cy), []).append((ax, ay, bx - ax, by - ay, e["w"] / 2))
        near = []
        for ax, ay, dx, dy, half in grid.get((int(x // 32), int(y // 32)), ()):
            l2 = dx * dx + dy * dy
            t = ((x - ax) * dx + (y - ay) * dy) / l2 if l2 > 1e-6 else -1.0
            if not 0.0 <= t <= 1.0:
                continue
            px, py = ax + dx * t - x, ay + dy * t - y
            d = math.hypot(px, py)
            if max(0., half - 2.5) < d < half + self.MEDIAN_M:          # the drawn asphalt can be narrower than the mapped width
                l = math.sqrt(l2)
                near.append((max(0.0, d - half), px / d, py / d, dx / l, dy / l))
        for i, (g, ux, uy, vx, vy) in enumerate(near):
            for g2, ux2, uy2, vx2, vy2 in near[i + 1:]:
                if vx * vx2 + vy * vy2 < -0.9 and ux * ux2 + uy * uy2 < -0.85 and g + g2 <= self.MEDIAN_M:
                    z = self.crossings.nearest_zebra(x, y, 14.0)
                    return z is None or abs((x - z[0]) * z[3] - (y - z[1]) * z[2]) > z[4] + 0.5
        return False

    def pedestrian_ground(self, x, y):
        cache = getattr(self, "_ped_ground_cache", None)
        if cache is not None:
            key = (math.floor(x * 4.0), math.floor(y * 4.0))
            hit = cache.get(key)
            if hit is not None:
                return hit
            prev = getattr(self, "_ped_ground_prev", None)
            if prev:
                hit = prev.get(key)
                if hit is not None:
                    if len(cache) >= 65536:
                        self._ped_ground_prev = cache
                        cache = self._ped_ground_cache = {}
                    cache[key] = hit
                    return hit
        else:
            key = None
        # A junction's coarse exclusion circle also covers parts of the
        # corner pavements and refuge islands. Follow the baked surface
        # there, retaining the level-aware fallback for bridges and water.
        height = self._road_surface_height(x, y) if getattr(self, "road_surface_tiles", None) else None
        if height and (6 <= height <= 22 or height == 35) and self.surface(x, y) not in (1, 2):
            res = 6 < height <= 22 or (height == 6 and self.on_zebra(x, y))
        elif self.crossings.core(x, y):
            res = False
        else:
            surface = self.surface(x, y)
            if surface == 1:
                res = False
            else:
                res = True
                for ax, ay, bx, by, h0, h1 in getattr(self, "median_cells", {}).get((int(x // 16), int(y // 16)), ()):
                    dx, dy = bx - ax, by - ay
                    t = max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy or 1e-9)))
                    if math.hypot(x - ax - dx * t, y - ay - dy * t) < h0 + (h1 - h0) * t + 0.25:
                        res = False
                        break
                if res:
                    zebra = self.on_zebra(x, y)
                    kerb = self.kerb(x, y)
                    res = (surface != 3 or zebra or kerb) and (zebra or not self.on_island(x, y))
        if cache is not None:
            if len(cache) >= 65536:
                self._ped_ground_prev = cache
                cache = self._ped_ground_cache = {}
            cache[key] = res
        return res

    # ---- static collision: building footprints (edges) + trees/lamps (circles) in hashed grids
    def _build_collision(self, P, walls_only=False):
        self.cg = 16.0
        self.cgrid, self.median_cells, roof_posts = startcache.cached(
            self, "walls", (World._walls,), lambda: self._walls(P),
            (getattr(self, "market_shells", set()), getattr(self, "porches", {}), self.gates,
             getattr(self, "open_shells", set())))
        if getattr(self, "market_rows", None):
            import markets
            markets.counters(self)
        for x, z, a in getattr(self, "wash_bays", {}).values():
            c, s = math.cos(a), math.sin(a)
            for side in (-2.85, 2.85):
                u, v = x-s*side, z+c*side
                wall = (u-4*c, v-4*s, u+4*c, v+4*s)
                for i in range(math.floor((u-4)/self.cg), math.floor((u+4)/self.cg)+1):
                    for j in range(math.floor((v-4)/self.cg), math.floor((v+4)/self.cg)+1):
                        self.cgrid.setdefault((i,j), []).append(wall)
        if not walls_only:
            self._build_points(roof_posts, P)

    def _walls(self, P):
        """-> (building walls by cell, traffic medians by cell, posts on the roofs over underpasses)."""
        g = {}
        cg = self.cg
        nb = len(self.buildings)
        ug = {}                                     # road underpasses: building walls over one stop only what is up on its roof
        self.median_cells = {}
        for u in getattr(self, "underpass", ()) or ():
            for (ax, ay), (bx, by), ra, rb in zip(u["pts"], u["pts"][1:], u["roof"], u["roof"][1:]):
                for cx in range(int((min(ax, bx) - u["hw"]) // cg), int((max(ax, bx) + u["hw"]) // cg) + 1):
                    for cy in range(int((min(ay, by) - u["hw"]) // cg), int((max(ay, by) + u["hw"]) // cg) + 1):
                        ug.setdefault((cx, cy), []).append((ax, ay, bx, by, u["hw"], min(ra, rb)))
            for median in u.get("medians", ()):
                for (ax, ay), (bx, by), h0, h1 in zip(median["pts"], median["pts"][1:], median["half"], median["half"][1:]):
                    reach = max(h0, h1) + 0.25
                    for cx in range(int((min(ax, bx) - reach) // cg), int((max(ax, bx) + reach) // cg) + 1):
                        for cy in range(int((min(ay, by) - reach) // cg), int((max(ay, by) + reach) // cg) + 1):
                            self.median_cells.setdefault((cx, cy), []).append((ax, ay, bx, by, h0, h1))

        def over(x, y):                             # -> roof height if (x, y) is over an underpass, else None
            for ax, ay, bx, by, hw, rf in ug.get((int(x // cg), int(y // cg)), ()):
                dx, dy = bx - ax, by - ay
                t = max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy or 1e-9)))
                if math.hypot(x - ax - dx * t, y - ay - dy * t) < hw:
                    return rf
            return None
        roof_posts = []
        open_shells = getattr(self, "market_shells", set()) | getattr(self, "open_shells", set())
        for bi, b in enumerate(self.buildings):
            if bi in open_shells:
                continue
            ring = b["ring"]
            m = len(ring)
            for i in range(m):
                (ax, ay), (bx, by) = ring[i], ring[(i + 1) % m]
                pieces = [(ax, ay, bx, by)]
                if bi in self.gates:
                    import shapely as sh
                    line = sh.LineString([ring[i], ring[(i + 1) % m]]) - sh.union_all([sh.Polygon(g_) for g_ in self.gates[bi]])
                    pieces = [(*p_.coords[0], *p_.coords[-1]) for p_ in sh.get_parts(line).tolist() if p_.length]
                if ug and ((int(ax // cg), int(ay // cg)) in ug
                           or (int(bx // cg), int(by // cg)) in ug
                           or (int(((ax + bx) / 2) // cg), int(((ay + by) / 2) // cg)) in ug):
                    L = math.hypot(bx - ax, by - ay)
                    n = max(1, int(L / 0.5))
                    pieces, run = [], None
                    for k in range(n):
                        f0, f1 = k / n, (k + 1) / n
                        mx, my = ax + (bx - ax) * (f0 + f1) / 2, ay + (by - ay) * (f0 + f1) / 2
                        rf = over(mx, my)
                        if rf is None:
                            run = run if run is not None else f0
                            continue
                        roof_posts.append((mx, my, 0.3, rf - 0.6, rf + 30.0))
                        if run is not None:
                            pieces.append((ax + (bx - ax) * run, ay + (by - ay) * run, ax + (bx - ax) * f0, ay + (by - ay) * f0))
                            run = None
                    if run is not None:
                        pieces.append((ax + (bx - ax) * run, ay + (by - ay) * run, bx, by))
                for pa in pieces:
                    x0, x1 = (pa[0], pa[2]) if pa[0] <= pa[2] else (pa[2], pa[0])
                    y0, y1 = (pa[1], pa[3]) if pa[1] <= pa[3] else (pa[3], pa[1])
                    for cx in range(int(x0 // cg), int(x1 // cg) + 1):
                        for cy in range(int(y0 // cg), int(y1 // cg) + 1):
                            g.setdefault((cx, cy), []).append(pa)
            if bi % 300 == 0:
                P(0.8 * bi / max(nb, 1), f"building collision {bi}/{nb}")
        return g, self.median_cells, roof_posts

    def ensure_points(self):
        """A lean world (a traffic worker) builds the tree / lamp / post colliders only when it first drives a body itself."""
        if getattr(self, "pgrid", None) is None:
            self._build_points([], lambda *_: None)

    def _build_points(self, roof_posts, P):
        cg = self.cg
        th = self.th
        P(0.8, "trees")
        ta = np.asarray(self.trees, np.float64).reshape(-1, 4)
        import paving
        paving.street_trees(self, ta)
        self.tree_keep = thin_park_trees(ta)                             # False = thinned away: park / wood trees are kept at 0.2x
        kept = ta[self.tree_keep]
        xs, ys = kept[:, 0], kept[:, 1]
        ground = self.th_v(xs, ys).astype(np.float64)                    # (float32 heights, added in float64 as before)
        shrub = kept[:, 3].astype(np.int64) == 255
        pr = np.where(shrub, 0.55, np.where(kept[:, 2] < 3.5, 0.5, 0.65))
        ph = np.where(shrub, 2.2, 9.0)
        pg = _PropGrid(xs, ys, pr, ground - 1.0, ground + ph,
                       (xs // cg).astype(np.int64), (ys // cg).astype(np.int64))
        P(0.95, "trees")
        for lamp in self.lamps:
            x, y = lamp[:2]
            if (x, y) in self.ultra_lamps:
                continue
            t = lamp[2] if len(lamp) > 2 else th(x, y)
            pg.setdefault((int(x // cg), int(y // cg)), []).append((x, y, 0.22, t - 1.0, t + 6.5))
        self.hide_extra, self.broken_extra = {}, []
        self.solid_posts = set()
        for p in list(getattr(self, "posts", ())) + roof_posts:
            x, y, r = p[0], p[1], p[2]
            if len(p) >= 6 and p[5] == "solid":
                self.solid_posts.add((p[0], p[1]))                  # a barrier: never knocked down
            elif len(p) >= 6 and p[5]:
                self.hide_extra[(p[0], p[1])] = tuple(p[5])         # (radius, from, to): signal arm / billboard panel that falls with its pole
            lo, hi = (p[3], p[4]) if len(p) >= 5 else (th(x, y) - 1.0, th(x, y) + 2.4)
            pg.setdefault((int(x // cg), int(y // cg)), []).append((x, y, r, lo, hi))
            if len(p) >= 6 and p[5] != "solid" and p[5] and p[5][1] >= 4.0 and hi - lo > 5.0:
                self.solid_posts.add((x, y))                       # gantry supports never break
        self._synth_signal_posts(pg, th)
        pg.building = False
        self.pgrid = pg
        self.trees = ta                                                  # (x, y, radius, kind): half a million Python tuples become one 15 MB block
        self.broken, self.broken_vis, self.broken_ver = [], [], 0
        self.tree_state, self.fallen, self.shedding = {}, [], {}                            # (x, y) -> (1 stripped | 2 felled, time); trees lying down: see break_point
        P(1.0, "collision ready")

    GROUND_Y = (0.0, 0.07, 0.16, 0.0)
    G = 9.81

    # ---- terrain: 10 m heightfield (bilinear), bridge decks, water
    def _load_terrain(self):
        t = getattr(self, "terrain", None)
        self.tstep = 10.0
        if t:
            self.tnx, self.tny, self.tstep = t["nx"], t["ny"], t["step"]
            self.tgrid = np.frombuffer(t["grid"], dtype=np.float32).reshape(self.tny, self.tnx)
            self.tl = self.tgrid.ravel().tolist()
            self.hilly = bool(t.get("real", False)) or float(np.ptp(self.tgrid)) > 1.0
        else:
            self.tnx, self.tny = 2, 2
            self.tgrid = np.zeros((2, 2), np.float32)
            self.tl = [0.0] * 4
            self.hilly = False
        self._load_quays(t)

    def _add_deck(self, seg):
        ax, ay, bx, by, _, _, hw = seg
        m = abs(hw) + 5.6
        for cx in range(int((min(ax, bx) - m) // 8), int((max(ax, bx) + m) // 8) + 1):
            for cy in range(int((min(ay, by) - m) // 8), int((max(ay, by) + m) // 8) + 1):
                self.dgrid.setdefault((cx, cy), []).append(seg)

    def _platforms(self):
        """-> (bridge deck grid, grid of the stairs, landings and roofs to stand on)."""
        # bridge decks: 8 m hash of centreline segments (x1, y1, x2, y2, h1, h2, half width)
        self.dgrid = {}
        top = self._deck_tops()
        spans = [d["deck"] for d in getattr(self, "ultra_decks", ())]
        rings = [d["ring"] for d in getattr(self, "ultra_decks", ()) if d["ring"]]
        for di, d in enumerate(getattr(self, "decks", ())):
            pts, hs, hw = d["pts"], d["h"], d["hw"]
            if d.get("driven"):
                # The sidewalk strips have their own surface. A rounded
                # deck cap would lift traffic on the approach and below.
                hw = -hw
            for k in range(len(pts) - 1):
                (ax, ay), (bx, by) = pts[k], pts[k + 1]
                if any(self._in_ring((ax + bx) / 2, (ay + by) / 2, ring) for ring in rings):
                    continue                                    # an Ultra bridge brings its own deck
                width = -max(d["widths"][k:k+2]) if d.get("widths") else hw
                self._add_deck((ax, ay, bx, by, hs[k] + top[di], hs[k + 1] + top[di], width))
        for seg in getattr(self, "bridge_walks", ()):
            ax, ay, bx, by = seg[:4]
            if not any(self._in_ring((ax + bx) / 2, (ay + by) / 2, ring) for ring in rings):
                self._add_deck(seg)
        for span in spans:
            for (ax, ay, ha, wa), (bx, by, hb, wb) in zip(span, span[1:]):
                self._add_deck((ax, ay, bx, by, ha, hb, -max(wa, wb)))      # (negative: exactly this wide)

        # Absolute-height paving over a lower road. Index the rendered triangles, including
        # their stair cutouts, in the same grid as bridge segments. Allow for 2 cm stone joints.
        for deck in getattr(self, "ultra_decks", ()):
            if "paving" not in deck:
                continue
            for ax, ha, ay, bx, hb, by, cx, hc, cy in np.frombuffer(deck["paving"], np.float32).reshape(-1, 9).tolist():
                u, v, s, t = bx - ax, by - ay, cx - ax, cy - ay
                det = u*t - v*s
                if abs(det) < 1e-6:
                    continue
                # Limit extrapolation on slivers cut by the paving pattern. A 2 cm joint
                # can otherwise extend a millimetre-wide triangle several metres.
                pad = .025 / abs(det)
                tri = (ax, ay, t/det, -s/det, -v/det, u/det, ha, hb-ha, hc-ha,
                       -min(.05, pad*math.hypot(s, t)), -min(.05, pad*math.hypot(u, v)),
                       1 + min(.05, pad*math.hypot(u-s, v-t)))
                for i in range(int((min(ax, bx, cx)-.025)//8), int((max(ax, bx, cx)+.025)//8)+1):
                    for j in range(int((min(ay, by, cy)-.025)//8), int((max(ay, by, cy)+.025)//8)+1):
                        self.dgrid.setdefault((i, j), []).append(tri)

        # fire escapes / roofs / jump ramps: 8 m hash of walkable surfaces for foot and bike riders (see tools/escapes.py)
        self.pg2 = {}
        plats = list(getattr(self, "plats", ()))
        # Adjoining buildings can start at the very same corner.
        have = {tuple(map(tuple, pl[1])) for pl in plats if pl[0] == 1}
        roofs = []
        for b in getattr(self, "buildings", ()):                    # every other roof is solid too: a fall from a taller roof lands on it, not in it
            ring = b["ring"]
            if b["h"] >= 2.5 and len(ring) >= 3 and tuple(map(tuple, ring)) not in have:
                roofs.append((ring, b["h"]))
        if roofs:
            points = np.array([point for ring, _ in roofs for point in ring], dtype=np.float64)
            lengths = np.array([len(ring) for ring, _ in roofs])
            heights = self.th_v(points[:, 0], points[:, 1]).astype(np.float64)
            bases = np.add.reduceat(heights, lengths.cumsum() - lengths) / lengths
            for (ring, height), base in zip(roofs, bases):
                plats.append((1, [(float(x), float(y)) for x, y in ring], float(base + height)))
        models = {tuple(map(tuple, self.buildings[i]["ring"])): i for i in getattr(self, "ultra_roofs", {})}
        for pl in plats:
            if pl[0] == 0:
                r = math.hypot(pl[5], pl[6])
                x0, x1, y0, y1 = pl[1] - r, pl[1] + r, pl[2] - r, pl[2] + r
            else:
                xs, ys = [q[0] for q in pl[1]], [q[1] for q in pl[1]]
                x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
                pl = (1, pl[1], pl[2], (x0, y0, x1, y1))
                model = models.get(tuple(map(tuple, pl[1])))
                if model is not None:
                    pl += (model,)
            for cx in range(int(x0 // 8), int(x1 // 8) + 1):
                for cy in range(int(y0 // 8), int(y1 // 8) + 1):
                    self.pg2.setdefault((cx, cy), []).append(pl)
        return self.dgrid, self.pg2

    def _roof_at(self, p, x, y):
        if len(p) == 4:
            return p[2]
        import firestairs
        return firestairs.surface(self.ultra_roofs[p[4]], x, y, p[2])

    def plat_h(self, x, y, wy):
        """Highest escape stair / landing / ramp / roof surface at (x, y) that something with its feet at wy can step onto, or None."""
        best = None
        lim = wy + 0.7
        for p in self.pg2.get((int(x // 8), int(y // 8)), ()):
            if p[0] == 0:
                dx, dy = x - p[1], y - p[2]
                s = dx * p[3] + dy * p[4]
                if abs(s) > p[5] or abs(-dx * p[4] + dy * p[3]) > p[6]:
                    continue
                h = p[7] + (p[8] - p[7]) * (s + p[5]) / (2 * p[5])
            else:
                if len(p) == 4 and (p[2] > lim or (best is not None and p[2] <= best)):
                    continue
                b = p[3]
                if x < b[0] or x > b[2] or y < b[1] or y > b[3] or not self._in_ring(x, y, p[1]):
                    continue
                if len(p) > 4 and lim < self.ultra_roofs[p[4]][2] + 1.:
                    continue
                h = self._roof_at(p, x, y)
            if h <= lim and (best is None or h > best):
                best = h
        for x0, y0, x1, y1, h in self.ledges.get((int(x // 2), int(y // 2)), ()):       # steps, plinths, benches (src/assetshape.py)
            if h <= lim and (best is None or h > best) and x0 <= x < x1 and y0 <= y < y1:
                best = h
        return best

    def on_ramp(self, x, y, wy):
        """True on a sloped escape / helipad stair flight (not a flat landing or roof) with the feet at wy."""
        for p in self.pg2.get((int(x // 8), int(y // 8)), ()):
            if p[0] == 0 and abs(p[8] - p[7]) > 0.3:
                dx, dy = x - p[1], y - p[2]
                s = dx * p[3] + dy * p[4]
                if abs(s) <= p[5] and abs(-dx * p[4] + dy * p[3]) <= p[6] and abs(p[7] + (p[8] - p[7]) * (s + p[5]) / (2 * p[5]) - wy) < 0.8:
                    return True
        return False

    gates = {}                                              # building -> outlines of its open doors, where people walk in (src/gtchall.py)

    def plat_wall(self, x, y, wy):
        """A roof taller than the rider's feet is here: its wall blocks (an elevated rider must not walk into a building)."""
        lim = wy + 0.7
        for p in self.pg2.get((int(x // 8), int(y // 8)), ()):
            if p[0] == 1 and (len(p) > 4 or p[2] > lim) and (len(p) == 4 or p[4] not in self.gates):
                b = p[3]
                if b[0] <= x <= b[2] and b[1] <= y <= b[3] and self._in_ring(x, y, p[1]) and self._roof_at(p, x, y) > lim:
                    return True
        return False

    @staticmethod
    def _in_ring(x, y, ring):
        inside = False
        xj, yj = ring[-1]
        for xi, yi in ring:
            if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
                inside = not inside
            xj, yj = xi, yi
        return inside

    def _load_quays(self, t):
        # river quays (tools/quays.py): sparse 1 m tiles of height cuts on top of the 10 m grid, plus a class per post
        q = t.get("quay") if t else None
        self.qidx = None
        self.tgrid_low = self.tgrid                     # the 10 m grid lowered under the quay cuts (far LOD model)
        if q:
            self.qstep, self.qtile = float(q["step"]), int(q["tile"])
            self.qnty, self.qntx = int(q["nty"]), int(q["ntx"])
            m = self.qtile + 1
            self.qidx_a = np.frombuffer(q["idx"], np.int32).reshape(self.qnty, self.qntx)
            self.qd = np.frombuffer(q["d"], np.float32).reshape(-1, m, m)
            self.qcls = np.frombuffer(q["cls"], np.uint8).reshape(-1, m, m)
            self.qidx = self.qidx_a.ravel().tolist()
            self.ql = array.array("f", self.qd.tobytes())      # compact; indexing gives plain floats
            self.hilly = True
            low = self.tgrid.copy()
            span = self.qtile * self.qstep
            for ty, tx in zip(*np.nonzero(self.qidx_a >= 0)):
                dmin = float(self.qd[self.qidx_a[ty, tx]].min())
                j0 = max(0, int((tx * span) // self.tstep) - 1)
                j1 = min(self.tnx - 1, int(((tx + 1) * span) // self.tstep) + 2)
                i0 = max(0, int((ty * span) // self.tstep) - 1)
                i1 = min(self.tny - 1, int(((ty + 1) * span) // self.tstep) + 2)
                low[i0:i1 + 1, j0:j1 + 1] = np.minimum(low[i0:i1 + 1, j0:j1 + 1], self.tgrid[i0:i1 + 1, j0:j1 + 1] + dmin)
            self.tgrid_low = low

    def flood(self, ring):
        """Open water under a moored ship: the quay cuts leave the ground under every building of the map standing."""
        if self.qidx is None:
            return
        import shapely as sh
        area, T, posts = sh.Polygon(ring).buffer(2.0), self.qtile, []
        bank = area.buffer(3.0)                                 # broken lumps of bank between the ship and the quay
        x0, y0, x1, y1 = area.buffer(4.0).bounds
        for ty in range(int((y0 + self.hy) / self.qstep) // T, int((y1 + self.hy) / self.qstep) // T + 1):
            for tx in range(int((x0 + self.hx) / self.qstep) // T, int((x1 + self.hx) / self.qstep) // T + 1):
                k = int(self.qidx_a[ty, tx])
                if k < 0:
                    continue
                iy, ix = np.mgrid[0:T + 1, 0:T + 1]
                x, y = (tx * T + ix) * self.qstep - self.hx, (ty * T + iy) * self.qstep - self.hy
                ground = self.th_v(x.ravel(), y.ravel()).reshape(x.shape) - self.qd[k]      # without the cut
                near = (x > x0) & (x < x1) & (y > y0) & (y < y1)
                col = np.clip((x + self.hx) / self.cell, 0, self.ncx - 1).astype(int)
                row = np.clip((y + self.hy) / self.cell, 0, self.ncy - 1).astype(int)
                river = near & (np.frombuffer(self.surf, np.uint8)[row * self.ncx + col] == 1)      # the map's water beside the building
                posts.append((k, ground, near & (self.qcls[k] == 1), (river | sh.contains_xy(area, x, y) | (self.qcls[k] == 5) & sh.contains_xy(bank, x, y))
                              & (self.qcls[k] != 1)))
        water = [(g + self.qd[k])[wet] for k, g, wet, _ in posts]
        if not water or not sum(map(len, water)):
            return
        level = float(np.median(np.concatenate(water)))
        self.qd, self.qcls = self.qd.copy(), self.qcls.copy()
        for k, ground, _, dry in posts:
            self.qd[k][dry], self.qcls[k][dry] = level - ground[dry], 1
        self.ql = array.array("f", self.qd.tobytes())

    def quay_cut(self, x, y):
        """Height cut of the river quays at (x, y) (<= 0; 0 away from the rivers)."""
        q = self.qidx
        if q is None:
            return 0.0
        fx = (x + self.hx) / self.qstep
        fy = (y + self.hy) / self.qstep
        if fx < 0.0 or fy < 0.0:
            return 0.0
        T = self.qtile
        tx, ty = int(fx) // T, int(fy) // T
        if tx >= self.qntx or ty >= self.qnty:
            return 0.0
        k = q[ty * self.qntx + tx]
        if k < 0:
            return 0.0
        lx, ly = fx - tx * T, fy - ty * T
        ix, iy = int(lx), int(ly)
        if ix >= T:
            ix = T - 1
        if iy >= T:
            iy = T - 1
        u, v = lx - ix, ly - iy
        m = T + 1
        i = (k * m + iy) * m + ix
        g = self.ql
        a = g[i] + (g[i + 1] - g[i]) * u
        b = g[i + m] + (g[i + m + 1] - g[i + m]) * u
        return a + (b - a) * v

    def quay_cut_v(self, x, y):
        """Vectorised quay_cut for numpy arrays."""
        x = np.asarray(x, np.float64)
        y = np.asarray(y, np.float64)
        out = np.zeros(np.broadcast(x, y).shape, np.float64)
        if self.qidx is None:
            return out
        T = self.qtile
        fx = (x + self.hx) / self.qstep
        fy = (y + self.hy) / self.qstep
        tx = np.floor(fx / T).astype(np.int64)
        ty = np.floor(fy / T).astype(np.int64)
        ok = (tx >= 0) & (ty >= 0) & (tx < self.qntx) & (ty < self.qnty)
        ti = np.full(out.shape, -1, np.int64)
        ti[ok] = self.qidx_a[ty[ok], tx[ok]]
        m = ti >= 0
        if not m.any():
            return out
        lx = fx[m] - tx[m] * T
        ly = fy[m] - ty[m] * T
        ix = np.minimum(lx.astype(np.int64), T - 1)
        iy = np.minimum(ly.astype(np.int64), T - 1)
        u, v = lx - ix, ly - iy
        D, k = self.qd, ti[m]
        a = D[k, iy, ix] * (1 - u) + D[k, iy, ix + 1] * u
        b = D[k, iy + 1, ix] * (1 - u) + D[k, iy + 1, ix + 1] * u
        out[m] = a * (1 - v) + b * v
        return out

    def th(self, x, y):
        """Terrain height (bilinear on the 10 m grid); metres above the city-centre elevation."""
        st = self.tstep
        fx = (x + self.hx) / st
        fy = (y + self.hy) / st
        nx, ny = self.tnx, self.tny
        if fx < 0.0:
            fx = 0.0
        elif fx > nx - 1.001:
            fx = nx - 1.001
        if fy < 0.0:
            fy = 0.0
        elif fy > ny - 1.001:
            fy = ny - 1.001
        ix, iy = int(fx), int(fy)
        tx, ty = fx - ix, fy - iy
        g = self.tl
        i = iy * nx + ix
        a = g[i] + (g[i + 1] - g[i]) * tx
        b = g[i + nx] + (g[i + nx + 1] - g[i + nx]) * tx
        if self.qidx is not None:
            return a + (b - a) * ty + self.quay_cut(x, y)
        return a + (b - a) * ty

    def th_v(self, x, y, *, quay=None):
        """Vectorised terrain height for numpy arrays (mesh building)."""
        st = self.tstep
        fx = np.clip((np.asarray(x, np.float64) + self.hx) / st, 0, self.tnx - 1.001)
        fy = np.clip((np.asarray(y, np.float64) + self.hy) / st, 0, self.tny - 1.001)
        ix, iy = fx.astype(np.int64), fy.astype(np.int64)
        tx, ty = fx - ix, fy - iy
        g = self.tgrid
        a = g[iy, ix] * (1 - tx) + g[iy, ix + 1] * tx
        b = g[iy + 1, ix] * (1 - tx) + g[iy + 1, ix + 1] * tx
        if self.qidx is not None:
            if quay is None:
                quay = self.quay_cut_v(x, y)
            return (a * (1 - ty) + b * ty + quay).astype(np.float32)
        return (a * (1 - ty) + b * ty).astype(np.float32)

    _ground_y_prev = None
    _rs_last = (None, None)
    _road_surface_cache = None
    road_surface_tiles = None

    def ground_y(self, x, y):
        """Height of the walkable surface on the ground here: terrain + asphalt / pavement build-up."""
        cache = self._ground_y_cache
        key = (x, y)
        height = cache.get(key, _GROUND_MISS)
        if height is not _GROUND_MISS:
            return height
        prev = self._ground_y_prev
        if prev:
            height = prev.get(key, _GROUND_MISS)
            if height is not _GROUND_MISS:
                if len(cache) >= 32768:
                    self._ground_y_prev = cache
                    cache = self._ground_y_cache = {}
                cache[key] = height
                return height
        height = self._ground_y_uncached(x, y)
        if len(cache) >= 32768:
            self._ground_y_prev = cache
            cache = self._ground_y_cache = {}
        cache[key] = height
        return height

    def _ground_y_uncached(self, x, y):
        st = self.tstep                                         # (th() inlined: this is called thousands of times per frame)
        dx, dy = x + self.hx, y + self.hy
        fx, fy = dx / st, dy / st
        nx = self.tnx
        mx = nx - 1.001
        if fx < 0.0:
            fx = 0.0
        elif fx > mx:
            fx = mx
        my = self.tny - 1.001
        if fy < 0.0:
            fy = 0.0
        elif fy > my:
            fy = my
        ix, iy = int(fx), int(fy)
        tx, ty = fx - ix, fy - iy
        g = self.tl
        i = iy * nx + ix
        gi = g[i]
        gin = g[i + nx]
        a = gi + (g[i + 1] - gi) * tx
        b = gin + (g[i + nx + 1] - gin) * tx
        t = a + (b - a) * ty
        if self.qidx is not None:
            t += self.quay_cut(x, y)
        if self.road_surface_tiles:
            height = self._road_surface_height(x, y)
            if height:
                return t + height * 0.01
        hgt = self.hgt
        if hgt is None:
            return t
        inv_cell = 1.0 / self.cell
        fx, fy = dx * inv_cell, dy * inv_cell
        ix, iy = int(fx), int(fy)
        if 0 <= ix < self.ncx and 0 <= iy < self.ncy:
            k = iy * self.ncx + ix
            he = self._hedge
            if he is None:
                he = self._hedge_mask()
            c = hgt[k] & 3
            if c in (1, 2) or he[k]:                            # resolve asphalt and each side's kerb against the ribbon
                sub = self._hsub.get(k)
                if sub is None:
                    sub = self._hsub_cell(ix, iy, c)
                sx = int((fx - ix) * 4.0)
                sy = int((fy - iy) * 4.0)
                return t + sub[(3 if sy > 3 else sy) * 4 + (3 if sx > 3 else sx)]
            return t + self.GROUND_Y[c]
        return t

    _hedge = None

    def _hedge_mask(self):
        """Cells of the 2 m height-class mask (0 ground, 1 asphalt, 2 pavement) next to a cell of another class. There the
        rendered kerb edge can be anywhere inside the cell, so ground_y looks the class up at 0.5 m from the road geometry."""
        self._hedge, recs, boxes = startcache.cached(self, "hedge", (World._hedge_parts, has_sidewalk), self._hedge_parts,
                                                     (self.KERB_W, sorted(self.FOOT_CLS), self.ROAD_RANK))
        self._hsub = {}
        self._hgrid = _HedgeGrid([(self.edges[i], *rec) for i, *rec in recs], boxes)
        import fastpath  # noqa: F401 - load the compiled kernels now, not in a frame
        return self._hedge

    def _hedge_parts(self):
        h = (np.frombuffer(self.hgt, np.uint8).reshape(self.ncy, self.ncx) & 3)
        e = np.zeros_like(h, dtype=bool)
        e[:, 1:] |= h[:, 1:] != h[:, :-1]
        e[:, :-1] |= h[:, :-1] != h[:, 1:]
        e[1:, :] |= h[1:, :] != h[:-1, :]
        e[:-1, :] |= h[:-1, :] != h[1:, :]
        recs, boxes = [], []                                    # per edge: its data and bounding box; the 16 m cells fill in lazily (_HedgeGrid)
        for i, ed in enumerate(self.edges):                     # the same edges / widths the build rasterised (tools/build_world.py)
            if ed.get("bridge"):
                continue
            base = ed["cls"].replace("_link", "")
            sides = tuple(has_sidewalk(ed, side) for side in (-1, 1))
            asp = None
            if ed.get("drive") or ed.get("walk"):                # asphalt top as tools/roads3d.py y_of() lays it (without its <1 cm jitter)
                asp = 0.04 if base in self.FOOT_CLS else 0.05 + 0.016 * self.ROAD_RANK.get(base, 0)
            if not (any(sides) or asp):
                continue
            sw = ed.get("sw", self.KERB_W)
            width = ed["w"] / 2
            taper = ed.get("taper", (None, None))
            fixed_width = None if any(taper) else width
            reach = width + sum(max(0.0, end[1] - width) for end in taper if end) + (sw if any(sides) else 0.0)
            pts = ed["pts"]
            xs, ys = [p[0] for p in pts], [p[1] for p in pts]
            recs.append((i, sides, sw, asp, fixed_width, reach))
            boxes.append((min(xs) - reach, max(xs) + reach, min(ys) - reach, max(ys) + reach))
        return e.ravel().tobytes(), recs, np.array(boxes, np.float64).reshape(-1, 4)

    FOOT_CLS = {"pedestrian", "footway", "path", "steps", "cycleway", "track"}           # = tools/roads3d.py FOOT / RANK
    ROAD_RANK = {"motorway": 6, "trunk": 5, "primary": 4, "secondary": 3, "tertiary": 2, "unclassified": 1, "residential": 1,
                 "living_street": 0, "service": 0}

    _xg = None

    def _ramp_h(self, x, y):
        """Height of a zebra's dropped kerb at (x, y), 1e9 when not on one: 3 cm at the road edge rising to the
        pavement top over 0.95 m, 2.4 m long along the road (same shape as tools/roads3d.py _kerb_ramps)."""
        if self._xg is None:
            g = {}
            for xw in (getattr(self, "xwalks", None) or ()):
                g.setdefault((int(xw[0] // 16), int(xw[1] // 16)), []).append(xw)
            self._xg = g
        best = 1e9
        for gx in (-1, 0, 1):
            for gy in (-1, 0, 1):
                for xw in self._xg.get((int(x // 16) + gx, int(y // 16) + gy), ()):
                    cx, cy, ax, ay, w = xw[0], xw[1], xw[2], xw[3], xw[4]
                    dx, dy = x - cx, y - cy
                    along = dx * ax + dy * ay
                    lat = abs(dx * ay - dy * ax)
                    if abs(along) <= 1.2 and w / 2 - 0.1 <= lat <= w / 2 + 0.95:
                        f = max(0.0, (lat - w / 2) / 0.95)
                        best = min(best, 0.03 + (self.GROUND_Y[2] - 0.03) * f)
        return best

    def _hsub_cell(self, ix, iy, cls):
        """Surface build-up of the 4 x 4 sub-cells (0.5 m) of one cell, as the 3D roads draw it: the highest asphalt
        ribbon within its half width, else pavement up to KERB_W beyond a city street, else bare ground. Where the road
        geometry finds nothing (junction plates, areas) the 2 m mask's class decides."""
        import fastpath                                         # here: numba takes a second to import, and not every user of this module needs it
        out = array.array("f")
        x0, y0, step = (ix + 0.125) * self.cell - self.hx, (iy + 0.125) * self.cell - self.hy, self.cell / 4
        key = (int(x0 // 16), int(y0 // 16))
        if fastpath.HAVE and key == (int((x0 + 3 * step) // 16), int((y0 + 3 * step) // 16)):
            segs = self._hgrid.arr.get(key, False)
            if segs is False:
                segs = self._hgrid.array(key)
            if segs is not None:
                fastpath.ribbon_tops(x0, y0, step, segs, _TOPS)
                for k, top in enumerate(_TOPS.tolist()):
                    if top == -2.0:
                        out.append(min(self.GROUND_Y[2], self._ramp_h(x0 + (k & 3) * step, y0 + (k >> 2) * step)))
                    else:
                        out.append(top if top >= 0.0 else (self.GROUND_Y[1] if cls == 1 else 0.0))
                self._hsub[iy * self.ncx + ix] = out
                return out
        for j in range(4):
            for i in range(4):
                x = (ix + (i + 0.5) / 4) * self.cell - self.hx
                y = (iy + (j + 0.5) / 4) * self.cell - self.hy
                top, pav = None, False
                for x0, x1, y0, y1, ax, ay, dx, dy, l2, ed, s0, length, width, sides, sw, asp in self._hgrid.get(
                        (int(x // 16), int(y // 16)), ()):
                    if not (x0 <= x <= x1 and y0 <= y <= y1):
                        continue
                    px, py = x - ax, y - ay
                    tt = max(0.0, min(1.0, (px * dx + py * dy) / l2))
                    d = math.hypot(px - dx * tt, py - dy * tt)
                    hw = half_width(ed, s0 + tt * length) if width is None else width
                    if asp is not None and d < hw:
                        if top is None or asp > top:
                            top = asp                           # asphalt wins over pavement; the higher-ranked road on top
                    elif sides[int(dx * py > dy * px)] and d < hw + sw:
                        pav = True
                if top is None and pav:
                    out.append(min(self.GROUND_Y[2], self._ramp_h(x, y)))   # dropped kerb at a zebra (tools/roads3d.py _kerb_ramps)
                else:
                    out.append(top if top is not None else (self.GROUND_Y[cls] if cls == 1 else 0.0))
        self._hsub[iy * self.ncx + ix] = out
        return out

    def _deck_tops(self):
        """Port decks use 6 cm for asphalt and separate raised walk strips.
        Earlier packs use the ranked asphalt heights from roads3d.y_of()."""
        out = []
        br = [e for e in getattr(self, "edges", ()) if e.get("bridge") and len(e["pts"]) >= 2]
        for d in getattr(self, "decks", ()):
            if d.get("driven"):
                out.append(.06)
                continue
            pts = d["pts"]
            mx, my = pts[len(pts) // 2]
            best, bd = 0.0, 4.0
            for e in br:
                for (ax, ay), (bx, by) in zip(e["pts"], e["pts"][1:]):
                    dx, dy = bx - ax, by - ay
                    l2 = dx * dx + dy * dy or 1e-9
                    t = max(0.0, min(1.0, ((mx - ax) * dx + (my - ay) * dy) / l2))
                    dd = math.hypot(mx - ax - dx * t, my - ay - dy * t)
                    if dd < bd:
                        base = e["cls"].replace("_link", "")
                        off = 0.04 if base in self.FOOT_CLS else 0.05 + 0.016 * self.ROAD_RANK.get(base, 0) + 0.01
                        if e.get("drive") and getattr(self, "bridge_walks", None):
                            off = 0.06
                        if dd < bd - 0.5 or off > best:
                            best = off
                        bd = min(bd, dd)
            out.append(best)
        return out

    def deck_h(self, x, y, wy=None):
        """Height of the bridge deck above (x, y), or None."""
        segs = self.dgrid.get((int(x // 8), int(y // 8)))
        if not segs:
            return None
        best, bd, inside = None, 1e18, False
        flight = None
        # the drawn deck carries pavements and a parapet beyond the carriageway half width, and OSM decks often
        # leave small gaps where bridge ways join: be generous, more so where the surface mask says "bridge"
        pad = 2.6 + (3.0 if self.surface(x, y) == 2 else 0.0)
        for seg in segs:
            if len(seg) == 12:
                ax, ay, ux, uy, vx, vy, ha, dh, dk, u_min, v_min, uv_max = seg
                u = (x-ax)*ux + (y-ay)*uy
                v = (x-ax)*vx + (y-ay)*vy
                if u >= u_min and v >= v_min and u + v <= uv_max:
                    height = ha + dh*u + dk*v
                    if (wy is None or height <= wy + .7) and (not inside or height > best):
                        best, inside, flight = height, True, None
                continue
            ax, ay, bx, by, ha, hb, hw = seg
            exact = hw < 0.0
            width = abs(hw)
            hw = -hw if exact else hw + pad
            dx, dy = bx - ax, by - ay
            l2 = dx * dx + dy * dy
            if l2 == 0.0:
                t = 0.0
                within = False
            else:
                t = ((x - ax) * dx + (y - ay) * dy) / l2
                within = 0 <= t <= 1
                if exact and not -0.35 < t * math.sqrt(l2) < math.sqrt(l2) + 0.35:
                    continue                                    # it ends square, as it is drawn
                if t < 0.0:
                    t = 0.0
                elif t > 1.0:
                    t = 1.0
            ex, ey = x - ax - dx * t, y - ay - dy * t
            d2 = ex * ex + ey * ey
            if d2 >= hw * hw:
                continue
            height = ha + (hb - ha) * t
            if wy is not None and height > wy + 0.7:
                continue
            # A neighbouring deck's padding must not steal a lane. Where
            # decks cross, stand on the highest reachable actual surface.
            core = within and d2 <= width * width
            if core != inside:
                take = core
            elif core and best is not None:
                # At a stair turn both flights cover the inside corner.
                # Follow the nearest tread only when they share a landing.
                # Unrelated crossings still use the highest reachable deck.
                joined = flight and width <= 2.5 and (
                    (ax, ay, ha) in flight or (bx, by, hb) in flight)
                take = d2 < bd if joined else height > best
            else:
                take = d2 < bd - 1e-6
            if take:
                bd, best, inside = d2, height, core
                flight = ((ax, ay, ha), (bx, by, hb)) if core and width <= 2.5 else None
        return best

    def apply_deck_heights(self, xs, zs, ground):
        """Raise ground[i] to bridge deck height only at vertices whose 8 m cell actually contains a deck."""
        dg = self.dgrid
        if not dg:
            return
        # Precompute a compact occupied-cell lookup bitmap once for O(1) vectorized NumPy filtering
        occ = getattr(self, "_dgrid_occ", None)
        if occ is None:
            ks = np.asarray(list(dg.keys()), dtype=np.int32)
            x0, y0 = int(ks[:, 0].min()), int(ks[:, 1].min())
            x1, y1 = int(ks[:, 0].max()), int(ks[:, 1].max())
            bm = np.zeros((y1 - y0 + 1, x1 - x0 + 1), dtype=np.bool_)
            bm[ks[:, 1] - y0, ks[:, 0] - x0] = True
            occ = self._dgrid_occ = (x0, y0, x1 - x0 + 1, y1 - y0 + 1, bm)
        x0, y0, w_, h_, bm = occ
        cx = np.floor(xs * 0.125).astype(np.int32) - x0
        cy = np.floor(zs * 0.125).astype(np.int32) - y0
        ok = (cx >= 0) & (cx < w_) & (cy >= 0) & (cy < h_)
        if not ok.any():
            return
        idx = np.flatnonzero(ok)
        hit = idx[bm[cy[idx], cx[idx]]]
        if not hit.size:
            return
        deck_h = self.deck_h
        for i in hit.tolist():
            deck = deck_h(float(xs[i]), float(zs[i]))
            if deck is not None and deck > ground[i]:
                ground[i] = deck

    def level(self, x, y, wy, plat=False, *, ground=None):
        """Surface that something whose feet are at absolute height `wy` stands on: deck if on / above it, else ground.
        plat=True (people and bikes): fire escapes, roofs and jump ramps count too.
        ground can reuse a terrain sample for the exact same point."""
        d = self.deck_h(x, y, wy) if self.dgrid else None
        g = self.ground_y(x, y) if ground is None else ground
        if d is not None and wy >= d - 0.7 and d > g:          # (a deck profile running on below the street at a bridge end is buried: the street wins)
            g = d
        if plat and self.pg2:
            h = self.plat_h(x, y, wy)
            if h is not None and h > g:
                return h
        return g

    def wet(self, x, y, wy):
        """In ground-level water (river / lake), also under a bridge, unless standing on a deck or a road."""
        if self.hgt is None:
            return self.surface(x, y) == 1
        ix = int((x + self.hx) / self.cell)
        iy = int((y + self.hy) / self.cell)
        if not (0 <= ix < self.ncx and 0 <= iy < self.ncy):
            return False
        k = iy * self.ncx + ix
        if not (self.hgt[k] & 4) or self.surf[k] == 3:
            return False
        d = self.deck_h(x, y) if self.dgrid else None
        if self.surf[k] == 2 and d is None:
            return False                                     # a bridge without a 3D deck: drive across at ground level
        if d is not None and wy >= d - 0.9:
            return False                                     # standing on the deck (its ends dip to bank level: never "in the river")
        return wy <= self.th(x, y) + 0.6

    def slope_at(self, x, y, dx, dy, wy, d=1.2):
        """Rise over run of the surface in direction (dx, dy) (unit vector)."""
        return (self.level(x + dx * d, y + dy * d, wy) - self.level(x - dx * d, y - dy * d, wy)) / (2 * d)

    def edges_near(self, x, y, r):
        if not hasattr(self, "cgrid"):
            return ()
        return _nearby(self.cgrid, self.cg, x, y, r)

    def tree_info(self, x, y):
        """(radius, kind) of the tree row at (x, y) in self.trees (its look is picked from them, see treegen.pick)."""
        trees = getattr(self, "trees", None)
        if trees is None or not len(trees):
            return (3.0, 0)
        if not isinstance(trees, np.ndarray):
            trees = self.trees = np.asarray(trees, np.float64).reshape(-1, 4)
        idx = getattr(self, "_tree_x_idx", None)
        if idx is None or len(idx[0]) != len(trees):
            order = np.argsort(trees[:, 0], kind="mergesort")
            idx = self._tree_x_idx = (trees[order, 0], order)
        tx, order = idx
        xv = tx.dtype.type(x)
        yv = trees.dtype.type(y)
        lo = int(np.searchsorted(tx, xv, side="left"))
        hi = int(np.searchsorted(tx, xv, side="right"))
        if hi > lo:
            cand = order[lo:hi]
            hit = cand[trees[cand, 1] == yv]
            if len(hit):
                r0 = int(hit[0])
                return (float(trees[r0, 2]), int(trees[r0, 3]))
        return (3.0, 0)

    def has_tree(self, x, y):
        """True when (x, y) is a real row of self.trees (a prop collider that is not a tree must never shed or fell one)."""
        trees = getattr(self, "trees", None)
        if trees is None or not len(trees):
            return False
        self.tree_info(x, y)                         # builds the x index
        tx, order = self._tree_x_idx
        tr = self.trees
        lo = int(np.searchsorted(tx, tx.dtype.type(x), side="left"))
        hi = int(np.searchsorted(tx, tx.dtype.type(x), side="right"))
        return hi > lo and bool((tr[order[lo:hi], 1] == tr.dtype.type(y)).any())

    def tree_hit(self, e, impact, nx, ny):
        """A car runs into a tree (impact in m/s): the first real hit strips its leaves ("shed"), a later hard one fells it ("fall")."""
        k, now = (e[0], e[1]), time.monotonic()
        if not self.has_tree(e[0], e[1]):
            return None
        st = self.tree_state.get(k)
        if st is None:
            if impact > 2.5:
                self.tree_state[k] = (1, now)
                import treegen
                r, kind = self.tree_info(e[0], e[1])
                sp, v, yaw, sc, tint = treegen.pick(e[0], e[1], r, kind)
                hh, rr = treegen.extent(sp, v)
                self.shedding[k] = (e[0], e[1], sp, v, yaw, sc, now, hh, rr,
                                    treegen.leaf_col(e[0], e[1], r, kind), tint)   # drawn on its own while the leaves go
                return "shed"
        elif st[0] == 1 and impact > 6.0 and now - st[1] > 0.8:
            return "fall"
        return None

    SHED_T = 2.2                                   # seconds a stripped tree takes to lose its leaves, top to bottom

    def shed_done(self):
        """Trees whose leaves are all gone by now: back into the chunk meshes (as bare trees). Returns their (x, y)."""
        now = time.monotonic()
        out = [k for k, s in self.shedding.items() if now - s[6] > self.SHED_T]
        for k in out:
            del self.shedding[k]
        return out

    def tree_leaf_col(self, x, y):
        import treegen
        r, kind = self.tree_info(x, y)
        return treegen.leaf_col(x, y, r, kind)

    def manifest_sig(self):
        """Stable cache key for runtime sidecars derived solely from the baked world."""
        sig = getattr(self, "_manifest_sig", None)
        if sig is not None:
            return sig
        path = getattr(self, "path", None)
        if not path:
            return None
        try:
            with open(os.path.join(path, "manifest.json"), "rb") as f:
                sig = f.read()
        except OSError:
            return None
        self._manifest_sig = sig
        return sig

    def init_billboards(self):
        if getattr(self, "billboards", None) is None:
            from billboards import Billboards
            self.billboards = Billboards(self)

    def break_point(self, e, fall=None, silent=False):
        """A car knocked this tree / post / prop over: it stops colliding and its mesh triangles are hidden."""
        cg = self.cg
        direction = None
        if fall is not None:
            length = math.hypot(fall[0], fall[1])
            if math.isfinite(length) and length > 1e-6:
                direction = (fall[0] / length, fall[1] / length)
        seed = int(e[0] * 37 + e[1] * 91) & 0xffff
        g0 = None
        bush = False
        if e[2] >= 0.45:
            g0 = self.ground_y(e[0], e[1])
            tree = e[4] - max(e[3], g0 - 0.3) > 8       # (`lo` of low props reaches far below the ground)
            if not tree and e[2] <= 0.65 and int(self.tree_info(e[0], e[1])[1]) == 255:
                tree = True
                bush = True
        else:
            tree = False
        if tree and len(getattr(self, "trees", ())) and not self.has_tree(e[0], e[1]):
            tree = False                                # a tall pole / mast is not a tree: no fallen tree model, no leaves
            bush = False
        if e[4] - e[3] <= 5.0:
            hgt = e[4] - e[3]
        else:
            if g0 is None:
                g0 = self.ground_y(e[0], e[1])
            hgt = e[4] - max(e[3], g0 - 0.3)
        if direction is None:
            if tree:
                angle = (int(e[0] * 13 + e[1] * 7) % 628) / 100.0
                direction = (math.cos(angle), math.sin(angle))
            else:
                angle = math.radians(seed % 360)
                direction = (math.cos(angle), -math.sin(angle))  # default orientation matches the former post wreck heading
        if getattr(self, "mp_out", None) is not None:
            self.mp_out.append((e[0], e[1], direction[0], direction[1]))  # multiplayer: the other players break it too (mpgame)
        cell = self.pgrid.get((int(e[0] // cg), int(e[1] // cg)))
        if cell and e in cell:
            cell.remove(e)
        for part in self.prop_parts.get((e[0], e[1]), ()):  # a long bench goes as a whole
            cell = self.pgrid.get((int(part[0] // cg), int(part[1] // cg)))
            if cell and part in cell:
                cell.remove(part)
        boards = getattr(self, "billboards", None)
        if boards is not None and boards.break_at(e[0], e[1], direction):
            self.broken.append((e[0], e[1], e[2], e[4], "billboard", seed, *direction))
            return
        bk = "hidden" if silent else ("bush" if bush else ("tree" if tree else ("post" if hgt > 5.0 else "mid")))
        rec = (e[0], e[1], 4.2 if tree else max(0.7, e[2] + 0.5), e[4] + (6 if tree else 0.5),
               bk, seed, direction[0], direction[1])
        self.broken.append(rec)
        litter = getattr(self, "litter", None)
        if litter is not None and not silent:
            if litter.knock(e[0], e[1], *(fall or direction)) or abs(e[2] - 0.25) < 0.005:   # (one of the baked bins)
                litter.spill(e[0], e[1], *direction)
        if not silent and bk not in ("bush", "mid"):
            if not hasattr(self, "broken_vis"):
                self.broken_vis = []
            self.broken_vis.append((*rec, time.monotonic()))
        hx = self.hide_extra.get((e[0], e[1]))
        if hx:
            if g0 is None:
                g0 = self.ground_y(e[0], e[1])
            self.broken_extra.append((e[0], e[1], hx[0], g0 + hx[1], g0 + hx[2]) + ((e[0] + hx[3], e[1] + hx[4]) if len(hx) > 3 else ()))
        if tree:
            now = time.monotonic()
            bare = self.tree_state.get((e[0], e[1]), (0,))[0] == 1       # stripped by an earlier hit: it falls without leaves
            self.tree_state[(e[0], e[1])] = (2, now)
            self.shedding.pop((e[0], e[1]), None)
            import treegen
            r, kind = self.tree_info(e[0], e[1])
            sp, v, yaw, sc, tint = treegen.pick(e[0], e[1], r, kind)
            if fall is None:
                a = (int(e[0] * 13 + e[1] * 7) % 628) / 100.0
                fall = (math.cos(a), math.sin(a))
            else:
                fall = direction
            self.fallen.append((e[0], e[1], sp, v, yaw, sc, fall[0], fall[1], now, bare, tint))
        self.broken_ver += 1

    def _synth_signal_posts(self, pg, th):
        """Worlds built before the road builder emitted collision posts for traffic-light poles and gantries: derive them from the
        signal heads (a pole under every head, two supports under every multi-lane gantry beam).  Skipped once the world has them."""
        heads = getattr(self, "signal_heads", None) or ()
        if not heads or any(len(p) >= 5 and 0.09 < p[2] < 0.11 for p in getattr(self, "posts", ())):
            return
        cg, edges = self.cg, getattr(self, "edges", ())
        old = {}                                                  # 1.4 m hash of every post so far: `free` looks at 9 cells, not at every post (was ~1e9 steps)
        for p in getattr(self, "posts", ()):
            old.setdefault((int(p[0] // 1.4), int(p[1] // 1.4)), []).append((p[0], p[1]))

        def free(x, y):
            cx, cy = int(x // 1.4), int(y // 1.4)
            return not any(abs(x - ox) < 0.7 and abs(y - oy) < 0.7
                           for i in (cx - 1, cx, cx + 1) for j in (cy - 1, cy, cy + 1) for ox, oy in old.get((i, j), ()))

        def add(x, y, r, hi, hide=None):
            g0 = th(x, y)
            if hide:
                self.hide_extra[(x, y)] = hide
            pg.setdefault((int(x // cg), int(y // cg)), []).append((x, y, r, g0 - 1.0, g0 + hi))
            old.setdefault((int(x // 1.4), int(y // 1.4)), []).append((x, y))
        gantries = {}
        for h in heads:
            key, x, y, z = h[1], h[2], h[3], h[4]
            if z >= 4.5 and key is not None:
                gantries.setdefault(key // 2 if isinstance(key, int) else key[0], []).append(h)
            elif free(x, y):
                add(x, y, 0.1, 3.5 if key is not None else 2.9)
        for ei, hs in gantries.items():
            if len(hs) < 2 or not 0 <= ei < len(edges):
                continue
            mx, my = sum(h[2] for h in hs) / len(hs), sum(h[3] for h in hs) / len(hs)
            pts, best = edges[ei]["pts"], None
            for (ax, ay), (bx, by) in zip(pts, pts[1:]):
                dx, dy = bx - ax, by - ay
                l2 = dx * dx + dy * dy
                if l2 < 1e-9:
                    continue
                t = max(0.0, min(1.0, ((mx - ax) * dx + (my - ay) * dy) / l2))
                d = math.hypot(mx - ax - dx * t, my - ay - dy * t)
                if best is None or d < best[0]:
                    best = (d, ax + dx * t, ay + dy * t, -dy / math.sqrt(l2), dx / math.sqrt(l2))
            if best is None:
                continue
            _d, cx, cy, nx, ny = best
            half = edges[ei]["w"] / 2 + 1.05
            sup = [(cx + nx * half, cy + ny * half), (cx - nx * half, cy - ny * half)]
            for (x, y), (ox, oy) in zip(sup, sup[::-1]):
                if free(x, y):
                    add(x, y, 0.2, 6.1, (0.9, 4.0, 6.7, ox - x, oy - y))
                    self.solid_posts.add((x, y))

    def drop_signs_on_asphalt(self):
        """Nothing but marking paint may stand on the finished asphalt.  Props placed before the road builder knew the real carriageway
        (nominal OSM widths: junction mouths, turn pockets, widened lanes) are taken away at load: street trees leave the tree list, signs,
        lamps, benches, bins and other posts are broken silently (no collision, mesh hidden).  Gantry supports and large props
        (r > 1.3) and props on bridge decks stay.  Returns how many."""
        if getattr(self, "_signs_dropped", None) is not None:
            return self._signs_dropped
        if self.broken or self.broken_ver:                       # (not a fresh world: work it out for this one)
            self._signs_dropped = self._drop_signs()[0]
            return self._signs_dropped
        fresh = []

        def build():
            fresh.append(1)
            return self._drop_signs()
        n, trees, dropped, state = startcache.cached(
            self, "asphalt", (World._drop_signs, World._asphalt, World.surface, World.kerb, World._kerb_grid, World.break_point,
                              World._ground_y_uncached, World._hsub_cell, World._build_points, World._synth_signal_posts,
                              World.on_zebra, World._road_surface_height, thin_park_trees, CrossingMap, _HedgeGrid, _KerbGrid), build)
        if not fresh:
            now = time.monotonic()
            if len(trees):
                trees = np.asarray(trees)
                self.tree_keep[trees[trees < len(self.tree_keep)]] = False       # (the traffic worker has no courtyard trees)
            for e in dropped:
                cell = self.pgrid.get((int(e[0] // self.cg), int(e[1] // self.cg)))
                if cell and e in cell:
                    cell.remove(e)
            self.broken, self.broken_extra, self.broken_ver, fallen, stumps = state
            self.fallen = [(*f[:8], now, *f[9:]) for f in fallen]
            self.tree_state = {k: (v[0], now) for k, v in stumps.items()}
        # Index the startup prefix once, before the streamer workers begin.
        # Damage during play is appended and must be considered immediately.
        cells = {}
        for record in self.broken:
            if record[4] not in ("billboard", "tree"):
                cells.setdefault((int(record[0]//120), int(record[1]//120)), []).append(record)
        self._hidden_cells = cells, len(self.broken)
        self._signs_dropped = n
        return n

    def _drop_signs(self):
        """-> (how many, rows of the dropped trees, dropped colliders, what break_point left behind)."""
        mp, self.mp_out = getattr(self, "mp_out", None), None
        n = 0
        rows, dropped = [], []
        tk = getattr(self, "tree_keep", None)
        gone = set()
        if tk is not None and len(self.trees) == len(tk):
            ta = self.trees
            for i in np.flatnonzero(tk):
                x, y = float(ta[i, 0]), float(ta[i, 1])
                if self._asphalt(x, y):
                    tk[i] = False
                    rows.append(int(i))
                    gone.add((x, y))
        cand = [e for cell in list(dict.values(self.pgrid)) for e in list(cell)
                if (e[2] <= 1.3 or (e[2] == 1.5 and abs(e[4] - e[3] - 3.4) < 0.01))  # includes fill.py garden sheds
                and (e[0], e[1]) not in self.solid_posts and e[3] < self.th(e[0], e[1]) + 0.5]     # (props on bridge decks start above the ground)
        for e in sorted(cand, key=lambda e: (e[0] // 300, e[1] // 300)):     # tile by tile: surface and height caches do not thrash
            if (e[0], e[1]) in gone:
                cell = self.pgrid.get((int(e[0] // self.cg), int(e[1] // self.cg)))
                if cell and e in cell:
                    cell.remove(e)
                dropped.append(e)
                n += 1
            elif ((e[2] <= 1.3 and self._asphalt(e[0], e[1])) or
                  (self.road_surface_tiles and self._road_surface_height(e[0], e[1]) == 6)):
                # Finished half-metre asphalt also covers pockets missed by the coarse land-use mask.
                self.break_point(e, silent=True)
                dropped.append(e)
                n += 1
        self.mp_out = mp
        return n, np.array(rows, np.int64), dropped, (self.broken, self.broken_extra, self.broken_ver, self.fallen, self.tree_state)

    def hide_broken(self, pos, bb):
        """Collapse the triangles of broken props inside one chunk mesh (all 3 vertices near the prop)."""
        # Trees are removed by tree_state in Streamer. Their canopy must not erase nearby street furniture.
        records = self.broken
        if bb is not None and hasattr(self, "_hidden_cells"):
            cells, count = self._hidden_cells
            records = records[count:]
            for x in range(int((bb[0]-5)//120), int((bb[2]+5)//120)+1):
                for z in range(int((bb[1]-5)//120), int((bb[3]+5)//120)+1):
                    records.extend(cells.get((x,z), ()))
        near = [b for b in records if b[4] not in ("billboard", "tree") and
                (bb is None or (bb[0] - 5 < b[0] < bb[2] + 5 and bb[1] - 5 < b[1] < bb[3] + 5))]
        extra = [b for b in self.broken_extra if bb is None or (bb[0] - 5 < b[0] < bb[2] + 5 and bb[1] - 5 < b[1] < bb[3] + 5)]
        if not near and not extra:
            return pos
        t = pos[: len(pos) - len(pos) % 3].reshape(-1, 3, 3)
        kill = np.zeros(len(t), bool)
        # Large meshes are ordered by building. Reject entire runs of triangles
        # before applying the original first-corner test to the remaining ones.
        first = t[:, 0, ::2]
        if len(t) >= 4096 and len(near)+len(extra) >= 3:
            starts = np.arange(0, len(t), 256)
            lo_x, lo_z = np.minimum.reduceat(first, starts, axis=0).T
            hi_x, hi_z = np.maximum.reduceat(first, starts, axis=0).T
        else:
            starts = None

        def candidates(x, z, radius):
            begin, end = 0, len(t)
            if starts is not None:
                blocks = starts[((lo_x-x) < radius) & ((hi_x-x) > -radius) &
                                ((lo_z-z) < radius) & ((hi_z-z) > -radius)]
                if not len(blocks):
                    return blocks
                begin, end = blocks[0], blocks[-1]+256
            points = first[begin:end]
            return begin + np.flatnonzero((np.abs(points[:,0]-x) < radius) & (np.abs(points[:,1]-z) < radius))

        for bx, by, r, hi, *_k in near:
            cand = candidates(bx, by, r)
            if not len(cand):
                continue
            tc = t[cand]
            d2 = (tc[:, :, 0] - bx) ** 2 + (tc[:, :, 2] - by) ** 2
            kill[cand[np.all(d2 < r * r, axis=1) & np.all(tc[:, :, 1] < hi, axis=1)]] = True
        for bx, by, r, lo, hi, *arm in extra:                             # the part high above the ground: a signal arm (a segment), a billboard panel (a disc)
            ex, ey = arm if arm else (bx, by)
            rr = r + math.hypot(ex - bx, ey - by)
            cand = candidates(bx, by, rr)
            if len(cand):
                tc = t[cand]
                sx, sy = ex - bx, ey - by
                l2 = sx * sx + sy * sy or 1.0
                u = np.clip(((tc[:, :, 0] - bx) * sx + (tc[:, :, 2] - by) * sy) / l2, 0.0, 1.0) if arm else 0.0
                d2 = (tc[:, :, 0] - bx - sx * u) ** 2 + (tc[:, :, 2] - by - sy * u) ** 2
                kill[cand[np.all((d2 < r * r) & (tc[:, :, 1] > lo) & (tc[:, :, 1] < hi), axis=1)]] = True
        if kill.any():
            pos = pos.copy()
            pos[:3*len(t)].reshape(-1,3,3)[kill] = 0.
        return pos

    def points_near(self, x, y, r):
        return _nearby(self.pgrid, self.cg, x, y, r)

    # ---- routing graph
    def _build_graph(self, P=lambda f, note='': None):
        self.sg = 64.0
        for i, e in enumerate(self.edges):
            e["i"] = i
        self.out, self.walk_out, self.main, self.drive_cells, self.walk_cells = startcache.cached(
            self, "graph", (World._graph, World._main_net), lambda: self._graph(P),
            tuple(e["i"] for e in self.edges if e.get("walk")) if getattr(self, "bank", None) is not None else None)      # (paving.embank closes ramps)

    def _graph(self, P):
        self.out = {}          # node -> [(edge, dir)] for driving
        self.walk_out = {}
        for i, e in enumerate(self.edges):
            if e["drive"]:
                self.out.setdefault(e["a"], []).append((i, 1))
                if not e["ow"]:
                    self.out.setdefault(e["b"], []).append((i, -1))
            if e["walk"]:
                self.walk_out.setdefault(e["a"], []).append((i, 1))
                self.walk_out.setdefault(e["b"], []).append((i, -1))
        self.main = self._main_net()
        P(0.2, 'routing graph')
        sg = self.sg
        self.drive_cells, self.walk_cells = {}, {}
        for i, e in enumerate(self.edges):
            cells = {(int(x // sg), int(y // sg)) for x, y in e["pts"]}
            for k in range(len(e["pts"]) - 1):
                (ax, ay), (bx, by) = e["pts"][k], e["pts"][k + 1]
                cells.add((int((ax + bx) / 2 // sg), int((ay + by) / 2 // sg)))
            for c in cells:
                if e["drive"] and e["cls"] not in ("service", "living_street") and e["len"] > 12 and e["a"] in self.main and e["b"] in self.main:
                    self.drive_cells.setdefault(c, []).append(i)
                if e["walk"] and e["cls"] not in ("steps",):
                    self.walk_cells.setdefault(c, []).append(i)
        return self.out, self.walk_out, self.main, self.drive_cells, self.walk_cells

    def _main_net(self):
        """Nodes of the largest strongly connected part of the driving graph: from each of them every other one can be
        reached under the one-way rules.  Traffic is born and routed only here, so no car starts in a closed-off pocket."""
        rev = {}
        for n, lst in self.out.items():
            for ei, d in lst:
                e = self.edges[ei]
                rev.setdefault(e["b"] if d == 1 else e["a"], []).append(n)
        order, seen = [], set()
        for n0 in self.out:                                   # Kosaraju, iterative: finishing order on the graph ...
            if n0 in seen:
                continue
            seen.add(n0)
            st = [(n0, iter(self.out.get(n0, ())))]
            while st:
                n, it = st[-1]
                for ei, d in it:
                    e = self.edges[ei]
                    m = e["b"] if d == 1 else e["a"]
                    if m not in seen:
                        seen.add(m)
                        st.append((m, iter(self.out.get(m, ()))))
                        break
                else:
                    st.pop()
                    order.append(n)
        best, seen = set(), set()
        for n0 in reversed(order):                            # ... then components on the reversed graph
            if n0 in seen:
                continue
            comp, st = {n0}, [n0]
            seen.add(n0)
            while st:
                for m in rev.get(st.pop(), ()):
                    if m not in seen:
                        seen.add(m)
                        comp.add(m)
                        st.append(m)
            if len(comp) > len(best):
                best = comp
        return best

    KERB_CLS = {"motorway", "trunk", "primary", "secondary", "tertiary", "unclassified", "residential", "living_street",
                "primary_link", "secondary_link", "tertiary_link", "trunk_link"}
    KERB_W, KERB_H = 2.0, 0.16                     # pavement width / height, same as tools/roads3d.py

    def _road_surface_height(self, x, y):
        ix = int(x * 2.0) if x >= 0.0 else math.floor(x * 2.0)
        iy = int(y * 2.0) if y >= 0.0 else math.floor(y * 2.0)
        tx, ty = ix // 600, iy // 600
        key = (tx, ty)
        last_k, tile = self._rs_last
        if key != last_k:
            cache = self._road_surface_cache
            if cache is None:
                cache = self._road_surface_cache = {}
            tile = cache.get(key)
            if tile is None:
                data = self.road_surface_tiles.get(key)
                if data is None:
                    return None
                if len(cache) >= 512:
                    cache.pop(next(iter(cache)))
                tile = cache[key] = zlib.decompress(data)
            self._rs_last = (key, tile)
        return tile[(iy - ty * 600) * 600 + (ix - tx * 600)]

    def warm_near(self, x, y, radius=320.0):
        """Pre-warm lazy road-surface, kerb, and wall tiles around (x, y) so first-entry ticks never stall."""
        if getattr(self, "road_surface_tiles", None):
            ix0, ix1 = math.floor((x - radius) * 2.0) // 600, math.floor((x + radius) * 2.0) // 600
            iy0, iy1 = math.floor((y - radius) * 2.0) // 600, math.floor((y + radius) * 2.0) // 600
            cache = self._road_surface_cache
            if cache is None:
                cache = self._road_surface_cache = {}
            for tx in range(ix0, ix1 + 1):
                for ty in range(iy0, iy1 + 1):
                    key = (tx, ty)
                    if key not in cache:
                        data = self.road_surface_tiles.get(key)
                        if data is not None:
                            cache[key] = zlib.decompress(data)
        if getattr(self, "_kg", None) is not None:
            s = self._kg.TILE * 16
            tx0, tx1 = int((x - radius) // s), int((x + radius) // s)
            ty0, ty1 = int((y - radius) // s), int((y + radius) // s)
            for tx in range(tx0, tx1 + 1):
                for ty in range(ty0, ty1 + 1):
                    if (tx, ty) not in self._kg.tiles:
                        self._kg._fill(tx, ty)
        if isinstance(getattr(self, "cgrid", None), _WallTiles):
            s = 256.0
            tx0, tx1 = int((x - radius) // s), int((x + radius) // s)
            ty0, ty1 = int((y - radius) // s), int((y + radius) // s)
            for tx in range(tx0, tx1 + 1):
                for ty in range(ty0, ty1 + 1):
                    self.cgrid.get((tx * 16, ty * 16))

    def _kerb_grid(self):
        recs, boxes = [], []                                    # per edge: its data and bounding box; the 16 m cells fill in lazily (_KerbGrid)
        for e in self.edges:
            if not e["drive"] or e["bridge"]:
                continue
            sides = tuple(has_sidewalk(e, side) for side in (-1, 1))
            sw = e.get("sw", self.KERB_W) if any(sides) else 0.0
            taper = e.get("taper", (None, None))
            base = e["w"] / 2
            fixed_width = None if e.get("candidate_taper") or any(taper) else base
            reach = base + sum(max(0.0, end[1] - base) for end in taper if end) + sw + 1
            if profile := e.get("candidate_taper"):
                reach += max(0.0, -profile[5])
            xs, ys = [p[0] for p in e["pts"]], [p[1] for p in e["pts"]]
            recs.append((e, sides, sw, fixed_width, reach))
            boxes.append((min(xs) - reach, max(xs) + reach, min(ys) - reach, max(ys) + reach))
        self._kg = _KerbGrid(recs, np.array(boxes, np.float64).reshape(-1, 4))

    def kerb(self, x, y):
        """True when (x, y) is on a raised pavement beside a city street (and not on any road's asphalt)."""
        if getattr(self, "road_surface_tiles", None):
            height = self._road_surface_height(x, y)
            if height is not None:
                return height > 10
        if self.crossings.cores and self.crossings.core(x, y):
            return False
        if getattr(self, "_kg", None) is None:
            self._kerb_grid()
        on = False
        for ax, ay, dx, dy, l2, e, s0, length, fixed_width, sides, sw in self._kg.get((int(x // 16), int(y // 16)), ()):
            t = max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / l2))
            d = math.hypot(x - ax - dx * t, y - ay - dy * t)
            hw = half_width(e, s0 + t * length) if fixed_width is None else fixed_width
            if d < hw:
                return False                           # asphalt of some road wins (junctions)
            if on or d >= hw + sw or not sides[int(dx * (y - ay) > dy * (x - ax))]:
                continue
            if sw > self.KERB_W:
                px, py = ax + dx * t, ay + dy * t
                edge_end = min(math.hypot(px - qx, py - qy) for qx, qy in (e["pts"][0], e["pts"][-1]))
                sw = self.KERB_W + (sw - self.KERB_W) * min(1.0, max(0.0, (edge_end - 10.0) / 6.0))
            if d < hw + sw:
                on = True
        return on

    def edge_point(self, e, s):
        """Position & unit tangent at distance s along the stored direction of edge e."""
        cum, pts = e["cum"], e["pts"]
        i = min(max(bisect.bisect_right(cum, s) - 1, 0), len(pts) - 2)
        seg = cum[i + 1] - cum[i] or 1.0
        t = min(max((s - cum[i]) / seg, 0.0), 1.0)
        ax, ay = pts[i]
        bx, by = pts[i + 1]
        dx, dy = bx - ax, by - ay
        d = math.hypot(dx, dy) or 1.0
        return ax + dx * t, ay + dy * t, dx / d, dy / d

    def nearest_drive_point(self, x, y, radius=400):
        best, res = 1e18, None
        sg = self.sg
        for cx in range(int((x - radius) // sg), int((x + radius) // sg) + 1):
            for cy in range(int((y - radius) // sg), int((y + radius) // sg) + 1):
                for ei in self.drive_cells.get((cx, cy), ()):
                    e = self.edges[ei]
                    for k in range(len(e["pts"]) - 1):
                        ax, ay = e["pts"][k]
                        bx, by = e["pts"][k + 1]
                        mx, my = (ax + bx) / 2, (ay + by) / 2
                        d = (mx - x) ** 2 + (my - y) ** 2
                        if d < best:
                            best, res = d, (mx, my, math.atan2(by - ay, bx - ax))
        return res

    def nearest_walk_point(self, x, y, radius=60):
        """-> (edge index, s) of the closest walkable edge point (for putting pedestrians back on the paths)."""
        best, res = 1e18, None
        sg = self.sg
        for cx in range(int((x - radius) // sg), int((x + radius) // sg) + 1):
            for cy in range(int((y - radius) // sg), int((y + radius) // sg) + 1):
                for ei in self.walk_cells.get((cx, cy), ()):
                    e = self.edges[ei]
                    for k, (px, py) in enumerate(e["pts"]):
                        d = (px - x) ** 2 + (py - y) ** 2
                        if d < best:
                            best, res = d, (ei, e["cum"][k])
        return res


install(sys.modules[__name__], World)
