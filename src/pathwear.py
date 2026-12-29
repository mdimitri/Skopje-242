"""Wear of everything paved and raised in the city: sidewalks, footpaths and islands, and the coping of the planted medians.

`cook` rebuilds the paved tops of a chunk's road mesh (material 3).  That takes a second or more, so `prepare` updates changed chunks
on the loading screen and `decay` only puts the saved result into the mesh.  The tops and their side walls are split
into short triangles that sink and sag at the edges.  Every top vertex carries its wear (u) and 50 + the distance to the edge in
metres (v), from which gl3d.SOLID_FS crumbles the edges, loses slabs and lets soil and grass in.  Tufts stand where the edge is
gone and in the gutter below it, also on the courtyard slabs, whose own wear is in yardground.furnish and gl3d.OBJECT_FS.  Only
the picture changes: people and cars keep the baked surface, at most 6 cm higher."""
import hashlib
import mmap
import os
import pickle
import sys
import tempfile
import time
from functools import lru_cache
from pathlib import Path

import numpy as np
import shapely as sh
from PIL import Image, ImageDraw
from scipy.ndimage import distance_transform_edt, map_coordinates
from scipy.sparse import coo_array
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

import medians
import startcache
import yardground
from yardground import sink, wear

TOPS = ((178, 172, 158), (161, 155, 141), (200, 194, 178))     # sidewalks, footpaths, islands
SPLIT, MARK, REACH = 1.5, 50.0, 0.8


def _split(t, limit=3., axes=(0, 2)):
    """Halve every edge longer than `limit`: neighbours halve a shared edge at the same point, so no cracks open."""
    done = [t[:0]]
    while len(t):
        d = ((t - np.roll(t, -1, 1))[:, :, axes] ** 2).sum(2)
        long = d.argmax(1)
        go = d.max(1) > limit ** 2
        done.append(t[~go])
        t, i = t[go], long[go][:, None]
        a, b, c = (np.take_along_axis(t, ((i + k) % 3)[:, :, None], 1)[:, 0] for k in range(3))
        m = (a + b) / 2
        t = np.concatenate((np.stack((a, m, c), 1), np.stack((m, b, c), 1)))
    return np.concatenate(done)


def _code(col):
    c = col.astype(np.uint32)
    return c[..., 0] << 16 | c[..., 1] << 8 | c[..., 2]


CODES = _code(np.array(TOPS))
CORNER = np.dtype([("pos", "f4", 3), ("uv", "f4", 2), ("col", "u1", 4)])


def _flat(w, pos, col, uv=None):
    """Which triangles are paved tops: their colour, level, at most half a metre above the terrain (no bridges)."""
    n = len(pos) // 3
    t = pos[:3 * n].reshape(-1, 3, 3)
    c = _code(col[:3 * n:3])
    ids = np.flatnonzero(np.isin(c, CODES))
    if uv is not None:
        ids = ids[uv[3 * ids, 0] >= 0]   # a bridge landing retains its structural surface
    q = t[ids].astype(float)
    normal = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])
    lift = q[:, :, 1] - w.th_v(q[:, :, 0].ravel(), q[:, :, 2].ravel()).reshape(-1, 3)
    level = (np.abs(normal[:, 1]) > .8 * np.linalg.norm(normal, axis=1)) | (np.ptp(lift, axis=1) < .03)     # (slivers have no normal)
    planted = (c[ids] == CODES[2]) & (abs(lift - .35) < .005).all(1)                 # bake._median_grass makes these lawns
    return ids[level & ~planted & (lift > .02).all(1) & (lift < .5).all(1)]


def _border(t, lo, hi):
    return t[(t.max(1)[:, ::2] > lo - 2).all(1) & (t.min(1)[:, ::2] < hi + 2).all(1)]


def _around(w, key, lo, hi):
    """The paved tops of the neighbouring chunks next to this one, so that a chunk seam is not taken for an edge."""
    out = [np.empty((0, 3, 3))]
    for i in (-1, 0, 1):
        for j in (-1, 0, 1):
            m = w.chunks.get((key[0] + i, key[1] + j), {}).get("m", {}).get(3) if i or j else None
            if m:
                pos, uv, col = w.mesh_arrays(*m)
                t = pos[:len(pos) // 3 * 3].reshape(-1, 3, 3)[_flat(w, pos, col, uv)].astype(float)
                out.append(_border(t, lo, hi))
    return np.concatenate(out)


def _union(t):
    """sh.union_all, several times faster: triangles that share edges without overlapping merge by dropping those edges."""
    corner = np.unique(t.reshape(-1, 2), axis=0, return_inverse=True)[1].reshape(-1, 3)
    edge = np.sort(np.stack((corner, np.roll(corner, -1, 1)), -1), -1).reshape(-1, 2)
    edge = edge[:, 0] * (corner.max() + 1) + edge[:, 1]
    order = np.argsort(edge, kind="stable")
    twin = np.flatnonzero(np.diff(edge[order]) == 0)
    a, b = order[twin] // 3, order[twin + 1] // 3
    label = connected_components(coo_array((np.ones(len(a)), (a, b)), (len(t), len(t))), False)[1]
    order = np.argsort(label, kind="stable")
    todo, parts = np.split(sh.polygons(t)[order], np.flatnonzero(np.diff(label[order])) + 1), []
    while todo:
        g = todo.pop()
        if len(g) < 3:
            parts += list(g)
            continue
        try:
            area = sh.coverage_union_all(g)
            clean = area.is_valid and abs(area.area - sh.area(g).sum()) < 1e-3
        except sh.GEOSException:
            clean = False
        if clean:
            parts.append(area)
        else:                                                  # something overlaps: narrow it down
            todo += [g[:len(g) // 2], g[len(g) // 2:]]
    return sh.union_all(parts)


def _area(t):
    area = _union(t[:, :, ::2]).buffer(.01, join_style="mitre").buffer(-.01, join_style="mitre")
    # Closing hairlines can leave a self-touching ring at a mitred corner.
    return area if area.is_valid else area.buffer(0)


def _rim(mine, near):
    """The free edges of the paving as (start, end, normal pointing outwards)."""
    a, b = [np.empty((0, 2))], [np.empty((0, 2))]
    for area, other in ((mine, near), (near, mine)):
        edge = sh.orient_polygons(area).boundary.difference(other.buffer(.03, join_style="mitre"))
        for g in sh.get_parts(sh.segmentize(edge, SPLIT)):
            c = sh.get_coordinates(g)
            a.append(c[:-1])
            b.append(c[1:])
    a, b = np.concatenate(a), np.concatenate(b)
    d = (b - a) / np.maximum(np.linalg.norm(b - a, axis=1), 1e-6)[:, None]
    return a, b, np.column_stack((d[:, 1], -d[:, 0]))


def _tiles(area):
    """Triangles of an area in bands along its edge, so that the edge distance varies across them."""
    out, area = [np.empty((0, 3, 2))], sh.segmentize(area, SPLIT)
    for inset in (.25, .45, None):
        core = sh.segmentize(area.buffer(-inset, join_style="mitre", mitre_limit=2), SPLIT) if inset else sh.Polygon()
        t = sh.get_parts(sh.constrained_delaunay_triangles(sh.get_parts(area.difference(core))))
        t = sh.get_coordinates(sh.get_parts(t)).reshape(-1, 4, 2)[:, :3]
        out.append(t)
        area = core
    t = np.concatenate(out)
    u, v = t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]
    turn = u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0]
    t[turn > 0] = t[turn > 0][:, ::-1]                            # seen from above
    return t[abs(turn) > 1e-5]


def _height(tris, xz):
    """Level of the baked triangles at points on them."""
    at, i = sh.STRtree(sh.polygons(tris[:, :, ::2])).query(sh.points(xz), predicate="dwithin", distance=.03)
    a, u, v = tris[i, 0], tris[i, 1] - tris[i, 0], tris[i, 2] - tris[i, 0]
    det = u[:, 0] * v[:, 2] - u[:, 2] * v[:, 0]
    # Clipping along the cap can leave collinear vertices. A zero-area
    # face cannot supply a height to the newly subdivided paving.
    valid = abs(det) > 1e-10
    if not valid.all():
        at, a, u, v, det = at[valid], a[valid], u[valid], v[valid], det[valid]
    q = xz[at] - a[:, ::2]
    s, t = (q[:, 0] * v[:, 2] - q[:, 1] * v[:, 0]) / det, (u[:, 0] * q[:, 1] - u[:, 2] * q[:, 0]) / det
    s, t = np.clip(s, 0, 1), np.clip(t, 0, 1)
    s, t = s / np.maximum(s + t, 1), t / np.maximum(s + t, 1)
    miss = np.linalg.norm(s[:, None] * u[:, ::2] + t[:, None] * v[:, ::2] - q, axis=1).round(2)     # a sliver may answer from its far end
    y = np.full(len(xz), np.nan)
    order = np.lexsort((a[:, 1] + s * u[:, 1] + t * v[:, 1], -miss))                                 # the closest one, then the highest, is written last
    y[at[order]] = (a[:, 1] + s * u[:, 1] + t * v[:, 1])[order]
    lost = np.isnan(y)
    if lost.any():
        c = tris.reshape(-1, 3)
        y[lost] = c[cKDTree(c[:, ::2]).query(xz[lost])[1], 1]
    return y


def _distance(rim, xz):
    """Metres to the free edge, 3 beyond REACH."""
    a, b = rim[:2]
    e = np.full(len(xz), 3.)
    if len(a):
        # The edge with the nearest of the points strewn along all edges, then the exact distance to it.
        steps = np.ceil(np.linalg.norm(b - a, axis=1) / .15).astype(int) + 1
        i = np.repeat(np.arange(len(a)), steps)
        f = (np.arange(len(i)) - (np.cumsum(steps) - steps)[i]) / np.maximum(steps[i] - 1, 1)
        d, at = cKDTree(a[i] + (b - a)[i] * f[:, None], balanced_tree=False).query(xz, distance_upper_bound=REACH)
        near = np.flatnonzero(d < REACH)
        i = i[at[near]]
        p, v = xz[near] - a[i], (b - a)[i]
        f = np.clip((p * v).sum(1) / np.maximum((v * v).sum(1), 1e-9), 0, 1)
        e[near] = np.linalg.norm(p - v * f[:, None], axis=1)
    return e


def _low(w, p, e, k):
    """How far the points (x, y, z) sank; a dropped kerb never goes below the road."""
    lift = p[:, 1] - w.th_v(p[:, 0], p[:, 2])
    return .6 * sink(p[:, 0], p[:, 2], e, k) * np.clip((lift - .07) / .13, 0, 1)


def _rng(key):
    return np.random.default_rng(((key[0] * 73856093) ^ (key[1] * 19349663)) & 0x7FFFFFFF)


def cook(w, key, pos, col, uv=None):
    """-> (vertices to drop, corners, their order in the new triangles, spots for tufts) or None without paving."""
    n = len(pos) // 3
    t = pos[:3 * n].reshape(-1, 3, 3)
    top = _flat(w, pos, col, uv)
    rng, spots, detail = _rng(key), [], 2
    if len(top):
        tris = t[top].astype(float)
        near = _around(w, key, tris.min((0, 1))[::2], tris.max((0, 1))[::2])
        near = _area(near) if len(near) else sh.Polygon()
        kinds = [(color, tris[CODES[color] == _code(col[3 * top])]) for color in range(len(TOPS))]
        kinds = [(color, t_, _area(t_)) for color, t_ in kinds if len(t_)]
        rim = _rim(sh.union_all([a for *_, a in kinds]).buffer(.01, join_style="mitre").buffer(-.01, join_style="mitre"), near)

        # Side walls: steep and low, along the free edges.  They sink with the top, their foot stays (_low).
        side = np.setdiff1d(np.arange(n), top)
        if uv is not None:
            side = side[uv[3 * side, 0] >= 0]
        q = t[side].astype(float)
        normal = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])
        steep = np.flatnonzero((np.abs(normal[:, 1]) < .3 * np.linalg.norm(normal, axis=1)) & (np.ptp(q[:, :, 1], axis=1) < .6))
        lift = q[steep, :, 1] - w.th_v(q[steep, :, 0].ravel(), q[steep, :, 2].ravel()).reshape(-1, 3)
        steep = steep[(lift < .5).all(1) & (_distance(rim, q[steep][:, :, ::2].reshape(-1, 2)).reshape(-1, 3) < .04).all(1)]
        side, q = side[steep], q[steep]

        parts = []
        walls = np.concatenate((q, np.broadcast_to(np.arange(len(side))[:, None, None], (len(side), 3, 1))), 2)
        faces = []
        for color, baked, area in kinds:
            tiles = _tiles(area)
            # The interior of a wide island can span an entire grade
            # change. Resample the baked surface before applying wear.
            if np.ptp(baked[:, :, 1]) > .10:
                tiles = _split(tiles, 2., (0, 1))
            xz, at = np.unique(tiles.reshape(-1, 2), axis=0, return_inverse=True)
            if not len(xz):
                continue
            p = np.column_stack((xz[:, 0], _height(baked, xz), xz[:, 1]))
            e, k = _distance(rim, xz) + (.25 if color == 2 else 0), wear(*xz.T)      # (an island's kerb is narrow)
            p[:, 1] -= _low(w, p, e, k)
            at = at.ravel()
            parts.append((p[at], np.column_stack((k, MARK + e))[at], np.tile((*TOPS[color], 255), (len(at), 1))))
            faces.append(np.column_stack((p, k))[at].reshape(-1, 3, 4))
        v = _split(walls).reshape(-1, 4)
        p, k = v[:, :3].copy(), wear(v[:, 0], v[:, 2])
        p[:, 1] -= _low(w, p, _distance(rim, p[:, ::2]), k)
        parts.append((p, np.column_stack((k, np.full(len(k), MARK + .3))), col[3 * side[np.round(v[:, 3]).astype(int)]]))
        new = np.zeros(sum(len(p) for p, *_ in parts), CORNER)
        for name, *a in zip(("pos", "uv", "col"), *parts):
            new[name] = np.concatenate(a)

        if faces:
            a, b, m = rim
            mine = (np.floor((a + b) / 2 / w.chunk) == key).all(1)
            a, b, m = a[mine], b[mine], m[mine]
            a, b = (np.column_stack((q[:, 0], _height(tris, q), q[:, 1])) for q in (a, b))
            spots += _verge(w, rng, a, b, np.column_stack((m[:, 0], np.zeros(len(m)), m[:, 1])), detail)
            faces = np.concatenate(faces)
            a, b = faces[:, 1] - faces[:, 0], faces[:, 2] - faces[:, 0]
            area = abs(a[:, 0] * b[:, 2] - a[:, 2] * b[:, 0]) / 2
            i = rng.choice(len(faces), int(area.sum() * detail / 2), p=area / area.sum())
            r, q = np.sqrt(rng.random((len(i), 1))), rng.random((len(i), 1))
            p = faces[i, 0] + a[i] * r * (1 - q) + b[i] * r * q
            p[:, 1] -= .01
            p = p[rng.random(len(p)) < .1 * p[:, 3] ** 2]
            p[:, 3] *= .3                                       # small ones between the slabs
            spots.append(p)
        new, order = np.unique(new.view(np.void), return_inverse=True)
        gone = (np.sort(np.concatenate((top, side)))[:, None] * 3 + (0, 1, 2)).ravel().astype(np.uint32)
        return gone, new.view(CORNER), order.ravel().astype(np.uint32), np.concatenate(spots or [np.empty((0, 4))]).astype("f")


@lru_cache(1)
def _open(snapshot):
    with open(snapshot, "rb") as f:
        world = pickle.load(f)
    with open(Path(world.path) / "meshes.bin", "rb") as f:
        world.mesh_file = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
    return world


def _job(snapshot, key):
    world = _open(snapshot)
    pos, uv, col = world.mesh_arrays(*world.chunks[key]["m"][3])
    return key, cook(world, key, pos, col, uv)


def _cook_all(view, keys, pool):
    import cityjobs
    with tempfile.TemporaryDirectory(dir=view.path) as folder:
        snapshot = Path(folder) / "inputs.pkl"
        with snapshot.open("wb") as f:
            pickle.dump(view, f, 5)
        try:
            yield from cityjobs.completed(pool, _job, ((snapshot, key) for key in keys))
        finally:
            _open.cache_clear()  # release a local fallback mapping


def _terrain(w, lo, hi):
    """Grid samples and quay cuts under this paving, including the gutter and interpolation margin."""
    a, b = lo + (w.hx, w.hy) - 2
    x, z = hi + (w.hx, w.hy) + 2
    i, j = np.clip(np.floor([a/w.tstep, b/w.tstep]), 0, [w.tnx-2, w.tny-2]).astype(int)
    X, Z = np.clip(np.floor([x/w.tstep, z/w.tstep]), 0, [w.tnx-2, w.tny-2]).astype(int)
    cuts = []
    if w.qidx is not None:
        size = w.qstep * w.qtile
        for row in range(max(0, int(b//size)), min(w.qnty, int(z//size)+1)):
            for col in range(max(0, int(a//size)), min(w.qntx, int(x//size)+1)):
                t = w.qidx_a[row, col]
                if t >= 0:
                    cuts.append((row, col, w.qstep, w.qtile, w.qd[t]))
    return pickle.dumps((w.hx, w.hy, w.tstep, i, j, w.tgrid[j:Z+2, i:X+2], cuts), 5)


def _signatures(view, version, checking):
    """Offsets can shift when earlier chunks change. Hash the baked data at those offsets."""
    tops, local = {}, {}
    with (Path(view.path)/"meshes.bin").open("rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as mm:
        view.mesh_file = mm
        for i, (key, ch) in enumerate(view.chunks.items()):
            if checking and i % 16 == 0:
                checking(i, len(view.chunks))
            pos, uv, col = view.mesh_arrays(*ch["m"][3])
            ids = _flat(view, pos, col, uv)
            if not len(ids):
                continue
            t = tops[key] = pos[:len(pos)//3*3].reshape(-1, 3, 3)[ids]
            lo, hi = t.min((0, 1))[::2].astype(float), t.max((0, 1))[::2].astype(float)
            h = hashlib.sha256(pickle.dumps((version, key, view.chunk)))
            # The replacement contains absolute vertex indices within this material.
            h.update(pos)
            h.update(col)
            h.update(uv[::3, 0] < 0)
            h.update(_terrain(view, lo, hi))
            local[key] = h, lo, hi
        del view.mesh_file
    for (x, z), (h, lo, hi) in local.items():
        for i in (-1, 0, 1):
            for j in (-1, 0, 1):
                t = tops.get((x+i, z+j))
                if (i or j) and t is not None:
                    h.update(_border(t, lo, hi))
    return {key: h.digest() for key, (h, _, _) in local.items()}


def _stamp(stat):
    return stat.st_size, stat.st_mtime_ns


def _page(key):
    return f"{key[0]}_{key[1]}.pkl"


STEP = 10.0


def _footfall(w):
    """Approximate pedestrian activity and upkeep on a ten-metre grid, independent of cooked geometry."""
    size = int(2*w.hx/STEP)+1, int(2*w.hy/STEP)+1
    streets, public = Image.new("1", size), Image.new("1", size)
    def pixels(points):
        return [(round((x+w.hx)/STEP), round((z+w.hy)/STEP)) for x, z in points]

    draw = ImageDraw.Draw(streets)
    for r in w.roads:
        if r["drive"] and not r["tunnel"] and (r["w"] >= 9 or (r["name"] or "").lower().startswith("бул")):
            draw.line(pixels(r["pts"]), fill=1)
    draw = ImageDraw.Draw(public)
    for area in w.areas:
        if area["kind"] == "plaza":
            draw.polygon(pixels(area["outer"]), fill=1)
    # Macedonia Square, centred on the Warrior fountain.
    x, z = pixels([(286.65, 152.30)])[0]
    draw.ellipse((x-5, z-5, x+5, z+5), fill=1)
    places = np.array(public)
    if w.qidx is not None:
        for j, i in zip(*np.nonzero(w.qidx_a >= 0)):
            dz, dx = np.nonzero(w.qcls[w.qidx_a[j, i]] == 3)  # quay promenade
            u = np.rint((i*w.qtile+dx)*w.qstep/STEP).astype(int)
            v = np.rint((j*w.qtile+dz)*w.qstep/STEP).astype(int)
            inside = (u < size[0]) & (v < size[1])
            places[v[inside], u[inside]] = True

    def influence(mask, metres):
        if not mask.any():
            return 0.
        t = np.minimum(distance_transform_edt(~mask)*STEP/metres, 1.)
        return 1. - t*t*(3.-2.*t)

    # Keep the transition between structural paving and the approach intact.
    # Encode 1..2 in the spare range above ordinary footfall (alpha 128..255).
    spans = Image.new("1", size)
    draw = ImageDraw.Draw(spans)
    for r in w.roads:
        if r["drive"] and (r.get("bridge") or r["tunnel"]):
            draw.line(pixels(r["pts"]), fill=1, width=3)
    busy = np.maximum(.7*influence(np.asarray(streets), 150), influence(places, 100))
    return np.maximum(busy, 2*influence(np.asarray(spans), 85)).astype("f")


def prepare(w, progress, pool=None, point=None, checking=None, log=print):
    """Check cached pages during loading. Only changed chunks go to the workers."""
    start = time.perf_counter()
    path = Path(w.path)
    folder = path.with_name(path.name + ".wear")
    w._paving = folder, {}
    if hasattr(w, "roads"):
        w._footfall = _footfall(w)
    # The workers get the terrain and the baked road meshes: Ultra buildings only add triangles behind those.
    spans = {key: ch["m"][3] for key, ch in w.chunks.items() if 3 in ch["m"]}
    spans = {key: w._ultra.entries[off][0] if off >= 1 << 44 else (off, n) for key, (off, n) in spans.items()}
    view = object.__new__(type(w))
    fields = "path chunk hx hy tstep tnx tny tgrid qidx qstep qtile qntx qnty qidx_a qd"
    vars(view).update({k: vars(w)[k] for k in fields.split() if k in vars(w)})
    view.chunks = {key: {"m": {3: span}} for key, span in spans.items() if span}
    version = startcache.code_key(_split, _code, _flat, _border, _around, _union, _area, _rim, _tiles,
        _height, _distance, _low, _rng, cook, _verge, sink, wear, yardground.noise, yardground._hash,
        type(w).th_v, getattr(type(w), "quay_cut_v", None), TOPS, SPLIT, MARK, REACH, repr(CORNER.descr))
    try:
        folder.mkdir(exist_ok=True)
        index = folder/"index.pkl"
        reuse = os.environ.get("SK242_STARTCACHE") != "0"
        old, signatures, stamps = yardground.read(index, (None, {}, {})) if reuse else (None, {}, {})
        # Skip scanning gigabytes on repeat launches. A new bake checks local data even if sizes match.
        files = [path/"meshes.bin", path/"terrain.pkl"]
        source = (version, w.manifest_sig(), w.chunk, spans, [_stamp(f.stat()) for f in files if f.exists()])
        if source != old or not files[1].exists():
            signatures = _signatures(view, version, checking)
        with os.scandir(folder) as entries:
            disk = {e.name: _stamp(e.stat()) for e in entries}
        valid = {k: sig for k, sig in signatures.items()
                 if stamps.get(k) == (sig, disk.get(_page(k)))}
        w._paving = folder, valid
        pending = sorted(signatures.keys() - valid.keys())
        checked = time.perf_counter()
        if checking:
            checking(len(view.chunks), len(view.chunks))
        made = 0
        if pending and not getattr(sys, "frozen", False):
            progress(0, len(pending))
            for made, (key, worn) in enumerate(_cook_all(view, pending, pool), 1):
                page = folder/_page(key)
                yardground.save(page, (signatures[key], worn))
                disk[page.name] = _stamp(page.stat())
                valid[key] = signatures[key]
                progress(made, len(pending))
                if point:
                    point(key)
        if source != old or pending:
            yardground.save(index, (source, signatures, {k: (sig, disk[_page(k)]) for k, sig in valid.items()}))
        log(f"[load] sidewalk wear cached={len(signatures)-len(pending)}/{len(signatures)} rebuilt={made} "
            f"validate={checked-start:.3f}s total={time.perf_counter()-start:.3f}s")
        return made
    except OSError as exc:
        log(f"[paving] not saved: {exc}")
        return None


def _read(w, key):
    folder, index = getattr(w, "_paving", (None, ()))
    if key in index:
        signature, data = yardground.read(folder/_page(key), (None, None))
        if signature == index[key]:
            return data


def decay(w, key, pos, uv, col, detail):
    """Put the worn paving into a chunk's road mesh -> (pos, uv, col, tufts or None)."""
    out, spots, rng = (pos, uv, col), [], _rng(key)
    saved = _read(w, key)
    if saved is not None:
        gone, new, order, grass = saved
        if hasattr(w, "_footfall"):
            # Interpolate at unique corners before expanding triangles. The road shader restores opacity.
            x, _, z = new["pos"].T
            busy = map_coordinates(w._footfall, ((z+w.hy)/STEP, (x+w.hx)/STEP), order=1, mode="nearest")
            new["col"][:, 3] = np.rint(255 - 127*busy)
            x, _, z, _ = grass.T
            upkeep = map_coordinates(w._footfall, ((z+w.hy)/STEP, (x+w.hx)/STEP), order=1, mode="nearest")
            grass = grass[upkeep < 1.25]
        keep = np.ones(len(pos), bool)
        keep[gone] = False
        new = new[order]
        out = tuple(np.concatenate((a[keep], new[name])) for name, a in zip(("pos", "uv", "col"), out))
        spots.append(grass[rng.random(len(grass)) < detail / 2])
    if detail <= 0:
        return (*out, None)

    n = len(pos) // 3
    coping = pos[:3 * n].reshape(-1, 3, 3)[(uv[:3 * n].reshape(-1, 3, 2)[:, :, 1] == (42, 42, 43)).all(1)
                                           & (_code(col[:3 * n:3]) == _code(np.array((191, 184, 168))))].astype(float)
    if len(coping):                                             # medians._edging: its outer edge comes first
        a, b, c = coping.transpose(1, 0, 2)
        d = b - a
        m = np.column_stack((d[:, 2], np.zeros(len(d)), -d[:, 0])) / np.maximum(np.hypot(d[:, 0], d[:, 2]), 1e-6)[:, None]
        m[((c - a) * m).sum(1) > 0] *= -1
        spots += _verge(w, rng, a, b, m, detail, .15)
    slabs = getattr(w, "_yard_slabs", {}).get(key)
    if slabs:
        seam = sh.box(*np.multiply(key, w.chunk), *np.multiply(np.add(key, 1), w.chunk)).boundary.buffer(.02)
        rim = sh.multipolygons([sh.orient_polygons(s) for s in slabs]).boundary.difference(seam)
        lines = [np.asarray(s.coords) for s in sh.get_parts(rim)]
        if lines:
            a, b = (np.concatenate(q) for q in zip(*((g[:-1], g[1:]) for g in lines)))
            d = (b - a) / np.maximum(np.linalg.norm(b - a, axis=1), 1e-6)[:, None]
            y = w.th_v(*np.concatenate((a, b)).T) + yardground.SLAB / 100
            a, b = (np.column_stack((q[:, 0], h, q[:, 1])) for q, h in zip((a, b), np.split(y, 2)))
            spots += _verge(w, rng, a, b, np.column_stack((d[:, 1], np.zeros(len(d)), -d[:, 0])), detail)
    return (*out, _tufts(rng, np.concatenate(spots)) if spots else None)


def _verge(w, rng, a, b, out, detail, inwards=.35):
    """Where grass comes through along the edges a-b, as (x, y, z, wear): on the broken rim and in the gutter below it."""
    size = np.linalg.norm(b - a, axis=1)
    m = int(size.sum() * 2 * detail)
    if not m:
        return []
    i = rng.choice(len(a), m, p=size / size.sum())
    p = a[i] + (b[i] - a[i]) * rng.random((m, 1))
    k = wear(p[:, 0], p[:, 2])
    e = rng.uniform(0, inwards, m)
    gutter = rng.random(m) < .25
    ok = (k > .15) & (rng.random(m) < np.where(gutter, .4 * k, np.clip((.3 * k + .06 - e) / .25, 0, 1)))
    p, k, e, gutter, side = p[ok], k[ok], e[ok], gutter[ok], out[i[ok]]
    p = p + side * np.where(gutter, .06, -e)[:, None]
    p[:, 1] = np.where(gutter, w.th_v(p[:, 0], p[:, 2]) + .05, p[:, 1] - _low(w, p, e, k) - .01)
    return [np.column_stack((p, k))]


def _tufts(rng, p):
    # Thin the combined verge and crack growth after reading the full-density cache.
    p = p[rng.choice(len(p), (len(p) + 1) // 2, replace=False)]
    n = len(p)
    if not n:
        return None
    p = p[np.lexsort((np.floor(p[:, 2] / 30), np.floor(p[:, 0] / 30)))]       # grass.flower_model reads 30 m runs
    tall = (rng.uniform(.045, .19, n) * (.45 + .75 * p[:, 3])).astype(np.float32)
    dry = rng.random((n, 1)) ** 2
    tint = np.clip((np.array((176, 200, 146)) * (1 - dry) + np.array((226, 204, 140)) * dry) * rng.uniform(.78, 1.1, (n, 1)), 0, 255).astype(np.uint8)
    kind = rng.choice((0, 1, 3), n, p=(.6, .2, .2)) * 4 + rng.integers(0, 4, n)
    return medians.sprites(p[:, :3], tall * rng.uniform(.72, 1.08, n).astype(np.float32), tall, 112 + kind, tint)
