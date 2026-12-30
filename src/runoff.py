"""Rainwater on the streets: it stands in pools where it is flat, spills over, runs off to both sides and along the kerbs downhill.

field() works out where the water of a chunk goes, from the slope of the asphalt or the paving and the way to the nearest edge.
Pools moves the water itself over these slopes, a metre a cell and five times a second on a thread of its own.
gl3d.SOLID_FS draws both; Flecks are the bubbles, glints and drops carried along, moved by the vertex shader.

The texture holds the 8 x 8 chunks around the player at one pixel per metre and repeats every 960 m, as roadwear's:
x = metres to the edge (negative outside), yz = velocity in m/s, w = height of the surface."""
import math
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pyray as rl
import shapely as sh
from PIL import Image, ImageDraw
from scipy.ndimage import distance_transform_edt, gaussian_filter

import roadwear
import startcache

SIDE, FINE, PAD = roadwear.SIDE, 4, 16                      # chunks along the texture, pixels per metre while measuring, metres around a chunk
UNIT = 11                                                   # texture unit and material map of the field: the only one gl3d leaves free
CAMBER = .025                                               # how strongly a street sheds its water to the sides
AROUND8 = np.array([(1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1)])
DRY = -9.                                                   # "distance to the edge" where nothing runs
WALLS = {0, 1, 2, 4, 5, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18}     # materials of the buildings (bake.Streamer._mesh_data)
COUNT, AROUND = 5000, 30.                                   # flecks, metres around the view

_fields, _slots = {}, {}
_texture = None


def measure(w, key):
    """Work out a chunk's water; runs on the chunk-prep thread."""
    if key in _fields:
        return
    paved = getattr(w, "paved", None)
    if paved is not None:
        box = sh.box(*(np.multiply(key, w.chunk) - PAD), *(np.multiply(np.add(key, 1), w.chunk) + PAD))
        paved = paved.intersection(box) if paved.intersects(box) else None
    _fields[key] = startcache.cached(w, f"runoff_{key[0]}_{key[1]}", (field, _halve, _soft, roadwear._asphalt),
                                     lambda: field(w, key, paved),
                                     (w.chunk, FINE, PAD, CAMBER, DRY, tuple(roadwear.ASPHALT), paved.wkb if paved is not None else None))


def _halve(a):
    return a.reshape(a.shape[0] // FINE, FINE, -1, FINE).mean((1, 3))


def _soft(a, on, sigma):
    """Smoothed inside the mask only."""
    return gaussian_filter(a * on, sigma) / np.maximum(gaussian_filter(on, sigma), .02)


def field(w, key, paved):
    size = int(w.chunk) + 2 * PAD
    n = size * FINE
    lo = np.multiply(key, w.chunk) - PAD
    tris = np.concatenate([roadwear._asphalt(w, (key[0] + i, key[1] + j)) for i in (-1, 0, 1) for j in (-1, 0, 1)]).astype(float)
    at = (tris[:, :, ::2] - lo) * FINE - .5
    near = ((at.max(1) > 0) & (at.min(1) < n)).all(1)
    tris, at = tris[near], at[near]
    top = np.argsort(tris[:, :, 1].max(1))                   # a deck covers the street below it
    tris, at = tris[top], at[top]
    ids = Image.new("I", (n, n))
    draw = ImageDraw.Draw(ids)
    for i, face in enumerate(at.reshape(-1, 6).tolist(), 1):
        draw.polygon(face, fill=i)
    ids = np.asarray(ids)
    stone = np.zeros((n, n), bool)
    for part in sh.get_parts(paved) if paved is not None else ():
        if part.geom_type == "Polygon" and not part.is_empty:
            one = Image.new("1", (n, n))
            draw = ImageDraw.Draw(one)
            draw.polygon(((np.array(part.exterior.coords) - lo) * FINE - .5).ravel().tolist(), fill=1)
            for hole in part.interiors:
                draw.polygon(((np.array(hole.coords) - lo) * FINE - .5).ravel().tolist(), fill=0)
            stone |= np.asarray(one)
    wet = (ids > 0) | stone
    out = np.zeros((size, size, 4), np.float32)
    out[..., 0] = DRY
    cut = slice(PAD, -PAD)
    if not wet.any():
        return out[cut, cut].copy()
    d = _halve(distance_transform_edt(wet) - distance_transform_edt(~wet)) / FINE
    road = _halve(np.where(ids > 0, distance_transform_edt(ids > 0), 0.)) / FINE      # paving beside the asphalt is no way out for its water: there is a kerb
    asphalt = ids[FINE // 2::FINE, FINE // 2::FINE]
    d = np.where(asphalt > 0, np.minimum(d, road), d)

    z, x = np.mgrid[0:size, 0:size] + .5
    x, z = x + lo[0], z + lo[1]
    height = w.th_v(x.ravel(), z.ravel()).reshape(x.shape).astype(float)
    gz, gx = np.gradient(height)
    height += .04                                            # paving.LIFT
    if len(tris):
        normal = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
        tilt = -normal[:, ::2] / normal[:, 1:2]
        k = asphalt - 1
        on = k >= 0
        k = k[on]
        gx[on], gz[on] = tilt[k].T
        height[on] = tris[k, 0, 1] + tilt[k, 0] * (x[on] - tris[k, 0, 0]) + tilt[k, 1] * (z[on] - tris[k, 0, 2])
    on = (d > 0).astype(float)
    gx, gz = _soft(gx, on, 3.), _soft(gz, on, 3.)
    ez, ex = np.gradient(gaussian_filter(d, .8))             # away from the edge
    vx, vz = -gx - CAMBER * ex, -gz - CAMBER * ez
    into = np.minimum(vx * ex + vz * ez, 0.) * (1. - np.clip((d - .4) / 1.6, 0., 1.)) / np.maximum(ex * ex + ez * ez, .25)
    vx, vz = vx - into * ex, vz - into * ez                  # the kerb turns the water along the street
    slope = np.hypot(vx, vz)
    speed = np.minimum(6. * np.sqrt(slope), 2.2) / np.maximum(slope, 1e-4)
    i, j = distance_transform_edt(on == 0, return_distances=False, return_indices=True)
    out[..., 0] = np.clip(d, DRY, 40.)
    for c, a in enumerate((vx * speed, vz * speed, height), 1):
        out[..., c] = a[i, j]                                # carried on past the edge, for the texture filter
    return out[cut, cut].copy()


def texture(w):
    global _texture
    if _texture is None:
        n = int(w.chunk) * SIDE
        blank = np.zeros((n, n, 4), np.float32)
        blank[..., 0] = DRY
        img = rl.Image(rl.ffi.cast("void *", rl.ffi.from_buffer(blank)), n, n, 1, rl.PIXELFORMAT_UNCOMPRESSED_R32G32B32A32)
        _texture = rl.load_texture_from_image(img)
        rl.set_texture_filter(_texture, rl.TEXTURE_FILTER_BILINEAR)
        rl.set_texture_wrap(_texture, rl.TEXTURE_WRAP_REPEAT)
    return _texture


def bind(w, model):
    model.materials[0].maps[UNIT].texture = texture(w)


def place(w, centre):
    """Upload one measured chunk around `centre` that is not in the texture yet, the nearest first."""
    if _texture is None:
        return
    n, h = int(w.chunk), SIDE // 2
    # Prep workers can finish while this frame checks texture slots. Use
    # one snapshot for both upload selection and eviction.
    keys = tuple(_fields)
    todo = [k for k in keys if -h <= k[0] - centre[0] < h and -h <= k[1] - centre[1] < h
            and _slots.get((k[0] % SIDE, k[1] % SIDE)) != k]
    if todo:
        key = min(todo, key=lambda k: max(abs(k[0] - centre[0]), abs(k[1] - centre[1])))
        slot = key[0] % SIDE, key[1] % SIDE
        rl.update_texture_rec(_texture, rl.Rectangle(slot[0] * n, slot[1] * n, n, n),
                              rl.ffi.cast("void *", rl.ffi.from_buffer(_fields[key])))
        _slots[slot] = key
    for key in keys:
        if max(abs(key[0] - centre[0]), abs(key[1] - centre[1])) > 40:
            _fields.pop(key, None)


# ------------------------------------------------------------------ roofs
CELL = .5                                                   # metres a cell of the roof map
DROPS, GUSH = 3, 60                                         # drops one behind the other under the eaves, more where much comes down; splashes of a downpipe
_falls = {}


def roofs(w, key):
    """Rain that the buildings of a chunk shed, from the triangles they are drawn with: every bit of roof sends its water down the
    steepest way until it reaches the open.  Where a downpipe reaches the ground there, it carries the water of the eaves around.
    -> (falls: x, z, top, bottom, away x, away z, square metres of roof, 1 at the foot of a pipe), their square metres per cell of `field`."""
    size = int(w.chunk)
    source = np.zeros((size, size), np.float32)
    none = np.zeros((0, 8), np.float32), source
    parts = [w.mesh_arrays(*span)[0] for m, span in w.chunks.get(key, {}).get("m", {}).items() if m in WALLS]
    if not parts:
        return none
    t = np.concatenate([p[:len(p) // 3 * 3] for p in parts]).reshape(-1, 3, 3)
    mid = t.mean(1)
    ground = w.th_v(mid[:, 0], mid[:, 2])
    n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    area = np.linalg.norm(n, axis=1)
    low = t[:, :, 1].min(1) - ground
    extent = np.ptp(t, axis=1)
    thin = (extent[:, 1] > 2.) & (np.hypot(extent[:, 0], extent[:, 2]) < .2) & (low < .8)
    pipes = np.column_stack([mid[thin][:, ::2], t[thin, :, 1].max(1)])
    top = (abs(n[:, 1]) > .25 * area) & (low > 2.2) & (area > .004)
    t, area = t[top], area[top]
    if not len(t):
        return none
    lo = t[:, :, ::2].min((0, 1)) - 2 * CELL                   # a building belongs to one chunk, but may reach over its rim
    shape = tuple((np.ceil((t[:, :, ::2].max((0, 1)) - lo) / CELL) + 3).astype(int)[::-1])
    rng = np.random.default_rng(242)
    height = np.full(shape[0] * shape[1], -1e9, np.float32)
    many = np.minimum(np.ceil(area / 2 * 24).astype(int) + 1, 20000)
    for at in np.array_split(np.arange(len(t)), many.sum() // 2_000_000 + 1):
        face = at.repeat(many[at])                              # the triangles as points, some 24 to the square metre
        a, b = rng.random((2, len(face)), np.float32)
        a, b = np.where(a + b > 1, 1 - a, a), np.where(a + b > 1, 1 - b, b)
        p = t[face, 0] + a[:, None] * (t[face, 1] - t[face, 0]) + b[:, None] * (t[face, 2] - t[face, 0])
        cell = ((p[:, 2] - lo[1]) / CELL).astype(int) * shape[1] + ((p[:, 0] - lo[0]) / CELL).astype(int)
        np.maximum.at(height, cell, p[:, 1])
    roof = height > -1e8
    cells = np.flatnonzero(roof)
    z, x = np.divmod(cells, shape[1])
    around = cells[:, None] + AROUND8[:, 1] * shape[1] + AROUND8[:, 0]
    fall = (height[cells][:, None] - height[around]) / np.where(np.arange(8) % 2, math.sqrt(2.), 1.)
    fall[~roof[around]] = -1e9                                 # the open: only where nothing on the roof lies lower
    best = fall.argmax(1)
    down = fall[np.arange(len(cells)), best] > .005
    follow = np.arange(height.size)
    follow[cells[down]] = around[np.arange(len(cells)), best][down]
    for _ in range(11):
        follow = follow[follow]
    ends = follow[cells]
    share = np.bincount(ends, minlength=height.size) * CELL * CELL
    # a flat roof or one behind a parapet is drained to the nearest eaves of about its height
    flat = np.zeros_like(share)
    rim = (~roof[around]).any(1)
    edge = cells[rim]
    pits = np.setdiff1d(np.unique(ends), edge)
    ez, ex = np.divmod(edge, shape[1])
    if not len(edge):
        return none
    for i in range(0, len(pits), 500):
        pz, px = np.divmod(pits[i:i + 500], shape[1])
        far = np.hypot(ex - px[:, None], ez - pz[:, None]) + 4. * np.abs(height[edge] - height[pits[i:i + 500]][:, None])
        np.add.at(flat, edge[far.argmin(1)], share[pits[i:i + 500]])
    drip = edge[share[edge] + flat[edge] > .1]
    if not len(drip):
        return none
    z, x = np.divmod(drip, shape[1])
    free = ~roof[drip[:, None] + AROUND8[:, 1] * shape[1] + AROUND8[:, 0]]
    away = (free[:, :, None] * AROUND8 / np.hypot(*AROUND8.T)[:, None]).sum(1)
    away /= np.maximum(np.linalg.norm(away, axis=1), 1e-3)[:, None]
    at = np.stack([(x + .5) * CELL + lo[0], (z + .5) * CELL + lo[1]], 1) + away * .3
    falls = np.column_stack([at, height[drip] - .05, np.zeros(len(drip)), away, share[drip] + flat[drip], np.zeros(len(drip))])
    inside = falls[:, 2] - w.th_v(at[:, 0], at[:, 1]) > 10.       # a tall block has the pipes of its flat roof inside
    pitched = np.where(inside, share[drip], falls[:, 6])
    led = np.zeros(len(falls), bool)
    out = np.zeros((0, 8))
    if len(pipes):
        _, first = np.unique(np.round(pipes[:, :2] / .5).astype(int), axis=0, return_index=True)
        pipes = pipes[first]
        d = np.hypot(at[:, None, 0] - pipes[:, 0], at[:, None, 1] - pipes[:, 1])
        real = (d + 2. * (abs(falls[:, None, 2] - pipes[:, 2]) > 1.1)).min(0) < 1.2      # up to the eaves: the others are posts, columns, window bars
        for i in range(len(pipes)):                             # one of a pair is enough
            real[i] &= not (real[:i] & (np.hypot(*(pipes[:i, :2] - pipes[i, :2]).T) < 4.)).any()
        d[:, ~real] = 1e9
        near, i = d.min(1), d.argmin(1)
        led = near < 9.                                         # the gutter leads there
        took = np.bincount(i[led], falls[led, 6], len(pipes))
        foot = np.flatnonzero(took > .5)
        if len(foot):
            who = np.array([np.flatnonzero(led & (i == k))[near[led & (i == k)].argmin()] for k in foot])
            out = np.column_stack([pipes[foot, :2] + away[who] * .12, np.zeros((len(foot), 2)), away[who], took[foot], np.ones(len(foot))])
    falls[:, 6] = pitched
    falls = np.concatenate((falls[~led & (pitched > .1)], out))
    falls[:, 3] = [w.ground_y(a, b) for a, b in falls[:, :2].tolist()]
    falls[falls[:, 7] > 0, 2] = falls[falls[:, 7] > 0, 3] + .15
    falls = falls[(falls[:, 7] > 0) | (falls[:, 2] - falls[:, 3] > 1.8)]
    i, j = (np.floor(falls[:, k]).astype(int) - key[n] * size for k, n in ((1, 1), (0, 0)))
    np.add.at(source, (np.clip(i, 0, size - 1), np.clip(j, 0, size - 1)), falls[:, 6])
    return falls.astype(np.float32), source


# ------------------------------------------------------------------ the water itself
CELLS, TICK = 256, .2                                       # metres of the simulated square, seconds per step
WATER_UNIT = 8                                              # a cube map of raylib's materials that the game never uses
RAIN, SEEP, GULLY, DRYING = .25, .03, .05, .05              # mm/s at full rain; shares per second that leave a pool, and a kerb through its gullies; mm/s
BRIM = 6.                                                   # mm in a pool on level ground before it spills over
FLOOD = 40.                                                 # mm more than that and the drains swallow the rest


def _links(d, vx, vz):
    """Where the running water of every cell goes in a step: [(cells, targets, share)], the capacity of its pool, its speed,
    whether it is a street, what its gullies take, the nearest street cell."""
    n = d.shape[0]
    on = d > 0
    v = np.hypot(vx, vz)
    turn = np.arctan2(vz, vx) / (math.pi / 4) % 8
    first = turn.astype(int) % 8
    part = turn - np.floor(turn)
    z, x = np.mgrid[0:n, 0:n]
    target, open_ = [], []
    for k in (first, (first + 1) % 8):
        tx, tz = x + AROUND8[k, 0], z + AROUND8[k, 1]
        inside = (tx >= 0) & (tx < n) & (tz >= 0) & (tz < n)
        at = np.where(inside, tz * n + tx, 0)
        target.append(at)
        open_.append(on & (~inside | on.ravel()[at]))        # (past the rim of the square it is simply gone, see step)
        target[-1][~inside] = n * n
    share = [np.where(open_[1], 1 - part, 1.) * open_[0], np.where(open_[0], part, 1.) * open_[1]]
    links = []
    for k, at, s in zip((first, (first + 1) % 8), target, share):
        s = s * np.minimum(v * TICK / np.where(k % 2, math.sqrt(2.), 1.), .8)
        cells = np.flatnonzero(s > 0)
        links.append((cells, at.ravel()[cells], s.ravel()[cells].astype(np.float32)))
    slope = (v / 6.) ** 2
    hold = BRIM * np.exp(-(np.maximum(slope - CAMBER, 0.) / .03) ** 2) * (.6 + .4 * np.exp(-np.maximum(d, 0.) / 1.5)) * on      # deepest along the sides
    i, j = distance_transform_edt(~on, return_distances=False, return_indices=True)
    return (links, hold.astype(np.float32).ravel(), v.astype(np.float32).ravel(), on.ravel(),
            (np.clip(1. - d, 0., 1.) * on * GULLY).astype(np.float32).ravel(), (i * n + j).ravel())


def step(h, ground, rain, roofs=0.):
    """One tick of the water depths h (mm).  roofs: square metres of roof that rain into each cell."""
    links, hold, _, on, gully, _ = ground
    pool = np.minimum(h, hold)
    free = h - pool
    pool *= SEEP                                              # a pool drains a little all the time
    out = h - h * gully * TICK + on * ((RAIN * rain - DRYING * (rain < .05)) * TICK) + roofs * (RAIN * TICK)
    for cells, target, share in links:
        gone = (free + pool)[cells] * share
        out[cells] -= gone
        out += np.bincount(target, gone, h.size + 1)[:-1]
    return np.clip(out, 0., hold + FLOOD).astype(np.float32)


class Pools:
    """Depths in the square around the view.  Texture: x = how full the pools are, y = how much water runs, zw = both one step ago."""

    def __init__(self):
        self.thread = ThreadPoolExecutor(1, thread_name_prefix="rainwater")
        self.roofer, self.roof = ThreadPoolExecutor(1, thread_name_prefix="roofs"), None
        self.shed = self.source = 0.
        self.job = self.corner = self.h = self.ground = self.now = None
        self.wheels = []
        self.known, self.due, self.shown, self.age = 0, 0., None, 0.
        self.texture = self.shader = None

    def _advance(self, w, corner, keys, rain, wetness, shed, wheels=()):
        """On the thread: follow the view, then one step -> bytes of the texture."""
        n = CELLS
        if corner != self.corner or keys != self.known:
            f = np.zeros((n, n, 3), np.float32)
            f[..., 0] = DRY
            source = np.zeros((n, n), np.float32)
            size = int(w.chunk)
            for key, a in list(_fields.items()):
                x, z = key[0] * size - corner[0], key[1] * size - corner[1]
                x0, x1, z0, z1 = max(x, 0), min(x + size, n), max(z, 0), min(z + size, n)
                if x0 < x1 and z0 < z1:
                    f[z0:z1, x0:x1] = a[z0 - z:z1 - z, x0 - x:x1 - x, :3]
                    if key in _falls:
                        source[z0:z1, x0:x1] = _falls[key][1][z0 - z:z1 - z, x0 - x:x1 - x]
            ground = _links(f[..., 0], f[..., 1], f[..., 2])
            onto = ground[5]                                  # what lands beside a street within three metres reaches it
            close = np.flatnonzero((source.ravel() > 0) & (np.abs(onto // n - np.arange(n * n) // n) + np.abs(onto % n - np.arange(n * n) % n) < 4))
            self.source = np.bincount(onto[close], source.ravel()[close], n * n).astype(np.float32)
            fresh = ground[1] * min(1., wetness * 1.1)
            new, move = fresh.reshape(n, n).copy(), None
            if self.h is not None:
                move = corner[0] - self.corner[0], corner[1] - self.corner[1]
                if max(map(abs, move)) < n:
                    a, b = (slice(max(m, 0), n + min(m, 0)) for m in move)
                    c, e = (slice(max(-m, 0), n + min(-m, 0)) for m in move)
                    was = self.ground[3].reshape(n, n)[b, a]
                    new[e, c] = np.where(was, self.h.reshape(n, n)[b, a], new[e, c])
                    if was.sum() < .7 * ground[3].reshape(n, n)[e, c].sum():
                        move = None                           # most of the streets came in only now
                else:
                    move = None
            self.h, self.ground, self.corner, self.known = new.ravel(), ground, corner, keys
            if move is None:                                 # begun or teleported in the rain: the kerbs run already
                for _ in range(150 if rain > .05 else 0):
                    self.h = step(self.h, ground, rain, self.source * shed)
                self.now = None
        self.h = step(self.h, self.ground, rain, self.source * shed)
        for x, z, sx, sz, travel in wheels:                   # a tyre throws a quarter metre of its cell aside, a third of that is lost as spray
            a, b = ((int(math.floor(v)) - corner[1]) * n + int(math.floor(u)) - corner[0] for u, v in ((x, z), (x + 1.2 * sx, z + 1.2 * sz)))
            if 0 <= a < n * n and 0 <= b < n * n:
                gone = self.h[a] * min(.25 * travel, .5)
                self.h[a] -= gone
                self.h[b] += .67 * gone * self.ground[3][b]
        _, hold, v, _, _, near = self.ground
        pool = np.minimum(self.h, hold)
        out = np.empty((n * n, 2), np.uint8)
        out[:, 0] = pool * (255. / BRIM)
        out[:, 1] = 255. * (1. - np.exp((pool - self.h) * (.35 + v) / 9.))
        out = out[near]                                      # carried on past the edge, for the texture filter
        out = np.roll(out.reshape(n, n, 2), (corner[1] % n, corner[0] % n), (0, 1))      # world metres modulo the square
        both = np.concatenate((out, out if self.now is None else self.now), 2)
        self.now = out
        return both

    def update(self, w, x, z, dt, rain, wetness):
        """Main thread, every frame."""
        if wetness < .005 and rain < .02:
            if self.h is not None and self.job is None:
                self.h = self.shown = self.corner = None
                self._push(0.)
            return
        self.shed = strength(wetness, rain)
        if self.roof is not None and self.roof[1].done():
            key, job = self.roof
            self.roof = None
            _falls[key] = job.result()
        if self.roof is None:
            size = w.chunk
            todo = [k for i in range(-1, 2) for j in range(-1, 2) if (k := (int(x // size) + i, int(z // size) + j)) not in _falls]
            if todo:
                key = min(todo, key=lambda k: math.hypot((k[0] + .5) * size - x, (k[1] + .5) * size - z))
                self.roof = key, self.roofer.submit(self._roofs, w, key)
        self.due += dt
        self.age += dt
        if self.job is not None and self.job.done():
            job, self.job = self.job, None
            self.shown = job.result()
            self.age = 0.
            self._upload()
        if self.job is None and self.due >= TICK:
            self.due = min(self.due - TICK, TICK)
            corner = tuple(int((v - CELLS / 2) // 16) * 16 for v in (x, z))
            self.job = self.thread.submit(self._advance, w, corner, len(_fields) + len(_falls), rain, wetness, self.shed, self.wheels)
            self.wheels = []
        self._push(1. + min(self.age / TICK, 1.) if self.shown is not None else 0.)

    @staticmethod
    def _roofs(w, key):
        falls, source = startcache.cached(w, f"rooffalls_{key[0]}_{key[1]}", (roofs,), lambda: roofs(w, key), (CELL, getattr(w, "ultra_key", None)))
        return falls, source, _drops(falls)

    def _upload(self):
        if self.texture is None:
            img = rl.gen_image_color(CELLS, CELLS, rl.BLANK)
            self.texture = rl.load_texture_from_image(img)
            rl.unload_image(img)
            rl.set_texture_filter(self.texture, rl.TEXTURE_FILTER_BILINEAR)
            rl.set_texture_wrap(self.texture, rl.TEXTURE_WRAP_REPEAT)
        rl.update_texture(self.texture, rl.ffi.cast("void *", rl.ffi.from_buffer(self.shown)))

    def _push(self, state):
        """state: 0 no water worked out, else 1 + how far from the last step to this one."""
        import gl3d
        road = gl3d.road_detail()
        if road:
            if self.shader is None:
                self.shader = road[0], rl.get_shader_location(road[0], "poolState")
            rl.set_shader_value(self.shader[0], self.shader[1], rl.ffi.new("float *", state), rl.SHADER_UNIFORM_FLOAT)
        if state and self.texture is not None:
            rl.rl_active_texture_slot(WATER_UNIT)
            rl.rl_enable_texture(self.texture.id)
            rl.rl_active_texture_slot(0)

    def push(self, x, z, side_x, side_z, travel):
        """A wheel rolled `travel` metres through the water here."""
        if self.shown is not None and len(self.wheels) < 400:
            self.wheels.append((x, z, side_x, side_z, travel))

    def running(self, x, z):
        """How much water runs here, 0..1."""
        a, c = self.shown, self.corner
        if a is None or c is None or not (0 <= x - c[0] < CELLS and 0 <= z - c[1] < CELLS):
            return 0.
        return float(a[int(z // 1) % CELLS, int(x // 1) % CELLS, 1]) / 255.

    def level(self, x, z, wet):
        """How full the pools are here, 0..1: `wet` for the shape of a puddle (gl3d.puddleField, weather.puddle_at)."""
        a, c = self.shown, self.corner
        if a is None or c is None or not (0 <= x - c[0] < CELLS and 0 <= z - c[1] < CELLS):
            return wet
        return float(a[int(z // 1) % CELLS, int(x // 1) % CELLS, 0]) / 255. * min(1., wet * 4.)


def strength(wetness, rain):
    """How much the roofs shed, 0..1: it swells with the rain and trickles on while everything dries."""
    a, b = (min(1., max(0., v)) for v in ((max(wetness, .72 * rain) - .1) / .6, rain / .5))
    return a * a * (3. - 2. * a) * (.12 + .88 * b)


pools = Pools()


VS = """#version 330
in vec3 vertexPosition; in vec2 vertexTexCoord;             // three random numbers; the corner
uniform mat4 mvp; uniform sampler2D field, pool; uniform vec3 eye; uniform vec4 box;      // box: centre, half size, time
out vec2 p; out float a; out float kind;
vec4 water(vec2 at){ return textureLod(field, at / 960.0, 0.0); }
float h(float n){ return fract(sin(n) * 43758.5453); }
void main(){
  vec3 s = vertexPosition;
  p = vertexTexCoord; a = 0.0;
  kind = floor(s.z * 10.0);                                  // 0 a drop thrown up, 1-3 bubbles, the rest glints
  gl_Position = vec4(2.0, 2.0, 2.0, 1.0);
  float life = 1.3 + 0.9 * fract(s.z * 71.3), clock = box.w / life + s.x * 7.0 + s.z * 13.0, turn = floor(clock), age = fract(clock);
  vec2 at = vec2(h(s.x * 91.7 + turn * 0.137), h(s.y * 47.3 + turn * 0.219)) * 2.0 * box.z;
  at = box.xy - box.z + mod(at - box.xy + box.z, 2.0 * box.z);                    // stays where it is while the view moves
  vec4 f = water(at);
  if (f.x < 0.05 || f.x > 7.0) return;
  float lane = 0.10 + 0.42 * fract(s.x * 37.9 + s.y * 5.3);                       // the side stream gathers what fell on the street
  for (int i = 0; i < 2; i++) {
    vec2 out_ = vec2(water(at + vec2(0.5, 0.0)).x - water(at - vec2(0.5, 0.0)).x, water(at + vec2(0.0, 0.5)).x - water(at - vec2(0.0, 0.5)).x);
    at += out_ / max(dot(out_, out_), 0.3) * (lane - water(at).x);
  }
  for (int i = 0; i < 6; i++) at += water(at).yz * age * life / 6.0;
  f = water(at);
  float v = length(f.yz);
  if (f.x < 0.03 || f.x > 0.9 || v < 0.12 || fract(s.y * 57.1 + s.x * 13.7) > textureLod(pool, at / 256.0, 0.0).y * 1.2) return;
  vec2 dir = f.yz / v;
  vec3 c = vec3(at.x, f.w + 0.015, at.y), along = vec3(dir.x, 0.0, dir.y), side = vec3(-dir.y, 0.0, dir.x);
  float r = fract(s.y * 19.7), far = distance(eye, c);
  vec3 to = normalize(eye - c);
  if (kind < 1.0) {
    if (v < 0.7) return;
    float t = fract(age * 3.0) * 0.26;
    c += along * t * 0.4 + side * (r - 0.5) * t; c.y += (0.7 + 0.6 * r) * t - 4.905 * t * t;
    side = normalize(cross(vec3(0.0, 1.0, 0.0), to)) * 0.007; along = cross(to, side);
  } else if (kind < 4.0) { along *= 0.008 + 0.012 * r; side *= 0.008 + 0.012 * r; }
  else { along *= (0.05 + 0.10 * r) * (0.4 + 0.7 * v); side *= 0.005 + 0.007 * r; }
  a = smoothstep(0.0, 0.2, age) * (1.0 - smoothstep(0.75, 1.0, age)) * (1.0 - smoothstep(0.55, 1.0, far / box.z)) * smoothstep(0.12, 0.5, v);
  gl_Position = mvp * vec4(c + along * p.x + side * p.y, 1.0);
}"""
FS = """#version 330
in vec2 p; in float a; in float kind;
uniform float dark;
out vec4 finalColor;
void main(){
  float r = length(p), k = 1.0 - smoothstep(0.55, 1.0, r);
  if (kind >= 1.0 && kind < 4.0) k *= 0.35 + 0.65 * smoothstep(0.3, 0.75, r);             // a bubble: bright rim
  else if (kind >= 4.0) k = (1.0 - abs(p.x)) * (1.0 - p.y * p.y) * 0.75;
  finalColor = vec4(vec3(0.90, 0.95, 1.0) * (1.0 - 0.72 * dark), k * a * 0.8);
}"""


class Flecks:
    def __init__(self):
        import gl3d
        self.shader = s = rl.load_shader_from_memory(VS, FS)
        if not s.id or s.id == rl.rl_get_shader_id_default():
            raise RuntimeError("the shader of the running water did not compile")
        self.loc = {k: rl.get_shader_location(s, k) for k in ("field", "pool", "eye", "box", "dark")}
        rl.set_shader_value(s, self.loc["field"], rl.ffi.new("int *", UNIT), rl.SHADER_UNIFORM_INT)
        rl.set_shader_value(s, self.loc["pool"], rl.ffi.new("int *", WATER_UNIT), rl.SHADER_UNIFORM_INT)
        seed = np.random.default_rng(242).random((COUNT, 3), np.float32)
        corner = np.array([(-1, -1), (-1, 1), (1, -1), (-1, 1), (1, 1), (1, -1)], np.float32)
        self.model = gl3d.make_model(seed.repeat(6, 0), np.tile(corner, (COUNT, 1)), np.full((COUNT * 6, 4), 255, np.uint8))
        self.model.materials[0].shader = s

    def draw(self, w, cam, t, dark):
        e = cam.position
        if pools.shown is None or _texture is None or e.y - w.ground_y(e.x, e.z) > AROUND:         # too small to see from higher up
            return
        bind(w, self.model)
        ahead = rl.vector3_normalize(rl.vector3_subtract(cam.target, e))
        new, f = rl.ffi.new, rl.SHADER_UNIFORM_FLOAT
        for name, value, kind in (("eye", (e.x, e.y, e.z), rl.SHADER_UNIFORM_VEC3), ("dark", (dark,), f),
                                  ("box", (e.x + ahead.x * AROUND * .6, e.z + ahead.z * AROUND * .6, AROUND, t % 3600.), rl.SHADER_UNIFORM_VEC4)):
            rl.set_shader_value(self.shader, self.loc[name], new("float[4]", [*map(float, value)]), kind)
        _transparent(cam, [self.model])


EVENTS, SPRAY, FLIGHT = 80, 44, 1.                          # splashes alive at once, drops in each, seconds they fly

SPLASH_VS = """#version 330
in vec3 vertexPosition; in vec2 vertexTexCoord; in vec4 vertexColor;                  // which splash, two random numbers; corner; four more
uniform mat4 mvp; uniform vec3 eye;
uniform vec4 at[EVENTS], push[EVENTS]; uniform float much[EVENTS];                    // xyz + age; velocity of the car, throw to the side
out vec2 p; out float a; out float sheet;
void main(){
  int e = int(vertexPosition.x + 0.5);
  p = vertexTexCoord; a = 0.0; sheet = step(vertexColor.a, 0.22);
  gl_Position = vec4(2.0, 2.0, 2.0, 1.0);
  float t = at[e].w - 0.05 * vertexColor.b;
  if (t < 0.0 || t > FLIGHT || vertexPosition.y > much[e]) return;
  vec4 s = vertexColor; float r = vertexPosition.z;
  float kick = length(push[e].zw), rise = mix(0.25, 0.85, s.r * s.g);                 // most of it leaves flat, as a wedge beside the tyre
  vec3 v = vec3(push[e].x, 0.0, push[e].y) * (0.12 + 0.38 * r) + vec3(push[e].z, 0.0, push[e].w) * (0.35 + 0.85 * s.g);
  v.y = kick * rise + 0.3;
  if (sheet > 0.5) v *= 0.75;
  float drag = mix(2.6, 0.9, s.b), gone = (1.0 - exp(-drag * t)) / drag;             // fine drops are stopped by the air sooner
  vec3 c = at[e].xyz + v * gone; c.y += 0.03 - 4.905 * t * t;
  if (c.y < at[e].y - 0.02) return;
  vec3 now = v * exp(-drag * t); now.y -= 9.81 * t;
  vec3 along = normalize(now), side = normalize(cross(along, eye - c));
  float thick = max(1.0, distance(eye, c) / 12.0);
  if (sheet > 0.5) { side *= 0.03 + 0.16 * t; along *= 0.06 + 0.02 * length(now); a = 0.34 * (1.0 - smoothstep(0.1, 0.5, t)); }
  else { side *= (0.004 + 0.009 * s.b) * thick; along *= 0.008 + 0.010 * length(now); a = 0.75 * (1.0 - t / FLIGHT); }
  gl_Position = mvp * vec4(c + side * p.x + along * p.y, 1.0);
}"""
SPLASH_FS = """#version 330
in vec2 p; in float a; in float sheet;
uniform float dark;
out vec4 finalColor;
void main(){
  float k = 1.0 - smoothstep(0.35, 1.0, length(p));
  finalColor = vec4(mix(vec3(0.90, 0.94, 0.98), vec3(0.74, 0.78, 0.80), sheet) * (1.0 - 0.72 * dark), k * a);
}"""


class Splashes:
    """Water thrown up by wheels.  add() notes where, how fast and how deep; the drops fly in the vertex shader."""

    def __init__(self):
        self.at, self.push, self.much = np.zeros((EVENTS, 4), np.float32), np.zeros((EVENTS, 4), np.float32), np.zeros(EVENTS, np.float32)
        self.at[:, 3] = 9.
        self.next, self.model = 0, None

    def add(self, x, y, z, vx, vz, side_x, side_z, depth):
        """depth: mm of water under the tyre."""
        speed = math.hypot(vx, vz)
        kick = min(.38 * speed, 7.5) * min(1., .25 + depth / 5.)
        i = self.next = (self.next + 1) % EVENTS
        self.at[i] = x, y, z, 0.
        self.push[i] = vx, vz, side_x * kick, side_z * kick
        self.much[i] = min(1., .12 + depth * speed / 60.)

    def draw(self, cam, dt, dark):
        self.at[:, 3] += dt
        if self.at[:, 3].min() > FLIGHT + .05:
            return
        import gl3d
        if self.model is None:
            sizes = "#define EVENTS %d\n#define FLIGHT %.2f\n" % (EVENTS, FLIGHT)
            self.shader = s = rl.load_shader_from_memory(SPLASH_VS.replace("330\n", "330\n" + sizes), SPLASH_FS)
            if not s.id or s.id == rl.rl_get_shader_id_default():
                raise RuntimeError("the shader of the splashes did not compile")
            self.loc = [rl.get_shader_location(s, k) for k in ("at", "push", "much", "eye", "dark")]
            n = EVENTS * SPRAY
            rng = np.random.default_rng(242)
            pos = np.column_stack([np.arange(EVENTS).repeat(SPRAY), np.tile((np.arange(SPRAY) + .5) / SPRAY, EVENTS), rng.random(n)])
            corner = np.array([(-1, -1), (-1, 1), (1, -1), (-1, 1), (1, 1), (1, -1)], np.float32)
            self.model = gl3d.make_model(pos.repeat(6, 0), np.tile(corner, (n, 1)), rng.integers(0, 256, (n, 4), np.uint8).repeat(6, 0))
            self.model.materials[0].shader = s
        s, f, e = self.shader, rl.SHADER_UNIFORM_FLOAT, cam.position
        for loc, a, kind in zip(self.loc, (self.at, self.push, self.much), (rl.SHADER_UNIFORM_VEC4, rl.SHADER_UNIFORM_VEC4, f)):
            rl.set_shader_value_v(s, loc, rl.ffi.cast("void *", rl.ffi.from_buffer(a)), kind, EVENTS)
        rl.set_shader_value(s, self.loc[3], rl.ffi.new("float[3]", [e.x, e.y, e.z]), rl.SHADER_UNIFORM_VEC3)
        rl.set_shader_value(s, self.loc[4], rl.ffi.new("float *", float(dark)), f)
        _transparent(cam, [self.model])


splashes = Splashes()


def _transparent(cam, models):
    rl.begin_mode_3d(cam)
    rl.rl_disable_depth_mask()
    rl.rl_disable_backface_culling()
    rl.begin_blend_mode(rl.BLEND_ALPHA)
    for m in models:
        rl.draw_model(m, (0., 0., 0.), 1., rl.WHITE)
    rl.end_blend_mode()
    rl.rl_enable_backface_culling()
    rl.rl_enable_depth_mask()
    rl.end_mode_3d()


FALL_VS = """#version 330
in vec3 vertexPosition; in vec3 vertexNormal; in vec2 vertexTexCoord; in vec4 vertexColor;     // the eaves; way out and height of the fall; corner; phase, seed, kind, share
uniform mat4 mvp; uniform vec3 eye; uniform float time, run;
out vec2 p; out float a; out float id;
void main(){
  p = vertexTexCoord; a = 0.0; id = floor(vertexColor.g * 255.0 + 0.5) + floor(vertexColor.r * 255.0 + 0.5) * 3.0;
  gl_Position = vec4(2.0, 2.0, 2.0, 1.0);
  if (vertexColor.a > run) return;
  float seed = vertexColor.g, tall = vertexNormal.y, far = distance(eye, vertexPosition);
  bool pipe = vertexColor.b > 0.5;
  vec3 away = vec3(vertexNormal.x, 0.0, vertexNormal.z), beside = vec3(-away.z, 0.0, away.x), at = vertexPosition, along, side;
  float thick = max(1.0, far / 14.0);                        // never thinner than a pixel
  if (pipe) {                                                // out of the foot of a downpipe, over the stones
    float T = 0.32 + 0.2 * seed, t = fract(time / T + vertexColor.r) * T, r = fract(seed * 17.3) - 0.5;
    vec3 v = away * (0.5 + 0.9 * fract(seed * 7.7)) + beside * r * 0.9 + vec3(0.0, 0.5 * fract(seed * 31.1), 0.0);
    at += v * t; at.y = max(at.y - 4.905 * t * t, vertexPosition.y - tall + 0.02);
    side = normalize(cross(v, eye - at)) * (0.003 + 0.004 * seed) * thick; along = normalize(v) * (0.015 + 0.035 * seed);
    a = 0.5 * (1.0 - t / T);
  } else {
    float T = sqrt(tall / 4.905), whole = T + 0.22, t = fract(time / whole + vertexColor.r) * whole;
    if (t < T) {                                             // falling: a bead that stretches with its speed
      float v = 9.81 * t;
      at += away * 0.10 * t; at.y -= 4.905 * t * t;
      along = vec3(0.0, 0.012 + 0.016 * v, 0.0);
      side = normalize(cross(along, eye - at)) * (0.004 + 0.004 * seed) * thick;
      a = 0.62 * smoothstep(0.0, 0.1, t);
    } else {                                                 // the crown where it hits the ground
      float k = (t - T) / 0.22;
      at += away * 0.10 * T; at.y -= tall - 0.05 * k;
      side = normalize(cross(vec3(0.0, 1.0, 0.0), eye - at)) * (0.03 + 0.10 * k); along = vec3(0.0, 0.02 + 0.05 * k, 0.0);
      a = -0.7 * (1.0 - k);
    }
  }
  a *= 1.0 - smoothstep(45.0, 75.0, far);
  gl_Position = mvp * vec4(at + side * vertexTexCoord.x + along * vertexTexCoord.y, 1.0);
}"""
FALL_FS = """#version 330
in vec2 p; in float a; in float id;
uniform float dark;
out vec4 finalColor;
void main(){
  float k;
  if (a >= 0.0) k = (1.0 - p.x * p.x) * (1.0 - smoothstep(0.4, 1.0, abs(p.y)));
  else {                                                     // droplets thrown up and out
    k = 0.0;
    for (int i = 0; i < 5; i++) {
      vec2 h = fract(sin(vec2(id + float(i) * 7.1, id * 1.7 + float(i) * 3.3)) * 43758.5453);
      vec2 at = vec2(h.x * 1.6 - 0.8, (h.y * 1.5 - 0.7) * (1.0 - 0.6 * abs(h.x * 2.0 - 1.0)));
      k += 1.0 - smoothstep(0.05, 0.05 + 0.12 * h.y, length((p - at) * vec2(1.0, 0.6)));
    }
    k = min(k, 1.0);
  }
  finalColor = vec4(vec3(0.88, 0.93, 0.98) * (1.0 - 0.72 * dark), k * abs(a));
}"""


def _drops(falls):
    """The mesh of Falls for these places: position, corner, colour, normal."""
    if not len(falls):
        return None
    rng = np.random.default_rng(242)
    pipe = falls[:, 7] > 0
    many = np.where(pipe, GUSH, DROPS + np.minimum(falls[:, 6] * .8, 24.)).astype(int)
    i = np.arange(len(falls)).repeat(many)
    f, much = falls[i], pipe[i]
    phase, seed, share, spread = rng.random((4, len(i)))
    broad = np.where(much, .03, np.where(f[:, 6] > 4., .10, .30)) * (spread * 2 - 1)     # under the eaves; in a thick string where much comes together
    pos = f[:, [0, 2, 1]].copy()
    pos[:, 0] -= f[:, 5] * broad
    pos[:, 2] += f[:, 4] * broad
    way = np.column_stack([f[:, 4], f[:, 2] - f[:, 3], f[:, 5]])
    wants = np.where(much, share * .8, share / np.clip(f[:, 6] * 1.2, .25, 1.))           # little roof, few drops
    col = np.column_stack([phase, seed, much, np.clip(wants, 0., 1.)]) * 255
    corner = np.array([(-1, -1), (-1, 1), (1, -1), (-1, 1), (1, 1), (1, -1)], np.float32)
    return pos.repeat(6, 0), np.tile(corner, (len(i), 1)), col.repeat(6, 0).astype(np.uint8), way.repeat(6, 0)


class Falls:
    """Water that comes off the roofs around the view: a mesh for each chunk, every drop moved by the vertex shader."""

    def __init__(self):
        self.models = {}
        self.shader = s = rl.load_shader_from_memory(FALL_VS, FALL_FS)
        if not s.id or s.id == rl.rl_get_shader_id_default():
            raise RuntimeError("the shader of the roof water did not compile")
        self.loc = {k: rl.get_shader_location(s, k) for k in ("eye", "time", "run", "dark")}

    def draw(self, w, cam, t, dark, seen):
        """seen(x, z, pad, y) -> on screen."""
        if pools.shed < .01:
            return
        e, size = cam.position, w.chunk
        new, f = rl.ffi.new, rl.SHADER_UNIFORM_FLOAT
        near = []
        for key in list(_falls):
            x, z = (key[0] + .5) * size, (key[1] + .5) * size
            if max(abs(x - e.x), abs(z - e.z)) > size / 2 + 75.:
                if max(abs(x - e.x), abs(z - e.z)) > 4 * size and key in self.models:
                    import gl3d
                    gl3d.free_model(self.models.pop(key))
                continue
            if key not in self.models:
                self.models[key] = None
                if _falls[key][2] is not None:
                    import gl3d
                    self.models[key] = gl3d.make_model(*_falls[key][2])
                    self.models[key].materials[0].shader = self.shader
            if self.models[key] is not None and seen(x, z, size * .75, e.y):
                near.append(self.models[key])
        if not near:
            return
        for name, value, kind in (("eye", (e.x, e.y, e.z), rl.SHADER_UNIFORM_VEC3), ("run", (pools.shed,), f), ("dark", (dark,), f), ("time", (t % 3600.,), f)):
            rl.set_shader_value(self.shader, self.loc[name], new("float[3]", [*map(float, value)]), kind)
        _transparent(cam, near)
