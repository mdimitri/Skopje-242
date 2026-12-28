"""Laid stone of the Ultra squares (tools/centar_ground.py) on the built world.

An asset with `"pave": [[ring, [hole, ...]], ...]` in its manifest is ground: its mesh follows the terrain, gl3d.SOLID_FS
draws the slabs, people walk on their tops, and the footpaths and kerbs the map runs across the square are taken up.  `"stairs": {"rise": r, "rings": [...]}` are flights:
their treads are the terrain in steps of r."""
import math
import zlib

import mapbox_earcut
import numpy as np
import shapely as sh

import treegen

LIFT = 4                                                    # centimetres over the terrain, as the courtyard slabs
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


def lay(w, assets):
    """Walking heights of the paving, in the half-metre map that all the bodies stand on."""
    w.paved = None
    if not assets:
        return
    flights = [(sh.union_all([sh.Polygon(p[0], p[1:]) for p in a["stairs"]["rings"]]), a["stairs"]["rise"])
               for a in assets if a.get("stairs", {}).get("rings")]
    w.paved = sh.union_all([sh.Polygon(p[0], p[1:]) for a in assets for p in a.get("pave", ())] + [f for f, _ in flights])
    sh.prepare(w.paved)
    if not w.road_surface_tiles:
        return
    tiles = w.road_surface_tiles = dict(w.road_surface_tiles)
    x0, z0, x1, z1 = (math.floor(v * 2) for v in w.paved.bounds)
    for tx in range(x0 // 600, x1 // 600 + 1):
        for tz in range(z0 // 600, z1 // 600 + 1):
            ix, iz = np.meshgrid(np.arange(max(x0, tx * 600), min(x1 + 1, tx * 600 + 600)),
                                 np.arange(max(z0, tz * 600), min(z1 + 1, tz * 600 + 600)))
            inside = sh.contains_xy(w.paved, (ix + .5) / 2, (iz + .5) / 2)
            if not inside.any():
                continue
            raw = tiles.get((tx, tz))
            cells = np.frombuffer(zlib.decompress(raw), "B").copy() if raw else np.zeros(360000, "B")
            at = (iz - tz * 600) * 600 + ix - tx * 600
            cells[at[inside]] = LIFT
            for flight, rise in flights:
                x0_, z0_, x1_, z1_ = flight.bounds
                if x0_ > tx * 300 + 300 or x1_ < tx * 300 or z0_ > tz * 300 + 300 or z1_ < tz * 300:
                    continue
                on = sh.contains_xy(flight, (ix + .5) / 2, (iz + .5) / 2)
                ground = w.th_v((ix[on] + .5) / 2, (iz[on] + .5) / 2)
                up = np.rint(100 * (tread(np.floor(ground / rise), rise) - ground)).astype(int)
                cells[at[on]] = np.where(up == 6, 7, up)    # (6 is asphalt)
            tiles[tx, tz] = zlib.compress(cells.tobytes(), 1)
    # a pond of the map that is paved over (the floor fountain) holds no water, and its footpaths are no carriageway
    c = np.floor((np.array((x0, z0, x1, z1)) / 2 + (w.hx, w.hy, w.hx, w.hy)) / w.cell).astype(int)
    ix, iz = np.meshgrid(np.arange(max(c[0], 0), min(c[2] + 1, w.ncx)), np.arange(max(c[1], 0), min(c[3] + 1, w.ncy)))
    x, z = (ix + .5) * w.cell - w.hx, (iz + .5) * w.cell - w.hy
    surf = np.frombuffer(w.surf, "B").copy()
    kind, inside = surf[iz * w.ncx + ix], sh.contains_xy(w.paved, x, z)
    pond = (iz * w.ncx + ix)[inside & (kind == 1) & (w.quay_cut_v(x.ravel(), z.ravel()).reshape(x.shape) == 0)]
    surf[pond] = 0
    surf[(iz * w.ncx + ix)[inside & (kind == 3)]] = 0
    w.surf = surf.tobytes()
    if w.hgt is not None:
        hgt = np.frombuffer(w.hgt, "B").copy()
        hgt[pond] &= 251                                    # (bit 4: ground-level water, World.wet)
        w.hgt = hgt.tobytes()
    w._road_surface_cache, w._rs_last = {}, (None, None)
    w._ground_y_cache, w._ground_y_prev = {}, {}


def clear(w, key, arrays, tufts=None):
    """Take the map's own footpaths out of a chunk's road mesh where a square is paved -> (pos, uv, col), tufts."""
    area = getattr(w, "paved", None)
    if area is None or not area.intersects(sh.box(*np.multiply(key, w.chunk), *np.multiply(np.add(key, 1), w.chunk))):
        return arrays, tufts
    pos, uv, col = arrays
    n = len(pos) // 3
    t = pos[:3 * n].reshape(-1, 3, 3)
    lift = t[:, :, 1] - w.th_v(t[:, :, 0].ravel(), t[:, :, 2].ravel()).reshape(-1, 3)
    proud = np.flatnonzero((lift > -.15).all(1) & (lift < PATH + .02).all(1) & (uv[:3 * n:3, 0] >= 0))
    level = np.ptp(lift[proud], axis=1) < .1
    shade = col[3 * proud, :3] / 255
    hue = [abs(shade - s * ((shade @ s) / (s @ s))[:, None]).max(1) < .009 for s in STONE]
    edge = ~level & (hue[0] | hue[1])
    corners = sh.contains_xy(area, t[proud][:, :, 0].ravel(), t[proud][:, :, 2].ravel()).reshape(-1, 3)
    centre = sh.contains_xy(area, *t[proud].mean(1)[:, ::2].T)
    keep, new = np.ones(len(pos), bool), []
    for i in proud[(level | edge) & (centre | corners.any(1)) & (corners.all(1) | edge)]:
        keep[3 * i:3 * i + 3] = False
    for i in proud[level & corners.any(1) & ~corners.all(1)]:  # a top across the rim: what lies outside stays
        keep[3 * i:3 * i + 3] = False
        flat = t[i][:, ::2].astype(float)
        base = np.column_stack((flat, np.ones(3)))
        if abs(np.linalg.det(base)) < 1e-6:
            continue
        for p in sh.get_parts(sh.Polygon(flat).difference(area)):
            if p.geom_type != "Polygon" or p.area < 1e-4:
                continue
            q = np.asarray(sh.orient_polygons(p).exterior.coords)[:-1]
            k = mapbox_earcut.triangulate_float64(q, np.array([len(q)], np.uint32)).reshape(-1, 3)
            if np.linalg.det(base) * np.linalg.det(np.column_stack((q[k[0]], np.ones(3)))) < 0:
                k = k[:, ::-1]
            f = np.column_stack((q[k.ravel()], np.ones(k.size))) @ np.linalg.inv(base)
            new.append((f @ t[i], f @ uv[3 * i:3 * i + 3], np.repeat(col[3 * i:3 * i + 1], k.size, 0)))
    out = tuple(np.concatenate([a[keep], *(part[j] for part in new)]).astype(a.dtype) for j, a in enumerate(arrays))
    if tufts is not None:
        ok = ~sh.contains_xy(area, tufts[0][:, 0], tufts[0][:, 2])
        tufts = tuple(a[ok] for a in tufts) if ok.any() else None
    return out, tufts
