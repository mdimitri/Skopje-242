"""3D drawing: ground chunk quads, streamed building/tree meshes, cars with dents, pedestrians, pickups, shadows."""
import math
import threading
import sys
import time
import os
from collections import OrderedDict
from functools import lru_cache

import numpy as np
import pyray as rl
import raylib as RL            # the raw cffi functions: no per-call argument conversion (hot loops only)

import actors
import bake
import birdart
import carmesh
import carsketch
import actions
import characterart
import streetreactions
import civicmoves
import rescueart
import umbfx
import herolive
import pedsmooth
import heromesh
import fx
import gl3d
import renderer_v2
from frame_native import bind_graphics, install
import grass
import farview
import litterbins
import flagcloth
import fountains
import runoff
import foothills
import modelpool
import weaponart
import fieldart
import fieldgear
import projectiles
import startcache
import surfacepack
import vehicles
import slang

FOV = 38.0
TILT = 0.20
TAN = math.tan(math.radians(FOV / 2))
WHITE = rl.Color(255, 255, 255, 255)                          # rl.WHITE is a plain tuple: no .r / .a
V3 = rl.Vector3
UP = V3(0, 1, 0)
ONE = V3(1, 1, 1)
LOD_PPM = 2.4
ZERO = V3(0, 0, 0)


@lru_cache(maxsize=512)
def gait_cycle(arch, run, slow=False):
    """Ground covered by one stride cycle (two steps) of a person model, matched to how far its legs reach:
    stroll (~1.45 m), walk (~1.95 m NPC / ~2.15 m player), run (~2.85 m NPC / ~3.3 m player)."""
    if arch >= 100:
        return characterart.stride(characterart.hero_arch(arch)) * (3.3 if run else 1.45 if slow else 2.15)
    size = characterart.stride(arch) if arch in characterart.DESIGNS else gl3d.ped_scale(arch)
    return size * (2.85 if run else 1.45 if slow else 1.95)


def character_tier(height_px, maximum, quality=1.0):
    """Lower the detailed mesh bands as the frame-time scaler falls."""
    px = height_px * quality
    return min(maximum, 3 if px >= 44.0 else 2 if px >= 23.0 else 1)



def _hull(pts):
    """Convex hull (monotone chain), counter-clockwise."""
    pts = sorted(set(pts))
    if len(pts) < 3:
        return pts

    def half(seq):
        out = []
        for p in seq:
            x, z = p
            while len(out) >= 2:
                ax, az = out[-2]
                bx, bz = out[-1]
                if not (bx - ax) * (z - az) - (bz - az) * (x - ax) <= 0:
                    break
                out.pop()
            out.append(p)
        return out[:-1]
    return half(pts) + half(reversed(pts))


def _keep(M):
    """An owned copy of a Model's transform (reading model.transform gives a view of the model's memory, so 'old = m.transform'
    would change along with it and the restore would keep the new matrix). Restore with m.transform = old[0]."""
    return RL.ffi.new("Matrix *", M)


def _tumble_mat(f):
    """Pose of a litter bin that was knocked over (Chaos.bins), turning about its middle in the direction it was hit."""
    M = rl.matrix_multiply(rl.matrix_translate(0, -litterbins.HEIGHT / 2, 0), rl.matrix_rotate_z(-math.radians(f[6])))
    return rl.matrix_multiply(rl.matrix_multiply(M, rl.matrix_rotate_y(-f[13])), rl.matrix_translate(f[0], f[2], f[1]))


AUDIT3D = bool(os.environ.get("SK242_AUDIT3D"))
_GL = None
_FLAT = False

FLAT_VS = """#version 330
in vec3 vertexPosition;
uniform mat4 mvp;
void main(){ gl_Position = mvp * vec4(vertexPosition, 1.0); }
"""
FLAT_FS = """#version 330
uniform vec4 colDiffuse;
out vec4 finalColor;
void main(){
  gl_FragDepth = floor(gl_FragCoord.z * 65535.0) / 65535.0;     // every layer of a flattened shadow gets the very same depth value, rounded towards the camera (never behind the road it lies on)
  finalColor = colDiffuse;
}
"""


WIND_SWAY = 0.30                        # metres the very top of a tree sways in a strong gust (leaves shimmer in proportion); 0 = still
DETAIL_MATS = (17, 18, 19)                 # tools/build_world.py "glaz", MAT_KIT2, MAT_KIT3: pieces on walls and roofs


def _gl():
    """glDepthFunc, which raylib does not wrap, looked up once; {} when unavailable."""
    global _GL
    if _GL is None:
        _GL = {}
        try:
            f = RL.ffi
            p = RL.rlGetProcAddress(b"glDepthFunc")
            if p != f.NULL:
                _GL = {"depthfunc": f.cast("void(*)(unsigned)", p)}
            q, en, di = (RL.rlGetProcAddress(n_) for n_ in (b"glPolygonOffset", b"glEnable", b"glDisable"))
            if f.NULL not in (q, en, di):
                _GL.update(polyoffset=f.cast("void(*)(float, float)", q), enable=f.cast("void(*)(unsigned)", en),
                           disable=f.cast("void(*)(unsigned)", di))
        except Exception:
            _GL = {}
    return _GL


INST_VS = """#version 330
in vec3 vertexPosition; in vec2 vertexTexCoord; in vec4 vertexColor; in mat4 instanceTransform;
uniform mat4 mvp;
out vec2 fragTexCoord; out vec4 fragColor;
void main(){ fragTexCoord = vertexTexCoord; fragColor = vertexColor;
             gl_Position = mvp * instanceTransform * vec4(vertexPosition, 1.0); }
"""
INST_FS = """#version 330
in vec2 fragTexCoord; in vec4 fragColor;
uniform sampler2D texture0; uniform vec4 colDiffuse;
out vec4 finalColor;
void main(){ finalColor = texture(texture0, fragTexCoord) * colDiffuse * fragColor; }
"""
_INST = {"mat": False}
INSTANCE = os.environ.get("SK242_INSTANCE", "1") != "0"


def _inst_material():
    """A material with raylib's default look (vertex colour x tint) that draws many copies of a mesh in one call
    (DrawMeshInstanced: the per-copy matrix is the instanceTransform attribute).  None when it cannot be made."""
    if _INST["mat"] is False:
        _INST["mat"] = None
        try:
            sh = rl.load_shader_from_memory(INST_VS, INST_FS)
            if rl.is_shader_valid(sh):
                sh.locs[rl.SHADER_LOC_MATRIX_MVP] = rl.get_shader_location(sh, "mvp")
                sh.locs[rl.SHADER_LOC_MATRIX_MODEL] = rl.get_shader_location_attrib(sh, "instanceTransform")
                m = rl.load_material_default()
                m.shader = sh
                _INST["mat"] = RL.ffi.new("Material *", m)
        except Exception as e:  # noqa: BLE001 - no instancing: every copy is drawn on its own as before
            print(f"[render] instancing off: {e}")
    return _INST["mat"]


def _rigid_mat(x, y, z, h, pitch=0.0, roll=0.0):
    """Build Rx(roll) * Rz(pitch) * Ry(-h) * T(x, y, z) in one Matrix call (replaces 7 raylib CFFI calls)."""
    ch = math.cos(-h)
    sh = math.sin(-h)
    if pitch == 0.0 and roll == 0.0:
        return rl.Matrix(ch, 0.0, sh, x, 0.0, 1.0, 0.0, y, -sh, 0.0, ch, z, 0.0, 0.0, 0.0, 1.0)
    cp, sp = math.cos(pitch), math.sin(pitch)
    cr, sr = math.cos(roll), math.sin(roll)
    return rl.Matrix(
        ch * cp, -ch * sp * cr + sh * sr, ch * sp * sr + sh * cr, x,
        sp, cp * cr, -cp * sr, y,
        -sh * cp, sh * sp * cr + ch * sr, -sh * sp * sr + ch * cr, z,
        0.0, 0.0, 0.0, 1.0,
    )


def _wheel_mat(M, spin, steer, tx, ty, tz):
    """Build Rz(-spin) * Ry(-steer) * T(tx, ty, tz) * M in pure math as a 16-float tuple (replaces 6 CFFI calls/wheel)."""
    cs = math.cos(-spin)
    ss = math.sin(-spin)
    if steer == 0.0:
        l00, l01, l02 = cs, -ss, 0.0
        l10, l11, l12 = ss, cs, 0.0
        l20, l21, l22 = 0.0, 0.0, 1.0
    else:
        ca = math.cos(-steer)
        sa = math.sin(-steer)
        l00, l01, l02 = ca * cs, -ca * ss, sa
        l10, l11, l12 = ss, cs, 0.0
        l20, l21, l22 = -sa * cs, sa * ss, ca
    if tz < 0:  # Turn the right rim outwards on the left, preserving winding and roll direction.
        l00, l10, l20 = -l00, -l10, -l20
        l02, l12, l22 = -l02, -l12, -l22
    m0, m4, m8, m12 = M.m0, M.m4, M.m8, M.m12
    m1, m5, m9, m13 = M.m1, M.m5, M.m9, M.m13
    m2, m6, m10, m14 = M.m2, M.m6, M.m10, M.m14
    return (
        m0 * l00 + m4 * l10 + m8 * l20, m0 * l01 + m4 * l11 + m8 * l21, m0 * l02 + m4 * l12 + m8 * l22, m0 * tx + m4 * ty + m8 * tz + m12,
        m1 * l00 + m5 * l10 + m9 * l20, m1 * l01 + m5 * l11 + m9 * l21, m1 * l02 + m5 * l12 + m9 * l22, m1 * tx + m5 * ty + m9 * tz + m13,
        m2 * l00 + m6 * l10 + m10 * l20, m2 * l01 + m6 * l11 + m10 * l21, m2 * l02 + m6 * l12 + m10 * l22, m2 * tx + m6 * ty + m10 * tz + m14,
        0.0, 0.0, 0.0, 1.0,
    )


class Batch:
    """Copies of the same model collected over a frame and drawn in one call per (model, tint) at flush()."""
    _pool_arr = None
    _pool_cap = 0

    def __init__(self):
        self.groups = {}

    def add(self, m, M, tint):
        if not INSTANCE or _inst_material() is None or m.meshCount != 1:
            if m.meshCount == 1 and tint == WHITE:
                RL.DrawMesh(m.meshes[0], m.materials[0], M)
                return
            old = _keep(m.transform)                      # no instancing: draw it now, as before
            m.transform = M
            rl.draw_model(m, ZERO, 1.0, tint)
            m.transform = old[0]
            return
        tc = tint if isinstance(tint, tuple) else (tint.r, tint.g, tint.b, tint.a)
        k = (int(RL.ffi.cast("uintptr_t", m.meshes)), tc)
        g = self.groups.get(k)
        if g is None:
            g = self.groups[k] = (m, tc, [])
        g[2].append(M)                                    # M is a fresh Matrix value returned by CFFI / _rigid_mat

    def flush(self):
        mp = _inst_material()
        for m, tint, mats in self.groups.values():
            n = len(mats)
            if n > Batch._pool_cap:
                cap = max(64, n * 2)
                Batch._pool_arr = RL.ffi.new("Matrix[]", cap)
                Batch._pool_cap = cap
            arr = Batch._pool_arr
            for i, M in enumerate(mats):
                arr[i] = M
            mp.maps[0].color = tint
            RL.DrawMeshInstanced(m.meshes[0], mp[0], arr, n)
        self.groups.clear()


def _flat_shader():
    """Flat-colour shader for projected shadows (None if it fails to compile: shadows then fall back to rectangles' absence, never a crash)."""
    global _FLAT
    if _FLAT is False:
        try:
            sh = rl.load_shader_from_memory(FLAT_VS, FLAT_FS)
            _FLAT = sh if rl.is_shader_valid(sh) else None
        except Exception:
            _FLAT = None
    return _FLAT


class Frustum:
    """View frustum of a perspective Camera3D: sphere tests (one in Python, many at once in numpy)."""

    lod_k = 1.0                                             # below 1 every model takes its simpler shape sooner (the pigeon's fisheye)

    def __init__(self, cam, aspect, far):
        p, t = cam.position, cam.target
        fx, fy, fz = t.x - p.x, t.y - p.y, t.z - p.z
        n = math.sqrt(fx * fx + fy * fy + fz * fz) or 1.0
        fx, fy, fz = fx / n, fy / n, fz / n
        rx, rz = -fz, fx                                    # right = forward x up (up = +y)
        n = math.hypot(rx, rz) or 1.0
        rx, rz = rx / n, rz / n
        ux, uy, uz = -rz * fy, rz * fx - rx * fz, rx * fy   # up' = right x forward
        self.p = (p.x, p.y, p.z)
        self.f, self.r, self.u = (fx, fy, fz), (rx, 0.0, rz), (ux, uy, uz)
        self.tv = math.tan(math.radians(cam.fovy) / 2)
        self.th = self.tv * aspect
        self.kv, self.kh = math.sqrt(1 + self.tv ** 2), math.sqrt(1 + self.th ** 2)
        self.far = far
        sh_ = rl.get_render_height()
        inv_tv = 1.0 / max(self.tv, 1e-6)
        self.fpx = (sh_ * 0.5) * inv_tv                                    # pixels per metre at 1 m in front of the camera
        self.lod_fpx = (min(sh_, 1080) * 0.5) * inv_tv * self.lod_k                     # angularly-normalized LOD scale (caps 4K LOD push-out)

    def depth(self, x, y, z):
        # Perspective divides by forward depth, including at the edges of a wide lens.
        px, py, pz = self.p
        fx, fy, fz = self.f
        return max(.25, (x-px)*fx + (y-py)*fy + (z-pz)*fz)

    def seen(self, x, y, z, r):
        """In the frustum and at least about half a pixel big on screen."""
        if not self.sphere(x, y, z, r):
            return False
        return r * self.fpx > 0.5 * self.depth(x, y, z)

    def sphere(self, x, y, z, r):
        px, py, pz = self.p
        dx, dy, dz = x - px, y - py, z - pz
        f = self.f
        zc = dx * f[0] + dy * f[1] + dz * f[2]
        if zc < -r or zc > self.far + r:
            return False
        xc = dx * self.r[0] + dz * self.r[2]
        if abs(xc) - zc * self.th > r * self.kh:
            return False
        u = self.u
        yc = dx * u[0] + dy * u[1] + dz * u[2]
        return abs(yc) - zc * self.tv <= r * self.kv

    def spheres(self, S):
        """S: (N, 4) array of x, y, z, r -> bool mask of the spheres that touch the frustum."""
        D = S[:, :3] - np.asarray(self.p)
        r = S[:, 3]
        zc = D @ np.asarray(self.f)
        xc = D @ np.asarray(self.r)
        yc = D @ np.asarray(self.u)
        return ((zc >= -r) & (zc <= self.far + r) & (np.abs(xc) - zc * self.th <= r * self.kh)
                & (np.abs(yc) - zc * self.tv <= r * self.kv))


def quad_tex(tex_id, x0, z0, x1, z1, y, flip):
    rl.rl_set_texture(tex_id)
    rl.rl_begin(rl.RL_QUADS)
    rl.rl_color4ub(255, 255, 255, 255)
    v0, v1 = (1.0, 0.0) if flip else (0.0, 1.0)
    rl.rl_tex_coord2f(0.0, v0); rl.rl_vertex3f(x0, y, z0)
    rl.rl_tex_coord2f(1.0, v0); rl.rl_vertex3f(x1, y, z0)
    rl.rl_tex_coord2f(1.0, v1); rl.rl_vertex3f(x1, y, z1)
    rl.rl_tex_coord2f(0.0, v1); rl.rl_vertex3f(x0, y, z1)
    rl.rl_end()
    rl.rl_set_texture(0)


class Renderer:
    heli_view = False
    mesh_rect = None                                        # full buildings and ground only in here instead of the whole rect; the far blocks take over

    def __init__(self, world, streamer, overview):
        self.w = world
        self.st = streamer
        self.overview = overview
        self._built = 0
        self.shadows = True
        self.riverlife = None
        self.sun_k = 1.0              # 0..1: how much real sun there is (people's shadows fade with it)
        self.sun = None               # unit vector towards the sun (set by main each frame): contact shadows fall away from it
        self.car_models = OrderedDict()
        self.front_wheels = {}        # kind -> (axle x, radius, track half, model)
        self.rear_axle_models = {}    # kind -> [(axle x, radius, 0, model)] of the other axles
        self._own = {}                         # id(body) -> body with its own model
        self._door_models = OrderedDict()      # bounded LRU for dented open-door bodies
        self._ready_q = OrderedDict()          # finished worker arrays waiting for GPU upload (deduplicated by key)
        self._frames = 0
        self.log, self._vanish_t = print, -99.0          # main points log at logs/game.log
        self.market_models = {}
        self.market_rows = {}
        self.ajvar_models = {}
        self.part = lambda name, fn, *a: fn(*a)              # the game puts Guard.part here: one broken piece must not blank the city
        self.ped_models = {}                       # tier 1 with the default palette, used as worker fallbacks
        self.ped_variants = OrderedDict()
        self.ped_variant_vertices = 0
        self.ped_textures = {}
        self.ped_detail = 3
        self.ped_quality = 1.0
        self.dog_models = {}
        self.bird_models = {}
        self.pick_models = {}
        self.wreck_models = {}
        self.t = 0.0
        self.drawn_chunks = 0
        self.drawn_meshes = 0
        self.frustum = None
        self._hidden_car = None
        self._hero_hands = {}                    # what the heroes with their own model hold (heromesh.hands)
        self._looks, self._look, self._faces = heromesh.Looks(), {}, {}      # their eyes and mouths: state, this frame's {arch: look}, {vao: LiveFace}
        self.mb = modelpool.Builder()             # new car / person models made on other cores
        self.car_lods = OrderedDict()             # (kind, colour) -> car with its front wheels built in (distant cars: 1 draw, not 3)
        self.car_highs = OrderedDict()            # the same with the "high" mesh: between the full cars and car_lods
        self.max_cars = OrderedDict()             # (kind, colour) -> (body, front wheel, rear axles) of the car the player drives
        self._driven = self._boarding = None      # id of that car, and the one the player is getting into
        self._body_level = {}                     # id(body) -> detail level its own (dented) model was asked for

    # ---------------------------------------------------------------- camera
    def camera(self, cx, cz, ppm, sw, sh, cy=0.0):
        """cy: height of the ground under the camera focus (terrain), so the zoom stays the same on a hill."""
        H = (sh / 2) / (ppm * TAN)
        cam = rl.Camera3D(V3(cx, cy + H, cz + H * TILT), V3(cx, cy, cz), UP, FOV, rl.CAMERA_PERSPECTIVE)
        k = 1.0 + (35.0 / H if self.w.hilly else 0.0)          # lower ground further out is seen from further away
        hw, hh = sw / (2 * ppm) * k, sh / (2 * ppm) * k
        rect = (cx - hw - 30, cz - hh - 30, cx + hw + 30, cz + hh + 30 + H * TILT * 0.4)
        return cam, H, rect

    # ---------------------------------------------------------------- the whole city, far LOD: coarse terrain under the overview map
    def _overview(self, street=False):
        self.build_overview()
        if self._ov_model is not None:
            if getattr(self, "_ov_shaders", None) is None:
                self._ov_shaders = self._ov_model.materials[0].shader, farview.load_shader(ground=True, extended=self.foothills is not None)[0]
            if gl3d.SHADOW_TEX is not None:
                self._ov_model.materials[0].maps[3].texture = gl3d.SHADOW_TEX
            if street and self.foothills is not None:
                mat = self.foothills.materials[0]
                mat.shader = self._ov_shaders[1]
                if getattr(self, "_ground_heli", None) != self.heli_view:
                    params = rl.ffi.new("float[4]", [float(self.heli_view), 0., 0., -2.])
                    rl.set_shader_value(mat.shader, rl.get_shader_location(mat.shader, "fade"), params, rl.SHADER_UNIFORM_VEC4)
                    self._ground_heli = self.heli_view
                if gl3d.SHADOW_TEX is not None:
                    mat.maps[3].texture = gl3d.SHADOW_TEX
                rl.draw_model(self.foothills, V3(0,0,0), 1., WHITE)
                return
            self._ov_model.materials[0].shader = self._ov_shaders[1 if street else 0]      # street views: the light and haze of the ground next to it
            rl.draw_model(self._ov_model, V3(0, 0, 0), 1.0, WHITE)

    def build_overview(self):
        """Builds the coarse model once (the loader calls it, so the first zoom-out never stalls a frame)."""
        if getattr(self, "_ov_model", None) is None:
            w = self.w
            if w.hilly:
                step = 4                                           # every 40 m; minimum of the 5x5 posts around: never pokes through
                g = getattr(w, "tgrid_low", w.tgrid)                # (lowered under the river quays)
                ny, nx = g.shape
                gi = np.unique(np.r_[np.arange(0, ny, step), ny - 1])
                gj = np.unique(np.r_[np.arange(0, nx, step), nx - 1])
                pad = np.pad(g, 2, mode="edge")
                low = np.min([pad[2 + di:2 + di + ny, 2 + dj:2 + dj + nx] for di in range(-2, 3) for dj in range(-2, 3)], axis=0)
                H = low[np.ix_(gi, gj)] - 0.4
                X = gj * w.tstep - w.hx
                Z = gi * w.tstep - w.hy
            else:
                X = np.array([-w.hx, w.hx])
                Z = np.array([-w.hy, w.hy])
                H = np.full((2, 2), -0.25)
            XX, ZZ = np.meshgrid(X, Z)
            P = np.stack([XX, H, ZZ], -1).astype(np.float32)
            U = np.stack([(XX + w.hx) / (2 * w.hx), (ZZ + w.hy) / (2 * w.hy)], -1).astype(np.float32)
            ny_, nx_ = H.shape
            i00 = (np.arange(ny_ - 1)[:, None] * nx_ + np.arange(nx_ - 1)[None, :]).ravel()
            idx = np.stack([i00, i00 + 1, i00 + nx_ + 1, i00, i00 + nx_ + 1, i00 + nx_], 1).ravel()
            m = gl3d.make_model(P.reshape(-1, 3)[idx], U.reshape(-1, 2)[idx], np.full((len(idx), 4), 255, np.uint8))
            if m is not None:
                gl3d.set_texture(m, self.overview)
            self._ov_model = m
            self.foothills = foothills.build(w, X, Z, H)
            if self.foothills is not None:
                gl3d.set_texture(self.foothills, self.overview)

    # ---------------------------------------------------------------- models
    _CAR_CACHE_MAX = 500 if carmesh.ultra() else 1200       # a detailed car is about 1 MB of video memory
    _DOOR_CACHE_MAX = 16

    def _want_model(self, key, spec):
        """Request a background model build, skipping if it is already queued for GPU upload."""
        if key in self._ready_q:
            return True
        return self.mb.want(key, spec)

    def _put_car_cache(self, store, key, model):
        store[key] = model
        store.move_to_end(key)
        if len(store) > self._CAR_CACHE_MAX:
            for k in list(store.keys()):
                if len(store) <= self._CAR_CACHE_MAX:
                    break
                if not isinstance(k, tuple) or len(k) != 2 or k[1] <= 0:
                    continue                                  # keep base (kind, 0), player (<0), and special keys pinned
                old = store.pop(k)
                gl3d.free_model(old)

    def _door_open_model(self, b):
        """The body of a car whose driver's door is swung out: the same car with an open doorway."""
        key = ("open", b.kind, b.color, tuple(b.dents))
        m = self._door_models.get(key)
        if m is not None:
            self._door_models.move_to_end(key)
            return m
        m = self._door_models[key] = gl3d.car_model(b.kind, b.color, b.dents, min(1.0, b.burn / 6.0) * 0.5,
                                                    b.color < 0, scene=True, door="open")
        while len(self._door_models) > self._DOOR_CACHE_MAX:
            _, old = self._door_models.popitem(last=False)
            gl3d.free_model(old)
        return m

    def _replace_body(self, b):
        motion = getattr(self, "motion", None)
        if motion and motion.vectors and not getattr(self, "_mirror", False):
            motion.retired.append(b.model)
        else:
            gl3d.free_model(b.model)
        b.model = None

    def _max_car(self, b):
        """The MAX model of the car the player drives, or None while a worker builds it."""
        key = (b.kind, b.color)
        m = self.max_cars.get(key)
        if m is None:
            job = ("carmax",) + key
            if modelpool._EX is not None:
                self._want_model(job, job)
                return None
            self._put_max_car(*key, modelpool._job(job))
            m = self.max_cars[key]
        self.max_cars.move_to_end(key)
        return m[0]

    def _put_max_car(self, kind, color, arrs):
        body = gl3d.attach_proxy(gl3d.upload_car(kind, color, arrs[:3]), (kind, "car"), arrs[0], *arrs[3:-1])
        front, *rear = [(x, r, track, gl3d._mesh_wheel(kind, pos, rgba)) for x, r, track, pos, rgba in arrs[-1]]
        self.max_cars[kind, color] = body, front, rear
        while len(self.max_cars) > 2:                      # this car and the one before it
            _, (old, front, rear) = self.max_cars.popitem(last=False)
            motion = getattr(self, "motion", None)
            for m in (old, front[3], *(axle[3] for axle in rear)):
                if motion and motion.vectors:
                    motion.retired.append(m)
                else:
                    gl3d.free_model(m)

    def car_model(self, b):
        if b.color < 0:
            import carpaint
            rev = carpaint.PLAYER_PAINT_REV
            if getattr(self, "_player_paint_rev", -1) != rev:
                self._player_paint_rev = rev
                for k_ in [k_ for k_ in list(self.car_models) if isinstance(k_, tuple) and len(k_) == 2 and k_[1] < 0]:
                    gl3d.free_model(self.car_models.pop(k_))
                for k_ in [k_ for k_ in list(self.max_cars) if isinstance(k_, tuple) and len(k_) == 2 and k_[1] < 0]:
                    old, front, rear = self.max_cars.pop(k_)
                    for m_ in (old, front[3], *(axle[3] for axle in rear)):
                        gl3d.free_model(m_)
                if b.model is not None:
                    self._replace_body(b)
                    b.dirty = True
        top = (id(b) == self._driven or b is self._boarding) and carmesh.differs(vehicles.IDS[b.kind], "max", "ultra")
        full = self._max_car(b) if top and not b.exploded else None
        if b.door > 0.01 and not b.exploded:
            return self._door_open_model(b)
        level = "max" if top else "ultra"
        if b.model is not None and not b.exploded and self._body_level.get(id(b), "ultra") != level:
            b.dirty = True                                 # a dented car the player gets into or leaves
        if b.dirty or (b.model is None and (b.dents or b.exploded)):
            if modelpool._EX is not None:
                key = ("carbody", id(b))
                spec = ("carbody", b.kind, b.color, tuple(b.dents),
                        1.0 if b.exploded else min(1.0, b.burn / 6.0) * 0.5, b.color < 0, None, level)
                if key in self.mb.jobs or key in self._ready_q:
                    # An earlier damage snapshot is pending. Keep any later dirty flag.
                    pass
                elif self._want_model(key, spec):
                    db = getattr(self, "_dirty_bodies", None)
                    if db is None:
                        db = self._dirty_bodies = {}
                    db[id(b)] = b
                    self._body_level[id(b)] = level
                    b.dirty = False
            else:
                if b.model is not None:
                    self._replace_body(b)
                b.model = gl3d.car_model(b.kind, b.color, b.dents, 1.0 if b.exploded else min(1.0, b.burn / 6.0) * 0.5,
                                         b.color < 0, scene=True)
                b.dirty = False
                self._body_level[id(b)] = level            # no workers: the dented car stays at the level in use
                self._own[id(b)] = b
        if b.model is not None:
            return b.model
        if full is not None:
            return full
        if b.color >= 0:                                   # plain car: shared model, built within the per-frame budget
            return self.ai_model(b.kind, b.color, now=True)
        key = (b.kind, b.color)
        m = self.car_models.get(key)
        if m is None:
            m = self.car_models[key] = gl3d.car_model(b.kind, b.color, player=True, scene=True)
        return m

    trailer_m = None
    trailer_ax = None

    def _audit3d(self, cars, trailers, peds):
        """SK242_AUDIT3D=1 test harness: read the depth buffer (world drawn, people and cars not yet) and measure how far each
        actor's base floats above (+) or sinks into (-) the surface actually rendered under it; also checks that every
        person's shadow plane is their feet. Prints one [audit3d] line per category."""
        rl.rl_draw_render_batch_active()
        rw, rh = rl.get_render_width(), rl.get_render_height()
        f = RL.ffi
        rp = getattr(self, "_rp", None)
        if rp is None:
            p = RL.rlGetProcAddress(b"glReadPixels")
            rp = self._rp = f.cast("void(*)(int,int,int,int,unsigned,unsigned,void*)", p)
        buf = np.empty((rh, rw), np.float32)
        rp(0, 0, rw, rh, 0x1902, 0x1406, f.from_buffer(buf))
        cam, (n, fa) = self._cam, self._clip
        c = np.array([cam.position.x, cam.position.y, cam.position.z])
        fw = np.array([cam.target.x, cam.target.y, cam.target.z]) - c
        fw /= np.linalg.norm(fw)

        def err(x, y, z):
            q = rl.get_world_to_screen_ex(V3(x, y, z), cam, rw, rh)
            ix, iy = int(q.x), int(q.y)
            if not (2 <= ix < rw - 2 and 2 <= iy < rh - 2):
                return None
            d = float(buf[rh - 1 - iy, ix])
            if d >= 1.0:
                return None
            zb = n * fa / (fa - d * (fa - n))                     # eye depth of the rendered surface on that pixel
            P = np.array([x, y, z])
            zp = float(np.dot(P - c, fw))
            if zp <= n or zb < zp - 1.5:                          # behind the camera / hidden under a roof, tree, bridge
                return None
            Q = c + (P - c) * (zb / zp)
            return y - Q[1]

        rows = {}
        for x, z, h, m, tint, gy, pitch, roll, kind, *_ in cars:
            rows.setdefault("car", []).append((err(x, gy, z), (round(x, 1), round(z, 1), kind)))
        for x, z, th, gy, *_ in trailers:
            rows.setdefault("trailer", []).append((err(x, gy, z), (round(x, 1), round(z, 1))))
        for x, y, z, h, arch, tone, frame, skin, *ex in peds:
            if frame == 2:
                continue
            rows.setdefault("ped", []).append((err(x, y, z), (round(x, 1), round(z, 1), frame, round(self.w.ground_y(x, z), 2), self.w.kerb(x, z))))
            if len(ex) > 1 and abs(y - ex[1]) > 0.05:
                rows.setdefault("ped_shadow_off_feet", []).append((y - ex[1], (round(x, 1), round(z, 1), frame)))
        for k, v in rows.items():
            e = [(a, b) for a, b in v if a is not None]
            if not e:
                continue
            ar = np.array([a for a, _ in e])
            bad = sorted(e, key=lambda r: -abs(r[0]))[:3]
            print(f"[audit3d] {k}: n={len(e)} median={np.median(ar):+.3f} float>8cm={int((ar > 0.08).sum())} sink>8cm={int((ar < -0.08).sum())} "
                  f"worst={[(round(a, 2), b) for a, b in bad]}", flush=True)

    def _near(self, x, z):
        """Use a detailed player shadow only in direct sun and within the mesh range."""
        return self.shadows and self._sh_k[2] >= 0.12 and (x - self._sh_c[0]) ** 2 + (z - self._sh_c[1]) ** 2 < self._sh_r2

    def _heli_wind(self, sim):
        """Flying: air streaks fixed in the world round the helicopter, so they stream past against the travel direction
        (climb and descent included); more and longer the faster you go."""
        c = sim.car
        pts = getattr(self, "_wind", None)
        if pts is None:
            pts = self._wind = []
        if sim.mode != "car" or c is None or c.kind not in vehicles.FLY or c.az is None:
            pts.clear()
            return
        vx, vy, vz = c.vx, c.vy, getattr(c, "vz", 0.0)
        sp = math.sqrt(vx * vx + vy * vy + vz * vz)
        now = time.time()
        n_want = int(min(140, sp * 4.0)) if sp > 2.0 else 0
        rnd = np.random.random
        while len(pts) < n_want:                              # new streaks ahead of / round the machine, where it is going
            lead = 0.6
            pts.append([c.x + vx * lead + (rnd() - 0.5) * 50, c.y + vy * lead + (rnd() - 0.5) * 50,
                        c.az + 1.5 + vz * lead + (rnd() - 0.5) * 18, now + 0.5 + rnd() * 0.9, now])
        del pts[n_want:]
        if sp < 0.1:
            return
        L = min(6.0, 0.12 * sp + 0.4)                          # streak length grows with speed
        ux, uy, uz = vx / sp, vy / sp, vz / sp
        keep = []
        for q in pts:
            if now > q[3] or (q[0] - c.x) ** 2 + (q[1] - c.y) ** 2 > 45 ** 2:
                continue
            keep.append(q)
            a = int(210 * min(1.0, (now - q[4]) / 0.2) * min(1.0, (q[3] - now) / 0.3))
            col_ = rl.Color(240, 246, 255, a)
            for o_ in (0.0, 0.06):                                # two lines side by side: visible from high up
                rl.draw_line_3d(V3(q[0] + o_, q[2], q[1]), V3(q[0] + o_ - ux * L, q[2] - uz * L, q[1] - uy * L), col_)
        pts[:] = keep

    def _proj_shadow(self, m, M, gy, a):
        """Shadow of the real mesh: every vertex slid along the sun direction down onto the ground plane (a shear), drawn flat dark.
        Depth writes stay on, so where limbs / body / trailer overlap the shadow is not darkened twice."""
        sx, sz, k = self._sh_k
        a = int(a * (0.4 + 0.6 * k)) if k > 0.0 else 0
        if a <= 0 or m is None:
            return
        gx = gz = 0.0                                          # the road under the actor may climb: shadow lands on its tilted plane, not a level one (a level plane cut through ramps / bridge approaches as zebra stripes)
        w, x0, z0 = getattr(self, "w", None), M.m12, M.m14
        if w is not None:
            try:
                if abs(w.ground_y(x0, z0) - gy) < 0.15:       # (a roof or deck top the actor stands on keeps the level plane)
                    gx = max(-0.4, min(0.4, (w.ground_y(x0 + 2.0, z0) - w.ground_y(x0 - 2.0, z0)) / 4.0))
                    gz = max(-0.4, min(0.4, (w.ground_y(x0, z0 + 2.0) - w.ground_y(x0, z0 - 2.0)) / 4.0))
            except Exception:
                gx = gz = 0.0
        C = gy - gx * x0 - gz * z0 + 0.04
        e = 1.0 / (1.0 + gx * sx + gz * sz)
        S = rl.Matrix(1.0 - e * sx * gx, e * sx, -e * sx * gz, -e * sx * C,
                      e * gx, 1.0 - e, e * gz, e * C,
                      -e * sz * gx, e * sz, 1.0 - e * sz * gz, -e * sz * C,
                      0.0, 0.0, 0.0, 1.0)
        px = gl3d.SHADOW_PROXY.get(m.meshes[0].vaoId) if m.meshCount else None
        if px is not None:                                     # low-poly stand-in with the same silhouette (gl3d.shadow_proxy_arrays)
            m = px
        old = _keep(m.transform)
        m.transform = rl.matrix_multiply(M, S)
        sh = _flat_shader()
        gls = _gl()
        if sh is None or not gls:
            m.transform = old[0]
            return
        mat = m.materials[0]
        old_id, old_locs = mat.shader.id, mat.shader.locs        # (the struct is a view into the material: copy its fields)
        mat.shader = sh
        gls["depthfunc"](0x0201)                      # GL_LESS: the first layer at a pixel writes the (quantised, so identical) depth, the rest fail
        rl.draw_model(m, V3(0, 0, 0), 1.0, rl.Color(10, 10, 20, a))
        gls["depthfunc"](0x0203)
        mat.shader.id, mat.shader.locs = old_id, old_locs
        m.transform = old[0]

    def _trailer(self, out, sh, kind, x, y, h, th, gy, pitch, roll, tgz=None, tpitch=None, troll=None, ckey=None, color=0):
        """A rig at (x, y, h): shadow of the pulling unit and of the trailer hinged to it, trailer heading th.
        tgz / tpitch / troll: the trailer's own pose at the hitch (actors.ride), else the tractor's."""
        r = vehicles.RIGS[kind]
        hx, hy = x + math.cos(h) * r.hitch, y + math.sin(h) * r.hitch
        out.append((hx, hy, th, gy if tgz is None else tgz, pitch if tpitch is None else tpitch, roll if troll is None else troll, ckey, kind, color))
        if ckey is not None and ckey == self._shadow_car:
            return
        sh.append((x + math.cos(h) * r.body, y + math.sin(h) * r.body, h, r.body_half + 0.2, vehicles.DIMS[kind][1] / 2, 70, gy, vehicles.DIMS[kind][4], x, y))
        sh.append((hx - math.cos(th) * r.box_mid, hy - math.sin(th) * r.box_mid, th, r.box_half + 0.2, r.box_w / 2, 70, gy, r.shadow_h, x, y))

    def _animal(self, model, key, x, y, z, h, scale):
        if getattr(self,"motion",None) and model.meshCount==1:
            M = rl.matrix_multiply(rl.matrix_scale(scale,scale,scale),_rigid_mat(x,y,z,h))
            self.motion.draw(model.meshes[0],model.materials[0],M,key,model.meshes[0].vaoId)
        else:
            rl.draw_model_ex(model,V3(x,y,z),UP,-math.degrees(h),V3(scale,scale,scale),WHITE)

    def shadow_actors(self, sim, x, z):
        """Use resident models only. Include casters outside the colour frustum."""
        if sim is None:
            return
        from renderer_v2.motion import LIVE
        from itertools import chain
        motion = getattr(self,"motion",None)
        retained = {key:(mesh,M) for key,(vao,g,mesh,M) in getattr(motion,"parts",{}).items()
                    if LIVE.get(vao) is g}
        roots = {}
        job = getattr(getattr(sim, "pajak", None), "job", None)
        cargo = (job.car,) if job and job.working and job.car not in sim.bodies else ()
        for c in chain(sim.traffic.cars,sim.bodies,cargo):
            if (c.x-x)**2+(c.y-z)**2 > 150**2:
                continue
            key = ("car",id(c))
            old = retained.get(key)
            model = getattr(c,"model",None) or self.car_models.get((c.kind,c.color))
            if not old and model is None:
                model = self.car_lods.get((c.kind, c.color)) or self.car_models.get((c.kind, 0))
                if model is None:
                    continue
            y = getattr(c,"az",getattr(c,"gz",None))
            if y is None or not math.isfinite(y):
                y = self.w.ground_y(c.x,c.y)
            susp = getattr(c,"susp",None)
            if not (math.isfinite(c.pitch) and math.isfinite(c.roll)):
                continue
            M = _rigid_mat(c.x,y+getattr(susp,"z",0.),c.y,c.h,c.pitch+getattr(susp,"p",0.),c.roll+getattr(susp,"r",0.))
            if old:
                roots[id(c)] = (old[1],M)
            mesh = old[0] if old else model.meshes[0]
            proxy = gl3d.SHADOW_PROXY.get(mesh.vaoId)
            yield (proxy.meshes[0] if proxy is not None else mesh), M
        for p in sim.peds.list:
            if (p.x-x)**2+(p.y-z)**2 > 110**2:
                continue
            old = retained.get(("ped",id(p)))
            cached = self.ped_models.get((p.arch,0,12,0,1))
            if not old and not cached:
                continue
            y = p.gz if p.gz is not None else self.w.ground_y(p.x,p.y)
            if p.pose in ("sit", "sit_cross"):
                y -= .42
            elif p.mode in ("air","dead","play") or p.vault > 0.:
                y += p.hy
            M = _rigid_mat(p.x,y,p.y,p.h+p.spin)
            if old:
                roots[id(p)] = (old[1], M)
            yield (old[0] if old else cached[0].meshes[0]), M
        if sim.mode == "foot" and sim.walker and not getattr(sim.walker,"hidden",False) and not getattr(sim,"fishing",None):
            p = sim.walker
            old = retained.get(("ped",id(p)))
            arch = characterart.hero_arch(100 + getattr(sim, "lik", 0))
            idle = self.ped_models.get((arch,0,12,0,1))
            if old or idle:
                y = p.az if p.az is not None else self.w.ground_y(p.x,p.y)
                M = _rigid_mat(p.x,y,p.y,p.h)
                if old:
                    roots[id(p)] = (old[1], M)
                yield (old[0] if old else idle[0].meshes[0]), M
        for px, pz, style, yaw in sim.litter.near(x, z, 45.0):
            yield self._litter_model(style).meshes[0], _rigid_mat(px, self.w.ground_y(px, pz), pz, yaw)
        for f in sim.chaos.bins:
            yield self._litter_model(f[12]).meshes[0], _tumble_mat(f)
        for m, bx, by, bz, h, pitch, roll, _ in self.riverlife.bodies(x, z, 90.) if self.riverlife is not None else ():
            yield m.meshes[0], _rigid_mat(bx, by, bz, h, pitch, roll)
        for key,(mesh,M) in retained.items():
            if key[0] == "car" or (key[0] == "ped" and not isinstance(key[1],tuple)):
                continue
            if key[1] in roots:
                old,new = roots[key[1]]
                M = RL.MatrixMultiply(RL.MatrixMultiply(M,RL.MatrixInvert(old)),new)
            yield mesh,M

    def _moving_part(self, model, transform, tint, key):
        motion = getattr(self, "motion", None)
        if motion and not getattr(self, "_mirror", False) and model.meshCount == 1 and tint == WHITE:
            if model.materials[0].shader.id == rl.rl_get_shader_id_default():
                gl3d.object_detail(model, "vehicle")
            motion.draw(model.meshes[0],model.materials[0],transform,key,model.meshes[0].vaoId)
        else:
            rl.draw_model(model, ZERO, 1.0, tint)

    def _bus_rear(self, M, bend, gy, tint, project, ckey):
        hinge = vehicles.ARTIC_HINGE
        joint = rl.matrix_multiply(rl.matrix_translate(-hinge, 0, 0), rl.matrix_rotate_y(-bend))
        joint = rl.matrix_multiply(joint, rl.matrix_translate(hinge, 0, 0))
        rear_basis = rl.matrix_multiply(joint, M)
        rear = self.car_models.get("bus_rear")
        if rear is None:
            rear = self.car_models["bus_rear"] = gl3d.bus_rear_model()
        step = round(bend / 0.035)
        key = ("bus_bellows", step)
        bellows = self.car_models.get(key)
        if bellows is None:
            angle = max(-vehicles.ARTIC_JACK, min(vehicles.ARTIC_JACK, step * 0.035))
            bellows = self.car_models[key] = gl3d.object_detail(gl3d.make_model(*gl3d.bus_bellows_arrays(angle)), "rubber")
        for model, transform in ((rear, rear_basis), (bellows, M)):
            if model is not None:
                old = _keep(model.transform)
                model.transform = transform
                self._moving_part(model,transform,tint,("rear",ckey,model is rear))
                if project:
                    self._proj_shadow(model, transform, gy, 70)
                model.transform = old[0]
        return rear_basis

    @staticmethod
    def _indicator_lens(cam, pose, mount, side, end, glows, body_end=None):
        x, y, z, width, height = mount
        z *= side
        center = rl.vector3_transform(V3(x, y, z), pose)
        normal = rl.vector3_transform(V3(x + end, y, z), pose)
        eye = cam.position
        dx, dy, dz = eye.x - center.x, eye.y - center.y, eye.z - center.z
        facing = (normal.x - center.x) * dx + (normal.y - center.y) * dy + (normal.z - center.z) * dz > 0.0
        if facing:
            a, b, c, d = [rl.vector3_transform(V3(x, y + sy * height * 0.5, z + sz * width * 0.5), pose)
                          for sy, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            if end < 0:
                b, d = d, b
            amber = rl.Color(255, 191, 66, 255)
            rl.draw_triangle_3d(a, b, c, amber)
            rl.draw_triangle_3d(a, c, d, amber)
        if body_end is not None and dy > math.hypot(dx, dz) * 1.1:
            # At a high angle, the bumper can hide the lens. Its spill is still visible just outside it.
            spill = rl.vector3_transform(V3(body_end + 0.10 * end, y, z), pose)
            glows.append((spill, max(0.37, width * 3.0)))
        elif facing:
            glows.append((center, max(0.17, width * 2.5)))

    def _draw_flags(self, sim, cam, rect, t):
        if self._flags is None:
            self._flags = False
            try:
                self._flags = flagcloth.Cloth(flagcloth.collect(self.w, getattr(getattr(sim, "compounds", None), "list", ())))
            except Exception as e:  # noqa: BLE001 - bare poles then
                print(f"[gfx] flags off: {e}")
        if self._flags:
            self._flags.draw(t, (cam.position.x, cam.position.y, cam.position.z), lambda x, z, y, pad: self._in(x, z, rect, pad, y))

    _flags = _fountains = _flecks = None
    _splash_t = 0.

    def draw_fountains(self, cam, rect, dark, t):
        if self._fountains is None:
            self._fountains = False
            self._fountains = fountains.Fountains(self.w)
        if self._fountains:
            self._fountains.draw(cam, t, dark, lambda x, z, pad, y: self._in(x, z, rect, pad, y))

    def draw_runoff(self, cam, rect, dark, t):
        if self._flecks is None:
            self._flecks = False
            self._flecks = runoff.Flecks(), runoff.Falls()
        if self._flecks:
            runoff.splashes.draw(cam, max(0., min(.1, t - self._splash_t)), dark)
            self._splash_t = t
            self._flecks[0].draw(self.w, cam, t, dark)
            self._flecks[1].draw(self.w, cam, t, dark, lambda x, z, pad, y: self._in(x, z, rect, pad, y))

    def _draw_glows(self, cam, glows, player_color=None):
        if not glows:
            return
        rgb, alpha = (player_color, 140) if player_color else ((255, 169, 66), 255)
        texture = getattr(self, "_indicator_texture", None)
        if texture is None:
            image = rl.gen_image_gradient_radial(32, 32, 0.0, rl.Color(255, 255, 255, 128), rl.BLANK)
            texture = self._indicator_texture = rl.load_texture_from_image(image)
            rl.unload_image(image)
            rl.set_texture_filter(texture, rl.TEXTURE_FILTER_BILINEAR)
        rl.rl_disable_depth_mask()
        rl.begin_blend_mode(rl.BLEND_ADDITIVE)
        eye = cam.position
        for center, size in glows:
            # Keep the glow readable from the top / far camera: grow with distance (about 0.05 m per metre, capped).
            dist = math.sqrt((eye.x - center.x) ** 2 + (eye.y - center.y) ** 2 + (eye.z - center.z) ** 2)
            size *= min(2.0, max(1.0, dist * 0.025)) if player_color else min(6.0, max(1.0, dist * 0.05))
            flat = max(0.0, min(1.0, ((eye.y - center.y) / max(dist, 0.01) - 0.55) / 0.35))     # 0 level view .. 1 from straight above
            if flat < 1.0:
                rl.draw_billboard_pro(cam, texture, rl.Rectangle(0, 0, texture.width, texture.height), center,
                                      cam.up, rl.Vector2(size, size), rl.Vector2(size * 0.5, size * 0.5), 0.0,
                                      rl.Color(*rgb, int(alpha * (1.0 - flat))))
            if flat > 0.0:                                         # seen from above the glow lies flat on the road, not standing up
                h = size * 0.5
                rl.rl_set_texture(texture.id)
                rl.rl_begin(rl.RL_QUADS)
                rl.rl_color4ub(*rgb, int(alpha * flat))
                for u, v, dx, dz in ((0, 0, -h, -h), (0, 1, -h, h), (1, 1, h, h), (1, 0, h, -h)):
                    rl.rl_tex_coord2f(u, v)
                    rl.rl_vertex3f(center.x + dx, center.y + 0.03, center.z + dz)
                rl.rl_end()
                rl.rl_set_texture(0)
        rl.end_blend_mode()
        rl.rl_enable_depth_mask()

    def _free_orphans(self, bodies):
        """Dented / burnt cars own a model; give its video memory back once the car is gone (never for a car still in play)."""
        live = {id(b) for b in bodies}
        for k in [k for k in self._own if k not in live]:
            b = self._own.pop(k)
            self._body_level.pop(k, None)
            if b.model is not None:
                gl3d.free_model(b.model)
                b.model = None
                b.dirty = True

    BUILD_BUDGET = 1                      # new procedural models per frame (keeps the first sight of a new car/person smooth)

    def warm_models(self, specs, progress, loading, cache="models"):
        """Startup meshes: the arrays the last start saved, or made by all the model workers; uploaded here, on the window thread."""
        import time

        total = max(1, len(specs))
        cache_name = f"{cache}_{renderer_v2.ACTIVE}"

        def load():
            key = (startcache.source_key("gl3d"), startcache.source_key("modelpool"), startcache.folder_key(carmesh.DIR, carmesh.ULTRA_DIR, carsketch.DIR, carsketch.PACKS),
                   carmesh.ultra(), gl3d.PROXY_ON, renderer_v2.ACTIVE)
            facts_key = startcache.folder_key(carsketch.DIR, carsketch.PACKS)
            saved_facts = startcache.load_arrays("carsketch_facts", facts_key)
            if isinstance(saved_facts, dict):
                carsketch.FACTS.update(saved_facts)
            return key, facts_key, startcache.load_arrays(cache_name, key) or {}
        key, facts_key, made = loading(load)
        asked, specs = specs, [s for s in specs if s not in made]
        done = 0
        for spec in asked:
            if spec in made:
                self._ready_q[spec] = made[spec]
                while self._ready_q:
                    self._collect_models(32)
                done += 1
                progress(done, total)
        if specs:
            modelpool.start(startup_burst=len(specs) > 4)
        old_lim = self.mb.limit
        self.mb.limit = max(old_lim, 256)
        idx = 0
        try:
            while idx < len(specs) or self.mb.jobs or self._ready_q:
                while idx < len(specs) and len(self.mb.jobs) < self.mb.limit:
                    spec = specs[idx]
                    idx += 1
                    if not self.mb.want(spec, spec):
                        # Pool disabled or failed: build synchronously
                        if spec[0] == "car":
                            self.ai_model(*spec[1:])
                        elif spec[0] in ("carhigh", "carlod"):
                            self.car_lod(*spec[1:], spec[0] == "carhigh")
                        elif spec[0] == "wheels":
                            self._wheels(spec[1])
                        elif self._cached_ped(spec[1:]) is None:
                            self._upload_ped(spec[1:], gl3d.ped_visual(*spec[1:], with_normals=True))
                        done += 1
                        progress(done, total)
                before = len(self.mb.jobs)
                self._collect_models(32, made)                    # 2 ms of uploads at a time: the loading screen keeps its frame rate
                done += before - len(self.mb.jobs)
                progress(min(done, total), total)
                if not self._ready_q and self.mb.jobs and (idx >= len(specs) or len(self.mb.jobs) >= self.mb.limit):
                    time.sleep(0.001)
            # Build wheels/axles and catch any failed worker jobs synchronously
            for spec in asked:
                if spec[0] == "car":
                    self.ai_model(*spec[1:])
                elif spec[0] == "wheels":
                    self._wheels(spec[1])
                elif spec[0] in ("carhigh", "carlod"):
                    self.car_lod(*spec[1:], spec[0] == "carhigh")
                elif self._cached_ped(spec[1:]) is None:
                    self._upload_ped(spec[1:], gl3d.ped_visual(*spec[1:], with_normals=True))
                progress(total, total)
            if specs:
                wanted = {spec: made[spec] for spec in asked if spec in made}
                threading.Thread(target=startcache.save_arrays, args=(cache_name, key, wanted), daemon=True).start()
            if carsketch.FACTS:
                threading.Thread(target=startcache.save_arrays, args=("carsketch_facts", facts_key, dict(carsketch.FACTS)), daemon=True).start()
        finally:
            self.mb.limit = old_lim

    def _wheels(self, kind, budget=False):
        """(front wheel, rear axles) of a kind, built once; with budget=True None while this frame's build budget is spent."""
        fw, ra = self.front_wheels.get(kind), self.rear_axle_models.get(kind)
        if fw is not None and ra is not None:
            return fw, ra
        if budget and (modelpool._EX is not None and carmesh.has(vehicles.IDS[kind]) and ("wheels", kind) not in self.mb.failed):
            self._want_model(("wheels", kind), ("wheels", kind))
            return None
        if budget and self._built >= self.BUILD_BUDGET:
            return None
        self._built += 1
        if fw is None:
            fw = self.front_wheels[kind] = gl3d.front_wheel(kind) if kind not in vehicles.FLY else (0, 0, 0, None)
        if ra is None:
            ra = self.rear_axle_models[kind] = gl3d.rear_axles(kind)
        return fw, ra

    def ai_model(self, kind, color, now=False):
        """The body of a car, or a stand-in while the workers make it: its plain paint, a lighter level or (never with `now`) None."""
        key = (kind, color)
        m = self.car_models.get(key)
        if m is not None:
            self.car_models.move_to_end(key)
            return m
        fb = self.car_models.get((kind, 0))
        if fb is not None:
            self._want_model(("car", kind, color), ("car", kind, color))
            if modelpool._EX is not None or self._built >= self.BUILD_BUDGET:
                return fb                                     # built on a worker; never stall the frame thread
        elif modelpool._EX is not None and not now and ("car", kind, 0) not in self.mb.failed:
            lighter = self.car_highs.get((kind, 0)) or self.car_lods.get((kind, 0))
            if not any((job, kind, 0) in self.mb.jobs or (job, kind, 0) in self._ready_q for job in ("carhigh", "carlod")):
                self._want_model(("car", kind, 0), ("car", kind, 0))      # (a car far off waits for its lighter level only)
            return lighter
        self._built += 1
        m = gl3d.car_model(kind, color, scene=True)
        self._put_car_cache(self.car_models, key, m)
        return m

    # Below this projected length, ordinary cars use a single mesh with straight wheels.
    LOD_PX = (90. if os.path.isdir(carsketch.DIR) else 135.) if carmesh.ultra() else 168.
    HIGH_PX = LOD_PX * 0.40               # and below this one the "medium" mesh takes over from the "high" one

    def car_lod(self, kind, color, high=False):
        key = (kind, color)
        store, job = (self.car_highs, "carhigh") if high else (self.car_lods, "carlod")
        m = store.get(key)
        if m is not None:
            store.move_to_end(key)
            return m
        plain = (kind, 0)
        want = (job,) + (plain if color > 0 and store.get(plain) is None else key)       # the plain paint first: it stands in for the rest
        self._want_model(want, want)
        if modelpool._EX is None and self._built < self.BUILD_BUDGET:
            self._built += 1
            with carmesh.detail("high" if high else "medium"):
                m = gl3d.car_model(kind, color, (), 0.0, False, False)
            self._put_car_cache(store, key, m)
        return m

    @staticmethod
    def _gait(arch, anim, run, slow=False):
        """Frame of the stroll / walk / run cycle: sixteen phases per stride for people, two for riders and carts."""
        if 10 <= arch < 100 and vehicles.PED_IDS[arch] in vehicles.RIDERS:
            return int(anim * 2.2) & 1
        # sixteen phases per stride cycle (two steps); anim is the ground covered, so feet stay planted
        base = characterart.RUN_BASE if run else (characterart.STROLL_BASE if slow else characterart.WALK_BASE)
        return base + (int(anim * characterart.GAIT_STEPS / gait_cycle(arch, run, slow)) & (characterart.GAIT_STEPS - 1))

    def _cached_ped(self, key):
        if key in self.ped_models:
            return self.ped_models[key]
        visual = self.ped_variants.get(key)
        if visual is not None:
            self.ped_variants.move_to_end(key)
        return visual

    def _upload_ped(self, key, data):
        arrays, grip = data
        model = gl3d.make_model(*arrays)
        gl3d.queue_geometry(model, arrays)
        tier = key[-1]
        from renderer_v2.motion import TOPOLOGY
        import zlib
        TOPOLOGY[model.meshes[0].vaoId] = (key[:2], key[3:], len(arrays[0]),
                                          zlib.crc32(np.ascontiguousarray(arrays[1])))
        gl3d.object_detail(model, "character" if tier > 1 else "cloth", key[0] + key[1] * 3)
        visual = model, grip, key[2]
        if tier > 1 and key[0] >= 100 and characterart.own_model(key[0]):
            self._faces[model.meshes[0].vaoId] = heromesh.LiveFace(characterart.own_model(key[0]), key[1], key[2], tier, arrays[0])
        import marketmoves
        if tier == 1 and key[1] == key[3] == 0 and not marketmoves.active(key[2]):
            self.ped_models[key] = visual
        else:
            if tier > 1:
                if tier not in self.ped_textures:
                    self.ped_textures[tier] = gl3d.ped_atlas(tier)
                gl3d.set_texture(model, self.ped_textures[tier])
            self.ped_variants[key] = visual
            self.ped_variant_vertices += model.meshes[0].vertexCount
            while self.ped_variant_vertices > 2_000_000:         # limit extra VRAM as the street mixes stages, outfits and poses
                _, (old, _, _) = self.ped_variants.popitem(last=False)
                self.ped_variant_vertices -= old.meshes[0].vertexCount
                self._faces.pop(old.meshes[0].vaoId, None)
                gl3d.free_model(old)
        return visual

    def ped_model(self, arch, tone, frame, skin, tier=1):
        visual = self._ped_visual(arch, tone, frame, skin, tier)
        mesh = visual[0].meshes[0]
        look = self._look.get(characterart.hero_arch(arch) if arch >= 100 else arch)
        if arch < 100 and look is not None and tier > 1 and mesh.vaoId not in self._faces:      # somebody on the street starts talking
            corners = characterart.mesh(arch, tone, visual[2], skin, tier)[0][0]
            if len(corners) == mesh.vertexCount:             # not on a vehicle, not a stand-in of another detail level
                self._faces[mesh.vaoId] = heromesh.LiveFace(characterart.own_model(arch), 0, visual[2], tier, corners)
        if mesh.vaoId in self._faces:                        # eyes and mouth, moved in the mesh that is drawn next
            face, look = self._faces[mesh.vaoId], look or (None if arch >= 100 else (0., None, 0.))
            pos = face.corners(look) if look is not None else None
            if pos is not None:
                if gl3d.geometry.ACTIVE:
                    gl3d.geometry.ACTIVE.forget(mesh.vaoId)
                rl.update_mesh_buffer(mesh, 0, rl.ffi.cast("void *", rl.ffi.from_buffer(pos)), pos.nbytes, face.start * 12)
        return visual

    def market_tick(self, peds, pair, tick):
        # The produce is part of each posed mesh. Publish both hands of a
        # transaction together, even if the worker finishes one side first.
        if modelpool._EX is None:
            return tick
        import marketmoves
        keys = []
        fr = self.frustum
        for index,clip,_ in pair:
            x,y,z,_,arch,tone,_,skin = peds[index][:8]
            px = 1.75*gl3d.ped_scale(arch)*fr.lod_fpx/fr.depth(x,y+.8,z)
            tier = character_tier(px,self.ped_detail,self.ped_quality) if self.ped_detail>1 else 1
            keys.append((arch,tone,marketmoves.BASE+clip*marketmoves.STEPS,skin,tier))
        # Look ahead about 150 ms at 112 ticks per 4.2 second clip.
        for t in (tick,tick+2,tick+4):
            if t >= marketmoves.STEPS:
                break
            for arch,tone,base,skin,tier in keys:
                key = (arch,tone,base+t,skin,tier)
                if self._cached_ped(key) is None:
                    job = ("ped",)+key
                    if job in self.mb.failed:
                        return tick
                    self._want_model(job,job)
        for t in range(tick,max(-1,tick-9),-1):
            if all(self._cached_ped((a,b,c+t,d,e)) is not None for a,b,c,d,e in keys):
                return t
        return None

    def _ped_visual(self, arch, tone, frame, skin, tier):
        if arch >= 100:
            arch, skin = characterart.hero_arch(arch), 0
            tone = self._hero_hands.get(arch, 0) if heromesh.is_free(frame) else 0
            own = characterart.own_model(arch)
            for level in (1, 2, 3):                        # files are read when the hero first shows, not when a move starts
                heromesh.model(own, level)
        low = characterart.lod_frame(frame, 1)
        key = (arch, tone, low if tier == 1 else frame, skin, tier)
        visual = self._cached_ped(key)
        if visual is not None:
            return visual
        fallback = (self._cached_ped((arch, tone, frame, skin, 2)) if tier == 3 else None)
        fallback = (fallback or self._cached_ped((arch, tone, low, skin, 1))
                    or self.ped_models.get((arch, 0, low, 0, 1))
                    or self._cached_ped((arch, tone, 12, skin, 1))
                    or self.ped_models.get((arch, 0, 12, 0, 1))
                    or self.ped_models.get((arch, 0, 0, 0, 1)))
        job = ("ped",) + key
        # a hero takes 1-2 ms, so its exact pose is built at once: in a worker it came late and the hero slid along standing
        import marketmoves
        if arch < 100 and not civicmoves.decode(frame)[0] and not marketmoves.active(frame) and fallback is not None and (self._want_model(job, job) or self._built >= self.BUILD_BUDGET
                                     or (modelpool._EX is not None and job not in self.mb.failed)):
            return fallback
        self._built += 1
        return self._upload_ped(key, gl3d.ped_visual(*key, with_normals=True))

    def close_ped_models(self):
        for model in self.market_models.values():
            gl3d.free_model(model)
        self.market_models.clear()
        for model in self.ajvar_models.values():
            rl.unload_texture(model.materials[0].maps[0].texture)
            gl3d.free_model(model)
        self.ajvar_models.clear()
        for model, _, _ in (*self.ped_models.values(), *self.ped_variants.values()):
            gl3d.free_model(model)
        for tex in self.ped_textures.values():
            rl.unload_texture(tex)

    def bird_model(self, art, frame):
        key = (art, frame)
        m = self.bird_models.get(key)
        if m is None:
            if self._built >= self.BUILD_BUDGET:
                return self.bird_models.get((art, 0))
            self._built += 1
            m = self.bird_models[key] = gl3d.bird_model(art, frame)
        return m

    def dog_model(self, coat, frame):
        key = (coat, frame)
        m = self.dog_models.get(key)
        if m is None:
            if self._built >= self.BUILD_BUDGET:
                return self.dog_models.get((coat, 11)) or self.dog_models.get((0, 11))      # (none yet: the next frame builds it)
            self._built += 1
            m = self.dog_models[key] = gl3d.dog_model(coat, frame)
        return m

    def _held(self, weapon, x, gy, z, h, frame, grip, owner=None):
        """Attach the weapon to the right hand of the displayed pose."""
        tool = weapon in fieldgear.NAMES
        wm = fieldart.model(self, weapon) if tool else self.pick_model(weapon)
        if wm is None:
            return
        hand, fa = grip[0], grip[1]
        melee = weapon in actors.SWINGERS
        if tool:
            pitch, yaw = fieldart.angles(self._kit)
        elif melee and 60 <= frame <= 67:
            u = (frame - 60 + 0.5) / 8.0
            psi = weaponart.swing_az(u)
            pitch, yaw = 0.1 + 0.9 * (1.0 - u) ** 2, -psi
        elif characterart.SLASH_BASE <= frame < characterart.SLASH_BASE + 8:
            u = (frame - characterart.SLASH_BASE + 0.5) / 8.0
            e = u * u * (3.0 - 2.0 * u)
            pitch, yaw = 1.2 - 1.9 * e, -0.8 + 1.9 * e
        elif characterart.SNIP_BASE <= frame < characterart.SNIP_BASE + 4:
            pitch, yaw = 0.05, 0.0
        elif characterart.GUN1_IDLE <= frame < characterart.GUN1_FIRE_BASE + 4:
            rec = (0.28, 0.16, 0.06, 0.0)[frame - characterart.GUN1_FIRE_BASE] if frame >= characterart.GUN1_FIRE_BASE else 0.0
            pitch = rec if frame < characterart.GUN1_RUN_BASE or frame >= characterart.GUN1_FIRE_BASE else -0.25
            yaw = 0.0
        elif characterart.GUN2_IDLE <= frame < characterart.GUN2_FIRE_BASE + 4:
            rec = (0.22, 0.13, 0.05, 0.0)[frame - characterart.GUN2_FIRE_BASE] if frame >= characterart.GUN2_FIRE_BASE else 0.0
            running = characterart.GUN2_RUN_BASE <= frame < characterart.GUN2_RUN_BASE + 8
            pitch = -0.18 if running else rec
            yaw = -0.35 if running else 0.0
        elif characterart.RPG_IDLE <= frame < characterart.RPG_FIRE_BASE + 4:
            rec = (0.16, 0.09, 0.03, 0.0)[frame - characterart.RPG_FIRE_BASE] if frame >= characterart.RPG_FIRE_BASE else 0.0
            pitch, yaw = rec, 0.0
        elif weapon in actors.MELEE:
            pitch = max(-0.4, min(1.2, 0.55 + 0.35 * (fa - 0.15)))
            yaw = 0.0
        else:
            pitch = max(-0.6, min(0.8, 0.05 + 0.35 * (fa - 0.25)))
            yaw = 0.0
        Mh = rl.matrix_multiply(rl.matrix_multiply(rl.matrix_scale(1.1, 1.1, 1.1), rl.matrix_rotate_z(pitch)),
                                rl.matrix_multiply(rl.matrix_multiply(rl.matrix_rotate_y(yaw), rl.matrix_translate(*hand)), rl.matrix_rotate_y(-h)))
        Mh = rl.matrix_multiply(Mh, rl.matrix_translate(x, gy, z))
        old_t = _keep(wm.transform)
        wm.transform = Mh
        self._moving_part(wm,Mh,WHITE,("held",owner,weapon))
        wm.transform = old_t[0]
        if tool:
            fieldart.effects(self._kit, Mh, self.w)

    def _carried(self, item_id, x, gy, z, h, grip, has_weapon=False, has_umb=False):
        """Attach a carried mission item to the player's free hand socket."""
        from missions.items import carry_pose, get_model
        cm = get_model(item_id)
        if cm is None:
            return
        use_left = has_weapon and not has_umb and len(grip) > 2 and grip[2] is not None
        hand = grip[2] if use_left else grip[0]
        dx, dy, dz, pitch, yaw, sc = carry_pose(item_id)
        if use_left:
            dz = -dz
        Mh = rl.matrix_multiply(
            rl.matrix_multiply(rl.matrix_scale(sc, sc, sc), rl.matrix_rotate_z(pitch)),
            rl.matrix_multiply(
                rl.matrix_multiply(rl.matrix_rotate_y(yaw), rl.matrix_translate(hand[0] + dx, hand[1] + dy, hand[2] + dz)),
                rl.matrix_rotate_y(-h),
            ),
        )
        Mh = rl.matrix_multiply(Mh, rl.matrix_translate(x, gy, z))
        old_t = _keep(cm.transform)
        cm.transform = Mh
        rl.draw_model(cm, V3(0, 0, 0), 1.0, WHITE)
        cm.transform = old_t[0]

    def pick_model(self, kind):
        m = self.pick_models.get(kind)
        if m is None:
            m = self.pick_models[kind] = gl3d.pickup_model(kind)
        return m

    # ---------------------------------------------------------------- scene
    CARS_AHEAD = 350.0                    # m: the everyday cars of the city squares this close get their models in advance
    CARS_KEPT = 220                       # everyday kinds with models in memory before those of other squares are dropped

    @staticmethod
    def car_specs(kinds):
        """The jobs that make every shared model of these vehicles."""
        return [(job, kind, *color) for kind in kinds if kind not in vehicles.NO_MODEL for job, *color in
                (("carlod", 0), ("carhigh", 0), ("car", 0), ("wheels",))
                if (job in ("car", "wheels") or kind != vehicles.ARTIC_BUS and kind not in vehicles.BIKES and kind not in vehicles.FLY)
                and (job != "carhigh" or carmesh.differs(vehicles.IDS[kind], "high", "medium"))
                and (job != "wheels" or carmesh.has(vehicles.IDS[kind]))]

    def stream_cars(self, sim, x, y):
        """Once a frame: a few models at a time for the cars of the part of the city the player is coming to."""
        square = int(x // 100), int(y // 100)
        if square != getattr(self, "_cars_square", None):
            self._cars_square = square
            near = vehicles.cars_near(x, y, self.CARS_AHEAD)
            self._cars_ahead = self.car_specs(near)[::-1]
            here = {k[0] for k in self.car_models if isinstance(k[0], int)} & vehicles.PEARL_KINDS
            if len(here) > self.CARS_KEPT:
                used = set(near) | {c.kind for c in (*sim.traffic.cars, *sim.bodies)}
                for kind in here - used:
                    self._drop_kind(kind)
        while self._cars_ahead and len(self.mb.jobs) < 3:
            spec = self._cars_ahead.pop()
            store = {"car": self.car_models, "carhigh": self.car_highs, "carlod": self.car_lods, "wheels": self.front_wheels}[spec[0]]
            if store.get(spec[1] if spec[0] == "wheels" else spec[1:]) is None and not self._want_model(spec, spec):
                break

    def _drop_kind(self, kind):
        """Free the shared models of a vehicle that is nowhere near."""
        models = [store.pop(k) for store in (self.car_models, self.car_highs, self.car_lods)
                  for k in [k for k in store if k[0] == kind]]
        front = self.front_wheels.pop(kind, None)
        models += [axle[3] for axle in ([front] if front else []) + self.rear_axle_models.pop(kind, [])]
        motion = getattr(self, "motion", None)
        for m in models:
            if m is not None:
                if motion and motion.vectors:
                    motion.retired.append(m)
                else:
                    gl3d.free_model(m)

    def _collect_models(self, limit=None, keep=None):
        """Upload the models the workers finished (arrays -> VRAM). Cap per-frame uploads to prevent p95 stalls."""
        q = self._ready_q
        for key, arrs in self.mb.ready():
            q[key] = arrs
            if keep is not None:
                keep[key] = arrs
        db = getattr(self, "_dirty_bodies", None)
        if db and self.mb.failed:
            for bid in list(db):
                if ("carbody", bid) in self.mb.failed:
                    db.pop(bid).dirty = True
        while len(q) > 192 and keep is None:
            dropped, _ = q.popitem(last=False)
            if dropped[0] == "carbody" and db and dropped[1] in db:
                db.pop(dropped[1]).dirty = True
        if not q:
            return
        uploaded, t0 = 0, time.perf_counter()
        budget = .0008 if limit == 4 else .002
        while q and (limit is None or uploaded < limit and time.perf_counter() - t0 < budget):
            key, arrs = q.popitem(last=False)
            kind, k = key[0], key[1:]
            if kind == "counter":
                if k not in self.market_models:
                    self.market_models[k] = gl3d.object_detail(gl3d.make_model(*arrs),"cloth",k[0])
                    gl3d.queue_geometry(self.market_models[k],arrs)
                    uploaded += 1
                continue
            if kind == "ped":
                if self._cached_ped(k) is None:
                    self._upload_ped(k, arrs)
                    uploaded += 1
                continue
            if kind == "trailer":
                if self.trailer_m is None:
                    self.trailer_m = {}
                if k not in self.trailer_m:
                    self.trailer_m[k] = gl3d.object_detail(gl3d.make_model(*arrs), "metal", 5)
                    uploaded += 1
                continue
            if kind == "carbody":
                b = db.pop(k[0], None) if db else None
                if b is not None and not b.dirty:
                    if b.model is not None:
                        self._replace_body(b)
                    b.model = gl3d.attach_proxy(gl3d.upload_car(b.kind, b.color, arrs),
                                                (b.kind, "body"), arrs[0], *arrs[3:])
                    self._own[id(b)] = b
                    uploaded += 1
                continue
            if kind == "wheels":
                axles, facts = arrs
                carsketch.FACTS.update(facts)
                if k[0] not in self.front_wheels:
                    front, *rear = [(x, r, track, gl3d._mesh_wheel(k[0], pos, rgba)) for x, r, track, pos, rgba in axles] or [(0.0, 0.0, 0.0, None)]
                    self.front_wheels[k[0]], self.rear_axle_models[k[0]] = front, rear
                    uploaded += 1
                continue
            if kind == "carmax":
                if k not in self.max_cars:
                    self._put_max_car(*k, arrs)
                    uploaded += 1
                continue
            store = self.car_models if kind == "car" else self.car_highs if kind == "carhigh" else self.car_lods
            if store.get(k) is None:
                self._put_car_cache(store, k, gl3d.attach_proxy(gl3d.upload_car(*k, arrs),
                                                                (k[0], kind), arrs[0], *arrs[3:]))
                uploaded += 1

    def _view_depth(self, cam, H):
        far = max(H * 4 + 400, getattr(self, "view_far", 0.0))
        # FarView dissolves by horizontal distance. Keep that whole ring in the
        # frustum even when looking down from high above the valley.
        return math.hypot(far, cam.position.y) if self.heli_view else far

    def prepare_far(self, cam, H):
        """Before present.begin(): capture targets must not unbind the scene target."""
        fk = getattr(self, "far_keys", None)
        if fk is None:
            return
        if getattr(self, "farview", None) is None:
            self.farview = farview.FarView(self.w, self.st.tex.get("A"), self.st.tex)
        far_ = self._view_depth(cam, H)
        fr = Frustum(cam, rl.get_render_width() / max(1, rl.get_render_height()), far_)
        self.farview.prepare(fk, fr, self.view_far - 20, self.st.meshes,
                             fade_width=2700. if self.heli_view else farview.FADE)

    def draw(self, cam, H, rect, ppm, sim, particles, t, show_meshes=True, near=2.0, far_overview=False, hidden_car=None, aspect=None, mirror=False):
        self._built = 0
        self._hidden_car = hidden_car
        self._mirror = mirror
        self._kit = getattr(sim, "kit", None) if not mirror and not getattr(self, "indoor", None) else None
        self._kit_walker = sim.walker if self._kit and sim.mode == "foot" else None
        if not mirror:
            self._collect_models(4)
            self.stream_cars(sim, cam.target.x, cam.target.z)
        self._ppm = ppm
        self._far_overview = far_overview
        w, st = self.w, self.st
        S = w.chunk
        self.t = t
        gl3d.ground_time(t)
        far_ = self._view_depth(cam, H)     # third-person street views: out to the far ring
        # Extend only projection depth. Streaming and object culling keep the normal budget.
        clip_far = 32000. if far_overview and getattr(self,"foothills",None) is not None else far_
        rl.rl_set_clip_planes(near, clip_far)
        self._cam, self._clip = cam, (near, clip_far)
        # Only the nearby player uses a projected mesh in sunlight.
        r = 0.0 if (far_overview and H > 22.0) else (150.0 if far_overview else 0.5 * math.hypot(rl.get_render_width(), rl.get_render_height()) / max(ppm, 0.1) + 8.0)
        r = min(r, 20.0)                                       # mesh-accurate shadows near the hero; beyond 20 m the cheap VBO rectangle batch takes over
        self._high_alt = far_overview and H > 22.0
        r = float(os.environ.get("SK242_SHADOW_R") or r)      # test harness: force the full-model range (0: all parallelograms)
        self._sh_r2 = r * r
        rl.begin_mode_3d(cam)
        try:
            if not mirror:
                projection = rl.rl_get_matrix_projection()
                self.view_projection = rl.matrix_multiply(rl.rl_get_matrix_modelview(), projection)
                if getattr(self, "motion", None) is not None:
                    self.motion.begin(self.view_projection)
                jx, jy = getattr(self, "jitter", (0., 0.))
                if jx or jy:
                    if cam.projection == rl.CAMERA_ORTHOGRAPHIC:
                        projection.m12 += 2*jx
                        projection.m13 += 2*jy
                    else:
                        projection.m8 -= 2*jx
                        projection.m9 -= 2*jy
                    rl.rl_set_matrix_projection(projection)
            rl.rl_disable_backface_culling()
            lod = ppm >= LOD_PPM
            drawn = 0
            missing = not lod
            fr = self.frustum = Frustum(cam, aspect or rl.get_render_width() / max(1, rl.get_render_height()), far_)
            gsph = st.gsph
            ind = getattr(self, "indoor", None)
            if ind is not None:                            # inside the GTC mall: only its hall and the actors are drawn
                ind.draw(cam)
                self.drawn_chunks = self.drawn_meshes = 0
                self._hero_hands = heromesh.hands(sim)
                if not mirror:
                    self._look = self._looks.update(sim, cam, t)
                self._actors(rect, sim, t)
                self._shots(rect, sim)
                return
            if getattr(w, "wash_bays", None):
                import carwash
                carwash.garages(w, cam)
            if lod:
                shown = self.mesh_rect or rect
                x0, x1 = math.floor(shown[0] / S), math.floor(shown[2] / S)
                y0, y1 = math.floor(shown[1] / S), math.floor(shown[3] / S)
                get_gm = st.get_ground_model
                fr_sphere = fr.sphere
                draw_mesh = RL.DrawMesh
                draw_model = RL.DrawModel
                ident = getattr(self, "_ident", None)
                if ident is None:
                    ident = self._ident = rl.matrix_identity()
                for cx in range(x0, x1 + 1):
                    for cy in range(y0, y1 + 1):
                        k_ = (cx, cy)
                        gm = get_gm(k_)
                        if gm is not None:
                            sp = gsph.get(k_)
                            if sp is None or fr_sphere(*sp):
                                if gm.meshCount == 1:
                                    draw_mesh(gm.meshes[0], gm.materials[0], ident)
                                else:
                                    draw_model(gm, ZERO, 1.0, WHITE)
                                drawn += 1
                        else:
                            missing = True
            if missing or far_overview:                    # the coarse whole-city model is only seen where a chunk is not baked yet
                self._overview(far_overview)
            visible = self._visible_meshes(st, fr, self.mesh_rect or rect) if lod and show_meshes else ()
            self.drawn_chunks = drawn
            nm = 0
            if lod and show_meshes:
                gl3d.tree_wind(t, WIND_SWAY)
                decals, detail = [], []
                by_mat = {}
                transitions = []
                buildings = st.building_stream.fades if st.building_stream else {}
                gl_ = _gl()
                has_po = "polyoffset" in gl_
                ident = getattr(self, "_ident", None)
                if ident is None:
                    ident = self._ident = rl.matrix_identity()
                draw_mesh = RL.DrawMesh
                draw_model = RL.DrawModel
                st_frame = st.frame
                for key, e in visible:
                    fade = st.tree_fades.get(key)
                    if fade:
                        transitions.append((fade, e[0]))
                    for mat, m in e[0].items():
                        if fade and mat in (20, 21):
                            continue
                        if mat in (22, 23, 24):
                            continue
                        if mat == 6:
                            decals.append(m)
                        elif mat == 17 and key in buildings and has_po:
                            detail.append((m, buildings[key]))
                        elif mat in DETAIL_MATS and has_po:
                            detail.append(m)
                        else:
                            lst = by_mat.get(mat)
                            if lst is None:
                                by_mat[mat] = [m]
                            else:
                                lst.append(m)
                    nm += 1
                    e[1] = st_frame
                # Material-sorted front-to-back submission minimizes state switches and maximizes Early-Z
                drv = bind_graphics(RL)
                if drv and hasattr(drv, "meshes"):
                    for lst in by_mat.values():
                        single = [m for m in lst if m.meshCount == 1]
                        if len(single) == len(lst):
                            drv.meshes(lst, ident)
                        else:
                            for m in lst:
                                if m.meshCount == 1:
                                    draw_mesh(m.meshes[0], m.materials[0], ident)
                                else:
                                    draw_model(m, ZERO, 1.0, WHITE)
                else:
                    for lst in by_mat.values():
                        for m in lst:
                            if m.meshCount == 1:
                                draw_mesh(m.meshes[0], m.materials[0], ident)
                            else:
                                draw_model(m, ZERO, 1.0, WHITE)
                if transitions or buildings:
                    from renderer_v2.streaming import sweep_band, SWEEP_SECONDS
                    now = time.perf_counter()

                    def draw_level(model, band, side):
                        gl3d.lod_band(model, band, side)
                        draw_mesh(model.meshes[0], model.materials[0], ident)
                        gl3d.lod_band(model)

                    for (start, previous, params), current in transitions:
                        band, side = sweep_band(params, (now-start)/bake.TREE_BLEND)
                        for m in previous:
                            draw_level(m, band, -side)
                        for mat in (20, 21):
                            if mat in current:
                                draw_level(current[mat], band, side)
            # Reject occluded skyline fragments against the opaque street pass.
            fk = getattr(self, "far_keys", None)
            skyline = None
            if fk and show_meshes and getattr(self, "farview", None) is not None:
                import sunshadow
                from lightmap import window_fraction
                city_tint = sunshadow.sun_city_tint(sim.clock.hour, sim.clock.dark)
                # Distant sprites capture peak occupancy. Scale their combined glow without recapturing.
                far_dark = sim.clock.dark
                self.drawn_far = self.farview.draw(rl, fk, {k for k, _e in visible}, fr, self.view_far - 20,
                                                 cam=cam, dark=far_dark,
                                                 sprite_distance=self.far_sprite, city_tint=city_tint,
                                                 fade_width=2700. if self.heli_view else farview.FADE)
                skyline = self.farview.skyline
                if skyline and (mirror or not lod):
                    for key in skyline.queue:
                        skyline.draw(key,fr)
            if lod and show_meshes:
                if (detail or (skyline and skyline.queue)) and not mirror and has_po:                    # frames, sills, relief, clutter: pulled a hair towards the camera so
                    rl.rl_draw_render_batch_active()         # a piece in the plane of a wall or slab wins instead of flickering
                    gl_["enable"](0x8037)                    # GL_POLYGON_OFFSET_FILL
                    hall = getattr(sim.walker, "roof", None) is not None     # its shelves would show through the walls
                    gl_["polyoffset"](*((0.0, 0.0) if hall else (-1.0, -2.0)))
                    offset = getattr(self, "facade_jitter", None) if cam.projection == rl.CAMERA_PERSPECTIVE else None
                    if offset:
                        shifted = rl.rl_get_matrix_projection()
                        shifted.m8 -= offset[0]
                        shifted.m9 -= offset[1]
                        rl.rl_set_matrix_projection(shifted)
                        rl.rl_active_draw_buffers(2)
                    try:
                        for m in detail:
                            if isinstance(m, tuple):
                                incoming, (start, old, params) = m
                                band, side = sweep_band(params, (now-start)/SWEEP_SECONDS)
                                draw_level(old, band, -side)
                                draw_level(incoming, band, side)
                            elif m.meshCount == 1:
                                if not st.hierarchy or not st.hierarchy.draw_model(m,fr):
                                    draw_mesh(m.meshes[0], m.materials[0], ident)
                            else:
                                draw_model(m, ZERO, 1.0, WHITE)
                        if skyline and skyline.queue:
                            # Nearby walls are already in depth. Reuse facade jitter and history.
                            gl_["polyoffset"](0.,0.)
                            depth = getattr(self,"opaque_depth",None)
                            occlude = depth and depth[0] and skyline.gpu and cam.projection == rl.CAMERA_PERSPECTIVE
                            use_tiles = occlude and skyline.visible_faces() >= 65536
                            if use_tiles:
                                skyline.gpu.begin_depth(*depth)
                            try:
                                for key in skyline.queue:
                                    skyline.draw(key,fr)
                            finally:
                                if use_tiles:
                                    skyline.gpu.end_depth()
                        rl.rl_draw_render_batch_active()
                    finally:
                        if offset:
                            rl.rl_active_draw_buffers(1)
                            rl.rl_set_matrix_projection(projection)
                        gl_["disable"](0x8037)
                if skyline and not mirror and not has_po:
                    for key in skyline.queue:
                        skyline.draw(key,fr)
                if decals and not mirror:
                    rl.rl_draw_render_batch_active()
                    rl.rl_disable_depth_mask()
                    for m in decals:
                        if m.meshCount == 1:
                            draw_mesh(m.meshes[0], m.materials[0], ident)
                        else:
                            draw_model(m, ZERO, 1.0, WHITE)
                    rl.rl_draw_render_batch_active()
                    rl.rl_enable_depth_mask()
            self.drawn_meshes = nm
            shift = getattr(sim, "mowing", None)
            if lod and show_meshes and not mirror and (st.detail > 0 or (shift and shift.visible)):
                self.part("grass", lambda: grass.draw(cam, st, w, t, st.detail, fr, overhead=H > 0, shift=shift))
                if shift:
                    self.part("mowing", lambda: shift.draw(sim, overhead=H > 0, frustum=fr))
            if not mirror and getattr(sim, "pigeon", None):
                self.part("pigeon", sim.pigeon.draw, self)
            # A local work site remains visible even below the traffic LOD cutoff.
            cooks = []
            if not mirror and getattr(sim,"ajvar",None) and sim.ajvar.visible:
                self.part("ajvar", sim.ajvar.draw, w, cooks, self.ajvar_models)
                if not lod:
                    self._draw_ped_models(cooks)
            if lod:
                if not mirror and getattr(w, "roads3d", False):
                    self.part("decals", self._decals, rect)
                    if getattr(sim, "crews", None) is not None:
                        self.part("road crews", sim.crews.draw3d, rect, w.ground_y, rl)
                if not mirror and getattr(sim, "mission_gps", None) is not None:
                    view = sim.mp_view or {}
                    for player in view.get("players", ()):
                        if player.get("gps"):
                            player["gps"].draw3d(rect, t, rl, player["color"])
                    sim.mission_gps.draw3d(rect, t, rl, view["me_color"] if view.get("online") else None)
                self._hero_hands = heromesh.hands(sim)
                if not mirror:
                    self._look = self._looks.update(sim, cam, t)
                if getattr(w, "market_rows", None) and 7 <= sim.clock.hour < 19:
                    import marketart
                    self.part("markets", marketart.draw, self)
                self.part("people and vehicles", self._actors, rect, sim, t, cooks)
                self.part("shots", self._shots, rect, sim)
                if not mirror:
                    if self._kit:
                        self.part("equipment", fieldart.world_items, self, sim, rect, t)
                    self.part("balls", self._balls, rect, sim)
                    self.part("garbage", self._garbage, rect, sim, t)
                    self.part("litter", self._litter, rect, sim)
                    self.part("river things", self._afloat, rect)
                    if getattr(sim, "lights", None) is not None:
                        if far_overview:
                            tx_, tz_ = cam.target.x, cam.target.z
                            srect = (max(rect[0], tx_ - 165.0), max(rect[1], tz_ - 165.0),
                                     min(rect[2], tx_ + 165.0), min(rect[3], tz_ + 165.0))
                            sim.lights.draw(srect, w.ground_y, fr.seen)
                        else:
                            sim.lights.draw(rect, w.ground_y, fr.seen)
                if not mirror and getattr(sim, "trains", None) is not None:
                    self.part("trains", sim.trains.draw, rect, w.ground_y)
        finally:
            rl.end_mode_3d()
            if not mirror and getattr(self, "motion", None):
                self.motion.release_retired()

    def _visible_meshes(self, st, fr, rect):
        """(key, streamer entry) of the uploaded chunk meshes inside the rectangle and the view frustum (one numpy test)."""
        mv = getattr(st, "_mesh_ver", -1)
        if mv != getattr(self, "_vm_ver", -2) or len(st.meshes) != len(getattr(self, "_vm_keys", ())):
            keys = list(st.meshes)
            self._vm_keys = keys
            self._vm_ver = mv
            sph = st.sph
            bbs, ss = [], []
            for k in keys:
                ch = self.w.chunks.get(k)
                bb = ch["bb"] if ch else None
                sp = sph.get(k)
                bbs.append(bb[:4] if bb is not None else (1e9, 1e9, -1e9, -1e9))
                ss.append(sp if sp is not None else (0.0, 0.0, 0.0, 1e9))
            self._vm_bb = np.asarray(bbs, np.float64).reshape(-1, 4)
            self._vm_s = np.asarray(ss, np.float64).reshape(-1, 4)
        keys = self._vm_keys
        if not keys:
            return []
        B = self._vm_bb
        ok = (B[:, 2] >= rect[0]) & (B[:, 0] <= rect[2]) & (B[:, 3] >= rect[1]) & (B[:, 1] <= rect[3]) & fr.spheres(self._vm_s)
        idx = np.flatnonzero(ok)
        if len(idx) > 1:
            S = self._vm_s[idx]
            d2 = (S[:, 0] - fr.p[0]) ** 2 + (S[:, 2] - fr.p[2]) ** 2
            idx = idx[np.argsort(d2)]
        me = st.meshes
        return [(keys[i], me[keys[i]]) for i in idx]

    def _decals(self, rect):
        """Skid marks, blood and scorch as flat quads just above the 3D road surface (cached VBO for skid lines)."""
        w = self.w
        S = w.chunk
        decals_map = self.st.decals
        if not decals_map:
            return
        cx0, cx1 = math.floor(rect[0] / S), math.floor(rect[2] / S)
        cy0, cy1 = math.floor(rect[1] / S), math.floor(rect[3] / S)
        ver = getattr(self.st, "_decal_ver", 0)
        dkey = (cx0, cy0, cx1, cy1, ver)
        if getattr(self, "_dec_key", None) != dkey:
            self._dec_key = dkey
            dy_cache = getattr(self, "_decal_y", None)
            if dy_cache is None or len(dy_cache) > 8192:
                dy_cache = self._decal_y = {}
            if len(decals_map) < (cx1 - cx0 + 1) * (cy1 - cy0 + 1):
                chunk_lists = [dlst for (cx, cy), dlst in decals_map.items() if cx0 <= cx <= cx1 and cy0 <= cy <= cy1 and dlst]
            else:
                chunk_lists = [decals_map[(cx, cy)] for cx in range(cx0, cx1 + 1) for cy in range(cy0, cy1 + 1) if (cx, cy) in decals_map and decals_map[(cx, cy)]]
            lines, blobs = [], []
            n = 0
            for dlst in chunk_lists:
                for d in dlst:
                    if d[0] == "l":
                        _, x1, z1, x2, z2, hw, col = d
                        dkey_l = (round(x1, 2), round(z1, 2), round(x2, 2), round(z2, 2), round(hw, 3))
                        geom = dy_cache.get(dkey_l)
                        if geom is None:
                            dx, dz = x2 - x1, z2 - z1
                            l = math.hypot(dx, dz) or 1.0
                            nx, nz = -dz / l * hw, dx / l * hw
                            c8 = (x1 + nx, z1 + nz, x2 + nx, z2 + nz, x2 - nx, z2 - nz, x1 - nx, z1 - nz)
                            yc = [w.ground_y(c8[k], c8[k + 1]) for k in (0, 2, 4, 6)]       # each corner on its own ground height: one level quad cut through sloped asphalt
                            geom = dy_cache[dkey_l] = c8 + tuple(v + 0.03 for v in yc)
                        lines.append((geom, col))
                    else:
                        blobs.append(d)
                    n += 1
                    if n > 2500:
                        break
                if n > 2500:
                    break
            self._dec_blobs = blobs
            nl = len(lines)
            self._dec_nl = nl
            if nl:
                cap = getattr(self, "_dec_cap", 0)
                if nl > cap:
                    cap = max(256, nl * 2)
                    self._dec_cap = cap
                    self._dec_pos = np.empty((cap * 6, 3), dtype=np.float32)
                    self._dec_col = np.empty((cap * 6, 4), dtype=np.uint8)
                    if getattr(self, "_dec_model", None) is not None:
                        rl.unload_model(self._dec_model)
                    mesh = rl.Mesh()
                    mesh.vertexCount = cap * 6
                    mesh.triangleCount = cap * 2
                    mesh.vertices = RL.ffi.from_buffer("float[]", self._dec_pos)
                    mesh.colors = RL.ffi.from_buffer("unsigned char[]", self._dec_col)
                    rl.upload_mesh(RL.ffi.addressof(mesh), True)
                    mesh.vertices = mesh.colors = RL.ffi.NULL
                    self._dec_model = rl.load_model_from_mesh(mesh)
                    self._dec_ident = rl.matrix_identity()
                pos = self._dec_pos[:nl * 6].reshape(nl, 6, 3)
                col_a = self._dec_col[:nl * 6].reshape(nl, 6, 4)
                for i, (g, col) in enumerate(lines):
                    pos[i, 0] = (g[0], g[8], g[1]); pos[i, 1] = (g[2], g[9], g[3]); pos[i, 2] = (g[4], g[10], g[5])
                    pos[i, 3] = (g[0], g[8], g[1]); pos[i, 4] = (g[4], g[10], g[5]); pos[i, 5] = (g[6], g[11], g[7])
                    col_a[i, :] = col
                mesh = self._dec_model.meshes[0]
                mesh.vertexCount = nl * 6
                mesh.triangleCount = nl * 2
                from renderer_v2.native import orphan_mesh_vbo
                if not orphan_mesh_vbo(mesh, 0, self._dec_pos, nl * 6 * 12):
                    RL.UpdateMeshBuffer(mesh, 0, RL.ffi.from_buffer(self._dec_pos), nl * 6 * 12, 0)
                if not orphan_mesh_vbo(mesh, 3, self._dec_col, nl * 6 * 4):
                    RL.UpdateMeshBuffer(mesh, 3, RL.ffi.from_buffer(self._dec_col), nl * 6 * 4, 0)
        nl = getattr(self, "_dec_nl", 0)
        blobs = getattr(self, "_dec_blobs", ())
        if not nl and not blobs:
            return
        RL.rlDisableDepthMask()
        if nl:
            RL.DrawMesh(self._dec_model.meshes[0], self._dec_model.materials[0], self._dec_ident)
        if blobs:                                    # blood / scorch: a few overlapping soft discs, no hard square edges
            dy_cache = self._decal_y
            c4, v3, tc = RL.rlColor4ub, RL.rlVertex3f, RL.rlTexCoord2f
            RL.rlSetTexture(fx.soft_id())
            RL.rlBegin(RL.RL_QUADS)
            for d in blobs:
                _, x, z, r, col = d
                dkey_b = (round(x, 2), round(z, 2))
                y = dy_cache.get(dkey_b)
                if y is None:
                    y = dy_cache[dkey_b] = w.ground_y(x, z) + 0.035
                hs = int(x * 31.7 + z * 17.3) & 0xFFFF
                for k in range(3):                   # main pool plus two smaller lobes, offset and turned by the position
                    a = (hs * 0.37 + k * 2.1) % 6.283
                    off, rr = (0.0, r * 1.25) if k == 0 else (r * 0.45, r * (0.8 - 0.15 * k))
                    cx, cz = x + math.cos(a) * off, z + math.sin(a) * off
                    ca, sa = math.cos(a) * rr, math.sin(a) * rr
                    c4(col[0], col[1], col[2], col[3] if k == 0 else col[3] * 2 // 3)
                    tc(0, 0); v3(cx - ca + sa, y, cz - sa - ca)
                    tc(1, 0); v3(cx + ca + sa, y, cz + sa - ca)
                    tc(1, 1); v3(cx + ca - sa, y, cz + sa + ca)
                    tc(0, 1); v3(cx - ca - sa, y, cz - sa + ca)
            RL.rlEnd()
            RL.rlSetTexture(0)
        RL.rlEnableDepthMask()

    @staticmethod
    def _kiosk(x, y, z, h):
        rl.rl_push_matrix()
        rl.rl_translatef(x, y, z)
        rl.rl_rotatef(-math.degrees(h), 0.0, 1.0, 0.0)
        rl.draw_cube(V3(0, 1.1, 0), 2.1, 2.2, 1.7, rl.Color(236, 226, 196, 255))
        rl.draw_cube(V3(0.08, 2.32, 0), 2.5, 0.16, 2.1, rl.Color(196, 40, 40, 255))
        rl.draw_cube(V3(1.06, 1.45, 0), 0.06, 0.7, 1.3, rl.Color(250, 214, 80, 255))        # serving window
        rl.draw_cube(V3(1.2, 1.12, 0), 0.34, 0.07, 1.4, rl.Color(150, 110, 70, 255))        # counter
        rl.draw_cube(V3(0, 2.62, 0), 0.9, 0.34, 0.12, rl.Color(250, 214, 80, 255))           # sign
        rl.rl_pop_matrix()

    def _in(self, x, z, rect, pad=6.0, gy=None):
        """gy: the thing's own height when it is known (cars, people): saves a ground_y lookup."""
        if not (rect[0] - pad < x < rect[2] + pad and rect[1] - pad < z < rect[3] + pad):
            return False
        fr = self.frustum
        if fr is None:
            return True
        if gy is None or gy != gy:
            gy = self.w.ground_y(x, z)
        return fr.sphere(x, gy + 2.0, z, pad + 4.0)      # behind / beside the camera (street views)      # behind / beside the camera (street views)

    def _lamp_shadow(self, x, z):
        """One streetlamp per actor. Only visit 60 m cells intersecting the 20 m search box."""
        cells = self.lamp_cells
        strength = getattr(self, 'lamp_strength', None)
        best2 = 400.0
        for ix in range(math.floor((x - 20) / 60), math.floor((x + 20) / 60) + 1):
            for iz in range(math.floor((z - 20) / 60), math.floor((z + 20) / 60) + 1):
                for lx, lz, _ in cells.get((ix, iz), ()):
                    dx, dz = x - lx, z - lz
                    d2 = dx * dx + dz * dz
                    if d2 < best2:
                        level = strength(lx,lz) if strength else 1.
                        if level > 0.:
                            best2, bx, bz, gain = d2, dx, dz, level
        if best2 == 400.0:
            return None
        d = math.sqrt(best2)
        scale = 1.0 / max(4.6, d / 1.4)
        return bx * scale, bz * scale, gain * (1.0 - d / 20.0)

    def _shadow_batch(self, items, dark):
        """Project oriented footprints into one dynamic VBO, two triangles per rigid section."""
        if not items:
            return
        sx, sz, k = self._sh_k
        if dark >= 0.5:
            if not getattr(self, "lamp_cells", None):
                return
            lit = []
            last = None
            for item in items:
                # A trailer or articulated rear shares its tractor's light and fade.
                origin = item[8:] if len(item) > 8 else item[:2]
                if origin != last:
                    light = self._lamp_shadow(*origin)
                    last = origin
                if light is not None:
                    lit.append((*item[:8], *light))
            if not lit:
                return
            arr = np.asarray(lit, dtype=np.float32)
            sx, sz = arr[:, 8], arr[:, 9]
            alpha = (arr[:, 5] * arr[:, 10] * min(1.0, (dark - 0.5) * 5.0)).round().astype(np.uint8)
        else:
            if k <= 0.0:
                return
            arr = np.asarray([item[:8] for item in items], dtype=np.float32)
            alpha = (arr[:, 5] * k).astype(np.uint8)
        n = len(arr)
        x, z, h, hl, hw, gy, ht = arr[:, 0], arr[:, 1], arr[:, 2], arr[:, 3], arr[:, 4], arr[:, 6], arr[:, 7]
        ca, sa = np.cos(h), np.sin(h)
        vx, vz = sx * ht, sz * ht
        ex = (hl + 0.5 * np.abs(vx * ca + vz * sa)) * 1.12
        ez = (hw + 0.5 * np.abs(-vx * sa + vz * ca)) * 1.12
        cx, cz = x + 0.5 * vx, z + 0.5 * vz
        # far quads are level but the road under them may climb (ramps, bridge approaches): lift them with distance from the view centre (the parallax is invisible there) so the road cannot cut through them in stripes
        y = gy + 0.04 + np.clip(np.hypot(x - self._sh_c[0], z - self._sh_c[1]) * 0.0012, 0.0, 0.4)
        fx_, fz_, rx_, rz_ = ca * ex, sa * ex, -sa * ez, ca * ez
        # 4 corners -> 2 triangles (6 vertices) per shadow
        x0, z0 = cx - fx_ - rx_, cz - fz_ - rz_
        x1, z1 = cx + fx_ + rx_, cz + fz_ + rz_
        x2, z2 = cx + fx_ - rx_, cz + fz_ - rz_
        x3, z3 = cx - fx_ + rx_, cz - fz_ + rz_
        cap = getattr(self, "_sh_cap", 0)
        if n > cap:
            cap = max(256, n * 2)
            self._sh_cap = cap
            self._sh_pos = np.empty((cap * 6, 3), dtype=np.float32)
            self._sh_col = np.empty((cap * 6, 4), dtype=np.uint8)
            self._sh_uv = np.tile(np.array([[0, 0], [1, 1], [1, 0], [0, 0], [0, 1], [1, 1]], dtype=np.float32), (cap, 1))
            self._sh_col[:, 0] = 10
            self._sh_col[:, 1] = 10
            self._sh_col[:, 2] = 20
            if getattr(self, "_sh_model", None) is not None:
                rl.unload_model(self._sh_model)
            mesh = rl.Mesh()
            mesh.vertexCount = cap * 6
            mesh.triangleCount = cap * 2
            mesh.vertices = RL.ffi.from_buffer("float[]", self._sh_pos)
            mesh.texcoords = RL.ffi.from_buffer("float[]", self._sh_uv)
            mesh.colors = RL.ffi.from_buffer("unsigned char[]", self._sh_col)
            rl.upload_mesh(RL.ffi.addressof(mesh), True)
            mesh.vertices = mesh.texcoords = mesh.colors = RL.ffi.NULL
            self._sh_model = rl.load_model_from_mesh(mesh)
            self._sh_model.materials[0].maps[rl.MATERIAL_MAP_ALBEDO].texture = fx.soft_tex()
            self._sh_ident = rl.matrix_identity()
        pos = self._sh_pos[:n * 6].reshape(n, 6, 3)
        pos[:, 0, 0], pos[:, 0, 1], pos[:, 0, 2] = x0, y, z0
        pos[:, 1, 0], pos[:, 1, 1], pos[:, 1, 2] = x1, y, z1
        pos[:, 2, 0], pos[:, 2, 1], pos[:, 2, 2] = x2, y, z2
        pos[:, 3, 0], pos[:, 3, 1], pos[:, 3, 2] = x0, y, z0
        pos[:, 4, 0], pos[:, 4, 1], pos[:, 4, 2] = x3, y, z3
        pos[:, 5, 0], pos[:, 5, 1], pos[:, 5, 2] = x1, y, z1
        col = self._sh_col[:n * 6].reshape(n, 6, 4)
        col[:, :, 3] = alpha[:, None]
        mesh = self._sh_model.meshes[0]
        mesh.vertexCount = n * 6
        mesh.triangleCount = n * 2
        RL.UpdateMeshBuffer(mesh, 0, RL.ffi.from_buffer(self._sh_pos), n * 6 * 12, 0)
        RL.UpdateMeshBuffer(mesh, 3, RL.ffi.from_buffer(self._sh_col), n * 6 * 4, 0)
        RL.rlDisableDepthMask()
        RL.DrawMesh(mesh, self._sh_model.materials[0], self._sh_ident)
        RL.rlEnableDepthMask()

    def _shots(self, rect, sim):
        """Flying projectiles (short glowing streaks) and the bullet holes / scorch marks they left on walls."""
        sh = getattr(sim, "shots", None)
        if sh is None:
            return
        w = self.w
        ride = getattr(sim, "riding", None)
        if getattr(ride, "pid", None) is not None and sim.guns.get(sim.weapon):
            a = ride.h + sim.aim_offset
            z = (ride.az or w.ground_y(ride.x, ride.y)) + 1.15
            rl.draw_line_3d(V3(ride.x, z, ride.y), V3(ride.x + 12 * math.cos(a), z, ride.y + 12 * math.sin(a)), rl.YELLOW)
        for x, y, vx, vy, _tr, _re, _d, kind, z, *_src in sh.list:
            if self._in(x, y, rect):
                gy = w.ground_y(x, y) + z
                sp = math.hypot(vx, vy) or 1.0
                k = (1.6 if kind != "rocket" else 0.8) / sp
                if kind == "shell30":                        # 30 mm tracer: long, fat and bright, seen from the usual camera height
                    k = 6.0 / sp
                    for o_ in (-0.06, 0.0, 0.06):
                        rl.draw_line_3d(V3(x - vx * k, gy + o_, y - vy * k), V3(x, gy + o_, y), rl.Color(255, 200, 90, 255))
                    rl.draw_sphere(V3(x, gy, y), 0.28, rl.Color(255, 236, 160, 255))
                col = rl.Color(*projectiles.KINDS[kind][2], 255)
                if kind == "rocket":
                    rl.draw_cube(V3(x, gy, y), 0.35, 0.35, 0.35, rl.Color(80, 90, 50, 255))
                rl.draw_line_3d(V3(x - vx * k, gy, y - vy * k), V3(x, gy, y), col)
                rl.draw_cube(V3(x, gy, y), 0.09, 0.09, 0.09, col)
        for x, y, z, nx, ny, size, dark in sh.marks:
            if self._in(x, y, rect):
                gy = w.ground_y(x, y) + z
                c = rl.Color(30, 26, 22, 230) if dark else rl.Color(70, 64, 58, 230)
                rl.draw_cube(V3(x, gy, y), size * (1 - abs(nx)) + 0.02, size, size * (1 - abs(ny)) + 0.02, c)

    def _balls(self, rect, sim):
        """The kids' balls on the pitches."""
        kd = getattr(sim, "kids", None)
        for x, y, _vx, _vy, z, *_ in (kd.balls.values() if kd is not None else ()):
            if self._in(x, y, rect):
                rl.draw_sphere(V3(x, self.w.ground_y(x, y) + z + 0.11, y), 0.11, rl.Color(240, 240, 236, 255))

    def _garbage(self, rect, sim, t):
        """Waste containers (with the job a garbage truck is doing on one) and the amber beacons on the trucks."""
        g = getattr(sim, "garbage", None)
        if g is None:
            return
        w = self.w
        g.draw(rl, V3, w.ground_y, rect, t, self._sh_c, self.frustum,
               self.sun if self.sun is not None else gl3d.SUN, sim.clock.dark)
        g.draw_beacons(rl, V3, sim.traffic.cars, w.ground_y, rect, t, fx.soft_id())
        eye = self._cam.position
        g.wash.draw(rl, g.t, fx.soft_id(), (eye.x, eye.z), sim.clock.dark, sim.traffic.cars, sim.w)

    def _litter_model(self, style):
        if not hasattr(self, "litter_models"):
            self.litter_models = {}
        m = self.litter_models.get(style)
        if m is None:
            pos, col, family = litterbins.model_arrays(style)
            m = self.litter_models[style] = gl3d.object_detail(gl3d.make_model(pos, np.zeros((len(pos), 2), np.float32), col), family, style)
        return m

    def _litter(self, rect, sim):
        """Litter bins: the standing ones, and those knocked over, turning in the direction they were hit."""
        eye = self._cam.position
        for x, z, style, yaw in sim.litter.near(eye.x, eye.z):
            gy = self.w.ground_y(x, z)
            if self._in(x, z, rect, 1.0, gy):
                rl.draw_model_ex(self._litter_model(style), V3(x, gy, z), UP, -math.degrees(yaw), ONE, WHITE)
        if not hasattr(self, "spill_models"):
            self.spill_models = {}
        for x, z, gy, born, (pos, col) in sim.litter.trash:
            m = self.spill_models.get((x, z, born))
            if m is None:
                m = self.spill_models[x, z, born] = gl3d.object_detail(gl3d.make_model(pos, np.zeros((len(pos), 2), np.float32), col), "paint", 0)
            if self._in(x, z, rect, 3.0, gy) and (x - eye.x) ** 2 + (z - eye.z) ** 2 < litterbins.SEE ** 2:
                k = min(1.0, 0.15 + (time.monotonic() - born) * 2.5)       # it shoots out of the falling bin
                rl.draw_model_ex(m, V3(x, gy, z), UP, 0.0, V3(k, 1.0, k), WHITE)
        for key in self.spill_models.keys() - {(s[0], s[1], s[3]) for s in sim.litter.trash}:
            m = self.spill_models.pop(key)
            surfacepack.forget(m)
            rl.unload_model(m)
        for f in sim.chaos.bins:
            if self._in(f[0], f[1], rect):
                m = self._litter_model(f[12])
                old_t = _keep(m.transform)
                m.transform = _tumble_mat(f)
                rl.draw_model(m, V3(0, 0, 0), 1.0, rl.Color(255, 255, 255, max(1, min(255, int(255 * f[11] / 4.0)))))
                m.transform = old_t[0]

    def _afloat(self, rect):
        """What drifts down the river (riverlife.py)."""
        if self.riverlife is None:
            return
        for m, x, y, z, h, pitch, roll, size in self.riverlife.bodies(self._cam.position.x, self._cam.position.z, 210.):
            if self._in(x, z, rect, size, y):
                old = _keep(m.transform)
                m.transform = _rigid_mat(x, y, z, h, pitch, roll)
                rl.draw_model(m, V3(0, 0, 0), 1.0, WHITE)
                m.transform = old[0]

    def _fall_model(self, sp, v, lvl):
        """[solid, leaves] models of one tree species / variant for the trees that lie or tip over (made once)."""
        if not hasattr(self, "fall_models"):
            self.fall_models = {}
        e = self.fall_models.get((sp, v, lvl))
        if e is None:
            import treegen
            e = self.fall_models[(sp, v, lvl)] = [gl3d.tree_model(*a) if len(a[0]) else None for a in treegen.tree_mesh(sp, lvl, v)]
        return e

    def _actors(self, rect, sim, t, cooks=()):
        cam = self._cam
        w = self.w
        self._frames += 1
        self._sh_c = ((rect[0] + rect[2]) * 0.5, (rect[1] + rect[3]) * 0.5)
        L = self.sun if self.sun is not None else gl3d.SUN
        dark = getattr(getattr(sim, "clock", None), "dark", 0.0)
        k = self.sun_k if dark < 0.5 and not self._mirror else 0.0
        sx, sz = (-L[0] / L[1], -L[2] / L[1]) if L[1] > 1e-6 else (0.0, 0.0)
        n = math.hypot(sx, sz)
        if n > 3.5:
            sx, sz = sx * 3.5 / n, sz * 3.5 / n
        self._sh_k = (sx * k, sz * k, k)
        if self._frames % 240 == 0:
            job = getattr(getattr(sim, "pajak", None), "job", None)
            self._free_orphans([*sim.bodies,job.car] if job and job.working else sim.bodies)
        sh = []
        is_mirror = getattr(self, "_mirror", False)
        if not is_mirror:
            # pickups
            pk_glows = []
            for x, z, kind, alive, _t in sim.pickups:
                if not alive or not (rect[0] - 6.0 < x < rect[2] + 6.0 and rect[1] - 6.0 < z < rect[3] + 6.0):
                    continue
                gy0 = w.ground_y(x, z)
                if self._in(x, z, rect, gy=gy0):
                    m = self.pick_model(kind)
                    if kind in weaponart.BOXES:                           # weapons: the real shape, big, slowly turning, over a glow disc
                        rl.draw_cylinder(V3(x, gy0 + 0.04, z), 0.9, 0.9, 0.03, 16, rl.Color(255, 200, 60, 90))
                        Mw = rl.matrix_multiply(rl.matrix_multiply(rl.matrix_scale(2.4, 2.4, 2.4), rl.matrix_rotate_x(1.45)),   # side face up, so the top view shows the shape
                                                rl.matrix_rotate_y(math.radians((t * 70 + x * 13) % 360)))
                        Mw = rl.matrix_multiply(Mw, rl.matrix_translate(x, gy0 + 1.0 + 0.15 * math.sin(t * 3 + x), z))
                        old_t = _keep(m.transform)
                        m.transform = Mw
                        rl.draw_model(m, V3(0, 0, 0), 1.0, WHITE)
                        m.transform = old_t[0]
                        pk_glows.append((V3(x, gy0 + 1.0, z), 4.0))        # one soft additive sprite, grows with distance
                    else:
                        rl.draw_model_ex(m, V3(x, gy0 + 0.55 + 0.18 * math.sin(t * 3 + x), z), UP, (t * 90) % 360, V3(1.25, 1.25, 1.25), WHITE)
            self._draw_glows(cam, pk_glows)
            # what is left of broken trees / posts: stumps stay, bumped-over posts fade out after 30 s
            bvis = getattr(w, "broken_vis", None)
            vis_list = bvis if bvis is not None else w.broken
            if vis_list:
                now_bv = time.monotonic()
                keep_bv = []
                for rec in vis_list:
                    bx, bz, _r, _hi, bk, seed, dx, dy = rec[:8]
                    t0_ = rec[8] if len(rec) > 8 else None
                    if bk in ("billboard", "hidden", "bush", "mid"):
                        continue
                    alpha = 255
                    if bk == "post" and t0_ is not None:
                        age = max(0.0, now_bv - t0_)
                        if age >= 34.0:
                            continue
                        if age > 30.0:
                            alpha = max(1, int(255 * (1.0 - (age - 30.0) / 4.0)))
                    keep_bv.append(rec)
                    if self._in(bx, bz, rect):
                        key = (bk, seed % 6 if bk == "mid" else 0)
                        m = self.wreck_models.get(key)
                        if m is None and key not in self.wreck_models:
                            family = "bark" if bk == "tree" else "metal"
                            m = self.wreck_models[key] = gl3d.object_detail(gl3d.wreck_model(bk, seed), family, seed)
                        if m is not None:
                            yaw = -math.degrees(math.atan2(dy, dx)) if bk == "post" else float(seed % 360)
                            rl.draw_model_ex(m, V3(bx, w.ground_y(bx, bz), bz), UP, yaw, ONE, rl.Color(255, 255, 255, alpha))
                if bvis is not None and len(keep_bv) != len(bvis):
                    bvis[:] = keep_bv
            fl = getattr(w, "fallen", None)
            if fl and gl3d.tree_pack() is not None:                   # trees/bushes knocked over: bushes fade out after 30 s
                now_ = time.monotonic()
                keep_fl = []
                for item in fl:
                    fx_, fy_, sp_, v_, yaw_, sc_, dx_, dz_, t0_, bare_, tint_ = item
                    elapsed = max(0.0, now_ - t0_)
                    if sp_ == "bush":
                        if elapsed >= 34.0:
                            continue
                        fade = 1.0 - (elapsed - 30.0) / 4.0 if elapsed > 30.0 else 0.0
                    else:
                        fade = 0.0
                    keep_fl.append(item)
                    if not self._in(fx_, fy_, rect, 8.0):
                        continue
                    age = min(1.0, elapsed / (0.8 if sp_ == "bush" else 1.5))
                    ang = (78.0 if sp_ == "bush" else 82.0) * age * age
                    ms = self._fall_model(sp_, v_, 4 if len(fl) < 12 else 3)
                    lift_ = (0.28 if sp_ == "bush" else 0.9) * sc_ * age * age
                    M_ = rl.matrix_multiply(rl.matrix_scale(sc_, sc_, sc_), rl.matrix_rotate_y(-yaw_))
                    M_ = rl.matrix_multiply(M_, rl.matrix_rotate(V3(dz_, 0, -dx_), math.radians(ang)))
                    M_ = rl.matrix_multiply(M_, rl.matrix_translate(fx_, w.ground_y(fx_, fy_) + lift_, fy_))
                    if fade > 0.0:
                        gl3d.tree_fade(max(0.01, fade))
                    for m_ in (ms[:1] if bare_ else ms):             # a tree stripped by an earlier hit lies bare
                        if m_ is not None:
                            old_t = _keep(m_.transform)
                            m_.transform = M_
                            tc_ = int(max(0, min(255, 255 * tint_)))
                            rl.draw_model(m_, V3(0, 0, 0), 1.0, rl.Color(tc_, tc_, tc_, 255))
                            m_.transform = old_t[0]
                    if fade > 0.0:
                        gl3d.tree_fade(0.0)
                if len(keep_fl) != len(fl):
                    w.fallen[:] = keep_fl
            sg = getattr(w, "shedding", None)
            if sg and gl3d.tree_pack() is not None:                    # a tree losing its leaves: they go from the top down
                now_ = time.monotonic()
                for sx_, sy_, sp_, v_, yaw_, sc_, t0_, hh_, rr_, _c_, tint_ in list(sg.values()):
                    if not self._in(sx_, sy_, rect, 8.0):
                        continue
                    elapsed = max(0.0, now_ - t0_)
                    prog = min(1.0, elapsed / w.SHED_T)
                    # Damped physical trunk impact shudder (whips & vibrates when struck by a vehicle)
                    shudder = math.sin(elapsed * 21.0) * math.exp(-elapsed * 2.6) * 0.055
                    M_shud = rl.matrix_multiply(rl.matrix_rotate_x(shudder), rl.matrix_rotate_z(shudder * 0.7))
                    M_ = rl.matrix_multiply(
                        rl.matrix_multiply(rl.matrix_scale(sc_, sc_, sc_), rl.matrix_multiply(M_shud, rl.matrix_rotate_y(-yaw_))),
                        rl.matrix_translate(sx_, w.ground_y(sx_, sy_), sy_),
                    )
                    for i_, m_ in enumerate(self._fall_model(sp_, v_, 4)):
                        if m_ is not None:
                            gl3d.tree_cut(1e9 if i_ == 0 else hh_ * (1.18 - prog * 1.38))
                            old_t = _keep(m_.transform)
                            m_.transform = M_
                            tc_ = int(max(0, min(255, 255 * tint_)))
                            rl.draw_model(m_, V3(0, 0, 0), 1.0, rl.Color(tc_, tc_, tc_, 255))
                            m_.transform = old_t[0]
                    gl3d.tree_cut(1e9)
            for hx_, hy_, hz_, roof_ in getattr(sim, "helipads", ()):  # hospital helipads: grey disc with a white ring and H
                if self._in(hx_, hy_, rect):
                    if roof_ is not None:                             # roof pad: a steel deck on posts, clear of the roof surface
                        rl.draw_cube(V3(hx_, (roof_ + hz_) / 2 - 0.3, hy_), 14.0, hz_ - roof_ + 0.6, 14.0, rl.Color(70, 72, 78, 255))
                    g_ = hz_ + 0.06
                    rl.draw_cylinder(V3(hx_, g_, hy_), 8.0, 8.0, 0.05, 28, rl.Color(96, 98, 104, 255))
                    rl.draw_cylinder(V3(hx_, g_ + 0.04, hy_), 6.6, 6.6, 0.03, 28, rl.Color(236, 236, 240, 255))
                    rl.draw_cylinder(V3(hx_, g_ + 0.06, hy_), 6.2, 6.2, 0.03, 28, rl.Color(96, 98, 104, 255))
                    rl.draw_cube(V3(hx_, g_ + 0.1, hy_), 0.8, 0.04, 4.0, rl.Color(236, 236, 240, 255))
                    rl.draw_cube(V3(hx_ - 1.4, g_ + 0.1, hy_), 0.8, 0.04, 4.0, rl.Color(236, 236, 240, 255))
                    rl.draw_cube(V3(hx_ - 0.7, g_ + 0.1, hy_), 2.2, 0.04, 0.8, rl.Color(236, 236, 240, 255))
            if getattr(sim, "pol_pad_draw", None):                          # police helicopter pads (polpads.py)
                import polpads
                polpads.draw(sim, lambda x_, y_: self._in(x_, y_, rect))
            if getattr(sim, "wanted", None) is not None and sim.wanted.units:
                import polpads
                polpads.draw_roadblocks(sim, lambda x_, y_: self._in(x_, y_, rect))
            self._heli_wind(sim)
            cmp_ = getattr(sim, "compounds", None)
            if cmp_ is not None and cmp_.list:                            # police stations and barracks: fences, gates, bunkers, signs
                if getattr(self, "cmp_art", None) is None:
                    import compoundart
                    self.cmp_art = compoundart.Art()
                fx_, fy_ = sim.focus()[:2]
                self.cmp_art.draw(cmp_, sim, w, lambda x_, y_, pad_: self._in(x_, y_, rect, pad_), fx_, fy_, rect)
            self._draw_flags(sim, cam, rect, t)
            st_ = getattr(sim, "heli_stairs", None)
            if st_:                                                       # steel stairs up to the roof helipads
                if getattr(self, "_stairs_m", None) is None:
                    self._stairs_m = gl3d.stairs_model(st_)
                if self._stairs_m is not None:
                    rl.draw_model(self._stairs_m, V3(0, 0, 0), 1.0, WHITE)
        # Fast inline rect + frustum cull parameters for dense actor loops
        rx0, ry0, rx1, ry1 = rect[0] - 6.0, rect[1] - 6.0, rect[2] + 6.0, rect[3] + 6.0
        fr = self.frustum
        if fr is not None:
            fpx_, fpy_, fpz_ = fr.p
            ffx, ffy, ffz = fr.f
            frx, _, frz = fr.r
            fux, fuy, fuz = fr.u
            fth, ftv, fkh, fkv, ffar = fr.th, fr.tv, fr.kh * 10.0, fr.kv * 10.0, fr.far + 10.0
        # cars
        cars, doors, trailers, bus_bends, indicators = [], [], [], {}, {}
        player = sim.car if sim.mode == "car" else None
        self._driven = id(player) if player is not None else None
        self._driven_key = (player.kind, player.color) if player is not None else None
        jack = getattr(sim, "jack", None)
        self._boarding = jack["b"] if jack else None       # its MAX model is made while the door is still open
        self._shadow_car = id(player) if player is not None and self._near(player.x, player.y) else None
        dims = vehicles.DIMS
        car_models = self.car_models
        for c in sim.traffic.cars:
            cx_, cy_ = c.x, c.y
            if not (rx0 < cx_ < rx1 and ry0 < cy_ < ry1):
                continue
            cgz = c.gz
            if fr is not None:
                dx_, dy_, dz_ = cx_ - fpx_, (cgz if cgz == cgz else w.ground_y(cx_, cy_)) + 2.0 - fpy_, cy_ - fpz_
                zc_ = dx_ * ffx + dy_ * ffy + dz_ * ffz
                if zc_ < -10.0 or zc_ > ffar:
                    continue
                if abs(dx_ * frx + dz_ * frz) - zc_ * fth > fkh:
                    continue
                if abs(dx_ * fux + dy_ * fuy + dz_ * fuz) - zc_ * ftv > fkv:
                    continue
            cm_ = car_models.get((c.kind, c.color))
            if cm_ is not None and len(car_models) > int(self._CAR_CACHE_MAX * 0.75):
                car_models.move_to_end((c.kind, c.color))
            cars.append((cx_, cy_, c.h, cm_, WHITE, cgz, c.pitch, c.roll, c.kind, c.str, c.color, id(c), c.v, False))
            if c.indicator:
                indicators[id(c)] = (c.indicator, c.trh)
            if c.kind in vehicles.RIGS:
                self._trailer(trailers, sh, c.kind, cx_, cy_, c.h, c.trh if c.trh is not None else c.h, cgz, c.pitch, c.roll, c.tgz, c.tpitch, c.troll, id(c), c.color)
            elif c.kind == vehicles.ARTIC_BUS:
                bus_bends[id(c)] = math.remainder(c.trh - c.h, math.tau) if c.trh is not None else 0.0
                sh.extend((*part, 70, cgz, dims[c.kind][4], cx_, cy_) for part in actors.parts(c))
            else:
                d_ = dims[c.kind]
                sh.append((cx_, cy_, c.h, d_[0] * 0.5, d_[1] * 0.5, 70, cgz, d_[4]))
        tow = getattr(getattr(sim, "pajak", None), "job", None)
        bodies = sim.bodies
        if tow and tow.working and tow.car not in bodies:
            bodies = [*bodies, tow.car]
        for b in bodies:
            bx_, by_ = b.x, b.y
            if not (rx0 < bx_ < rx1 and ry0 < by_ < ry1):
                continue
            gy = b.az if b.az is not None else w.ground_y(bx_, by_)
            if b is self._hidden_car:
                d_ = dims[b.kind]
                sh.append((bx_, by_, b.h, d_[0] * 0.5, d_[1] * 0.5, 80, gy, d_[4]))
                continue
            if fr is not None:
                dx_, dy_, dz_ = bx_ - fpx_, gy + 2.0 - fpy_, by_ - fpz_
                zc_ = dx_ * ffx + dy_ * ffy + dz_ * ffz
                if zc_ < -10.0 or zc_ > ffar:
                    continue
                if abs(dx_ * frx + dz_ * frz) - zc_ * fth > fkh:
                    continue
                if abs(dx_ * fux + dy_ * fuy + dz_ * fuz) - zc_ * ftv > fkv:
                    continue
            tint = WHITE if not b.exploded else rl.Color(70, 70, 70, 255)
            fd_ = getattr(b, "fade", 1.0)
            if fd_ < 1.0:                                  # a wreck / finished crew truck fading away
                tint = rl.Color(tint.r, tint.g, tint.b, max(0, int(255 * fd_)))
            if (b.empty and b.model is None and not b.dirty and not b.dents
                    and not b.exploded and b.door <= .01 and b.color >= 0 and not b.player_car):
                m = car_models.get((b.kind, b.color))
            else:
                m = self.car_model(b)
            if not (math.isfinite(b.pitch) and math.isfinite(b.roll)):     # a broken tilt would draw the car nowhere (only its shadow)
                b.pitch = b.roll = 0.0
            if b.player_car and (m is None or not math.isfinite(gy)) and t - self._vanish_t > 5.0:
                self._vanish_t = t
                self.log(f"[vanish] player car not drawn: model {m is not None} own {b.model is not None} dirty {b.dirty} "
                         f"kind {b.kind} colour {b.color} y {gy}")
            cars.append((bx_, by_, b.h, m, tint, gy, b.pitch, b.roll, b.kind, b.wheel,
                         b.color if b.model is None and b.color >= 0 and not b.exploded and b.door <= 0.01 else None,
                         id(b), b.vx * math.cos(b.h) + b.vy * math.sin(b.h), b.empty or b.exploded))
            if b.indicator and b.alive and not b.exploded:
                indicators[id(b)] = (b.indicator, b.trh)
            if b.door > 0.01:
                doors.append((b, gy))
            if b.kind in vehicles.RIGS:
                self._trailer(trailers, sh, b.kind, bx_, by_, b.h, b.trh if b.trh is not None else b.h, gy, b.pitch, b.roll, getattr(b, "tgz", None), getattr(b, "tpitch", None), getattr(b, "troll", None), id(b), b.color)
            elif b.kind == vehicles.ARTIC_BUS:
                bus_bends[id(b)] = math.remainder(b.trh - b.h, math.tau) if b.trh is not None else 0.0
                if id(b) != self._shadow_car:
                    sh.extend((*part, 80, gy, dims[b.kind][4], bx_, by_) for part in actors.parts(b))
            elif id(b) != self._shadow_car:
                d_ = dims[b.kind]
                sh.append((bx_, by_, b.h, d_[0] * 0.5, d_[1] * 0.5, 80,
                           actors._heli_floor(b, w) if b.kind in vehicles.FLY else gy, d_[4]))
        # peds
        peds = list(cooks)
        hero_shadow = None
        if (missions := getattr(sim, "missions", None)) is not None and missions.enabled:
            from missions.view import contact_meshes
            peds.extend(contact_meshes(missions, rect, t))
            for x, gy, z, h, *_ in peds:
                sh.append((x, z, h, 0.14, 0.24, 60, gy, 1.75))
        hose_crew = {id(c): c for j in getattr(getattr(sim, "services", None), "jobs", ())
                     if j.kind == "fire" and j.state == "work" for c in j.crew}
        far2 = 60.0 ** 2 if is_mirror else (90.0 ** 2 if self._ppm < 4.0 else (105.0 ** 2 if getattr(self, "_far_overview", False) else 1e18))
        mcx, mcz = (rect[0] + rect[2]) * 0.5, (rect[1] + rect[3]) * 0.5
        patients = {id(j.target): j for j in getattr(getattr(sim, "services", None), "jobs", ())
                    if j.kind == "amb" and j.state == "treat"}
        for p in sim.peds.list:
            patient = patients.get(id(p))
            if patient and rescueart.flash(patient):
                continue
            px_, py_ = p.x, p.y
            if not (rx0 < px_ < rx1 and ry0 < py_ < ry1):
                continue
            if (px_ - mcx) ** 2 + (py_ - mcz) ** 2 >= far2 and p.mode not in ("dead", "ko", "fight") and p.down_t <= 0.0:
                continue
            pg = p.gz if p.gz is not None else w.ground_y(px_, py_)
            if fr is not None:
                dx_, dy_, dz_ = px_ - fpx_, pg + 2.0 - fpy_, py_ - fpz_
                zc_ = dx_ * ffx + dy_ * ffy + dz_ * ffz
                if zc_ < -10.0 or zc_ > ffar:
                    continue
                if abs(dx_ * frx + dz_ * frz) - zc_ * fth > fkh:
                    continue
                if abs(dx_ * fux + dy_ * fuy + dz_ * fuz) - zc_ * ftv > fkv:
                    continue
            if True:
                if p.mode in ("dead", "air"):
                    frame, y = 2, p.hy
                elif p.mode == "ko" or p.down_t > 0.0:
                    frame, y = 2, 0.0
                elif p.mode == "fight":
                    if p.atk_t > 0:
                        k_ = min(3, int((1.0 - min(1.0, p.atk_t / 0.3)) * 4))
                        frame = (characterart.KICK_BASE if p.atk_kind == 5 else characterart.PUNCH_BASE) + k_
                    else:
                        frame = self._gait(p.arch, p.anim, True)
                    y = 0.0
                elif p.mode == "rage":
                    frame, y = (3 if int(p.anim) & 1 else 0), 0.0
                elif p.mode == "play":                             # kids: tap / kick pose, jump, standing, walking or running
                    if p.atk_t > 0:
                        k_ = min(3, int((1.0 - min(1.0, p.atk_t / 0.3)) * 4))
                        frame = (characterart.KICK_BASE if p.atk_kind == 5 else characterart.PUNCH_BASE) + k_
                    else:
                        frame = 16 if p.hy > 0 else 12 if not (p.vx or p.vy) else self._gait(p.arch, p.anim, p.traffic_run)
                    y = p.hy
                elif p.vault > 0.0 and p.vault_up:
                    rain_run = bool(getattr(sim.peds, "raining", False)) and (p.pid % 10) >= 8 and p.mode == "walk"
                    running = p.traffic_run or p.mode in ("flee", "brawl") or getattr(p, "vault_run", None) is not None or rain_run
                    frame, y = (17 if running and p.arch in characterart.DESIGNS else 16), p.hy
                elif p.vault > 0.0:
                    frame, y = 40 + (int(p.anim * 3.0) & 7), p.hy  # ducking under a big vehicle: crawling
                elif getattr(p, "roll_t", 0.0) > 0.0:
                    frame, y = 48 + min(7, int((1.0 - p.roll_t) * 8)), 0.0
                elif ((p.v < 0.1
                       or (p.mode in ("walk", "queue", "board", "alight") and p.vx * p.vx + p.vy * p.vy < 0.01)
                       or (p.mode == "queue" and getattr(p, "bus_role", "stand") == "stand"))
                      and p.mode not in ("flee", "brawl")):
                    frame, y = 12, 0.0                             # standing still: legs straight, arms down
                else:
                    rain_run = bool(getattr(sim.peds, "raining", False)) and (p.pid % 10) >= 8 and p.mode == "walk"
                    running = (p.traffic_run or p.mode in ("flee", "brawl")
                               or getattr(p, "vault_run", None) is not None or rain_run
                               or (p.mode == "guard" and p.v >= 4.8))
                    speed2 = p.vx * p.vx + p.vy * p.vy
                    slow = (not running) and (
                        (p.mode == "walk" and (speed2 < 2.9 or getattr(p, "roam_t", 0.0) > 0.0))
                        or (p.mode == "queue" and getattr(p, "bus_role", "stand") != "stand")
                        or (p.mode in ("guard", "crew") and p.v < 2.0))
                    frame, y = self._gait(p.arch, p.anim, running, slow), 0.0
                lean = 0.0
                if patient and patient.work_t > 6.85:
                    frame, y = rescueart.recovery(patient.work_t), 0.
                elif p.pose in civicmoves.CLIPS and p.arch in characterart.DESIGNS:
                    y += getattr(p,"platform",0.)
                    frame = civicmoves.frame(p.pose, getattr(p, "phase", p.anim % 1))
                elif getattr(p,"whip",0.) and p.pose=="spray":
                    frame = civicmoves.frame("flinch", p.whip)
                elif p.pose == "spray":                              # fire fighter: arms out holding the nozzle
                    frame = civicmoves.frame("jet", p.anim % 1) if p.arch in characterart.DESIGNS else 4
                elif p.pose == "work":                             # building site: hammering / shovelling, arms up and down
                    frame = 4 if int(p.anim * 2.4) & 1 else 12
                elif p.pose == "cpr":                              # medic kneeling over the patient, pumping the chest
                    frame = characterart.CPR_BASE + (int(p.anim * 3.4) & 1) if p.arch in characterart.DESIGNS else 4
                elif p.pose in ("defib", "zap"):                   # paddles on the chest: leaning in, then arms locked for the shock
                    frame = characterart.CPR_BASE + (3 if p.pose == "zap" else 2) if p.arch in characterart.DESIGNS else 4
                elif p.pose in ("sit", "sit_cross"):
                    frame, y = (14 if p.pose == "sit_cross" else 13), -0.42
                umb_id = (p.pid % 16) if (getattr(sim.peds, "raining", False) and (p.pid % 10) < 8
                                          and p.mode == "walk" and p.pose is None and p.down_t <= 0.0 and p.vault <= 0.0
                                          and p.arch not in vehicles.RIDERS) else -1
                if umb_id >= 0:
                    if characterart.WALK_BASE <= frame < characterart.WALK_BASE + characterart.GAIT_STEPS:
                        frame = characterart.UMB_WALK_BASE + (frame - characterart.WALK_BASE)
                    elif characterart.STROLL_BASE <= frame < characterart.STROLL_BASE + characterart.GAIT_STEPS:
                        frame = characterart.UMB_STROLL_BASE + (frame - characterart.STROLL_BASE)
                    elif characterart.RUN_BASE <= frame < characterart.RUN_BASE + characterart.GAIT_STEPS:
                        frame = characterart.UMB_RUN_BASE + (frame - characterart.RUN_BASE)
                    elif 20 <= frame <= 27:
                        frame = 100 + (frame - 20)
                    elif 30 <= frame <= 37:
                        frame = 110 + (frame - 30)
                    elif frame == 12:
                        frame = characterart.UMB_IDLE
                    elif frame in (16, 17):
                        frame = characterart.UMB_JUMP
                if p.pose in ("compress", "pads", "clear", "reach"):
                    pg = max(pg, w.ground_y(px_,py_), w.ground_y(px_-.38*math.cos(p.h),py_-.38*math.sin(p.h)))
                face = p.h
                if getattr(p,"protest",0.) > getattr(getattr(sim,"reactions",None),"now",0.) and p.pose!="reach":
                    face = math.atan2(p.offender.y-p.y,p.offender.x-p.x)
                    frame = civicmoves.frame("argue",sim.sim_t%1)
                if p.pose=="oro":
                    y += .068*max(0.,math.sin(math.tau*p.phase))
                if p.pose=="drench":
                    y += .22*math.sin(math.pi*p.phase)
                peds.append((px_, y + pg, py_, face + p.spin, p.arch, p.shirt, frame, p.skin, lean, pg,
                             None, hose_crew.get(id(p)), umb_id, None, id(p)))
                if p.mode not in ("dead", "ko") and p.down_t <= 0.0:
                    sh.append((px_, py_, p.h, 0.14, 0.24, 60, pg, 1.75))
        high_alt = getattr(self, "_high_alt", False)
        neighbourhood = getattr(sim, "neighbourhood", None) if not high_alt and getattr(self,"indoor",None) is None else None
        if neighbourhood and neighbourhood.balcony:
            up = neighbourhood.balcony
            if self._in(up.base[0],up.base[1],rect,3.,up.base[2]):
                up.actors(peds)
        if not high_alt and getattr(w, "market_rows", None) and getattr(self, "indoor", None) is None:
            import markets
            markets.crowd(self, rect, sim.clock.hour, sim.sim_t, peds, sh)
        dogs = None if (is_mirror or high_alt) else getattr(sim, "dogs", None)
        if dogs is not None:                                           # stray dogs: small, so culled early when zoomed out
            for d in dogs.live:
                if self._in(d.x, d.y, rect) and (d.x - mcx) ** 2 + (d.y - mcz) ** 2 < min(far2, 45.0 ** 2):
                    dm = self.dog_model(d.coat, dogs.frame(d, t))
                    if dm is not None:
                        dg = d.gz if d.gz is not None else w.ground_y(d.x, d.y)
                        self._animal(dm,('dog',id(d)),d.x,dg,d.y,d.h,1.3)           # a bit bigger than life: cute and readable from above
                        sh.append((d.x, d.y, d.h, 0.4 if d.pose != "sleep" else 0.32, 0.22, 55, dg, 0.55 if d.pose != "sleep" else 0.25))
        birds = None if (is_mirror or high_alt) else getattr(sim, "birds", None)
        if birds is not None:                                          # ducks, pigeons, crows: tiny, culled early
            for b in birds.live:
                if self._in(b.x, b.y, rect) and (b.x - mcx) ** 2 + (b.y - mcz) ** 2 < min(far2, 45.0 ** 2):
                    bm = self.bird_model(b.art, birds.frame(b))
                    if bm is not None:
                        sc = 1.9 * birdart.SIZE[b.art]
                        self._animal(bm,('bird',id(b)),b.x,b.z,b.y,b.h,sc)
                        if b.state not in ("fly", "land"):
                            sh.append((b.x, b.y, b.h, 0.25 * sc, 0.15 * sc, 50, b.z, 0.2 * sc))
        cb = sim.car
        if sim.mode == "car" and cb is not None and cb.kind in vehicles.BIKES and getattr(sim, "riding", None) is None:
            gy = cb.az if cb.az is not None else w.ground_y(cb.x, cb.y)       # you, sitting on (or standing on) the two-wheeler
            susp = getattr(cb, "susp", None)
            pitch, roll = cb.pitch + getattr(susp, "p", 0.), cb.roll + getattr(susp, "r", 0.)
            kind = vehicles.EXTRA[cb.kind]
            frame = 12 if kind == "kick" else 13
            if kind == "bike":
                frame = characterart.PEDAL_BASE + int(getattr(cb, "crank", 0.) * characterart.PEDAL_STEPS)
            # Rotate the saddle/deck offset around the same pivot as the vehicle.
            m = _rigid_mat(cb.x, gy + getattr(susp, "z", 0.), cb.y, cb.h, pitch, roll)
            anchor = rl.vector3_transform(rl.Vector3(0, .2, 0) if kind == "kick" else rl.Vector3(-.3, 0, 0), m)
            peds.append((anchor.x, anchor.y, anchor.z, cb.h, 100 + getattr(sim, "lik", 0), 0, frame, 3,
                         pitch, gy, None, None, -1, None, ("rider",id(cb)), roll))
        for peer, rp in getattr(sim, "remote_foot", {}).items():            # other players on foot (multiplayer)
            if self._in(rp["x"], rp["y"], rect):
                rp_arch = 100 + rp["lik"]
                fr = rp["frame"] if rp["frame"] is not None else self._gait(rp_arch, rp["anim"], rp["run"])
                gy = rp["z"] or w.ground_y(rp["x"], rp["y"])
                weapon = rp.get("weapon")
                w_held = weapon if weapon in weaponart.BOXES and fr != 2 else None
                if w_held in ("pistol", "revolver", "uzi", "smg", "shotgun", "kalash", "zolja") and fr != 2 and not (48 <= fr <= 55):
                    step8 = int(rp["anim"] * 8 / gait_cycle(rp_arch, rp["run"])) & 7
                    if w_held == "zolja":
                        fr = characterart.RPG_FIRE_BASE if fr == 4 else ((characterart.RPG_RUN_BASE if rp["run"] else characterart.RPG_WALK_BASE) + step8 if rp["frame"] is None else characterart.RPG_IDLE)
                    elif w_held in ("shotgun", "kalash"):
                        fr = characterart.GUN2_FIRE_BASE if fr == 4 else ((characterart.GUN2_RUN_BASE if rp["run"] else characterart.GUN2_WALK_BASE) + step8 if rp["frame"] is None else characterart.GUN2_IDLE)
                    else:
                        fr = characterart.GUN1_FIRE_BASE if fr == 4 else ((characterart.GUN1_RUN_BASE if rp["run"] else characterart.GUN1_WALK_BASE) + step8 if rp["frame"] is None else characterart.GUN1_IDLE)
                elif fr == 4 and w_held == "machete":
                    fr = characterart.SLASH_BASE + 3
                elif fr == 4 and w_held == "cutters":
                    fr = characterart.SNIP_BASE + 2
                rp_umb = (rp["lik"] % 16) if (getattr(sim.peds, "raining", False) and w_held is None and fr != 2 and not (48 <= fr <= 55)) else -1
                if rp_umb >= 0:
                    if characterart.WALK_BASE <= fr < characterart.WALK_BASE + characterart.GAIT_STEPS:
                        fr = characterart.UMB_WALK_BASE + (fr - characterart.WALK_BASE)
                    elif characterart.RUN_BASE <= fr < characterart.RUN_BASE + characterart.GAIT_STEPS:
                        fr = characterart.UMB_RUN_BASE + (fr - characterart.RUN_BASE)
                    elif fr == 12:
                        fr = characterart.UMB_IDLE
                    elif fr in (16, 17):
                        fr = characterart.UMB_JUMP
                peds.append((rp["x"], gy, rp["y"], rp["h"], rp_arch, 0, fr, 3, 0.0, gy, w_held, None, rp_umb, None, ("remote",peer)))
                sh.append((rp["x"], rp["y"], rp["h"], 0.14, 0.24, 60, gy, 1.75))
        wk = sim.walker
        mowing = getattr(sim, "mowing", None)
        hero_patient = patients.get(id(wk))
        if (sim.mode == "foot" and wk is not None and not getattr(wk, "hidden", False) and not getattr(sim,"fishing",None)
                and not (mowing and mowing.active) and not (hero_patient and rescueart.flash(hero_patient))):
            hero_id = 100 + getattr(sim, "lik", 0)
            running = getattr(wk, "run_anim", False)
            if wk.speed > 6.5 or wk.esc_on or wk.stair:
                running = True
            elif wk.speed < 5.3 and not wk.esc_on and not wk.stair:
                running = False
            wk.run_anim = running
            frame = self._gait(hero_id, wk.anim, running) if wk.moving else 12
            weapon = (wk.weapon if wk.health > 0 and wk.weapon in weaponart.BOXES
                      and (wk.weapon in actors.MELEE or wk.ammo > 0) else None)
            if weapon in ("pistol", "revolver", "uzi", "smg", "shotgun", "kalash", "zolja"):
                step8 = (int(wk.anim * 8 / gait_cycle(hero_id, running)) & 7)
                if weapon == "zolja":
                    if wk.atk_t > 0:
                        frame = characterart.RPG_FIRE_BASE + min(3, int((1.0 - min(1.0, wk.atk_t / 0.2)) * 4))
                    elif wk.moving:
                        frame = (characterart.RPG_RUN_BASE if running else characterart.RPG_WALK_BASE) + step8
                    else:
                        frame = characterart.RPG_IDLE
                elif weapon in ("shotgun", "kalash"):
                    if wk.atk_t > 0:
                        frame = characterart.GUN2_FIRE_BASE + min(3, int((1.0 - min(1.0, wk.atk_t / 0.2)) * 4))
                    elif wk.moving:
                        frame = (characterart.GUN2_RUN_BASE if running else characterart.GUN2_WALK_BASE) + step8
                    else:
                        frame = characterart.GUN2_IDLE
                else:
                    if wk.atk_t > 0:
                        frame = characterart.GUN1_FIRE_BASE + min(3, int((1.0 - min(1.0, wk.atk_t / 0.2)) * 4))
                    elif wk.moving:
                        frame = (characterart.GUN1_RUN_BASE if running else characterart.GUN1_WALK_BASE) + step8
                    else:
                        frame = characterart.GUN1_IDLE
            elif wk.atk_t > 0:
                if weapon in actors.SWINGERS:
                    frame = 60 + min(7, int((1.0 - min(1.0, wk.atk_t / actors.SWING_T)) * 8))
                elif weapon == "machete":
                    frame = characterart.SLASH_BASE + min(7, int((1.0 - min(1.0, wk.atk_t / actors.SWING_T)) * 8))
                elif weapon == "cutters":
                    frame = characterart.SNIP_BASE + min(3, int((1.0 - min(1.0, wk.atk_t / actors.SWING_T)) * 4))
                elif wk.atk_kind == 5:
                    frame = characterart.KICK_BASE + min(3, int((1.0 - min(1.0, wk.atk_t / 0.3)) * 4))
                else:
                    dur = actors.SWING_T if weapon == "knuckles" else 0.3
                    frame = characterart.PUNCH_BASE + min(3, int((1.0 - min(1.0, wk.atk_t / dur)) * 4))
            if getattr(wk, "clip_t", 0.) > 0.:                 # throwing a coin, bending for one (wishes.py)
                frame = civicmoves.frame(wk.clip, 1.-wk.clip_t/.5)
            if wk.roll_t > 0.0:
                frame = 48 + min(7, int((1.0 - wk.roll_t) * 8))
            if wk.z > 0.35 or getattr(wk, "vz", 0.0) > 1.0:   # a real jump / fall, not a step off a kerb or a slope
                frame = 16                                 # jumping: upright, arms up, knees tucked
            if wk.duck_t > 0.0:
                frame = 40 + (int(wk.anim * 3.0) & 7)      # crawling under a big vehicle: face down, limbs animated
            if wk.health <= 0:
                frame = 2
            bp_ = sim.compounds.busted_pose() if getattr(sim, "compounds", None) is not None else 0
            if bp_:
                frame = (3 if bp_ == 1 else 80 + int(wk.anim * 2.0) % 8
                         if sim.compounds.bust.get("walking") else 88)
            hero_umb = (getattr(sim, "lik", 0) % 16) if ((getattr(sim.peds, "raining", False) or getattr(wk, "umbrella", False)) and wk.health > 0
                                                         and weapon is None and wk.duck_t <= 0.0 and wk.roll_t <= 0.0
                                                         and not bp_ and wk.atk_t <= 0.0) else -1
            if hero_umb >= 0:
                if characterart.WALK_BASE <= frame < characterart.WALK_BASE + characterart.GAIT_STEPS:
                    frame = characterart.UMB_WALK_BASE + (frame - characterart.WALK_BASE)
                elif characterart.RUN_BASE <= frame < characterart.RUN_BASE + characterart.GAIT_STEPS:
                    frame = characterart.UMB_RUN_BASE + (frame - characterart.RUN_BASE)
                elif frame == 12:
                    frame = characterart.UMB_IDLE
                elif frame in (16, 17):
                    frame = characterart.UMB_JUMP
            if bp_ == 2:
                gyc_ = wk.az if wk.az is not None else w.ground_y(wk.x, wk.y)
                bx_, by_ = wk.x - math.cos(wk.h) * 0.2, wk.y - math.sin(wk.h) * 0.2
                for s_ in (-0.07, 0.07):
                    rl.draw_cube(V3(bx_ - math.sin(wk.h) * s_, gyc_ + 0.86, by_ + math.cos(wk.h) * s_), 0.07, 0.07, 0.07, rl.Color(200, 202, 210, 255))
            if wk.hurt_t > 0 and int(t * 20) & 1 and wk.health > 0:
                pass                                       # flicker while hurt
            else:
                feet = wk.az if wk.az is not None else w.ground_y(wk.x, wk.y)
                carried = (sim.missions.carried_item()
                           if getattr(sim, "missions", None) is not None and wk.health > 0
                           and wk.duck_t <= 0.0 and wk.roll_t <= 0.0 and not bp_ else None)
                ground = feet - wk.z if wk.az is not None else feet
                if hero_patient and hero_patient.work_t > 6.85:
                    frame = rescueart.recovery(hero_patient.work_t)
                peds.append((wk.x, feet, wk.y, wk.h, hero_id, 0, frame, 3, 0.0,
                             ground, weapon, None, hero_umb, carried, id(wk)))
                if self._near(wk.x, wk.y):
                    hero_shadow = peds[-1]
                elif frame != 2:
                    sh.append((wk.x, wk.y, wk.h, 0.14, 0.24, 70 if wk.z < 0.1 else 40, ground, 1.75 + wk.z))
        if not is_mirror:
            kgrid = getattr(self, "_kiosk_grid", None)
            if kgrid is None and sim.kiosks:
                kgrid = {}
                for kx, kz, kh in sim.kiosks:
                    kgrid.setdefault((int(kx // 160), int(kz // 160)), []).append((kx, w.ground_y(kx, kz), kz, kh))
                self._kiosk_grid = kgrid
            if kgrid:
                for gcx in range(int((rx0) // 160), int((rx1) // 160) + 1):
                    for gcy in range(int((ry0) // 160), int((ry1) // 160) + 1):
                        for kx, kgy, kz, kh in kgrid.get((gcx, gcy), ()):
                            if rx0 < kx < rx1 and ry0 < kz < ry1 and self._in(kx, kz, rect, gy=kgy):
                                self._kiosk(kx, kgy, kz, kh)
        if AUDIT3D and self._frames % 30 == 0:
            self._audit3d(cars, trailers, peds)
        if not is_mirror:
            self.footprints = sh                                     # what can stand in the player's headlights (Night._beam_occluders)
        if self.shadows and not is_mirror and gl3d._sun_state.get("farRadius", 0.0) <= 0.0:
            self._shadow_batch(sh, dark)
        motion_obj = None if is_mirror else getattr(self, "motion", None)
        if motion_obj is not None:
            motion_obj.begin_pass()
        try:
            self._draw_vehicle_models(sim, cars, trailers, indicators, bus_bends, doors)
            self._draw_ped_models(peds, hero_shadow)
        finally:
            if motion_obj is not None:
                motion_obj.end_pass()
        for player in (sim.mp_view or {}).get("players", ()):
            x, y = player["x"], player["y"]
            if self._in(x, y, rect):
                z = player["z"] or w.ground_y(x, y)
                size = 3.2 if player["foot"] else 6.5
                self._draw_glows(cam, [(V3(x, z + 0.9, y), size)], player["color"])
        if not is_mirror:
            # Bus-stop benches at visible stops so seated waiters sit on a real bench (spatial-gridded & precomputed once)
            tr_ = getattr(sim, "transit", None)
            if tr_ is not None and getattr(tr_, "stops", None):
                bgrid = getattr(self, "_bench_grid", None)
                if bgrid is None:
                    bgrid = {}
                    for st in tr_.stops:
                        sx_, sy_ = st[0], st[1]
                        bgy = w.level(sx_, sy_, -1e9)
                        tx_, ty_ = st[2], st[3]
                        rdx_, rdy_ = st[4] - sx_, st[5] - sy_
                        rdl_ = math.hypot(rdx_, rdy_) or 1.0
                        nx_, ny_ = -(rdx_ / rdl_) * 0.22, -(rdy_ / rdl_) * 0.22
                        entry = (
                            sx_, sy_, bgy,
                            V3(sx_ - tx_ * 1.15, bgy + 0.44, sy_ - ty_ * 1.15),
                            V3(sx_ + tx_ * 1.15, bgy + 0.44, sy_ + ty_ * 1.15),
                            V3(sx_ - tx_ * 1.15 + nx_, bgy + 0.78, sy_ - ty_ * 1.15 + ny_),
                            V3(sx_ + tx_ * 1.15 + nx_, bgy + 0.78, sy_ + ty_ * 1.15 + ny_),
                            V3(sx_ - tx_ * 0.9, bgy, sy_ - ty_ * 0.9),
                            V3(sx_ - tx_ * 0.9, bgy + 0.44, sy_ - ty_ * 0.9),
                            V3(sx_ + tx_ * 0.9, bgy, sy_ + ty_ * 0.9),
                            V3(sx_ + tx_ * 0.9, bgy + 0.44, sy_ + ty_ * 0.9),
                        )
                        bgrid.setdefault((int(sx_ // 160), int(sy_ // 160)), []).append(entry)
                    self._bench_grid = bgrid
                b_wood = rl.Color(126, 86, 52, 255)
                b_leg = rl.Color(48, 52, 58, 255)
                bx0, by0 = max(rx0, mcx - 130.0), max(ry0, mcz - 130.0)
                bx1, by1 = min(rx1, mcx + 130.0), min(ry1, mcz + 130.0)
                for gcx in range(int(bx0 // 160), int(bx1 // 160) + 1):
                    for gcy in range(int(by0 // 160), int(by1 // 160) + 1):
                        for sx_, sy_, bgy, p0, p1, bp0, bp1, l0a, l0b, l1a, l1b in bgrid.get((gcx, gcy), ()):
                            if not (bx0 < sx_ < bx1 and by0 < sy_ < by1):
                                continue
                            if (sx_ - mcx) ** 2 + (sy_ - mcz) ** 2 > 130.0 ** 2:
                                continue
                            if not self._in(sx_, sy_, rect, gy=bgy):
                                continue
                            rl.draw_cylinder_ex(p0, p1, 0.16, 0.16, 4, b_wood)
                            rl.draw_cylinder_ex(bp0, bp1, 0.10, 0.10, 4, b_wood)
                            rl.draw_cylinder_ex(l0a, l0b, 0.05, 0.05, 4, b_leg)
                            rl.draw_cylinder_ex(l1a, l1b, 0.05, 0.05, 4, b_leg)
            bb = getattr(w, "billboards", None)
            if bb is not None:
                bb.draw(rect, mcx, mcz, t, getattr(getattr(sim, "clock", None), "dark", 0.0), self.frustum)
        if not is_mirror and getattr(sim, "garbage", None):
            sim.garbage.tools(rl, V3, getattr(self, "_service_grips", {}), sim.clock.dark)
        if tow is not None and not is_mirror:
            tow.draw(rl, self._service_grips)
        if not is_mirror and getattr(sim, "crews", None):
            for cv in sim.crews.convoys:
                for p, role, *_ in cv.workers:
                    grip = self._service_grips.get(id(p))
                    if not grip:
                        continue
                    x, y, z = grip[0]
                    if p.pose == "flag":
                        rl.draw_cylinder_ex(V3(x,y,z),V3(x,y+.39,z),.023,.022,6,rl.DARKGRAY)
                        rl.draw_cylinder_ex(V3(x,y+.22,z),V3(x,y+.53,z),.041,.041,8,rl.ORANGE)
                    elif p.pose == "reach" and getattr(p, "carry_cone", False):
                        x, y, z = grip[-1]
                        rl.rl_begin(rl.RL_TRIANGLES)
                        sim.crews._cone(rl, x, max(p.gz,y-.18), z)
                        rl.rl_end()
        if neighbourhood and not is_mirror:
            neighbourhood.draw(rl,self._service_grips)
        if not is_mirror and hasattr(sim,"reactions"):
            sim.reactions.draw(rl,sim,self._service_grips)
        self._service_hoses(sim, rect)
        self._service_defibrillators(sim, rect)
        for f in sim.chaos.fly:                                      # punched / blasted props tumbling then fading after 30 s
            if self._in(f[0], f[1], rect):
                alpha = max(1, min(255, int(255 * min(1.0, f[11] / 4.0))))
                rl.rl_push_matrix()
                rl.rl_translatef(f[0], f[2], f[1])
                rl.rl_rotatef(f[6], 0.6, 0.3, 0.74)
                rl.draw_cube(V3(0, 0, 0), f[8], f[9], f[8], rl.Color(f[10][0], f[10][1], f[10][2], alpha))
                rl.rl_pop_matrix()

        # the player's marker shines through the bridge deck when they are underneath it
        if sim.mode == "foot" and sim.walker is not None and sim.walker.az is not None:
            mx, mz, maz = sim.walker.x, sim.walker.y, sim.walker.az
        elif sim.mode == "car" and sim.car is not None and sim.car is not self._hidden_car and sim.car.az is not None:
            mx, mz, maz = sim.car.x, sim.car.y, sim.car.az
        else:
            return
        dk = w.deck_h(mx, mz)
        if dk is not None and maz < dk - 0.7:
            rl.rl_draw_render_batch_active()
            rl.rl_disable_depth_test()
            rl.draw_cylinder(V3(mx, maz + 0.1, mz), 0.9, 0.9, 0.04, 20, rl.Color(255, 220, 60, 120))
            rl.draw_circle_3d(V3(mx, maz + 0.16, mz), 1.2, V3(1, 0, 0), 90.0, rl.Color(255, 240, 120, 255))
            rl.rl_draw_render_batch_active()
            rl.rl_enable_depth_test()

    def _service_hoses(self, sim, rect):
        """A fire engine feeds one thick main hose that splits near the fire into a branch for each firefighter."""
        w = self.w
        for j in sim.services.jobs:
            b = j.body
            if j.kind != "fire" or j.state != "work" or b is None or not j.crew:
                continue
            tgt = j.target
            if max(rect[0], min(b.x, tgt.x)) > min(rect[2], max(b.x, tgt.x)) + 8.0 or \
                    max(rect[1], min(b.y, tgt.y)) > min(rect[3], max(b.y, tgt.y)) + 8.0:
                continue
            start = (b.x - math.cos(b.h) * vehicles.DIMS[b.kind][0] * 0.38,
                     b.y - math.sin(b.h) * vehicles.DIMS[b.kind][0] * 0.38)

            truck_y = b.az if b.az is not None else w.ground_y(*start)

            def hose(a, z, height_a, height_z, rad):
                """A ribbed hose following the crew with a shallow side-to-side lay."""
                x0, y0 = a
                x1, y1 = z
                length = math.hypot(x1 - x0, y1 - y0) or 1.0
                n = max(2, int(length / 0.55))
                nx, ny = -(y1 - y0) / length, (x1 - x0) / length
                prev = None
                prev_rad = rad
                for k in range(n + 1):
                    u = k / n
                    wave = math.sin(k * math.pi * 0.5) * 0.035 if k < n else 0.
                    x = x0 + (x1 - x0) * u + nx * wave
                    z_ = y0 + (y1 - y0) * u + ny * wave
                    ground = w.level(x, z_, height_a + (height_z - height_a) * u)
                    lift = max(0., 1-(1-u)*length/1.35)
                    point = V3(x, (ground+rad)*(1-lift)+height_z*lift, z_)
                    if prev is not None:
                        rib = k % 4 == 0
                        curr_rad = rad * (1.18 if rib else 0.94)
                        col = rl.Color(150, 34, 32, 255) if rib else rl.Color(196, 52, 38, 255)
                        rl.draw_cylinder_ex(prev, point, prev_rad, curr_rad, 8, col)
                        prev_rad = curr_rad
                    prev = point
                return prev

            crew = [c for c in j.crew]
            split = (sum(c.x for c in crew) / len(crew), sum(c.y for c in crew) / len(crew))
            split_y = w.level(split[0], split[1], truck_y)
            hose(start, split, truck_y, split_y, 0.13)            # main line ends at the live centre of the crew
            rl.draw_sphere(V3(split[0], split_y + 0.16, split[1]), 0.18, rl.Color(214, 170, 60, 255))
            for c in crew:
                worker_y = c.gz if c.gz is not None else w.level(c.x, c.y, split_y)
                hand = self._hose_hands.get(id(c))
                angle = streetreactions.spray_angle(c)
                end = (hand[0]-.11*math.cos(angle), hand[2]-.11*math.sin(angle)) if hand is not None else (c.x + math.cos(c.h) * 0.4, c.y + math.sin(c.h) * 0.4)
                hose(split, end, split_y, hand[1] if hand is not None else worker_y + 0.65, .044+.014*min(1., j.spray_t*2))

    def _service_defibrillators(self, sim, rect):
        for j in sim.services.jobs:
            if j.kind == "amb" and j.state == "treat" and self._in(j.target.x, j.target.y, rect):
                rescueart.draw(rl, sim, j, getattr(self, "_service_grips", {}))

    def _draw_vehicle_models(self, sim, cars, trailers, indicators, bus_bends, doors):
        cam = self._cam
        fr = self.frustum
        now_ = time.perf_counter()
        sdt_ = min(0.1, now_ - getattr(self, "_spin_t", now_))
        self._spin_t = now_
        spin_ = getattr(self, "_spin", None)
        if spin_ is None or len(spin_) > 800:
            spin_ = self._spin = {}
        if trailers:
            if self.trailer_m is None:
                self.trailer_m = {}
            for x, z, h, gy, pitch, roll, tkey, kind, color in trailers:
                if kind not in self.trailer_m:
                    self.trailer_m[kind] = gl3d.trailer_axles(kind)
                if kind == vehicles.TRACTOR and getattr(sim, "garbage", None):
                    load = sim.garbage.mess.loads.get(tkey)
                    color = -(load[4]//4) if load else 0
                tm = self.trailer_m.get((kind, color))
                if tm is None:
                    fb = self.trailer_m.get((kind, 0))
                    if fb is not None and modelpool._EX is not None:
                        self._want_model(("trailer", kind, color), ("trailer", kind, color))
                        tm = fb
                    else:
                        tm = self.trailer_m[kind, color] = gl3d.trailer_model(kind, color)
                (tax, trr, twm) = self.trailer_m[kind]
                old = _keep(tm.transform)
                tm.transform = rl.matrix_multiply(rl.matrix_multiply(rl.matrix_multiply(rl.matrix_rotate_x(roll), rl.matrix_rotate_z(pitch)),
                                                                     rl.matrix_rotate_y(-h)), rl.matrix_translate(x, gy, z))
                self._moving_part(tm,tm.transform,WHITE,("trailer",tkey))
                if tkey == self._shadow_car:
                    self._proj_shadow(tm, tm.transform, gy, 70)
                Mt, old_w = tm.transform, _keep(twm.transform)
                for axx in tax:                              # trailer wheels roll with the tractor's
                    twm.transform = rl.matrix_multiply(rl.matrix_multiply(rl.matrix_rotate_z(-spin_.get(tkey, 0.0)), rl.matrix_translate(axx, trr, 0.0)), Mt)
                    self._moving_part(twm,twm.transform,WHITE,("axle",tkey,axx))
                twm.transform = old_w[0]
                tm.transform = old[0]
        wheels = Batch()

        def wheel(model, transform, tint):
            # Keep the instanced path for sub-pixel wheel motion in the distance.
            if band:
                gl3d.lod_band(model, band)
                try:
                    if getattr(self, "motion", None):
                        self._moving_part(model, transform, tint, ("wheel", ckey, axle, sd))
                    else:
                        draw_mesh(model.meshes[0], model.materials[0], transform)
                finally:
                    gl3d.lod_band(model)
            elif track_wheels and tint == WHITE and model.meshCount == 1:
                self._moving_part(model,transform,tint,("wheel",ckey,axle,sd))
            else:
                wheels.add(model,transform,tint)
        blink_start, this_blink, indicator_glows = getattr(self, "_indicator_blinks", {}), {}, []
        draw_mesh = RL.DrawMesh
        dims = vehicles.DIMS
        rigid_mat = _rigid_mat
        fly_set = vehicles.FLY
        skip_lod = vehicles.BIKES | fly_set
        artic_bus = vehicles.ARTIC_BUS
        is_mirror = getattr(self, "_mirror", False)
        has_fr = fr is not None
        if has_fr:
            fpx, fpy, fpz = fr.p
            lod_fpx = fr.lod_fpx
            near_scale, far_scale = lod_fpx / self.LOD_PX, lod_fpx / self.HIGH_PX
        batch = None
        if has_fr and not is_mirror and getattr(self, "motion", None) and gl3d._gloss.get("batch", -1) >= 0:
            from renderer_v2.traffic_batch import TrafficBatch, paint
            batch = TrafficBatch(self.motion)
        car_lods_get, car_highs_get = self.car_lods.get, self.car_highs.get
        susp_car = sim.car if sim.mode == "car" and sim.car is not None and getattr(sim.car, "susp", None) is not None else None
        susp_key = id(susp_car) if susp_car is not None else 0
        susp_obj = susp_car.susp if susp_car is not None else None
        bikes_set = vehicles.BIKES
        for x, z, h, m, tint, gy, pitch, roll, kind, ang, col, ckey, cspd, empty in cars:
            # Select the distance tier before queuing a paint variant for traffic.
            distant = False
            band = coarse = None
            if col is not None and has_fr and kind != artic_bus and kind not in skip_lod and ckey != susp_key:
                length = dims[kind][0]
                distance = fr.depth(x, gy, z)
                near, far = length * near_scale, length * far_scale
                # Allow room for the entire vehicle plus the feather at either end.
                margin = length * 1.4
                tier = 2 if is_mirror or distance > far + margin else int(distance > near + margin)
                if tier < 2 and tint == WHITE and col >= 0:
                    radius = far if tier else near
                    if abs(distance-radius) <= margin:
                        distinct = carmesh.differs(vehicles.IDS[kind], "high", "medium")
                        if not tier or distinct:
                            high_next = not tier and distinct
                            lookup = car_highs_get if high_next else car_lods_get
                            coarse = lookup((kind, col)) or lookup((kind, 0))
                            if coarse is None:
                                coarse = self.car_lod(kind, 0, high_next)
                            if coarse is not None:
                                # The shader sweeps a radial band. Centre it at the same projected switch.
                                radial = math.dist(fr.p, (x, gy, z))
                                band = (fr.p, radial + radius - distance, margin, 1.)
                if tier:
                    high = tier == 1 and carmesh.differs(vehicles.IDS[kind], "high", "medium")
                    lods_get = car_highs_get if high else car_lods_get
                    # Beyond plate-reading range use the resident default shape.
                    if (batch and not band and col >= 0 and tint == WHITE and ckey not in indicators
                            and (x-fpx)**2 + (z-fpz)**2 > 30**2):
                        shared = lods_get((kind, 0)) or car_lods_get((kind, 0))
                        style = paint(kind, col, empty)
                        if shared is not None and style and shared.materials[0].shader.id == gl3d._gloss["sh"].id:
                            batch.add(shared, rigid_mat(x, gy, z, h, pitch, roll), ("car", ckey), style)
                            continue
                    ml = lods_get((kind, col))
                    if ml is None:
                        ml = self.car_lod(kind, col, high)
                    elif high and len(self.car_highs) > int(self._CAR_CACHE_MAX * 0.75):
                        self.car_highs.move_to_end((kind, col))
                    elif not high and len(self.car_lods) > int(self._CAR_CACHE_MAX * 0.75):
                        self.car_lods.move_to_end((kind, col))
                    if ml is None:                       # the neighbouring level until this one is made, else the shared body
                        ml = (car_lods_get if high else car_highs_get)((kind, col))
                    if ml is None and (m is None or m is self.car_models.get((kind, 0))):
                        ml = lods_get((kind, 0)) or car_lods_get((kind, 0))
                    if ml is not None:                       # small on screen: one model, front wheels straight
                        m, distant = ml, True
            if m is None and col is not None:
                m = self.ai_model(kind, col)
            if m is None:
                continue
            if ckey == susp_key:
                M_w = rigid_mat(x, gy, z, h, pitch, roll + susp_obj.r if kind in bikes_set else roll)
                M = rigid_mat(x, gy + susp_obj.z, z, h, pitch + susp_obj.p, roll + susp_obj.r)
            else:
                M = M_w = rigid_mat(x, gy, z, h, pitch, roll)
            hf_ = None
            if kind in fly_set:                             # helicopter: the shadow falls on the ground or roof below it
                hb_ = next((b_ for b_ in sim.bodies if id(b_) == ckey), None)
                hf_ = self.w.ground_y(x, z)
                rt_ = actors._bld_top(self.w, x, z)
                if rt_ is not None and rt_ <= gy + 0.7:
                    hf_ = max(hf_, rt_)
            if ckey == self._shadow_car and gl3d._sun_state.get("farRadius", 0.0) <= 0.0:
                self._proj_shadow(m, M, hf_ if hf_ is not None else gy, int(75 * tint.a / 255))
            rear_basis = M
            if kind == artic_bus:
                rear_basis = self._bus_rear(M, bus_bends[ckey], gy, tint, ckey == self._shadow_car, ckey)
            if (not is_mirror) and ckey in indicators:
                side, rear_heading = indicators[ckey]
                old_side, start = blink_start.get(ckey, (side, now_))
                start = now_ if old_side != side else start
                this_blink[ckey] = side, start
                if (now_ - start) % 0.72 < 0.39:
                    length = gl3d.visual_dims(kind)[0]
                    nose, bumper = length * 0.5, -length * 0.5
                    if kind in vehicles.RIGS:
                        r_ = vehicles.RIGS[kind]
                        hinge = r_.hitch
                        offset = (h if rear_heading is None else rear_heading) - h
                        rear_basis = rl.matrix_multiply(rl.matrix_multiply(
                            rl.matrix_multiply(rl.matrix_translate(-hinge, 0, 0), rl.matrix_rotate_y(-offset)),
                            rl.matrix_translate(hinge, 0, 0)), M)
                        nose = r_.body + r_.body_half
                        bumper = hinge - r_.length
                    front, tail = gl3d.indicator_mounts(kind)
                    for lamp in ((-1, 1) if side == 2 else (side,)):
                        self._indicator_lens(cam, M, front, lamp, 1, indicator_glows, nose)
                        self._indicator_lens(cam, rear_basis, tail, lamp, -1, indicator_glows, bumper)
            if band and (m is coarse or m.meshCount != 1 or coarse.meshCount != 1):
                band = None
            if band:
                paint_override = gl3d.pending_paint(coarse, kind, col) if col and coarse is not lookup((kind, col)) else None
                spec = coarse.materials[0].maps[rl.MATERIAL_MAP_SPECULAR].color
                old_alpha = spec.a
                if empty:
                    spec.a = 0
                gl3d.lod_band(coarse, band, -1.)
                try:
                    if getattr(self, "motion", None):
                        self.motion.draw(coarse.meshes[0], coarse.materials[0], M, ("lod", ckey), (kind, tier, empty))
                    else:
                        draw_mesh(coarse.meshes[0], coarse.materials[0], M)
                finally:
                    gl3d.lod_band(coarse)
                    spec.a = old_alpha
                    if paint_override is not None:
                        gl3d.clear_pending_paint(paint_override)
            # Until the colour-specific mesh is uploaded, the resident body
            # still needs the assigned paint, including on indicator frames.
            pending = None
            if (col is not None and col > 0
                    and any(m is shared for shared in (self.car_models.get((kind, 0)), car_lods_get((kind, 0)), car_highs_get((kind, 0))))):
                pending = gl3d.pending_paint(m, kind, col)
            if empty:
                specular = m.materials[0].maps[rl.MATERIAL_MAP_SPECULAR].color
                alpha = specular.a
                specular.a = 0
            cham2_on = False
            if col is not None and col < 0:
                import carpaint
                c2 = carpaint.player_cham_rgb2()
                if c2 is not None:
                    gl3d.set_cham_color2(c2)
                    cham2_on = True
            if band:
                gl3d.lod_band(m, band)
            try:
                if m.meshCount == 1 and tint == WHITE:
                    if not is_mirror and getattr(self, "motion", None) is not None:
                        self.motion.draw(m.meshes[0], m.materials[0], M, ("car", ckey), (kind, distant, empty))
                    else:
                        draw_mesh(m.meshes[0], m.materials[0], M)
                else:
                    if getattr(self, "motion", None) is not None:
                        self.motion.end_pass()
                    old = _keep(m.transform)
                    m.transform = M                                  # tilt with the slope: roll, pitch, heading, then move
                    rl.draw_model(m, ZERO, 1.0, tint)
                    m.transform = old[0]
                    if not is_mirror and getattr(self, "motion", None) is not None:
                        self.motion.begin_pass()
            finally:
                if band:
                    gl3d.lod_band(m)
                if cham2_on:
                    gl3d.set_cham_color2(None)
                if empty:
                    specular.a = alpha
                if pending is not None:
                    gl3d.clear_pending_paint(pending)
            if distant:
                continue
            if kind in vehicles.FLY:                         # helicopter: spinning main and tail rotor
                rot = next((b_.rotor for b_ in sim.bodies if id(b_) == ckey), 0.0)
                hr_ = gl3d.HELI_ROT.get(vehicles.EXTRA[kind], gl3d.HELI_ROT["medheli"])
                for tail in (False, True):
                    rk = ("rotor", kind, tail)
                    rm = self.car_models.get(rk)
                    if rm is None:
                        rm = self.car_models[rk] = gl3d.rotor_model(kind, tail)
                    if rm is None:
                        continue
                    if tail:
                        L_ = rl.matrix_multiply(rl.matrix_rotate_z(rot * 1.7), rl.matrix_translate(*hr_[2]))
                    else:
                        L_ = rl.matrix_multiply(rl.matrix_rotate_y(rot), rl.matrix_translate(hr_[0][0], hr_[0][1], 0.0))
                    oldr = _keep(rm.transform)
                    rm.transform = rl.matrix_multiply(L_, M)
                    self._moving_part(rm,rm.transform,tint,("rotor",ckey,tail))
                    if hf_ is not None and ckey == self._shadow_car:
                        self._proj_shadow(rm, rm.transform, hf_, 55)
                    rm.transform = oldr[0]
            if kind == vehicles.BTR:                         # БТР-80: the turret turns on its ring
                tb_ = next((b_ for b_ in sim.bodies if id(b_) == ckey), None)
                tm_ = self.car_models.get("turret")
                if tm_ is None:
                    tm_ = self.car_models["turret"] = gl3d.turret_model()
                if tm_ is not None:
                    Lt_ = rl.matrix_multiply(rl.matrix_rotate_y(-getattr(tb_, "turret", 0.0)), rl.matrix_translate(gl3d.APC_TURRET[0], gl3d.APC_TURRET[1], 0.0))
                    oldt_ = _keep(tm_.transform)
                    tm_.transform = rl.matrix_multiply(Lt_, M)
                    self._moving_part(tm_,tm_.transform,tint,("turret",ckey))
                    tm_.transform = oldt_[0]
            wa = self._wheels(kind, budget=True)
            if ckey == self._driven and self._driven_key in self.max_cars:
                wa = self.max_cars[self._driven_key][1:]
            if wa is None:                                   # over this frame's build budget: wheels follow next frame
                continue
            fw, ra = wa
            wx, wr, hz, wm = fw
            if wm is None:
                continue
            sp_ = spin_[ckey] = (spin_.get(ckey, 0.0) + cspd * sdt_ / max(0.1, wr)) % 6.2831853       # rolled distance / radius: the rim turns
            track_wheels = (not is_mirror and getattr(self,"motion",None) is not None
                            and (not has_fr or (x-fpx)**2+(z-fpz)**2+(gy-fpy)**2 < 24**2))
            axle = -1
            for sd in ((-hz, hz) if hz else (0.0,)):                             # front wheels turned about their own centres by the steering angle
                wheel(wm, _wheel_mat(M_w, sp_, ang, wx, wr, sd), tint)       # all wheels of a kind: one draw call
            if True:                                         # the other axles: one model per axle, spun about its own centre
                for i_, (ax_, rr_, _z, am_) in enumerate(ra):
                    axle, sd = i_, 0.
                    if am_ is None:
                        continue
                    if i_ == 0 and kind == vehicles.BTR:           # БТР-80: the second axle steers too, less than the first (turn centre between axles 3 and 4)
                        for sd in (-hz, hz):
                            wheel(wm, _wheel_mat(M_w, sp_, ang * 0.6, ax_, rr_, sd), tint)
                        continue
                    if kind == vehicles.ARTIC_BUS and i_ == 1:
                        if ckey == susp_key:
                            hng = vehicles.ARTIC_HINGE
                            base = rl.matrix_multiply(rl.matrix_multiply(
                                rl.matrix_multiply(rl.matrix_translate(-hng, 0.0, 0.0), rl.matrix_rotate_y(-bus_bends[ckey])),
                                rl.matrix_translate(hng, 0.0, 0.0)), M_w)
                        else:
                            base = rear_basis
                    else:
                        base = M_w
                    wheel(am_, _wheel_mat(base, sp_ * wr / max(0.1, rr_), 0.0, ax_, rr_, 0.0), tint)
        if getattr(self, "motion", None) is not None:
            self.motion.end_pass()
        if batch:
            batch.flush()
        wheels.flush()
        if not is_mirror and getattr(self, "motion", None) is not None:
            self.motion.begin_pass()
        self._indicator_blinks = this_blink
        self._draw_glows(cam, indicator_glows)
        for b, gy in doors:                                  # carjack: the driver's door swung out on its hinge
            key = ("door", b.kind, b.color)
            m = self.car_models.get(key)
            if m is None:
                m = self.car_models[key] = gl3d.door_model(b.kind, b.color)
            if m is None:
                continue
            hx, hz = gl3d.door_pivot(b.kind)
            ang = -1.25 * b.door * (1.0 - 0.15 * (1.0 - b.door))
            M = rl.matrix_multiply(rl.matrix_rotate_y(ang), rl.matrix_translate(hx, 0.0, hz))
            M = rl.matrix_multiply(M, rl.matrix_multiply(rl.matrix_multiply(rl.matrix_multiply(rl.matrix_rotate_x(b.roll), rl.matrix_rotate_z(b.pitch)),
                                                                          rl.matrix_rotate_y(-b.h)), rl.matrix_translate(b.x, gy, b.y)))
            old = _keep(m.transform)
            m.transform = M
            self._moving_part(m,M,WHITE,("door",id(b)))
            m.transform = old[0]

    def _draw_ped_models(self, peds, hero_shadow=None):
        fr = self.frustum
        self._service_grips = {}
        self._hose_hands = {}
        is_mirror = getattr(self, "_mirror", False)
        ped_detail = 1 if is_mirror else self.ped_detail
        ped_quality = self.ped_quality
        fpx = fr.lod_fpx
        draw_mesh = RL.DrawMesh
        rigid_mat = _rigid_mat
        ped_model = self.ped_model
        for ped in peds:
            x, y, z, h, arch, tone, frame, skin, *ex = ped
            tier = 1
            if ped_detail > 1:
                height_px = 1.75 * gl3d.ped_scale(arch) * fpx / fr.depth(x, y+.8, z)
                tier = character_tier(height_px, ped_detail, ped_quality)
            pm, grip, shown_frame = ped_model(arch, tone, frame, skin, tier)
            if pm is not None:
                lean = ex[0] if ex else 0.0
                M = rigid_mat(x, y, z, h, lean, ex[7] if len(ex) > 7 else 0.)
                if ped is hero_shadow and frame != 2 and gl3d._sun_state.get('farRadius', 0.) <= 0.:
                    self._proj_shadow(pm, M, ex[1], 120)
                if pm.meshCount == 1:
                    if not is_mirror and len(ex)>6 and getattr(self, "motion", None) is not None:
                        self.motion.draw(pm.meshes[0], pm.materials[0], M, ("ped", ex[6]), (arch, tier, shown_frame))
                    else:
                        draw_mesh(pm.meshes[0], pm.materials[0], M)
                else:
                    old = _keep(pm.transform)
                    pm.transform = M
                    rl.draw_model(pm, ZERO, 1.0, WHITE)
                    pm.transform = old[0]
                if len(ex) > 2 and ex[2] is not None and grip is not None:
                    self._held(ex[2], x, y, z, h, shown_frame, grip, ex[6] if len(ex)>6 else id(ped))
                if len(ex) > 6 and grip and civicmoves.decode(shown_frame)[0]:
                    c, s = math.cos(h), math.sin(h)
                    self._service_grips[ex[6]] = [(x+c*q[0]-s*q[2], y+q[1], z+s*q[0]+c*q[2])
                                                   for q in grip[::2][:2] if q is not None]
                if len(ex) > 3 and ex[3] is not None and grip is not None:
                    hand = grip[0]
                    c, s = math.cos(h), math.sin(h)
                    hx, hy, hz = x + c * hand[0] - s * hand[2], y + hand[1], z + s * hand[0] + c * hand[2]
                    hx, hy, hz = streetreactions.nozzle(ex[3], (hx,hy,hz))
                    angle = streetreactions.spray_angle(ex[3])
                    c, s = math.cos(angle), math.sin(angle)
                    self._hose_hands[id(ex[3])] = (hx, hy, hz)
                    if getattr(self, "motion", None) is not None:
                        self.motion.end_pass()
                    rl.draw_cylinder_ex(V3(hx - c * 0.11, hy, hz - s * 0.11),
                                        V3(hx + c * 0.24, hy - 0.025, hz + s * 0.24),
                                        0.044, 0.029, 8, rl.Color(44, 49, 53, 255))
                    rl.draw_cylinder_ex(V3(hx + c * 0.10, hy - 0.018, hz + s * 0.10),
                                        V3(hx + c * 0.24, hy - 0.025, hz + s * 0.24),
                                        0.030, 0.020, 8, rl.Color(207, 165, 72, 255))
                    if not is_mirror and getattr(self, "motion", None) is not None:
                        self.motion.begin_pass()
                if len(ex) > 4 and ex[4] >= 0:
                    umbs = gl3d.umbrella_models()
                    um = umbs[ex[4] % len(umbs)]
                    if um is not None:
                        c_, s_ = math.cos(h), math.sin(h)
                        if grip is not None and len(grip) > 2 and grip[2] is not None:
                            lh = grip[2]
                            ux = x + c_ * lh[0] - s_ * lh[2]
                            uy = y + lh[1]
                            uz = z + s_ * lh[0] + c_ * lh[2]
                        else:
                            sc = gl3d.ped_scale(arch)
                            ux = x + c_ * (0.28 * sc) + s_ * (0.22 * sc)
                            uy = y + 1.18 * sc
                            uz = z + s_ * (0.28 * sc) - c_ * (0.22 * sc)
                        uM = rigid_mat(ux, uy, uz, h, -0.06, 0.0)
                        if not is_mirror and len(ex)>6 and getattr(self,"motion",None):
                            self.motion.draw(um.meshes[0],um.materials[0],uM,("umbrella",ex[6]),ex[4])
                        else:
                            draw_mesh(um.meshes[0], um.materials[0], uM)
                if len(ex) > 5 and ex[5] is not None and grip is not None:
                    self._carried(ex[5], x, y, z, h, grip, ex[2] is not None, len(ex) > 4 and ex[4] >= 0)


if bind_graphics(RL):
    install(sys.modules[__name__], Renderer, Frustum)


def _with_actions():
    """Around the person pass (also the compiled one): swap in the frames of the idle actions and umbrella fighting."""
    def draw_ped_models(self, peds, hero_shadow=None):
        def tier_of(ped):
            x, y, z, _, arch, *_ = ped
            if self.ped_detail <= 1:
                return 1
            height = 1.75 * gl3d.ped_scale(arch) * self.frustum.lod_fpx / self.frustum.depth(x, y+.8, z)
            return character_tier(height, self.ped_detail, self.ped_quality)

        def ready(ped, act, legs=8):
            if modelpool._EX is None:
                return True
            _, _, _, _, arch, tone, _, skin, *_ = ped
            tier = tier_of(ped)
            if arch >= 100:
                arch, skin, tone = characterart.hero_arch(arch), 0, 0
            missing = 0
            for frame in actions.frames_of(act, legs):
                if self._cached_ped((arch, tone, frame, skin, tier)) is None:
                    job = ("ped", arch, tone, frame, skin, tier)
                    self._want_model(job, job)
                    missing += 1
            return not missing

        shaking = []
        if not getattr(self, "_mirror", False):
            me = next((i for i, p in enumerate(peds) if p is hero_shadow), None)
            peds = pedsmooth.smooth(peds, actions.PLAYER[0])
            hero_shadow = peds[me] if me is not None else hero_shadow
            swapped = actions.play(peds, ready)
            if swapped:
                shaking = [(peds[i], new, actions.LIVE[peds[i][-1]]) for i, new in swapped.items() if actions.is_shake(new[6])]
                hero = next((i for i, p in enumerate(peds) if p is hero_shadow), None)
                peds = [swapped.get(i, p) for i, p in enumerate(peds)]
                hero_shadow = peds[hero] if hero is not None else hero_shadow
        # Short tuples such as courtyard cooks have no actor key. Their
        # empty carried-item slot must not match an absent walker in a vehicle.
        player = actions.PLAYER[0]
        mine = None
        if player is not None and not getattr(self, "_mirror", False):
            mine = next((p for p in peds if len(p) > 14 and p[14] == player), None)
        if mine and getattr(self, "_kit_walker", None) and mine[-1] == id(self._kit_walker):
            posed = fieldart.pose(mine, self._kit_walker, self._kit)
            peds = [posed if p is mine else p for p in peds]
            if mine is hero_shadow:
                hero_shadow = posed
            mine = posed
        self._live = mine and (characterart.hero_arch(mine[4]), mine[6])
        self._live_grip = None
        try:
            self._ped_pass(peds, hero_shadow)
        finally:
            self._live = None
        for old, new, act in shaking:
            if new[-1] == actions.PLAYER[0] and self._live_grip is not None:
                grip = self._live_grip
            else:
                grip = self._ped_visual(new[4], new[5], new[6], new[7], tier_of(new))[1]
            umbfx.draw(self, old, act, grip, _rigid_mat)
    return draw_ped_models


Renderer._ped_pass = Renderer._draw_ped_models             # looked up at each call: frame_native.failed() can swap it
Renderer._draw_ped_models = _with_actions()


def _with_live_hero(ped_model):
    """Your own hero is posed every frame (idle motion, blends); the person pass gets that mesh instead of a cached one."""
    def live_ped_model(self, arch, tone, frame, skin, tier=1):
        live = getattr(self, "_live", None)
        if live and arch >= 100 and live == (characterart.hero_arch(arch), frame):
            if getattr(self, "_hero_live", None) is None:
                self._hero_live = herolive.HeroLive()
            visual = self._hero_live.visual(self, arch, frame, tier)
            self._live_grip = visual[1]
            return visual
        return ped_model(self, arch, tone, frame, skin, tier)
    return live_ped_model


Renderer.ped_model = _with_live_hero(Renderer.ped_model)
