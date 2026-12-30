"""The rivers as running water.  A shallow-water simulation on the graphics card follows the view in two squares, a fine one of
128 m and a coarse one of 512 m side by side in one texture: x = height of the surface, yz = velocity on the left and upper face
of the cell, w = foam.  Piers, moored ships and quay walls stand in it as solid cells, so bow waves, wakes and eddies come out of
the flow itself; Course says where the river wants to go and how fast.  Whatever moves in the water is passed to push().
gl3d.DETAIL_FS draws the surface with shaders/river.glsl, Flecks are the foam, bubbles, leaves and litter carried along.
riverlife.py puts the big things in."""
import ctypes
import math
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pyray as rl
from scipy.ndimage import distance_transform_edt, gaussian_filter, map_coordinates
from scipy.spatial import cKDTree

import renderer_v2

N, CELLS = 512, (.25, 1.)                                   # cells a side; metres a cell of the fine and the coarse square
SNAP = 16.                                                  # the squares follow the view in steps of this many metres
STATE, WAVES, BED = 13, 14, 15                              # texture units, far from raylib's own
WIDEST, SPEED = 90., 1.55                                   # metres to a bank at most; m/s in the middle of the Vardar
PUSHERS, PROBES = 24, 64
STEP = 1 / 45
FLECKS = 96, 64                                             # carried bits, as a texture of their places


class Course:
    """Where the rivers run: points every 3 m along them with the way downstream and the room to both banks."""

    def __init__(self, world):
        self.w = world
        self.flow_grids = {}
        lines = []
        for line in getattr(world, "wlines", ()):
            if line["w"] < 6:
                continue
            p = np.asarray(line["pts"], float)
            d = np.r_[0., np.cumsum(np.hypot(*np.diff(p, axis=0).T))]
            at = np.arange(0., d[-1], 3.)
            if len(at) < 12:
                continue
            q = np.column_stack([np.interp(at, d, p[:, 0]), np.interp(at, d, p[:, 1])])
            q = np.column_stack([gaussian_filter(q[:, k], 5., mode="nearest") for k in (0, 1)])
            way = np.gradient(q, axis=0)
            way /= np.maximum(np.linalg.norm(way, axis=1), 1e-6)[:, None]
            here = (abs(q[:, 0]) < world.hx + 60) & (abs(q[:, 1]) < world.hy + 60)
            if here.sum() > 5:
                lines.append(np.column_stack([q, way, np.full(len(q), line["w"]), np.full(len(q), len(lines))])[here])
        self.p = np.concatenate(lines) if lines else np.zeros((0, 6))
        self.tree = cKDTree(self.p[:, :2]) if len(self.p) else None
        self.water = (np.frombuffer(bytes(world.hgt), np.uint8).reshape(world.ncy, world.ncx) & 4 > 0) if world.hgt is not None \
            else np.frombuffer(bytes(world.surf), np.uint8).reshape(world.ncy, world.ncx) == 1
        if self.tree is not None:
            self._banks()
        self._posts()

    def wet(self, x, z):
        """Is this water? For arrays: the 1 m posts of the quays where there are some, else the map's 2 m cells."""
        w = self.w
        shape = np.shape(x)
        x, z = np.atleast_1d(np.asarray(x, float)), np.atleast_1d(np.asarray(z, float))
        i, j = ((z + w.hy) / w.cell).astype(int), ((x + w.hx) / w.cell).astype(int)
        out = self.water[np.clip(i, 0, w.ncy - 1), np.clip(j, 0, w.ncx - 1)].copy()
        if w.qidx is not None:
            u, v = (x + w.hx) / w.qstep + .5, (z + w.hy) / w.qstep + .5
            a, b = np.floor(u).astype(int), np.floor(v).astype(int)
            tx, tz = a // w.qtile, b // w.qtile
            ok = (tx >= 0) & (tz >= 0) & (tx < w.qntx) & (tz < w.qnty)
            k = np.where(ok, w.qidx_a[np.clip(tz, 0, w.qnty - 1), np.clip(tx, 0, w.qntx - 1)], -1)
            on = k >= 0
            out[on] = w.qcls[k[on], (b % w.qtile)[on], (a % w.qtile)[on]] == 1
        return (out & (abs(x) < w.hx) & (abs(z) < w.hy)).reshape(shape)

    def _banks(self):
        far = np.arange(0., WIDEST, 1.)
        x, z, dx, dz = self.p[:, :4].T
        room = []
        for side in (-1, 1):                                  # left (negative) and right of the way downstream
            on = self.wet(x[:, None] - dz[:, None] * side * far, z[:, None] + dx[:, None] * side * far)
            dry = ~on
            first = np.where(dry.any(1), dry.argmax(1), len(far) - 1).astype(float)
            room.append(first)
        self.left, self.right = (np.minimum(gaussian_filter(r, 3.), r) for r in room)

    def _posts(self):
        """Everything solid that stands in the water: x, z, radius."""
        w = self.w
        a = np.array([(p[0], p[1], abs(p[2]), p[3], p[4]) for p in getattr(w, "posts", ()) if len(p) > 4], float).reshape(-1, 5)
        if len(a):
            a = a[self.wet(a[:, 0], a[:, 1])]
        if len(a):
            level = w.th_v(a[:, 0], a[:, 1])
            a = a[(a[:, 3] < level + .3) & (a[:, 4] > level + .1) & (a[:, 2] > .12)]
        self.posts = a[:, :3]
        self.post_tree = cKDTree(a[:, :2]) if len(a) else None

    def near(self, x, z):
        """-> (index of the nearest point of the course, metres to it), None without a river."""
        if self.tree is None:
            return None
        d, i = self.tree.query((x, z))
        return int(i), float(d)

    def _samples(self, x, z):
        heights = self.w.th_v(x.ravel(), z.ravel()).reshape(x.shape)
        return *self.flow(x, z), heights

    def grid_flow(self, x, z, step):
        # The bed follows the camera in 16 m steps on a fixed world grid.
        # Only the new strips need river course queries. Wake state lives on the GPU.
        shape = x.shape
        key = shape, step
        x0,z0 = x[0,0],z[0,0]
        old = self.flow_grids.get(key)
        if old is not None:
            ox,oz,previous = old
            dx,dz = (x0-ox)/step,(z0-oz)/step
            if (dx.is_integer() and dz.is_integer()
                    and abs(dx)<shape[1] and abs(dz)<shape[0]):
                dx,dz = int(dx),int(dz)
                if dx == dz == 0:
                    return previous
                src = np.s_[max(dz,0):shape[0]+min(dz,0), max(dx,0):shape[1]+min(dx,0)]
                dst = np.s_[max(-dz,0):shape[0]-max(dz,0), max(-dx,0):shape[1]-max(dx,0)]
                missing = np.ones(shape,bool)
                missing[dst] = False
                flow = tuple(np.empty_like(v) for v in previous)
                for out,prior,strip in zip(flow,previous,self._samples(x[missing],z[missing])):
                    out[dst] = prior[src]
                    out[missing] = strip
                self.flow_grids[key] = x0,z0,flow
                return flow
        flow = self._samples(x,z)
        self.flow_grids[key] = x0,z0,flow
        return flow

    def flow(self, x, z):
        """The river's own way and speed at arrays of places, before anything stands in it: vx, vz."""
        if self.tree is None:
            return np.zeros_like(x), np.zeros_like(x)
        d, i = self.tree.query(np.column_stack([x.ravel(), z.ravel()]), k=2, distance_upper_bound=WIDEST)
        i = np.minimum(i, len(self.p) - 1)
        g = 1. / (d + .5)
        g[~np.isfinite(d)] = 0.
        g /= np.maximum(g.sum(1), 1e-9)[:, None]
        fast = SPEED * np.minimum(1., .35 + self.p[i, 4] / 34.)
        return tuple(((self.p[i, k] * fast * g).sum(1)).reshape(x.shape) for k in (2, 3))


def _bank_distance(wet):
    """Distances outside the wet bounding box are zero. Keep the adjacent dry cells as seeds."""
    rows = np.flatnonzero(wet.any(axis=1))
    result = np.zeros(wet.shape, np.float32)
    if len(rows):
        cols = np.flatnonzero(wet.any(axis=0))
        patch = (slice(max(0, rows[0]-1), rows[-1]+2), slice(max(0, cols[0]-1), cols[-1]+2))
        result[patch] = distance_transform_edt(wet[patch])
    return result


def bed(course, corner, cell):
    """What the water of a square runs over, on a thread: r = 1 water, 0 solid; gb = the flow the river wants; a = height of the
    surface.  -> (texture as half floats, its zero height, depth), None where there is no water."""
    a = corner[0] + (np.arange(N) + .5) * cell, corner[1] + (np.arange(N) + .5) * cell
    coarse = max(cell, 1.)
    pad = 4
    m = int(N * cell / coarse) + 2 * pad
    cx, cz = np.meshgrid(corner[0] + (np.arange(m) + .5 - pad) * coarse, corner[1] + (np.arange(m) + .5 - pad) * coarse)
    raw = course.wet(cx, cz)
    if not raw.any():
        return None
    # The coarse square samples exactly the padded cell centres. Only the fine
    # square needs interpolation. Broadcast the two axes for the pier tests.
    x, z = a[0][None, :], a[1][:, None]
    if cell == coarse:
        def sample(grid):
            return grid[pad:pad+N, pad:pad+N]
    else:
        at = np.array(np.broadcast_arrays((z - corner[1]) / coarse + pad - .5, (x - corner[0]) / coarse + pad - .5))
        def sample(grid):
            return map_coordinates(grid, at, order=1)
    fluid = sample(gaussian_filter(raw.astype(np.float32), .8)) > .5
    bank = _bank_distance(fluid) * cell
    vx, vz, heights = course.grid_flow(cx, cz, coarse)
    shore = sample(_bank_distance(raw) * coarse)
    slow = 1. - np.exp(-shore / 4.5)
    vx, vz = (sample(v.astype(np.float32)) * slow for v in (vx, vz))
    level = sample(heights)
    zero = float(np.median(level[fluid])) if fluid.any() else 0.
    if course.post_tree is not None:
        half = N * cell / 2
        for i in course.post_tree.query_ball_point((corner[0] + half, corner[1] + half), half * 1.5):
            px, pz, r = course.posts[i]
            r = max(r, .55 * cell)
            i0, i1 = (int(math.floor((v - corner[1]) / cell)) for v in (pz - r, pz + r))
            j0, j1 = (int(math.floor((v - corner[0]) / cell)) for v in (px - r, px + r))
            i0, i1, j0, j1 = max(i0, 0), min(i1 + 1, N), max(j0, 0), min(j1 + 1, N)
            if i0 < i1 and j0 < j1:
                fluid[i0:i1, j0:j1] &= (x[:, j0:j1] - px) ** 2 + (z[i0:i1, :] - pz) ** 2 > r * r
    out = np.empty((N, N, 4), np.float16)
    out[..., 0] = np.where(fluid, np.clip(.25 + bank / 20., .25, 1.), 0.)     # above .25: metres to the bank / 20
    out[..., 1], out[..., 2] = vx, vz
    out[..., 3] = np.clip(level - zero, -30., 30.)
    return out, zero


def waves(n=512):
    """Tileable ripples for the shader: rg = slope, b = height, a = the lace that foam breaks up into."""
    rng = np.random.default_rng(1963)
    f = np.fft.fftfreq(n) * n
    fx, fy = np.meshgrid(f, f)
    k = np.hypot(fx, fy) + 1e-6
    turn = np.abs(fx / k)
    spec = np.fft.fft2(rng.standard_normal((n, n))) * np.exp(-(3. / k) ** 2 - (k / 90.) ** 2) / k ** 1.75 * (.35 + .65 * turn)
    h = np.real(np.fft.ifft2(spec))
    h /= h.std()
    gx, gy = (np.real(np.fft.ifft2(np.fft.fft2(h) * 1j * v)) for v in (fx, fy))
    s = math.hypot(gx.std(), gy.std())
    pts = rng.random((420, 2)) * n                            # foam: the rims of uneven bubbles, large ones and small ones
    lace = np.zeros((n, n))
    yy, xx = np.mgrid[0:n, 0:n]
    bend = gaussian_filter(rng.standard_normal((n, n)), 9, mode="wrap")
    bend *= 7. / bend.std()
    for part, weight in ((pts[:110], .62), (pts, .55)):
        tree = cKDTree(part, boxsize=n)
        d, _ = tree.query(np.column_stack([((xx + bend) % n).ravel(), ((yy + bend.T) % n).ravel()]), k=2)
        rim = 1. - (d[:, 1] - d[:, 0]) / d[:, 1].mean()
        lace += weight * np.clip(rim, 0, 1).reshape(n, n) ** 3.
    return (np.clip(np.stack([.5 + gx / s * .16, .5 + gy / s * .16, .5 + h * .14, lace], -1), 0., 1.) * 255).astype(np.uint8)


def _texture(data, form, linear=True, wrap=rl.TEXTURE_WRAP_CLAMP, mips=False):
    h, w = data.shape[:2]
    data = np.ascontiguousarray(data)
    t = rl.Texture(rl.rl_load_texture(rl.ffi.cast("void *", rl.ffi.from_buffer(data)), w, h, form, 1), w, h, 1, form)
    if mips:
        p = rl.ffi.new("Texture *", t)
        rl.gen_texture_mipmaps(p)
        t = p[0]
    rl.set_texture_filter(t, (rl.TEXTURE_FILTER_TRILINEAR if mips else rl.TEXTURE_FILTER_BILINEAR) if linear else rl.TEXTURE_FILTER_POINT)
    rl.set_texture_wrap(t, wrap)
    return t


def _target(w, h, form):
    fbo = rl.rl_load_framebuffer()
    t = _texture(np.zeros((h, w, 4), np.float32 if form == rl.PIXELFORMAT_UNCOMPRESSED_R32G32B32A32 else np.float16), form)
    rl.rl_enable_framebuffer(fbo)
    rl.rl_framebuffer_attach(fbo, t.id, rl.RL_ATTACHMENT_COLOR_CHANNEL0, rl.RL_ATTACHMENT_TEXTURE2D, 0)
    ok = rl.rl_framebuffer_complete(fbo)
    rl.rl_disable_framebuffer()
    if not ok:
        raise RuntimeError("no floating-point render target for the river")
    return rl.RenderTexture(fbo, t, rl.Texture(0, w, h, 1, 19))


def _shader(vs, name, head=""):
    fs = f"#version 330\n#define N {N}\n#define PUSHERS {PUSHERS}\n#define PROBES {PROBES}\n{head}" + renderer_v2.shader("river_sim.glsl")
    s = rl.load_shader_from_memory(vs, fs)
    if not s.id or s.id == rl.rl_get_shader_id_default():
        raise RuntimeError(f"the river shader {name} did not compile")
    return s


class _Program:
    def __init__(self, define):
        self.s = _shader(rl.ffi.NULL, define, f"#define {define}\n")
        self.loc = {}
        for name, unit in (("S", STATE), ("B", BED), ("W", WAVES)):
            self.set(name, rl.ffi.new("int *", unit), rl.SHADER_UNIFORM_INT)

    def set(self, name, value, kind=None, count=0):
        loc = self.loc.get(name)
        if loc is None:
            loc = self.loc[name] = rl.get_shader_location(self.s, name)
        if loc < 0:
            return
        if kind is None:
            value = value if isinstance(value, tuple) else (value,)
            kind = (rl.SHADER_UNIFORM_FLOAT, rl.SHADER_UNIFORM_VEC2, rl.SHADER_UNIFORM_VEC3, rl.SHADER_UNIFORM_VEC4)[len(value) - 1]
            value = rl.ffi.new("float[]", value)
        if count:
            rl.set_shader_value_v(self.s, loc, rl.ffi.cast("void *", rl.ffi.from_buffer(value)), kind, count)
        else:
            rl.set_shader_value(self.s, loc, value, kind)

    def run(self, target):
        w, h = target.texture.width, target.texture.height
        rl.begin_texture_mode(target)
        rl.rl_disable_color_blend()
        rl.begin_shader_mode(self.s)
        rl.draw_rectangle(0, 0, w, h, rl.WHITE)
        rl.end_shader_mode()
        rl.rl_enable_color_blend()
        rl.end_texture_mode()


def _bind(unit, texture):
    rl.rl_active_texture_slot(unit)
    rl.rl_enable_texture(texture.id)
    rl.rl_active_texture_slot(0)


class Probe:
    """Reads the few pixels that say how the water moves under the floating things, some frames later, without a wait."""

    def __init__(self, target):
        self.target, self.fence, self.tag, self.native = target, None, None, True
        try:
            from renderer_v2.native import I, P, U, buffer, gl
            self.gl, self.types = gl, (I, U, P)
            self.pbo = buffer(0x88EB, PROBES * 16, usage=0x88E1)
        except Exception:  # noqa: BLE001 - no asynchronous entry points here: a short wait instead
            self.native = False

    def request(self, tag):
        self.tag = tag
        if not self.native:
            return
        I, U, P = self.types
        gl = self.gl
        gl("glBindFramebuffer", None, U, U)(0x8CA8, self.target.id)
        gl("glBindBuffer", None, U, U)(0x88EB, self.pbo)
        gl("glReadPixels", None, I, I, I, I, U, U, P)(0, 0, PROBES, 1, 0x1908, 0x1406, None)
        gl("glBindBuffer", None, U, U)(0x88EB, 0)
        gl("glBindFramebuffer", None, U, U)(0x8CA8, 0)
        self.fence = gl("glFenceSync", P, U, U)(0x9117, 0)

    def result(self):
        """-> (tag, rows of vx, vz, height, 1 in water), or None."""
        if self.tag is None:
            return None
        out = np.empty((PROBES, 4), np.float32)
        if self.native:
            _, U, P = self.types
            state = self.gl("glClientWaitSync", U, P, U, ctypes.c_uint64)(self.fence, 1, 0)
            if state == 0x911B:
                return None
            self.gl("glDeleteSync", None, P)(self.fence)
            self.gl("glBindBuffer", None, U, U)(0x88EB, self.pbo)
            self.gl("glGetBufferSubData", None, U, ctypes.c_ssize_t, ctypes.c_ssize_t, P)(0x88EB, 0, out.nbytes, out.ctypes.data)
            self.gl("glBindBuffer", None, U, U)(0x88EB, 0)
        else:
            t = self.target.texture
            data = rl.rl_read_texture_pixels(t.id, PROBES, 1, t.format)
            rl.ffi.memmove(rl.ffi.from_buffer(out), data, out.nbytes)
            rl.mem_free(data)
        tag, self.tag = self.tag, None
        return tag, out


class River:
    def __init__(self, world):
        self.w = world
        self.thread = ThreadPoolExecutor(1, thread_name_prefix="river")
        self.start = self.thread.submit(Course, world)
        self.course = None
        self.jobs = [None, None]
        self.box = [None, None]                                # corner of each square, None = nothing there yet
        self.zero = [0., 0.]
        self.live = [False, False]
        self.due = 0.
        self.pushers = []
        self.ready = False
        self.time = 0.
        self.probed = None

    # ------------------------------------------------------------ graphics
    def _build(self):
        half = rl.PIXELFORMAT_UNCOMPRESSED_R16G16B16A16
        self.state = [_target(2 * N, N, half), _target(2 * N, N, half)]
        self.bed = _texture(np.zeros((N, 2 * N, 4), np.float16), half)
        import startcache
        self.waves = _texture(startcache.cached_art("river_waves", (waves,), waves), rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8, wrap=rl.TEXTURE_WRAP_REPEAT, mips=True)
        self.momentum, self.surface = _Program("MOMENTUM"), _Program("SURFACE")
        self.reader = _Program("PROBE")
        full = rl.PIXELFORMAT_UNCOMPRESSED_R32G32B32A32
        self.probe = Probe(_target(PROBES, 1, full))
        self.flecks = Flecks(full)
        self.now = 0
        self.ready = True

    def _follow(self, x, z, ahead):
        """Move the squares along when their ground is worked out."""
        fresh = [None, None]
        for k, cell in enumerate(CELLS):
            reach = (34., 110.)[k]
            at = tuple(round((v + d * reach - N * cell / 2) / SNAP) * SNAP for v, d in zip((x, z), ahead))
            job = self.jobs[k]
            if job is not None and job[1].done():
                self.jobs[k] = None
                fresh[k] = job[0], job[1].result()
                self.box[k], self.live[k] = job[0], fresh[k][1] is not None
            if self.jobs[k] is None and at != self.box[k]:
                self.jobs[k] = at, self.thread.submit(bed, self.course, at, cell)
        return fresh

    def push(self, x, z, radius, vx, vz, force=1., lift=0.):
        """Something moves through the water this frame: it drags the water along (force 0..1) and lifts or dents it (lift, m/s)."""
        self.pushers.append((x, z, radius, force, vx, vz, lift, 0.))

    def update(self, cam, dt, t, probes=()):
        """Main thread, once a frame, outside every render target.  probes: places (x, z) whose water the caller wants to know."""
        if self.course is None:
            if not self.start.done():
                return
            self.course = self.start.result()
        if self.course.tree is None and not self.course.water.any():
            return
        if not self.ready:
            self._build()
        e = cam.position
        ahead = cam.target.x - e.x, cam.target.z - e.z
        long = math.hypot(*ahead) or 1.
        ahead = ahead[0] / max(long, 8.), ahead[1] / max(long, 8.)
        was = list(self.box)
        for k, got in enumerate(self._follow(e.x, e.z, ahead)):
            if got is not None and got[1] is not None:
                data, self.zero[k] = got[1]
                rl.update_texture_rec(self.bed, rl.Rectangle(k * N, 0, N, N), rl.ffi.cast("void *", rl.ffi.from_buffer(data)))
        try:
            got = self.probe.result()
        except Exception as e:  # noqa: BLE001 - a driver without these calls: read with a short wait from now on
            print("[river] no asynchronous read:", e)
            self.probe.native, self.probe.tag, got = False, None, None
        if got is not None:
            self.probed = got
        if any(self.live):
            self.due = min(self.due + dt, .07)
            steps = int(self.due / STEP + .5) if self.due > .5 * STEP else 0
            near = self.course.near(e.x, e.z)
            if near is None or near[1] > 170.:                   # too far off to see it flow: it stands still
                steps, self.due = 0, 0.
            self.time = t % 3600.
            rl.rl_draw_render_batch_active()
            _bind(BED, self.bed)
            _bind(WAVES, self.waves)
            each = self.due / steps if steps else 0.
            rows = np.zeros((PUSHERS, 4), np.float32), np.zeros((PUSHERS, 4), np.float32)
            nearest = sorted(self.pushers, key=lambda p: math.hypot(p[0] - e.x, p[1] - e.z))[:PUSHERS]
            for i, p in enumerate(nearest):
                rows[0][i], rows[1][i] = p[:4], p[4:]
            for _ in range(steps):
                self._step(each, was, rows, len(nearest))
                was = list(self.box)
            if steps:
                self.due = 0.
                self.pushers = []
                self.flecks.step(self, each * steps, e)
                if probes and self.probe.tag is None:
                    self._ask(probes)
            elif was != self.box:                                 # moved without a step: still has to be carried over
                self._step(1e-4, was, rows, 0)
        else:
            self.pushers = []
        self._show()

    def draw(self, cam, dark):
        if self.ready:
            self.flecks.draw(self, cam, dark)

    def _boxes(self, program, boxes, name):
        a = np.array([(*(b or (1e6, 1e6)), c, float(on)) for b, c, on in zip(boxes, CELLS, self.live)], np.float32)
        program.set(name, a, rl.SHADER_UNIFORM_VEC4, 2)

    def _step(self, dt, was, rows, many):
        for p in (self.momentum, self.surface):
            self._boxes(p, self.box, "box")
            self._boxes(p, was if p is self.momentum else self.box, "old")
            p.set("dt", float(dt))
            p.set("time", float(self.time))
            p.set("many", rl.ffi.new("int *", many), rl.SHADER_UNIFORM_INT)
            if many:
                p.set("pushAt", rows[0], rl.SHADER_UNIFORM_VEC4, PUSHERS)
                p.set("pushBy", rows[1], rl.SHADER_UNIFORM_VEC4, PUSHERS)
            _bind(STATE, self.state[self.now].texture)
            self.now ^= 1
            p.run(self.state[self.now])
        _bind(STATE, self.state[self.now].texture)

    def _ask(self, probes):
        at = np.zeros((PROBES, 4), np.float32)
        for i, p in enumerate(probes[:PROBES]):
            at[i, :2] = p[:2]
        self._boxes(self.reader, self.box, "box")
        self.reader.set("pushAt", at, rl.SHADER_UNIFORM_VEC4, PROBES)
        self.reader.run(self.probe.target)
        try:
            self.probe.request([p[2] for p in probes[:PROBES]])
        except Exception as e:  # noqa: BLE001
            print("[river] no asynchronous read:", e)
            self.probe.native = False

    def _show(self):
        """The textures and squares for the ground shader (gl3d.DETAIL_FS)."""
        import gl3d
        d = gl3d.ground_detail()
        if d is None:
            return
        if not hasattr(self, "ground"):
            self.ground = {n: rl.get_shader_location(d[0], n) for n in ("riverBox", "riverState", "riverWave", "riverBed")}
            for name, unit in (("riverState", STATE), ("riverWave", WAVES), ("riverBed", BED)):
                rl.set_shader_value(d[0], self.ground[name], rl.ffi.new("int *", unit), rl.SHADER_UNIFORM_INT)
        a = np.array([(*(b or (1e6, 1e6)), c, float(on)) for b, c, on in zip(self.box, CELLS, self.live)], np.float32)
        rl.set_shader_value_v(d[0], self.ground["riverBox"], rl.ffi.cast("void *", rl.ffi.from_buffer(a)), rl.SHADER_UNIFORM_VEC4, 2)
        _bind(STATE, self.state[self.now].texture)
        _bind(BED, self.bed)
        _bind(WAVES, self.waves)


FLECK_VS = """#version 330
in vec3 vertexPosition; in vec2 vertexTexCoord;             // which one, a random number; the corner
uniform mat4 mvp; uniform vec3 eye; uniform float zero;
uniform sampler2D P, S, B; uniform vec4 box[2];
out vec2 p; out float a; out float kind; out float r;
void main(){
  p = vertexTexCoord; r = vertexPosition.z; a = 0.0; kind = 0.0;
  gl_Position = vec4(2.0, 2.0, 2.0, 1.0);
  vec4 q = texelFetch(P, ivec2(vertexPosition.xy + 0.5), 0);
  if (q.z <= 0.0) return;
  float size = float(textureSize(S, 0).y);
  vec2 c = (q.xy - box[0].xy) / box[0].z;
  if (box[0].w < 0.5 || min(c.x, c.y) < 2.0 || max(c.x, c.y) > size - 2.0) return;
  vec2 uv = c / vec2(2.0 * size, size);
  vec4 s = texture(S, uv);
  vec3 at = vec3(q.x, texture(B, uv).a + zero + s.x * 0.8 + 0.012, q.y);
  float far = distance(eye, at);
  if (far > 50.0) return;
  kind = floor(q.w);
  float turn = r * 40.0 + (1.0 - q.z) * (r - 0.5) * 9.0;
  vec2 ax = vec2(cos(turn), sin(turn));
  vec3 u = vec3(ax.x, 0.0, ax.y), v = vec3(-ax.y, 0.0, ax.x);
  float w;
  if (kind < 1.0) { w = 0.02 + 0.075 * r * r; }                                       // a fleck of foam
  else if (kind < 2.0) { w = 0.010 + 0.014 * r; }                                      // a bubble
  else if (kind < 3.0) { w = 0.030 + 0.035 * r; v *= 0.55; }                           // a leaf
  else if (kind < 4.0) { w = 0.035 + 0.05 * r; v *= 0.35 + 0.5 * fract(r * 7.0); }     // a scrap of plastic or paper
  else {                                                                               // spray off a pier: thrown up, falls back
    float life = 0.55, t = (1.0 - q.z) * life, up = 1.0 + 1.7 * r;
    at.y += max(up * t - 4.905 * t * t, 0.0);
    vec3 to = normalize(eye - at);
    u = normalize(cross(vec3(0.0, 1.0, 0.0), to)); v = cross(to, u);
    w = 0.008 + 0.018 * fract(r * 13.0);
  }
  a = (1.0 - smoothstep(18.0, 50.0, far)) * smoothstep(0.0, 0.12, q.z) * (1.0 - smoothstep(0.94, 1.0, q.z) * step(kind, 3.5));
  gl_Position = mvp * vec4(at + (u * p.x + v * p.y) * w * max(1.0, far / 34.0), 1.0);
}"""
FLECK_FS = """#version 330
in vec2 p; in float a; in float kind; in float r;
uniform float dark;
out vec4 finalColor;
float h(float n){ return fract(sin(n) * 43758.5453); }
void main(){
  float d = length(p), k = 1.0 - smoothstep(0.7, 1.0, d);
  vec3 c = vec3(0.86, 0.87, 0.80);
  if (kind < 1.0) { float an = atan(p.y, p.x); k = (1.0 - smoothstep(0.45, 0.62, d + 0.16 * sin(an * 3.0 + r * 30.0) + 0.09 * sin(an * 7.0 + r * 71.0))) * 0.62; }
  else if (kind < 2.0) { k *= 0.25 + 0.75 * smoothstep(0.45, 0.8, d); c = vec3(0.9, 0.95, 0.95); }
  else if (kind < 3.0) {                                     // plane, willow and poplar leaves on their way to the Aegean
    k = 1.0 - smoothstep(0.80, 0.9, abs(p.y) / max(1.0 - p.x * p.x, 0.02) + 0.0);
    c = mix(mix(vec3(0.42, 0.30, 0.10), vec3(0.62, 0.48, 0.14), h(r * 9.1)), vec3(0.24, 0.30, 0.09), step(0.65, h(r * 5.7)));
    c *= 0.8 + 0.4 * smoothstep(0.02, 0.10, abs(p.y));
  } else if (kind < 4.0) {
    k = step(max(abs(p.x), abs(p.y)), 0.9) * 0.9;
    float q = h(r * 17.3);
    c = q < 0.45 ? vec3(0.80, 0.82, 0.80) : q < 0.6 ? vec3(0.24, 0.38, 0.62) : q < 0.75 ? vec3(0.62, 0.16, 0.12) : q < 0.9 ? vec3(0.50, 0.44, 0.33) : vec3(0.18, 0.44, 0.26);
    c *= 0.75 + 0.35 * p.x * sin(p.y * 4.0 + r * 9.0);
  } else { k *= 0.7; c = vec3(0.92, 0.96, 0.98); }
  finalColor = vec4(c * (1.0 - 0.80 * dark), k * a);
}"""


class Flecks:
    """Thousands of small bits in the water around the view.  Their places are a texture that is moved on by the flow."""

    def __init__(self, form):
        import gl3d
        w, h = FLECKS
        self.places = [_target(w, h, form), _target(w, h, form)]
        for t in self.places:
            rl.set_texture_filter(t.texture, rl.TEXTURE_FILTER_POINT)
        self.now = 0
        self.mover = _Program("CARRY")
        self.mover.set("P", rl.ffi.new("int *", 12), rl.SHADER_UNIFORM_INT)
        self.shader = s = rl.load_shader_from_memory(FLECK_VS, FLECK_FS)
        if not s.id or s.id == rl.rl_get_shader_id_default():
            raise RuntimeError("the shader of the river's flecks did not compile")
        self.loc = {k: rl.get_shader_location(s, k) for k in ("P", "S", "B", "box", "eye", "zero", "dark")}
        for name, unit in (("P", 12), ("S", STATE), ("B", BED)):
            rl.set_shader_value(s, self.loc[name], rl.ffi.new("int *", unit), rl.SHADER_UNIFORM_INT)
        y, x = np.mgrid[0:h, 0:w]
        who = np.column_stack([x.ravel(), y.ravel(), np.random.default_rng(242).random(w * h)]).astype(np.float32)
        corner = np.array([(-1, -1), (-1, 1), (1, -1), (-1, 1), (1, 1), (1, -1)], np.float32)
        self.model = gl3d.make_model(who.repeat(6, 0), np.tile(corner, (len(who), 1)), np.full((len(who) * 6, 4), 255, np.uint8))
        self.model.materials[0].shader = s

    def step(self, river, dt, eye):
        p = self.mover
        river._boxes(p, river.box, "box")
        p.set("dt", float(dt))
        p.set("time", float(river.time))
        p.set("eye", (float(eye.x), float(eye.y), float(eye.z)))
        _bind(12, self.places[self.now].texture)
        self.now ^= 1
        p.run(self.places[self.now])

    def draw(self, river, cam, dark):
        if not river.live[0] or river.box[0] is None:
            return
        e, s = cam.position, self.shader
        if e.y - river.zero[0] > 60.:
            return
        import runoff
        f = rl.SHADER_UNIFORM_FLOAT
        a = np.array([(*(b or (1e6, 1e6)), c, float(on)) for b, c, on in zip(river.box, CELLS, river.live)], np.float32)
        rl.set_shader_value_v(s, self.loc["box"], rl.ffi.cast("void *", rl.ffi.from_buffer(a)), rl.SHADER_UNIFORM_VEC4, 2)
        rl.set_shader_value(s, self.loc["eye"], rl.ffi.new("float[3]", [e.x, e.y, e.z]), rl.SHADER_UNIFORM_VEC3)
        rl.set_shader_value(s, self.loc["zero"], rl.ffi.new("float *", river.zero[0]), f)
        rl.set_shader_value(s, self.loc["dark"], rl.ffi.new("float *", float(dark)), f)
        _bind(12, self.places[self.now].texture)
        runoff._transparent(cam, [self.model])
