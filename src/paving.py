"""Laid stone of the Ultra squares (tools/centar_ground.py) on the built world.

An asset with `"pave": [[ring, [hole, ...]], ...]` in its manifest is ground: its mesh follows the terrain, gl3d.SOLID_FS
draws the slabs, people walk on their tops, and the footpaths and kerbs the map runs across the square are taken up.  `"stairs": {"rise": r, "rings": [...]}` are flights:
their treads are the terrain in steps of r.  `"bank": {"upper": [...], "low": [...], "walls": [...]}` the ground on both sides of a quay wall (tools/centar_quay.py)."""
import array
import math
import threading
import zlib

import mapbox_earcut
import numpy as np
import shapely as sh

import treegen

LIFT = 4                                                    # centimetres over the terrain, as the courtyard slabs
WALK = .9                                                   # the lower quay walk over the river
PATH = .205                                                 # how far the baked footpaths stand proud of the terrain
STONE = np.array(((178, 172, 158), (161, 155, 141))) / 255  # their tops, and in shades of these their sides


def tread(level, rise):
    """Height of the step over terrain between level * rise and (level + 1) * rise."""
    return (level + 1) * rise + .01


def street_trees(w, trees):
    """No firs or cypresses among the slabs: such rows (x, z, radius, kind) get a broadleaf from treegen.pick, which draws
    the species from the row, by a millimetre of radius."""
    if getattr(w, "paved", None) is None:
        return
    for i in np.flatnonzero((trees[:, 3] != 255) & sh.dwithin(w.paved, sh.points(trees[:, :2]), 1.5)):
        while treegen.pick(*trees[i])[0] in ("spruce", "bluespruce", "fir", "cypress"):
            trees[i, 2] += .001


def embank(w, assets):
    """The river bank as a wall: the 1 m posts of the quays go up to the promenade or down to the walk by the water."""
    w.bank, w.bank_walls = None, []
    banks = [a["bank"] for a in assets if a.get("bank")]
    if not banks or w.qidx is None:
        return
    upper, low = (sh.union_all([sh.Polygon(p[0], p[1:]) for b in banks for p in b[k]]) for k in ("upper", "low"))
    shore = low.buffer(5.)                                  # what is left between the walk and the river goes under water: a stone slope leads into it
    w.bank = sh.union_all([upper, low, shore])
    w.bank_walls = [sh.LineString(c) for b in banks for c in b["walls"]]
    T, span = w.qtile, w.qtile * w.qstep
    x0, z0, x1, z1 = w.bank.bounds
    part = []
    for tz in range(int((z0 + w.hy) // span) - 1, int((z1 + w.hy) // span) + 2):
        for tx in range(int((x0 + w.hx) // span) - 1, int((x1 + w.hx) // span) + 2):
            if 0 <= tz < w.qnty and 0 <= tx < w.qntx and (k := int(w.qidx_a[tz, tx])) >= 0:
                iz, ix = np.mgrid[0:T + 1, 0:T + 1]
                part.append((k, (tx * T + ix) * w.qstep - w.hx, (tz * T + iz) * w.qstep - w.hy))
    k = np.array([p[0] for p in part])
    x, z = np.stack([p[1] for p in part]), np.stack([p[2] for p in part])
    w.qd, w.qcls = w.qd.copy(), w.qcls.copy()
    cut, kind = w.qd[k], w.qcls[k]
    base = w.th_v(x.ravel(), z.ravel(), quay=0.).reshape(x.shape)
    river = kind == 1
    line = sh.STRtree(sh.points(x[river], z[river]))
    level = (base + cut)[river]
    up = sh.contains_xy(upper.buffer(-.4), x, z)              # (the ground falls within a metre: behind the stone, not in front of it)
    down = sh.contains_xy((upper | low).buffer(.5).buffer(-1.2), x, z) & ~up & (sh.distance(low, sh.points(x, z)) < 1.)
    edge = sh.contains_xy(shore, x, z) & ~up & ~down & ~river
    at = np.flatnonzero(edge)
    spots = sh.points(x[edge], z[edge])
    wall = sh.STRtree(w.bank_walls)
    wall = np.array(w.bank_walls, object)[wall.nearest(spots)]
    along = sh.line_locate_point(wall, spots)
    beside = (along > 3) & (along < sh.length(wall) - 3) & (sh.distance(spots, sh.points(x[river], z[river])[line.nearest(spots)]) < 4)
    edge.ravel()[at[~beside]] = False
    cut[up], kind[up] = 0., 0
    for on, over, cls in ((down, WALK, 3), (edge, 0., 1)):
        near = line.nearest(sh.points(x[on], z[on]))
        cut[on], kind[on] = level[near] + over - base[on], cls
    w.qd[k], w.qcls[k] = cut, kind
    w.ql = array.array("f", w.qd.tobytes())
    ix, iz = np.meshgrid(np.arange(int((x0 + w.hx) / w.cell), int((x1 + w.hx) / w.cell) + 1),
                         np.arange(int((z0 + w.hy) / w.cell), int((z1 + w.hy) / w.cell) + 1))
    dry = (iz * w.ncx + ix)[sh.contains_xy(sh.union_all([upper, low]), (ix + .5) * w.cell - w.hx, (iz + .5) * w.cell - w.hy)]
    _drain(w, dry[np.frombuffer(w.surf, "B")[dry] == 1])
    if hasattr(w, "posts"):                                 # the map's own furniture stood on the old slope
        clear = sh.union_all([sh.Polygon(r) for b in banks for r in b["clear"]])
        w.posts, w.lamps = ([p for p, gone in zip(ps, sh.contains_xy(clear, *np.array([p[:2] for p in ps]).T)) if not gone] for ps in (w.posts, w.lamps))
    walls = sh.union_all(w.bank_walls)
    sh.prepare(walls)
    for e in getattr(w, "edges", ()):
        if e["walk"] and not e["drive"] and not e.get("bridge") and walls.intersects(sh.LineString(e["pts"])):
            e["walk"] = False                               # its ramp is gone


def dig(w, assets):
    """`"dig": [[ring, height], ...]` in a manifest: no ground above this height inside, for the floors of an open hall."""
    pits = [(sh.Polygon(r), h) for a in assets for r, h in a.get("dig", ())]
    if not pits or w.qidx is None:
        return
    T, span = w.qtile, w.qtile * w.qstep
    w.qidx_a, w.qd, w.qcls = w.qidx_a.copy(), w.qd.copy(), w.qcls.copy()
    low = w.tgrid_low = getattr(w, "tgrid_low", w.tgrid).copy()    # the coarse ground under everything
    added = []
    for area, height in pits:
        x0, z0, x1, z1 = area.bounds
        pit = area.buffer(2 * w.tstep)
        # A hall only cuts the terrain within two grid steps of its footprint.
        left, top, right, bottom = pit.bounds
        xstart = max(0, math.floor((left + w.hx) / w.tstep))
        zstart = max(0, math.floor((top + w.hy) / w.tstep))
        xstop = min(low.shape[1], math.ceil((right + w.hx) / w.tstep) + 1)
        zstop = min(low.shape[0], math.ceil((bottom + w.hy) / w.tstep) + 1)
        if xstop <= xstart or zstop <= zstart:
            continue
        iz, ix = np.mgrid[zstart:zstop, xstart:xstop]
        on = sh.contains_xy(pit, ix * w.tstep - w.hx, iz * w.tstep - w.hy)
        patch = low[zstart:zstop, xstart:xstop]
        patch[on] = np.minimum(patch[on], height)
        for tz in range(int((z0 + w.hy) // span), int((z1 + w.hy) // span) + 1):
            for tx in range(int((x0 + w.hx) // span), int((x1 + w.hx) // span) + 1):
                if not (0 <= tz < w.qnty and 0 <= tx < w.qntx):
                    continue
                iz, ix = np.mgrid[0:T + 1, 0:T + 1]
                x, z = (tx * T + ix) * w.qstep - w.hx, (tz * T + iz) * w.qstep - w.hy
                on = sh.contains_xy(area, x, z)
                if not on.any():
                    continue
                k = int(w.qidx_a[tz, tx])
                if k < 0:
                    k = w.qidx_a[tz, tx] = len(w.qd) + len(added)
                    added.append(np.zeros((T + 1, T + 1), w.qd.dtype))
                base = w.th_v(x.ravel(), z.ravel(), quay=0.).reshape(x.shape)
                tile = w.qd[k] if k < len(w.qd) else added[k - len(w.qd)]
                tile[on] = np.minimum(tile[on], height - base[on])
    if added:
        w.qd = np.concatenate((w.qd, added))
        w.qcls = np.concatenate((w.qcls, np.zeros((len(added), T + 1, T + 1), w.qcls.dtype)))
    w.qidx, w.ql = w.qidx_a.ravel().tolist(), array.array("f", w.qd.tobytes())


def _drain(w, cells):
    """No water in these cells of the surface mask (bit 4 of the height classes: ground-level water, World.wet)."""
    surf = np.frombuffer(w.surf, "B").copy()
    surf[cells] = 0
    w.surf = surf.tobytes()
    if w.hgt is not None:
        hgt = np.frombuffer(w.hgt, "B").copy()
        hgt[cells] &= 251
        w.hgt = hgt.tobytes()


def plant(w, rows):
    """Trees of the Ultra streets (x, z, radius, kind) join those of the map."""
    if not rows or not hasattr(w, "trees"):
        return
    n = len(w.trees)
    w.trees = np.concatenate([np.asarray(w.trees, np.float64).reshape(-1, 4), rows])
    for i, (x, z, *_) in enumerate(rows, n):
        key = int(x // w.chunk), int(z // w.chunk)
        if key in getattr(w, "chunks", ()):                  # (a traffic worker has none)
            w.chunks[key]["t"] = [*w.chunks[key]["t"], i]


def lay(w, assets, cache_key=None):
    """Walking heights of the paving, in the half-metre map that all the bodies stand on."""
    w.paved = None
    w.open_ground = [sh.Polygon(p[0], p[1:]) for a in assets for p in a.get("open", ())]    # kept free of trees and benches: courtyards.obstacles
    if w.open_ground and getattr(w, "sites", None):          # nor is there a school yard with a hoop and flower beds
        w.sites = [s for s in w.sites if not any(g.contains(sh.Point(s[1:3])) for g in w.open_ground)]
    plant(w, [t for a in assets for t in a.get("trees", ())])
    flights = [(sh.union_all([sh.Polygon(p[0], p[1:]) for p in a["stairs"]["rings"]]), a["stairs"]["rise"])
               for a in assets if a.get("stairs", {}).get("rings")]
    if assets:
        w.paved = sh.union_all([sh.Polygon(p[0], p[1:]) for a in assets for p in a.get("pave", ())] + [f for f, _ in flights])
        sh.prepare(w.paved)
    if not w.road_surface_tiles:
        return
    if cache_key is None:
        changes, roads, pond = _paving_cells(w, flights)
    else:
        import startcache
        changes, roads, pond = startcache.cached(
            w, "square_tiles" + ("_lean" if getattr(w, "ultra_key", None) is None else ""), (lay, _paving_cells, tread, LIFT),
            lambda: _paving_cells(w, flights), cache_key)
    w.road_surface_tiles = {**w.road_surface_tiles, **changes}
    surf = np.frombuffer(w.surf, "B").copy()
    surf[roads] = 0
    w.surf = surf.tobytes()
    _drain(w, pond)
    w._road_surface_cache, w._rs_last = {}, (None, None)
    w._ground_y_cache, w._ground_y_prev = {}, {}


def _paving_cells(w, flights):
    """Only store the tiles and surface cells changed by squares and tunnel roads."""
    tiles = {}

    def put(area, lift, taper=None):
        """Centimetres over the terrain in the half-metre cells of an area: a number or f(x, z)."""
        x0, z0, x1, z1 = (math.floor(v * 2) for v in area.bounds)
        sh.prepare(area)
        for tx in range(x0 // 600, x1 // 600 + 1):
            for tz in range(z0 // 600, z1 // 600 + 1):
                # Distant squares share a bounding box. Skip the empty 300 m tiles between them.
                if not area.intersects(sh.box(tx * 300, tz * 300, (tx + 1) * 300, (tz + 1) * 300)):
                    continue
                ix, iz = np.meshgrid(np.arange(max(x0, tx * 600), min(x1 + 1, tx * 600 + 600)),
                                     np.arange(max(z0, tz * 600), min(z1 + 1, tz * 600 + 600)))
                on = sh.contains_xy(area, (ix + .5) / 2, (iz + .5) / 2)
                if taper and on.any():
                    from roadwidth import half_width
                    line = sh.LineString(taper["pts"])
                    points = sh.points((ix[on] + .5) / 2, (iz[on] + .5) / 2)
                    widths = [half_width(taper, s) for s in sh.line_locate_point(line, points)]
                    on[on] = sh.distance(line, points) <= widths
                if not on.any():
                    continue
                raw = tiles.get((tx, tz), w.road_surface_tiles.get((tx, tz)))
                cells = np.frombuffer(zlib.decompress(raw), "B").copy() if raw else np.zeros(360000, "B")
                up = lift if isinstance(lift, int) else np.clip(np.rint(100 * lift((ix[on] + .5) / 2, (iz[on] + .5) / 2)), 1, 255)
                cells[((iz - tz * 600) * 600 + ix - tx * 600)[on]] = up if isinstance(lift, int) else np.where(up == 6, 7, up)
                tiles[tx, tz] = zlib.compress(cells.tobytes(), 1)

    if w.paved is not None and not w.paved.is_empty:
        put(w.paved, LIFT)
    for flight, rise in flights:
        put(flight, lambda x, z: tread(np.floor(w.th_v(x, z) / rise), rise) - w.th_v(x, z))
    # roads3d draws the tunnel ribbons separately from the surface raster. Their asphalt
    # is on the lower level. A car's nose reaches it before its centre changes edges.
    for edge in getattr(w, "edges", ()):
        if edge.get("tunnel") and edge["drive"] and len(edge["pts"]) >= 2:
            # Overlap the adjoining asphalt by half a cell diagonal along the road.
            # Expanding sideways instead would erase the kerb on the outside lane.
            pts = np.array(edge["pts"], float)
            for end, other in ((0, 1), (-1, -2)):
                delta = pts[end] - pts[other]
                length = math.hypot(*delta)
                if length:
                    pts[end] += delta * (.36 / length)
            half = edge["w"] / 2
            if edge.get("taper"):
                half = max([half] + [end[1] for end in edge["taper"] if end])
            ribbon = sh.LineString(pts).buffer(half, cap_style="flat", join_style="mitre")
            put(ribbon, 6, edge if edge.get("taper") else None)
    # a pond of the map that is paved over (the floor fountain) holds no water, and its footpaths are no carriageway
    surf = np.frombuffer(w.surf, "B")
    roads, ponds = [], []
    for area in sh.get_parts(w.paved) if w.paved is not None else ():
        c = np.floor((np.array(area.bounds) + (w.hx, w.hy, w.hx, w.hy)) / w.cell).astype(int)
        ix, iz = np.meshgrid(np.arange(max(c[0], 0), min(c[2] + 1, w.ncx)), np.arange(max(c[1], 0), min(c[3] + 1, w.ncy)))
        x, z = (ix + .5) * w.cell - w.hx, (iz + .5) * w.cell - w.hy
        cells = iz * w.ncx + ix
        inside = sh.contains_xy(area, x, z)
        roads.extend(cells[inside & (surf[cells] == 3)])
        wet = inside & (surf[cells] == 1)
        if wet.any():
            ponds.extend(cells[wet][w.quay_cut_v(x[wet], z[wet]) == 0])
    return tiles, np.asarray(roads, int), np.asarray(ponds, int)


class _ClearShapes(threading.local):
    """Keep lazy GEOS predicate indexes private to each chunk worker."""
    def __init__(self, paved, bank, exclusion):
        self.area = sh.from_wkb(paved)
        self.bank = sh.from_wkb(bank)
        self.exclusion = sh.from_wkb(exclusion)
        self.tree = sh.STRtree(sh.get_parts(self.area))
        sh.prepare(self.area)
        sh.prepare(self.exclusion)
        if self.bank is not None:
            sh.prepare(self.bank)


def prepare_clear(w):
    # Snapshot once. The square crash trace showed two concurrent contains_xy
    # calls on the shared riverbank. Do not share its lazy index across workers.
    area = getattr(w,"paved",None)
    if area is not None:
        exclusion = sh.union_all([area,*getattr(w,"open_ground",())])
        w._clear_shapes = _ClearShapes(area.wkb, sh.to_wkb(getattr(w,"bank",None)), exclusion.wkb)


def clear(w, key, arrays, tufts=None):
    """Take the map's own footpaths out of a chunk's road mesh where a square is paved -> (pos, uv, col), tufts."""
    shapes = getattr(w, "_clear_shapes", None)
    area = shapes.area if shapes else getattr(w, "paved", None)
    if area is None or not area.intersects(sh.box(*np.multiply(key, w.chunk), *np.multiply(np.add(key, 1), w.chunk))):
        return arrays, tufts
    pos, uv, col = arrays
    bank = shapes.bank if shapes else getattr(w, "bank", None)
    if bank is not None and len(pos):     # these paths lay on the old slope
        t = pos[:len(pos) // 3 * 3].reshape(-1, 3, 3).mean(1)
        stay = np.repeat(~sh.contains_xy(bank, t[:, 0], t[:, 2]) | (uv[:3 * len(t):3, 0] < 0), 3)
        pos, uv, col = pos[:len(stay)][stay], uv[:len(stay)][stay], col[:len(stay)][stay]
    n = len(pos) // 3
    t = pos[:3 * n].reshape(-1, 3, 3)
    # Shared edges and stacked layers repeat the same XZ samples. Keep exact
    # position bits so even a narrow joint either side of the rim stays intact.
    candidates = np.flatnonzero(uv[:3*n:3, 0] >= 0)
    xz = np.ascontiguousarray(t[candidates, :, ::2].reshape(-1, 2))
    pair = np.uint64 if xz.dtype == np.float32 else np.dtype((np.void, 2*xz.itemsize))
    _, first, indices = np.unique(xz.view(pair).ravel(), return_index=True, return_inverse=True)
    X, Z = xz[first].T
    indices = indices.reshape(-1, 3)
    lift = t[candidates, :, 1] - w.th_v(X, Z)[indices]
    path = (lift > -.15).all(1) & (lift < PATH + .02).all(1)
    proud = candidates[path]
    level = np.ptp(lift[path], axis=1) < .1
    shade = col[3 * proud, :3] / 255
    hue = [abs(shade - s * ((shade @ s) / (s @ s))[:, None]).max(1) < .009 for s in STONE]
    edge = ~level & (hue[0] | hue[1])
    tree = shapes.tree if shapes else None
    if tree is not None and len(first):
        ids = tree.query(sh.box(X.min(), Z.min(), X.max(), Z.max()))
        area = sh.multipolygons(tree.geometries[np.sort(ids)])
        sh.prepare(area)
    corners = sh.contains_xy(area, X, Z)[indices[path]]
    centre = np.zeros(len(proud), bool)
    centre[edge] = sh.contains_xy(area, *t[proud[edge]].mean(1)[:, ::2].T)
    keep, new = np.ones(len(pos), bool), []
    remove = proud[(level & corners.any(1)) | (edge & (centre | corners.any(1)))]
    keep[:3*n].reshape(-1,3)[remove] = False
    # Keep every part meeting the actual rim triangles, even across a chunk edge.
    rim = proud[level & corners.any(1) & ~corners.all(1)]
    if len(rim):
        flat = t[rim][:,:,::2].astype(float)
        base = np.concatenate((flat,np.ones((len(rim),3,1))),axis=2)
        det = np.linalg.det(base)
        valid = np.flatnonzero(abs(det)>=1e-6)
        polys, sources = sh.get_parts(sh.difference(sh.polygons(flat[valid]),area),return_index=True)
        # Earcut handles one exterior at a time. Batch the winding checks,
        # barycentric interpolation and attribute copies for all resulting faces.
        use = (sh.get_type_id(polys) == sh.GeometryType.POLYGON) & (sh.area(polys) >= 1e-4)
        ids = valid[sources[use]]
        if len(ids):
            rings = sh.get_exterior_ring(sh.orient_polygons(polys[use]))
            points = sh.get_coordinates(rings)
            counts = sh.get_num_coordinates(rings)
            triangles = []
            start = 0
            for count in counts:
                q = points[start:start+count-1]
                k = mapbox_earcut.triangulate_float64(q, np.array([len(q)], np.uint32))
                triangles.append(q[k].reshape(-1, 3, 2))
                start += count
            xyz = np.concatenate(triangles)
            lengths = np.array([len(faces) for faces in triangles])
            faces = np.arange(len(ids)).repeat(lengths)
            first = lengths.cumsum() - lengths
            homogeneous = np.concatenate((xyz, np.ones((*xyz.shape[:2], 1))), axis=2)
            reverse = det[ids] * np.linalg.det(homogeneous[first]) < 0
            flip = reverse[faces]
            homogeneous[flip] = homogeneous[flip, ::-1]
            weights = homogeneous @ np.linalg.inv(base[ids])[faces]
            source = rim[ids[faces]]
            new.append(((weights @ t[source]).reshape(-1, 3),
                        (weights @ uv[:3*n].reshape(n, 3, -1)[source]).reshape(-1, uv.shape[1]),
                        col[3*source].repeat(3, axis=0)))
    out = tuple(np.concatenate([a[keep], *(part[j] for part in new)]).astype(a.dtype) for j, a in enumerate((pos, uv, col)))
    if tufts is not None:
        exclusion = shapes.exclusion if shapes else None
        if exclusion is None:
            exclusion = sh.union_all([w.paved, *getattr(w,"open_ground",())])
        ok = ~sh.contains_xy(exclusion, tufts[0][:, 0], tufts[0][:, 2])
        tufts = tuple(a[ok] for a in tufts) if ok.any() else None
    return out, tufts
