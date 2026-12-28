"""What bodies bump into, stand on and knock over, read off the drawn triangles of an Ultra model.

`shape` runs once per model when it is baked (src/ultrabld.py) and `install` puts the result into the built world:
  posts  [x, z, radius, bottom, top]          fences, columns, plinths, the flanks of stairs; radius < 0: a thin slab, in the way at head height
  tops   [x0, z0, x1, z1, height]             every tread, ledge, bench or table top wide enough for a foot
  props  [[x, z, radius, bottom, top], ...], [reach, bottom, top, dx, dz]     a bench, bin, tub or lamp: breaks as one piece
Heights are over the model's own base, as its vertices are."""
import math

import numpy as np

CELL, LAYER = .25, .125                                     # of the voxels, metres
BAND = -2.5, 6.                                             # the part of a building that can be reached from the street
RISE = .3                                                   # lower than this is a step, not an obstacle
SINK, CLIMB = .25, .6                                       # an obstacle with a top to stand on ends this much under it, and where
                                                            # lower tops lead up to it, under the lowest within CLIMB: treads pass
WEIGH = 1.7                                                 # anything higher than this only breaks when it is as thin as a pole
SIZES = np.array([1, 2, 3, 4, 6, 8, 12, 16, 24, 32, 48, 64, 96, 128, 192, 256, 512, 1024])


def _samples(t):
    """Points on triangles (n, 3, 3), no further apart than half a cell -> (points, index of their triangle)."""
    edge = np.linalg.norm(t[:, (1, 2, 0)] - t, axis=2)
    turn = (edge.argmax(1)[:, None] + (0, 1, 2)) % 3
    a, b, c = (t[np.arange(len(t)), turn[:, k]] for k in range(3))
    long = edge.max(1)
    high = np.linalg.norm(np.cross(b - a, c - a), axis=1) / np.maximum(long, 1e-9)
    nu, nv = (SIZES[np.minimum(np.searchsorted(SIZES, v / (CELL / 2)), len(SIZES) - 1)] for v in (long, high))
    points, owner = [], []
    for key in np.unique(nu * 10000 + nv):
        on = np.flatnonzero(nu * 10000 + nv == key)
        u, v = (x.ravel()[:, None] for x in np.meshgrid(np.linspace(0, 1, key // 10000 + 1), np.linspace(0, 1, key % 10000 + 1)))
        points.append(((a[on, None] * (1 - u) + b[on, None] * u) * (1 - v) + c[on, None] * v).reshape(-1, 3))
        owner.append(np.repeat(on, len(u)))
    return np.concatenate(points), np.concatenate(owner)


def _runs(key, y, gap):
    """Rows of (cell, height) joined where they are closer than `gap` in one cell -> (cell, bottom, top) of the runs."""
    order = np.lexsort((y, key))
    key, y = key[order], y[order]
    first = np.r_[True, (key[1:] != key[:-1]) | (y[1:] - y[:-1] > gap)] if len(key) else np.zeros(0, bool)
    start = np.flatnonzero(first)
    return key[start], y[start], y[np.r_[start[1:], len(y)].astype(int)[:len(start)] - 1]


def _rectangles(ix, iz, level):
    """Cells of equal level as few rectangles (x0, z0, x1, z1, level), ends exclusive."""
    order = np.lexsort((ix, iz, level))
    ix, iz, level = ix[order], iz[order], level[order]
    first = np.r_[True, (level[1:] != level[:-1]) | (iz[1:] != iz[:-1]) | (ix[1:] != ix[:-1] + 1)]
    start = np.flatnonzero(first)
    x0, x1, z, lv = ix[start], ix[np.r_[start[1:], len(ix)] - 1] + 1, iz[start], level[start]
    order = np.lexsort((z, x1, x0, lv))
    x0, x1, z, lv = x0[order], x1[order], z[order], lv[order]
    first = np.r_[True, (lv[1:] != lv[:-1]) | (x0[1:] != x0[:-1]) | (x1[1:] != x1[:-1]) | (z[1:] != z[:-1] + 1)]
    start = np.flatnonzero(first)
    return np.column_stack((x0[start], z[start], x1[start], z[np.r_[start[1:], len(z)] - 1] + 1, lv[start]))


def shape(t, walls=None, taken=()):
    """Triangles (n, 3, 3) of a model; `walls` is the footprint that already stops everybody, `taken` the obstacles its maker
    placed by hand -> {"posts", "tops", "props"}."""
    import shapely as sh
    from scipy import ndimage
    if walls is not None:
        t = t[(t[:, :, 1].min(1) < BAND[1]) & (t[:, :, 1].max(1) > BAND[0])]
    out = {"posts": [], "tops": [], "props": []}
    if not len(t):
        return out
    n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    up, lying = n[:, 1] > .7 * np.linalg.norm(n, axis=1), abs(n[:, 1]) > .7 * np.linalg.norm(n, axis=1)
    p, owner = _samples(t.astype(np.float64))
    if walls is not None:
        keep = (p[:, 1] > BAND[0]) & (p[:, 1] < BAND[1])
        p, owner = p[keep], owner[keep]
        shell = walls.buffer(.15)
        x0, z0, x1, z1 = shell.bounds
        near = np.flatnonzero((p[:, 0] > x0) & (p[:, 0] < x1) & (p[:, 2] > z0) & (p[:, 2] < z1))
        sh.prepare(shell)
        keep = np.ones(len(p), bool)
        keep[near] = ~sh.contains_xy(shell, p[near, 0], p[near, 2])
        p, owner = p[keep], owner[keep]
    if not len(p):
        return out
    cx, cz = np.floor(p[:, 0] / CELL).astype(int), np.floor(p[:, 2] / CELL).astype(int)
    ox, oz = cx.min() - 1, cz.min() - 1
    nx, nz = cx.max() - ox + 2, cz.max() - oz + 2
    cell = (cz - oz) * nx + cx - ox
    # everything solid: the vertical runs of samples in a cell
    _, one = np.unique(cell * 1000000 + np.rint(p[:, 1] / .02).astype(int) + 500000, return_index=True)
    key, lo, hi = _runs(cell[one], p[one, 1], 2.2 * LAYER)
    # surfaces to stand on
    flat = up[owner]
    tk, _, th = _runs(cell[flat], p[flat, 1], .1)
    level = np.rint(th / .04).astype(int)
    if len(tk):
        full = np.zeros((nz, nx), bool)
        full.ravel()[tk] = True
        label, _ = ndimage.label(full, np.ones((3, 3)))
        wide = np.bincount(label.ravel())[label.ravel()[tk]] >= 4
        tk, th, level = tk[wide], th[wide], level[wide]
    if len(tk):
        r = _rectangles(tk % nx + ox, tk // nx + oz, level)
        out["tops"] = np.round(np.column_stack((r[:, :4] * CELL, r[:, 4] * .04)), 2).tolist()
    # an obstacle that can be stood on
    both = np.sort(np.r_[tk * 1000000 + np.rint((th + 1000) * 100).astype(int)]) if len(tk) else np.zeros(0, int)
    stand = np.zeros(len(key), bool)
    for step in (0, 1, -1, nx, -nx, nx + 1, nx - 1, 1 - nx, -1 - nx):      # (the tread over a riser may begin in the next cell)
        at = (key + step) * 1000000 + np.rint((hi + 1000) * 100).astype(int)
        stand |= np.searchsorted(both, at - 6) < np.searchsorted(both, at + 6, "right")
    solid = hi - lo >= RISE
    # loose things: small in plan, and low or thin
    plan = np.zeros((nz, nx), bool)
    plan.ravel()[key] = True
    label, count = ndimage.label(plan, np.ones((3, 3)))
    of = label.ravel()[key]
    ids = np.arange(1, count + 1)
    foot, top = ndimage.minimum(lo, of, ids), ndimage.maximum(hi, of, ids)
    gx, gz = key % nx + ox, key // nx + oz
    left, right = ndimage.minimum(gx, of, ids), ndimage.maximum(gx, of, ids) + 1
    near, far = ndimage.minimum(gz, of, ids), ndimage.maximum(gz, of, ids) + 1
    small = np.maximum(right - left, far - near) * CELL <= 2.6
    waist = (lo < foot[of - 1] + 1.3) & (hi > foot[of - 1] + 1.1)
    pole = ndimage.sum(waist, of, ids) <= 6
    loose = small & (top - foot >= RISE) & ((top - foot <= WEIGH) | (pole & (top - foot < BAND[1])))
    if walls is not None and loose.any():
        middle = sh.points((left + right) / 2 * CELL, (near + far) / 2 * CELL)
        loose &= sh.distance(walls, middle) > .9
    for k in np.flatnonzero(loose):
        on = of == k + 1
        body = on & (lo < foot[k] + WEIGH)
        x, z = (gx[body] + .5) * CELL, (gz[body] + .5) * CELL
        c = np.array((x.mean(), z.mean()))
        q = np.column_stack((x, z)) - c
        axis = np.linalg.eigh(q.T @ q)[1][:, 1]
        along, across = q @ axis, q @ (-axis[1], axis[0])
        half, r = np.ptp(along) / 2 + CELL / 2, min(.75, max(.12, np.ptp(across) / 2 + CELL / 3))
        c = c + axis * (along.max() + along.min()) / 2
        rows = max(1, math.ceil((half - r) / r + .2)) if half > r * 1.3 else 1
        spots = [c + axis * s for s in (np.linspace(r - half, half - r, rows) if rows > 1 else (0.,))]
        reach = math.hypot(right[k] - left[k], far[k] - near[k]) * CELL / 2 - (half - r if rows > 1 else 0)
        end = axis * (2 * (half - r)) if rows > 1 else axis * 0
        out["props"].append([[[round(float(v), 2) for v in (*s, r, foot[k] - .1, top[k])] for s in spots],
                             [round(float(v), 2) for v in (max(reach, r) + .1, foot[k] - .1, top[k] + .2, *end)]])
    # the rest in half-metre columns
    if stand.any():
        wall, high = np.flatnonzero(stand), np.full((nz + 6, nx + 6), -1e9)
        np.maximum.at(high.ravel(), (tk // nx + 3) * (nx + 6) + tk % nx + 3, th)
        end = hi[wall] - SINK
        for i in range(-3, 4):
            for j in range(-3, 4):
                by = high[key[wall] // nx + 3 + i, key[wall] % nx + 3 + j]
                end = np.where(by > hi[wall] - CLIMB, np.minimum(end, by - .2), end)
        hi = hi.copy()
        hi[wall] = end
    slab = np.zeros(nx * nz, bool)                          # (the riser of a step alone is no slab)
    slab[cell[lying[owner]]] = True
    keep = ~loose[of - 1] & (solid | slab[key])
    key, lo, hi, gx, gz, stand, solid = (v[keep] for v in (key, lo, hi, gx, gz, stand, solid))
    x, z = (gx + .5) * CELL, (gz + .5) * CELL
    if len(taken) and len(x):
        s = np.asarray(taken, float)
        import scipy.spatial
        pairs = scipy.spatial.cKDTree(s[:, :2]).query_ball_point(np.column_stack((x, z)), s[:, 2].max() + .1)
        keep = np.array([not any(math.hypot(s[j, 0] - a, s[j, 1] - b) < s[j, 2] + .1 and s[j, 3] < lo_ + .5 and s[j, 4] > hi_ - .3 for j in row)
                         for row, a, b, lo_, hi_ in zip(pairs, x, z, lo, hi)], bool)
        x, z, lo, hi, gx, gz, solid = (v[keep] for v in (x, z, lo, hi, gx, gz, solid))
    if len(x):
        group = np.column_stack((gx // 2, gz // 2, np.floor(lo / 1.5).astype(int), solid))
        kinds, inv = np.unique(group, axis=0, return_inverse=True)
        inv = inv.ravel()
        many = np.bincount(inv)
        mean = [np.bincount(inv, v) / many for v in (x, z)]
        low, high = np.full(len(many), 1e9), np.full(len(many), -1e9)
        np.minimum.at(low, inv, lo)
        np.maximum.at(high, inv, hi)
        out["posts"] = np.round(np.column_stack((*mean, (.14 + .05 * many) * np.where(kinds[:, 3], 1, -1), low, high)), 2).tolist()
    return out


def _climb(t, keep, floor):
    """Which surfaces above the reach of the ground can be walked up to: those that follow each other from a kept one in steps."""
    import shapely as sh
    high = np.flatnonzero(~keep & (t[:, 4] >= floor + 2.9) & (t[:, 4] < floor + BAND[1] + 1.5))
    front = np.flatnonzero(keep & (t[:, 4] > floor + 2.2))
    box = sh.box(t[high, 0] - .13, t[high, 1] - .13, t[high, 2] + .13, t[high, 3] + .13)
    tree, new = sh.STRtree(box), np.zeros(len(t), bool)
    while len(front) and len(high):
        a, b = tree.query(sh.box(*t[front, :4].T), predicate="intersects")
        b = high[np.unique(b[abs(t[high[b], 4] - t[front[a], 4]) < .7])]
        front = b[~new[b]]
        new[front] = True
    return new


def install(w):
    """Obstacles and footings of the placed models within reach of somebody on the ground or on a bridge: World.posts,
    World.prop_parts (the other posts of a thing that breaks as one) and World.ledges (2 m hash of tops, World.plat_h)."""
    posts, tops, w.ledges, w.prop_parts = [], [], {}, {}
    loose, everything = [], []                              # (`everything`: of a hall's inside, on whatever floor)
    for path, found, (dx, base, dz) in getattr(w, "ultra_shapes", ()):
        with open(path, "rb") as f:
            for name, rows, move in (("posts", posts, (dx, dz, 0, base, base)), ("tops", tops, (dx, dz, dx, dz, base))):
                at, n = found[name]
                f.seek(at)
                rows.append(np.fromfile(f, np.float32, n * 5).reshape(-1, 5).astype(np.float64) + move)
        everything.append(bool(found.get("all")))
        loose += [([(x + dx, z + dz, r, lo + base, hi + base) for x, z, r, lo, hi in spots], hide) for spots, hide in found["props"]]
    if not posts:
        return

    def floors(x, z):
        ground = w.th_v(x, z).astype(np.float64)
        deck = ground.copy()
        w.apply_deck_heights(x, z, deck)
        return ground, deck
    p, t = np.concatenate(posts), np.concatenate(tops)
    held, keep = (np.repeat(everything, list(map(len, rows))) for rows in (posts, tops))
    for floor in floors(p[:, 0], p[:, 1]):
        held |= (p[:, 3] < floor + 1.8) & (p[:, 4] > floor + .1) & ((p[:, 2] > 0) | (p[:, 3] > floor + .9))
    wide = np.maximum(t[:, 2] - t[:, 0], t[:, 3] - t[:, 1]) > 2.
    for u in (0, .5, 1):
        for v in (0, .5, 1):
            on = np.flatnonzero(wide & ~keep) if u != .5 or v != .5 else np.arange(len(t))
            q = t[on]
            for floor in floors(q[:, 0] * (1 - u) + q[:, 2] * u, q[:, 1] * (1 - v) + q[:, 3] * v):
                keep[on] |= (q[:, 4] > floor + .06) & (q[:, 4] < floor + 3.)
    up = _climb(t, keep, w.th_v((t[:, 0] + t[:, 2]) / 2, (t[:, 1] + t[:, 3]) / 2))
    if up.any():                                            # railings and pillars of the floors up there
        import shapely as sh
        rest, tree = np.flatnonzero(~held), sh.STRtree(sh.box(*t[up, :4].T))
        a, b = tree.query(sh.points(p[rest, :2]), predicate="dwithin", distance=1.)
        q, h = p[rest[a]], t[up][b, 4]
        held[rest[a[(q[:, 3] < h + 1.8) & (q[:, 4] > h + .1) & ((q[:, 2] > 0) | (q[:, 3] > h + .9))]]] = True
    keep |= up
    p = p[held]
    p[:, 2] = abs(p[:, 2])
    for x0, z0, x1, z1, h in t[keep].round(2).tolist():
        for i in range(math.floor(x0 / 2), math.ceil(x1 / 2)):
            for j in range(math.floor(z0 / 2), math.ceil(z1 / 2)):
                w.ledges.setdefault((i, j), []).append((x0, z0, x1, z1, h))
    w.posts = [*w.posts, *((*row, "solid") for row in p.round(2).tolist()
                           if not w.road_surface_tiles or w._road_surface_height(row[0], row[1]) != 6)]        # (6 is asphalt)
    mine = {}                                               # posts a maker placed by hand on what turns out to be loose
    for spots, _ in loose:
        for x, z, r, *_ in spots:
            for i in range(math.floor(x - r), math.floor(x + r) + 1):
                for j in range(math.floor(z - r), math.floor(z + r) + 1):
                    mine.setdefault((i, j), []).append((x, z, r))
    w.posts = [q for q in w.posts if not (len(q) > 5 and q[5] == "solid" and
                                          any(math.hypot(x - q[0], z - q[1]) < r for x, z, r in mine.get((math.floor(q[0]), math.floor(q[1])), ())))]
    for spots, (reach, lo, hi, dx, dz) in loose:
        ground = w.ground_y(*spots[0][:2])
        base = spots[0][3] - lo
        ends = {0: (dx, dz), len(spots) - 1: (-dx, -dz)} if len(spots) > 1 else {0: ()}
        for k, spot in enumerate(spots):                    # whichever is hit hides the whole
            far = 0 if k in ends else math.hypot(dx, dz) / 2
            w.posts.append((*spot, (reach + far, lo + base - ground, hi + base - ground, *ends.get(k, ()))))
            w.prop_parts[spot[:2]] = [s for s in spots if s is not spot]
