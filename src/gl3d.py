"""3D helpers: mesh upload, procedural textures, procedural car / pedestrian / pickup models (with dents)."""
import math
import random
from functools import lru_cache

import os
import numpy as np

import carmesh
import carpaint
import carsketch
import wheels
import carwear
import flagcloth
import wind
import livery
import actions
import characterart
import surfacepack
import renderer_v2
from renderer_v2 import geometry
import startcache
import weaponart
import pyray as rl
import raylib as RL
import sys
from frame_native import bind_graphics, install

ffi = rl.ffi
SUN = np.array([-0.45, 0.80, -0.40])
SUN = SUN / np.linalg.norm(SUN)


# ------------------------------------------------------------------ mesh upload
def make_model(pos, uv, col, normals=None):
    """numpy arrays -> raylib Model living in VRAM (CPU copies are dropped)."""
    pos = np.ascontiguousarray(pos, dtype=np.float32)
    uv = np.ascontiguousarray(uv, dtype=np.float32)
    col = np.ascontiguousarray(col, dtype=np.uint8)
    n = len(pos) - len(pos) % 3
    if n <= 0:
        return None
    m = rl.Mesh()
    m.vertexCount = n
    m.triangleCount = n // 3
    if normals is not None:
        normals = np.ascontiguousarray(normals, dtype=np.float32)
        m.normals = ffi.cast("float *", ffi.from_buffer(normals))
    m.vertices = ffi.cast("float *", ffi.from_buffer(pos))
    m.texcoords = ffi.cast("float *", ffi.from_buffer(uv))
    m.colors = ffi.cast("unsigned char *", ffi.from_buffer(col))
    rl.upload_mesh(ffi.addressof(m), False)
    m.normals = ffi.NULL
    m.vertices = ffi.NULL
    m.texcoords = ffi.NULL
    m.colors = ffi.NULL
    return rl.load_model_from_mesh(m)


def set_texture(model, tex):
    model.materials[0].maps[0].texture = tex


def queue_geometry(model, arrays):
    if geometry.ACTIVE and model is not None:
        geometry.ACTIVE.register(model,arrays)


def free_model(model):
    if model is not None:
        if model.meshCount:
            vao = model.meshes[0].vaoId
            if geometry.ACTIVE:
                geometry.ACTIVE.forget(vao)
            SHADOW_PROXY.pop(vao, None)
            owner = CLUSTER_OWNER.pop(vao,None)
            if owner is not None:
                owner.forget(vao)
            from renderer_v2.motion import LIVE, TOPOLOGY
            LIVE.pop(vao, None)
            TOPOLOGY.pop(vao, None)
            import grass
            grass._GRASS_CELLS.pop(vao, None)
        surfacepack.forget(model)
        rl.unload_model(model)


# ------------------------------------------------------------------ procedural textures
def _to_texture(rt, mipmaps=True):
    img = rl.load_image_from_texture(rt.texture)
    rl.image_flip_vertical(img)
    tex = rl.load_texture_from_image(img)
    rl.unload_image(img)
    rl.unload_render_texture(rt)
    if mipmaps:
        rl.gen_texture_mipmaps(tex)
        rl.set_texture_filter(tex, rl.TEXTURE_FILTER_TRILINEAR)
    rl.set_texture_wrap(tex, rl.TEXTURE_WRAP_REPEAT)
    return tex


def _speckle(rng, n, size, base_alpha=18):
    for _ in range(n):
        v = rng.choice((0, 0, 255))
        rl.draw_rectangle(rng.randrange(size), rng.randrange(size), rng.choice((1, 2, 3)), rng.choice((1, 2)),
                          rl.Color(v, v, v, rng.randrange(6, base_alpha)))


def _grime(rng, S, amount=1.0, peel=True):
    """Skopje wear drawn over a facade tile: rain streaks, damp blotches, soot above sills, peeled plaster, cracks."""
    for _ in range(int(7 * amount)):                                           # damp / water blotches
        rl.draw_circle(rng.randrange(S), rng.randrange(S), rng.uniform(6, 20), rl.Color(70, 60, 48, rng.randrange(8, 22)))
    for _ in range(int(16 * amount)):                                          # long rain streaks running down
        x, y0 = rng.randrange(S), rng.randrange(S // 2)
        w = rng.choice((1, 1, 2, 3))
        rl.draw_rectangle(x, y0, w, rng.randrange(20, S - y0), rl.Color(54, 48, 42, rng.randrange(10, 34)))
    rl.draw_rectangle_gradient_v(0, S - 26, S, 26, rl.Color(60, 54, 46, 0), rl.Color(60, 54, 46, int(60 * amount)))   # grimy base
    for _ in range(int(2 * amount) + 1 if peel else 0):                          # plaster fallen off: bare concrete / brick
        x, y = rng.randrange(S - 20), rng.randrange(S - 20)
        w, h = rng.randrange(8, 24), rng.randrange(6, 18)
        rl.draw_rectangle(x, y, w, h, rl.Color(150, 138, 124, 235) if rng.random() < .6 else rl.Color(168, 100, 78, 235))
        rl.draw_rectangle_lines(x - 1, y - 1, w + 2, h + 2, rl.Color(90, 80, 70, 140))
    for _ in range(int(3 * amount)):                                           # cracks
        x, y = rng.randrange(S), rng.randrange(S)
        for _k in range(7):
            nx_, ny_ = x + rng.randrange(-5, 6), y + rng.randrange(2, 9)
            rl.draw_line(x, y, nx_, ny_, rl.Color(36, 32, 28, 120))
            x, y = nx_, ny_


def build_textures(tick=None, loading=None):
    """facade A (residential windows), facade B (office glass ribbon), roof, one white pixel. Greyscale-ish: tinted by vertex colour."""
    rng = random.Random(7)
    S = 128
    tex = {}
    import courtyards
    folder = os.path.join(os.path.dirname(__file__), "..", "assets", "textures")
    tex["courtyard"] = _np_texture(courtyards.atlas(folder))
    # --- facade A
    rt = rl.load_render_texture(S, S)
    rl.begin_texture_mode(rt)
    rl.clear_background(rl.Color(244, 240, 232, 255))
    _speckle(rng, 260, S)
    rl.draw_rectangle(0, 20, S, 6, rl.Color(205, 202, 196, 255))              # slab edge / shadow band
    rl.draw_rectangle(30, 30, 68, 74, rl.Color(250, 250, 250, 255))           # frame
    rl.draw_rectangle_gradient_v(35, 35, 58, 64, rl.Color(52, 70, 92, 255), rl.Color(120, 146, 172, 255))
    rl.draw_rectangle(62, 35, 4, 64, rl.Color(236, 236, 236, 255))            # mullion
    rl.draw_rectangle(26, 104, 76, 5, rl.Color(190, 186, 180, 255))           # sill
    rl.draw_rectangle(38, 38, 16, 22, rl.Color(255, 255, 255, 50))            # glass glint
    rl.end_texture_mode()
    tex["A"] = _to_texture(rt)
    if tick:
        tick(1 / 10)
    # --- facade B (office ribbon)
    rt = rl.load_render_texture(S, S)
    rl.begin_texture_mode(rt)
    rl.clear_background(rl.Color(220, 224, 227, 255))
    rl.draw_rectangle_gradient_v(0, 22, S, 84, rl.Color(40, 78, 96, 255), rl.Color(110, 160, 182, 255))
    for x in (0, 42, 84):
        rl.draw_rectangle(x, 22, 4, 84, rl.Color(214, 218, 222, 255))
    rl.draw_rectangle(0, 18, S, 5, rl.Color(200, 204, 208, 255))
    rl.draw_rectangle(0, 106, S, 4, rl.Color(190, 194, 198, 255))
    rl.draw_rectangle(10, 30, 26, 16, rl.Color(255, 255, 255, 40))
    _grime(rng, S, 1.1)
    rl.end_texture_mode()
    tex["B"] = _to_texture(rt)
    if tick:
        tick(2 / 10)
    # --- roof (tar paper / tiles)
    rt = rl.load_render_texture(S, S)
    rl.begin_texture_mode(rt)
    rl.clear_background(rl.Color(226, 226, 226, 255))
    for i in range(0, S, 16):
        rl.draw_line(0, i, S, i, rl.Color(0, 0, 0, 26))
        off = 8 if (i // 16) % 2 else 0
        for j in range(off, S, 16):
            rl.draw_line(j, i, j, i + 16, rl.Color(0, 0, 0, 14))
    _speckle(rng, 420, S, 30)
    rl.end_texture_mode()
    tex["roof"] = _to_texture(rt)
    if tick:
        tick(3 / 10)
    # --- Skopje socialist prefab block (Аеродром, Карпош): panel joints, loggia, odd closed-in balconies, AC unit
    rt = rl.load_render_texture(S, S)
    rl.begin_texture_mode(rt)
    rl.clear_background(rl.Color(198, 193, 184, 255))
    _speckle(rng, 320, S, 24)
    for k in range(0, S, 4):                                                 # rain streaks under the sills
        rl.draw_line(k, 100, k + rng.randrange(-1, 2), 100 + rng.randrange(6, 26), rl.Color(80, 76, 70, rng.randrange(6, 22)))
    rl.draw_rectangle(0, 0, S, 3, rl.Color(150, 146, 140, 255))               # horizontal panel joint
    rl.draw_rectangle(0, 0, 3, S, rl.Color(160, 156, 150, 255))               # vertical joint
    rl.draw_rectangle(14, 18, 100, 62, rl.Color(64, 66, 70, 255))             # deep loggia
    rl.draw_rectangle_gradient_v(18, 22, 44, 54, rl.Color(56, 74, 94, 255), rl.Color(118, 140, 162, 255))
    rl.draw_rectangle(66, 22, 44, 54, rl.Color(232, 228, 214, 255))           # neighbour closed theirs in (PVC)
    rl.draw_rectangle(70, 26, 16, 44, rl.Color(120, 150, 170, 255))
    rl.draw_rectangle(90, 26, 16, 44, rl.Color(120, 150, 170, 255))
    rl.draw_rectangle(10, 80, 108, 22, rl.Color(196, 192, 184, 255))          # balcony parapet slab
    for x in range(14, 62, 6):
        rl.draw_rectangle(x, 82, 2, 18, rl.Color(120, 118, 114, 255))
    rl.draw_rectangle(24, 106, 20, 12, rl.Color(236, 236, 236, 255))         # AC unit
    rl.draw_rectangle(27, 109, 14, 6, rl.Color(170, 170, 170, 255))
    _grime(rng, S, 1.5)
    rl.end_texture_mode()
    tex["panel"] = _to_texture(rt)
    if tick:
        tick(4 / 10)
    # --- family house (Влае, Ѓорче, Butel): warm stucco, roller-shutter windows, a bit of bare brick
    rt = rl.load_render_texture(S, S)
    rl.begin_texture_mode(rt)
    rl.clear_background(rl.Color(230, 218, 198, 255))
    _speckle(rng, 380, S, 26)
    if True:                                                                # unfinished corner: bare red brick
        for y in range(0, 40, 8):
            for x in range((y // 8) % 2 * 8, 40, 16):
                rl.draw_rectangle(x, y + 88, 15, 7, rl.Color(200, 120, 90, 255))
    rl.draw_rectangle(36, 26, 56, 60, rl.Color(250, 250, 248, 255))          # frame
    rl.draw_rectangle_gradient_v(41, 31, 46, 50, rl.Color(60, 74, 90, 255), rl.Color(130, 150, 168, 255))
    rl.draw_rectangle(41, 31, 46, 20, rl.Color(214, 206, 192, 255))          # roller shutter half down
    for y in range(31, 51, 3):
        rl.draw_line(41, y, 87, y, rl.Color(170, 160, 146, 255))
    rl.draw_rectangle(32, 86, 64, 5, rl.Color(200, 190, 176, 255))           # sill
    rl.draw_rectangle(98, 30, 6, 40, rl.Color(110, 70, 50, 255))             # wooden shutter
    rl.draw_rectangle(24, 30, 6, 40, rl.Color(110, 70, 50, 255))
    _grime(rng, S, 1.4)
    rl.end_texture_mode()
    tex["house"] = _to_texture(rt)
    if tick:
        tick(5 / 10)
    # --- residential mid-rise "A" gets balconies with railings and laundry, the Skopje classic
    rt = rl.load_render_texture(S, S)
    rl.begin_texture_mode(rt)
    rl.clear_background(rl.Color(224, 216, 202, 255))
    _speckle(rng, 300, S, 22)
    rl.draw_rectangle(0, 20, S, 5, rl.Color(204, 198, 188, 255))
    rl.draw_rectangle(22, 28, 50, 58, rl.Color(250, 250, 250, 255))
    rl.draw_rectangle_gradient_v(26, 32, 42, 50, rl.Color(52, 70, 92, 255), rl.Color(120, 146, 172, 255))
    rl.draw_rectangle(46, 32, 3, 50, rl.Color(236, 236, 236, 255))
    rl.draw_rectangle(80, 30, 34, 56, rl.Color(70, 68, 66, 255))             # balcony door
    rl.draw_rectangle(76, 86, 44, 4, rl.Color(180, 176, 170, 255))           # balcony slab
    for x in range(76, 120, 5):
        rl.draw_rectangle(x, 70, 1, 16, rl.Color(60, 60, 62, 255))           # railing bars
    rl.draw_rectangle(76, 68, 44, 2, rl.Color(60, 60, 62, 255))
    rl.draw_line(78, 62, 118, 62, rl.Color(90, 90, 90, 255))                 # laundry line
    for x, c in ((82, (200, 60, 60)), (92, (240, 240, 240)), (104, (70, 110, 190))):
        rl.draw_rectangle(x, 62, 7, 10, rl.Color(*c, 255))
    rl.draw_rectangle(18, 98, 22, 12, rl.Color(234, 234, 234, 255))          # AC unit
    _grime(rng, S, 1.3)
    rl.end_texture_mode()
    tex["A"] = _to_texture(rt)
    if tick:
        tick(6 / 10)
    # --- roof: weathered tar / tiles with patches, cracks and stains
    rt = rl.load_render_texture(S, S)
    rl.begin_texture_mode(rt)
    rl.clear_background(rl.Color(222, 220, 216, 255))
    for i in range(0, S, 16):
        rl.draw_line(0, i, S, i, rl.Color(0, 0, 0, 30))
        off = 8 if (i // 16) % 2 else 0
        for j in range(off, S, 16):
            rl.draw_line(j, i, j, i + 16, rl.Color(0, 0, 0, 16))
    for _ in range(3):                                                      # repair patches / water stains
        rl.draw_circle(rng.randrange(S), rng.randrange(S), rng.uniform(8, 22), rl.Color(60, 58, 54, rng.randrange(6, 14)))
    for _ in range(5):                                                      # cracks
        x, y = rng.randrange(S), rng.randrange(S)
        for _k in range(8):
            nx_, ny_ = x + rng.randrange(-9, 10), y + rng.randrange(-9, 10)
            rl.draw_line(x, y, nx_, ny_, rl.Color(30, 28, 26, 90))
            x, y = nx_, ny_
    _speckle(rng, 520, S, 34)
    rl.end_texture_mode()
    tex["roof"] = _to_texture(rt)
    if tick:
        tick(7 / 10)
    # --- Skopje reference photos (Kapishtec, Aerodrom, Karposh, Chair): red brick with white bands, concrete towers with coloured infill, cream loggia blocks
    def _win(x, y, w, h, frame=(244, 244, 240), glass=((52, 70, 92), (120, 146, 172))):
        rl.draw_rectangle(x - 2, y - 2, w + 4, h + 4, rl.Color(*frame, 255))
        rl.draw_rectangle_gradient_v(x, y, w, h, rl.Color(*glass[0], 255), rl.Color(*glass[1], 255))
        rl.draw_rectangle(x + w // 2 - 1, y, 2, h, rl.Color(*frame, 255))
        rl.draw_rectangle(x - 3, y + h + 2, w + 6, 3, rl.Color(200, 196, 188, 255))

    rt = rl.load_render_texture(S, S)                                          # red brick block, white cornice band
    rl.begin_texture_mode(rt)
    rl.clear_background(rl.Color(188, 92, 64, 255))
    for y in range(0, S, 6):
        rl.draw_line(0, y, S, y, rl.Color(228, 196, 176, 90))
        for x in range((y // 6) % 2 * 8, S, 16):
            rl.draw_line(x, y, x, y + 6, rl.Color(228, 196, 176, 70))
            if rng.random() < .3:
                rl.draw_rectangle(x + 1, y + 1, 14, 5, rl.Color(150, 66, 44, 70))
    _win(44, 30, 40, 52)
    rl.draw_rectangle(0, S - 5, S, 5, rl.Color(236, 230, 220, 255))             # white cornice
    _grime(rng, S, 1.0, peel=False)
    rl.end_texture_mode()
    tex["brick"] = _to_texture(rt)
    rt = rl.load_render_texture(S, S)                                          # grey concrete tower, brown infill panel, pilaster, round balcony edge
    rl.begin_texture_mode(rt)
    rl.clear_background(rl.Color(176, 172, 162, 255))
    _speckle(rng, 420, S, 26)
    rl.draw_rectangle(0, 0, 18, S, rl.Color(196, 192, 182, 255))                # pilaster
    rl.draw_rectangle(18, 0, 3, S, rl.Color(120, 116, 108, 255))
    rl.draw_rectangle(30, 8, 80, 104, rl.Color(150, 98, 64, 255))               # coloured infill
    _win(46, 34, 48, 40, glass=((70, 84, 100), (130, 150, 166)))
    rl.draw_rectangle(0, 116, S, 12, rl.Color(160, 156, 146, 255))              # slab edge
    _grime(rng, S, 1.3)
    rl.end_texture_mode()
    tex["conc"] = _to_texture(rt)
    rt = rl.load_render_texture(S, S)                                          # same tower, faded green panels
    rl.begin_texture_mode(rt)
    rl.clear_background(rl.Color(164, 158, 146, 255))
    _speckle(rng, 420, S, 26)
    rl.draw_rectangle(0, 0, 18, S, rl.Color(184, 178, 166, 255))
    rl.draw_rectangle(18, 0, 3, S, rl.Color(112, 108, 98, 255))
    rl.draw_rectangle(30, 8, 80, 52, rl.Color(114, 142, 116, 255))
    rl.draw_rectangle(30, 62, 80, 50, rl.Color(142, 168, 138, 255))
    _win(46, 34, 48, 40, glass=((70, 84, 100), (130, 150, 166)))
    rl.draw_rectangle(0, 116, S, 12, rl.Color(150, 146, 136, 255))
    _grime(rng, S, 1.3)
    rl.end_texture_mode()
    tex["concg"] = _to_texture(rt)
    rt = rl.load_render_texture(S, S)                                          # cream block: two glazed-in loggias, blinds, laundry
    rl.begin_texture_mode(rt)
    rl.clear_background(rl.Color(232, 226, 208, 255))
    _speckle(rng, 300, S, 22)
    rl.draw_rectangle(0, 0, S, 4, rl.Color(204, 198, 184, 255))
    for x0 in (10, 68):
        rl.draw_rectangle(x0, 18, 50, 72, rl.Color(236, 236, 232, 255))
        for k in range(3):
            rl.draw_rectangle_gradient_v(x0 + 3 + k * 16, 21, 14, 66, rl.Color(80, 100, 120, 255), rl.Color(150, 172, 188, 255))
        rl.draw_rectangle(x0, 52, 50, 3, rl.Color(236, 236, 232, 255))
        if rng.random() < .6:
            rl.draw_rectangle(x0 + 3 + rng.randrange(3) * 16, 21, 14, rng.randrange(14, 40), rl.Color(206, 190, 150, 255))   # blind
    rl.draw_rectangle(8, 94, 112, 4, rl.Color(196, 190, 176, 255))
    rl.draw_line(14, 104, 54, 104, rl.Color(90, 90, 90, 255))
    for x, c in ((18, (200, 60, 60)), (30, (240, 240, 240)), (42, (70, 110, 190))):
        rl.draw_rectangle(x, 104, 8, 11, rl.Color(*c, 255))
    _grime(rng, S, 1.1)
    rl.end_texture_mode()
    tex["cream"] = _to_texture(rt)
    if tick:
        tick(7.5 / 10)
    rt = rl.load_render_texture(S, S)                                          # white concrete body with brick piers and a frame (Karposh / Chair mixed blocks)
    rl.begin_texture_mode(rt)
    rl.clear_background(rl.Color(222, 218, 208, 255))
    _speckle(rng, 360, S, 24)
    rl.draw_rectangle(0, 0, 30, S, rl.Color(176, 92, 66, 255))                  # brick pier
    for y in range(0, S, 6):
        rl.draw_line(0, y, 30, y, rl.Color(228, 196, 176, 90))
    rl.draw_rectangle(30, 0, 4, S, rl.Color(150, 146, 138, 255))
    _win(46, 30, 60, 40)
    rl.draw_rectangle(34, 96, 94, 8, rl.Color(184, 180, 170, 255))              # concrete spandrel
    rl.draw_rectangle(0, 112, S, 5, rl.Color(160, 156, 146, 255))
    _grime(rng, S, 1.2)
    rl.end_texture_mode()
    tex["mix"] = _to_texture(rt)
    if tick:
        tick(7.8 / 10)
    try:
        import graffiti
        tex["graf"] = graffiti.build_atlas(loading)
        if tick:
            tick(8 / 10)
    except Exception:  # noqa: BLE001 - no graffiti rather than no game
        import traceback
        print("[graffiti] atlas failed:\n" + traceback.format_exc())
    img = rl.gen_image_color(4, 4, rl.WHITE)
    tex["white"] = rl.load_texture_from_image(img)
    if tick:
        tick(9 / 10)
    rl.unload_image(img)
    try:
        for name, arr in surface_textures().items():
            tex[name] = _np_texture(arr)
    except Exception:  # noqa: BLE001 - the photo-fitted facades fall back to nothing rather than the game to nothing
        import traceback
        print("[gfx] surface textures failed:\n" + traceback.format_exc())
    if tick:
        tick(1.0)
    return tex


# names of the procedural surfaces of the photo-fitted facades (build_world.MAT_SURF order)
SURF_NAMES = ("plas", "concw", "tilew", "brkw", "metw", "glaz")


def _np_texture(arr):
    rgba = np.ascontiguousarray(np.concatenate([arr, np.full(arr.shape[:2] + (1,), 255, np.uint8)], 2))
    img = rl.Image(ffi.from_buffer(rgba), arr.shape[1], arr.shape[0], 1, rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8)
    t = rl.load_texture_from_image(img)
    rl.gen_texture_mipmaps(t)
    rl.set_texture_filter(t, rl.TEXTURE_FILTER_TRILINEAR)
    rl.set_texture_wrap(t, rl.TEXTURE_WRAP_REPEAT)
    return t


def _noise(rng, n, cell):
    """Smooth value noise (n, n) in 0..1 with features of `cell` px, tileable."""
    k = max(1, n // cell)
    g = rng.random((k, k))
    x = np.arange(n) * k / n
    i0 = np.floor(x).astype(int)
    t = x - i0
    t = t * t * (3 - 2 * t)
    i1 = (i0 + 1) % k
    a = g[i0][:, i0] * (1 - t)[None, :] + g[i0][:, i1] * t[None, :]
    b = g[i1][:, i0] * (1 - t)[None, :] + g[i1][:, i1] * t[None, :]
    return a * (1 - t)[:, None] + b * t[:, None]


def surface_textures(n=256):
    """Wall finishes for the photo-fitted facades, 4 m x 4 m per repeat (64 px/m), near-white so the fitted colour is the vertex
    colour; the building shader turns their light / dark grain into bump and roughness.  Subtle on purpose.  Plus 'glaz':
    left half glazing (dark: glossy by day, lit at night like every facade's glass), right half smooth paint (frames, rails, AC)."""
    rng = np.random.default_rng(242)
    fine = rng.random((n, n))
    mid = _noise(rng, n, 16)
    big = _noise(rng, n, 64)
    out = {}
    plas = 0.84 + 0.035 * (fine - 0.5) + 0.04 * (mid - 0.5) + 0.03 * (big - 0.5)          # trowelled render
    out["plas"] = plas
    pores = (rng.random((n, n)) > 0.985) * -0.10
    conc = 0.80 + 0.03 * (fine - 0.5) + 0.05 * (mid - 0.5) + 0.05 * (big - 0.5) + pores
    conc[(np.arange(n) % 96) < 1, :] -= 0.06                                               # formwork / panel joints every 1.5 m
    conc[:, (np.arange(n) % 192) < 1] -= 0.06
    out["concw"] = conc
    tile = 0.86 + 0.02 * (fine - 0.5) + 0.03 * (rng.random((n // 16, n // 16)).repeat(16, 0).repeat(16, 1) - 0.5)
    tile[(np.arange(n) % 16) < 1, :] -= 0.12                                               # 0.25 m ceramic tiles, grout lines
    tile[:, (np.arange(n) % 16) < 1] -= 0.12
    out["tilew"] = tile
    brk = np.zeros((n, n))
    ch, cw = 5, 16                                                                         # 7.8 cm courses, 25 cm bricks
    for r in range(0, n, ch):
        off = (r // ch % 2) * cw // 2
        for c in range(-cw, n, cw):
            v = 0.80 + 0.08 * (rng.random() - 0.5)
            brk[r:r + ch, max(0, c + off):max(0, c + off + cw)] = v
    brk += 0.03 * (fine - 0.5)
    brk[(np.arange(n) % ch) == 0, :] = 0.66                                                # mortar
    for r in range(0, n, ch):
        off = (r // ch % 2) * cw // 2
        brk[r:r + ch, [(c + off) % n for c in range(0, n, cw)]] = 0.66
    out["brkw"] = brk
    met = 0.86 + 0.012 * (fine - 0.5) + 0.02 * (big - 0.5)
    met[:, (np.arange(n) % 64) < 1] -= 0.10                                                # 1 m cladding panels
    met[(np.arange(n) % 128) < 1, :] -= 0.08
    out["metw"] = met
    gl = np.empty((n, n))
    yy = np.linspace(0, 1, n)[:, None]
    gl[:, :n // 2] = 0.24 + 0.04 * yy + 0.02 * (big[:, :n // 2] - 0.5)                    # glazing: lum < 0.18..0.36 = glass (lit at night)
    gl[:, n // 2:] = 0.88 + 0.015 * (fine[:, n // 2:] - 0.5)                                  # paint
    out["glaz"] = gl
    return {k: np.clip(v[..., None] * 255, 0, 255).astype(np.uint8).repeat(3, 2) for k, v in out.items()}


# ------------------------------------------------------------------ geometry helpers
def _shade(n):
    return 0.52 + 0.55 * np.clip(n @ SUN, 0, None)


def grid_face(o, du, dv, nu, nv):
    """Quad grid: points o + i/nu*du + j/nv*dv -> triangle vertices (N,3)."""
    o, du, dv = np.array(o, np.float32), np.array(du, np.float32), np.array(dv, np.float32)
    P = o + (np.arange(nu + 1) / nu)[:, None, None] * du + (np.arange(nv + 1) / nv)[None, :, None] * dv
    p00, p10, p01, p11 = P[:-1, :-1], P[1:, :-1], P[:-1, 1:], P[1:, 1:]
    return np.stack((p00, p10, p11, p00, p11, p01), axis=2).reshape(-1, 3).astype(np.float32)


def box_faces(cx, cy, cz, sx, sy, sz, nx=1, ny=1, nz=1, bottom=False):
    """Box centred at x,z with base at y=cy; returns dict face-> (vertices, normal)."""
    x0, x1, z0, z1, y0, y1 = cx - sx / 2, cx + sx / 2, cz - sz / 2, cz + sz / 2, cy, cy + sy
    f = {
        "top": (grid_face((x0, y1, z0), (sx, 0, 0), (0, 0, sz), nx, nz), (0, 1, 0)),
        "front": (grid_face((x1, y0, z0), (0, 0, sz), (0, sy, 0), nz, ny), (1, 0, 0)),
        "back": (grid_face((x0, y0, z1), (0, 0, -sz), (0, sy, 0), nz, ny), (-1, 0, 0)),
        "left": (grid_face((x0, y0, z0), (sx, 0, 0), (0, sy, 0), nx, ny), (0, 0, -1)),
        "right": (grid_face((x1, y0, z1), (-sx, 0, 0), (0, sy, 0), nx, ny), (0, 0, 1)),
    }
    if bottom:
        f["bottom"] = (grid_face((x0, y0, z0), (sx, 0, 0), (0, 0, sz), nx, nz), (0, -1, 0))
    return f


# ------------------------------------------------------------------ car model
import vehicles as V
import carbody

CAR_DIMS = V.DIMS
CAR_COLORS = [(190, 40, 40), (40, 80, 170), (230, 230, 232), (30, 30, 34), (150, 152, 158), (215, 190, 40),
              (40, 120, 70), (200, 110, 40), (110, 40, 130), (90, 150, 170), (140, 100, 70), (170, 170, 120),
              (222, 108, 28), (122, 20, 38), (22, 126, 128), (104, 166, 220), (150, 192, 48), (108, 48, 140),
              (204, 184, 146), (104, 72, 46), (22, 32, 80), (146, 204, 178), (232, 108, 98), (110, 118, 58),
              (190, 156, 76), (68, 72, 82), (218, 128, 170), (232, 222, 190), (240, 190, 20), (20, 90, 54),
              (112, 142, 176), (76, 110, 92), (104, 42, 54), (130, 108, 82), (226, 212, 178), (54, 68, 86),
              (158, 177, 174), (80, 112, 136), (152, 82, 52), (86, 98, 58)]
GLASS = (36, 48, 62)
# (cabin length frac, cabin centre frac, front taper, rear taper, side taper, side windows)
_CAB = {"hatch": (0.56, -0.07, 0.26, 0.07, 0.12, 2), "sedan": (0.46, -0.06, 0.24, 0.22, 0.14, 2),
        "taxi": (0.46, -0.06, 0.24, 0.22, 0.14, 2), "mini": (0.58, -0.04, 0.22, 0.06, 0.12, 2),
        "suv": (0.74, -0.10, 0.10, 0.04, 0.07, 2), "van": (0.88, 0.0, 0.10, 0.02, 0.04, 3),
        "pickup": (0.36, 0.10, 0.22, 0.05, 0.10, 1), "bus": (0.985, 0.0, 0.03, 0.0, 0.0, 6),
        "wagon": (0.70, -0.12, 0.12, 0.05, 0.12, 2), "limo": (0.60, -0.04, 0.20, 0.20, 0.14, 4),
        "truck": (0.24, 0.38, 0.10, 0.0, 0.05, 1), "tractor": (0.32, -0.12, 0.06, 0.0, 0.05, 1)}


# real-car silhouettes (round 9): (hood drop m, trunk drop m, plan rounding 0..1, windshield rake +, rear rake +, roof pinch +)
_ERA = {
    "boxy": (0.07, 0.04, 0.12, 0.0, 0.0, 0.0),        # 80s Yugo / Golf 2 / Lada / 190 / Kadett: straight lines
    "modern": (0.22, 0.10, 0.50, 0.12, 0.06, 0.04),   # 2000s Golf 5 / Passat B6 / Astra G: low nose, raked glass
    "bubble": (0.16, 0.12, 0.85, 0.12, 0.14, 0.10),   # Fico / Trabant / 2CV / 126: round little things
    "brick": (0.02, 0.0, 0.06, -0.04, -0.04, 0.0),    # Niva / G-class / Hummer: a box with wheels
    "soft": (0.14, 0.06, 0.35, 0.06, 0.04, 0.02),     # 90s Uno / Clio / Corolla / Megane
}
_ERA_OF = {}
_ROUND_LAMPS = {"Zastava Yugo", "Zastava 101 Skala", "Zastava Koral", "Golf Dvojka", "Lada Niva", "Fico", "Trabant 601",
               "Pachuvka 2CV", "Renault 4 Katrca", "Fiat 126 Peglica", "Moskvich 412", "Wartburg 353"}
for _n, _e in (("Zastava Yugo", "boxy"), ("Golf Dvojka", "boxy"), ("Lada Niva", "brick"), ("Mercedes 190", "boxy"),
               ("Taxi Zlatna Zolta", "boxy"), ("Fico", "bubble"), ("Zastava 101 Skala", "boxy"), ("Zastava Koral", "boxy"),
               ("Lada Samara", "boxy"), ("Lada 1500", "boxy"), ("Moskvich 412", "boxy"), ("Trabant 601", "bubble"),
               ("Wartburg 353", "boxy"), ("Skoda Octavia Karavan", "modern"), ("Pachuvka 2CV", "bubble"),
               ("Renault 4 Katrca", "boxy"), ("Fiat 126 Peglica", "bubble"), ("Fiat Punto", "soft"), ("Fiat Uno", "boxy"),
               ("Opel Kadett", "boxy"), ("Opel Astra Karavan", "soft"), ("Audi 80 Bachok", "boxy"), ("BMW E36 Bavarka", "soft"),
               ("BMW X5 Chorbadzija", "modern"), ("Mercedes 124 Taksist", "boxy"), ("Mercedes S Mafijash", "modern"),
               ("Mercedes G Politichar", "brick"), ("Passat Dijaspora", "soft"), ("Golf Trojka Gastarbajter", "soft"),
               ("Renault Clio", "soft"), ("Toyota Corolla", "soft"), ("Land Cruiser Lovec", "brick"),
               ("Nissan Qashqai", "modern"), ("Dacia Duster", "modern"), ("Dacia Logan", "soft"), ("Kia Picanto", "bubble"),
               ("Tesla Elon", "modern"), ("Hummer Patriot", "brick"), ("Smart Sitnichka", "bubble"),
               ("Cayenne od Germanija", "modern"), ("Range Rover Ortak", "brick"), ("Policiska Skoda", "modern"),
               ("Golf Petka TDI", "modern"), ("Golf Shestka Uvezen", "modern"), ("Passat B5 Karavan", "soft"),
               ("Passat B6 TDI", "modern"), ("Audi A4 Avant Shvajcarska", "modern"), ("Audi A6 Nemachka", "modern"),
               ("BMW E46 Tjunirana", "modern"), ("BMW E39 520d", "soft"), ("Mercedes C Klasa W203", "modern"),
               ("Mercedes E Klasa W211", "modern"), ("Opel Astra G", "soft"), ("Opel Corsa C", "modern"),
               ("Peugeot 206", "modern"), ("Peugeot 307 SW", "modern"), ("Fiat Stilo", "modern"), ("Skoda Fabia", "modern"),
               ("Skoda Octavia Taksi", "modern"), ("Seat Leon Kupra", "modern"), ("Hyundai Getz", "modern"),
               ("Toyota Yaris", "bubble"), ("Ford Focus Karavan", "modern"), ("Volvo V70 Dedov", "boxy"),
               ("Golf Chetvorka Bez Registracija", "soft"), ("Svadbarska Limuzina", "modern")):
    _ERA_OF[_n] = _e


def _shape_body(v, kind, st, L, W, y0, belt, cx, cl):
    """Bend the lower-body box into the real car's silhouette: sloping bonnet / boot lid, rounded corners."""
    era = _ERA.get(_ERA_OF.get(V.IDS[kind]))
    if era is None and st == "bus":                      # buses: rounded plan corners and a slightly shorter, rounded nose / tail
        era = (0.0, 0.0, 1.3)
    if era is None:
        return v
    hood, trunk, rnd = era[0], era[1], era[2]
    v = v.copy()
    xf, xr = cx + cl / 2, cx - cl / 2                    # windshield foot / rear window foot
    top = np.clip((v[:, 1] - y0) / max(0.05, belt - y0), 0, 1)
    fwd = np.clip((v[:, 0] - xf) / max(0.1, L / 2 - xf), 0, 1)
    back = np.clip((xr - v[:, 0]) / max(0.1, xr + L / 2), 0, 1)
    if st in ("sedan", "taxi", "limo"):                  # boot lid only on three-box cars
        v[:, 1] -= trunk * back ** 1.4 * top
    else:
        v[:, 1] -= trunk * 0.4 * back ** 2 * top
    v[:, 1] -= hood * fwd ** 1.3 * top
    u = np.abs(v[:, 0]) / (L / 2)
    v[:, 2] *= 1 - rnd * 0.16 * np.clip((u - 0.62) / 0.38, 0, 1) ** 2          # rounded corners seen from above
    v[:, 0] *= 1 - rnd * 0.05 * top ** 2 * np.clip((u - 0.5) / 0.5, 0, 1)        # rounded nose / tail profile
    return v


def _wheel_face(vs, cs, cx, cy, z, R, rim, hub):
    """One wheel face, built from a handful of triangles in layers (z steps of 4 mm): ('steel', n) a pressed-steel wheel with a hubcap and n
    ventilation slots, ('alloy', n) n tapered spokes over a dark dish with a centre cap, ('multi', n) the same with a bright outer lip,
    ('truck', n) a flat disc with n hand holes and a centre nut.  Every pattern is rotation-visible and cheap (25-55 triangles)."""
    kind, n = rim[:2]
    if kind in ("golf_steel", "w201_15_hole", "e36_style_14"):
        carbody.draw_period_rim(vs, cs, cx, cy, z, R, rim)
        return
    hub = np.asarray(hub, np.float32)
    r = R * (rim[2] if len(rim) == 3 else 0.80)

    def tri(p0, p1, p2, zz, col):
        vs.extend(((p0[0], p0[1], zz), (p1[0], p1[1], zz), (p2[0], p2[1], zz)))
        cs.extend([col] * 3)

    def pt(rr, a):
        return (cx + rr * math.cos(a), cy + rr * math.sin(a))

    def quad(r0, r1, a0, a1, b0, b1, zz, col):                 # inner edge r0 from a0..a1, outer edge r1 from b0..b1
        p00, p01, p10, p11 = pt(r0, a0), pt(r0, a1), pt(r1, b0), pt(r1, b1)
        tri(p00, p10, p11, zz, col)
        tri(p00, p11, p01, zz, col)

    def disc(rr, col, zz, m=12):
        for k in range(m):
            tri((cx, cy), pt(rr, 2 * math.pi * k / m), pt(rr, 2 * math.pi * (k + 1) / m), zz, col)

    tau = 2 * math.pi
    if kind == "spoked":
        for i in range(n):
            a = tau * i / n
            quad(r * 0.15, r * 1.12, a - 0.12, a + 0.12, a - 0.016, a + 0.016, z, hub)
        disc(r * 0.19, hub * 1.12, z + 0.003, 8)
    elif kind == "steel":
        disc(r, hub * 0.62, z)
        disc(r * 0.52, hub * 1.08, z + 0.004, 8)
        for k in range(n):
            a = tau * (k + 0.5) / n
            quad(r * 0.66, r * 0.93, a - 0.11, a + 0.11, a - 0.14, a + 0.14, z + 0.004, hub * 0.2)
    elif kind == "hubcap":
        disc(r, hub*0.89, z)
        for k in range(n):
            a = tau*(k+0.5)/n
            quad(r*0.60, r*0.86, a-0.10, a+0.10, a-0.15, a+0.15, z+0.004, hub*0.38)
        disc(r*0.40, hub*1.07, z+0.01, 8)
    elif kind in ("alloy", "multi"):
        disc(r, hub * 0.22, z)
        if kind == "multi":
            for k in range(12):                                  # the bright outer lip
                a0, a1 = tau * k / 12, tau * (k + 1) / 12
                quad(r * 0.9, r, a0, a1, a0, a1, z + 0.002, hub * 0.95)
        wi, wo = (0.35, 0.62) if kind == "alloy" else (0.26, 0.40)
        for k in range(n):
            a, s = tau * k / n, tau / n
            quad(r * 0.2, r * 0.9, a - s * wi / 2, a + s * wi / 2, a - s * wo / 2, a + s * wo / 2, z + 0.004, hub)
        disc(r * 0.24, hub * 0.8, z + 0.008, 6)
    else:                                                        # truck / bus
        disc(r, hub * 0.8, z)
        for k in range(n):
            a = tau * (k + 0.5) / n
            quad(r * 0.46, r * 0.8, a - 0.16, a + 0.16, a - 0.2, a + 0.2, z + 0.004, hub * 0.18)
        disc(r * 0.26, hub * 1.0, z + 0.008, 6)


def _cyl(cx, cy, cz, R, wd, tyre, hub, sides=12, rim=("alloy", 5), face=0):
    """Wheel with its axis along z. Returns (verts, colours).  face = +1 / -1: only that side gets the wheel-face design (the other
    one is against the car); 0 = both (a front wheel model that is drawn on either side)."""
    vs, cs = [], []
    za, zb = cz - wd / 2, cz + wd / 2
    spoked = rim[0] == "spoked"
    for i in range(sides):
        a0, a1 = 2 * math.pi * i / sides, 2 * math.pi * (i + 1) / sides
        p0 = (cx + R * math.cos(a0), cy + R * math.sin(a0))
        p1 = (cx + R * math.cos(a1), cy + R * math.sin(a1))
        am = (a0 + a1) / 2
        sh = 0.55 + 0.5 * max(0.0, math.cos(am) * 0.4 + math.sin(am) * 0.9)
        vs += [(p0[0], p0[1], za), (p1[0], p1[1], za), (p1[0], p1[1], zb), (p0[0], p0[1], za), (p1[0], p1[1], zb), (p0[0], p0[1], zb)]
        cs += [tyre * sh] * 6
        for z in ((za, zb) if face == 0 else ((zb,) if face > 0 else (za,))):        # tyre sidewalls
            if spoked:
                r0 = (cx + (p0[0]-cx)*0.88, cy + (p0[1]-cy)*0.88, z)
                r1 = (cx + (p1[0]-cx)*0.88, cy + (p1[1]-cy)*0.88, z)
                vs.extend((r0, p0+(z,), p1+(z,), r0, p1+(z,), r1))
                cs.extend([tyre*0.85] * 6)
            else:
                vs += [(cx, cy, z), p0 + (z,), p1 + (z,)]
                cs += [tyre * 0.8] * 3
    for z, sg in ((zb + 0.012, 1), (za - 0.012, -1)):
        if face in (0, sg):
            n0 = len(vs)
            _wheel_face(vs, cs, cx, cy, 0.0, R, rim, hub)
            for i in range(n0, len(vs)):                         # lift the layers off the tyre, away from the wheel centre plane
                x_, y_, zz = vs[i]
                vs[i] = (x_, y_, z + sg * zz)
    return np.array(vs, np.float32), np.array(cs, np.float32)


_GLYPH = {"П": ("1111", "1001", "1001", "1001", "1001"), "О": ("0110", "1001", "1001", "1001", "0110"),
          "Л": ("0111", "0101", "0101", "0101", "1001"), "И": ("1001", "1001", "1011", "1101", "1001"),
          "Ц": ("1001", "1001", "1001", "1111", "0001"), "Ј": ("0011", "0001", "0001", "1001", "0110"),
          "А": ("0110", "1001", "1111", "1001", "1001")}


def _truck_cab(parts, box, quad, A, gl, body_c, L, W, y0, belt, roof, cl, ex):
    """Cab-over lorry cab: raked windscreen, side windows, grille and lamps, bumper, mirrors, steps, tanks, exhaust."""
    def poly(pts, n, col):
        if ex == "tow" and np.dot(np.cross(np.subtract(pts[1],pts[0]), np.subtract(pts[2],pts[0])),n)<0:
            pts = pts[::-1]
        v = np.array([q for k in range(1, len(pts) - 1) for q in (pts[0], pts[k], pts[k + 1])], np.float32)
        parts.append((v, np.tile(A(col) * _shade(A(n)), (len(v), 1)), True))

    xf, cw = L / 2, W * 0.98
    yb, ys, yt, rk = belt - 0.05, belt + 0.85, roof, 0.45
    rk = {"armytruck": 0.12, "fire": 0.28, "tanker": 0.38, "garbage": 0.34,
          "mixer": 0.50, "cargo": 0.35, "semi": 0.48}.get(ex, rk)
    xr = xf - cl
    prof = [(xf - 0.02, yb), (xf - 0.02, ys), (xf - 0.02 - rk, yt), (xr, yt), (xr, yb)]
    dark, chrome = (30, 30, 34), (196, 198, 204)
    for s in (-1, 1):
        poly([(x, y, s * cw / 2) for x, y in prof], (0, 0, s), body_c)
        zz = s * (cw / 2 + 0.012)
        poly([(xf - 0.5, ys + 0.12, zz), (xf - 1.45, ys + 0.12, zz), (xf - 1.45, yt - 0.2, zz), (xf - 0.72, yt - 0.2, zz)], (0, 0, s), gl((0, 0, s)))
        quad((xf - 1.5, yb + 0.05, zz), (0.03, 0, 0), (0, yt - yb - 0.1, 0), (0, 0, s), dark)                 # door seam
        quad((xf - 1.38, ys - 0.05, zz + 0.004), (0.18, 0, 0), (0, 0.05, 0), (0, 0, s), chrome)               # handle
        box(xf - 0.28, ys - 0.2, s * (cw / 2 + 0.2), 0.08, 0.6, 0.16, dark)                                   # mirror
        box(xf - 0.8, y0 + 0.02, s * (cw / 2 + 0.05), 0.5, 0.07, 0.22, dark)                                  # step
        box(xr - 0.6, y0 - 0.02, s * (W / 2 - 0.2), 1.1, 0.55, 0.36, (190, 192, 198))                         # fuel tank
        quad((xf - 0.02 - 0.02, yb + 0.4, s * cw * 0.40 - 0.12 + 0.0), (0, 0, 0.24), (0, 0.2, 0), (1, 0, 0), (255, 244, 180))   # headlamp
        quad((xf + 0.01, ys - 0.38, s * cw * 0.40 - 0.12), (0, 0, 0.24), (0, 0.22, 0), (1, 0, 0), (255, 244, 180))
    quad((xf - 0.02, yb, -cw / 2), (0, 0, cw), (0, ys - yb, 0), (1, 0, 0), body_c)                            # lower front
    quad((xf + 0.012, yb + 0.22, -cw * 0.3), (0, 0, cw * 0.6), (0, ys - yb - 0.4, 0), (1, 0, 0), (28, 28, 32), 2, 1)   # grille
    bars = {"armytruck": 5, "fire": 3, "cargo": 2, "semi": 3, "tanker": 4, "garbage": 2, "mixer": 3}.get(ex, 3)
    trim = chrome if ex in ("fire", "tanker") else (77, 81, 85)
    for k in range(bars):
        quad((xf + 0.016, yb + 0.27 + k * (0.39 / bars), -cw * 0.3), (0, 0, cw * 0.6), (0, 0.032, 0), (1, 0, 0), trim)
    if ex in ("cargo", "semi", "garbage", "mixer"):
        quad((xf+0.022, yb+0.51, -cw*0.26), (0,0,cw*0.52), (0,0.036,0), (1,0,0), (185,192,200))
    poly([(xf - 0.02, ys, -cw / 2), (xf - 0.02, ys, cw / 2), (xf - 0.02 - rk, yt, cw / 2), (xf - 0.02 - rk, yt, -cw / 2)], (0.9, 0.45, 0), body_c)   # screen surround
    g0 = (xf - 0.005, ys + 0.1, cw / 2 - 0.1)
    poly([(g0[0], g0[1], -g0[2]), (g0[0], g0[1], g0[2]), (g0[0] - rk + 0.07, yt - 0.12, g0[2]), (g0[0] - rk + 0.07, yt - 0.12, -g0[2])], (0.9, 0.45, 0), gl((1, 0.4, 0)))
    poly([(xf - 0.02 - rk, yt, -cw / 2), (xf - 0.02 - rk, yt, cw / 2), (xr, yt, cw / 2), (xr, yt, -cw / 2)], (0, 1, 0), body_c * 1.08)
    quad((xr - 0.004, yb, -cw / 2), (0, 0, cw), (0, yt - yb, 0), (-1, 0, 0), body_c * 0.9)
    box(xf + 0.03, y0, 0, 0.28, 0.4, cw + 0.06, (74, 76, 82))                                                 # bumper
    quad((xf + 0.172, y0 + 0.08, -0.25), (0, 0, 0.5), (0, 0.14, 0), (1, 0, 0), (236, 236, 230))
    box(xf - 0.2, yt, 0, 0.35, 0.1, cw * 0.92, tuple(body_c * 0.85))                                          # sun visor
    for z in (-0.6, -0.3, 0.0, 0.3, 0.6):
        box(xf - 0.25, yt + 0.1, z, 0.08, 0.1, 0.16, (255, 170, 30))                                          # roof marker lamps
    if ex in ("semi", "tanker"):
        box(xr + 0.25, yt, 0, 0.7, 0.55, cw * 0.78, tuple(body_c * 1.05))                                     # roof deflector
        for s in (-1, 1):
            box(xr - 0.14, belt, s * (cw / 2 - 0.15), 0.12, 2.3, 0.12, chrome)                                # exhaust stacks
    for s in (-1, 1):                                                                                          # mudflaps behind the last axle
        box(-L * 0.36 - 0.55, y0 - 0.05, s * (W / 2 - 0.3), 0.04, 0.45, 0.5, dark)


def _crew_bed(ex, xb, x1, belt, W, top_h, box, quad):
    """Load bed of the road-crew trucks (crews.py): the paint truck's tanks and spray boom, the arrow-board truck's lamp panel and
    crash cushion, the cone truck's stacked cones.  xb..x1 is the bed's length (x), belt its floor, W the body width."""
    cl = x1 - xb
    mid = (x1 + xb) / 2
    dark, amber, white, red = (44, 46, 52), (255, 168, 24), (244, 244, 240), (214, 40, 36)
    box(mid, belt, 0, cl, 0.16, W * 0.96, (52, 54, 60))                                          # flat bed
    for s in (-1, 1):                                                                            # rails along the bed
        box(mid, belt + 0.16, s * W * 0.46, cl, 0.22, 0.05, (230, 190, 30))
    for k in range(6):                                                                           # chevron panel on the tail: red / white
        cc = red if k % 2 == 0 else white
        quad((xb - 0.014, belt + 0.1 + k * 0.1, -W * 0.48), (0, 0, W * 0.96), (0, 0.1, 0), (-1, 0, 0), cc)
    if ex == "linepaint":
        for k, (zc, col) in enumerate(((-0.55, white), (0.55, (240, 200, 40)))):                 # two paint tanks, white and yellow
            box(xb + cl * 0.30, belt + 0.16, zc, cl * 0.38, 0.95, 0.9, (150, 154, 160))
            box(xb + cl * 0.30, belt + 0.62, zc, cl * 0.385, 0.3, 0.905, col)
            box(xb + cl * 0.30, belt + 1.11, zc, 0.5, 0.12, 0.5, (96, 100, 108))                 # filler hatch
        box(xb + cl * 0.68, belt + 0.16, -0.5, cl * 0.22, 0.7, 0.8, (70, 74, 80))                # glass-bead hopper
        box(xb + cl * 0.68, belt + 0.16, 0.45, cl * 0.22, 0.5, 0.7, (216, 106, 28))              # compressor
    elif ex == "arrowboard":
        box(xb + 0.55, belt + 0.16, 0, 0.28, 1.0, 0.28, (80, 84, 90))                           # mast
        pw, ph, y0 = W * 0.9, 1.3, belt + 1.1
        box(xb + 0.45, y0, 0, 0.12, ph, pw, (22, 22, 24))                                       # the black board, facing backwards
        lamps = [(-0.38 + k * 0.1, 0.0) for k in range(8)] + [(0.30 - k * 0.07, 0.07 * (k + 1) * s_) for k in range(3) for s_ in (-1, 1)]
        for zr, yr in lamps:                                                                    # arrow of amber lamps pointing to the right
            quad((xb + 0.385, y0 + ph * 0.5 + yr * 1.4 - 0.05, zr * pw - 0.05), (0, 0, 0.1), (0, 0.1, 0), (-1, 0, 0), amber)
        box(xb - 0.5, y0 - 0.7, 0, 0.9, 0.7, W * 0.9, (236, 190, 30))                           # crash cushion hung on the tail
        for k in range(4):
            quad((xb - 0.955, y0 - 0.7, -W * 0.45 + k * W * 0.225), (0, 0, W * 0.112), (0, 0.7, 0), (-1, 0, 0), (30, 30, 34))
    elif ex == "conetruck":
        for col_i in range(7):                                                                  # stacked cones in their rack
            xx = xb + 0.7 + col_i * (cl - 1.5) / 6
            for zz in (-0.62, 0.0, 0.62):
                box(xx, belt + 0.16, zz, 0.36, 0.34, 0.36, (240, 110, 30))
                box(xx, belt + 0.50, zz, 0.26, 0.34, 0.26, (240, 110, 30))
                box(xx, belt + 0.66, zz, 0.28, 0.07, 0.28, (240, 240, 236))
        for s in (-1, 1):
            box((x1 + xb) / 2, belt + 0.16, s * W * 0.46, cl * 0.96, 0.8, 0.04, (150, 154, 160))  # rack sides
        box(xb + 0.35, belt + 0.16, 0, 0.7, 0.05, W * 0.8, (36, 38, 42))                         # the roller chute off the back
        box(xb + 0.3, belt + 0.16, 0, 0.2, 1.3, 0.2, (80, 84, 90))                               # mast of the arrow board over the cones
        pw = W * 0.9
        box(xb + 0.25, belt + 1.4, 0, 0.1, 1.0, pw, (22, 22, 24))                                # the black board, facing backwards
        for zr in [-0.38 + k * 0.1 for k in range(8)] + [0.30, 0.23, 0.16]:
            for yr in ((0.0,) if zr < 0.3 else (-0.07 * (0.37 - zr) * 10, 0.07 * (0.37 - zr) * 10)):
                quad((xb + 0.195, belt + 1.9 + yr - 0.05, zr * pw - 0.05), (0, 0, 0.1), (0, 0.1, 0), (-1, 0, 0), (255, 168, 24))


def _police_light_parts(kind, parts, roof_y):
    """Physical red and blue light modules on the roof and at the windshield base."""
    name = V.IDS[kind]
    if not carbody.has(name):
        return
    L, _, _, belt, _ = visual_dims(kind)
    profile = carbody.spec(name, L)
    roof_cx = carbody.layout(name, L)["cx"]
    cowl_x = L * 0.5 - profile["fc"] * L + 0.035
    cowl_y = belt + profile["dc"]

    def add_box(cx, cy, cz, sx, sy, sz, color):
        for _face, (verts, normal) in box_faces(cx, cy, cz, sx, sy, sz).items():
            rgb = np.array(color, np.float32) * _shade(np.array(normal, np.float32))
            parts.append((verts, np.tile(rgb, (len(verts), 1)), True))

    red, blue = (222, 37, 42), (45, 92, 238)
    add_box(roof_cx, roof_y + 0.025, 0, 0.16, 0.05, 1.02, (34, 36, 42))
    for z, color in ((-0.27, red), (0.27, blue)):
        add_box(roof_cx, roof_y + 0.125, z, 0.20, 0.15, 0.42, color)
    add_box(cowl_x, cowl_y + 0.022, 0, 0.14, 0.044, 0.60, (34, 36, 42))
    for z, color in ((-0.27, red), (0.27, blue)):
        add_box(cowl_x, cowl_y + 0.095, z, 0.12, 0.10, 0.22, color)


def _extras(kind, st, ex, L, W, y0, belt, roof, top_h, cx, cl, cw, body_c, accent, parts, box, quad, cab_ref=None):
    """Body-specific add-ons: cargo boxes, sirens, ladders, luggage, logos. `box`/`quad` are car_arrays' helpers."""
    xb, xf = -L / 2, L / 2
    bar = lambda x, z, c1, c2: (box(x, top_h if st == "truck" else roof, z - 0.3, 0.3, 0.14, 0.55, c1),
                                box(x, top_h if st == "truck" else roof, z + 0.3, 0.3, 0.14, 0.55, c2))
    if ex == "semi":                                                       # tractor unit: fifth-wheel plate on the chassis
        box(xb + 1.35, belt, 0, 1.5, 0.14, W * 0.8, (40, 42, 46))
        return
    if st == "truck":                                                      # cargo box behind the cab
        x1 = cx - cl / 2 - 0.12
        cgl, cgx = x1 - xb, (x1 + xb) / 2
        col = tuple(body_c)
        if ex == "garbage":
            col = (40, 130, 70)
        if ex == "armytruck":
            col = (70, 82, 48)                                             # canvas tarp over the cargo bed
        if ex == "tow":
            for y in (1.45,1.53,1.61,1.69,1.77):
                box(xf+.04, y, 0, .046,.036,1.28,(55,60,67))
            box(cx, roof, 0, .32, .13, 1.65, (48,56,70))
            box(cgx, 1.12, 0, cgl, .08, W, (60,66,74))
            for side in (-1, 1):
                box(cx, 1.19, side*W*.49, cl*.89, .32, .035, (29,68,153))
                box(-1.18, .88, side*1.05, 4.65, .21, .12, (48,63,91))
                box(-.18, .56, side*.91, 1.24, .55, .4, (65,77,95))
                box(-.18, .63, side*1.12, .32, .06, .05, (204,207,208))
                for k in range(6):
                    box(-.6+k*.07,.75,side*1.117,.03,.13,.017,(31,38,43))
        elif ex == "tanker":
            tank_top = top_h - 0.09
            tank_bottom = belt + 0.13
            mid = (tank_top + tank_bottom) / 2
            rings = [
                _ring(W*0.45*scale, mid + (tank_bottom-mid)*scale, mid+(tank_top-mid)*scale, x, 16)
                for x, scale in ((xb+0.10, 0.86), (xb+0.39, 1.0), (x1-0.27, 1.0), (x1-0.025, 0.86))
            ]
            shell = _loft(rings)
            _tri_parts(shell, lambda q: (164, 42, 46) if abs(q[1]-mid) < 0.19 else (196, 200, 208),
                       parts, lambda q: (q[0], mid, 0), True)
            for ix, sign in ((0, -1), (-1, 1)):
                ring = rings[ix]
                _tri_parts([(ring[0], a, b) for a, b in zip(ring[1:], ring[2:])], lambda q: (191, 196, 203),
                           parts, lambda q: (q[0]-sign, mid, 0))
            box(cgx, belt, 0, cgl*0.85, 0.22, W*0.55, (70, 73, 79))
            for x in (cgx-cgl*0.22, cgx+cgl*0.22):
                box(x, tank_top-0.04, 0, 0.33, 0.12, 0.47, (124, 129, 137))
        elif ex == "mixer":                                               # drum: a revolved, rear-high cone-cylinder with a spiral stripe
            u_r = ((0.0, 0.55), (0.12, 0.88), (0.35, 0.95), (0.65, 0.95), (0.88, 0.7), (1.0, 0.3))
            xa, xz = xb + 0.25, x1 - 0.25
            n = 14
            ring = lambda u, r: [(xa + (xz - xa) * (1 - u), belt + 1.15 + 0.2 * u + r * math.cos(2 * math.pi * k / n), r * math.sin(2 * math.pi * k / n) * 1.0) for k in range(n)]
            rings = [ring(1 - u, r) for u, r in u_r]
            for i in range(len(rings) - 1):
                for k in range(n):
                    k2 = (k + 1) % n
                    a, b, c2, d = rings[i][k], rings[i + 1][k], rings[i + 1][k2], rings[i][k2]
                    mid = np.array([(a[j] + c2[j]) / 2 for j in range(3)], np.float32)
                    nn = np.array((0.0, mid[1] - (belt + 1.2), mid[2]), np.float32)
                    nn /= max(1e-6, float(np.linalg.norm(nn)))
                    stripe = (k + i) % 4 == 0
                    cc = np.array((240, 240, 238) if stripe else (236, 140, 40), np.float32) * _shade(nn)
                    v = np.array([a, b, c2, a, c2, d], np.float32)
                    parts.append((v, np.tile(cc, (6, 1)), True))
            box(xb + 0.5, belt + 0.55, 0, 1.0, 1.0, W * 0.6, (60, 62, 66))        # drum frame / hopper
            box(xz - 0.15, belt + 0.05, 0, 0.5, 0.7, W * 0.7, (200, 120, 36))      # drum support behind the cab
        elif ex in ("linepaint", "arrowboard", "conetruck"):
            _crew_bed(ex, xb, x1, belt, W, top_h, box, quad)
        else:
            from_h = top_h - belt if ex != "fire" else 1.5
            for name, (v, n) in box_faces(cgx, belt, 0, cgl, from_h, W * 0.96, 6, 3, 3).items():
                parts.append((v, np.tile(np.array(col, np.float32) * _shade(np.array(n, np.float32)), (len(v), 1)), True))
            if ex == "armytruck":                                          # tarp hoops showing through the canvas, tailgate
                for k in range(5):
                    xk = xb + 0.3 + k * (cgl - 0.6) / 4
                    for sd in (-1, 1):
                        quad((xk - 0.04, belt + 0.1, sd * (W * 0.48 + 0.012)), (0.08, 0, 0), (0, from_h - 0.15, 0), (0, 0, sd), (52, 62, 36))
                    quad((xk - 0.04, top_h + 0.004, -W * 0.48), (0.08, 0, 0), (0, 0, W * 0.96), (0, 1, 0), (52, 62, 36))
                quad((xb - 0.012, belt, -W * 0.48), (0, 0, W * 0.96), (0, 0.5, 0), (-1, 0, 0), (60, 70, 42))
            if ex == "garbage":
                box(xb - 0.1, belt + 0.1, 0, 0.5, 1.6, W * 0.8, (30, 90, 50))
                for s in (-1, 1):
                    quad((xb + 0.4, belt + 0.8, s * (W * 0.48 + 0.01)), (cgl - 0.8, 0, 0), (0, 0.25, 0), (0, 0, s), (30, 100, 56))
            if ex == "fire":
                for s in (-1, 1):
                    box(cgx, belt + 1.5, s * 0.4, cgl * 0.82, 0.06, 0.08, (210, 210, 214))
                for k in range(6):
                    box(xb + 0.8 + k * (cgl - 1.2) / 5, belt + 1.5, 0, 0.06, 0.05, 0.8, (210, 210, 214))
                for s in (-1, 1):
                    for k in range(3):
                        quad((xb + 0.5 + k * cgl * 0.3, belt + 0.1, s * (W * 0.48 + 0.01)), (cgl * 0.27, 0, 0), (0, 1.1, 0), (0, 0, s), (176, 178, 184))
        if ex == "fire":
            bar(cx, 0.0, (230, 40, 40), (40, 90, 230))
        elif ex in ("linepaint", "arrowboard", "conetruck"):
            bar(cx, 0.0, (255, 168, 24), (255, 168, 24))                                   # amber beacons
        return
    if st == "tractor":
        box(xf - 0.8, belt + 0.5, 0, 0.12, 1.0, 0.12, (30, 30, 34))        # exhaust
        for s_ in (-1, 1):                                                  # rear mudguards over the big wheels, a step below them
            box(-L * 0.28, 1.78, s_ * (W / 2 - 0.12), 1.5, 0.07, 0.5, tuple(body_c * 0.9))
        for s in (-1, 1):
            box(xf + 0.02, belt - 0.2, s * 0.4, 0.06, 0.2, 0.25, (255, 244, 180))
        return
    if ex == "roofload":                                                   # Gastarbeiter luggage + mattress
        box(cx - 0.1, roof, 0.0, cl * 0.55, 0.42, cw * 0.55, (120, 84, 50))
        box(cx + 0.55, roof, 0.18, 0.55, 0.32, 0.5, (86, 100, 124))
        box(cx - 0.2, roof + 0.42, 0.0, cl * 0.7, 0.2, cw * 0.6, (206, 214, 232))
        for k in (-0.5, 0.0, 0.5):
            quad((cx + k * cl * 0.4, roof + 0.62, -cw * 0.3), (0.05, 0, 0), (0, 0, cw * 0.6), (0, 1, 0), (40, 40, 44))
    elif ex == "marica":                                                   # dark blue police van, ПОЛИЦИЈА in big white letters on both sides
        _police_light_parts(kind, parts, roof)
        cell, gap = 0.09, 0.09
        word = [_GLYPH[ch] for ch in "ПОЛИЦИЈА"]
        x0 = -0.5 * len(word) * (4 * cell + gap) - 0.3
        for sd in (-1, 1):
            for gi, g in enumerate(word):
                for r, row in enumerate(g):
                    for cI, bit in enumerate(row):
                        if bit == "1":
                            cc = cI if sd == 1 else 3 - cI                  # the left side is read the other way round:
                            gj = gi if sd == 1 else len(word) - 1 - gi      # the letters mirrored and in the reverse order
                            quad((x0 + gj * (4 * cell + gap) + cc * cell, belt - 0.08 - (r + 1) * cell, sd * (W / 2 + 0.014)), (cell, 0, 0), (0, cell, 0), (0, 0, sd), (246, 246, 250))
    elif ex == "army":                                                     # olive drab: jerrycans on the tail, whip antenna, black grille guard
        box(xb - 0.12, y0 + 0.25, -W * 0.25, 0.16, 0.45, 0.3, (60, 70, 42))
        box(xb - 0.12, y0 + 0.25, W * 0.25, 0.16, 0.45, 0.3, (60, 70, 42))
        box(xb + 0.25, roof, W * 0.4, 0.04, 1.6, 0.04, (24, 24, 26))
        box(xf + 0.12, y0 + 0.05, 0, 0.08, belt - y0 - 0.05, W * 0.8, (30, 32, 30))
        for s in (-1, 1):                                                  # small national flag on the doors
            _flag_plate(lambda u, v, d: (cx + 0.03 + 0.40 * u, belt - 0.31 + 0.20 * v, s * (W / 2 + 0.014 + d)), parts)
    elif ex == "police":
        _police_light_parts(kind, parts, roof)
        for s in (-1, 1):
            quad((xb + 0.3, belt - 0.5, s * (W / 2 + 0.012)), (L - 0.6, 0, 0), (0, 0.34, 0), (0, 0, s), (30, 70, 180))
    elif ex == "ambulance":
        for s in (-1, 1):
            quad((xb + 0.2, belt - 0.4, s * (W / 2 + 0.012)), (L - 0.4, 0, 0), (0, 0.22, 0), (0, 0, s), (200, 30, 30))
            quad((cx - 0.5, belt + 0.55, s * (W / 2 + 0.014)), (1.0, 0, 0), (0, 0.28, 0), (0, 0, s), (210, 30, 30))
            quad((cx - 0.14, belt + 0.19, s * (W / 2 + 0.014)), (0.28, 0, 0), (0, 0.9, 0), (0, 0, s), (210, 30, 30))
        quad((cx - 0.6, roof + 0.004, -0.15), (1.2, 0, 0), (0, 0, 0.3), (0, 1, 0), (210, 30, 30))
        quad((cx - 0.15, roof + 0.005, -0.6), (0.3, 0, 0), (0, 0, 1.2), (0, 1, 0), (210, 30, 30))
        bar(cx + cl * 0.35, 0.0, (40, 90, 230), (40, 90, 230))
    elif ex == "post":
        for s in (-1, 1):
            quad((xb + 0.2, belt - 0.3, s * (W / 2 + 0.012)), (L - 0.4, 0, 0), (0, 0.32, 0), (0, 0, s), (200, 30, 30))
    elif ex in ("logo", "burek", "icecream"):
        lc = {"logo": (240, 130, 30), "burek": (150, 80, 40), "icecream": (230, 90, 140)}[ex]
        for s in (-1, 1):
            quad((cx - cl * 0.3, belt + 0.1, s * (cw / 2 + 0.02)), (cl * 0.6, 0, 0), (0, roof - belt - 0.3, 0), (0, 0, s), lc)
        if ex == "burek":
            box(cx, roof, 0, 0.9, 0.35, 0.9, (196, 130, 60))
        if ex == "icecream":
            box(cx, roof, 0, 0.5, 0.5, 0.5, (240, 220, 160))
            box(cx, roof + 0.5, 0, 0.7, 0.3, 0.7, (250, 250, 250))
    elif ex == "spoiler":
        box(xb + 0.3, belt + 0.02, 0, 0.3, 0.07, W * 0.86, (20, 20, 24))
        for s in (-1, 1):
            box(xb + 0.3, belt - 0.05, s * W * 0.3, 0.1, 0.1, 0.06, (20, 20, 24))
        quad((xb + 0.1, belt + 0.004, -0.14), (L * 0.28, 0, 0), (0, 0, 0.28), (0, 1, 0), (240, 240, 240))
    elif ex == "ribbons":
        for k in (-1, 0, 1):
            box(xf - 0.9, belt + 0.01, k * 0.45, 1.2, 0.04, 0.12, (250, 250, 250))
        box(xf - 1.5, belt + 0.04, 0, 0.3, 0.2, 0.3, (240, 150, 190))
        quad((xb + 0.1, belt + 0.004, -0.5), (0.8, 0, 0), (0, 0, 1.0), (0, 1, 0), (242, 214, 228))
    elif ex == "coach":
        for s in (-1, 1):
            quad((xb + 0.3, y0 + 0.1, s * (W / 2 + 0.012)), (L - 0.6, 0, 0), (0, 0.4, 0), (0, 0, s), (200, 40, 40))
        box(cx - 2.0, roof, 0, 1.6, 0.25, 1.4, (190, 192, 196))


_BIKE_RIMS = {"bike": ("spoked", 12), "kick": ("alloy", 3), "moped": ("spoked", 9), "scooter": ("alloy", 3)}


def _bike_parts(ex, body_c, A, box, quad, parts, bake=True):
    """Two-wheelers (x forward, y up, z right), no rider. ex = bike | moped | scooter | kick."""
    dark, steel, tyre, hub = (36, 36, 40), (150, 152, 158), A((24, 24, 26)), A((170, 170, 176))
    bc = tuple(body_c)

    def wheel(x, r, wd):
        if bake:                                                  # else the renderer draws them spinning (bike_wheels)
            v, c = _cyl(x, r, 0.0, r, wd, tyre, hub, rim=_BIKE_RIMS[ex])
            parts.append((v, c, False))

    if ex == "bike":
        wheel(0.62, 0.34, 0.05)
        wheel(-0.62, 0.34, 0.05)
        for a, b, radius, color in (
            ((-0.32, 0.73, 0), (0.47, 0.79, 0), 0.022, bc),
            ((-0.24, 0.33, 0), (0.47, 0.78, 0), 0.026, bc),
            ((-0.24, 0.33, 0), (-0.32, 0.73, 0), 0.022, bc),
            ((-0.62, 0.34, 0), (-0.32, 0.73, 0), 0.018, bc),
            ((-0.62, 0.34, 0), (-0.24, 0.33, 0), 0.018, bc),
            ((0.62, 0.34, 0), (0.47, 0.78, 0), 0.022, steel),
        ):
            _tri_parts(_tube(a, b, radius, 4), lambda q: color, parts)
        box(0.5, 0.88, 0, 0.05, 0.05, 0.5, dark)                  # handlebar
        box(0.5, 0.64, 0, 0.04, 0.26, 0.04, steel)                # stem
        box(-0.32, 0.73, 0, 0.029, 0.13, 0.029, steel)
        box(-0.3, 0.855, 0, 0.26, 0.07, 0.12, dark)                # saddle
        box(0.02, 0.28, 0, 0.18, 0.18, 0.05, steel)               # chainring
        box(0.6, 0.72, 0, 0.08, 0.1, 0.11, (236, 232, 210))       # lamp (one, on the centre line, like a real bike)
        quad((0.642, 0.73, -0.045), (0, 0, 0.09), (0, 0.08, 0), (1, 0, 0), (255, 244, 180))
        box(-0.44, 0.74, 0, 0.05, 0.06, 0.09, (210, 30, 30))      # rear reflector / tail light under the saddle
    elif ex == "kick":
        wheel(0.46, 0.14, 0.05)
        wheel(-0.46, 0.14, 0.05)
        box(-0.025, 0.121, 0, 0.79, 0.065, 0.157, dark)
        box(-0.029, 0.187, 0, 0.67, 0.009, 0.145, (57, 60, 66))                 # deck
        _tri_parts(_tube((0.46, 0.14, 0), (0.33, 1.05, 0), 0.026, 6), lambda q: steel, parts)
        box(0.33, 1.02, 0, 0.05, 0.05, 0.5, dark)                 # bars
        box(-0.5, 0.22, 0, 0.18, 0.04, 0.2, bc)                   # brake plate
        box(0.37, 0.9, 0, 0.05, 0.08, 0.1, (236, 232, 210))       # lamp on the column
        quad((0.397, 0.91, -0.04), (0, 0, 0.08), (0, 0.06, 0), (1, 0, 0), (255, 244, 180))
        box(-0.58, 0.18, 0, 0.03, 0.06, 0.14, (210, 30, 30))      # tail light on the brake plate
    else:
        mo = ex == "moped"
        r = 0.27 if mo else 0.24
        wheel(0.68, r, 0.1)
        wheel(-0.68, r, 0.1)
        if mo:
            box(-0.05, 0.33, 0, 0.58, 0.071, 0.11, dark)
            box(-0.36, 0.63, 0, 0.46, 0.12, 0.16, bc)             # fuel tank below the saddle
            for side in (-1,1):
                quad((-0.66, r, side*0.080), (0.31,0.36,0), (0.037,0,0), (0,0,side), steel)
        else:
            box(-0.05, 0.249, 0, 0.81, 0.128, 0.29, dark)
            box(-0.48, 0.49, 0, 0.62, 0.235, 0.32, bc)
        if mo:
            _tri_parts(_tube((-0.31, 0.40, 0), (0.48, 0.82, 0), 0.052, 6), lambda q: bc, parts)
            _tri_parts(_tube((0.68, r, 0), (0.48, 0.84, 0), 0.023, 4), lambda q: steel, parts)
        else:
            box(0.48, 0.34, 0, 0.15, 0.65, 0.37, bc)               # scooter leg shield
            box(-0.40, 0.35, 0, 0.31, 0.245, 0.28, bc)              # under-seat fairing
            points = [(0.68 + (r + 0.04) * math.cos(a), r + (r + 0.04) * math.sin(a))
                      for a in np.linspace(0.49, 2.62, 5)]
            fender = [((x, y, -.069), (x, y, .069)) for x, y in points]
            tris = []
            for (a, b), (c, d) in zip(fender, fender[1:]):
                tris.extend(((a, c, d), (a, d, b)))
            _tri_parts(tris, lambda q: bc, parts, lambda q: (.68, r, q[2]))
        box(-0.28, 0.743 if mo else 0.688, 0, 0.51, 0.076, 0.21 if mo else 0.27, dark)   # seat
        if mo:
            _tri_parts(_tube((0.46, 0.77, 0), (0.55, 1.01, 0), 0.035, 5), lambda q: steel, parts)
        box(0.55, 0.98, 0, 0.1, 0.07, 0.62, dark)                 # handlebar
        box(0.62, 0.96, 0, 0.12, 0.14, 0.2, bc)                   # headlight housing
        quad((0.685, 0.9, -0.08), (0, 0, 0.16), (0, 0.1, 0), (1, 0, 0), (255, 244, 180))
        quad((-0.835, 0.55, -0.1), (0, 0, 0.2), (0, 0.1, 0), (-1, 0, 0), (210, 30, 30))
        box(-0.78, 0.36, 0, 0.055, 0.096, 0.16, (236, 236, 230))      # plate
        if mo:
            box(0.0, 0.5, 0.26, 0.5, 0.2, 0.1, steel)              # engine cover
        else:
            box(-0.72, 0.72, 0, 0.37, 0.035, 0.31, dark)
            box(-0.73, 0.755, 0, 0.36, 0.31, 0.375, bc)            # rack-mounted delivery top case
            box(-0.73, 1.052, 0, 0.378, 0.054, 0.395, bc)


_HELI_ST = [   # fuselage stations (x, half width, bottom y, top y), nose to the clamshell doors (MBB/Kawasaki BK117)
    (3.10, 0.34, 0.74, 1.22), (3.00, 0.55, 0.58, 1.42), (2.80, 0.72, 0.48, 1.62), (2.50, 0.85, 0.43, 1.83), (2.10, 0.93, 0.42, 2.00),
    (1.60, 0.96, 0.42, 2.11), (1.10, 0.97, 0.42, 2.16), (0.70, 0.97, 0.42, 2.18), (-0.20, 0.97, 0.44, 2.18), (-1.00, 0.96, 0.48, 2.17), (-1.70, 0.94, 0.56, 2.15),
    (-2.20, 0.90, 0.70, 2.12), (-2.45, 0.84, 0.86, 2.08), (-2.60, 0.70, 1.10, 2.02), (-2.70, 0.40, 1.45, 1.98)]


def _tri_parts(tris, colfn, parts, centre=None, quads=False):
    """Triangles (N,3,3) -> parts with smooth sun shading; normals turned away from `centre(p)` (a point inside the hull).
    quads: the triangles come in pairs (a loft): both halves of a quad take the colour of the quad's centre (clean edges)."""
    t = np.asarray(tris, np.float32)
    n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-9
    c = t.mean(1)
    if quads and len(c) % 2 == 0:
        c = np.repeat((c[0::2] + c[1::2]) / 2, 2, 0)
    if centre is not None:
        inside = np.array([centre(q) for q in c], np.float32)
        flip = np.einsum("ij,ij->i", n, c - inside) < 0
        n[flip] *= -1
        t[flip] = t[flip][:, [0, 2, 1]]                  # winding too: back-face culling keeps the outer side
    # Weld within this part only. Keep sharp folds and separate paint colours.
    pos = t.reshape(-1, 3)
    _, group = np.unique(pos.round(5), axis=0, return_inverse=True)
    group = group.ravel()
    face = np.repeat(n, 3, 0)
    sums = np.zeros_like(face)
    np.add.at(sums, group, face)
    smooth = sums[group]
    smooth /= np.maximum(np.linalg.norm(smooth, axis=1, keepdims=True), 1e-9)
    crease = np.sum(smooth * face, axis=1) < 0.82
    smooth[crease] = face[crease]
    col = np.repeat(np.array([colfn(q) for q in c], np.float32), 3, 0)
    parts.append((pos, col * _shade(smooth)[:, None], True, carmesh.pack_normals(smooth)))


def _ring(hw, yb, yt, x, k=24, e=2.6):
    out = []
    yc, hh = (yb + yt) / 2, (yt - yb) / 2
    for i in range(k):
        a = 2 * math.pi * i / k
        ca, sa = math.cos(a), math.sin(a)
        out.append((x, yc + hh * math.copysign(abs(sa) ** (2 / e), sa), hw * math.copysign(abs(ca) ** (2 / e), ca)))
    return out


def _loft(rings):
    tris = []
    k = len(rings[0])
    for r0, r1 in zip(rings, rings[1:]):
        for i in range(k):
            j = (i + 1) % k
            tris += [(r0[i], r1[i], r1[j]), (r0[i], r1[j], r0[j])]
    return tris


def _tube(p0, p1, r, k=8):
    """Round tube between two points (skids, struts)."""
    p0, p1 = np.array(p0, np.float32), np.array(p1, np.float32)
    d = p1 - p0
    d /= np.linalg.norm(d) + 1e-9
    a = np.array((0, 1, 0), np.float32) if abs(d[1]) < 0.9 else np.array((1, 0, 0), np.float32)
    u = np.cross(d, a)
    u /= np.linalg.norm(u)
    v = np.cross(d, u)
    ring = lambda p: [tuple(p + r * (math.cos(2 * math.pi * i / k) * u + math.sin(2 * math.pi * i / k) * v)) for i in range(k)]
    return _loft([ring(p0), ring(p1)])


def _heli_parts(body_c, A, box, quad, parts):
    """Medical helicopter (x forward, y up, z right), rotors left out (see rotor_model): lofted white fuselage with a red
    stripe, red crosses, tinted glazing, high tail boom, 2-blade tail rotor, end-plate stabiliser, engine hump (BK117), tubular skids. ~2600 triangles.
    (The police helicopter is the smaller _polheli_parts.)"""
    wh, red, dark, glass, grey = (240, 240, 244), (204, 30, 36), (44, 46, 52), (58, 86, 116), (176, 178, 186)
    st = _HELI_ST
    # finer stations in between (smooth hull)
    xs = []
    for (x0, *a0), (x1, *a1) in zip(st, st[1:]):
        for t in (0.0, 0.25, 0.5, 0.75):
            xs.append((x0 + (x1 - x0) * t, *[p + (q - p) * t for p, q in zip(a0, a1)]))
    xs.append(st[-1])
    rings = [_ring(hw, yb, yt, x) for x, hw, yb, yt in xs]
    x0, hw0, yb0, yt0 = st[0]                           # blunt, rounded bubble nose: a shrunken cap ring, then the centre
    ym = (yb0 + yt0) / 2
    hh0 = (yt0 - yb0) / 2
    caps = [_ring(hw0 * k, ym - 0.02 - hh0 * k, ym - 0.02 + hh0 * k, x0 + 0.16 * math.sqrt(1 - k * k)) for k in (0.3, 0.6, 0.85)]
    tip = [(x0 + 0.16, ym - 0.02, 0.0)] * len(rings[0])    # rounded radome dome
    hull = _loft([tip] + caps + rings)

    def at(x):                                         # hull section at x (linear between stations)
        if x >= xs[0][0]:
            return xs[0][1:]
        for (x0, *a0), (x1, *a1) in zip(xs, xs[1:]):
            if x1 <= x <= x0:
                t = (x0 - x) / (x0 - x1)
                return [p + (q - p) * t for p, q in zip(a0, a1)]
        return xs[-1][1:]

    def hull_col(q):
        x, y, z = q
        hw, yb, yt = at(x)
        f = (y - yb) / max(0.01, yt - yb)
        if x > 3.02:
            return wh                                      # radome nose cap
        if 1.15 < x and f > 0.44 and not (f > 0.93 and x < 1.9):
            if abs(z) < 0.075:
                return (222, 225, 229)
            return glass                                   # long sloping windscreen running down to the low nose
        if x > 2.15 and 0.14 < f < 0.38 and abs(z) > 0.18:
            return glass                                   # chin windows either side of the nose
        if (0.6 < x < 1.15 or -0.75 < x < -0.15) and 0.58 < f < 0.84 and abs(z) > hw * 0.8:
            return glass                                   # cockpit door and rear cabin windows
        if 0.30 < f < 0.42 and x > -2.4:
            return red                                     # livery stripe
        if f < 0.08:
            return grey                                    # belly
        return wh

    centre = lambda q: (q[0], sum(at(q[0])[1:]) / 2, 0.0)
    _tri_parts(hull, hull_col, parts, centre, True)
    rear = rings[-1]
    _tri_parts([(rear[0], rear[i], rear[i + 1]) for i in range(1, len(rear) - 1)], lambda q: wh, parts, lambda q: (q[0] + 1, q[1], 0))
    # high slim tail boom off the cabin roof, rising slightly to the tail rotor
    bx = [(-2.5, 0.34, 1.80), (-3.8, 0.26, 1.88), (-5.2, 0.21, 1.96), (-6.6, 0.18, 2.04), (-7.2, 0.16, 2.08)]
    brings = [_ring(r, y - r, y + r, x, 14, 2.0) for x, r, y in bx]
    _tri_parts(_loft(brings), lambda q: red if abs(q[1] - 1.78) < 0.05 and q[0] < -3.0 else wh, parts, lambda q: (q[0], 1.95, 0.0))
    # swept vertical fin with the tail rotor gearbox, and the horizontal stabiliser with canted end plates
    box(-7.05, 2.55, 0, 0.7, 0.85, 0.09, red)
    box(-7.35, 2.95, 0, 0.45, 0.3, 0.08, red)
    box(-7.25, 1.85, 0, 0.5, 0.35, 0.08, red)
    box(-7.0, 2.15, -0.14, 0.22, 0.22, 0.2, grey)
    box(-5.4, 2.0, 0, 0.6, 0.07, 2.2, wh)
    for sd in (-1, 1):
        box(-5.45, 2.05, sd * 1.1, 0.62, 0.62, 0.05, red)
    # engine cowling hump on the roof (two turbines side by side), oil-cooler grille at its back
    cw = [(1.0, 0.30, 2.14, 2.24), (0.5, 0.50, 2.14, 2.48), (-0.6, 0.58, 2.14, 2.62), (-1.8, 0.56, 2.12, 2.58), (-2.5, 0.40, 2.0, 2.36), (-2.75, 0.2, 1.98, 2.2)]
    crings = [_ring(hw, yb, yt, x, 16, 3.0) for x, hw, yb, yt in cw]
    _tri_parts(_loft(crings), lambda q: wh, parts, lambda q: (q[0], 2.3, 0.0), True)
    box(-2.1, 2.42, 0, 0.1, 0.18, 0.7, dark)
    # rotor mast, hub fairing, exhausts
    _tri_parts(_tube((-0.6, 2.55, 0), (-0.6, 2.85, 0), 0.16, 12), lambda q: dark, parts, lambda q: (-1.0, q[1], 0.0))
    for sd in (-1, 1):
        _tri_parts(_tube((-2.2, 2.4, sd * 0.3), (-2.7, 2.42, sd * 0.36), 0.11, 10), lambda q: dark, parts, lambda q: (q[0], 2.41, sd * 0.33))
    # red crosses on both sides of the cabin and on the cowling
    for sd in (-1, 1):
        zs = sd * 0.985
        quad((-0.05, 1.42, zs), (0.8, 0, 0), (0, 0.22, 0), (0, 0, sd), red)
        quad((0.24, 1.13, zs), (0.22, 0, 0), (0, 0.8, 0), (0, 0, sd), red)
        for xx in (-1.29, 0.59):
            quad((xx, 0.88, zs - sd * 0.012), (0.023, 0, 0), (0, 0.85, 0), (0, 0, sd), (112, 116, 121))
        quad((-1.22, 1.09, zs), (0.22, 0, 0), (0, 0.046, 0), (0, 0, sd), dark)  # sliding-door handle
        quad((-1.29, 0.87, zs - sd*0.012), (1.90, 0, 0), (0, 0.025, 0), (0, 0, sd), (163, 167, 170))
    box(1.6, 2.2, 0, 0.9, 0.03, 0.28, red)       # red cross on the cabin roof: what you see from above
    box(1.6, 2.2, 0, 0.28, 0.03, 0.9, red)
    # skids: two tubes with upturned toes, two cross tubes, steps
    for sd in (-1, 1):
        z = sd * 1.05
        _tri_parts(_tube((-1.7, 0.08, z), (1.9, 0.08, z), 0.06), lambda q: dark, parts, lambda q: (q[0], 0.08, z))
        _tri_parts(_tube((1.9, 0.08, z), (2.25, 0.3, z), 0.06), lambda q: dark, parts, lambda q: (q[0], q[1], z))
        for cx in (1.2, -0.9):
            _tri_parts(_tube((cx, 0.08, z), (cx, 0.42, sd * 0.7), 0.055), lambda q: dark, parts, lambda q: (cx, q[1], q[2] * 0.8))
        box(0.28, 0.32, sd * 0.98, 0.81, 0.043, 0.18, grey)
        quad((-0.62, 0.91, sd*0.983), (0.91, 0, 0), (0, 0.081, 0), (0, 0, sd), red)
    _tri_parts(_tube((1.2, 0.42, -0.7), (1.2, 0.42, 0.7), 0.055), lambda q: dark, parts, lambda q: (1.2, 0.42, q[2]))
    _tri_parts(_tube((-0.9, 0.42, -0.7), (-0.9, 0.42, 0.7), 0.055), lambda q: dark, parts, lambda q: (-0.9, 0.42, q[2]))
    # lights: landing light under the nose, beacons, nav lights
    box(2.7, 0.44, 0, 0.18, 0.1, 0.24, (255, 244, 180))
    box(-1.6, 2.6, 0.0, 0.14, 0.12, 0.14, (240, 40, 40))
    box(-7.5, 3.12, 0, 0.12, 0.08, 0.12, (240, 40, 40))
    box(-5.45, 2.4, 1.1, 0.08, 0.06, 0.08, (40, 220, 60))
    box(-5.45, 2.4, -1.1, 0.08, 0.06, 0.08, (240, 40, 40))


# main rotor mast (x, y), radius, tail rotor (x, y, z) and radius per helicopter kind (render.py places the spinning rotors from this)
HELI_ROT = {"medheli": ((-0.6, 2.9), 5.1, (-7.0, 2.15, -0.32), 0.98), "polheli": ((0.05, 2.28), 3.9, (-4.95, 1.62, 0.17), 0.58)}
for _kind, _name in enumerate(V.IDS):             # where the photo-derived fuselages carry their rotors
    if "rotor" in carmesh.index().get(_name, {}):
        _main, _radius, _tail, _small = carmesh.index()[_name]["rotor"]
        HELI_ROT[V.EXTRA[_kind]] = (tuple(_main), _radius, tuple(_tail), _small)

_POLHELI_ST = [   # light tactical helicopter (MD 500 / Little Bird class): round bubble cabin, stations (x, half width, bottom y, top y)
    (1.80, 0.30, 0.66, 1.16), (1.62, 0.50, 0.52, 1.38), (1.25, 0.65, 0.45, 1.60), (0.60, 0.71, 0.43, 1.70), (-0.20, 0.72, 0.43, 1.72),
    (-0.85, 0.68, 0.46, 1.66), (-1.35, 0.55, 0.60, 1.52), (-1.75, 0.34, 0.86, 1.40), (-1.95, 0.20, 1.02, 1.32)]


def _polheli_parts(body_c, A, box, quad, parts):
    """Police helicopter (x forward, y up, z right), rotors left out (rotor_model): a small blue tactical type with a round glazed cabin, thin
    tail boom with a T-tail, white thin stripe / roof band / fin tips, a sensor ball under the nose and ПОЛИЦИЈА in white on both sides. ~1500 triangles."""
    blue, white, dark, glass, grey = (28, 58, 138), (238, 240, 246), (44, 46, 52), (58, 86, 116), (176, 178, 186)
    xs = []
    for (x0, *a0), (x1, *a1) in zip(_POLHELI_ST, _POLHELI_ST[1:]):
        for t in (0.0, 0.33, 0.66):
            xs.append((x0 + (x1 - x0) * t, *[p + (q - p) * t for p, q in zip(a0, a1)]))
    xs.append(_POLHELI_ST[-1])
    rings = [_ring(hw, yb, yt, x, 20) for x, hw, yb, yt in xs]
    x0, hw0, yb0, yt0 = _POLHELI_ST[0]
    ym, hh0 = (yb0 + yt0) / 2, (yt0 - yb0) / 2
    caps = [_ring(hw0 * k, ym - hh0 * k, ym + hh0 * k, x0 + 0.14 * math.sqrt(1 - k * k), 20) for k in (0.3, 0.6, 0.85)]
    hull = _loft([[(x0 + 0.14, ym, 0.0)] * 20] + caps + rings)

    def at(x):
        if x >= xs[0][0]:
            return xs[0][1:]
        for (xa, *aa), (xb, *ab) in zip(xs, xs[1:]):
            if xb <= x <= xa:
                t = (xa - x) / max(1e-6, xa - xb)
                return [p + (q - p) * t for p, q in zip(aa, ab)]
        return xs[-1][1:]

    def hull_col(q):
        x, y, z = q
        hw, yb, yt = at(x)
        f = (y - yb) / max(0.01, yt - yb)
        if x > 1.30 and f > 0.34:
            return glass                                   # the big bubble windscreen
        if -0.95 < x < 1.30 and 0.46 < f < 0.88 and abs(z) > hw * 0.55:
            return glass                                   # door and cabin windows
        if 0.30 < f < 0.345:
            return white                                   # thin livery stripe
        if f < 0.08:
            return grey
        return blue

    centre = lambda q: (q[0], sum(at(q[0])[1:]) / 2, 0.0)
    _tri_parts(hull, hull_col, parts, centre, True)
    rear = rings[-1]
    _tri_parts([(rear[0], rear[i], rear[i + 1]) for i in range(1, len(rear) - 1)], lambda q: blue, parts, lambda q: (q[0] + 1, q[1], 0))
    # slim tail boom rising a little, vertical fin with a white tip, small T-stabiliser with white end plates
    bx = [(-1.9, 0.19, 1.17), (-2.9, 0.15, 1.24), (-3.9, 0.12, 1.31), (-4.8, 0.10, 1.38), (-5.1, 0.09, 1.40)]
    _tri_parts(_loft([_ring(r, y - r, y + r, x, 12, 2.0) for x, r, y in bx]), lambda q: blue, parts, lambda q: (q[0], 1.3, 0.0))
    box(-4.95, 1.78, 0, 0.5, 0.7, 0.07, blue)
    box(-5.02, 2.16, 0, 0.3, 0.08, 0.08, white)
    box(-4.95, 1.4, 0, 0.5, 0.07, 1.0, blue)
    for sd in (-1, 1):
        box(-4.95, 1.43, sd * 0.5, 0.46, 0.36, 0.04, white)
    box(-4.97, 1.62, -0.11, 0.18, 0.18, 0.14, grey)         # tail rotor gearbox
    # engine fairing on the roof behind the mast, mast, hub
    cw = [(0.9, 0.2, 1.66, 1.80), (0.3, 0.42, 1.68, 2.02), (-0.5, 0.46, 1.68, 2.08), (-1.2, 0.34, 1.60, 1.94), (-1.6, 0.14, 1.50, 1.68)]
    _tri_parts(_loft([_ring(hw, yb, yt, x, 14, 3.0) for x, hw, yb, yt in cw]), lambda q: blue, parts, lambda q: (q[0], 1.85, 0.0), True)
    _tri_parts(_tube((0.05, 1.95, 0), (0.05, 2.22, 0), 0.1, 10), lambda q: dark, parts, lambda q: (0.05, q[1], 0.0))
    for sd in (-1, 1):
        _tri_parts(_tube((-0.9, 1.95, sd * 0.2), (-1.4, 1.93, sd * 0.24), 0.07, 8), lambda q: dark, parts, lambda q: (q[0], 1.94, sd * 0.22))
    # white roof band with the red / blue light bar (ПОЛИЦИЈА on the cabin sides: livery.py)
    box(0.7, 1.72, 0, 0.8, 0.03, 0.1, white)
    box(0.55, 1.76, -0.11, 0.1, 0.06, 0.16, (220, 30, 30))
    box(0.55, 1.76, 0.11, 0.1, 0.06, 0.16, (40, 80, 230))
    # skids: two tubes with upturned toes and two cross tubes with struts to the cabin
    for sd in (-1, 1):
        z = sd * 0.86
        _tri_parts(_tube((-1.2, 0.08, z), (1.3, 0.08, z), 0.05), lambda q: dark, parts, lambda q: (q[0], 0.08, z))
        _tri_parts(_tube((1.3, 0.08, z), (1.65, 0.28, z), 0.05), lambda q: dark, parts, lambda q: (q[0], q[1], z))
        for cx in (0.85, -0.55):
            _tri_parts(_tube((cx, 0.08, z), (cx, 0.5, sd * 0.55), 0.045), lambda q: dark, parts, lambda q: (cx, q[1], q[2] * 0.8))
    for cx in (0.85, -0.55):
        _tri_parts(_tube((cx, 0.08, -0.86), (cx, 0.08, 0.86), 0.045), lambda q: dark, parts, lambda q: (cx, 0.08, q[2]))
    # sensor ball under the nose, landing light, beacons, nav lights
    box(1.35, 0.36, 0, 0.3, 0.26, 0.3, dark)
    box(1.62, 0.52, 0, 0.1, 0.08, 0.14, (255, 244, 180))
    box(-0.9, 1.98, 0, 0.1, 0.08, 0.1, (240, 40, 40))
    box(-5.1, 2.4, 0, 0.1, 0.06, 0.1, (240, 40, 40))
    box(-4.95, 1.46, 0.5, 0.06, 0.05, 0.06, (40, 220, 60))
    box(-4.95, 1.46, -0.5, 0.06, 0.05, 0.06, (240, 40, 40))


_CAMO = ((44, 56, 32), (104, 88, 58), (30, 34, 26))


def _camo_n(x, y, z):
    """Low-frequency noise of a point: which camouflage blotch it falls in (-1 base, else an index of _CAMO)."""
    n = math.sin(x * 1.7 + z * 0.9) + math.sin(y * 2.3 - x * 1.1 + 1.3) + math.sin(z * 2.1 + x * 0.6 + 2.0)
    return 0 if n > 0.95 else (1 if n < -1.1 else (2 if -0.15 < n < 0.0 else -1))


def _camo_parts(parts, body_c):
    """Paint the body-coloured triangles of an army vehicle in green / brown / black blotches (per triangle)."""
    bc = np.asarray(body_c, np.float32)
    for i, (v, c, d) in enumerate(parts):
        if len(v) < 3:
            continue
        cc = np.asarray(c, np.float32).copy()
        r = cc / np.maximum(bc, 1.0)
        body = (np.abs(r[:, 0] - r[:, 1]) < 0.12) & (np.abs(r[:, 1] - r[:, 2]) < 0.12)
        if not body.any():
            continue
        t = v[: len(v) - len(v) % 3].reshape(-1, 3, 3).mean(1)
        for k, q in enumerate(t):
            j = _camo_n(*q)
            if j >= 0 and body[k * 3]:
                cc[k * 3: k * 3 + 3] *= np.asarray(_CAMO[j], np.float32) / bc
        parts[i] = (v, cc, d)


A_ARMY = np.array((70, 82, 48), np.float32)
APC_TURRET = (0.62, 2.0)           # BTR-80 turret ring: x along the hull, height of the roof (local metres)
APC_TURRET = tuple(carmesh.index().get("BTR-80", {}).get("turret", APC_TURRET))
APC_TRACK = 1.21                   # half track of the BTR-80's wheels (track 2.41 m)
APC_STYLE = {"turret": "80", "camo": True, "covers": "open"}     # look of the БТР-80 (turret "80a" = 30 mm 2A72 outside, "80" = cone turret)


def _poly(pts, col, parts, centre=(0.0, 1.25, 0.0)):
    """Convex flat plate through `pts` (fan), shaded, facing away from `centre`."""
    c = np.asarray(centre, np.float32)
    _tri_parts([(pts[0], pts[k], pts[k + 1]) for k in range(1, len(pts) - 1)], lambda q: np.asarray(col, np.float32), parts, centre=lambda q: c)


def _flag_plate(at, parts):
    """The national flag as plates; at(u, v, d): the point u, v (-0.5 to 0.5 across the flag), d in front of the panel."""
    field = [(-140, -70), (140, -70), (140, 70), (-140, 70)]
    for k, (poly, col) in enumerate([(field, flagcloth.RED)] + flagcloth.shapes()):
        d = 0.0 if k == 0 else 0.004 + 0.003 * max(0, k - 8)              # the rays lie side by side, the ring and the disc over them
        _poly([at(x / 280, y / 140, d) for x, y in poly], col, parts)


def _disc(x, y, z, r, h, col, parts, k=16, axis="y"):
    """Short cylinder (hatch, port, lens): axis y (on a roof) or x (facing forward / back)."""
    if axis == "y":
        p0, p1 = (x, y, z), (x, y + h, z)
    else:
        p0, p1 = (x, y, z), (x + h, y, z)
    _tri_parts(_tube(p0, p1, r, k), lambda q: np.asarray(col, np.float32), parts, centre=lambda q: p0)
    ring = [tuple(np.asarray(p1) + (np.array((0, 0, r * math.cos(2 * math.pi * i / k)), np.float32) +
            (np.array((r * math.sin(2 * math.pi * i / k), 0, 0), np.float32) if axis == "y" else np.array((0, r * math.sin(2 * math.pi * i / k), 0), np.float32))))
            for i in range(k)]
    _tri_parts([(p1, ring[i], ring[(i + 1) % k]) for i in range(k)], lambda q: np.asarray(col, np.float32) * 0.92, parts,
               centre=lambda q: p0)


# hull rings of the BTR-80, left side bottom -> belt -> chamfer -> roof edge (x, y, half width); the right side mirrors them
_APC_RINGS = [
    [(3.80, 0.97, 0.52), (3.86, 1.02, 0.66), (3.84, 1.05, 0.62), (3.82, 1.07, 0.54)],      # nose edge
    [(3.00, 0.50, 0.90), (3.10, 1.22, 1.36), (2.62, 1.50, 1.12), (2.40, 1.62, 0.96)],      # glacis / lower nose plate break
    [(2.20, 0.48, 0.98), (2.20, 1.32, 1.45), (2.02, 1.88, 1.16), (1.96, 2.00, 1.00)],      # top of the vision-block plate
    [(-2.55, 0.48, 0.98), (-2.55, 1.32, 1.45), (-2.55, 1.88, 1.16), (-2.55, 2.00, 1.00)],  # end of the troop compartment
    [(-3.30, 0.56, 0.95), (-3.46, 1.30, 1.42), (-3.46, 1.80, 1.12), (-3.40, 1.92, 0.98)],  # engine deck
    [(-3.60, 0.86, 0.86), (-3.84, 1.22, 1.30), (-3.84, 1.56, 1.05), (-3.78, 1.70, 0.92)],  # tail
]


def _apc_up(x, y, s, d=0.012):
    """Point on the upper side plate (belt 1.32 -> chamfer 1.88) of the middle hull, d metres proud of it."""
    t = (y - 1.32) / 0.56
    return (x, y + d * 0.46, s * (1.45 - 0.29 * t + d * 0.89))


def _apc_lo(x, y, s, d=0.012):
    """Point on the lower side plate (bottom 0.48 -> belt 1.32)."""
    t = (y - 0.48) / 0.84
    return (x, y - d * 0.49, s * (0.98 + 0.47 * t + d * 0.87))


def _apc_wheel(cx, cy, cz, face=0, R=0.60, wd=0.42):
    """BTR-80 wheel, axis along z: tall KI-80 off-road tyre with staggered tread lugs, deep sidewall, small green hub with the
    tyre-inflation cap.  Returns (verts, colours) like _cyl."""
    if carmesh.ultra():
        return wheels.apc_wheel(cx, cy, cz, face, R, wd, A_ARMY)
    vs, cs = [], []
    tyre, side, hub, dark = np.array((30, 30, 30), np.float32), np.array((38, 38, 37), np.float32), A_ARMY * 1.04, np.array((39, 42, 33), np.float32)
    n = 28
    za, zm, zb = cz - wd / 2, cz, cz + wd / 2

    def P(a, r, z):
        return (cx + r * math.cos(a), cy + r * math.sin(a), z)
    for i in range(n):
        a0, a1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
        sh = 0.55 + 0.5 * max(0.0, math.cos((a0 + a1) / 2) * 0.4 + math.sin((a0 + a1) / 2) * 0.9)
        for h, (z0, z1) in enumerate(((za, zm), (zm, zb))):          # each half of the tread: lug on alternate segments, staggered = chevrons
            r = R if (i + h) % 2 == 0 else R - 0.045
            vs += [P(a0, r, z0), P(a1, r, z0), P(a1, r, z1), P(a0, r, z0), P(a1, r, z1), P(a0, r, z1)]
            cs += [tyre * sh] * 6
            if r == R:                                                   # lug side walls
                for a in (a0, a1):
                    vs += [P(a, R - 0.045, z0), P(a, R, z0), P(a, R, z1), P(a, R - 0.045, z0), P(a, R, z1), P(a, R - 0.045, z1)]
                    cs += [tyre * 0.7] * 6
        for z, sg in ((za, -1), (zb, 1)):
            if face and sg != face:
                continue
            zi = z + sg * 0.02                                           # sidewall bulge, then the small rim, then the hub
            vs += [P(a0, R - 0.045, z), P(a1, R - 0.045, z), P(a1, 0.34, zi), P(a0, R - 0.045, z), P(a1, 0.34, zi), P(a0, 0.34, zi)]
            cs += [side] * 6
            vs += [P(a0, 0.34, zi), P(a1, 0.34, zi), P(a1, 0.27, zi - sg * 0.04), P(a0, 0.34, zi), P(a1, 0.27, zi - sg * 0.04), P(a0, 0.27, zi - sg * 0.04)]
            cs += [hub * 0.8] * 6
            vs += [(cx, cy, zi - sg * 0.01), P(a0, 0.27, zi - sg * 0.04), P(a1, 0.27, zi - sg * 0.04)]
            cs += [hub] * 3
            if i % 4 == 0:                                               # wheel nuts
                b = (a0 + a1) / 2
                q = P(b, 0.19, zi + sg * 0.0)
                for d in ((0.025, 0.025), (-0.025, 0.025), (-0.025, -0.025)), ((0.025, 0.025), (-0.025, -0.025), (0.025, -0.025)):
                    vs += [(q[0] + d[k][0], q[1] + d[k][1], zi + sg * 0.005) for k in range(3)]
                    cs += [dark] * 3
            for k in range(8):                                           # central inflation cap
                b0, b1 = 2 * math.pi * k / 8, 2 * math.pi * (k + 1) / 8
                if i == 0:
                    vs += [(cx, cy, zi + sg * 0.06), P(b0, 0.07, zi + sg * 0.005), P(b1, 0.07, zi + sg * 0.005)]
                    cs += [dark * 1.4] * 3
    return np.asarray(vs, np.float32), np.asarray(cs, np.float32)


def _apc_parts(body_c, A, box, quad, parts):
    """BTR-80: wedge-nosed, chined eight-wheeled hull (x forward, y up, z right); the turret is turret_model() (it rotates)."""
    sty = APC_STYLE
    bc = np.asarray(body_c, np.float32)
    rings = []
    for r in _APC_RINGS:
        left = [(x, y, -h) for x, y, h in r]
        ring = left + [(x, y, -z) for x, y, z in reversed(left)]
        fine = []                                                    # each plate split in 4 across (fine camouflage, smooth shading stays flat)
        for i in range(len(ring)):
            p0, p1 = np.asarray(ring[i]), np.asarray(ring[(i + 1) % len(ring)])
            fine += [tuple(p0 + (p1 - p0) * t) for t in (0.0, 0.25, 0.5, 0.75)]
        rings.append(fine)
    dense = [rings[0]]
    for r0, r1 in zip(rings, rings[1:]):                             # and every ~0.3 m along the hull
        n = max(1, int(round(abs(r0[0][0] - r1[0][0]) / 0.3)))
        dense += [[tuple(np.asarray(a) + (np.asarray(b) - np.asarray(a)) * (k / n)) for a, b in zip(r0, r1)] for k in range(1, n + 1)]
    tris = _loft(dense)
    for r in (rings[0], rings[-1]):                                  # nose edge and rear plate
        tris += [(r[0], r[k], r[k + 1]) for k in range(1, len(r) - 1)]

    def col(q):
        j = _camo_n(*q) if sty["camo"] else -1
        return bc if j < 0 else np.asarray(_CAMO[j], np.float32)
    _tri_parts(tris, col, parts, centre=lambda q: (max(-3.0, min(3.0, q[0])), 1.2, 0.0))
    dark, glass, metal, edge = (26, 28, 24), (36, 50, 60), (52, 56, 50), bc * 0.72
    rubber = (30, 30, 30)
    for s in (-1, 1):
        # wheel wells: dark recesses in the lower side plate behind each wheel
        for ax in (2.30, 0.82, -0.70, -2.18):
            _poly([_apc_lo(ax - 0.66, 0.52, s), _apc_lo(ax + 0.66, 0.52, s), _apc_lo(ax + 0.60, 1.26, s), _apc_lo(ax - 0.60, 1.26, s)], (22, 22, 20), parts)
            _poly([_apc_up(ax - 0.70, 1.33, s, 0.02), _apc_up(ax + 0.70, 1.33, s, 0.02), _apc_up(ax + 0.70, 1.37, s, 0.02), _apc_up(ax - 0.70, 1.37, s, 0.02)], edge, parts)
        # side door between axles 2 and 3: upper half on the upper plate, lower half (the step) on the lower plate, frame, hinges
        _poly([_apc_up(-0.42, 1.36, s), _apc_up(0.52, 1.36, s), _apc_up(0.52, 1.80, s), _apc_up(-0.42, 1.80, s)], bc * 0.86, parts)
        _poly([_apc_lo(-0.42, 0.78, s), _apc_lo(0.52, 0.78, s), _apc_lo(0.52, 1.28, s), _apc_lo(-0.42, 1.28, s)], bc * 0.86, parts)
        for (x0, x1, y0, y1) in ((-0.44, -0.40, 1.36, 1.80), (0.50, 0.54, 1.36, 1.80), (-0.44, 0.54, 1.78, 1.82)):
            _poly([_apc_up(x0, y0, s, 0.02), _apc_up(x1, y0, s, 0.02), _apc_up(x1, y1, s, 0.02), _apc_up(x0, y1, s, 0.02)], dark, parts)
        for hx in (-0.36, 0.46):
            box(*_apc_up(hx, 1.55, s, 0.04)[:2], s * 1.36, 0.06, 0.12, 0.05, metal)
        box(0.05, 0.80, s * 1.16, 0.7, 0.04, 0.12, metal)                                 # fold-down step
        # firing ports: ball mounts on the upper side plates
        for px in (1.45, -1.10, -1.85):
            p0 = np.asarray(_apc_up(px, 1.62, s, 0.0), np.float32)
            n = np.asarray((0.0, 0.46, 0.89 * s), np.float32)
            _tri_parts(_tube(tuple(p0), tuple(p0 + n * 0.06), 0.09, 12), lambda q: np.asarray(metal, np.float32), parts, centre=lambda q: tuple(p0 - n))
            _tri_parts(_tube(tuple(p0 + n * 0.05), tuple(p0 + n * 0.09), 0.035, 8), lambda q: np.asarray(dark, np.float32), parts, centre=lambda q: tuple(p0))
        # grab rails along the upper hull, tow hooks, mud flaps
        rp = [_apc_up(x, 1.84, s, 0.06) for x in (1.6, -2.3)]
        _tri_parts(_tube(rp[0], rp[1], 0.018, 6), lambda q: np.asarray(metal, np.float32), parts, centre=lambda q: (q[0], 1.6, 0.0))
        for x in (1.6, -0.35, -2.3):
            _tri_parts(_tube(_apc_up(x, 1.84, s, 0.0), _apc_up(x, 1.84, s, 0.07), 0.016, 6), lambda q: np.asarray(metal, np.float32), parts, centre=lambda q: (q[0], 1.6, 0.0))
        box(3.62, 0.70, s * 0.55, 0.22, 0.1, 0.12, dark)                                 # front tow hooks
        box(-3.70, 0.84, s * 0.52, 0.22, 0.1, 0.12, dark)                                # rear tow hooks
        box(-2.90, 0.50, s * 1.20, 0.04, 0.45, 0.42, rubber)                             # mud flap behind the last wheel
        box(3.02, 0.62, s * 1.20, 0.04, 0.38, 0.42, rubber)
        # headlamps in their guards on the nose, side and tail lights
        box(3.40, 1.18, s * 0.92, 0.22, 0.18, 0.26, metal)
        for dz in (-0.06, 0.06):
            _disc(3.51, 1.27, s * 0.92 + dz, 0.05, 0.03, (250, 240, 190), parts, 10, "x")
        _tri_parts(_tube((3.40, 1.40, s * 0.78), (3.62, 1.40, s * 0.78), 0.015, 5) + _tube((3.40, 1.40, s * 1.06), (3.62, 1.40, s * 1.06), 0.015, 5) +
                   _tube((3.62, 1.40, s * 0.78), (3.62, 1.40, s * 1.06), 0.015, 5), lambda q: np.asarray(metal, np.float32), parts)
        box(-3.83, 1.30, s * 0.95, 0.05, 0.12, 0.16, (190, 30, 24))                      # tail lights
        box(-3.83, 1.43, s * 0.95, 0.05, 0.08, 0.16, (230, 150, 40))
        # exhaust mufflers on the rear quarters, with mesh guards
        _tri_parts(_tube((-2.85, 1.70, s * 1.18), (-3.45, 1.70, s * 1.18), 0.11, 10), lambda q: np.asarray((48, 46, 42), np.float32), parts, centre=lambda q: (q[0], 1.70, s * 1.18))
        box(-3.15, 1.60, s * 1.18, 0.7, 0.24, 0.3, (60, 64, 50))
        # whip antennas on the rear roof corners
        _tri_parts(_tube((-2.45, 2.0, s * 0.82), (-2.62, 4.2, s * 0.86), 0.012, 4), lambda q: np.asarray(dark, np.float32), parts)
        box(-2.45, 2.0, s * 0.82, 0.12, 0.10, 0.12, dark)
        # driver's (left) and commander's (right) hatches behind the vision blocks
        _disc(1.68, 2.0, s * 0.45, 0.27, 0.05, bc * 0.9, parts, 16)
        box(1.68, 2.05, s * 0.45, 0.30, 0.04, 0.05, metal)
        for k in range(3):                                                                # periscopes round the hatch
            box(1.98, 2.0, s * (0.25 + k * 0.2), 0.10, 0.08, 0.12, dark)
        # roof hatches behind the turret
        box(-0.72, 2.0, s * 0.46, 0.66, 0.04, 0.56, bc * 0.88)
        box(-0.72, 2.04, s * 0.46, 0.08, 0.03, 0.56, metal)
        # the national flag on the upper hull side, in front of the door
        _flag_plate(lambda u, v, d: _apc_up(0.975 + 0.46 * u, 1.65 + 0.23 * v, s, 0.02 + d), parts)
    # vision blocks: two big windscreens on the steep front plate (driver left, commander right) with their armoured covers
    def fp(t, z, d=0.012):                                           # point on the front plate between rings 1 and 2 (t 0 bottom .. 1 top)
        return (2.40 - 0.44 * t + d * 0.65, 1.62 + 0.38 * t + d * 0.76, z)
    for s in (-1, 1):
        z0, z1 = s * 0.10, s * 0.82
        _poly([fp(0.12, z0), fp(0.12, z1), fp(0.88, z1), fp(0.88, z0)], glass, parts)
        _poly([fp(0.08, z0 - s * 0.03, 0.02), fp(0.08, z1 + s * 0.03, 0.02), fp(0.12, z1 + s * 0.03, 0.02), fp(0.12, z0 - s * 0.03, 0.02)], dark, parts)
        if sty["covers"] == "open":                                   # hinged at the top, swung up and forward
            h0, h1 = fp(0.95, z0, 0.03), fp(0.95, z1, 0.03)
            _poly([h0, h1, (h1[0] + 0.30, h1[1] + 0.40, z1), (h0[0] + 0.30, h0[1] + 0.40, z0)], bc * 0.95, parts)
            _poly([(h0[0] + 0.02, h0[1] + 0.02, z0), (h1[0] + 0.02, h1[1] + 0.02, z1), (h1[0] + 0.31, h1[1] + 0.41, z1), (h0[0] + 0.31, h0[1] + 0.41, z0)], bc * 0.8, parts)
        else:
            _poly([fp(0.08, z0, 0.05), fp(0.08, z1, 0.05), fp(0.95, z1, 0.05), fp(0.95, z0, 0.05)], bc * 0.95, parts)
            for t in (0.4, 0.6):
                _poly([fp(t, z0 + s * 0.15, 0.06), fp(t, z1 - s * 0.15, 0.06), fp(t + 0.03, z1 - s * 0.15, 0.06), fp(t + 0.03, z0 + s * 0.15, 0.06)], dark, parts)
    # trim vane folded flat on the upper glacis, with its ribs
    def gp(t, z, d):                                                 # point on the upper glacis (t 0 nose edge .. 1 front plate)
        return (3.82 - 1.42 * t + d * 0.36, 1.07 + 0.55 * t + d * 0.93, z)
    _poly([gp(0.10, -0.62, 0.04), gp(0.10, 0.62, 0.04), gp(0.62, 0.86, 0.04), gp(0.62, -0.86, 0.04)], bc * 0.9, parts)
    for z in (-0.5, -0.17, 0.17, 0.5):
        _poly([gp(0.12, z - 0.02, 0.07), gp(0.12, z + 0.02, 0.07), gp(0.6, z * 1.3 + 0.02, 0.07), gp(0.6, z * 1.3 - 0.02, 0.07)], bc * 0.7, parts)
    # engine deck: two louvred grilles and an access panel
    for s in (-1, 1):
        for k in range(9):
            box(-1.95 - k * 0.15, 2.0, s * 0.52, 0.06, 0.03, 0.64, dark)
    box(-3.05, 1.95, 0, 0.55, 0.03, 0.5, bc * 0.85)
    # rear: water-jet outlet with its cover plate, number plate, tow pintle
    box(-3.83, 0.95, 0, 0.06, 0.42, 0.52, bc * 0.8)
    box(-3.86, 1.22, 0, 0.03, 0.12, 0.42, (220, 220, 210))
    box(-3.70, 0.62, 0, 0.3, 0.12, 0.14, dark)
    # front number plate and convoy light on the nose
    _poly([gp(0.05, -0.22, 0.02), gp(0.05, 0.22, 0.02), gp(0.1, 0.22, 0.02), gp(0.1, -0.22, 0.02)], (220, 220, 210), parts)
    # tools on the glacis: shovel and crowbar
    _tri_parts(_tube(gp(0.66, -0.55, 0.05), gp(0.95, -0.40, 0.05), 0.022, 5), lambda q: np.asarray((110, 84, 50), np.float32), parts)
    _tri_parts(_tube(gp(0.66, 0.55, 0.05), gp(0.95, 0.30, 0.05), 0.018, 5), lambda q: np.asarray(metal, np.float32), parts)


def turret_model():
    """BTR-80 turret on its own pivot (y up, barrel along +x).  "80a": faceted turret with the 30 mm 2A72 mounted outside on top,
    coaxial PKT, sight, searchlight, six smoke dischargers;  "80": the classic low cone with the gun in a mantlet."""
    parts = []
    bc = np.asarray(V.ARMY, np.float32)
    sty = APC_STYLE
    dark, metal, glass = (30, 32, 30), (54, 58, 50), (40, 60, 80)

    def col(q):
        j = _camo_n(q[0] + 0.3, q[1] + 2.0, q[2]) if sty["camo"] else -1
        return bc if j < 0 else np.asarray(_CAMO[j], np.float32)
    k = 12
    _tri_parts(_tube((0, -0.02, 0), (0, 0.05, 0), 0.86, 20), lambda q: np.asarray(metal, np.float32), parts, centre=lambda q: (0, -0.5, 0))   # ring
    if sty["turret"] == "80a":
        lo = [(0.80 * math.cos(2 * math.pi * (i + 0.5) / k), 0.05, 0.80 * math.sin(2 * math.pi * (i + 0.5) / k)) for i in range(k)]
        hi = [(0.60 * math.cos(2 * math.pi * (i + 0.5) / k) - 0.05, 0.50, 0.58 * math.sin(2 * math.pi * (i + 0.5) / k)) for i in range(k)]
        tris = _loft([lo, hi]) + [(hi[0], hi[i + 1], hi[i]) for i in range(1, k - 1)]
        _tri_parts(tris, col, parts, centre=lambda q: (0.0, 0.2, 0.0))
        gy = 0.66                                                                     # bore height above the ring
        box_ = lambda cx, cy, cz, sx, sy, sz, c: [parts.append((v, np.tile(np.asarray(c, np.float32) * _shade(np.asarray(n, np.float32)), (len(v), 1)))) for _n, (v, n) in box_faces(cx, cy, cz, sx, sy, sz).items()]
        box_(0.18, 0.48, 0.0, 0.72, 0.10, 0.44, bc * 0.85)                           # gun cradle on the roof
        box_(0.10, 0.56, 0.0, 1.00, 0.20, 0.26, bc * 0.9)                            # receiver / armoured gun cover
        box_(0.10, 0.76, 0.0, 0.80, 0.03, 0.22, bc * 0.75)
        _tri_parts(_tube((0.60, gy, 0.0), (1.05, gy, 0.0), 0.065, 12), lambda q: np.asarray(metal, np.float32), parts)     # recoil sleeve
        _tri_parts(_tube((1.05, gy, 0.0), (3.05, gy, 0.0), 0.036, 10), lambda q: np.asarray(dark, np.float32), parts)      # 30 mm barrel
        _tri_parts(_tube((2.92, gy, 0.0), (3.12, gy, 0.0), 0.05, 10), lambda q: np.asarray((24, 24, 26), np.float32), parts)
        _tri_parts(_tube((0.55, gy - 0.04, -0.20), (1.30, gy - 0.04, -0.20), 0.022, 6), lambda q: np.asarray(dark, np.float32), parts)   # coaxial PKT
        box_(0.42, 0.50, -0.20, 0.30, 0.14, 0.10, metal)
        box_(0.28, 0.50, 0.36, 0.34, 0.26, 0.20, bc * 0.8)                           # gunner's sight 1PZ-9
        box_(0.46, 0.58, 0.36, 0.02, 0.12, 0.14, glass)
        box_(0.22, 0.52, -0.42, 0.24, 0.18, 0.18, metal)                             # searchlight
        _disc(0.34, 0.61, -0.42, 0.07, 0.02, (240, 236, 200), parts, 10, "x")
        _disc(-0.28, 0.50, 0.18, 0.22, 0.05, bc * 0.85, parts, 14)                   # commander's hatch
        ry = 0.30
    else:
        lo = [(0.78 * math.cos(2 * math.pi * i / 16), 0.05, 0.78 * math.sin(2 * math.pi * i / 16)) for i in range(16)]
        hi = [(0.50 * math.cos(2 * math.pi * i / 16) - 0.06, 0.48, 0.50 * math.sin(2 * math.pi * i / 16)) for i in range(16)]
        tris = _loft([lo, hi]) + [(hi[0], hi[i + 1], hi[i]) for i in range(1, 15)]
        _tri_parts(tris, col, parts, centre=lambda q: (0.0, 0.2, 0.0))
        gy = 0.28
        for _n, (v, n) in box_faces(0.62, 0.10, 0.0, 0.30, 0.36, 0.62).items():                         # mantlet
            parts.append((v, np.tile(bc * 0.85 * _shade(np.asarray(n, np.float32)), (len(v), 1))))
        _tri_parts(_tube((0.70, gy, 0.0), (3.05, gy, 0.0), 0.05, 10), lambda q: np.asarray(dark, np.float32), parts)
        _tri_parts(_tube((2.85, gy, 0.0), (3.10, gy, 0.0), 0.075, 10), lambda q: np.asarray((24, 24, 26), np.float32), parts)
        _tri_parts(_tube((0.70, gy - 0.02, 0.20), (1.40, gy - 0.02, 0.20), 0.025, 6), lambda q: np.asarray(dark, np.float32), parts)
        for _n, (v, n) in box_faces(0.10, 0.46, -0.22, 0.30, 0.16, 0.20).items():                        # sight
            parts.append((v, np.tile(np.asarray(metal, np.float32) * _shade(np.asarray(n, np.float32)), (len(v), 1))))
        _disc(-0.25, 0.47, 0.15, 0.2, 0.04, bc * 0.85, parts, 14)
        ry = 0.22
    for s in (-1, 1):                                                                # 902V smoke dischargers on the turret rear
        for i in range(3):
            a = math.pi * (0.78 + 0.07 * i) * s
            bx, bz = 0.66 * math.cos(a), 0.66 * math.sin(a)
            _tri_parts(_tube((bx, ry, bz), (bx - 0.18, ry + 0.16, bz + s * 0.04), 0.045, 8), lambda q: np.asarray(dark, np.float32), parts)
    pos = np.concatenate([p[0] for p in parts]).astype(np.float32)
    rgba = np.empty((len(pos), 4), np.uint8)
    rgba[:, :3] = np.clip(np.concatenate([p[1] for p in parts]), 0, 255)
    rgba[:, 3] = 255
    return object_detail(make_model(pos, np.zeros((len(pos), 2), np.float32), rgba), "metal")


def rotor_model(kind, tail=False):
    """Spinning blades of the helicopter: 4 tapered, twisted blades and a hub about y at the mast, or the 2-blade
    tail rotor about z."""
    parts = []
    dark, hub = np.array((38, 38, 42), np.float32), np.array((90, 92, 100), np.float32)
    tris = []
    _, R_main, _, R_tail = HELI_ROT.get(V.EXTRA[kind], HELI_ROT["medheli"])
    if tail:
        for i in range(2):                               # two-blade see-saw tail rotor (BK117)
            a = math.pi * i
            c, s_ = math.cos(a), math.sin(a)
            pa = lambda r, w: (r * c - w * s_, r * s_ + w * c, 0.0)
            tris += [(pa(0.06, -0.09), pa(R_tail, -0.07), pa(R_tail, 0.07)), (pa(0.06, -0.09), pa(R_tail, 0.07), pa(0.06, 0.09))]
        _tri_parts(tris, lambda q: dark, parts)
        _tri_parts(_tube((0, 0, -0.06), (0, 0, 0.06), 0.1, 10), lambda q: hub, parts)
    else:
        R, n = R_main, 10
        for b in range(4):
            a = b * math.pi / 2
            c, s_ = math.cos(a), math.sin(a)
            for i in range(n):
                r0, r1 = 0.3 + (R - 0.3) * i / n, 0.3 + (R - 0.3) * (i + 1) / n
                w0, w1 = 0.17 - 0.05 * i / n, 0.17 - 0.05 * (i + 1) / n
                tw0, tw1 = 0.03 * (1 - i / n), 0.03 * (1 - (i + 1) / n)
                pt = lambda r, w, y: (r * c - w * s_, y, r * s_ + w * c)
                q = [pt(r0, -w0, -tw0), pt(r1, -w1, -tw1), pt(r1, w1, tw1), pt(r0, w0, tw0)]
                tris += [(q[0], q[1], q[2]), (q[0], q[2], q[3])]
                lo = [(x, y - 0.035, z) for x, y, z in q]
                tris += [(lo[0], lo[2], lo[1]), (lo[0], lo[3], lo[2])]
        _tri_parts(tris, lambda q: dark, parts)
        _tri_parts(_tube((0, -0.12, 0), (0, 0.12, 0), 0.32, 14), lambda q: hub, parts)
    pos = np.concatenate([p[0] for p in parts]).astype(np.float32)
    col = np.concatenate([p[1] for p in parts])
    rgba = np.empty((len(pos), 4), np.uint8)
    rgba[:, :3] = np.clip(col, 0, 255)
    rgba[:, 3] = 255
    return object_detail(make_model(pos, np.zeros((len(pos), 2), np.float32), rgba), "metal", kind)


def stairs_arrays(flights):
    """Steel stairs in world space from Sim.heli_stairs ramps (0, cx, cy, ux, uy, half_len, half_w, h0, h1): steps, stringers, rails."""
    parts = []
    steel, rail = np.array((88, 92, 100), np.float32), np.array((150, 40, 40), np.float32)

    def add(lx, ly, lz, sx, sy, sz, col, f):
        _z, cx, cy, ux, uy = f[:5]
        for name, (v, n) in box_faces(lx, ly, lz, sx, sy, sz).items():
            w = np.empty_like(v)
            w[:, 0] = cx + v[:, 0] * ux - v[:, 2] * uy
            w[:, 2] = cy + v[:, 0] * uy + v[:, 2] * ux
            w[:, 1] = v[:, 1]
            nn = np.array((n[0] * ux - n[2] * uy, n[1], n[0] * uy + n[2] * ux), np.float32)
            parts.append((w, np.tile(col * _shade(nn), (len(v), 1))))

    for f in flights:
        hl, hw, h0, h1 = f[5], f[6], f[7], f[8]
        if abs(h1 - h0) < 0.01:                                  # landing / bridge: a flat plate
            add(0, h0 - 0.12, 0, hl * 2, 0.12, hw * 2, steel, f)
            continue
        k = max(2, int((h1 - h0) / 0.22))
        for i in range(k):
            t = (i + 0.5) / k
            add(-hl + 2 * hl * t, h0 + (h1 - h0) * t - 0.06, 0, 2 * hl / k + 0.02, 0.06, hw * 2, steel, f)
        for sd in (-1, 1):                                       # stringers and a hand rail on each side, as stepped boxes
            for i in range(k):
                t = (i + 0.5) / k
                y = h0 + (h1 - h0) * t
                add(-hl + 2 * hl * t, y - 0.3, sd * hw, 2 * hl / k + 0.02, 0.3, 0.06, steel, f)
                add(-hl + 2 * hl * t, y + 0.95, sd * hw, 2 * hl / k + 0.02, 0.05, 0.05, rail, f)
            add(-hl + 0.05, h0, sd * hw, 0.05, 1.0, 0.05, rail, f)
    if not parts:
        return None
    pos = np.concatenate([p[0] for p in parts]).astype(np.float32)
    col = np.concatenate([p[1] for p in parts])
    rgba = np.empty((len(pos), 4), np.uint8)
    rgba[:, :3] = np.clip(col, 0, 255)
    rgba[:, 3] = 255
    return pos, np.zeros((len(pos), 2), np.float32), rgba


def stairs_model(flights, arrays=None):
    arrays = arrays or stairs_arrays(flights)
    return object_detail(make_model(*arrays), "metal", 3) if arrays else None



_TYRE_R = {"mini": 0.27, "hatch": 0.30, "sedan": 0.31, "taxi": 0.31, "wagon": 0.31, "limo": 0.33, "van": 0.34,
           "suv": 0.38, "pickup": 0.38}



_COMMERCIAL_RIMS = {
    "Gradski Avtobus": ("truck", 8, 0.61), "Avtobus Skopje-Ohrid": ("hubcap", 8, 0.62),
    "JSP Dvokatnik": ("truck", 10, 0.61), "JSP Zglobni": ("truck", 10, 0.60),
    "Pozharna": ("truck", 10, 0.59), "Smetar Kamion": ("truck", 8, 0.59),
    "Betonjerka": ("truck", 10, 0.60), "Kamion Tovarnik": ("truck", 8, 0.62),
    "Tir Rinfuz": ("truck", 10, 0.59), "Cisterna Gorivo": ("truck", 10, 0.59),
    "Traktor IMT": ("steel", 6, 0.64), "Voen Kamion": ("steel", 8, 0.58),
    "Voen Hamer": ("steel", 8, 0.61), "Voena Niva": ("steel", 8, 0.60),
    "Kamion za Linii": ("truck", 8, 0.60), "Signalen Kamion": ("truck", 8, 0.60), "Kamion za Konusi": ("truck", 8, 0.60),
}

_COMMERCIAL_WIDTH_HEIGHT = {
    "Gradski Avtobus": (2.50, 3.12), "Avtobus Skopje-Ohrid": (2.55, 3.65),
    "JSP Dvokatnik": (2.50, 4.20), "JSP Zglobni": (2.55, 3.10),
    "Pozharna": (2.41, 3.21), "Smetar Kamion": (2.50, 3.28),
    "Betonjerka": (2.50, 3.72), "Kamion Tovarnik": (2.44, 3.46),
    "Tir Rinfuz": (2.51, 3.91), "Cisterna Gorivo": (2.49, 3.48),
    "Voen Hamer": (2.16, 1.83), "Voena Niva": (1.68, 1.64), "Voen Kamion": (2.49, 3.08),
    "Kamion za Linii": (2.46, 3.30), "Signalen Kamion": (2.46, 3.30), "Kamion za Konusi": (2.46, 3.20),
}


def visual_dims(kind):
    kind %= V.N
    name = V.IDS[kind]
    dims = V.DIMS[kind]
    if V.EXTRA[kind] == "tow":
        return dims
    if name in _COMMERCIAL_WIDTH_HEIGHT:
        length, _, bottom, belt, _ = dims
        width, height = _COMMERCIAL_WIDTH_HEIGHT[name]
        return length, width, bottom, belt, height
    return carbody.render_dims(name, dims)


@lru_cache(maxsize=None)
def indicator_mounts(kind):
    """Lens rectangles on each end, in the same local frames as the vehicle meshes."""
    name, style = V.IDS[kind], V.STYLE[kind]
    length, width, bottom, belt, _ = visual_dims(kind)
    own = carmesh.indicator_mounts(name) if carmesh.has(name) and V.EXTRA[kind] != 'tow' else None
    if own and kind in V.RIGS:                          # the rear lamps are on the trailer
        return (own[0][0] + V.RIGS[kind].shift,) + own[0][1:], V.RIGS[kind].lamp
    if own:
        return own
    if style in carbody.LOFT_STYLES and carbody.has(name):
        return carbody.indicator_mounts(name, length, width, belt)
    if kind == V.SEMI:
        return ((V.SEMI_SHIFT + V.SEMI_TRACTOR_L / 2 + 0.014, belt - 0.23, width * 0.424, 0.105, 0.075),
                (V.SEMI_HITCH - V.SEMI_TRAILER_L + 0.096, 1.23, 1.135, 0.07, 0.064))
    if kind in V.BIKES:
        return (length * 0.5 - 0.05, 0.78, 0.16, 0.045, 0.039), (-length * 0.5 + 0.12, 0.73, 0.14, 0.045, 0.039)
    y = belt - 0.215
    return ((length * 0.5 + 0.012, y, width * 0.423, 0.105, 0.078),
            (-length * 0.5 - 0.012, y, width * 0.423, 0.105, 0.074))


def _wheel_layout(st, L, name=None):
    """(x, radius, width) of every wheel pair, the front axle first."""
    if name is not None and st in carbody.LOFT_STYLES and carbody.has(name):          # the real car's axle positions and tyre size
        lay = carbody.layout(name, L)
        r = lay["tr"] or _TYRE_R.get(st, 0.34)
        return [(lay["ax_f"], r, 0.7 * r), (lay["ax_r"], r, 0.7 * r)]
    if name == "JSP Zglobni":
        return [(x, 0.493, 0.30) for x in (V.ARTIC_FRONT_AXLE, V.ARTIC_MIDDLE_AXLE, V.ARTIC_REAR_AXLE)]
    if name == "Voen Hamer":
        return [(L*0.326, 0.432, 0.252), (-L*0.347, 0.432, 0.252)]
    if name == "Voena Niva":
        return [(L*0.294, 0.347, 0.178), (-L*0.292, 0.347, 0.178)]
    if name in ("Pozharna", "Kamion Tovarnik"):
        return [(L*0.328, 0.48, 0.28), (-L*0.27, 0.48, 0.30)]
    if L > 11:
        return [(L * 0.34, 0.5, 0.3), (-L * 0.28, 0.5, 0.3), (-L * 0.38, 0.5, 0.3)]
    r = _TYRE_R.get(st, 0.34)                                      # real tyre radii: 13" Yugo ~0.28 m, SUV ~0.38 m
    if st == "apc":                                                # BTR-80: four axles, big off-road tyres
        return [(2.30, 0.60, 0.40), (0.82, 0.60, 0.40), (-0.70, 0.60, 0.40), (-2.18, 0.60, 0.40)]
    return {"bus": [(L * 0.32, 0.50, 0.26), (-L * 0.30, 0.50, 0.26)],
            "truck": [(L * 0.36, 0.5, 0.34), (-L * 0.22, 0.5, 0.34), (-L * 0.36, 0.5, 0.34)],
            "tractor": [(L * 0.36, 0.45, 0.28), (-L * 0.28, 0.85, 0.5)]}.get(st, [(L * 0.31, r, 0.26), (-L * 0.31, r, 0.26)])


_BIKE_WHEELS = {"bike": (0.62, 0.34, 0.05), "kick": (0.46, 0.14, 0.05), "moped": (0.68, 0.27, 0.1), "scooter": (0.68, 0.24, 0.1)}


def _bike_wheel_model(kind):
    """(axle x of the front wheel, radius, model of one spokeless-looking wheel at the origin) for a two-wheeler."""
    ex = V.EXTRA[kind % V.N]
    x, r, wd = _BIKE_WHEELS[ex]
    v, c = _cyl(0.0, 0.0, 0.0, r, wd, np.array((24, 24, 26), np.float32),
                np.array((170, 170, 176), np.float32), rim=_BIKE_RIMS[ex])
    rgba = np.empty((len(v), 4), np.uint8)
    rgba[:, :3] = np.clip(c, 0, 255)
    rgba[:, 3] = 255
    model = object_detail(make_model(v, np.zeros((len(v), 2), np.float32), rgba), "vehicle", kind)
    return x, r, model


def front_wheel(kind):
    """(axle x, track half-width z, wheel model with its centre at the origin) of a car's front wheels, which the renderer
    turns by the steering angle (car_arrays(steer_wheels=True) leaves them out of the body)."""
    kind %= V.N
    name, style = V.IDS[kind], V.STYLE[kind]
    if carmesh.has(name) and V.EXTRA[kind] != 'tow':
        for x, r, track, pos, rgba in axle_arrays(kind)[:1]:
            return x, r, track, _mesh_wheel(kind, pos, rgba)
        return 0.0, 0.0, 0.0, None
    if style == "bike":
        x, r, m = _bike_wheel_model(kind)
        return x, r, 0.0, m
    L, W = visual_dims(kind)[:2]
    semi = V.EXTRA[kind] == "semi"
    wx, wr, wd = _wheel_layout(style, V.SEMI_TRACTOR_L if semi else L, name)[0]
    wx += V.SEMI_SHIFT if semi else 0.0
    lay = carbody.layout(name, L) if carbody.has(name) else None
    if style == "apc":
        v, c = _apc_wheel(0.0, 0.0, 0.0)
        track = APC_TRACK
    else:
        hub = np.array(lay["hub"] if lay else (158, 158, 164), np.float32)
        rim = lay["rim"] if lay else _COMMERCIAL_RIMS.get(name, ("truck", 5))
        v, c = _cyl(0.0, 0.0, 0.0, wr, wd, np.array((26, 26, 28), np.float32), hub, 16 if lay else 12, rim)
        track = carbody.wheel_track(W, wd) if lay else W / 2 - 0.02
    rgba = np.empty((len(v), 4), np.uint8)
    rgba[:, :3] = np.clip(c, 0, 255)
    rgba[:, 3] = 255
    model = object_detail(make_model(v, np.zeros((len(v), 2), np.float32), rgba), "vehicle", kind)
    return wx, wr, track, model


def _wheel_arrays(wheels):
    """The given wheels [(offset along z, positions, rgba)] of a vehicle's mesh in one: (positions, rgba)."""
    pos = np.concatenate([p + np.array((0.0, 0.0, z), np.float32) for z, p, _ in wheels]).astype(np.float32)
    return pos, np.concatenate([c for _, _, c in wheels])


def axle_arrays(kind):
    """The wheels of a mesh vehicle: [(axle x, radius, track half-width, positions, rgba)], one front wheel first, then a pair
    for every other axle."""
    shift = V.RIGS[kind].shift if kind in V.RIGS else 0.0
    axles = carmesh.axles(V.IDS[kind])
    if not axles:                                       # a model without wheels (the traffic cone)
        return []
    x, r, track, wheels = axles[0]
    return ([(x + shift, r, track, *_wheel_arrays([(0.0,) + max(wheels, key=lambda wheel: wheel[0])[1:]]))]
            + [(x + shift, r, 0.0, *_wheel_arrays(wheels)) for x, r, _track, wheels in axles[1:]])


def _mesh_wheel(kind, pos, rgba):
    return object_detail(make_model(pos, np.zeros((len(pos), 2), np.float32), rgba), "vehicle", kind)


def rear_axles(kind):
    """[(axle x, radius, track half-width z, model of that axle's wheel pair with its centre at the origin)] of every axle behind the
    front one; the renderer spins them (steer_wheels=True models leave all wheels out of the body)."""
    kind %= V.N
    if carmesh.has(V.IDS[kind]) and V.EXTRA[kind] != 'tow':
        return [(x, r, 0.0, _mesh_wheel(kind, pos, rgba)) for x, r, _track, pos, rgba in axle_arrays(kind)[1:]]
    if V.STYLE[kind] == "bike":
        x, r, m = _bike_wheel_model(kind)
        return [(-x, r, 0.0, m)]
    L, W = visual_dims(kind)[:2]
    semi = V.EXTRA[kind] == "semi"
    name = V.IDS[kind]
    out = []
    for wx, wr, wd in _wheel_layout(V.STYLE[kind], V.SEMI_TRACTOR_L if semi else L, name)[1:]:
        lay = carbody.layout(name, L) if carbody.has(name) else None
        hub = np.array(lay["hub"] if lay else (176, 178, 184), np.float32)
        rim = lay["rim"] if lay else _COMMERCIAL_RIMS.get(name, ("truck", 5))
        track = carbody.wheel_track(W, wd) if lay else W / 2 - 0.02
        vs, cs = [], []
        for s in (-1, 1):
            apc = V.STYLE[kind] == "apc"
            v, c = _apc_wheel(0.0, 0.0, s * APC_TRACK, s) if apc else _cyl(0.0, 0.0, s * track, wr, wd, np.array((26, 26, 28), np.float32), hub, 16 if lay else 12, rim, s)
            vs.append(v)
            cs.append(c)
        v, c = np.concatenate(vs), np.concatenate(cs)
        rgba = np.empty((len(v), 4), np.uint8)
        rgba[:, :3] = np.clip(c, 0, 255)
        rgba[:, 3] = 255
        model = object_detail(make_model(v, np.zeros((len(v), 2), np.float32), rgba), "vehicle", kind)
        out.append((wx + (V.SEMI_SHIFT if semi else 0.0), wr, 0.0, model))
    return out


def paint_scheme(kind, color, player=False):
    """(body, roof or None, racing stripe or None) colours of a vehicle with colour number `color`."""
    if color == carpaint.CUSTOM_PREVIEW_COLOR:
        p = carpaint.get_preview_paint()
        if p is not None:
            body = p["rgb"]
            roof_c = carpaint.roof_accent(kind, 60, body) if p["two_tone"] else None
            stripe_c = ((244, 244, 246) if sum(body) < 380 else (24, 24, 28)) if p["stripes"] else None
            return body, roof_c, stripe_c
    if player or color < 0:
        p = carpaint.get_player_paint()
        if p is not None:
            body = p["rgb"]
            roof_c = carpaint.roof_accent(kind, 60, body) if p["two_tone"] else None
            stripe_c = ((244, 244, 246) if sum(body) < 380 else (24, 24, 28)) if p["stripes"] else None
            return body, roof_c, stripe_c
        return (206, 36, 36), None, (244, 244, 246)
    kind %= V.N
    color = V.base_color(color)
    if V.MP_PAINT <= color < V.MP_PAINT + len(V.MP_COLORS):
        return V.MP_COLORS[color - V.MP_PAINT], None, None
    if color >= 60:
        body = carpaint.resolve(kind, color, player=False)[2]
        band = (color - 60) // carpaint.TOTAL_FINISHES
        roof_c = carpaint.roof_accent(kind, color, body) if band in (1, 3) else None
        stripe_c = None
        if band in (2, 3):
            stripe_c = (244, 244, 246) if sum(body) < 380 else (24, 24, 28)
        return body, roof_c, stripe_c
    fixed, name = V.FIXED[kind], V.IDS[kind]
    if fixed is not None and (name not in V.FAVOURITE or color % 5 < 2):
        return fixed, None, None
    _mat, _var, body = carpaint.resolve(kind, color, player=False)
    if color < V.TWO_TONE or color >= 60:
        return body, None, None
    if color < V.STRIPED:
        return body, carpaint.roof_accent(kind, color, body), None
    if not V.has_stripes(kind, color):
        return body, None, None
    stripe = ((244, 244, 246), (24, 24, 28), (214, 40, 36))[color % 3]
    if sum(abs(a - b) for a, b in zip(stripe, body)) < 150:              # a stripe has to show on its paint
        stripe = (244, 244, 246) if sum(body) < 380 else (24, 24, 28)
    return body, None, stripe


CAR_SHELLS = frozenset(("hatch","mini","sedan","suv","wagon","taxi","van","pickup"))


@lru_cache(maxsize=1024)
def _underbody(kind, level, lowered):
    """Opaque belly pan and recessed wheel tubs, fixed to the chassis during steering."""
    name = V.IDS[kind]
    axles = carmesh.axles(name)
    if not axles:
        return None
    length,width = visual_dims(kind)[:2]
    bottom = min(float(p[:,1].min()) for _,p,_ in carmesh.load(name)[0] if len(p))
    floor = max(.075,min(bottom,min(a[1] for a in axles)) - .008 - (V.STRIPED_DROP if lowered else 0))
    panels = []
    def quad(a,b,c,d):
        panels.extend((a,b,c,a,c,d))
    # Narrow at the axles, wider between them. Leave the steered tyres free.
    half = min(a[2] for a in axles)*.72
    end = min(length*.445,max(abs(x)+r*1.12 for x,r,_,_ in axles))
    quad((-end,floor,-half),(end,floor,-half),(end,floor,half),(-end,floor,half))
    for side in (-1,1):
        inside = side*half
        outer = side*width*.40
        for front,rear in zip(axles,axles[1:]):
            x0,x1 = rear[0]+rear[1]*1.18,front[0]-front[1]*1.18
            if x1>x0:
                quad((x0,floor,inside),(x1,floor,inside),(x1,floor,outer),(x0,floor,outer))
        for x,r,track,_ in axles:
            # Closed semicircle behind the tyre and an inward-facing curved arch.
            radius = min(1.49*r,length*.48-abs(x))
            if radius<=0:
                continue
            rim = side*min(width*.43,track+.018)
            top = min(visual_dims(kind)[3]*.91,r*2.81)
            # Taper underneath the bonnet and boot rather than piercing sloped bodywork.
            shoulder = min(top,r*1.78)
            quad((x-radius,floor,inside),(x+radius,floor,inside),
                 (x+radius,shoulder,inside),(x-radius,shoulder,inside))
            quad((x-radius,shoulder,inside),(x+radius,shoulder,inside),
                 (x+radius*.55,top,inside),(x-radius*.55,top,inside))
            crown = [(x+radius*math.cos(a),min(top-.025,r+1.48*r*math.sin(a)))
                     for a in np.linspace(0,math.pi,11)]
            arc = [(x+radius,floor),*crown,(x-radius,floor)]
            for (u,y),(v,h) in zip(arc,arc[1:]):
                quad((u,y,inside),(v,h,inside),(x+.89*(v-x),min(h,r+(h-r)*.88),rim),
                     (x+.89*(u-x),min(y,r+(y-r)*.88),rim))
    points = np.asarray(panels,np.float32).reshape(-1,3,3)
    # Both sides must occlude the road, including from underneath a rolled car.
    pos = np.concatenate((points,points[:,::-1])).reshape(-1,3)
    uv = np.zeros((len(pos),2),np.float32)
    uv[:,1] = -1  # Matte liner, excluded from washable paint.
    col = np.tile(np.array([8,9,10,255],np.uint8),(len(pos),1))
    return pos,uv,col


def car_arrays(kind, color, dents=(), burnt=0.0, player=False, steer_wheels=False, door=None):
    kind %= V.N
    arrays = _vehicle_surfaces(kind,color,dents,burnt,player,steer_wheels,door)
    if door != "leaf" and V.STYLE[kind] in CAR_SHELLS and carmesh.has(V.IDS[kind]) and V.EXTRA[kind] != "tow":
        liner = _underbody(kind,carmesh.level(),V.has_stripes(kind,color))
        if liner is not None:
            return tuple(np.concatenate((a,b)) for a,b in zip(liner,arrays))
    return arrays


def _vehicle_surfaces(kind, color, dents, burnt, player, steer_wheels, door):
    """Car arrays with a uv.x tag for paint, pearlescent paint, glass or matte surfaces."""
    kind %= V.N
    if carmesh.has(V.IDS[kind]) and V.EXTRA[kind] != 'tow':
        pos, uv, col = _mesh_arrays(kind, color, dents, burnt, player, steer_wheels, door)
    else:
        pos, uv, col = _car_arrays(kind, color, dents, burnt, player, steer_wheels)
    if burnt > 0 or len(pos) == 0 or V.STYLE[kind] == "heli":
        return pos, uv, col
    if door != "leaf":
        L, W, y0 = V.DIMS[kind][:3]
        shift = 0.0
        if kind in V.RIGS:
            rig = V.RIGS[kind]
            L, shift = rig.body_half * 2.0, rig.body
        if kind in V.BIKES:
            plate, rgb = livery.plate_mesh(kind, color, L / 2.0, W, y0 + 0.24, rear_only=True)
        else:
            name = V.IDS[kind]
            mounts = carmesh.plate_mounts(name) if carmesh.has(name) and V.EXTRA[kind] != 'tow' else None
            if kind == V.IFA:
                shift = 0.0  # Sketch mounts already use the full vehicle frame.
            plate, rgb = livery.plate_mesh(kind, color, L, W, y0, shift, mounts=mounts)
            if kind == V.IFA:
                front = plate[:, 0] > 0
                plate, rgb = plate[front], rgb[front]
        rgba = np.full((len(plate), 4), 255, np.uint8)
        rgba[:, :3] = np.clip(rgb, 0, 255).astype(np.uint8)
        pos = np.concatenate((pos, plate))
        uv = np.concatenate((uv, np.zeros((len(plate), 2), np.float32)))
        col = np.concatenate((col, rgba))
    entry = carmesh.index().get(V.IDS[kind], {})
    if entry.get("lamp_texture") or entry.get("cabin") or entry.get("sketch"):
        # Keep explicit material tags. Tinted windows must follow opaque cabin geometry.
        glass = uv[:, 0] == 2
        col[glass, :3] //= 8 if entry.get("cabin") else 2
        if entry.get("cabin"):
            col[glass, 3] = 224  # Transmit about 12% of the cabin light.
        if V.is_pearlescent(kind, color):
            uv[uv[:, 0] == 1, 0] = 1.25
        order = np.concatenate((np.flatnonzero(~glass), np.flatnonzero(glass)))
        return pos[order], uv[order], col[order]
    body_, roof_, _stripe = paint_scheme(kind, color, player)
    two = roof_ is not None
    body = np.array(body_, np.float32)
    c = col[:, :3].astype(np.float32)
    n = np.linalg.norm(c, axis=1) + 1e-3
    d = c / n[:, None]

    def near(ref, tol):
        r = np.asarray(ref, np.float32)
        return d @ (r / np.linalg.norm(r)) > 1 - tol

    paint = near(body, 0.002) & (n > 0.35 * np.linalg.norm(body))
    if two:
        paint |= near(roof_, 0.002) & (n > 25)
    uv[:, 0] = np.where(near(GLASS, 0.003) & (n < 200), 2.0, np.where(paint, 1.0, 0.0))
    col[uv[:, 0] == 2, :3] //= 2
    if V.is_pearlescent(kind, color):
        uv[uv[:, 0] == 1.0, 0] = 1.25
    return pos, uv, col


@lru_cache(maxsize=None)
def _sign_cached(name, data, n):
    pos, colour = livery.sign(name, np.frombuffer(data, np.float32).reshape(n, 3))
    pos = pos.reshape(-1, 3)
    shade = _shade(np.array((0.0, 0.0, 1.0), np.float32)), _shade(np.array((0.0, 0.0, -1.0), np.float32))
    rgb = np.array(colour, np.float32) * np.where(pos[:, 2:3] > 0, shade[0], shade[1])
    return pos, rgb.astype(np.float32)


def _sign_part(name, body):
    """The vehicle's lettering as one more part for _finish_arrays, laid on the body vertices (N,3)."""
    body = np.ascontiguousarray(body, np.float32)
    pos, rgb = _sign_cached(name, body.tobytes(), len(body))
    return pos.copy(), rgb.copy(), True


_DARK, _WHITE, _SILVER = (40, 42, 46), (232, 232, 236), (188, 192, 198)
# big vehicles painted in several colours: (cab back x, top of the chassis band, bottom of the roof band) in model metres, then
# the colours the box / drum / bed, the chassis band and the roof come in (one of each per colour number)
_BOXES = (_SILVER, _WHITE, (62, 92, 142), (156, 62, 48), (62, 112, 74), (218, 162, 44), (70, 72, 80))
_ACCENTS = ((32, 70, 148), (172, 34, 38), (36, 110, 72), (222, 138, 28), (52, 54, 62))
BIG_PAINT = {
    "Pozharna": ((1.18, 1.35, 2.95), ((200, 30, 30),), (_SILVER,), (_WHITE,)),
    "Smetar Kamion": ((2.25, 1.30, 2.62), ((218, 132, 34), (92, 150, 92), _SILVER), (_DARK,), (_WHITE,)),
    "Betonjerka": ((2.30, 1.30, 2.80), (_WHITE, (62, 102, 160), (188, 52, 42), (70, 72, 80)), (_DARK,), (_WHITE,)),
    "Kamion Tovarnik": ((0.90, 1.12, 2.42), _BOXES, (_DARK,), (_WHITE, _SILVER)),
    "Tir Rinfuz": ((-9.0, 1.30, 3.30), (_DARK,), (_DARK, (92, 96, 102), _SILVER), (_WHITE, _SILVER, _DARK)),
    "Cisterna Gorivo": ((-9.0, 1.30, 2.90), (_DARK,), (_DARK,), (_WHITE, _SILVER, _DARK)),
    "Voen Kamion": ((1.60, 1.32, 9.0), ((112, 108, 74), (96, 104, 66)), ((38, 42, 30),), (V.ARMY,)),
    "Kamion za Linii": ((0.55, 1.30, 2.35), (_WHITE, _SILVER), (_DARK,), (_WHITE,)),
    "Signalen Kamion": ((0.68, 0.90, 2.05), (_SILVER,), (_DARK,), (_WHITE,)),
    "Kamion za Konusi": ((0.68, 0.90, 2.00), (_SILVER,), (_DARK,), (_WHITE,)),
    "Gradski Avtobus": ((-9.0, 0.95, 2.78), (_DARK,), _ACCENTS, (_SILVER, _DARK)),
    "Avtobus Skopje-Ohrid": ((-9.0, 1.15, 3.22), (_DARK,), _ACCENTS, (_SILVER, (96, 100, 110))),
    "JSP Dvokatnik": ((-9.0, 0.95, 3.98), (_DARK,), ((54, 56, 62),), (_WHITE,)),
    "JSP Zglobni": ((-9.0, 0.95, 2.62), (_DARK,), ((54, 56, 62),), (_WHITE,)),
}


def big_paint(kind, color):
    """(cab back x, low y, roof y, box colour, low colour, roof colour) for carmesh.body_parts, or None (one colour, or the
    player's own car)."""
    spec = BIG_PAINT.get(V.IDS[kind])
    if spec is None or color < 0 or color >= V.MP_PAINT:
        return None
    color = V.base_color(color)
    cuts, *choices = spec
    return cuts + tuple(options[(color // step) % len(options)] for options, step in zip(choices, (1, 5, 3)))


def _door_pocket(name):
    """What shows through an open driver's door: a dark hollow the shape of the doorway, and the seat in it."""
    outline, side, _cut = carmesh.door_skin(name)
    body = np.concatenate([p for _, p, _ in carmesh.load(name)[0]])
    body = body[body[:, 2] < side + 0.3]
    rim = []
    top = max(y for _x, y in outline)
    for x, y in outline:                                      # each corner as far out as the body is there
        d = np.hypot(body[:, 0] - x, body[:, 1] - y)
        z = float(body[d < max(0.14, d.min() + 0.02), 2].mean())
        if y > top - 0.01:                                    # stay under the roof and behind the sloping pillar
            x, y = x - (0.09 if x > outline[0][0] + 0.1 else 0.0), y - 0.05
        rim.append((x, y, z + 0.015))
    middle = sum(x for x, _y, _z in rim) / len(rim)           # the far side of the hollow is smaller: it never shows above
    back = [(middle + (x - middle) * 0.78, min(y, top - 0.2), min(-0.05, z + 0.42)) for x, y, z in rim]
    parts = []

    def tris(points, rgb):
        v = np.array(points, np.float32)
        v = np.concatenate((v, v.reshape(-1, 3, 3)[:, ::-1].reshape(-1, 3)))               # seen from either side
        parts.append((v, np.tile(np.array(rgb, np.float32), (len(v), 1)), True))
    n = len(rim)
    for i in range(1, n - 1):
        tris((back[0], back[i], back[i + 1]), (20, 20, 24))
    for i in range(n):
        j = (i + 1) % n
        tris((rim[i], rim[j], back[j], rim[i], back[j], back[i]), (34, 34, 40))
    x0, y0 = outline[0]
    length, deep = outline[1][0] - x0, back[0][2] - rim[0][2]
    z = rim[0][2] + deep * 0.65
    for cx_, cy_, sx, sy, rgb in ((x0 + length * 0.42, y0 + 0.16, length * 0.52, 0.13, (104, 76, 54)),       # seat
                                  (x0 + length * 0.18, y0 + 0.28, 0.14, 0.52, (92, 66, 48))):                # backrest
        for _n, (v, normal) in box_faces(cx_, cy_, z, sx, sy, deep * 0.5, bottom=True).items():
            parts.append((v, np.tile(np.array(rgb, np.float32) * _shade(np.array(normal, np.float32)), (len(v), 1)), True))
    return parts


@lru_cache(maxsize=None)
def _passenger_seats(kind, detailed):
    """Opaque upholstery for nearby vehicles, behind the model's driver and dashboard."""
    name = V.IDS[kind]
    bus = V.STYLE[kind] == "bus"
    body = carmesh.load(name)[0]
    driver = np.concatenate([p[(rgb == 0).all(1)] for mat, p, rgb in body if mat == "trim"])
    x, y, z = (driver.min(0) + driver.max(0)) / 2
    length = V.DIMS[kind][0]
    parts = []

    def seat(cx, base, cz):
        for dx, dy, depth, height, colour in ((0, 0, .43, .12, (48, 77, 102)),
                                               (-.19, .12, .10, .50, (65, 103, 137)),
                                               (-.19, .62, .11, .10, (196, 159, 83))):
            for v, n in box_faces(cx + dx, base + dy, cz, depth, height, .43).values():
                parts.append((v, np.tile(np.array(colour, np.float32) * _shade(n), (len(v), 1)), False))

    if bus:
        for base in ((1.10, 3.04) if name == "JSP Dvokatnik" else (y - .42,)):
            for cx in np.arange(x - 1., -length / 2 + .75, -.90):
                if kind == V.ARTIC_BUS and abs(cx - V.ARTIC_HINGE) < .85:
                    continue
                for cz in (-.77, .77):
                    seat(cx, base, cz)
    else:
        seat(x, y - .42, -z)
        # Keep cargo bays clear. Only passenger vans get a second row.
        if name in ("Kombi", "Transporter Kombe", "Opel Zafira Familijarna", "Renault Megane Scenic",
                    "Citroen Berlingo", "Fiat Multipla"):
            for cz in (-.39, .39):
                seat(x - .84, y - .42, cz)
    return np.concatenate([p for p, _, _ in parts]), np.concatenate([c for _, c, _ in parts]), False


def _municipal(parts, washer):
    steel, rubber, brass = (153, 164, 170), (37, 43, 46), (192, 141, 68)
    def box(x, y, z, l, h, w, color):
        for v, n in box_faces(x, y, z, l, h, w, bottom=True).values():
            parts.append((v, np.tile(np.array(color) * _shade(np.array(n)), (len(v), 1)), True))

    for sign in (-1, 1):
        for i in range(10):
            box(-3.04 + i*0.49, 1.15, sign*1.22, 0.46, 0.065, 0.025,
                (221, 221, 205) if i % 2 else (197, 40, 26))
        box(2.93, 1.76, sign*1.15, 0.29, 0.05, 0.045, rubber)
        box(3.54, 0.56, sign*0.82, 0.065, 0.09, 0.25, steel)
    if not washer:
        # Recessed enamel panels between the compactor ribs. Sample the weathering
        # into vertex colours so the existing vehicle UVs remain available for lamps.
        from PIL import Image
        path = os.path.join(os.path.dirname(__file__), "..", "assets", "textures", "sanitation", "rusty_metal_sheet.jpg")
        with Image.open(path) as image:
            plate = np.asarray(image.resize((96, 32)), np.float32)
        for sign in (-1, 1):
            z = sign*1.24
            panel = grid_face((-2.91, 1.37, z), (4.26, 0, 0), (0, 1.54, 0), 96, 32)
            u = np.clip(((panel[:,0]+2.91)*96/4.26).astype(int), 0, 95)
            v = np.clip(((2.91-panel[:,1])*32/1.54).astype(int), 0, 31)
            weather = plate[v, u]
            grime = (v/31)**4 + np.maximum(0, 1 - np.abs(u%16 - 8)/8)**8*.14
            color = (weather*.52 + (127,134,124)) * (1-.42*grime[:,None])
            parts.append((panel, color*_shade(np.array((0,0,sign))), True))
            for h in (1.32, 2.92):
                box(-0.74, h, z, 4.77, 0.055, 0.055, steel)
            for i in range(7):
                x = -2.91 + 0.71*i
                box(x, 1.35, z, 0.062, 1.56, 0.083, (75, 110, 82))
                for h in (1.43, 2.82):
                    box(x, h, z*1.038, 0.032, 0.032, 0.02, steel)
            box(-3.36, 0.49, sign*0.86, 0.4, 0.075, 0.48, steel)
            box(-3.39, 0.57, sign*1.01, 0.05, 1.5, 0.05, (221, 157, 36))
        return

    # Circular barrel on two saddles with spun dished ends and retaining hoops.
    mid = 2.15
    def barrel(profile, color):
        rings = [_ring(r, mid-r, mid+r, x, 48, 2.0) for x, r in profile]
        _tri_parts(_loft(rings), color, parts, lambda q: (np.clip(q[0], -2.88, 1.25), mid, 0), True)
    barrel([(-3.35, 0.001), (-3.31, 0.44), (-3.2, 0.77), (-3.05, 0.92), (-2.88, 0.98),
            (1.25, 0.98), (1.42, 0.92), (1.57, 0.77), (1.68, 0.44), (1.72, 0.001)],
           lambda q: (22, 141, 178) if abs(q[1]-mid) < 0.24 else (215, 222, 220))
    for x in (-2.86, -1.6, -0.14, 1.23):
        barrel([(x-0.058, 0.978), (x-0.045, 1.005), (x+0.045, 1.005), (x+0.058, 0.978)],
               lambda q: (95, 106, 112))
        box(x, 1.02, 0, 0.18, 0.37, 1.47, rubber)
    box(-0.81, 1.03, 0, 5.06, 0.13, 2.12, steel)
    box(-0.81, 3.13, 0, 4.26, 0.046, 0.49, steel)
    for x in (-2.2, 0.61):
        box(x, 3.17, 0, 0.48, 0.09, 0.48, rubber)
        box(x, 3.26, 0, 0.55, 0.043, 0.55, steel)
    for s in (-1, 1):
        box(-3.43, 0.88, s*0.25, 0.043, 2.31, 0.043, steel)
        box(-0.82, 1.24, s*1.02, 4.9, 0.082, 0.082, (32, 99, 119))
        for x in (-2.8, -0.86, 1.24):
            box(x, 1.214, s*1.02, 0.085, 0.14, 0.14, brass)
        box(3.48, 0.29, s*0.74, 0.12, 0.27, 0.12, steel)
    for i in range(9):
        box(-3.43, 0.97 + i*0.26, 0, 0.04, 0.034, 0.5, steel)
    box(3.55, 0.29, 0, 0.13, 0.12, 1.95, rubber)


def _mesh_arrays(kind, color, dents, burnt, player, steer_wheels, door=None):
    """car_arrays of a vehicle that has a mesh (carmesh): its body in the car's colour, wheels unless the renderer draws
    them, and the load bed of the crew trucks that share the cargo truck's model.  door = "open" leaves the driver's
    doorway open, "leaf" gives only the door itself."""
    name, ex = V.IDS[kind], V.EXTRA[kind]
    fixed = V.FIXED[kind]
    sketch = carmesh.index()[name].get("sketch")
    body, roof_colour, stripe = paint_scheme(kind, color, player)
    if door and carmesh.door_skin(name) is None:
        door = None
    roof_spec = None
    if roof_colour is not None and V.STYLE[kind] in carbody.LOFT_STYLES:
        cut_y = carmesh.roof_cut_y(name)
        if cut_y is not None:
            roof_spec = (cut_y, roof_colour)
    parts, tags = carmesh.body_parts(name, body, stripe, visual_dims(kind)[1],
                                     None if player or sketch else big_paint(kind, color), door, roof_spec)
    if stripe is not None:                            # lowered suspension: the body sits down over its wheels
        parts = [(p - np.array((0.0, V.STRIPED_DROP, 0.0), np.float32), c, d) for p, c, d in parts]
    bed = carmesh.index()[name].get("bed")
    if ex in ("washer", "garbage") and door != "leaf":
        if ex == "washer":
            # Keep the municipal cab, running gear and low rear lamp cluster.
            pos = np.concatenate([p[0] for p in parts])
            col = np.concatenate([p[1] for p in parts])
            x, y, _ = pos.reshape(-1, 3, 3).mean(1).T
            keep = np.repeat((x >= 1.85) | (y <= 1.06), 3)
            parts, tags = [(pos[keep], col[keep], True)], tags[keep]
        first = len(parts)
        _municipal(parts, ex == "washer")
        # Use the same gloss, reflection and road grime pass as the cab on the tank.
        if ex == "washer":
            extra = [np.column_stack((np.ones(len(p[0])), p[3])) if len(p) == 4
                     else np.zeros((len(p[0]), 2)) for p in parts[first:]]
            tags = np.concatenate([tags, *extra]).astype(np.float32)
    if bed:                                           # (tail x, cab back x, floor height): the cargo body makes way
        xb, x1, floor = bed
        pos = np.concatenate([p[0] for p in parts])
        col = np.concatenate([p[1] for p in parts])
        mid = pos.reshape(-1, 3, 3).mean(1)
        keep = np.repeat(~((mid[:, 0] < x1) & (mid[:, 1] > floor)), 3)
        parts, tags = [(pos[keep], col[keep], True)], tags[keep]

        def add(v, n, rgb):
            parts.append((v, np.tile(np.array(rgb, np.float32) * _shade(np.array(n, np.float32)), (len(v), 1)), True))

        def box(cx_, cy_, cz_, sx, sy, sz, rgb):
            for v, n in box_faces(cx_, cy_, cz_, sx, sy, sz).values():
                add(v, n, rgb)

        def quad(o, du, dv, n, rgb):
            add(grid_face(o, du, dv, 1, 1), n, rgb)

        _crew_bed(ex, xb, x1, floor, visual_dims(kind)[1], visual_dims(kind)[4], box, quad)
    if name in livery.SIGNS:
        whole = parts
        if door:                                      # the lettering is laid on the whole body, then split like it
            whole = carmesh.body_parts(name, body, stripe, visual_dims(kind)[1])[0]
        extra = _sign_part(name, np.concatenate([p[0] for p in whole]))
        if door:
            inside = carmesh.door_mask(extra[0], carmesh.door_skin(name))
            keep = np.repeat(inside if door == "leaf" else ~inside, 3)
            extra = (extra[0][keep], extra[1][keep], True)
        parts.append(extra)
        tags = np.concatenate((tags, np.zeros((len(extra[0]), 2), np.float32)))
    if ex in ("police", "marica") and not carsketch.beacon(name):
        roof_y = max(float(p[0][:, 1].max()) for p in parts if len(p[0]))
        _police_light_parts(kind, parts, roof_y)
    if door == "open" and not carmesh.index()[name].get("cabin"):
        pocket = _door_pocket(name)
        if stripe is not None:
            pocket = [(p - np.array((0.0, V.STRIPED_DROP, 0.0), np.float32), c, d) for p, c, d in pocket]
        parts += pocket
        tags = np.concatenate((tags, np.zeros((sum(len(p[0]) for p in pocket), 2), np.float32)))
    elif door == "leaf" and not carmesh.index()[name].get("cabin"):  # the inside of the door: trim, a little further in
        inner = [((p + np.array((0.0, 0.0, 0.045), np.float32)).reshape(-1, 3, 3)[:, ::-1].reshape(-1, 3),
                  np.tile(np.array((44, 42, 46), np.float32), (len(p), 1)), True) for p, _c, _d in parts]
        parts += inner
        tags = np.concatenate((tags, np.zeros((sum(len(p[0]) for p in inner), 2), np.float32)))
    if steer_wheels and door != "leaf" and V.STYLE[kind] in ("bus", "van") and not sketch:      # its windows are opaque
        parts.append(_passenger_seats(kind, carmesh.ultra()))
    if not steer_wheels and door != "leaf":
        parts += carmesh.wheel_parts(name)
    if kind in V.RIGS:
        parts = [(p + np.array((V.RIGS[kind].shift, 0.0, 0.0), np.float32), c, d) for p, c, d in parts]
    pos, uv, col = _finish_arrays(parts, dents, burnt, visual_dims(kind)[3])
    if burnt <= 0:
        uv[:len(tags)] = tags
        if dents:                                     # pushed-in panels are lit by their own facets again
            flat = np.concatenate([p[0] for p in parts])[:len(tags)]
            uv[:len(tags), 1][(tags[:, 0] < 3) & (np.abs(pos[:len(tags)] - flat).max(1) > 0.004)] = 0
    return pos, uv, col


def _car_arrays(kind, color, dents=(), burnt=0.0, player=False, steer_wheels=False):
    """Vertices/colours of a car in local space (x forward, y up, z right); dents = [(lx, lz, nx, nz, mag)]."""
    kind = kind % V.N
    L, W, y0, belt, roof = visual_dims(kind)
    st = V.STYLE[kind]
    name = V.IDS[kind]
    ex = V.EXTRA[kind]
    semi = ex == "semi"
    if semi:
        L = V.SEMI_TRACTOR_L                                       # tractor unit only; the trailer is trailer_arrays, hinged at the fifth wheel
    top_h = roof                                                   # full height (cargo box on trucks)
    if st == "truck":
        roof = belt + 1.5                                          # cab roof
    fixed = V.FIXED[kind]
    body_, roof_, _stripe = paint_scheme(kind, color, player)
    two = roof_ is not None
    body_c = np.array(body_, np.float32)
    accent = np.array(roof_, np.float32) if two else body_c
    if st == "bus":
        accent = np.array((40, 100, 190), np.float32)
    rng = np.random.RandomState(kind * 131 + color)
    parts = []                       # (verts, rgb per vertex, deformable)

    def A(c):
        return np.array(c, np.float32)

    def addf(faces, colfn, deform=True):
        for name, (v, n) in faces.items():
            parts.append((v, colfn(name, v, A(n)), deform))

    def quad(o, du, dv, n, col, nu=1, nv=1, deform=True, lst=None):
        v = grid_face(o, du, dv, nu, nv)
        c = np.tile(A(col) * _shade(A(n)), (len(v), 1))
        (parts if lst is None else lst).append((v, c, deform))

    def box(cx_, cy_, cz_, sx, sy, sz, col, deform=True, lst=None):
        for name, (v, n) in box_faces(cx_, cy_, cz_, sx, sy, sz).items():
            (parts if lst is None else lst).append((v, np.tile(A(col) * _shade(A(n)), (len(v), 1)), deform))

    if st == "bike":
        _bike_parts(ex, body_c, A, box, quad, parts, not steer_wheels)
        return _finish_arrays(parts, dents, burnt, belt)
    if st == "heli":
        (_polheli_parts if ex == "polheli" else _heli_parts)(body_c, A, box, quad, parts)
        if name in livery.SIGNS:
            parts.append(_sign_part(name, np.concatenate([p[0] for p in parts])))
        return _finish_arrays(parts, dents, burnt, 1.0)
    if st == "apc":
        _apc_parts(body_c, A, box, quad, parts)
        for wx, wr, wd_ in ([] if steer_wheels else _wheel_layout(st, L)):
            for s_ in (-1, 1):
                v, c = _apc_wheel(wx, wr, s_ * APC_TRACK, s_)
                parts.append((v, c, False))
        return _finish_arrays(parts, dents, burnt, 1.4)
    if st in carbody.LOFT_STYLES and carbody.has(V.IDS[kind]):
        return _loft_arrays(kind, color, dents, burnt, player, steer_wheels, (L, W, y0, belt, roof, st, ex), (body_c, accent, two, rng),
                            parts, A, quad, box)

    # ---- lower body
    def body_col(name, v, n):
        sh = _shade(n)
        c = np.tile(body_c * sh, (len(v), 1))
        c = c * np.clip(0.72 + 0.4 * (v[:, 1:2] - y0) / (belt - y0), 0.6, 1.1)
        if st == "truck":                                                  # behind the cab the slab is the dark chassis frame
            k = np.clip((min(2.45, 0.27 * L) - (L / 2 - v[:, 0:1])) / 0.3, 0.0, 1.0)
            c = c * k + np.array((46, 48, 54), np.float32) * _shade(n) * (1 - k)
        return c
    add_box_h = belt - y0
    BW = W * 0.55 if st == "tractor" else W
    wheels = _wheel_layout(st, L, name)
    panels = box_faces(0, y0, 0, L, add_box_h, BW, 8 if L < 7 else 14, 2, 4)
    if st != "tractor":
        for side, key in ((-1, "left"), (1, "right")):
            z = side * BW / 2
            stations = {-L / 2: y0, L / 2: y0}
            for axle, radius, _ in wheels:
                reach = radius + 0.068
                for f in (-1, -.8, -.5, 0, .5, .8, 1):
                    x = axle + f * reach
                    if -L / 2 < x < L / 2:
                        stations[x] = max(y0, min(belt - 0.085, radius + reach * math.sqrt(1 - f*f)))
            rows = sorted(stations.items())
            triangles = []
            for (a, ya), (b, yb) in zip(rows, rows[1:]):
                lo, hi = (a, ya, z), (b, yb, z)
                up, vp = (a, belt, z), (b, belt, z)
                triangles.extend((lo, hi, vp, lo, vp, up) if side < 0 else (lo, vp, hi, lo, up, vp))
            panels[key] = (np.asarray(triangles, np.float32), (0, 0, side))
    addf(panels, body_col)

    cl_f, cx_f, ft, rt, stp, nwin = _CAB[st]
    if L > 11:
        nwin = 11 if name == "JSP Zglobni" else 9
    if name == "JSP Dvokatnik":
        ft, rt, stp, nwin = 0.020, 0.012, 0.026, 6
    elif name == "JSP Zglobni":
        ft, rt, stp = 0.036, 0.013, 0.023
    elif ex == "coach":
        ft, rt, stp, nwin = 0.12, 0.023, 0.046, 7
    elif st == "bus":
        ft, rt, stp, nwin = 0.065, 0.016, 0.018, 5
    elif name == "Voen Hamer":
        cl_f, cx_f, ft, rt, stp, nwin = 0.44, -0.015, 0.21, 0.028, 0.08, 2
    elif name == "Voena Niva":
        cl_f, cx_f, ft, rt, stp, nwin = 0.68, -0.105, 0.21, 0.13, 0.05, 2
    era = _ERA.get(_ERA_OF.get(V.IDS[kind]))
    if era is not None:
        ft, rt, stp = max(0.0, ft + era[3]), max(0.0, rt + era[4]), stp + era[5]
    cl, cx = L * cl_f, L * cx_f
    if st == "truck":                                                      # forward-control cab, 2.3-2.5 m long, flush with the nose
        cab_fraction = {"fire": 0.40, "armytruck": 0.29, "cargo": 0.28, "semi": 0.40,
                        "tanker": 0.24, "garbage": 0.31, "mixer": 0.27}.get(ex, 0.27)
        cl = min(2.85, cab_fraction*L)
        cx = L / 2 - cl / 2
        roof = min(top_h - 0.06, belt + (2.10 if ex == "semi" else 1.69))
    parts[:] = [(_shape_body(v, kind, st, L, W, y0, belt, cx, cl), c, d) for v, c, d in parts]
    H, cw = roof - belt, W * 0.9
    # ---- cabin (everything in `cab` gets the taper applied)
    cab = []
    side_c = accent if st in ("van",) else body_c
    for name, (v, n) in box_faces(cx, belt, 0, cl, H, cw, 4 if L < 7 else 8, 2, 3).items():
        n = A(n)
        if name == "top":
            cab.append((v, np.tile(np.clip(accent * 1.05 if two and st != "van" else body_c * 1.08, 0, 255) * _shade(n), (len(v), 1)), True))
        else:
            cab.append((v, np.tile(side_c * _shade(n), (len(v), 1)), True))
    gl = lambda n: A(GLASS) * (0.85 + 0.5 * _shade(A(n)))
    wy0, wy1 = belt + 0.10 * H, belt + 0.90 * H
    if st == "bus":
        wy0 = belt + 0.22
    gap = 0.16 if st == "bus" else 0.13
    x_lo, x_hi = cx - cl / 2 + 0.12, cx + cl / 2 - 0.12
    wl = (x_hi - x_lo - gap * (nwin - 1)) / nwin
    dd = st == "bus" and ex == "jsp" and roof > 4.0                          # double-decker: two rows of windows, a floor band between
    rows = [(wy0, belt + 1.30), (belt + 1.70, wy1)] if dd else [(wy0, wy1)]
    for s in (-1, 1):
        for r0, r1 in rows:
            for k in range(nwin):
                xa = x_lo + k * (wl + gap)
                quad((xa, r0, s * (cw / 2 + 0.012)), (wl, 0, 0), (0, r1 - r0, 0), (0, 0, s), gl((0, 0, s)), 2, 1, True, cab)
        if dd:                                                                # cream stripe along the upper-deck floor
            quad((cx - cl / 2 + 0.05, belt + 1.42, s * (cw / 2 + 0.014)), (cl - 0.1, 0, 0), (0, 0.16, 0), (0, 0, s), (232, 226, 200), 1, 1, True, cab)
    if st != "pickup" or True:
        if dd:
            for r0, r1 in ((belt + 0.22, belt + 1.30), (belt + 1.70, belt + 0.93 * H)):
                quad((cx + cl / 2 + 0.012, r0, -(cw / 2 - 0.09)), (0, 0, cw - 0.18), (0, r1 - r0, 0), (1, 0, 0), gl((1, 0, 0)), 2, 1, True, cab)
        else:
            quad((cx + cl / 2 + 0.012, belt + 0.07 * H, -(cw / 2 - 0.09)), (0, 0, cw - 0.18), (0, 0.86 * H, 0), (1, 0, 0), gl((1, 0, 0)), 2, 1, True, cab)
        quad((cx - cl / 2 - 0.012, belt + 0.10 * H, -(cw / 2 - 0.09)), (0, 0, cw - 0.18), (0, 0.78 * H, 0), (-1, 0, 0), gl((-1, 0, 0)), 2, 1, True, cab)
    if player:
        quad((cx - cl / 2, roof + 0.006, -0.16 * W), (cl, 0, 0), (0, 0, 0.32 * W), (0, 1, 0), (240, 240, 240), 2, 1, True, cab)
    if st == "taxi":
        box(cx, roof, 0, 0.42, 0.16, 0.6, (240, 240, 235), True, cab)
        box(cx, roof + 0.16, 0, 0.30, 0.05, 0.5, (30, 30, 34), True, cab)
    if st == "bus":
        box(cx - 1.0, roof, 0, 1.6, 0.22, 1.4, (190, 192, 196), True, cab)         # roof AC unit
        quad((cx + cl / 2 + 0.014, roof - 0.42, -0.9), (0, 0, 1.8), (0, 0.22, 0), (1, 0, 0), (255, 170, 30), 1, 1, True, cab)
    if st == "suv":
        for zz in (-0.62, 0.62):
            box(cx, roof + 0.0, zz * 0.9 * W / 1.4, cl * 0.9, 0.05, 0.05, (28, 28, 30), True, cab)
    if st == "truck":
        _truck_cab(parts, box, quad, A, gl, body_c, L, W, y0, belt, roof, cl, ex)
    for v, c, d in ([] if st == "truck" else cab):
        v = v.copy()
        t = np.clip((v[:, 1] - belt) / H, 0, 1.2)
        k = np.where(v[:, 0] > cx, ft, rt)
        v[:, 0] = cx + (v[:, 0] - cx) * (1 - k * t)
        v[:, 2] *= (1 - stp * t)
        parts.append((v, c, d))

    # ---- lower body details
    xf, xb = L / 2, -L / 2
    round_hl = V.IDS[kind] in _ROUND_LAMPS
    for s in (-1, 1):                                                       # headlights / taillights
        lz = s * 0.26 * W if s > 0 else -0.46 * W
        if round_hl:                                                        # round lamp: an octagon of two crossed quads in a chrome ring
            quad((xf + 0.004, belt - 0.36, lz - 0.01), (0, 0, 0.20 * W + 0.02), (0, 0.26, 0), (1, 0, 0), (200, 200, 204))
            quad((xf + 0.006, belt - 0.34, lz), (0, 0, 0.20 * W), (0, 0.22, 0), (1, 0, 0), (255, 244, 180))
        else:
            quad((xf + 0.006, belt - 0.34, lz), (0, 0, 0.20 * W), (0, 0.22, 0), (1, 0, 0), (255, 244, 180))
        quad((xb - 0.006, belt - 0.34, s * 0.26 * W if s > 0 else -0.46 * W), (0, 0, 0.20 * W), (0, 0.22, 0), (-1, 0, 0), (210, 30, 30))
    if st not in ("bus", "van"):
        quad((xf + 0.006, y0 + 0.16, -0.22 * W), (0, 0, 0.44 * W), (0, belt - y0 - 0.38, 0), (1, 0, 0), (28, 28, 32), 2, 1)       # grille
    if st == "bus":
        if dd:
            panel, trim = (154, 27, 35), (235, 227, 207)
        elif ex == "coach":
            panel, trim = (44, 49, 56), (171, 178, 185)
        elif name == "JSP Zglobni":
            panel, trim = (39, 41, 47), (138, 147, 156)
        else:
            panel, trim = (38, 37, 43), (189, 193, 195)
        quad((xf + 0.011, y0 + 0.16, -0.437*W), (0, 0, 0.874*W),
             (0, 0.26, 0), (1, 0, 0), panel)
        quad((xf + 0.013, y0 + 0.409, -0.437*W), (0, 0, 0.874*W),
             (0, 0.027, 0), (1, 0, 0), trim)
        for side in (-1, 1):
            if dd or name == "Gradski Avtobus":
                _disc(xf+0.016, y0+0.305, side*W*0.366, 0.10, 0.015, (220, 226, 220), parts, 9, "x")
            else:
                quad((xf+0.017, y0+0.23, side*W*0.366-0.13), (0, 0, 0.26),
                     (0, 0.095, 0), (1, 0, 0), (215, 224, 224))
    if st == "van":
        quad((xf + 0.006, belt - 0.5, -0.04), (0, 0, 0.08), (0, 0.42, 0), (1, 0, 0), (210, 210, 214))                       # VW "V"
    bump_c = (120, 122, 128) if st not in ("bus", "taxi") else (60, 62, 66)
    bh = 0.2 if st != "bus" else 0.3
    box(xf + 0.04, y0, 0, 0.12, bh, W * 1.0, bump_c)
    box(xb - 0.04, y0, 0, 0.12, bh, W * 1.0, bump_c)
    quad((xf + 0.106, y0 + 0.03, -0.2), (0, 0, 0.4), (0, 0.12, 0), (1, 0, 0), (236, 236, 226))
    quad((xb - 0.106, y0 + 0.03, -0.2), (0, 0, 0.4), (0, 0.12, 0), (-1, 0, 0), (236, 236, 226))
    for s in (-1, 1):
        zz = s * (W / 2 + 0.008)
        for dx in (cx + cl * 0.30, cx - cl * 0.20):                         # door lines
            if st != "bus":
                quad((dx, y0 + 0.14, zz), (0.03, 0, 0), (0, belt - y0 - 0.14, 0), (0, 0, s), (22, 22, 25))
        if st == "taxi":
            for k in range(14):
                col = (20, 20, 22) if k % 2 else (240, 240, 235)
                quad((xb + 0.35 + k * (L - 0.7) / 14, belt - 0.34, zz), ((L - 0.7) / 14, 0, 0), (0, 0.14, 0), (0, 0, s), col)
        if st == "bus":
            quad((xb + 0.2, belt - 0.42, zz), (L - 0.4, 0, 0), (0, 0.22, 0), (0, 0, s), tuple(accent))
            if s > 0:
                for dx in (L * 0.30, -L * 0.18):
                    quad((dx, y0 + 0.08, zz + 0.004), (1.1, 0, 0), (0, (1.8 if dd else roof - y0 - 0.5), 0), (0, 0, 1), (58, 72, 96), 1, 2)
        mx = cx + cl / 2 - 0.12
        box(mx, belt + 0.18, s * (W / 2 + 0.08), 0.1, 0.1, 0.16, (40, 40, 44))      # mirrors
        if st == "bus":                                                              # big arm-mounted rear-view mirrors
            box(mx - 0.1, belt + 0.55, s * (W / 2 + 0.22), 0.05, 0.42, 0.22, (30, 30, 34))
            box(mx - 0.1, belt + 0.2, s * (W / 2 + 0.12), 0.05, 0.05, 0.22, (30, 30, 34))
    if st == "pickup":
        bx0 = cx - cl / 2 - 0.02
        quad((xb + 0.05, belt + 0.004, -W / 2 + 0.06), (bx0 - xb - 0.05, 0, 0), (0, 0, W - 0.12), (0, 1, 0), (46, 44, 42), 2, 2)
        for s in (-1, 1):
            box((xb + bx0) / 2, belt, s * (W / 2 - 0.05), bx0 - xb, 0.28, 0.08, tuple(body_c * 0.95))
        box(xb + 0.05, belt, 0, 0.08, 0.28, W - 0.1, tuple(body_c * 0.95))
        box(bx0 - 0.05, belt, 0, 0.08, 0.3, W - 0.1, tuple(body_c * 0.9))
    if name == "Voen Hamer":
        for side in (-1,1):
            box(xf-L*0.152, y0+0.14, side*(W/2-0.064), 0.86, 0.19, 0.17, body_c*0.79)
            _disc(xf+0.008, belt-0.095, side*W*0.375, 0.12, 0.015, (200,203,188), parts, 8, "x")
        for i in range(-3, 4):
            quad((xf+0.019, y0+0.225, i*0.079-0.025), (0,0,0.05), (0,0.19,0), (1,0,0), (42,47,42))
    if name == "Voena Niva":
        for side in (-1,1):
            _disc(xf+0.008, belt-0.115, side*W*0.37, 0.103, 0.015, (214,218,208), parts, 8, "x")
            quad((xf+0.016, belt-0.018, side*W*0.37-0.082), (0,0,0.165), (0,0.048,0), (1,0,0), (204,128,60))
    if st == "suv" and name != "Voen Hamer":
        box(xb - 0.2, y0 + 0.1, 0, 0.18, 0.62, 0.62, (30, 30, 32), True)
        box(xb - 0.3, y0 + 0.2, 0, 0.02, 0.42, 0.42, (70, 72, 76), True)
    if rng.rand() < 0.35 and st not in ("bus",):                             # a bit of rust / dirt
        for _ in range(2):
            rx = rng.uniform(-L * 0.35, L * 0.35)
            s = rng.choice((-1, 1))
            quad((rx, y0 + 0.02, s * (W / 2 + 0.009)), (rng.uniform(0.3, 0.7), 0, 0), (0, rng.uniform(0.15, 0.3), 0), (0, 0, s), (112, 62, 38))
    # small details: number plates, door seams and handles, dark wheel-arch shadows, side sills
    quad((xf + 0.012, y0 + 0.08, -0.25), (0, 0, 0.5), (0, 0.12, 0), (1, 0, 0), (236, 236, 230))
    quad((xf + 0.014, y0 + 0.08, -0.25), (0, 0, 0.06), (0, 0.12, 0), (1, 0, 0), (30, 60, 170))
    quad((xb - 0.012, y0 + 0.12, 0.25), (0, 0, -0.5), (0, 0.12, 0), (-1, 0, 0), (236, 236, 230))
    for s in (-1, 1):
        zs = s * (W / 2 + 0.008)
        for dxs in ((cx + cl * 0.05,) if st in ("bus", "truck") else (cx + cl * 0.05, cx - cl * 0.42)):
            quad((dxs, y0 + 0.1, zs), (0.025, 0, 0), (0, belt - y0 - 0.1, 0), (0, 0, s), tuple(body_c * 0.55))
            quad((dxs + 0.12, belt - 0.16, zs + s * 0.004), (0.16, 0, 0), (0, 0.04, 0), (0, 0, s), (40, 40, 44))
        if st == "tractor":
            quad((xb + 0.05, y0 - 0.02, zs), (xf - xb - 0.1, 0, 0), (0, 0.07, 0), (0, 0, s), (40, 40, 42))
        else:
            for (a, r0, _), (b, r1, _) in zip(reversed(wheels[1:]), reversed(wheels[:-1])):
                start, stop = a + r0 + 0.069, b - r1 - 0.069
                if start < stop:
                    quad((start, y0 - 0.02, zs), (stop-start, 0, 0), (0, 0.06, 0), (0, 0, s), (40, 40, 42))
    if name == "JSP Zglobni":
        joint = V.ARTIC_HINGE
        box(joint, y0, 0, 0.76, roof - y0, W*1.014, (43, 43, 46))
        for k in range(8):
            x = joint - 0.326 + k*0.093
            for side in (-1, 1):
                quad((x, y0, side*W*0.513), (0.029, 0, 0), (0, roof-y0, 0), (0, 0, side), (70, 71, 74))
    if st == "tractor":
        box(xf - 0.78, belt - 0.06, 0, 1.43, 0.35, W * 0.40, body_c * 0.96)
        for k in range(5):
            quad((xf - 0.057, belt-0.012+k*0.050, -W*0.184), (0, 0, W*0.368), (0, 0.021, 0), (1, 0, 0), (65, 69, 72))
        for side in (-1, 1):
            box(xb + 0.75, 1.59, side*W*0.43, 1.10, 0.10, 0.37, body_c)
    if st == "bus":
        for side in (-1, 1):
            for yf, color in ((y0+0.14, (215, 50, 44)), (y0+0.26, (220, 138, 52))):
                quad((xb-0.018, yf, side*W*0.35 - 0.14), (0, 0, 0.28), (0, 0.084, 0), (-1, 0, 0), color)
        if ex == "coach":
            for k in range(3):
                xx = xb + 1.55 + k * 1.42
                for side in (-1, 1):
                    quad((xx, y0+0.07, side*(W/2+0.013)), (0.021, 0, 0), (0, 0.67, 0), (0, 0, side), (84, 86, 90))
    _extras(kind, st, ex, L, W, y0, belt, roof, top_h, cx, cl, cw, body_c, accent, parts, box, quad, cab_ref=None)
    if ex == "tow":
        parts.append(_sign_part(V.IDS[kind], np.concatenate([p[0] for p in parts])))
    for wi, (wx, wr, wd_) in enumerate(wheels):                             # wheels (not deformable)
        if steer_wheels:
            continue                                                        # the front pair is drawn separately, turned
        for s in (-1, 1):
            v, c = _cyl(wx, wr, s * (W / 2 - 0.02), wr, wd_, A((26, 26, 28)), A((176, 178, 184)), 12, _COMMERCIAL_RIMS.get(name, ("truck", 5)), s)
            parts.append((v, c, False))

    if fixed == V.ARMY:
        _camo_parts(parts, body_c)
    if semi:                                                                # move the short tractor to the front of the rig's footprint
        parts[:] = [(v + np.array((V.SEMI_SHIFT, 0, 0), np.float32), c, d) for v, c, d in parts]
    return _finish_arrays(parts, dents, burnt, belt)


def _loft_arrays(kind, color, dents, burnt, player, steer_wheels, dims, look, parts, A, quad, box):
    """Car-like vehicles built from carbody's real profile; roof furniture, extras and wheels as for every other model."""
    L, W, y0, belt, roof, st, ex = dims
    body_c, accent, two, rng = look
    name = V.IDS[kind]
    lay = carbody.layout(name, L)
    wheels = _wheel_layout(st, L, name)
    parts += carbody.build(name, L, W, belt, roof, body_c, accent, two, _shade, (58, 76, 98), wheels[0][1])
    cx, cl, cw = lay["cx"], lay["cl"], W * 0.9
    yb = carbody.spec(name, L)["gc"]
    if player:
        quad((cx - cl / 2, roof + 0.006, -0.16 * W), (cl, 0, 0), (0, 0, 0.32 * W), (0, 1, 0), (240, 240, 240), 2, 1)
    if st == "taxi":
        box(cx, roof, 0, 0.42, 0.16, 0.6, (240, 240, 235))
        box(cx, roof + 0.16, 0, 0.30, 0.05, 0.5, (30, 30, 34))
        for s in (-1, 1):
            zz = s * (W / 2 + 0.01)
            for k in range(14):
                quad((-L / 2 + 0.35 + k * (L - 0.7) / 14, belt - 0.34, zz), ((L - 0.7) / 14, 0, 0), (0, 0.14, 0), (0, 0, s),
                     (20, 20, 22) if k % 2 else (240, 240, 235))
    if st == "suv":
        for zz in (-0.62, 0.62):
            box(cx, roof, zz * 0.9 * W / 1.4, cl * 0.9, 0.05, 0.05, (28, 28, 30))
    if rng.rand() < 0.35:                                                    # a bit of rust / dirt
        for _ in range(2):
            rx = rng.uniform(-L * 0.35, L * 0.35)
            s = rng.choice((-1, 1))
            quad((rx, yb + 0.04, s * (W / 2 + 0.009)), (rng.uniform(0.3, 0.7), 0, 0), (0, rng.uniform(0.15, 0.3), 0), (0, 0, s), (112, 62, 38))
    _extras(kind, st, ex, L, W, y0, belt, roof, roof, cx, cl, cw, body_c, accent, parts, box, quad, cab_ref=None)
    for wi, (wx, wr, wd_) in enumerate(wheels):
        if steer_wheels:
            continue
        for s in (-1, 1):
            v, c = _cyl(wx, wr, s * carbody.wheel_track(W, wd_), wr, wd_, A((26, 26, 28)), A(lay["hub"]), 16, lay["rim"], s)
            parts.append((v, c, False))
    return _finish_arrays(parts, dents, burnt, belt)


def _manure_arrays(wheels, level=0):
    """The tractor's single-axle trailer: drawbar, plank body and a steaming heap of manure.  Origin at the drawbar eye on
    the ground, extending towards -x."""
    A = lambda c: np.array(c, np.float32)
    r = V.RIGS[V.TRACTOR]
    parts = []
    T, hw, floor, rail = r.length, r.box_w / 2, 0.78, 1.36
    front, back = -0.8, -T
    wood, edge, iron = (122, 74, 42), (84, 50, 30), (38, 40, 44)

    def box(cx_, cy_, cz_, sx, sy, sz, col):
        for _n, (v, n) in box_faces(cx_, cy_, cz_, sx, sy, sz, bottom=True).items():
            parts.append((v, np.tile(A(col) * _shade(A(n)), (len(v), 1)), False))
    mid, length = (front + back) / 2, front - back
    for side in (-1, 1):                                                    # drawbar: two arms from the eye to the body
        pts = ((0.0, 0.62, side * 0.04), (front, 0.66, side * 0.52))
        _tri_parts(_tube(pts[0], pts[1], 0.045, 6), lambda q: A(iron), parts)
    box(0.0, 0.55, 0, 0.14, 0.12, 0.14, iron)                                # the eye
    box(front + 0.06, 0.22, 0.3, 0.07, 0.44, 0.07, iron)                      # parking leg
    box(mid, floor - 0.16, 0, length - 0.1, 0.16, r.box_w * 0.55, iron)       # chassis
    box(mid, floor, 0, length, 0.1, r.box_w, edge)                            # floor
    for side in (-1, 1):                                                      # plank sides with posts
        for k, y in enumerate((floor + 0.10, floor + 0.34)):
            box(mid, y, side * (hw - 0.04), length, 0.22, 0.07, wood if k else tuple(0.9 * A(wood)))
        for u in np.linspace(back + 0.05, front - 0.05, 5):
            box(u, floor, side * hw, 0.09, rail - floor + 0.02, 0.05, edge)
        box(-r.axle, 0.86, side * (hw + 0.14), 1.15, 0.06, 0.26, iron)        # mudguards
    for u in (front - 0.04, back + 0.04):                                     # head and tail boards
        for k, y in enumerate((floor + 0.10, floor + 0.34)):
            box(u, y, 0, 0.07, 0.22, r.box_w - 0.12, wood if k else tuple(0.9 * A(wood)))
    for side in (-1, 1):
        box(back - 0.02, r.lamp[1] - 0.06, side * r.lamp[2], 0.05, 0.12, 0.14, (214, 30, 28))
    box(-r.axle, r.contacts[0] * 0 + 0.40, 0, 0.1, 0.1, r.box_w + 0.1, iron)   # axle beam
    # the heap: a lumpy mound over the planks, straw showing in it
    rng = np.random.default_rng(242)
    nu, nv = 13, 9
    u = np.linspace(front - 0.08, back + 0.08, nu)
    v = np.linspace(-hw + 0.08, hw - 0.08, nv)
    swell = np.sin(np.linspace(0.12, math.pi - 0.12, nu))[:, None] * np.sin(np.linspace(0.18, math.pi - 0.18, nv))[None, :]
    h = rail - 0.08 + 0.62 * swell ** 0.7 + rng.uniform(-0.07, 0.09, (nu, nv)) * (swell > 0.25)
    h = floor+.065+(h-floor-.065)*(1-.18*level)
    pts = np.stack((np.broadcast_to(u[:, None], (nu, nv)), h, np.broadcast_to(v[None, :], (nu, nv))), axis=2)
    for i in range(nu - 1):
        for j in range(nv - 1):
            for tri in ((pts[i, j], pts[i + 1, j + 1], pts[i + 1, j]), (pts[i, j], pts[i, j + 1], pts[i + 1, j + 1])):
                tri = np.array(tri, np.float32)
                n = np.cross(tri[1] - tri[0], tri[2] - tri[0])
                if n[1] < 0:
                    tri, n = tri[[0, 2, 1]], -n
                n = n / max(np.linalg.norm(n), 1e-6)
                base = (((72, 46, 24), (58, 38, 20), (90, 62, 28), (50, 34, 20), (128, 104, 44)))[int(rng.choice(5, p=(0.34, 0.26, 0.2, 0.14, 0.06)))]
                parts.append((tri, np.tile(A(base) * _shade(A(n)), (3, 1)).astype(np.float32), False))
    if wheels:
        for sd in (-1, 1):
            vv, cc = _cyl(-r.axle, 0.45, sd * (hw + 0.13), 0.45, 0.26, A((26, 26, 28)), A((150, 60, 40)), 12, ("truck", 5), sd)
            parts.append((vv, cc, False))
    return _finish_arrays(parts, (), 0.0, floor)


def _ifa_trailer():
    return carsketch.load(carsketch.IFA, carmesh.mesh_file(carsketch.IFA), trailer=True)[:2]


def trailer_arrays(wheels=True, kind=None, color=0):
    if kind == V.TRACTOR:
        arrays = _manure_arrays(wheels, -color if -4 <= color < 0 else 0)
    elif kind == V.IFA:
        body, tyres = _ifa_trailer()
        parts = [(p, c*255, False) for _, p, c in body]
        if wheels:
            parts.extend((p+hub, c*255, False) for hub, p, c in tyres)
        arrays = _finish_arrays(parts, (), 0., 0.)
        arrays[0][:, 0] -= V.RIGS[kind].hitch
    elif kind == V.TANKER:
        arrays = _tank_trailer_arrays(wheels, color)
    else:
        arrays = _semi_trailer_arrays(wheels, color)
    r = V.RIGS[kind]
    if kind == V.IFA:
        plate, rgb = livery.plate_mesh(kind, color, r.length, r.box_w, 0.62, -r.hitch,
                                      rear_only=True, mounts=carsketch.plates(carsketch.IFA))
    else:
        plate, rgb = livery.plate_mesh(kind, color, r.length, r.box_w, 0.62, rear_only=True)
    pos, uv, col = arrays
    rgba = np.full((len(plate), 4), 255, np.uint8)
    rgba[:, :3] = np.clip(rgb, 0, 255).astype(np.uint8)
    return np.concatenate((pos, plate)), np.concatenate((uv, np.zeros((len(plate), 2), np.float32))), np.concatenate((col, rgba))


# the box of a semi trailer and the tank of a tanker come in these (body, band) colours, one pair per colour number
SEMI_LIVERIES = (((214, 216, 220), (40, 90, 170)), ((232, 232, 228), (176, 34, 38)), ((40, 82, 140), (232, 232, 228)),
                 ((166, 44, 40), (232, 232, 228)), ((46, 104, 70), (238, 190, 40)), ((222, 168, 40), (40, 42, 46)),
                 ((120, 126, 134), (222, 120, 30)))
TANK_LIVERIES = (((196, 200, 206), (190, 40, 36)), ((232, 232, 228), (36, 84, 160)), ((188, 44, 38), (232, 232, 228)),
                 ((232, 190, 40), (40, 42, 46)), ((52, 112, 82), (232, 232, 228)), ((170, 176, 184), (36, 120, 80)))


def _tank_trailer_arrays(wheels=True, color=0):
    """The tanker's semi trailer: an oval tank with domed ends, bands, a walkway and a ladder.  Origin at the kingpin,
    extending towards -x."""
    A = lambda c: np.array(c, np.float32)
    r = V.RIGS[V.TANKER]
    T, parts = r.length, []
    skin, band = TANK_LIVERIES[(color * 5 + color // 6) % len(TANK_LIVERIES)]
    iron, steel = (40, 42, 46), (150, 154, 162)

    def box(cx_, cy_, cz_, sx, sy, sz, col):
        for _n, (v, n) in box_faces(cx_, cy_, cz_, sx, sy, sz, bottom=True).items():
            parts.append((v, np.tile(A(col) * _shade(A(n)), (len(v), 1)), False))

    def face(points, col, out):
        v = A(points)
        n = np.cross(v[1] - v[0], v[2] - v[0])
        if n @ A(out) < 0:
            v, n = v[[0, 2, 1]], -n
        n = n / max(np.linalg.norm(n), 1e-6)
        parts.append((v, np.tile(A(col) * _shade(n), (3, 1)).astype(np.float32), False))
    cy, ry, rz, k = 2.12, 0.98, 1.20, 20
    ring = [(math.sin(math.tau * i / k), math.cos(math.tau * i / k)) for i in range(k + 1)]
    front, back = 0.62, -T + 0.12
    # stations along the tank: (x, radius share); domed at both ends, a coloured band behind and ahead of the middle
    st = [(back, 0.55), (back + 0.07, 0.84), (back + 0.2, 1.0), (back + 1.0, 1.0), (back + 1.45, 1.0),
          (front - 1.45, 1.0), (front - 1.0, 1.0), (front - 0.2, 1.0), (front - 0.07, 0.84), (front, 0.55)]
    for s, ((xa, fa), (xb, fb)) in enumerate(zip(st, st[1:])):
        for i in range(k):
            (sa, ca), (sb, cb) = ring[i], ring[i + 1]
            a, b = (xa, cy + ry * fa * ca, rz * fa * sa), (xa, cy + ry * fa * cb, rz * fa * sb)
            c, d = (xb, cy + ry * fb * cb, rz * fb * sb), (xb, cy + ry * fb * ca, rz * fb * sa)
            col = band if s in (3, 5) or (-0.45 < (ca + cb) / 2 < -0.15) else skin
            out = (0, ca + cb, sa + sb)
            face((a, b, c), col, out)
            face((a, c, d), col, out)
    for x, f, o in ((back, 0.55, -1), (front, 0.55, 1)):
        for i in range(k):
            (sa, ca), (sb, cb) = ring[i], ring[i + 1]
            face(((x + o * 0.03, cy, 0), (x, cy + ry * f * ca, rz * f * sa), (x, cy + ry * f * cb, rz * f * sb)), skin, (o, 0, 0))
    box((front + back) / 2, cy + ry - 0.03, 0, front - back - 1.0, 0.07, 0.62, steel)             # walkway on top
    for u in (back + 1.2, (front + back) / 2, front - 1.2):
        box(u, cy + ry, 0, 0.52, 0.12, 0.52, iron)                                                # filler hatches
    for s in (-1, 1):
        box(back - 0.04, 0.95, s * 0.24, 0.04, 2.15, 0.05, iron)                                  # ladder
        box((front + back) / 2, 1.02, s * 0.98, front - back - 0.9, 0.08, 0.12, steel)            # hose tray
        box(-r.axle + 0.0, 1.12, s * 1.02, 2.5, 0.07, 0.40, iron)                                 # mudguards
        box(-1.9, 0.30, s * 0.72, 0.14, 0.78, 0.14, (60, 62, 68))                                 # landing legs
        box(back - 0.05, 0.94, s * r.lamp[2], 0.06, 0.16, 0.34, (214, 30, 28))                    # tail lamps
        box(back + 0.02, 0.55, s * 0.9, 0.04, 0.4, 0.45, (28, 28, 30))                            # mudflaps
    for y in np.linspace(1.25, 2.85, 6):
        box(back - 0.04, y, 0, 0.03, 0.035, 0.48, iron)
    box(back - 0.015, cy - 0.28, -0.6, 0.02, 0.32, 0.46, (236, 130, 20))                          # hazard plate
    box((front + back) / 2 - 0.2, 0.92, 0, front - back - 0.5, 0.26, 0.86, iron)                  # chassis under the tank
    for u in (back + 0.9, -r.axle + 2.4, -0.2):
        box(u, 1.12, 0, 0.34, 0.20, 1.5, iron)                                                    # saddles
    box(back + 0.0, 0.68, 0, 0.1, 0.14, 2.3, (60, 62, 68))                                        # underride bar
    if wheels:
        for ax in r.contacts:
            for sd in (-1, 1):
                v, c = _cyl(-ax, 0.54, sd * 1.02, 0.54, 0.40, A((26, 26, 28)), A((176, 178, 184)), 12, ("truck", 5), sd)
                parts.append((v, c, False))
    return _finish_arrays(parts, (), 0.0, 1.0)


def _semi_trailer_arrays(wheels=True, color=0):
    """Semi trailer, origin at the kingpin, extending towards -x; hinged to the tractor's fifth wheel by the renderer."""
    A = lambda c: np.array(c, np.float32)
    parts = []
    W, T, y0, top = 2.55, V.SEMI_TRAILER_L, 0.95, 4.05
    body, band = SEMI_LIVERIES[(color * 3 + color // 7) % len(SEMI_LIVERIES)]
    shaded = lambda k_: tuple(int(c_ * k_) for c_ in body)
    def box(cx_, cy_, cz_, sx, sy, sz, col):
        for _n, (v, n) in box_faces(cx_, cy_, cz_, sx, sy, sz).items():
            parts.append((v, np.tile(A(col) * _shade(A(n)), (len(v), 1)), False))
    def quad(o, du, dv, n, col):
        v = grid_face(o, du, dv, 1, 1)
        parts.append((v, np.tile(A(col) * _shade(A(n)), (len(v), 1)), False))
    box(-T / 2 + 0.3, y0, 0, T, top - y0, W, body)                                 # box body
    box(-T / 2 + 0.3, 0.62, 0, T - 0.4, 0.3, 0.9, (40, 42, 46))                    # chassis beam under it
    box(-0.1, 0.78, 0, 0.5, 0.2, 0.9, (40, 42, 46))                                 # kingpin plate
    box(-2.6, 0.3, 0.7, 0.14, 0.7, 0.14, (60, 62, 68))                              # landing legs
    box(-2.6, 0.3, -0.7, 0.14, 0.7, 0.14, (60, 62, 68))
    for sd in (-1, 1):
        zs = sd * (W / 2 + 0.012)
        quad((-T + 0.6, y0 + 1.1, zs), (T - 0.9, 0, 0), (0, 0.55, 0), (0, 0, sd), band)             # livery stripe
        quad((-T + 0.4, y0 - 0.02, zs), (T - 0.6, 0, 0), (0, 0.12, 0), (0, 0, sd), (40, 42, 46))   # lower skirt rail
        for k in range(1, 5):
            quad((-k * T/5 + 0.04, y0+0.025, zs+sd*0.005), (0.15, 0, 0), (0, 0.058, 0), (0, 0, sd), (227, 143, 52))
        for x in np.linspace(-T+0.60, -0.07, 12):
            quad((x, y0+0.12, zs+sd*0.004), (0.039, 0, 0), (0, 0.62, 0), (0, 0, sd), (114, 121, 130))
        for k in range(1, 6):                                                        # panel ribs
            quad((-k * T / 6.0, y0 + 0.1, zs), (0.05, 0, 0), (0, top - y0 - 0.2, 0), (0, 0, sd), shaded(0.82))
        box(-T + 0.15, y0 + 0.2, sd * (W / 2 - 0.2), 0.1, 0.18, 0.2, (210, 30, 30))      # tail lamps
        box(-T - 0.05, 0.62, sd * (W / 2 - 0.3), 0.04, 0.45, 0.5, (30, 30, 34))          # mudflaps
    quad((-T + 0.3 - 0.01, y0 + 0.1, -W / 2 + 0.05), (0, 0, W - 0.1), (0, top - y0 - 0.2, 0), (-1, 0, 0), shaded(0.93))      # rear doors
    quad((-T + 0.3 - 0.012, y0 + 0.1, -0.015), (0, 0, 0.03), (0, top - y0 - 0.2, 0), (-1, 0, 0), (60, 62, 68))
    box(-T + 0.2, 0.62, 0, 0.1, 0.12, W * 0.92, (60, 62, 68))                         # underride bar
    for z in (-0.22, 0.22):
        quad((-T+0.279, y0+0.23, z), (0, 0, 0.034), (0, top-y0-0.48, 0), (-1, 0, 0), (113, 116, 123))
    for ax in ((-T + 1.4, -T + 2.6, -T + 3.8) if wheels else ()):                    # tri-axle (the renderer spins them otherwise)
        for sd in (-1, 1):
            v, c = _cyl(ax, 0.5, sd * (W / 2 - 0.02), 0.5, 0.3, A((26, 26, 28)), A((176, 178, 184)), 12, ("truck", 5), sd)
            parts.append((v, c, False))
    return _finish_arrays(parts, (), 0.0, y0)


def trailer_model(kind=None, color=0):
    pos, uv, col = trailer_arrays(False, kind, color)
    return object_detail(make_model(pos, uv, col), "metal", 5)


def trailer_axles(kind=None):
    """([axle x from the hitch], radius, model of one axle's wheel pair at the origin) of a rig's trailer."""
    if kind == V.IFA:
        _, wheels = _ifa_trailer()
        pos, rgba = _wheel_arrays([(hub[2], p, carmesh._rgba(c*255)) for hub,p,c in wheels])
        return (-V.RIGS[kind].axle,), float(wheels[0][0][1]), _mesh_wheel(kind, pos, rgba)
    A = lambda c: np.array(c, np.float32)
    T, W = V.SEMI_TRAILER_L, 2.55
    tractor = kind == V.TRACTOR
    tanker = kind == V.TANKER
    z, radius, width, hub = ((V.RIGS[kind].box_w / 2 + 0.13, 0.45, 0.26, (150, 60, 40)) if tractor else
                             (1.02, 0.54, 0.40, (176, 178, 184)) if tanker else (W / 2 - 0.02, 0.5, 0.3, (176, 178, 184)))
    vs, cs = [], []
    for sd in (-1, 1):
        v, c = _cyl(0.0, 0.0, sd * z, radius, width, A((26, 26, 28)), A(hub), 12, ("truck", 5), sd)
        vs.append(v)
        cs.append(c)
    v, c = np.concatenate(vs), np.concatenate(cs)
    rgba = np.empty((len(v), 4), np.uint8)
    rgba[:, :3] = np.clip(c, 0, 255)
    rgba[:, 3] = 255
    wheels = object_detail(make_model(v, np.zeros((len(v), 2), np.float32), rgba), "vehicle", 5)
    axle_x = ((-V.RIGS[kind].axle,) if tractor else tuple(-a for a in V.RIGS[kind].contacts) if tanker else
              (-T + 1.4, -T + 2.6, -T + 3.8))
    return axle_x, radius, wheels


def _finish_arrays(parts, dents, burnt, belt):
    """Join the parts, push the dents in, scorch the paint."""
    pos = np.concatenate([p[0] for p in parts])
    col = np.concatenate([p[1] for p in parts]).astype(np.float32)
    deform = np.concatenate([np.full(len(p[0]), p[2]) for p in parts])
    pos0 = pos.copy() if dents else pos
    for (lx, lz, nx, nz, mag) in dents:
        d = np.hypot(pos[:, 0] - lx, pos[:, 2] - lz)
        rad = 0.46 + min(mag, 0.32) * 1.25
        u = np.clip(1 - d / rad, 0, 1)
        f = (u ** 2.2 - 0.06 * np.exp(-((d / rad - 0.82) / 0.12) ** 2)) * deform
        pos[:, 0] += nx * mag * f
        pos[:, 2] += nz * mag * f
        pos[:, 1] -= 0.035 * mag * np.maximum(f, 0.0) * (pos[:, 1] > belt - 0.2)
        stress = np.clip(np.maximum(f, 0.0) * mag * 2.0, 0, 1)
        col *= (1 - 0.20 * stress)[:, None]
        col += np.array((4.0, 3.0, 2.0), np.float32) * stress[:, None]
    if dents:                                         # many hits on one spot (a wreck traffic keeps running into) pushed a panel
        for ax, k in ((0, 0.22), (2, 0.30)):          # through the cabin and out the far side: crumple at most this share of the car
            lim = k * (pos0[:, ax].max() - pos0[:, ax].min())
            np.clip(pos[:, ax], pos0[:, ax] - lim, pos0[:, ax] + lim, out=pos[:, ax])
    if burnt > 0:
        col = col * (1 - 0.8 * burnt) + 14 * burnt
    col = np.clip(col, 0, 255)
    rgba = np.empty((len(pos), 4), np.uint8)
    rgba[:, :3] = col
    rgba[:, 3] = 255
    uv = np.zeros((len(pos), 2), np.float32)
    offset = 0
    for part in parts:
        end = offset + len(part[0])
        if len(part) == 4:
            uv[offset:end, 1] = part[3]
        offset = end
    return pos.astype(np.float32), uv, rgba


def door_geom(kind):
    """Driver's door: (hinge x, door length) in car-local space (see vehicles.door_geom)."""
    return V.door_geom(kind)


def door_pivot(kind):
    """(x, z) of the driver's door hinge in car-local space."""
    skin = carmesh.door_skin(V.IDS[kind]) if carmesh.has(V.IDS[kind]) else None
    if skin is None:
        return door_geom(kind)[0], -(visual_dims(kind)[1] / 2 + 0.03)
    return door_geom(kind)[0], skin[1]


def door_model(kind, color):
    """The swinging door panel; hinge at the origin, panel along -x, outer face toward -z."""
    if carmesh.has(V.IDS[kind]) and carmesh.door_skin(V.IDS[kind]) is not None:        # the model's own door, cut out of it
        pos, uv, col = car_arrays(kind, color, player=color < 0, steer_wheels=True, door="leaf")
        x, z = door_pivot(kind)
        pos = pos - np.array((x, 0.0, z), np.float32)
        return upload_car(kind, color, (pos, uv, col))
    L, W, y0, belt, roof = visual_dims(kind)
    _hx, dl = door_geom(kind)
    fixed = V.FIXED[kind]
    bc = paint_scheme(kind, color)[0]
    H = (belt + 1.5 if V.STYLE[kind] == "truck" else roof) - belt
    parts = []
    for y_, h_, c_, t_ in ((y0 + 0.1, belt - y0 - 0.1, bc, 0.07), (belt, 0.75 * H, GLASS, 0.03), (belt + 0.75 * H, 0.05, bc, 0.05)):
        for name, (v, n) in box_faces(-dl / 2, y_, 0, dl, h_, t_).items():
            parts.append((v, np.tile(np.array(c_, np.float32) * _shade(np.array(n, np.float32)), (len(v), 1))))
    pos = np.concatenate([q[0] for q in parts]).astype(np.float32)
    rgba = np.empty((len(pos), 4), np.uint8)
    rgba[:, :3] = np.clip(np.concatenate([q[1] for q in parts]), 0, 255)
    rgba[:, 3] = 255
    return object_detail(make_model(pos, np.zeros((len(pos), 2), np.float32), rgba), "paint", kind)


_BUS_BELLOWS_HALF = 0.58
_BUS_BELLOWS_OVERLAP = 0.06


def _bus_section(arrays, rear=False):
    """Trim the existing bus shell at the bellows, preserving materials on cut triangles."""
    pos, uv, col = arrays
    side = -1 if rear else 1
    cut = V.ARTIC_HINGE + side * _BUS_BELLOWS_HALF
    dist = ((pos[:, 0] - cut) * side).reshape(-1, 3)
    inside = dist >= 0
    keep = np.repeat(inside.all(axis=1), 3)
    edges = np.flatnonzero(inside.any(axis=1) & ~inside.all(axis=1))
    attrs = np.column_stack((pos, uv, col)).reshape(-1, 3, 9)
    clipped = []
    for i in edges:
        face = []
        for j in range(3):
            a, b = attrs[i, j - 1], attrs[i, j]
            da, db = dist[i, j - 1], dist[i, j]
            if (da >= 0) != (db >= 0):
                face.append(a + (b - a) * da / (da - db))
            if db >= 0:
                face.append(b)
        for j in range(1, len(face) - 1):
            clipped.extend((face[0], face[j], face[j + 1]))
    if not clipped:
        return pos[keep], uv[keep], col[keep]
    cut_vertices = np.asarray(clipped, dtype=np.float32)
    cut_vertices[:, 4] = 0                              # a packed normal cannot be interpolated: facets along the cut
    # Clipping appends opaque triangles after windows. Restore glass-last order.
    pos = np.concatenate((pos[keep], cut_vertices[:, :3]))
    uv = np.concatenate((uv[keep], cut_vertices[:, 3:5]))
    col = np.concatenate((col[keep], np.rint(cut_vertices[:, 5:]).astype(np.uint8)))
    order = np.argsort(uv[:, 0] == 2, kind="stable")
    return pos[order], uv[order], col[order]


def bus_rear_model():
    arrays = car_arrays(V.ARTIC_BUS, 0, steer_wheels=True)
    return upload_car(V.ARTIC_BUS, 0, _bus_section(arrays, rear=True))


def bus_bellows_arrays(bend):
    """The folds span the front and rear cross-sections at the given articulation angle."""
    _, width, _, _, top = visual_dims(V.ARTIC_BUS)
    bottom = 0.34                                    # level with the lower edge of the body shell (no slot under the folds)
    hinge, gap = V.ARTIC_HINGE, _BUS_BELLOWS_HALF + _BUS_BELLOWS_OVERLAP
    c, s = math.cos(bend), math.sin(bend)
    rings = []
    for i in range(13):
        f = i / 12
        w = width * 0.5 - (0.05 if i % 2 else 0.0)
        roof = top - (0.045 if i % 2 else 0.015)
        rings.append([((1 - f) * (hinge + gap) + f * (hinge - gap * c - z * s), y,
                       (1 - f) * z + f * (-gap * s + z * c))
                      for y, z in ((bottom, w), (roof, w), (roof, -w), (bottom, -w))])
    pos, colors = [], []
    for i, (a, b) in enumerate(zip(rings, rings[1:])):
        for j in range(4):
            k = (j + 1) % 4
            pos.extend((a[j], a[k], b[k], a[j], b[k], b[j]))
            shade = (59 if i % 2 == 0 else 39) + (9 if j == 1 else 0)
            colors.extend([(shade, shade, shade + 3, 255)] * 6)
    return np.asarray(pos, np.float32), np.zeros((len(pos), 2), np.float32), np.asarray(colors, np.uint8)


def car_scene_arrays(kind, color, dents=(), burnt=0.0, player=False, door=None):
    arrays = car_arrays(kind, color, dents, burnt, player, steer_wheels=True, door=door)
    return _bus_section(arrays) if kind == V.ARTIC_BUS else arrays


def car_model(kind, color, dents=(), burnt=0.0, player=False, steer_wheels=False, scene=False, door=None):
    pos, uv, col = car_scene_arrays(kind, color, dents, burnt, player, door) if scene else car_arrays(kind, color, dents, burnt, player, steer_wheels)
    return attach_proxy(upload_car(kind, -1 if player else color, (pos, uv, col)), (kind, player, scene, door), pos)


def attach_proxy(m, key, pos, proxy=None):
    """Give car model m the low-poly shadow proxy for `key` (the first time: the vertices a model worker made, or built here from pos).
    Returns m."""
    if m is None or not PROXY_ON:
        return m
    px = _PROXY_BY_KIND.get(key, False)
    if px is False:
        q = shadow_proxy_arrays(pos) if proxy is None else proxy
        px = _PROXY_BY_KIND[key] = make_model(q, np.zeros((len(q), 2), np.float32), np.full((len(q), 4), 255, np.uint8)) if len(q) else None
    if px is not None:
        SHADOW_PROXY[m.meshes[0].vaoId] = px
    return m


# ------------------------------------------------------------------ low-poly shadow proxies: the projected car shadow draws ~1.3K instead of ~4.4K triangles
# One proxy per car kind (colour and dents don't change the silhouette enough to matter), built once (~7 ms) and kept for the session.
PROXY_ON = os.environ.get("SK242_SHADOW_PROXY") != "0"
CLUSTER_OWNER = {}               # static VAO -> owner of its GPU visibility tree
SHADOW_PROXY = {}                # car model's VAO id -> its proxy model (render._proj_shadow looks it up)
_PROXY_BY_KIND = {}


def shadow_proxy_arrays(pos, cell=0.14):
    """Vertex clustering: snap vertices to a `cell` m grid, move each cluster to its mean, drop collapsed and duplicate triangles.
    The silhouette stays within one cell of the real mesh, which is all a flat projected shadow shows."""
    p = np.asarray(pos, np.float32).reshape(-1, 3)
    p = p[:len(p) - len(p) % 3]
    if not len(p):
        return p
    _, inv = np.unique(np.floor(p / cell).astype(np.int64), axis=0, return_inverse=True)
    inv = inv.ravel()
    cnt = np.bincount(inv)
    cen = np.stack([np.bincount(inv, p[:, i]) / cnt for i in range(3)], 1).astype(np.float32)
    t = inv.reshape(-1, 3)
    t = t[(t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2])]
    _, first = np.unique(np.sort(t, 1), axis=0, return_index=True)
    return cen[t[np.sort(first)].ravel()]


def car_material_variant(kind, color):
    """Keep material variation consistent between the car's render models."""
    if kind == V.ARTIC_BUS:
        return kind  # The shared rear body uses the same material as the front.
    return kind + 7 * V.base_color(color)


# ------------------------------------------------------------------ glossy cars: clear-coat / metallic paint and reflective glass
# One extra shader, no extra draw calls: procedural sky/cloud reflections and sun/moon highlight.
from renderer_v2.motion import vertex as motion_vertex
OBJECT_VS = motion_vertex("""#version 330
in vec3 vertexPosition; in vec2 vertexTexCoord; in vec4 vertexColor;
in vec3 vertexNormal;
uniform mat4 mvp; uniform mat4 matModel;
out vec4 fragColor; out vec3 wp; out vec3 localPos; out vec2 uv;
out vec3 smoothDirection;
void main(){
    smoothDirection = mat3(matModel)*vertexNormal;
    fragColor = vertexColor; uv = vertexTexCoord; localPos = vertexPosition;
    wp = (matModel * vec4(vertexPosition, 1.0)).xyz;
    gl_Position = mvp * vec4(vertexPosition, 1.0); }""")

VEHICLE_WEAR = """
uniform sampler2D texture1;
uniform int carWearReady;
uniform float carWearStrength;
vec4 wearAtlasTile(vec2 uv, vec2 dx, vec2 dy, float idx){
  float col = mod(idx, 10.0);
  float row = floor(idx * 0.1);
  vec2 coord = (vec2(col, row) + clamp(uv, 0.01, 0.99)) * 0.1;
  return textureGrad(texture1, coord, dx * 0.1, dy * 0.1);
}
vec4 vehicleWear(vec3 color, vec3 localPos, vec3 localN, float wearSeed){
  float s = clamp(carWearStrength, 0.0, 1.0);
  if (s <= 0.001) return vec4(color, 0.0);
  float lvl = pow(s, 0.65);
  float wearK = mix(0.22, 1.0, smoothstep(0.05, 0.90, fract(wearSeed * 0.371 + 0.19)));
  float roadDust = 1.0 - smoothstep(0.32, 1.02, localPos.y);
  color *= mix(vec3(1.0), vec3(0.68, 0.63, 0.56), roadDust * (0.10 + 0.28 * wearK) * lvl);
  if (carWearReady == 0) return vec4(color, roadDust * 0.24 * lvl);
  vec2 panel = surfaceProjection(localPos, localN);
  vec2 dx = dFdx(panel), dy = dFdy(panel);
  float distFade = 1.0 - smoothstep(0.040, 0.115, max(length(dx), length(dy)));
  if (distFade <= 0.001) return vec4(color, roadDust * 0.24 * lvl);
  // Layer 1: fine micro-wear (swirls, water spots, stone chips: tiles 50..99).
  vec2 fUv = panel * 1.15 + vec2(fract(wearSeed * 0.13) * 3.7, fract(wearSeed * 0.29) * 5.1);
  vec2 fCell = floor(fUv);
  float fIdx = 50.0 + mod(wearSeed + floor(surfaceHash(fCell + vec2(wearSeed * 0.17, 1.3)) * 50.0), 50.0);
  vec4 fineW = wearAtlasTile(fract(fUv), dx * 1.15, dy * 1.15, fIdx);
  float fineA = min(0.90, fineW.a * (0.28 + 0.55 * wearK) * lvl * distFade);
  color = mix(color, fineW.rgb, fineA);
  float rough = max(roadDust * 0.24 * lvl, fineA * 0.88);
  // Layer 2: sparse localized decals (tiles 0..24 rust/mud/peel; 25..49 scratches/chips).
  vec2 dScale = vec2(0.85, 0.95);
  vec2 dUv = panel * dScale + vec2(fract(wearSeed * 0.41) * 4.3, fract(wearSeed * 0.67) * 2.9);
  vec2 dCell = floor(dUv);
  float roll = surfaceHash(dCell + vec2(wearSeed * 0.31 + 3.7, 9.1));
  float prob = ((0.18 + 0.42 * wearK) + roadDust * (0.16 + 0.26 * wearK)) * (0.45 + 0.55 * lvl);
  if (roll < prob){
    float h2 = surfaceHash(dCell + vec2(17.3, wearSeed * 0.53 + 2.1));
    float heavy = step(0.38 - 0.28 * roadDust - 0.18 * wearK, h2);
    float dIdx = heavy > 0.5 ? mod(wearSeed * 3.0 + floor(h2 * 73.0), 25.0)
                             : 25.0 + mod(wearSeed * 5.0 + floor(h2 * 89.0), 25.0);
    vec4 dec = wearAtlasTile(fract(dUv), dx * dScale, dy * dScale, dIdx);
    float decA = min(0.96, dec.a * (0.45 + 0.55 * wearK) * (0.40 + 0.60 * lvl) * distFade);
    color = mix(color, dec.rgb, decA);
    rough = max(rough, decA * 0.95);
  }
  return vec4(color, clamp(rough, 0.0, 1.0));
}
"""
_DYNAMIC_LIGHT = ("""
uniform sampler2D texture3;
uniform mat4 lightVP;
uniform vec4 shd;
uniform float lampGain[16];
uniform vec4 lampP[16], lampInfo;
uniform vec3 SUNCOL, wetView, wetSkyH;
uniform vec4 wetInfo;
""" + renderer_v2.shader("shadows.glsl") + renderer_v2.shader("reflection.glsl") + renderer_v2.shader("actor.glsl"))

# Opposite signs select complementary pixels without alpha blending or depth sorting.
_LOD_FS = """
uniform vec4 lodBand[2]; // eye + radius, signed inverse feather width + vertical scale
void lodClip(vec3 p){
  if(lodBand[1].x == 0.) return;
  vec3 delta = p - lodBand[0].xyz;
  delta.y *= lodBand[1].y;
  float t = (lodBand[0].w - length(delta)) * abs(lodBand[1].x);
  float grain = fract(52.9829189*fract(dot(floor(gl_FragCoord.xy),vec2(.06711056,.00583715))));
  if ((lodBand[1].x > 0.) == (grain >= smoothstep(-.5,.5,t))) discard;
}
"""
_lod_locations = {}


def lod_band(model, band=None, side=1.):
    sh = model.materials[0].shader
    if sh.id not in _lod_locations:
        _lod_locations[sh.id] = rl.get_shader_location(sh, "lodBand[0]")
    values = rl.ffi.new("float[8]")
    if band:
        eye, radius, width, vertical = band
        values[0], values[1], values[2], values[3] = *eye, radius
        values[4], values[5] = side / width, vertical
    rl.set_shader_value_v(sh, _lod_locations[sh.id], values, rl.SHADER_UNIFORM_VEC4, 2)


PAVER_GAPS = """float yardHash(ivec2 i, uint salt){
  uint h = uint(i.x)*73856093u ^ uint(i.y)*19349663u ^ salt*83492791u;
  h = (h ^ (h >> 13u))*1274126177u;
  return float((h ^ (h >> 16u)) & 65535u)/65535.;
}
// Whole blocks of pavers are gone.  s counts slabs; returns how open the ground is and 1 where asphalt fills it, 0 for dirt.
vec2 paverGap(vec2 s, float aged, float ragged){
  vec2 span = vec2(4., 6.);
  ivec2 block = ivec2(floor(s/span));
  if (yardHash(block,41u) > .10+.30*aged) return vec2(0.);
  vec2 size = 1.+floor(vec2(yardHash(block,42u)*2.99, 1.+yardHash(block,43u)*2.99));
  vec2 at = s-vec2(block)*span-floor(vec2(yardHash(block,44u), yardHash(block,45u))*(span-size+.99));
  vec2 d = min(at, size-at);
  float asphalt = step(.55, yardHash(block,46u));
  float open = smoothstep(0., .06, min(d.x,d.y)+ragged*(asphalt > .5 ? .06 : .2));
  if (asphalt < .5 && yardHash(ivec2(floor(s)),47u) < .2) {       // a few pavers are still lying in the dirt
    vec2 rim = .5-abs(fract(s)-.5);
    open *= 1.-smoothstep(.03, .09, min(rim.x,rim.y)+ragged*.2);
  }
  return vec2(open, asphalt);
}
"""
# Lanes of the Old Bazaar: the eye's ray is followed down between the stones, so they stand out of the joints and hide what is behind them.
STONE_RELIEF = """const float COBBLE = .055, FLAG = .03;      // metres from the bottom of the joints to the top of the stones
vec2 cobbleAt[9], cobbleTall[9]; vec2 flagWarp;
float pit;                                                                   // 1 where the last stone that was asked for is gone
float worn;                                                                  // 0 a kept lane .. 1 one that nobody has repaired for years
vec2 flagGrid(vec2 p, float turn){
  vec2 s = vec2(dot(p, vec2(cos(turn), sin(turn))), dot(p, vec2(-sin(turn), cos(turn)))) + flagWarp;
  s.x += 0.5 * 0.95 * mod(floor(s.y / 0.62), 2.0);                            // broken joints
  return s;
}
// How high a stone stands: some have sunk, and where the lane is worn some are gone.
float stoneSeat(vec2 cell, float loss){
  float r = h21(cell + 21.3);
  return r < loss ? 0.0 : r < loss * 2.2 + 0.05 ? 0.62 : 1.0 - 0.16 * h21(cell + 2.9);
}
void gatherStones(vec2 p){
  vec2 id = floor(p / 0.52);
  for (int k = 0; k < 9; k++) {
    vec2 c = id + vec2(k % 3 - 1, k / 3 - 1);
    cobbleAt[k] = (c + 0.12 + 0.76 * vec2(h21(c + 5.7), h21(c + 11.3))) * 0.52;
    cobbleTall[k] = vec2(stoneSeat(c, 0.012 + 0.20 * worn), h21(c + 17.0) - 0.5);
  }
}
// 0 in the joint, 1 on top of the highest stone. turn < 0: cobbles, else flagstones laid at that angle.
float stoneHeight(vec2 p, float turn){
  if (turn < 0.0) {
    float near = 1e3, edge = 1e3; int a = 0;
    for (int k = 0; k < 9; k++) { vec2 v = p - cobbleAt[k]; float d = dot(v, v); if (d < near) { near = d; a = k; } }
    for (int k = 0; k < 9; k++) if (k != a) {                                 // to the nearest side of its cell
      vec2 v = p - cobbleAt[k];
      edge = min(edge, (dot(v, v) - near) * 0.5 * inversesqrt(dot(cobbleAt[k] - cobbleAt[a], cobbleAt[k] - cobbleAt[a]) + 1e-6));
    }
    float x = clamp((edge - 0.010) / 0.075, 0.0, 1.0), lean = cobbleTall[a].y * 0.35 * dot(p - cobbleAt[a], vec2(1.0, 0.6));
    pit = step(cobbleTall[a].x, 0.0);
    if (pit > 0.5) return 0.3 * _pnVal(p * 13.0) * _pnVal(p * 4.1);          // gone: gravel in the hole
    return clamp(sqrt(x * (2.0 - x)) * (cobbleTall[a].x * (0.90 + 0.10 * smoothstep(0.0, 0.22, edge)) + lean), 0.0, 1.0);
  }
  vec2 g = flagGrid(p, turn) / vec2(0.95, 0.62), f = (0.5 - abs(fract(g) - 0.5)) * vec2(0.95, 0.62);
  float x = clamp((min(f.x, f.y) - 0.006) / 0.030, 0.0, 1.0);
  float seat = stoneSeat(floor(g), 0.006 + 0.09 * worn);
  pit = step(seat, 0.0);
  return pit > 0.5 ? 0.3 * _pnVal(p * 13.0) * _pnVal(p * 4.1) : sqrt(x * (2.0 - x)) * seat;
}
// -> where the ray meets a stone (xy), its height there (z) and how much of the sun the stones around it take away (w)
vec4 stoneTrace(vec2 p, float turn, float deep, vec3 V, out vec2 slope){
  vec2 run = -V.xz / max(V.y, 0.24) * deep;
  gatherStones(p + 0.5 * run);
  float a = 0.0, b = 1.0;
  for (int k = 1; k <= 12; k++) {
    float t = float(k) / 12.0;
    if (1.0 - t <= stoneHeight(p + run * t, turn)) { b = t; break; }
    a = t;
  }
  for (int k = 0; k < 4; k++) {
    float t = 0.5 * (a + b);
    if (1.0 - t <= stoneHeight(p + run * t, turn)) b = t; else a = t;
  }
  p += run * b;
  float h = stoneHeight(p, turn), open = pit, e = 0.007, shade = 0.0;
  slope = clamp(vec2(stoneHeight(p + vec2(e, 0.0), turn) - stoneHeight(p - vec2(e, 0.0), turn),
                     stoneHeight(p + vec2(0.0, e), turn) - stoneHeight(p - vec2(0.0, e), turn)) * deep / (2.0 * e), -1.5, 1.5);
  vec2 sun = SUNL.xz / max(SUNL.y, 0.2) * deep;
  for (int k = 1; k <= 5; k++) {
    float up = (1.0 - h) * float(k) / 5.0;
    shade = max(shade, smoothstep(0.02, 0.16, stoneHeight(p + sun * up, turn) - h - up));
  }
  pit = open;
  return vec4(p, h, shade);
}
"""
OBJECT_FS = """#version 330
in vec4 fragColor; in vec3 wp; in vec3 localPos; in vec2 uv;
uniform sampler2D texture0;
uniform vec4 colDiffuse; uniform vec4 colSpecular;
uniform vec3 SUNL;
out vec4 finalColor;
""" + surfacepack.SHADER + VEHICLE_WEAR + PAVER_GAPS + """// yardground.noise and yardground.wear, bit for bit: the tufts of pathwear.py stand on what is worn here.
float yardNoise(vec2 p, float size, uint salt){
  p /= size; ivec2 i = ivec2(floor(p)); vec2 f = fract(p); f = f*f*(3.-2.*f);
  return mix(mix(yardHash(i,salt), yardHash(i+ivec2(1,0),salt), f.x),
             mix(yardHash(i+ivec2(0,1),salt), yardHash(i+ivec2(1,1),salt), f.x), f.y);
}
// Objects have the expanded pack only (surfacepack.bind): the other packs would read as black here.
vec3 looseGround(vec2 q, vec2 world, float family, float strength, vec2 dx, vec2 dy){
  return generatedSurfaces == 2 ? surfaceSampleGrad(q,world,family,strength,dx,dy).rgb*2. : vec3(1.);
}
void main(){
  vec4 base; float stand = 1.;                                       // 0 in the joints of a paving picture, 1 on its stones
  if (colSpecular.b > .99) {
    // courtyards.face_uv: 64 x the 128-pixel atlas cell + mirrored repeats at the real size of the picture.
    vec2 cell = floor(uv / 64.), p = uv - 64.*cell, dx = dFdx(uv), dy = dFdy(uv);
    float size = 1.;
    if (fragColor.a < .999) {
      // Paving polygons span whole streets: repeat from the position. p packs the size and the bearing.
      // Undo the interpolation error first: kilometres from the origin it would shift the joints by centimetres.
      size = round(p.x-1.) / 20.;
      float a = round((p.y-1.)*16.) / 128.;
      mat2 turn = mat2(cos(a), -sin(a), sin(a), cos(a)) / size;
      p = turn*localPos.xz; dx = turn*dFdx(localPos.xz); dy = turn*dFdy(localPos.xz);
    }
    // Stop at the mip where a cell is one texel and keep the filter inside the cell, so its neighbours never bleed in.
    float px = max(max(length(dx), length(dy)) * 113., 1.), k = min(1., 128./px);
    float edge = min(.5, px/128.);
    vec2 tc = clamp(.06 + .88*abs(fract(.5*p)*2.-1.), edge, 1.-edge), grid = vec2(textureSize(texture0, 0)) / 128.;
    base = textureGrad(texture0, (cell+tc)/grid, dx*k*.88/grid, dy*k*.88/grid);
    float joint = fragColor.a < .999 ? 1.-smoothstep(.2, .42, dot(base.rgb, vec3(.333))) : 0.;
    stand = 1.-joint;
    base *= colDiffuse * vec4(fragColor.rgb, 1.);
    if (fragColor.a < .999) {
      // Worn slabs: alpha is the distance to the edge. Edges crumble, a few pieces are gone, moss sits in the joints.
      vec2 g = localPos.xz;
      float aged = clamp((.6*yardNoise(g,17.,31u)+.4*yardNoise(g,5.,32u)-.28)/.44, 0., 1.);
      float n = .6*yardNoise(g,.4,35u)+.4*yardNoise(g,.13,36u);
      float lost = smoothstep(0., .07, .3*aged+.02-(fragColor.a*255.-194.)/100.+(n-.5)*.45);
      lost = max(lost, smoothstep(.0, .06, yardNoise(g,1.1,37u)+(n-.5)*.3-1.22+.32*aged));
      vec2 gap = paverGap(p*size/vec2(.8,.4), aged, n-.5);
      lost = max(lost, gap.x*(1.-gap.y));
      float plants = smoothstep(.42, .62, .7*yardNoise(g,.75,38u)+.3*n);
      base.rgb = mix(base.rgb, vec3(.20,.24,.11), .65*joint*smoothstep(.25,.9,aged));
      if (lost > 0.) {
        vec2 q = g/1.5, qx = dFdx(q), qy = dFdy(q);
        vec3 soil = vec3(.33,.28,.21)*looseGround(q,g,3.,1.,qx,qy);
        vec3 green = vec3(.33,.43,.20)*looseGround(q,g,2.,1.,qx,qy);
        base.rgb = mix(base.rgb, mix(soil,green,plants), lost)*(1.-1.4*lost*(1.-lost));
      }
      if (gap.x*gap.y > 0.) {
        vec2 q = g/3.;
        vec3 tar = vec3(.27,.27,.275)*looseGround(q,g,0.,1.,dFdx(q),dFdy(q));
        base.rgb = mix(base.rgb, tar, gap.x*gap.y)*(1.-1.6*gap.x*(1.-gap.x));
      }
    }
  } else {
    base = texture(texture0, uv) * colDiffuse * fragColor;
  }
  float role = round(colSpecular.r * 255.0);
  if (role == 26.0 && uv.x > 0.5 && uv.x < 1.5){
    vec3 wearN = normalize(cross(dFdx(localPos), dFdy(localPos)));
    base.rgb = vehicleWear(base.rgb, localPos, wearN, round(colSpecular.b * 255.0)).rgb;
    float pearl = smoothstep(1.05, 1.20, uv.x);
    vec3 n = normalize(cross(dFdx(wp), dFdy(wp)));
    float sunSheen = pow(max(dot(n, normalize(SUNL)), 0.0), 2.0);
    vec3 tint = mix(vec3(1.03, 0.98, 1.04), vec3(0.92, 1.02, 1.12), sunSheen);
    base.rgb = mix(base.rgb, base.rgb * tint, pearl * 0.20);
  }
  float sunOcc = -1.0;
  if (generatedSurfaces == 2){
    float family = role;
    float variant = round(colSpecular.g * 255.0);
    bool interior = family == 27.0;
    if (interior) {
      family = uv.x;
      if (family > 24.0) { finalColor = base; return; }
    }
    float lum = dot(base.rgb, vec3(0.299, 0.587, 0.114));
    vec3 localN = normalize(cross(dFdx(localPos), dFdy(localPos)));
    vec3 n = surfaceDir;
    if (family == 25.0) {
      vec2 slot = floor(clamp(uv, vec2(0.0), vec2(0.99999)) * vec2(4.0, 2.0));
      float tile = slot.x + 4.0 * slot.y;
      family = tile >= 7.0 ? 16.0 : (tile >= 6.0 ? 17.0 : (tile == 0.0 && lum < 0.24 ? 15.0 : 14.0));
      variant = mod(variant + tile * 3.0, 20.0);
    } else if (family == 26.0) {
      if (uv.x > 1.5) { finalColor = base; return; }
      family = uv.x > 0.5 ? 20.0 : (lum < 0.18 ? 21.0 : (base.r - base.b > 0.14 ? 11.0 : (lum > 0.55 ? 7.0 : 22.0)));
    }
    float repeatM = family >= 14.0 && family <= 19.0 ? 0.48 : (family >= 20.0 && family <= 22.0 ? 0.60 : 2.2);
    vec2 materialUV = surfaceProjection(localPos, localN) / repeatM;
    vec4 detail = interior ? surfaceSample(materialUV, localPos.xz, family, 0.75) :
                             objectSample(materialUV, family, variant);
    vec3 bumped = surfaceNormal(wp, n, detail.a, surfaceAmplitude(family));
    bumped = surfaceNormal(wp, bumped, stand, .010);
    float light = clamp(1.0 + 0.55 * (dot(bumped, SUNL) - dot(n, SUNL)), 0.64, 1.36);
    sunOcc = sunShadow(wp, n);
    light = mix(1., light, clamp(shd.x - sunOcc, 0., 1.));
    base.rgb *= mix(vec3(1.0), detail.rgb * 2.0, family == 16.0 ? 0.28 : 0.70) * light;
  }
  finalColor = base;
}"""
_object_shader = None
_OBJECT_ROLES = {name: i for i, name in enumerate(surfacepack.EXPANDED_FAMILIES + ("character", "vehicle", "interior"))}


def _object_fs():
    """OBJECT_FS plus the headlight spots (cars and people catch the beams of other vehicles: gl3d.spotLight)."""
    from renderer_v2.motion import outputs
    chunk = BUMP_FN[BUMP_FN.index("uniform vec3 lampTint;"):BUMP_FN.index("// Real street-lamp light")]
    fs = OBJECT_FS.replace("void main(){", _DYNAMIC_LIGHT + chunk + _LOD_FS + "void main(){", 1)
    fs = outputs(fs).replace("#version 330", "#version 330\n#define SK242_V2\nin vec3 smoothDirection;", 1)
    fs = fs.replace("vec3 n = normalize(cross(dFdx(wp), dFdy(wp)));", "vec3 n = surfaceDir;")
    fs = fs.replace("  float role =", """  vec3 surfaceDir=normalize(cross(dFdx(wp),dFdy(wp)));
  if(colSpecular.a<.5 && dot(smoothDirection,smoothDirection)>.0001)
      surfaceDir=normalize(smoothDirection);
  float role =""", 1)
    tail = "  finalColor = base;\n}"
    k = fs.rindex(tail)
    fs = fs[:k] + """  if(role!=27.) {
    vec3 normal=surfaceDir;
    float visibility=1.-(sunOcc>=0.0 ? sunOcc : sunShadow(wp,normal));
    base.rgb=actorLight(base.rgb,wp,normal,SUNL,lampTint,visibility);
    if(wetInfo.x>.005) base.rgb=rainFilm(base.rgb,normal,wp,wetView-wp,wetSkyH,wetInfo.x*(role==25.?.55:.85));
  }
  if (spotInfo.x > 0.5 || fireLights[0].w > 0.) { vec3 sl_ = spotLight(wp, surfaceDir); base.rgb = base.rgb * (1.0 + 0.9 * sl_) + sl_ * 0.38; }
  lodClip(wp);
""" + fs[k:]
    return fs


def object_detail(model, role, variant=0, courtyard=False):
    """Give a mesh a stable material family and variant in the expanded pack."""
    global _object_shader
    if model is None:
        return None
    if _object_shader is None:
        sh = rl.load_shader_from_memory(OBJECT_VS, _object_fs())
        if sh.id and sh.id != rl.rl_get_shader_id_default():
            _sun_register(sh)
            surfacepack.register(sh)
            carwear.register(sh)
            sh.locs[rl.SHADER_LOC_COLOR_SPECULAR] = rl.get_shader_location(sh, "colSpecular")
            _object_shader = sh
        else:
            _object_shader = False
    if _object_shader:
        material = model.materials[0]
        material.shader = _object_shader
        if SHADOW_TEX is not None:
            material.maps[3].texture = SHADOW_TEX
        if REFLECTION_TEX is not None:
            material.maps[5].texture = REFLECTION_TEX
        material.maps[rl.MATERIAL_MAP_SPECULAR].color = rl.Color(_OBJECT_ROLES[role], int(variant) % 20, 255 if courtyard else int(variant) % 100,
            0 if model.meshes[0].vboId[2] else 255)
        surfacepack.track(model)
        if role == "vehicle":
            carwear.bind(model)
    return model


CAR_VS = """#version 330
in vec3 vertexPosition; in vec2 vertexTexCoord; in vec4 vertexColor;
uniform mat4 mvp; uniform mat4 matModel;
uniform vec4 colSpecular;
out vec4 fragColor; out vec3 wp; out vec3 localPos; out float mat; out vec3 smoothN; out vec2 lampUV;
vec3 unpackNormal(float v){      // carmesh.pack_normals
  float y = floor((v - 1.0) / 2048.0);
  vec2 p = vec2(v - 1.0 - y * 2048.0, y) / 2047.0 * 2.0 - 1.0;
  vec3 n = vec3(p, 1.0 - abs(p.x) - abs(p.y));
  if (n.z < 0.0) n.xy = (1.0 - abs(n.yx)) * vec2(n.x >= 0.0 ? 1.0 : -1.0, n.y >= 0.0 ? 1.0 : -1.0);
  return normalize(n);
}
flat out vec3 paintStyle;
#ifdef CAR_INSTANCES
uniform int carBatch;
uniform vec4 pendingPaint;
uniform vec4 carRows[128];  // 16 x (three affine rows, paint, four previous clip rows)
out vec4 carPrevious;
#endif
void main(){
    fragColor = vertexColor;
    mat = vertexTexCoord.x;
    localPos = vertexPosition;
    mat4 model = matModel;
    paintStyle = round(colSpecular.rbg * 255.0);
    bool emptyCabin = colSpecular.a < .5;
    vec4 local = vec4(vertexPosition, 1.0);
    vec4 clip = mvp * local;
#ifdef CAR_INSTANCES
    carPrevious = vec4(0.);
    vec4 paint = pendingPaint;
    if (carBatch != 0) {
        int i = 8 * gl_InstanceID;
        model = transpose(mat4(carRows[i],carRows[i+1],carRows[i+2],vec4(0.,0.,0.,1.)));
        paint = carRows[i+3];
        emptyCabin = paint.r < 0.;
        clip = mvp * (model * local);
        carPrevious = local * mat4(carRows[i+4],carRows[i+5],carRows[i+6],carRows[i+7]);
    }
    if (paint.w != 0.) {
        float code = abs(paint.w) - 1.;
        float fin = floor(code / 1000.);
        float variant = mod(code, 1000.);
        paintStyle = vec3(mod(variant, 20.), mod(variant, 100.), fin);
        if (mat > .5 && mat < 1.5) {
            fragColor.rgb = min(vec3(1.), vertexColor.rgb * abs(paint.rgb));
            mat = paint.w < 0. ? 1.25 : 1.;
        }
    }
#endif
    wp = (model * local).xyz;
    lampUV = vertexTexCoord - vec2(3.0, 0.0);
    smoothN = mat < 3.0 && vertexTexCoord.y > 0.5 ? mat3(model) * unpackNormal(vertexTexCoord.y) : vec3(0.0);
    gl_Position = mat < -0.5 && emptyCabin ? vec4(2.0, 0.0, 0.0, 1.0) : clip;
}"""
CAR_VS = motion_vertex(CAR_VS.replace("#version 330", "#version 330\n#define CAR_INSTANCES"))

CAR_FS = """#version 330
flat in vec3 paintStyle;
in vec4 fragColor; in vec3 wp; in vec3 localPos; in float mat; in vec3 smoothN; in vec2 lampUV;
uniform sampler2D texture0;
uniform vec4 colDiffuse; uniform vec4 colSpecular;
uniform vec3 SUNL; uniform vec3 viewPos;
uniform vec4 gloss;              // x = reflection strength, y = light-source strength
uniform vec3 skyZ; uniform vec3 skyH; uniform vec3 grnd; uniform vec3 lightC; uniform vec3 lightD;
uniform vec4 chamColor2;         // xyz = custom 2nd chameleon color (sRGB 0..1), w > 0.5 = active
out vec4 finalColor;
""" + surfacepack.SHADER + VEHICLE_WEAR + "#define SK242_V2\n" + renderer_v2.shader("surface.glsl") + _DYNAMIC_LIGHT + _LOD_FS + """
float cloudNoise(vec3 p){
  vec3 i = floor(p), f = fract(p);
  f = f * f * (3.0 - 2.0 * f);
  vec3 h = vec3(17.0, 59.0, 113.0);
  float n = dot(i, h);
  vec4 a = fract(sin(n + vec4(0.0, 17.0, 59.0, 76.0)) * 43758.5453);
  vec4 b = fract(sin(n + vec4(113.0, 130.0, 172.0, 189.0)) * 43758.5453);
  return mix(mix(mix(a.x, a.y, f.x), mix(a.z, a.w, f.x), f.y),
             mix(mix(b.x, b.y, f.x), mix(b.z, b.w, f.x), f.y), f.z);
}
vec3 flakeHash3(vec3 p){
  p = fract(p * vec3(0.1031, 0.1030, 0.0973));
  p += dot(p, p.yxz + 33.33);
  return fract((p.xxy + p.yxx) * p.zyx);
}
// 30-finish automotive paint lookup (matches src/carpaint.py indices 0..29).
// Returns: p0=(metal, baseRough, coat, coatRough), p1=(flakeAmp, flakeScale, flop, candy),
//          pearl=(tint.rgb, mixStrength), chamId (0=none, 1..4=rare chameleon families).
void paintParams(int fid, out vec4 p0, out vec4 p1, out vec4 pearl, out int chamId){
  pearl = vec4(1.0, 1.0, 1.0, 0.0);
  chamId = 0;
  // Default: 0 Factory Clearcoat Gloss — wet, mirror-smooth dielectric clearcoat
  p0 = vec4(0.03, 0.11, 0.96, 0.038);
  p1 = vec4(0.00, 320.0, 0.05, 0.00);
  if (fid == 1) { p0 = vec4(0.06, 0.08, 1.00, 0.025); p1 = vec4(0.00, 360.0, 0.12, 0.14); }       // Deep Piano Lacquer
  else if (fid == 2) { p0 = vec4(0.00, 0.16, 0.84, 0.062); p1 = vec4(0.00, 300.0, 0.02, 0.00); }  // Vintage Pastel Enamel
  else if (fid == 3) { p0 = vec4(0.04, 0.10, 0.98, 0.032); p1 = vec4(0.00, 340.0, 0.07, 0.08); }  // Rally Track Gloss
  else if (fid == 4) { p0 = vec4(0.08, 0.09, 1.00, 0.028); p1 = vec4(0.00, 360.0, 0.10, 0.00); }  // Tinted Ceramic Coat
  // 5..14: Silky fine-roughness OEM & luxury metallics with ultra-fine micro-flake
  else if (fid == 5) { p0 = vec4(0.72, 0.14, 0.96, 0.045); p1 = vec4(0.20, 480.0, 0.36, 0.00); }  // Fine OEM Metallic
  else if (fid == 6) { p0 = vec4(0.78, 0.16, 0.98, 0.042); p1 = vec4(0.32, 340.0, 0.42, 0.08); }  // Coarse Flake Metallic
  else if (fid == 7) { p0 = vec4(0.90, 0.10, 0.98, 0.036); p1 = vec4(0.22, 520.0, 0.44, 0.00); }  // Liquid Silver Metallic
  else if (fid == 8) { p0 = vec4(0.74, 0.12, 1.00, 0.034); p1 = vec4(0.24, 460.0, 0.50, 0.16); }  // Midnight Deep Metallic
  else if (fid == 9) { p0 = vec4(0.80, 0.13, 0.96, 0.042); p1 = vec4(0.22, 460.0, 0.42, 0.06); }  // Champagne Bronze Metallic
  else if (fid == 10){ p0 = vec4(0.76, 0.13, 0.98, 0.040); p1 = vec4(0.24, 470.0, 0.46, 0.10); }  // Sapphire Cobalt Metallic
  else if (fid == 11){ p0 = vec4(0.74, 0.12, 0.98, 0.036); p1 = vec4(0.25, 450.0, 0.44, 0.22); }  // Crimson Ruby Metallic
  else if (fid == 12){ p0 = vec4(0.72, 0.13, 0.96, 0.042); p1 = vec4(0.22, 470.0, 0.46, 0.12); }  // British Forest Metallic
  else if (fid == 13){ p0 = vec4(0.82, 0.13, 0.95, 0.044); p1 = vec4(0.22, 490.0, 0.44, 0.00); }  // Gunmetal Graphite Metallic
  else if (fid == 14){ p0 = vec4(0.82, 0.11, 1.00, 0.034); p1 = vec4(0.30, 390.0, 0.48, 0.20); }  // Showroom Prism Metallic
  // 15..19: Rich opalescent tri-coat Pearlescents with strong dual-angle mica interference
  else if (fid == 15){ p0 = vec4(0.38, 0.12, 1.00, 0.034); p1 = vec4(0.22, 520.0, 0.22, 0.00); pearl = vec4(1.00, 0.80, 0.96, 0.82); } // Mother-of-Pearl
  else if (fid == 16){ p0 = vec4(0.46, 0.12, 1.00, 0.034); p1 = vec4(0.24, 490.0, 0.28, 0.10); pearl = vec4(1.00, 0.86, 0.34, 0.84); } // Sunset Gold Pearl
  else if (fid == 17){ p0 = vec4(0.44, 0.11, 1.00, 0.032); p1 = vec4(0.24, 510.0, 0.26, 0.06); pearl = vec4(0.42, 0.92, 1.00, 0.82); } // Arctic Crystal Pearl
  else if (fid == 18){ p0 = vec4(0.48, 0.12, 1.00, 0.032); p1 = vec4(0.24, 480.0, 0.30, 0.12); pearl = vec4(1.00, 0.52, 0.88, 0.84); } // Velvet Rose Pearl
  else if (fid == 19){ p0 = vec4(0.48, 0.12, 1.00, 0.034); p1 = vec4(0.24, 480.0, 0.30, 0.10); pearl = vec4(0.28, 1.00, 0.78, 0.82); } // Emerald Lagoon Pearl
  // 20..22: Translucent Candy lacquers over bright metallic base
  else if (fid == 20){ p0 = vec4(0.72, 0.11, 1.00, 0.030); p1 = vec4(0.26, 440.0, 0.44, 0.88); pearl = vec4(1.00, 0.42, 0.24, 0.34); } // Candy Apple Red
  else if (fid == 21){ p0 = vec4(0.74, 0.11, 1.00, 0.030); p1 = vec4(0.26, 440.0, 0.46, 0.88); pearl = vec4(0.45, 0.62, 1.00, 0.36); } // Candy Cobalt Violet
  else if (fid == 22){ p0 = vec4(0.72, 0.12, 1.00, 0.032); p1 = vec4(0.28, 420.0, 0.42, 0.84); pearl = vec4(1.00, 0.92, 0.32, 0.38); } // Candy Citrus Gold
  // 23..25: Dead-flat Matte, Frozen Satin & Brushed Metal
  else if (fid == 23){ p0 = vec4(0.00, 0.95, 0.00, 0.95);  p1 = vec4(0.00, 180.0, 0.04, 0.00); }  // Stealth Dead Matte
  else if (fid == 24){ p0 = vec4(0.56, 0.34, 0.14, 0.34);  p1 = vec4(0.10, 440.0, 0.34, 0.00); }  // Frozen Satin Silk
  else if (fid == 25){ p0 = vec4(0.92, 0.20, 0.24, 0.18);  p1 = vec4(0.12, 460.0, 0.34, 0.00); }  // Brushed Titanium Metal
  // 26..29: Rare Chameleon / Flip-Flop & Liquid Chrome
  else if (fid == 26){ p0 = vec4(0.80, 0.12, 1.00, 0.032); p1 = vec4(0.26, 440.0, 0.42, 0.24); chamId = 1; } // RARE Chameleon Mystic
  else if (fid == 27){ p0 = vec4(0.82, 0.12, 1.00, 0.032); p1 = vec4(0.28, 430.0, 0.44, 0.24); chamId = 2; } // RARE Chameleon Peacock
  else if (fid == 28){ p0 = vec4(0.82, 0.11, 1.00, 0.030); p1 = vec4(0.26, 440.0, 0.44, 0.30); chamId = 3; } // RARE Chameleon Solar Flare
  else if (fid == 29){ p0 = vec4(0.96, 0.07, 1.00, 0.024); p1 = vec4(0.22, 480.0, 0.38, 0.18); chamId = 4; } // RARE Chameleon Aurora Chrome
}
vec3 chameleonShift(int chamId, vec3 pigment, float phase){
  if (chamColor2.w > 0.5) {
    // User-selected 2-color chameleon: smooth luminous flip-flop from Color 1 (pigment) to Color 2 (chamColor2.rgb)
    vec3 c1 = pigment;
    vec3 c2 = pow(max(chamColor2.rgb, vec3(0.0)), vec3(2.2));
    vec3 cMid = mix(c1, c2, 0.5) * 1.14;
    float t = smoothstep(0.04, 0.96, phase);
    return t < 0.5 ? mix(c1, cMid, t * 2.0) : mix(cMid, c2, (t - 0.5) * 2.0);
  }
  vec3 cB, cC;
  if (chamId == 1)      { cB = vec3(0.05, 0.66, 0.62); cC = vec3(0.90, 0.66, 0.10); }
  else if (chamId == 2) { cB = vec3(0.08, 0.28, 0.88); cC = vec3(0.78, 0.10, 0.66); }
  else if (chamId == 3) { cB = vec3(0.86, 0.34, 0.06); cC = vec3(0.96, 0.80, 0.14); }
  else                  { cB = vec3(0.28, 0.24, 0.96); cC = vec3(0.96, 0.24, 0.72); }
  float luma = clamp(dot(pigment, vec3(0.299, 0.587, 0.114)) * 1.45 + 0.24, 0.30, 1.15);
  vec3 ramp = phase < 0.55 ? mix(pigment, cB * luma, phase / 0.55) : mix(cB * luma, cC * luma, (phase - 0.55) / 0.45);
  return mix(pigment, ramp, 0.86);
}
vec3 reflectedSky(vec3 R){
  if (R.y <= 0.0) return mix(skyH * 0.7, grnd, clamp(-R.y * 4.0, 0.0, 1.0));
  vec3 env = mix(skyH, skyZ, sqrt(R.y));
  // Direction-space texture stays fixed in the world as the car or camera turns.
  // 3D noise avoids a panorama seam and stretching at the zenith.
  vec3 p = R * vec3(6.0, 12.0, 6.0) + vec3(3.2, 0.7, 8.1);
  float clouds = cloudNoise(p) * 0.75 + cloudNoise(p * 2.03) * 0.25;
  float coverage = smoothstep(0.44, 0.60, clouds) * smoothstep(0.0, 0.16, R.y);
  // The same live palette makes clouds white by day, warm at dusk, dim blue at night.
  vec3 cloudColor = skyH * 0.95 + lightC * (0.35 * gloss.y);
  return mix(env, cloudColor, coverage);
}
void main(){
  vec4 base = colDiffuse * fragColor;
  vec3 localN = normalize(cross(dFdx(localPos), dFdy(localPos)));
  float wearRough = 0.0;
  if (mat > 0.5 && mat < 1.5){
    vec4 w = vehicleWear(base.rgb, localPos, localN, paintStyle.y);
    base.rgb = w.rgb;
    wearRough = w.a;
  }
  vec3 N = normalize(cross(dFdx(wp), dFdy(wp)));
  lodClip(wp);
  bool smoothed = dot(smoothN, smoothN) > 0.25;
  if (smoothed) N = dot(smoothN, N) < 0.0 ? -normalize(smoothN) : normalize(smoothN);    // same side as the facet
  if (generatedSurfaces == 2 && mat < 1.5){
    float lum = dot(base.rgb, vec3(0.299, 0.587, 0.114));
    float family = mat > 0.5 ? 20.0 : (lum < 0.13 ? 21.0 : 22.0);
    // Clean car body clearcoat must remain glass-smooth; only apply macro surface-pack bump
    // to tyres/trim (mat <= 0.5) or to heavily weathered/rusted paint patches (wearRough).
    float bumpK = mat > 0.5 ? smoothstep(0.22, 0.88, wearRough) * 0.55 : 1.0;
    if (bumpK > 0.005) {
      vec4 detail = objectSample(surfaceProjection(localPos, localN) / 0.65, family, paintStyle.x);
      vec3 bumped = surfaceNormal(wp, N, detail.a, surfaceAmplitude(family) * bumpK);
      base.rgb *= mix(vec3(1.0), detail.rgb * 2.0, 0.45 * bumpK)
                * clamp(1.0 + 0.48 * bumpK * (dot(bumped, lightD) - dot(N, lightD)), 0.73, 1.27);
      N = bumped;
    }
  }
  if (mat > 2.5) base.rgb *= texture(texture0, lampUV).rgb;
  float visibility = 1.0-sunShadow(wp,N);
  base.rgb=actorLight(base.rgb,wp,N,SUNL,lampTint,visibility);
  if(wetInfo.x>.005) base.rgb=rainFilm(base.rgb,N,wp,wetView-wp,wetSkyH,wetInfo.x*.65);
  float k = gloss.x * step(0.5, mat);
  if (k <= 0.0) { finalColor = base; return; }
  vec3 V = normalize(viewPos - wp);
  if (!smoothed && dot(N, V) < 0.0) N = -N;
  float nv = clamp(dot(N, V), 0.0, 1.0);
  vec3 R = reflect(-V, N);
  // The paint finish softens the horizon and clouds across curved panels.
  vec3 env;
  int fid = clamp(int(paintStyle.z + 0.5), 0, 29);
  if (mat > 0.5 && mat < 1.5) {
    vec3 ground = mix(skyH * 0.72, grnd, smoothstep(0.0, 0.55, -R.y));
    vec3 sky = mix(skyH, skyZ, smoothstep(-0.15, 1.15, R.y));
    env = mix(ground, sky, smoothstep(-0.22, 0.26, R.y));
    float skyCrisp = fid <= 4 ? 0.64 : (fid == 29 ? 0.78 : (fid == 23 ? 0.05 : 0.42));
    env = mix(env, reflectedSky(R), skyCrisp);
  } else {
    env = reflectedSky(R);
  }
  float envBlur = mat > 1.5 ? 0.07 : (fid == 23 ? 0.94 : (fid == 24 ? 0.48 : (fid == 29 ? 0.06 : (fid <= 4 ? 0.08 : 0.12) + 0.4 * wearRough)));
  env = reflectedScene(env, wp + N * 0.04, R, envBlur);
  float fr = pow(1.0 - nv, 5.0);
  float lit = clamp(dot(N, lightD) * 4.0, 0.0, 1.0) * gloss.y;
  vec3 spec = lightC * (pow(max(dot(R, lightD), 0.0), 220.0) * 3.0) * lit * visibility;
  vec3 c;
  if (mat > 2.5) {                                                // clear lens above the photographed reflector
    c = mix(base.rgb, env, clamp(k * (0.04 + 0.56 * fr), 0.0, 0.85)) + spec * k;
  } else if (mat > 1.5) {                                         // glass: a mirror at grazing angles, see-through-dark head on
    // Keep tinted glass dark face-on while retaining sky reflections at grazing angles.
    float facing = base.a < 0.99 ? 0.065 : 0.38;
    float r = clamp(1.30 * k * mix(facing, 1.0, fr), 0.0, 0.95);
    c = mix(base.rgb, env, r) + spec * k;
  } else {                                                        // 30-material automotive paint system
    vec4 p0, p1, pearl;
    int chamId;
    paintParams(fid, p0, p1, pearl, chamId);
    float metal = p0.x * (1.0 - wearRough * 0.55);
    float bRough = mix(p0.y, 0.78, wearRough);
    float coat = clamp(k * p0.z * (1.0 - wearRough * 0.78), 0.0, 1.0);
    float cRough = mix(p0.w, 0.58, wearRough);
    float flakeAmp = p1.x * (1.0 - wearRough * 0.85) * k;
    float flakeScale = p1.y;
    float flop = p1.z;
    float candy = p1.w;

    vec3 pigment = pow(max(base.rgb, vec3(0.0)), vec3(2.2));
    vec3 H = normalize(V + lightD + vec3(1e-5));
    float nh = max(dot(N, H), 0.0);

    // 1. Rare Chameleon 2-color / 3-color viewing-angle flip-flop (balanced so BOTH Color 1 and Color 2 show clearly)
    if (chamId > 0) {
      float phase = clamp(pow(1.0 - nv, 1.45) * 1.15, 0.0, 1.0);
      pigment = chameleonShift(chamId, pigment, phase);
    }

    // 2. Translucent Candy clearcoat richness over bright metallic base
    if (candy > 0.01) {
      vec3 deepCandy = pow(max(pigment, vec3(1e-4)), vec3(1.36)) * 1.48;
      pigment = mix(pigment, deepCandy, candy * (0.45 + 0.55 * (1.0 - nv)));
    }

    // 3. Pearlescent tri-coat mica interference shift (luminous Fresnel rim + wrap-around highlight halo)
    vec3 pearlGlow = vec3(0.0);
    if (pearl.a > 0.01) {
      float pRim = pow(1.0 - nv, 1.65);
      float pHalo = pow(nh, 4.5) * (0.35 + 0.65 * (1.0 - nv)) * gloss.y * visibility;
      vec3 pLin = pow(pearl.rgb, vec3(2.2));
      float pMix = clamp((pRim * 0.82 + pHalo * 0.90) * pearl.a, 0.0, 0.88);
      pigment = mix(pigment, mix(pigment * 0.45 + pLin * 0.65, pLin, 0.52), pMix);
      pearlGlow = pLin * (pHalo * 0.36 + pRim * 0.16 * (0.35 + 0.65 * gloss.y)) * pearl.a * k;
    }

    // 4. Brushed machined metal micro-anisotropy (finish 25)
    if (fid == 25) {
      float brush = sin(localPos.y * 190.0 + localPos.z * 95.0 + localPos.x * 18.0) * 0.5 + 0.5;
      bRough = clamp(bRough + (brush - 0.5) * 0.09, 0.12, 0.44);
      pigment *= 0.94 + 0.12 * brush;
    }

    // 5. Metallic view-angle flop (radiant face-on metallic glow, rich deep contour at grazing angles)
    float flopK = mix(1.0 + 0.26 * flop, 1.0 - 0.46 * flop, pow(1.0 - nv, 1.45));
    vec3 baseCol = pigment * flopK;

    // 6. Real 3D metallic micro-flake sparkle (ultra-fine automotive flake, distance-attenuated)
    vec3 flakeSpark = vec3(0.0);
    if (flakeAmp > 0.01) {
      float camDist = length(viewPos - wp);
      float flakeFade = 1.0 - smoothstep(10.0, 34.0, camDist);
      if (flakeFade > 0.01) {
        vec3 cell = floor(localPos * flakeScale);
        vec3 fh = flakeHash3(cell) - 0.5;
        vec3 Nf = normalize(N + fh * 0.16);
        float glintF = pow(max(dot(Nf, H), 0.0), 68.0) * (0.55 + 0.90 * max(fh.x + 0.5, 0.0));
        float envF = pow(max(dot(Nf, R), 0.0), 14.0) * 0.12;
        vec3 flakeTint = mix(vec3(0.96, 0.98, 1.0), normalize(baseCol + vec3(0.08)) * 1.15, 0.50);
        flakeSpark = flakeTint * (glintF * lightC * gloss.y * visibility * 1.45 + env * env * envF) * flakeAmp * flakeFade;
      }
    }

    // 7. Dual-lobe physically-based shading: metallic basecoat + dielectric clearcoat
    vec3 envLin = env * env;
    vec3 envSoft = mix(envLin, vec3(dot(envLin, vec3(0.299, 0.587, 0.114))) * 0.85 + envLin * 0.15, bRough * 0.7);
    vec3 total;
    if (fid == 23) {
      // Stealth Dead Matte: truly zero mirror reflection, chalky Oren-Nayar-like soft diffuse + subtle velvet rim
      float ndl = max(dot(N, lightD), 0.0);
      vec3 matteDiff = baseCol * (0.86 + 0.28 * ndl * lightC * gloss.y * visibility);
      vec3 matteVelvet = baseCol * pow(1.0 - nv, 3.2) * 0.07;
      total = matteDiff + matteVelvet;
    } else {
      // Base metallic environment reflection is tinted by the metal pigment!
      vec3 metalRefl = envSoft * mix(vec3(0.025), baseCol * 1.38 + vec3(0.05), metal) * (0.30 + 0.70 * (1.0 - bRough)) * (0.32 + 0.68 * fr);
      vec3 baseDirect = directBRDF(baseCol, N, V, lightD, bRough, metal) * lightC * gloss.y * visibility;
      // Dielectric clearcoat sits on top: sharp uncolored Fresnel mirror + crisp white highlight
      float fCoat = coat * ((fid <= 4 ? 0.075 : 0.05) + (fid <= 4 ? 0.925 : 0.95) * fr);
      vec3 coatDirect = directBRDF(vec3(0.0), N, V, lightD, cRough, 0.0) * lightC * gloss.y * visibility;
      vec3 coatRefl = envLin * fCoat * (fid == 29 ? 1.35 : 1.0) + coatDirect * coat / (1.0 + coatDirect * 0.55);
      vec3 diffBase = baseCol * (1.0 - metal * 0.58) * (1.0 - fCoat * 0.88) * (1.0 - 0.04 * coat);
      total = diffBase + metalRefl * (1.0 - fCoat * 0.65) + baseDirect * (0.45 + 0.75 * metal) + flakeSpark + pearlGlow + coatRefl;
    }
    c = pow(max(total, vec3(0.0)), vec3(1.0 / 2.2));
  }
  finalColor = vec4(c, base.a);
}"""
_gloss = {"on": False, "sh": None, "loc": None}


def _car_fs():
    """CAR_FS plus the headlight spots, so the paint and glass of a car catch the beams of other vehicles."""
    chunk = BUMP_FN[BUMP_FN.index("uniform vec3 lampTint;"):BUMP_FN.index("// Real street-lamp light")]
    fs = CAR_FS.replace("void main(){\n  vec4 base", chunk + "void main(){\n  vec4 base", 1)
    lit = "base.rgb * (1.0 + 0.9 * sl_) + sl_ * 0.38"
    for old, new in (("  if (k <= 0.0) { finalColor = base; return; }",
                      "  vec3 sl_ = spotInfo.x > 0.5 || fireLights[0].w > 0. ? spotLight(wp, N) : vec3(0.0);\n"
                      "  if (k <= 0.0) { finalColor = vec4(" + lit + ", base.a); return; }"),
                     ("  finalColor = vec4(c, base.a);", "  finalColor = vec4(c + base.rgb * sl_ * 0.9 + sl_ * 0.38, base.a);")):
        assert old in fs
        fs = fs.replace(old, new)
    from renderer_v2.motion import outputs
    return outputs(fs, cars=True)


def _gloss_shader():
    if _gloss["sh"] is None:
        sh = rl.load_shader_from_memory(CAR_VS, _car_fs())
        _gloss["sh"] = sh
        _gloss["batch"] = rl.get_shader_location(sh, "carBatch")
        _gloss["rows"] = rl.get_shader_location(sh, "carRows[0]")
        _gloss["pending"] = rl.get_shader_location(sh, "pendingPaint")
        _gloss["cham2"] = rl.get_shader_location(sh, "chamColor2")
        _gloss["loc"] = {n: rl.get_shader_location(sh, n) for n in ("viewPos", "gloss", "skyZ", "skyH", "grnd", "lightC", "lightD")}
        _sun_register(sh)
        surfacepack.register(sh)
        carwear.register(sh)
        sh.locs[rl.SHADER_LOC_COLOR_SPECULAR] = rl.get_shader_location(sh, "colSpecular")
    return _gloss["sh"]


_cham2_buf = ffi.new("float[4]")


def set_cham_color2(rgb2):
    """Set custom secondary chameleon RGB (0..255 tuple) on the car gloss shader, or None to disable."""
    sh = _gloss.get("sh")
    loc = _gloss.get("cham2", -1)
    if sh is None or loc < 0:
        return
    if rgb2 is None:
        _cham2_buf[0] = _cham2_buf[1] = _cham2_buf[2] = _cham2_buf[3] = 0.0
    else:
        _cham2_buf[0] = float(rgb2[0]) / 255.0
        _cham2_buf[1] = float(rgb2[1]) / 255.0
        _cham2_buf[2] = float(rgb2[2]) / 255.0
        _cham2_buf[3] = 1.0
    rl.set_shader_value(sh, loc, _cham2_buf, rl.SHADER_UNIFORM_VEC4)


_no_paint = ffi.new("float[4]")


def pending_paint(model, kind, color):
    """Tint just the tagged paint of a resident placeholder, leaving the cabin and lamps alone."""
    from renderer_v2.traffic_batch import paint
    shader = _gloss.get("sh")
    if shader is None or model.materials[0].shader.id != shader.id:
        return None
    style = paint(kind, color, pending=True)
    if style:
        rl.set_shader_value(shader, _gloss["pending"], ffi.new("float[4]", style), rl.SHADER_UNIFORM_VEC4)
        return shader


def clear_pending_paint(shader):
    rl.set_shader_value(shader, _gloss["pending"], _no_paint, rl.SHADER_UNIFORM_VEC4)


_lens_textures = {}


def close_lens_textures():
    for tex in _lens_textures.values():
        rl.unload_texture(tex)
    _lens_textures.clear()


def upload_car(kind, color, arrays):
    model = make_model(*arrays[:3])
    queue_geometry(model, arrays[:3])
    if model is not None:
        from renderer_v2.motion import TOPOLOGY
        TOPOLOGY[model.meshes[0].vaoId] = ("car", kind, color, len(arrays[0]), 0)
    entry = carmesh.index().get(V.IDS[kind], {})
    finish = carpaint.finish_of(kind, color)
    if model is None or not entry.get("lamp_texture"):
        return gloss_apply(model, car_material_variant(kind, color), textured=bool(entry.get("sketch")), finish=finish)
    key = entry["key"]
    if key not in _lens_textures:
        data = carmesh.lamp_png(key)
        image = rl.load_image_from_memory(".png", data, len(data))
        tex = rl.load_texture_from_image(image)
        rl.unload_image(image)
        rl.gen_texture_mipmaps(tex)
        rl.set_texture_filter(tex, rl.TEXTURE_FILTER_TRILINEAR)
        _lens_textures[key] = tex
    set_texture(model, _lens_textures[key])
    return gloss_apply(model, car_material_variant(kind, color), textured=True, finish=finish)


def gloss_apply(model, variant=0, textured=False, finish=0):
    """Give a car its paint and glass shader when gloss is enabled."""
    if model is None or not (_gloss["on"] or textured):
        return object_detail(model, "vehicle", variant)
    material = model.materials[0]
    material.shader = _gloss_shader()
    if SHADOW_TEX is not None:
        material.maps[3].texture = SHADOW_TEX
    if REFLECTION_TEX is not None:
        material.maps[5].texture = REFLECTION_TEX
    material.maps[rl.MATERIAL_MAP_SPECULAR].color = rl.Color(int(variant) % 20, int(finish) % 30, int(variant) % 100, 255)
    surfacepack.track(model)
    carwear.bind(model)
    return model


def _mix(a, b, t):
    return [x + (y - x) * t for x, y in zip(a, b)]


def gloss_frame(cam_pos, hour, dark, sun, on, strength, day=0):
    """Once a frame: camera position, sky colours and the light (sun by day, moon by night) for the car shader."""
    _gloss["on"] = bool(on)
    if _gloss["sh"] is None and not on:
        return
    sh, loc = _gloss_shader(), _gloss["loc"]
    sun = np.asarray(SUN if sun is None else sun, np.float64)
    elev = max(0.0, float(sun[1]))
    low = 1.0 - min(1.0, elev / 0.35)                                  # 1 near sunrise / sunset
    import sunshadow
    sunc = sunshadow.sun_color(hour)
    zen = _mix((0.36, 0.55, 0.82), (0.28, 0.30, 0.50), low)
    hor = _mix((0.76, 0.84, 0.92), (sunc[0], sunc[1] * 0.92, sunc[2] * 0.85), low)
    zen = _mix(zen, (0.03, 0.05, 0.10), dark)
    hor = _mix(hor, (0.10, 0.12, 0.18), dark)
    zen, hor, _ = sunshadow.sky_palette(sunshadow.sun_at(hour)[1])
    if "col" in _sun_state:
        ld, lc = _sun_state["L"], _sun_state["col"]
        li = _sun_state["shd"][0] / .92
    else:
        moon, gain = sunshadow.moon_key(hour, day)
        ld = sun if dark < 0.5 else moon
        lc = _mix(sunc, (0.55, 0.62, 0.8), dark)
        li = (1.0 - dark) if dark < 0.5 else 0.35 * dark * gain
    vals = {"viewPos": (cam_pos.x, cam_pos.y, cam_pos.z), "skyZ": zen, "skyH": hor, "grnd": _mix((0.33, 0.32, 0.3), (0.05, 0.05, 0.06), dark),
            "lightC": lc, "lightD": ld}
    for n, v in vals.items():
        if loc[n] >= 0:
            rl.set_shader_value(sh, loc[n], ffi.new("float[3]", [float(x) for x in v]), rl.SHADER_UNIFORM_VEC3)
    if loc["gloss"] >= 0:
        rl.set_shader_value(sh, loc["gloss"], ffi.new("float[4]", [float(strength) if on else 0.0, float(li), float(max(0.0, min(1.0, dark))), 0.0]), rl.SHADER_UNIFORM_VEC4)


# ------------------------------------------------------------------ pedestrians
SKIN = [(236, 190, 160), (200, 150, 110), (150, 105, 80), (240, 205, 180)]
HAIR = [(50, 36, 28), (190, 150, 80), (20, 20, 22), (120, 70, 40)]
_STREET_SCALES = {"Dete": .64, "Devojka": .95, "Pop": 1.04, "Penzioner": .95, "Advokat": 1.03,
                  "Teretana Brat": 1.10, "Golabar": .93, "Dedo na Kolo": .95, "Trotinet Dete": .64}


class _StreetParts:
    """Shared human mesh primitives plus rigid props for the ambient role recipes."""

    def __init__(self, tier):
        self.tier = tier
        self.parts, self.uvs = [], []

    def add(self, cx, y, cz, sx, sy, sz, col, form=None, material=0):
        color = np.asarray(col, np.float32)
        if form is None:
            # Signs, shields, vehicle panels and other rigid props keep their flat faces.
            for vertices, normal in box_faces(cx, y, cz, sx, sy, sz).values():
                self.parts.append((vertices, np.tile(color * _shade(np.asarray(normal)), (len(vertices), 1))))
                self.uvs.append(np.tile((.125, .25), (len(vertices), 1)))
            return
        detail = self.tier if form != 'feature' else max(1, self.tier - 1)
        tile = material if self.tier == 3 else int(self.tier == 2 and material != 0)
        vertices, normals, uv = characterart.street_part(form, detail, tile)
        size = np.array((sx, sy, sz), np.float32)
        points = vertices * size + np.array((cx, y + sy/2, cz), np.float32)
        lighting = .64 + .43 * np.maximum(0., characterart.unit(normals / size) @ SUN)
        self.parts.append((points, color * lighting[:, None]))
        self.uvs.append(uv)

    def wheel(self, cx, cy, cz, radius, width, col=(26, 26, 28), hub=(170, 170, 176)):
        pos, rgb = _cyl(cx, cy, cz, radius, width, np.asarray(col), np.asarray(hub), sides=(8, 12, 16)[self.tier - 1])
        self.parts.append((pos, rgb))
        self.uvs.append(np.tile((.125, .25), (len(pos), 1)))

    def head(self, x, y, skin, hair, width=.27, height=.29, nose=.065):
        self.add(x, y, 0, .27, height, width, skin, 'round', 7)
        self.add(x + .122, y + height*.34, 0, nose, .064, .067, skin, 'feature', 7)
        self.add(x + .131, y + height*.24, 0, .018, .022, .092, (121, 69, 56), 'feature')
        for side in (-1, 1):
            z = side * width
            self.add(x - .016, y + height*.40, z*.48, .068, .071, .043, skin, 'feature', 7)
            self.add(x + .129, y + height*.58, z*.23, .024, .033, .058, (238, 225, 208), 'feature')
            self.add(x + .142, y + height*.59, z*.23, .014, .027, .028, (48, 34, 32), 'feature')
            if self.tier >= 2:
                self.add(x + .124, y + height*.72, z*.23, .027, .016, .065, hair, 'feature', 6)

    def arrays(self, pos):
        rgba = np.full((len(pos), 4), 255, np.uint8)
        rgba[:, :3] = np.clip(np.concatenate([part[1] for part in self.parts]), 0, 255)
        return pos, np.concatenate(self.uvs, dtype=np.float32), rgba


def _swing(parts, i0, px, py, ang):
    """Rotate parts[i0:] around a joint in the walking plane (x forward, y up)."""
    if abs(ang) < 1e-4:
        return
    c, s_ = math.cos(ang), math.sin(ang)
    for k in range(i0, len(parts)):
        v, col = parts[k]
        v = np.asarray(v, np.float32)
        x, y = v[:, 0] - px, v[:, 1] - py
        v2 = v.copy()
        v2[:, 0] = px + x * c - y * s_
        v2[:, 1] = py + x * s_ + y * c
        parts[k] = (v2, col)


def _phase(frame):
    """Walk / run cycle. 20..27 = walk, 30..37 = run: eight phases of one stride cycle, limbs swing as a cosine;
    12 = standing (arms hanging, legs together); 0/1/6/7 and 8..11 = the old four-pose cycle (kept for callers).
    -> (base frame, leg swing angle, forward lean as a shear, cycle phase in radians or None, running)."""
    if frame == 12:
        return 0, 0.0, 0.0, None, False
    if (characterart.WALK_BASE <= frame < characterart.WALK_BASE + characterart.GAIT_STEPS
            or characterart.RUN_BASE <= frame < characterart.RUN_BASE + characterart.GAIT_STEPS
            or characterart.STROLL_BASE <= frame < characterart.STROLL_BASE + characterart.GAIT_STEPS
            or characterart.UMB_WALK_BASE <= frame < characterart.UMB_WALK_BASE + characterart.GAIT_STEPS
            or characterart.UMB_RUN_BASE <= frame < characterart.UMB_RUN_BASE + characterart.GAIT_STEPS
            or characterart.UMB_STROLL_BASE <= frame < characterart.UMB_STROLL_BASE + characterart.GAIT_STEPS):
        run = (characterart.RUN_BASE <= frame < characterart.RUN_BASE + characterart.GAIT_STEPS
               or characterart.UMB_RUN_BASE <= frame < characterart.UMB_RUN_BASE + characterart.GAIT_STEPS)
        stroll = (characterart.STROLL_BASE <= frame < characterart.STROLL_BASE + characterart.GAIT_STEPS
                  or characterart.UMB_STROLL_BASE <= frame < characterart.UMB_STROLL_BASE + characterart.GAIT_STEPS)
        base = (characterart.UMB_STROLL_BASE if frame >= characterart.UMB_STROLL_BASE else
                characterart.STROLL_BASE if frame >= characterart.STROLL_BASE else
                characterart.UMB_RUN_BASE if frame >= characterart.UMB_RUN_BASE else
                characterart.UMB_WALK_BASE if frame >= characterart.UMB_WALK_BASE else
                characterart.RUN_BASE if frame >= characterart.RUN_BASE else characterart.WALK_BASE)
        amp = WALK_AMP * (1.45 if run else 0.72 if stroll else 1.0)
        ph = 2 * math.pi * (frame - base) / characterart.GAIT_STEPS
        w = (ph + math.pi) % (2 * math.pi) - math.pi
        tri = 1.0 - 2.0 * abs(w) / math.pi
        return 0, amp * (0.2 * math.cos(ph) + 0.8 * tri), (0.28 if run else 0.06 if stroll else 0.11), ph, run
    if 20 <= frame < 38:
        run = frame >= 30
        amp = WALK_AMP * (1.75 if run else 1.0)
        ph = 2 * math.pi * (frame % 10) / 8
        w = (ph + math.pi) % (2 * math.pi) - math.pi
        tri = 1.0 - 2.0 * abs(w) / math.pi          # near-constant leg angular speed: the standing foot is dragged back evenly, so it stays planted
        return 0, amp * (0.2 * math.cos(ph) + 0.8 * tri), (0.42 if run else 0.12), ph, run
    run = frame >= 8
    if run:
        frame = {8: 0, 9: 1, 10: 6, 11: 7}[frame]
    amp = 0.8 if run else 0.55
    th = amp if frame == 0 else (-amp if frame == 1 else 0.0)
    lean = 0.0
    if frame in (0, 1, 6, 7):
        lean = 0.4 if run else 0.1
    if frame in (6, 7):
        frame = 0
    return frame, th, lean, (0.0 if frame in (0, 1) else None), run


# Thigh swing (radians either way) of the walk cycle; the run cycle swings 1.5x as far. A step is then
# 2 * hip * sin(swing) ~ 0.95 m walking, 1.35 m running (plus the flight), which render._gait matches so feet do not slide.
WALK_AMP = 0.7


def _knee(sg, th, ph, run):
    """Knee bend of a leg swinging by sg * th: the leg travelling forward (in swing) folds, peaking as it passes the
    other one, so the foot clears the ground; the standing leg stays nearly straight."""
    if ph is None:
        return 0.0
    return 0.08 + (1.7 if run else 0.8) * max(0.0, -sg * math.sin(ph))


def _leg(parts, add, z, a, flex, hip, col, shin_col, shoe, feet, bare_thigh=False, bare_shin=False, w=0.17, toe=0.28):
    """Thigh from the hip, shin from the knee, foot from the ankle (toes forward). The thigh swings by a, the shin
    bends back by flex at the knee; the boxes overlap at the joints so no gap opens when they bend.
    The foot boxes' indices go to feet (the caller plants the lowest one on the ground)."""
    k = hip / 2
    i0 = len(parts)
    add(0.0, k - 0.048, z, w + 0.034, hip - k + 0.08, w + .02, col, 'limb', 7 if bare_thigh else 4)
    i1 = len(parts)
    add(0.0, 0.052, z, w, k + 0.023, w - 0.01, shin_col, 'limb', 7 if bare_shin else 4)
    f0 = len(parts)
    add(0.06, 0.0, z, toe, 0.12, w, shoe, 'round', 1)
    feet.extend(range(f0, len(parts)))
    _swing(parts, i0, 0.0, hip, a)
    _swing(parts, i1, k * math.sin(a), hip - k * math.cos(a), -flex)


def _arm(parts, add, x, sh, z, a, bend, col, hand, held=()):
    """Upper arm from the shoulder (x, sh), forearm from the elbow, hand; held = boxes (cx, y, cz, sx, sy, sz, col)
    gripped in the hand, which move with the forearm. The arm swings by a, the forearm bends forward by bend."""
    u, f, w = .34, .30, .13
    i0 = len(parts)
    add(x, sh - u - 0.048, z, w * 1.18, u + 0.10, w * 1.04, col, 'limb', 1)
    i1 = len(parts)
    add(x, sh - u - f - 0.018, z, w, f + .065, w - 0.01, col, 'limb', 1)
    add(x, sh - u - f - 0.085, z, w - 0.02, 0.12, w - 0.025, hand, 'round', 7)
    for b in held:
        add(*b)
    _swing(parts, i0, x, sh, a)
    _swing(parts, i1, x + u * math.sin(a), sh - u * math.cos(a), bend)


def _elbow(a, run):
    """Forearm bend: a little when walking (more as the arm comes forward), held near a right angle when running."""
    return (1.3 if run else 0.25) + 0.35 * max(0.0, a)


def _reach(sx, sy, gx, gy, u, f):
    """Two-bone reach: (shoulder swing, elbow bend) that puts the hand of an arm (upper u, forearm + hand f) on (gx, gy),
    the elbow dropping below the line; straight out if the grip is beyond reach."""
    dx, dy = gx - sx, gy - sy
    d = min(math.hypot(dx, dy), u + f - 1e-3)
    t = math.atan2(dx, -dy)
    al = math.acos(max(-1.0, min(1.0, (u * u + d * d - f * f) / (2 * u * d))))
    ga = math.acos(max(-1.0, min(1.0, (u * u + f * f - d * d) / (2 * u * f))))
    return t - al, math.pi - ga


def _ground(parts, feet):
    """How far the lowest foot is off the ground: the body drops by this so the standing foot stays planted."""
    return min(float(parts[k][0][:, 1].min()) for k in feet) if feet else 0.0


def _lean(pos, lean):
    """Upper body (above the hips) leans forward: shear x with height."""
    if lean:
        pos[:, 0] += np.maximum(pos[:, 1] - 0.8, 0.0) * lean


def _strike(add, kind, sk, legc, shoe, arm=None):
    """The fight poses. The caller leaves out the limbs that move (both arms for 4, the right leg for 5), so these
    replace them instead of growing on top of them. 4 = punch: right arm thrown straight out, left in guard;
    5 = high front kick with the right leg."""
    arm = sk if arm is None else arm
    if kind == 4:
        add(0.2, 1.24, 0.3, 0.40, 0.15, 0.15, arm, 'round', 1)
        add(0.52, 1.24, 0.3, 0.37, 0.135, 0.135, arm, 'round', 1)
        add(0.69, 1.23, 0.3, 0.16, 0.15, 0.15, sk, 'round', 7)
        add(0.06, 1.0, -0.34, 0.15, 0.39, 0.14, arm, 'limb', 1)
        add(0.2, 1.0, -0.3, 0.34, 0.135, 0.135, arm, 'round', 1)
        add(0.37, 1.0, -0.3, 0.13, 0.13, 0.125, sk, 'round', 7)
    else:
        add(0.26, 0.74, 0.11, 0.57, 0.19, 0.18, legc, 'round', 4)
        add(0.67, 0.8, 0.11, 0.41, 0.16, 0.16, legc, 'round', 4)
        add(0.87, 0.8, 0.11, 0.27, 0.13, 0.18, shoe, 'round', 1)


def _ped_special(arch, tone, frame, skin, tier, vehicle_only=False):
    """Street roles with equipment or ride-specific poses, using shared human parts."""
    A = lambda c: np.array(c, np.float32)
    strike = frame if frame in (4, 5) else 0
    jump = frame == 16
    if strike:
        frame = 0
    name = V.PED_IDS[arch]
    sk = A(SKIN[skin % 4])
    hair = A(HAIR[(skin + tone) % 4])
    mesh = _StreetParts(tier)
    parts, add, wheel = mesh.parts, mesh.add, mesh.wheel

    # (scale, torso colours, legs, shoes, skirt?, hat kind)
    D = dict(torso=(120, 120, 130), legs=(52, 66, 104), shoe=(30, 28, 28), skirt=None, rider=None,
             belly=0.0, wide=0.0, shorts=False, arms_up=False, head_fwd=0.0, stride=1.0, grip=None)
    hat = None
    held = []                         # (sx, sy, sz, col, y, z) hand-held boxes swinging with the right arm
    held_l = []                       # ... and with the left
    extra = []                        # static boxes (x, y, z, sx, sy, sz, col) in body space
    P3 = lambda a, b, c: [a, b, c][tone % 3]
    if name == "Patar":                                                    # road crew (crews.py): lime hi-vis vest with bands, white hard hat, orange trousers, cone in hand
        D.update(torso=P3((196, 232, 36), (206, 236, 40), (188, 226, 30)), legs=(232, 112, 24), shoe=(34, 30, 26)); hat = ("helmet", (240, 240, 236))
        extra += [(0.0, 0.8, 0, 0.3, 0.06, 0.54, (232, 232, 228)), (0.0, 1.0, 0, 0.3, 0.05, 0.54, (232, 232, 228)),
                  (-0.16, 0.9, 0, 0.02, 0.4, 0.12, (232, 232, 228))]
        held = [(0.1, 0.12, 0.1, (240, 110, 30), 0.55, 0.0)]
    elif name == "Paramedik":                                              # red rescue uniform, white patches, red crosses and an AED case
        D.update(torso=P3((190, 38, 48), (210, 45, 50), (178, 32, 40)), legs=(40, 52, 80), shoe=(26, 26, 28))
        extra += [(0.0, 0.8, 0, 0.3, 0.06, 0.54, (240, 240, 236)), (0.0, 1.0, 0, 0.3, 0.05, 0.54, (240, 240, 236)),
                  (0.16, 1.1, 0.12, 0.14, 0.16, 0.02, (240, 240, 236)),
                  (0.16, 1.1, 0.14, 0.04, 0.12, 0.02, (190, 30, 40)),
                  (0.16, 1.1, 0.14, 0.12, 0.04, 0.02, (190, 30, 40)),
                  (-0.18, 0.78, -0.22, 0.18, 0.24, 0.12, (230, 230, 226)),
                  (-0.18, 0.78, -0.29, 0.04, 0.13, 0.02, (190, 30, 40)),
                  (-0.18, 0.78, -0.29, 0.13, 0.04, 0.02, (190, 30, 40))]
        held = [(0.05, 0.1, 0.05, (230, 230, 226), 0.65, 0.0)]
    elif name == "Vojnik":                                                   # barracks guard: camo uniform, helmet, vest, rifle slung on the back
        D.update(torso=P3((84, 96, 58), (78, 90, 54), (90, 100, 62)), legs=(76, 86, 54), shoe=(22, 22, 22)); hat = ("helmet", (62, 72, 44))
        extra += [(0.0, 0.95, 0, 0.32, 0.4, 0.54, (58, 66, 40)), (0.17, 0.8, -0.12, 0.06, 0.16, 0.12, (44, 52, 32)),
                  (0.17, 0.8, 0.12, 0.06, 0.16, 0.12, (44, 52, 32)), (-0.2, 0.55, 0.12, 0.07, 0.85, 0.07, (24, 24, 26)),
                  (-0.2, 0.75, 0.12, 0.09, 0.14, 0.08, (60, 44, 30)), (0.0, 0.8, 0, 0.29, 0.06, 0.52, (40, 40, 30))]
    elif name == "Pandur":
        D.update(torso=(70, 92, 134), legs=(44, 54, 86)); hat = ("cap", (40, 54, 94))
        extra += [(0, 0.84, 0, 0.3, 0.06, 0.54, (34, 45, 60))]
        held = [(0.06, 0.5, 0.06, (240, 240, 240), 0.55, 0.0)]
    elif name == "Parkingar":
        D.update(torso=(255, 150, 0), legs=(60, 60, 72)); hat = ("cap", (250, 220, 40))
        extra += [(0.0, 0.95, 0, 0.3, 0.06, 0.54, (240, 240, 120)), (0.16, 0.8, 0.0, 0.02, 0.6, 0.12, (240, 240, 120))]
        held = [(0.2, 0.03, 0.15, (240, 240, 240), 0.7, 0.0)]
    elif name == "Pop":
        D.update(torso=(22, 22, 26), legs=(22, 22, 26), skirt=(22, 22, 26)); hat = ("tall", (22, 22, 26))
        extra += [(0.14, 1.28, 0, 0.1, 0.22, 0.16, (200, 200, 196)), (0.1, 0.9, 0, 0.04, 0.35, 0.05, (210, 170, 40))]
        held = [(0.05, 0.22, 0.12, (214, 176, 50), 0.6, 0.0)]
    elif name == "Hipster":
        D.update(torso=P3((200, 100, 60), (70, 110, 90), (60, 70, 130)), legs=(30, 30, 34)); hat = ("beanie", (64, 64, 66))
        extra += [(0.14, 1.34, 0, 0.1, 0.12, 0.2, (66, 44, 30)), (0.0, 0.62, 0.4, 0.1, 0.32, 0.38, (130, 90, 56))]
    elif name == "Influenser":
        D.update(torso=(232, 120, 172), legs=(240, 240, 240), arms_up=True); hat = None
        extra += [(-0.1, 0.95, 0, 0.1, 0.6, 0.28, (240, 214, 120))]
        held = [(0.04, 0.22, 0.1, (20, 20, 24), 1.78, 0.0), (0.03, 0.5, 0.03, (60, 60, 64), 1.5, 0.0)]
    elif name == "Telefonash":
        D.update(torso=(110, 110, 124), legs=(48, 62, 100), head_fwd=0.1)
        hat = ("hood", (110, 110, 124))
        extra += [(0.3, 1.1, 0, 0.03, 0.16, 0.08, (20, 20, 24))]
    elif name == "Penzioner":
        D.update(torso=(130, 100, 70), legs=(60, 60, 72)); hat = ("flat", (110, 102, 92))
        held = [(0.04, 0.75, 0.04, (110, 70, 40), 0.0, 0.0)]
    elif name == "Kafana Chicko":
        D.update(torso=(236, 236, 226), legs=(40, 40, 52), belly=0.12); hat = None
        extra += [(0.0, 0.8, 0, 0.3, 0.6, 0.52, (40, 40, 50)), (0.145, 1.44, 0, 0.03, 0.04, 0.16, (30, 30, 34))]
        held = [(0.05, 0.1, 0.05, (200, 130, 40), 0.7, 0.0)]
    elif name == "Turist":
        D.update(torso=P3((230, 90, 90), (60, 170, 200), (240, 190, 60)), legs=(210, 190, 140), shorts=True)
        hat = ("brim", (240, 232, 190))
        extra += [(0.19, 1.05, 0, 0.12, 0.1, 0.2, (24, 24, 28)), (0.1, 0.86, 0, 0.04, 0.16, 0.5, (230, 80, 70))]
        held = [(0.3, 0.02, 0.4, (236, 236, 226), 0.7, 0.0)]
    elif name == "Gastarbajter":
        D.update(torso=(40, 40, 44), legs=(30, 30, 40), stride=0.8)
        extra += [(0.14, 1.34, 0, 0.1, 0.06, 0.22, (14, 14, 16)), (0.14, 1.2, 0, 0.03, 0.1, 0.12, (230, 190, 40)),
                  (0.0, 0.0, 0.5, 0.22, 0.62, 0.42, (130, 70, 40)), (0.0, 0.0, -0.5, 0.22, 0.62, 0.42, (170, 40, 40))]
        hat = None
    elif name == "Majka so Kolichka":
        D.update(torso=(200, 120, 160), legs=(48, 62, 100)); hat = ("long", tuple(hair))
        D["grip"] = (0.62, 0.98)
    elif name == "Partiski Aktivist":
        D.update(torso=(50, 90, 200), legs=(36, 40, 60)); hat = None
        extra += [(0.14, 0.9, 0, 0.03, 0.4, 0.05, (210, 30, 40)), (0.0, 0.62, -0.4, 0.1, 0.3, 0.3, (240, 240, 240))]
        held = [(0.03, 1.5, 0.03, (170, 150, 120), 0.2, 0.0), (0.02, 0.45, 0.7, (210, 30, 40), 1.6, 0.0)]
    elif name == "Advokat":
        D.update(torso=(30, 32, 40), legs=(30, 32, 40)); hat = None
        extra += [(0.14, 0.9, 0, 0.02, 0.5, 0.14, (236, 236, 236)), (0.14, 1.46, 0, 0.1, 0.05, 0.24, (14, 14, 16))]
        held = [(0.1, 0.28, 0.42, (190, 192, 198), 0.2, 0.0)]
    elif name == "Teretana Brat":
        D.update(torso=(232, 232, 236), legs=(30, 30, 36), wide=0.22, shorts=True); hat = None
        held = [(0.1, 0.26, 0.1, (50, 90, 200), 0.65, 0.0)]
    elif name == "Kiosk Chika":
        D.update(torso=(180, 60, 100), legs=(60, 60, 70)); hat = ("flat", (68, 51, 45))
        extra += [(0.34, 0.92, 0, 0.5, 0.05, 0.56, (240, 240, 240)), (0.4, 0.97, 0.15, 0.2, 0.06, 0.2, (210, 40, 40)),
                  (0.3, 0.97, -0.18, 0.22, 0.06, 0.16, (60, 120, 200))]
    elif name == "Ribar":
        D.update(torso=(110, 130, 90), legs=(110, 100, 70)); hat = ("brim", (150, 140, 90))
        extra += [(0.9, 1.5, 0.35, 1.9, 0.03, 0.03, (90, 66, 40))]
        held_l = [(0.25, 0.3, 0.25, (50, 90, 160), 0.44, 0.06)]               # the bucket, carried in the left hand
    elif name == "Golabar":
        D.update(torso=(120, 110, 100), legs=(70, 66, 60)); hat = ("flat", (104, 86, 68))
        extra += [(0.3, 0.0, 0.2, 0.14, 0.12, 0.1, (130, 130, 138)), (0.5, 0.0, -0.2, 0.14, 0.12, 0.1, (110, 110, 120)),
                  (0.25, 0.0, -0.4, 0.14, 0.12, 0.1, (150, 150, 156)), (0.12, 0.7, 0.4, 0.2, 0.22, 0.14, (230, 220, 190))]
    elif name == "Komunalec":
        D.update(torso=(150, 180, 220), legs=(40, 44, 58)); hat = ("flat", (30, 44, 80))
        extra += [(0.14, 0.9, 0, 0.02, 0.45, 0.06, (160, 30, 40))]
        held = [(0.2, 0.03, 0.26, (200, 40, 40), 0.7, 0.0)]
    elif name == "Nevesta":
        D.update(torso=(248, 248, 250), legs=(248, 248, 250), skirt=(248, 248, 250)); hat = ("long", tuple(hair))
        held = [(0.12, 0.12, 0.12, (240, 120, 160), 0.7, 0.0)]
    elif name == "Dostavuvach":
        D.update(torso=(255, 208, 0), legs=(36, 40, 50)); hat = ("cap", (255, 208, 0))
        extra += [(-0.3, 0.8, 0, 0.38, 0.72, 0.56, (255, 210, 20)), (-0.3, 0.8, 0, 0.4, 0.04, 0.58, (40, 40, 44))]
        held = [(0.04, 0.16, 0.08, (20, 20, 24), 0.8, 0.0)]
    elif name == "Jogger":
        D.update(torso=P3((60, 220, 120), (255, 90, 160), (60, 200, 240)), legs=(30, 30, 36), shorts=True, stride=1.3)
        hat = ("band", (240, 240, 240))
        extra += [(0.0, 1.46, 0.0, 0.02, 0.04, 0.38, (30, 30, 34))]
    elif name == "Velosipedist":
        D.update(torso=P3((240, 230, 40), (230, 40, 40), (40, 120, 230)), legs=(30, 30, 36), rider="road", shorts=True); hat = ("helmet", (30, 30, 34))
    elif name == "Dedo na Kolo":
        D.update(torso=(120, 100, 70), legs=(70, 64, 56), rider="old"); hat = ("flat", (110, 102, 92))
    elif name == "Moped Tomos":
        D.update(torso=(90, 60, 40), legs=(40, 50, 80), rider="moped"); hat = None
    elif name == "Glovo Skuter":
        D.update(torso=(255, 208, 0), legs=(36, 40, 50), rider="courier"); hat = ("helmet", (240, 240, 240))
    elif name == "Trotinet Dete":
        D.update(torso=P3((240, 80, 80), (60, 180, 240), (250, 200, 40)), legs=(52, 66, 104), rider="kick"); hat = ("helmet", (240, 120, 40))
    elif name == "E-Trotinet Hipster":
        D.update(torso=(70, 110, 90), legs=(30, 30, 34), rider="escooter"); hat = ("beanie", (64, 64, 66))
        extra += [(0.14, 1.34, 0, 0.1, 0.12, 0.2, (66, 44, 30))]
    elif name == "Skejter":
        D.update(torso=P3((230, 230, 40), (200, 60, 60), (60, 60, 70)), legs=(80, 90, 110), rider="skate", stride=0.5); hat = ("cap", (30, 30, 34))
    elif name == "Rolerash":
        D.update(torso=(240, 120, 40), legs=(30, 30, 36), rider="blades", stride=1.5); hat = ("helmet", (60, 140, 220))
        extra += [(0.0, 0.7, -0.4, 0.14, 0.2, 0.12, (30, 30, 34)), (0.0, 0.7, 0.4, 0.14, 0.2, 0.12, (30, 30, 34))]
    elif name == "Kocija":
        D.update(torso=(130, 100, 70), legs=(60, 56, 50), rider="cart"); hat = ("brim", (150, 130, 80))
    torso, legc = D["torso"], D["legs"]
    rider = D["rider"]
    frame, th, lean, ph, run = _phase(3 if jump else frame)
    if strike:
        th = lean = 0.0
        ph = None
    th = max(-1.1, min(1.1, th * D["stride"]))             # (a long-striding jogger still keeps the hips together)
    sit = rider in ("road", "old", "moped", "courier", "cart") and frame < 2
    Y = -0.2 if sit else 0.0                                 # upper body lowered when seated
    if rider and frame < 2:
        bob = {"road": .012, "old": .020, "moped": .006, "courier": .009,
               "kick": .018, "escooter": .006, "skate": .022, "blades": .025, "cart": .018}[rider]
        Y += bob if frame == 0 else -bob
    bx = -0.05 if sit else 0.0
    # ---------------- vehicle under the rider (not drawn once knocked off)
    if rider and frame < 2:
        if rider in ("road", "old"):
            for xx in (-0.58, 0.58):
                wheel(xx, 0.34, 0, 0.34, 0.05, (24, 24, 26), (150, 150, 156))
            fr = (200, 40, 40) if rider == "road" else (60, 70, 70)
            add(0.0, 0.52, 0, 1.0, 0.05, 0.05, fr); add(-0.1, 0.5, 0, 0.05, 0.4, 0.05, fr)
            add(0.5, 0.55, 0, 0.05, 0.5, 0.05, fr); add(0.5, 0.98 if rider == "old" else 0.85, 0, 0.1, 0.05, 0.5, (30, 30, 34))
            add(-0.22, 0.88, 0, 0.3, 0.06, 0.14, (30, 30, 34))
            add(0.6, 0.7, 0, 0.07, 0.09, 0.1, (255, 244, 180)); add(-0.4, 0.78, 0, 0.04, 0.06, 0.08, (210, 30, 30))      # lamp, tail light
            if rider == "old":
                add(0.62, 0.7, 0, 0.3, 0.26, 0.42, (150, 100, 50)); add(0.62, 0.95, 0.1, 0.12, 0.2, 0.06, (60, 150, 60))
        elif rider in ("moped", "courier"):
            col = (210, 90, 30) if rider == "moped" else (90, 92, 98)
            for xx in (-0.6, 0.6):
                wheel(xx, 0.28, 0, 0.28, 0.1)
            add(0.0, 0.3, 0, 1.0, 0.4, 0.34, col); add(-0.1, 0.7, 0, 0.5, 0.1, 0.3, (30, 30, 34))
            add(0.55, 0.65, 0, 0.12, 0.45, 0.1, (60, 62, 68)); add(0.55, 1.0, 0, 0.1, 0.05, 0.6, (30, 30, 34))
            add(0.62, 0.9, 0, 0.08, 0.12, 0.16, (255, 244, 180)); add(-0.51, 0.55, 0, 0.03, 0.08, 0.16, (210, 30, 30))
            if rider == "courier":
                add(-0.55, 0.78, 0, 0.55, 0.6, 0.55, (255, 210, 0)); add(-0.55, 1.38, 0, 0.56, 0.05, 0.56, (40, 40, 44))
        elif rider in ("kick", "escooter"):
            col = (40, 120, 220) if rider == "kick" else (30, 30, 34)
            ln = 0.9 if rider == "kick" else 1.1
            add(0.0, 0.1, 0, ln, 0.06, 0.2, col)
            for xx in (-ln / 2 + 0.05, ln / 2 - 0.05):
                wheel(xx, 0.1, 0, 0.1 if rider == "kick" else 0.14, 0.05)
            add(ln / 2 - 0.05, 0.1, 0, 0.04, 0.8 if rider == "kick" else 1.05, 0.04, (120, 120, 126))
            add(ln / 2 - 0.01, 0.75 if rider == "kick" else 0.95, 0, 0.04, 0.07, 0.08, (255, 244, 180)); add(-ln / 2 - 0.01, 0.13, 0, 0.03, 0.04, 0.12, (210, 30, 30))
            add(ln / 2 - 0.05, 0.9 if rider == "kick" else 1.15, 0, 0.08, 0.04, 0.5, (30, 30, 34))
        elif rider == "skate":
            add(0.0, 0.1, 0, 0.8, 0.04, 0.22, (200, 160, 60) if tone else (60, 140, 200))
            for xx in (-0.28, 0.28):
                for zz in (-0.08, 0.08):
                    wheel(xx, 0.07, zz, 0.05, 0.04, (220, 220, 220))
        elif rider == "blades":
            for zz in (-.11, .11):
                add(0, .04, zz, .3, .08, .14, (35, 35, 40), 'round')
                for xx in (-.1, 0, .1):
                    wheel(xx, .035, zz, .035, .12)
        elif rider == "cart":
            horse = (110, 70, 40)
            add(1.68, .69, 0, 1.48, .66, .53, horse, 'round', 6)
            add(2.18, .89, 0, .47, .75, .36, horse, 'limb', 6)
            add(2.48, 1.18, 0, .57, .35, .31, horse, 'round', 6)
            add(2.70, 1.19, 0, .27, .21, .24, (90, 56, 34), 'round', 6)
            add(2.09, 1.16, 0, .29, .42, .15, (51, 37, 25), 'limb', 6)
            add(.99, .58, 0, .16, .63, .15, (51, 37, 25), 'limb', 6)
            for s in (-1, 1):
                add(2.36, 1.47, s*.10, .12, .18, .083, horse, 'feature', 6)
                add(2.55, 1.39, s*.125, .063, .052, .033, (36, 26, 22), 'feature')
            for k, (lx, lz) in enumerate(((2.2, -0.15), (2.2, 0.15), (1.2, -0.15), (1.2, 0.15))):
                off = 0.18 * (1 if (k + frame) % 2 else -1)
                add(lx + off, .015, lz, .148, .89, .143, (90, 56, 34), 'limb', 6)
                add(lx + off+.036, 0., lz, .185, .12, .144, (53, 41, 36), 'round')
            add(0.0, 0.5, 0, 2.2, 0.15, 1.2, (150, 110, 70)); add(0.0, 0.65, -0.6, 2.2, 0.35, 0.06, (130, 94, 58))
            add(0.0, 0.65, 0.6, 2.2, 0.35, 0.06, (130, 94, 58)); add(-1.1, 0.65, 0, 0.06, 0.35, 1.2, (130, 94, 58))
            add(1.1, 0.55, 0, 1.2, 0.04, 0.05, (90, 66, 40))
            for zz in (-0.65, 0.65):
                wheel(-0.4, 0.5, zz, 0.5, 0.08, (60, 40, 24), (120, 90, 60))
            add(-0.8, 0.65, 0, 0.7, 0.8, 0.8, (210, 190, 120))                      # hay
    if vehicle_only:
        if not parts:
            return None
        pos = np.concatenate([p[0] for p in parts]).astype(np.float32) * ped_scale(arch)
        return mesh.arrays(pos)
    # ---------------- legs
    feet = []
    if sit:
        hx0 = 0.09 if rider != "cart" else -0.06                # hip; the thigh runs forward to the knee, the shin down from it
        for s in (-1, 1):
            pd = (0.30 if rider == "road" else 0.20 if rider == "old" else 0.0) * (1 if (frame == 0) == (s > 0) else -1)
            i0 = len(parts)
            add(hx0 + 0.22, 0.585, s * 0.11, 0.52, 0.18, 0.18, legc, 'round', 4)
            i1 = len(parts)
            add(hx0 + 0.42, 0.04, s * 0.11, 0.18, 0.66, 0.16, legc, 'limb', 4)
            add(hx0 + 0.47, 0.0, s * 0.11, 0.26, 0.11, 0.16, D["shoe"], 'round', 1)
            _swing(parts, i0, hx0, 0.67, 0.5 * pd)           # pedalling: the knee rises and falls ...
            _swing(parts, i1, hx0 + 0.42 * math.cos(0.5 * pd), 0.67 + 0.42 * math.sin(0.5 * pd), -0.6 * pd)   # ... the shin follows it
    else:
        skirt = D["skirt"] is not None
        lc2 = D["legs"]
        for s in (-1, 1):
            if strike == 5 and s > 0:
                continue
            step = -.45 if jump else -s * th
            if rider in ("kick", "escooter", "skate") and frame < 2:
                step = (th if s > 0 and rider != "escooter" else 0.0)
            flex = 1.0 if jump else _knee(-s, th, ph, run) * (.64, .85, 1.)[tier - 1]
            bare_shin = skirt or D["shorts"]
            _leg(parts, add, s * 0.11, step, flex, 0.82, sk if skirt else lc2, sk if bare_shin else lc2,
                 D["shoe"], feet, bare_thigh=skirt, bare_shin=bare_shin, w=0.15 if skirt else 0.17, toe=0.38 if rider == "blades" else 0.28)
        if name == "Nevesta":
            add(0, .08, 0, .63, .84, .72, D["skirt"], 'hem', 5)
            add(-.147, .88, 0, .08, .76, .40, (223, 222, 237), 'hem', 5)
        elif skirt:
            add(0.0, 0.3, 0, 0.4, 0.61, 0.50, D["skirt"], 'hem', 5)
        else:
            add(bx, 0.685, 0, 0.29, 0.24, 0.45, lc2, 'round', 4)
    # ---------------- torso, arms, head
    wd = 0.5 + D["wide"]
    add(bx, 0.773 + Y, 0, 0.30 + D["belly"], 0.65, wd + .018, torso, 'torso', 1)
    add(bx, 1.239 + Y, 0, 0.255, 0.185, wd + 0.08, torso, 'round', 1)
    add(bx + .016, 1.347 + Y, 0, .146, .18, .141, sk, 'round', 7)
    ac = A(torso) * 0.92
    if frame == 3 or D["arms_up"]:
        for side in (-1, 1):
            _arm(parts, add, bx, 1.36 + Y, side * (.30 + D["wide"]/2), 2.28, .30, ac, sk)
    elif sit or rider in ("kick", "escooter"):
        grip = {"road": (0.5, 0.88), "old": (0.5, 1.0), "moped": (0.55, 1.0), "courier": (0.55, 1.0), "cart": (0.75, 0.75),
                "kick": (0.4, 0.92), "escooter": (0.5, 1.15)}[rider]
        for s in (-1, 1):                                    # both hands on the handlebar (the reins), the elbows bent to reach it
            a, bend = _reach(bx, 1.36 + Y, *grip, 0.34, 0.34)
            _arm(parts, add, bx, 1.36 + Y, s * .285, a, bend, ac, sk)
    else:
        z = .283 + D["wide"] / 2
        for zz_, sg in ((-z, -1), (z, 1)):
            if strike == 4:                                  # (punching: both arms are drawn by _strike)
                continue
            hb = [(0.02, yy - 0.74 + 0.64 if yy else 0.0, sg * (z + 0.08 + zz), sx, sy, sz, col)   # props carried in that hand
                  for (sx, sy, sz, col, yy, zz) in (held if sg > 0 else held_l)]
            if D["grip"]:                                    # both hands on a push bar in front
                a, bend = _reach(0.0, 1.38, *D["grip"], 0.34, 0.34)
            else:
                a = sg * th * (0.5 if hb else 0.9)
                bend = 0.15 if hb else _elbow(a, run) * (.72, .91, 1.)[tier - 1]
            _arm(parts, add, 0.0, 1.38, zz_, a, bend, ac, sk, held=hb)
    for (x, y, z, sx, sy, sz, col) in extra:
        if frame == 2 and y < 0.3:
            continue
        add(bx + x, y + Y + (0.0 if y < 0.3 else 0.0), z, sx, sy, sz, col)
    hx = 0.02 + D["head_fwd"]
    head_y = 1.42 + Y
    old = name in ("Penzioner", "Dedo na Kolo", "Kafana Chicko")
    mesh.head(hx + bx, head_y, sk, hair, .286 if old else .252, .282, .083 if old else .059)
    if hat:
        k, col = hat
        if k == "cap":
            add(hx + bx, 1.62 + Y, 0, 0.3, 0.11, 0.3, col, 'round', 1)
            add(hx + 0.13 + bx, 1.61 + Y, 0, 0.17, 0.043, 0.26, col, 'round', 1)
        elif k == "tall":
            add(hx + bx, 1.62 + Y, 0, 0.3, 0.26, 0.3, col, 'limb', 2)
        elif k in ("beanie", "hood", "scarf", "bun", "helmet", "band"):
            add(hx + bx, 1.6 + Y, 0, 0.31, 0.16, 0.3, col, 'round', 3 if k == 'scarf' else 1)
            if k == "bun":
                add(hx - 0.14 + bx, 1.64 + Y, 0, 0.12, 0.12, 0.12, col, 'round', 6)
            if k == "helmet":
                add(hx - 0.1 + bx, 1.56 + Y, 0, 0.14, 0.1, 0.3, col, 'round', 1)
        elif k == "flat":
            add(hx + bx, 1.62 + Y, 0, 0.32, 0.084, 0.32, col, 'round', 2)
        elif k == "brim":
            add(hx + bx, 1.62 + Y, 0, 0.5, 0.05, 0.5, col, 'round', 1)
            add(hx + bx, 1.65 + Y, 0, 0.28, 0.1, 0.28, col, 'round', 1)
        elif k == "long":
            add(hx - 0.03 + bx, 1.53 + Y, 0, 0.28, 0.20, 0.28, col, 'round', 6)
            add(hx - 0.12 + bx, 1.0 + Y, 0, 0.14, 0.59, 0.28, col, 'limb', 6)
    else:
        add(hx - 0.045 + bx, 1.584 + Y, 0, 0.29, 0.17, 0.269, hair, 'round', 6)
    if strike:
        _strike(add, strike, sk, D["legs"], D["shoe"], ac)
    pos = np.concatenate([p[0] for p in parts]).astype(np.float32)
    if not rider:
        _lean(pos, lean)
        if ph is not None:
            pos[:, 1] = np.maximum(pos[:, 1] - _ground(parts, feet), 0.0)   # the standing foot stays planted (the body bobs), nothing carried sinks in
    if D["grip"] and frame < 2 and not strike:
        # Add the pram after the walk transforms so its wheels stay on the ground.
        start = len(parts)
        add(.91, .25, 0, .58, .12, .45, (104, 105, 116), 'round')
        add(1.02, .34, 0, .74, .34, .48, (229, 156, 175), 'hem', 5)
        add(1.20, .52, 0, .38, .30, .48, (158, 105, 134), 'round', 1)
        for side in (-1, 1):
            add(.70, .31, side*.20, .047, .67, .05, (63, 61, 67))
            for x in (.74, 1.23):
                wheel(x, .13, side*.218, .13, .047)
        add(.66, .94, 0, .083, .059, .55, (45, 44, 52), 'round')
        pos = np.concatenate([pos, *(part[0] for part in parts[start:])]).astype(np.float32, copy=False)
    pos *= ped_scale(arch)
    if frame == 2:
        x, y = pos[:, 0].copy(), pos[:, 1].copy()
        pos[:, 0] = -y
        pos[:, 1] = x + 0.18
    return mesh.arrays(pos)


def _street_arrays(arch, tone, frame, skin, tier):
    if 40 <= frame <= 47:                              # crawling on all fours, face down, the walk cycle drives the limbs
        pos, uv, rgba = _street_arrays(arch, tone, frame - 20, skin, tier)
        x, y = pos[:, 0].copy(), pos[:, 1].copy()
        pos = pos.copy()
        c = np.clip(x, -0.15, 0.3)                     # the body's own depth: front (chest) down, back up
        hx = c + (x - c) * np.where(x < c, 0.12, 0.35)
        pos[:, 0] = y * 0.55 - 0.1 + (x - c) * 0.7     # on all fours: head forward, body shortened; a limb swung forward
        pos[:, 1] = (0.3 - hx) * 0.8 + 0.22 + np.abs(np.sin(math.pi * (frame % 10) / 4)) * 0.03   # reaches along the body, not up
        return pos, uv, rgba
    if arch >= 10:
        return _ped_special(arch, tone, frame, skin, tier)
    A = lambda c: np.array(c, np.float32)
    strike = frame if frame in (4, 5) else 0
    jump = frame == 16
    if strike:
        frame = 0
    sk = A(SKIN[skin % 4])
    hair = A(HAIR[(skin + tone) % 4])
    mesh = _StreetParts(tier)
    parts, add = mesh.parts, mesh.add

    jeans, dark = (52, 66, 104), (34, 36, 44)
    legc, shoe = jeans, (30, 28, 28)
    pal = [[(200, 60, 60), (60, 90, 190), (70, 150, 90)], [(100, 60, 90), (70, 84, 70), (120, 100, 60)],
           [(40, 44, 60), (60, 60, 66), (34, 50, 70)], [(80, 90, 120), (150, 70, 50), (60, 110, 100)],
           [(200, 30, 30), (200, 30, 30), (220, 220, 220)], [(240, 200, 40), (60, 160, 220), (230, 100, 140)],
           [(240, 120, 20), (240, 120, 20), (230, 200, 30)], [(220, 90, 140), (90, 150, 220), (240, 220, 100)],
           [(236, 236, 232), (236, 236, 232), (236, 236, 232)], [(60, 130, 60)] * 3]
    torso = pal[arch][tone % 3]
    if arch == 2:
        legc = (36, 38, 50)
    elif arch == 6:
        legc = (70, 72, 84)
    elif arch == 3:
        legc = (60, 70, 100) if tone != 1 else (50, 50, 54)
    elif arch == 9:
        legc = (46, 52, 78)
    frame, th, lean, ph, run = _phase(3 if jump else frame)
    if strike:
        th = lean = 0.0
        ph = None
    th *= 0.7 if arch == 1 else 1.0
    skirt = arch in (1, 7)                                   # skirt / dress: bare legs under it
    feet = []
    for sg, z_ in ((1, -0.11), (-1, 0.11)):
        if strike == 5 and sg < 0:                           # (the kicking leg is drawn by _strike)
            continue
        step = -.45 if jump else th * sg
        flex = 1.0 if jump else _knee(sg, th, ph, run) * (.64, .85, 1.)[tier - 1]
        _leg(parts, add, z_, step, flex, 0.82, sk if skirt else legc, sk if skirt else legc, shoe, feet,
             bare_thigh=skirt, bare_shin=skirt, w=0.15 if skirt else 0.17)
    if skirt:
        add(0.0, 0.38, 0, 0.42, 0.51, 0.48, torso if arch == 7 else (90, 70, 60), 'hem', 5)
    else:
        add(0.0, 0.68, 0, 0.29, 0.24, 0.45, legc, 'round', 4)
    chest = {0: (.36,.50), 3: (.28,.47), 5: (.28,.45), 6: (.33,.55), 7: (.29,.43)}
    depth, width = chest.get(arch, (.30,.50))
    add(0, .765, 0, depth, .65, width, torso, 'torso', 2 if arch == 0 else 1)
    add(0, 1.239, 0, .255, .185, width + .07, torso, 'round', 1)
    arms_c = A(torso) * 0.92
    if arch == 4:
        add(0.0, 1.30, 0, 0.30, 0.12, 0.54, (230, 230, 232) if tone != 1 else (20, 20, 20))      # scarf
    if arch == 2:
        add(0.14, 0.9, 0, 0.02, 0.45, 0.12, (240, 240, 240))
        add(0.15, 0.9, 0, 0.03, 0.34, 0.05, (190, 30, 40))                                         # tie
    if arch == 6:
        add(0.0, 0.8, 0, 0.30, 0.6, 0.12, (230, 230, 40))                                          # hi-vis stripes
    if arch == 8:
        add(0.14, 0.45, 0, 0.04, 0.55, 0.46, (246, 246, 244))                                      # apron
    if frame == 3:
        for side in (-1, 1):
            _arm(parts, add, 0., 1.38, side*.30, 2.28, .30, arms_c, sk)
    else:
        for sg in (-1, 1):
            if strike == 4:                                   # (punching: both arms are drawn by _strike)
                continue
            held = ()
            if sg > 0 and arch == 2:
                held = ((0.0, 0.42, 0.40, 0.08, 0.22, 0.34, (110, 70, 40)),)                       # briefcase
            if sg > 0 and arch == 1:
                held = ((0.0, 0.4, 0.42, 0.18, 0.26, 0.2, (180, 60, 60)),)                         # shopping bag
            a = sg * th * (0.5 if held else 0.9)              # a loaded hand swings less
            bend = .1 if held else _elbow(a, run) * (.72, .91, 1.)[tier - 1]
            _arm(parts, add, 0.0, 1.38, (width/2 + .025)*sg, a, bend, arms_c, sk, held=held)
        if arch == 8:
            add(0.16, 0.9, 0, 0.3, 0.05, 0.5, (210, 170, 110))                                     # burek tray
    mesh.head(.02, 1.42, sk, hair, .275 if arch in (0, 5) else .248, .29, .076 if arch == 0 else .057)
    add(.02, 1.35, 0, .145, .165, .13, sk, 'round', 7)
    if arch not in (1, 7):
        add(0.0, .80, 0, depth*.90, .055, width*.92, (30, 28, 30), 'round', 1)
    if arch == 0 and tone != 2:
        add(.157, 1.493, 0, .045, .041, .162, hair * .8, 'feature', 6)
    if arch == 1:
        add(-.04, 1.50, 0, .29, .22, .30, (130, 60, 80) if tone != 1 else (60, 80, 120), 'round', 3)
    elif arch == 6:
        add(0, 1.613, 0, .327, .173, .321, (238, 182, 33), 'round')
        add(.038, 1.613, 0, .386, .047, .345, (250, 203, 44), 'round')
    elif arch == 8:
        add(0.0, 1.62, 0, 0.26, 0.26, 0.26, (248, 248, 246))                                         # chef hat
    elif arch == 4:
        add(0.0, 1.62, 0, 0.30, 0.1, 0.30, (20, 20, 22))                                             # cap
    elif arch == 9:
        add(0.0, 1.62, 0, 0.32, 0.08, 0.30, (40, 90, 40))
    else:
        add(-.035, 1.571, 0, .28, .182, .28, hair, 'round', 6)
        if arch == 7:
            add(-.10, 1.05, 0, .12, .57, .29, hair, 'limb', 6)
    if arch in (3, 5):
        add(-.17, .82, 0, .25, .50 if arch == 3 else .34, .36, (40, 70, 160) if tone != 1 else (190, 60, 40), 'round', 1)
        for side in (-1, 1):
            add(.112, .983, side*.139, .041, .29, .053, (47, 46, 60), 'limb', 2)
    if strike:
        _strike(add, strike, sk, legc, shoe, arms_c)
    pos = np.concatenate([p[0] for p in parts]).astype(np.float32)
    _lean(pos, lean)
    if ph is not None:
        pos[:, 1] = np.maximum(pos[:, 1] - _ground(parts, feet), 0.0)   # the standing foot stays planted (the body bobs), nothing carried sinks in
    pos *= ped_scale(arch)
    if frame == 2:                                          # lie on the back: rotate about z
        x, y = pos[:, 0].copy(), pos[:, 1].copy()
        pos[:, 0] = -y
        pos[:, 1] = x + 0.18
    return mesh.arrays(pos)


def ped_scale(arch):
    """Body size of a person model (its stride scales with it)."""
    if arch >= 100:
        arch = characterart.hero_arch(arch)
    if arch in characterart.DESIGNS:
        return characterart.scale(arch)
    return _STREET_SCALES.get(V.PED_IDS[arch], 1.0)


def ped_model(arch, tone, frame, skin=0):
    return make_model(*ped_arrays(arch, tone, frame, skin))


def smooth_directions(pos):
    """Weld coincident corners for procedural parts without sculpt normals."""
    tri = pos.reshape(-1,3,3)
    face = np.cross(tri[:,1]-tri[:,0], tri[:,2]-tri[:,0])
    _, ids = np.unique(np.round(pos,5), axis=0, return_inverse=True)
    ids = ids.ravel()
    sums = np.stack([np.bincount(ids, np.repeat(axis,3)) for axis in face.T],axis=1)
    return characterart.unit(sums)[ids].astype(np.float32)


def ped_visual(arch, tone, frame, skin, tier, with_normals=False):
    if arch >= 100:
        arch = characterart.hero_arch(arch)
    frame = characterart.lod_frame(frame, tier)
    if arch in characterart.DESIGNS:
        riding = actions.decode(frame)
        riding = riding if riding is not None and riding[0] == actions.RIDE else None
        if arch < 100 and V.PED_IDS[arch] in V.RIDERS and (frame in (0, 1, 12) or riding):
            ride_frame = riding[2] & 1 if riding else frame if frame in (0, 1) else 0
            body, grip = characterart.mesh(arch, tone, frame if riding else 70 + ride_frame, skin, tier, with_normals)
            vehicle = _ped_special(arch, tone, ride_frame, skin, tier, vehicle_only=True)
            if vehicle is not None:
                if with_normals:
                    vehicle = (*vehicle, smooth_directions(vehicle[0]))
                body = tuple(np.concatenate((a, b)) for a, b in zip(body, vehicle))
            return body, grip
        return characterart.mesh(arch, tone, frame, skin, tier, with_normals)
    arrays = _street_arrays(arch, tone, frame, skin, tier)
    if with_normals:
        arrays = (*arrays, smooth_directions(arrays[0]))
    return arrays, None


def ped_arrays(arch, tone, frame, skin=0):
    return ped_visual(arch, tone, frame, skin, 1)[0]


def ped_atlas(tier):
    size = characterart.ATLAS_SIZES[tier - 1]
    pixels = characterart.atlas(size)
    image = rl.Image()
    image.data = ffi.from_buffer(pixels)
    image.width = image.height = size
    image.mipmaps = 1
    image.format = rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8
    tex = rl.load_texture_from_image(image)
    rl.gen_texture_mipmaps(ffi.addressof(tex))
    rl.set_texture_filter(tex, rl.TEXTURE_FILTER_TRILINEAR)
    return tex


# ------------------------------------------------------------------ pickups
def prism_arrays(radius, height, sides, top_col, side_col):
    pos, col = [], []
    for i in range(sides):
        a0, a1 = 2 * math.pi * i / sides, 2 * math.pi * (i + 1) / sides
        p0, p1 = (math.cos(a0) * radius, math.sin(a0) * radius), (math.cos(a1) * radius, math.sin(a1) * radius)
        pos += [(p0[0], 0, p0[1]), (p1[0], 0, p1[1]), (p1[0], height, p1[1]), (p0[0], 0, p0[1]), (p1[0], height, p1[1]), (p0[0], height, p0[1])]
        sh = 0.75 + 0.3 * math.cos(a0 + 0.8)
        col += [(*[c * sh for c in side_col], 255)] * 6
        pos += [(0, height, 0), (p0[0], height, p0[1]), (p1[0], height, p1[1])]
        col += [(*top_col, 255)] * 3
    return np.array(pos, np.float32), np.zeros((len(pos), 2), np.float32), np.clip(np.array(col), 0, 255).astype(np.uint8)


def _boxes_model(boxes, actor=None):
    """boxes (cx, base y, cz, sx, sy, sz, colour) -> one model."""
    parts = []
    for cx, y, cz, sx, sy, sz, col in boxes:
        for _nm, (v, n) in box_faces(cx, y, cz, sx, sy, sz).items():
            parts.append((v, np.tile(np.array(col, np.float32) * _shade(np.array(n, np.float32)), (len(v), 1))))
    pos = np.concatenate([p[0] for p in parts]).astype(np.float32)
    col = np.clip(np.concatenate([p[1] for p in parts]), 0, 255).astype(np.uint8)
    col = np.concatenate([col, np.full((len(col), 1), 255, np.uint8)], 1) if col.shape[1] == 3 else col
    uv = np.zeros((len(pos), 2), np.float32)
    model = make_model(pos, uv, col)
    queue_geometry(model, (pos,uv,col))
    if actor is not None:
        from renderer_v2.motion import TOPOLOGY
        TOPOLOGY[model.meshes[0].vaoId] = (actor, len(pos), tuple(tuple(b[-1]) for b in boxes))
    return model


def weapon_model(kind):
    pos, col = weaponart.mesh(kind)
    model = make_model(pos, np.zeros((len(pos), 2), np.float32), col)
    return object_detail(model, "metal", sum(map(ord, kind)))


def dog_model(coat, frame):
    import dogart
    return object_detail(_boxes_model(dogart.boxes(coat, frame), ("dog", coat)), "fur", coat)


def bird_model(art, frame):
    import birdart
    return object_detail(_boxes_model(birdart.boxes(art, frame), ("bird", art)), "feather", sum(map(ord, str(art))))


POST_HEAD = (3.8, 0.0, 0.1, 0.6, 0.16, 0.3, (80, 80, 84))


def wreck_model(kind, seed):
    """What is left of a broken tree / post / prop: a charred stump, a bent pole lying down, a crumpled heap."""
    rg = random.Random(seed)
    if kind == "tree":
        return _boxes_model([(0, 0, 0, 0.5, 0.9, 0.5, (52, 40, 30)), (0.1, 0.9, 0.05, 0.3, 0.4, 0.25, (36, 30, 26))])   # the stump: the felled tree itself lies beside it (render, w.fallen)
    if kind == "post":
        return _boxes_model([(0, 0, 0, 0.3, 0.5, 0.3, (88, 88, 92)), (1.9, 0.0, 0.1, 3.6, 0.14, 0.14, (110, 110, 116)),
                             POST_HEAD])
    boxes = []
    for i in range(5):
        c = rg.choice(((84, 90, 96), (110, 84, 60), (60, 70, 66), (130, 126, 120)))
        boxes.append((rg.uniform(-0.35, 0.35), rg.uniform(0, 0.12) + 0.0, rg.uniform(-0.35, 0.35), rg.uniform(0.25, 0.6),
                      rg.uniform(0.08, 0.25), rg.uniform(0.15, 0.45), c))
    return _boxes_model(boxes)


def pickup_model(kind):
    if kind == "burek":
        return object_detail(make_model(*prism_arrays(0.55, 0.42, 9, (240, 200, 90), (196, 130, 60))), "paper")
    if kind == "cash":
        return object_detail(make_model(*prism_arrays(0.42, 0.14, 6, (120, 200, 110), (60, 140, 70))), "paper", 6)
    if kind in weaponart.BOXES:                          # the weapon itself, barrel along +x (spun in the world, held by the avatar)
        return weapon_model(kind)
    if kind == "fuel":                                   # red jerry can
        return object_detail(make_model(*prism_arrays(0.45, 0.6, 4, (210, 40, 30), (150, 20, 20))), "plastic")
    return object_detail(make_model(*prism_arrays(0.32, 0.7, 8, (240, 240, 240), (190, 36, 30))), "ceramic")


# ------------------------------------------------------------------ sun state shared by the ground, road and building shaders
REFLECTION_TEX = None
SHADOW_TEX = None               # packed-depth texture of the sun's view (set by sunshadow.py); models made later bind it to map 3
_sun_shaders = []               # (shader, {uniform: location})
_sun_state = {"L": SUN.copy(), "vp": np.eye(4), "shd": (0.0, 1.0 / 2048, 0.0)}
_wet_state = {"info": (0.0, 0.0, 0.0, 0.0), "haze": (0.0, 0.0, 0.0, 0.0), "tune": (1.0, 1.0, 1.0), "view": (0.0, 30.0, 0.0), "skyZ": (0.36, 0.55, 0.82), "skyH": (0.76, 0.84, 0.92)}


def _wet_push(sh, loc):
    if loc.get("fireLights[0]", -1) >= 0:
        _put(sh, loc, "fireLights[0]", rl.SHADER_UNIFORM_VEC4, _wet_state.get("fires", (0.,)*16), 4)
    if loc.get("bounceSun",-1)>=0:
        sun = _sun_state["L"]
        _put(sh,loc,"bounceSun",rl.SHADER_UNIFORM_VEC4,
             [float(sun[0]),float(_sun_state["shd"][0]),float(sun[2]),_wet_state["info"][2] if _lamp_state["n"] else 0.])
    if loc.get("ambientTint",-1)>=0:
        _put(sh,loc,"ambientTint",rl.SHADER_UNIFORM_VEC3,list(_wet_state.get("ambient",(1.,1.,1.))))
    if loc.get("ridgeSun",-1)>=0:
        _put(sh,loc,"ridgeSun",rl.SHADER_UNIFORM_VEC4,_wet_state.get("ridgeSun",(0.,)*4))
    if loc.get("windowPhase",-1)>=0:
        _put(sh,loc,"windowPhase",rl.SHADER_UNIFORM_VEC2,_wet_state.get("windowPhase",(0.,0.)))
    if loc.get("cloudShape",-1)>=0:
        _put(sh,loc,"cloudShape",rl.SHADER_UNIFORM_VEC4,_wet_state.get("cloudShape",(1.,1.,.32,0.)))
    if loc.get("skyLayer",-1)>=0:
        _put(sh,loc,"skyLayer",rl.SHADER_UNIFORM_VEC4,list(_wet_state.get("layer",(0.,)*4)))
    if loc["wetInfo"] >= 0:
        _put(sh, loc, "wetInfo", rl.SHADER_UNIFORM_VEC4, [float(x) for x in _wet_state["info"]])
    if loc["hazeInfo"] >= 0:
        _put(sh, loc, "hazeInfo", rl.SHADER_UNIFORM_VEC4, [float(x) for x in _wet_state["haze"]])
    if loc.get("hazeTune", -1) >= 0:
        _put(sh, loc, "hazeTune", rl.SHADER_UNIFORM_VEC3, list(_wet_state.get("tune", (1.0, 1.0, 1.0))))
    for name, key in (("wetView", "view"), ("wetSkyZ", "skyZ"), ("wetSkyH", "skyH")):
        if loc[name] >= 0:
            _put(sh, loc, name, rl.SHADER_UNIFORM_VEC3, [float(x) for x in _wet_state[key]])


_lamp_state = {"n": 0, "pos": [], "k": 1.0, "tint": (1.0, 1.0, 1.0), "cars": [], "glint": 1.0, "ns": 0, "sa": [], "sb": [], "sc": [], "sr": [], "gi": (0.0, 0.0, 1.0, 0.0)}


def _put(sh, loc, name, kind, vals, count=1):
    """Set a uniform unless this shader already holds exactly these values (set_lamps, set_spots and set_lamp_grid push the same
    block two or three times a frame to every world shader)."""
    if loc.get(name, -1) < 0:
        return
    sent = loc.setdefault("_sent", {})
    if sent.get(name) == vals:
        return
    sent[name] = vals
    if _uniform_driver is not None:
        _uniform_driver.floats(sh,loc[name],vals,kind,count)
    else:
        rl.set_shader_value_v(sh, loc[name], ffi.new("float[]", vals), kind, count)


def _lamp_push(sh, loc):
    st = _lamp_state
    V4 = rl.SHADER_UNIFORM_VEC4
    if loc["lampInfo"] >= 0:
        _put(sh, loc, "lampInfo", V4, [float(st["n"]), st["k"], st["glint"], float(len(st["cars"]) // 8)])
        if st["cars"]:
            _put(sh, loc, "carL[0]", V4, st["cars"], len(st["cars"]) // 4)
        _put(sh, loc, "lampGridInfo", V4, list(st["gi"]))
        if st["n"]:
            _put(sh, loc, "lampP[0]", V4, st["pos"], st["n"])
            _put(sh, loc, "lampGain[0]", rl.SHADER_UNIFORM_FLOAT, st["gains"], st["n"])
    _put(sh, loc, "lampTint", rl.SHADER_UNIFORM_VEC3, list(st["tint"]))
    if loc.get("spotInfo", -1) >= 0:
        ns, samples = st["ns"], len(st["sr"])
        _put(sh, loc, "spotInfo", V4, [float(ns), samples / float(BEAM_RAYS), *st.get("slopes", (0.,0.))])
        if ns:
            for key, name in (("sa", "spotA[0]"), ("sb", "spotB[0]"), ("sc", "spotC[0]")):
                _put(sh, loc, name, V4, st[key], ns)
            if samples:
                _put(sh, loc, "spotR[0]", rl.SHADER_UNIFORM_FLOAT, st["sr"], samples)


def set_wet_glints(on):
    """Settings: mirror street lamps and car headlights in wet roads, puddles and the river (cheap analytic streaks)."""
    _lamp_state["glint"] = 1.0 if on else 0.0


BEAM_RAYS = 32                  # directions across a player beam (spotR in the shader)


def set_spots(spots):
    """Once a frame: up to 16 headlight spots [(x, y, z, length, dir_x, dir_z, half_width_per_length, intensity, (r, g, b) 0..1, reach, half_lamp_gap)] for the per-pixel beam light
    (gl3d.spotLight). Player spots with BEAM_RAYS reach samples come first. Traffic supplies an empty reach tuple."""
    spots = list(spots or ())[:16]
    st = _lamp_state
    st["ns"] = len(spots)
    st["slopes"] = tuple(float(spots[i][11]) if i < len(spots) and len(spots[i]) > 11 else 0. for i in range(2))
    st["sa"] = [float(v) for sp in spots for v in (sp[0], sp[1], sp[2], sp[3])]
    st["sb"] = [float(v) for sp in spots for v in (sp[4], sp[5], sp[6], sp[7])]
    st["sc"] = [float(v) for sp in spots for v in (sp[8][0], sp[8][1], sp[8][2], sp[10])]
    st["sr"] = [float(v) for sp in spots for v in sp[9]]
    for sh, loc in _sun_shaders:
        _lamp_push(sh, loc)


def set_lamps(lamps, k, tint, cars=(), gains=None):
    """Once a frame: up to 12 nearest street lamps [(x, y, z, reach)] for the per-pixel lamp light (none = day), intensity k, night tint rgb 0..1."""
    lamps = lamps[:16]
    _lamp_state["n"], _lamp_state["k"], _lamp_state["tint"] = len(lamps), float(k), tuple(float(t) for t in tint)
    _lamp_state["pos"] = [float(v) for l in lamps for v in l]
    _lamp_state["gains"] = gains if gains is not None else [1.] * len(lamps)
    # cars: up to 16 vehicle lamps (x, y, z, dir_x, dir_z, kind 1 = head / 0 = tail): two vec4 each (position+kind, heading)
    _lamp_state["cars"] = [float(v) for c in cars[:16] for v in (c[0], c[1], c[2], c[5], c[3], 0.0, c[4], 0.0)]
    for sh, loc in _sun_shaders:
        _lamp_push(sh, loc)


LAMP_GRID_TEX = None            # lampgrid.py's cells (float RGBA = 4 lamp ids), bound to map 6 of the world materials
LAMP_DATA_TEX = None            # one texel per lamp (x, y, z, reach), map 10 (7-9 are cube maps in raylib)
LAMPGRID_ON = os.environ.get("SK242_LAMPGRID") != "0"


def _lamp_textures():
    """Create the two float textures once (a fixed id, filled in place by set_lamp_grid, so models made earlier stay bound)."""
    global LAMP_GRID_TEX, LAMP_DATA_TEX
    if LAMP_GRID_TEX is None:
        import lampgrid
        for rows_, cols_, name in ((lampgrid.N, lampgrid.N * 2, "g"), (8, lampgrid.DATA_W, "d")):
            img = rl.gen_image_color(cols_, rows_, rl.BLACK)
            rl.image_format(img, rl.PIXELFORMAT_UNCOMPRESSED_R32G32B32A32)
            tex = rl.load_texture_from_image(img)
            rl.unload_image(img)
            rl.set_texture_filter(tex, rl.TEXTURE_FILTER_POINT)
            rl.set_texture_wrap(tex, rl.TEXTURE_WRAP_CLAMP)
            if name == "g":
                LAMP_GRID_TEX = tex
            else:
                LAMP_DATA_TEX = tex
    return LAMP_GRID_TEX, LAMP_DATA_TEX


def bind_lamp_maps(material):
    """World shaders read the lamp grid from material maps 6 and 10 (call next to the shadow-map binding)."""
    if REFLECTION_TEX is not None:
        material.maps[5].texture = REFLECTION_TEX
    if LAMPGRID_ON:
        g, d = _lamp_textures()
        material.maps[6].texture = g
        material.maps[10].texture = d


def update_lamp_data(data):
    rl.update_texture_rec(LAMP_DATA_TEX, rl.Rectangle(0, 0, data.shape[1], data.shape[0]), ffi.cast("void *", ffi.from_buffer("float[]", data)))


def set_lamp_grid(grid, data, origin, cell):
    """Upload the lamp grid built by lampgrid.build (None / empty = off: the shaders fall back to the nearest-16 uniform lamps)."""
    if grid is None or not LAMPGRID_ON:
        _lamp_state["gi"] = (0.0, 0.0, 1.0, 0.0)
    else:
        g, d = _lamp_textures()
        ga = np.ascontiguousarray(np.asarray(grid, np.float32).transpose(1, 0, 2))      # texture rows = z, two texels (8 lamp ids) per x column
        rl.update_texture(g, ffi.cast("void *", ffi.from_buffer("float[]", ga)))
        update_lamp_data(data)
        _lamp_state["gi"] = (float(origin[0]), float(origin[1]), 1.0 / cell, float(grid.shape[0]))
    for sh, loc in _sun_shaders:
        _lamp_push(sh, loc)


def weather_frame(cam_pos, wetness, rain, dark, t, sun=None, smog=0.0, hour=22.0, cloud=0.0, haze_k=1.0, haze_g=1.0, ambient_k=1.0, day=0, fires=()):
    """Push per-frame weather/wetness and isotropic 3D haze/smog uniforms to all world shaders."""
    sun = np.asarray(SUN if sun is None else sun, np.float64)
    elev = max(0.0, float(sun[1]))
    low = 1.0 - min(1.0, elev / 0.35)
    zen = _mix((0.36, 0.55, 0.82), (0.30, 0.33, 0.52), low)
    hor = _mix((0.76, 0.84, 0.92), (0.98, 0.62, 0.38), low)
    zen = _mix(zen, (0.03, 0.05, 0.10), dark)
    hor = _mix(hor, (0.10, 0.12, 0.18), dark)
    from sunshadow import sky_palette, sun_at
    solar, elevation = sun_at(hour, shadow=False)
    low_sun = max(0., min(1., (solar[1]+.23)/.175, (.35-solar[1])/.265))
    _wet_state["ridgeSun"] = (*solar, low_sun*low_sun*(3.-2.*low_sun)*(1.-.18*max(cloud,rain)))
    zen, hor, mist = sky_palette(elevation)
    smog = min(1., smog * 0.72 + mist * 0.36 * (1. - rain))
    wetness = max(wetness, .72*rain)
    if wetness > 0.0:
        # Overcast/rainy sky is cooler and more desaturated
        ov = min(1.0, wetness * 0.75 + rain * 0.25)
        zen = _mix(zen, _mix((0.38, 0.43, 0.50), (0.04, 0.06, 0.10), dark), ov * 0.65)
        hor = _mix(hor, _mix((0.58, 0.63, 0.68), (0.11, 0.14, 0.20), dark), ov * 0.65)
    haze_k = max(0.0, float(haze_k))
    haze_g = max(0.05, float(haze_g))
    ambient_k = max(0.0, float(ambient_k))
    _wet_state["info"] = (float(wetness), float(rain), float(dark), float(t))
    _wet_state["tune"] = (haze_k, haze_g, ambient_k)
    from lightmap import window_fraction, window_phase
    from sunshadow import cloud_pattern, sky_fill
    _wet_state["windowPhase"] = window_phase(hour, day)
    cover = float(max(cloud,rain))
    mean = sum(hor)/3.
    _wet_state["ambient"] = tuple(1.+(c-mean)*mist*(1.-.65*cover) for c in hor)
    _wet_state["cloudShape"] = cloud_pattern(t, cover)
    _wet_state["layer"] = (float(t),cover,float(1.-dark),max(1e-4,sky_fill(elevation,cover)*ambient_k))
    _wet_state["haze"] = (float(smog), float(rain), float(dark), window_fraction(hour))
    _wet_state["view"] = (float(cam_pos.x), float(cam_pos.y), float(cam_pos.z))
    _wet_state["fires"] = tuple(v for light in fires for v in light) + (0.,) * (16 - 4*len(fires))
    _wet_state["skyZ"] = zen
    _wet_state["skyH"] = hor
    for sh, loc in _sun_shaders:
        _wet_push(sh, loc)


def _sun_values():
    # Build these once for all materials receiving the same light.
    L = _sun_state["L"]
    H = L + np.array([0.0, 0.894, 0.447])
    k, texel, bias = _sun_state["shd"]
    return (L.tolist(), (H / np.linalg.norm(H)).tolist(), _sun_state.get("col", (1.0, .96, .88)),
            (k, texel, bias, _sun_state.get("farRadius", 0.)),
            [v for lamp in _sun_state.get("shadowLamps", ()) for v in lamp])


def _sun_push(sh, loc, values):
    L, H, color, shadow, lamps = values
    for name, v in (("SUNL", L), ("SUNH", H), ("SUNCOL", color)):
        _put(sh, loc, name, rl.SHADER_UNIFORM_VEC3, v)
    _put(sh, loc, "shd", rl.SHADER_UNIFORM_VEC4, shadow)
    _put(sh, loc, "moonFill", rl.SHADER_UNIFORM_FLOAT, [_sun_state.get("moon", 0.)])
    if "hall" in _sun_state:                                # set by gtchall.py
        _put(sh, loc, "hallRect[0]", rl.SHADER_UNIFORM_VEC4, _sun_state["hall"][0], 5)
        _put(sh, loc, "hallSide", rl.SHADER_UNIFORM_VEC4, _sun_state["hall"][1])
    if "mallGrid" in _sun_state:
        _put(sh, loc, "mallGrid", rl.SHADER_UNIFORM_VEC4, _sun_state["mallGrid"])
    limit = _sun_state.get("lightLimit", 16)
    if loc.get("shadowLightLimit", -1) >= 0 and loc.get("_limit") != limit:
        rl.set_shader_value(sh, loc["shadowLightLimit"], ffi.new("int[1]", [limit]), rl.SHADER_UNIFORM_INT)
        loc["_limit"] = limit
    if lamps:
        _put(sh, loc, "shadowLamps[0]", rl.SHADER_UNIFORM_VEC4, lamps, 16)
    # Atlas updates replace their matrices only when the corresponding tile changes.
    for name, key in (("nearVP", "nearVP"), ("farVP", "farVP"), ("lightVP", "vp")):
        matrix = _sun_state.get(key)
        if loc.get(name, -1) >= 0 and matrix is not None and loc.get("_"+name) is not matrix:
            rl.set_shader_value_matrix(sh, loc[name], rl.Matrix(*matrix.ravel().tolist()))
            loc["_"+name] = matrix


def _sun_register(sh):
    loc = {n: rl.get_shader_location(sh, n) for n in ("SUNL", "SUNH", "SUNCOL", "lightVP", "nearVP", "farVP", "shadowLightLimit", "shadowLamps[0]", "moonFill", "ridgeSun", "windowPhase", "skyLayer", "cloudShape", "ambientTint", "bounceSun", "reflectionEye", "skyPitch", "oldProbe", "probeCenter", "reflectionVP", "texture5", "shd", "texture3", "wetInfo", "hazeInfo", "hazeTune", "wetView", "wetSkyZ", "wetSkyH", "lampP[0]", "lampGain[0]", "lampInfo", "lampTint", "carL[0]", "spotInfo", "spotA[0]", "spotB[0]", "spotC[0]", "spotR[0]", "lampGridInfo", "texture6", "texture7")}
    loc.update({n: rl.get_shader_location(sh, n) for n in ("fireLights[0]", "hallRect[0]", "hallSide", "mallGrid")})
    if loc["texture3"] >= 0:
        rl.set_shader_value(sh, loc["texture3"], ffi.new("int *", 3), rl.SHADER_UNIFORM_INT)
    for nm, unit in (("texture5", 5), ("texture6", 6), ("texture7", 10)):
        if loc[nm] >= 0:
            rl.set_shader_value(sh, loc[nm], ffi.new("int *", unit), rl.SHADER_UNIFORM_INT)
    _sun_shaders.append((sh, loc))
    _sun_push(sh, loc, _sun_values())
    _wet_push(sh, loc)
    _lamp_push(sh, loc)


def set_sun(toward_sun, strength, light_vp, texel, bias, sun_col=None):
    """Move the sun: unit vector towards it, shadow strength 0..1, the shadow map's view-projection matrix (4x4, column vectors)."""
    _sun_state["L"] = np.asarray(toward_sun, np.float64)
    _sun_state["vp"] = light_vp
    _sun_state["shd"] = (float(strength), float(texel), float(bias))
    if sun_col is not None:
        _sun_state["col"] = tuple(float(x) for x in sun_col)
    values = _sun_values()
    for sh, loc in _sun_shaders:
        _sun_push(sh, loc, values)


# ------------------------------------------------------------------ ground detail (cheap: one shader, one 256² texture)
DETAIL_VS = """#version 330
in vec3 vertexPosition; in vec2 vertexTexCoord; in vec4 vertexColor;
uniform mat4 mvp, matProjection;
out vec2 fragTexCoord; out vec4 fragColor; out vec2 wpos; out vec3 wp;
void main(){ fragTexCoord = vertexTexCoord; fragColor = vertexColor; wpos = vertexPosition.xz; wp = vertexPosition;
             gl_Position = mvp * vec4(vertexPosition, 1.0);
             // Derive clip Z from the same eye depth as W. Independent world-space
             // dot products lose the separation of nearby planes far from the origin.
             if(matProjection[2][3]==-1.)
                 gl_Position.z = matProjection[3][2]-matProjection[2][2]*gl_Position.w;
}"""
BUMP_FN = "#define SK242_V2\n" + """
uniform float moonFill;
uniform vec3 SUNL;      // unit vector towards the sun (moves with the game clock, see set_sun)
uniform vec3 SUNH;      // half vector sun / camera (the camera looks down at ~63 deg)
uniform vec3 SUNCOL;    // sun colour temperature (deep orange-red at sunset to crisp white at midday)
uniform sampler2D texture3;     // sun shadow map: depth packed into red + green, seen from the sun
uniform sampler2D texture6;     // lamp grid (lampgrid.py): per cell the ids of the 8 lamps that matter most there (two texels per cell), -1 = none
uniform sampler2D texture7;     // lamp data: x, y, z, reach, one texel per lamp
uniform vec4 lampGridInfo;      // x, y = window origin (m), z = 1 / cell size, w = cells per side (0 = grid off)
uniform mat4 lightVP;
uniform vec4 shd;       // x = shadow strength (0 = off), y = texel size, z = depth bias, w = unused
uniform vec4 wetInfo;   // x = wetness (0..1), y = rain (0..1), z = dark (0..1), w = time
uniform vec4 hazeInfo;  // x = smog (0..3), y = rain haze (0..1), z = dark (0..1), w = unused
uniform vec3 hazeTune;  // x = haze strength (1), y = haze distance gamma (1), z = ambient multiplier (1)
uniform vec3 wetView;   // camera world position
uniform vec3 wetSkyZ;   // sky zenith colour
uniform vec3 wetSkyH;   // sky horizon colour
uniform float lampGain[16];
uniform vec4 lampP[16];  // nearest street lamps: xyz = bulb position, w = reach in metres
uniform vec4 lampInfo;   // x = lamp count (0 by day), y = intensity, z = reflections on (settings), w = car count
uniform vec4 carL[32];   // nearest lit vehicle lamps: [2i] = position (w = 1 head / 0 tail), [2i+1] = facing (x, 0, z)
uniform vec3 lampTint;   // the night tint that is multiplied over the frame: the lamps' light is divided by it so it survives the tint
uniform vec4 fireLights[4]; // xyz and radiant strength, strongest first, zero terminates
uniform vec4 spotInfo;   // x = spot count, y = number of leading spots with reach samples
uniform vec4 spotA[16];  // spot i: xyz = apex (20 cm behind the lamp), w = beam length in metres
uniform vec4 spotB[16];  // x, y = unit direction on the ground (x, z), z = half width / length, w = intensity
uniform vec4 spotC[16];  // rgb = colour (the lamp's temperature), w = half the gap between two lamps sharing this spot (0 = one lamp)
uniform float spotR[64]; // up to two player headlights, 32 samples each: how far the light gets past walls, cars, people and posts
#ifdef SK242_V2
bool headShadowed(int i);
float headVisibility(int i,float side,float height,float along);
#endif
// Only the player's beams use them. Traffic cones fade over their full length.
vec3 spotLight(vec3 p, vec3 n){
  vec3 acc = vec3(0.0);
  // Day and night. Share the local light pass so cars, people and buildings catch the flash too.
  for (int i = 0; i < 4; ++i) {
    vec4 fire = fireLights[i];
    if (fire.w <= 0.) break;
    vec3 d = fire.xyz - p;
    float d2 = dot(d,d);
    if (d2 > 400.) continue;
    vec3 L = d * inversesqrt(d2 + .001);
    float diffuse = .12 + .88 * max(dot(n,L),0.);
    float glint = max(0.,dot(reflect(-L,n),normalize(wetView-p)));
    float fall = fire.w * (1.-smoothstep(100.,400.,d2)) / (1. + .24*d2);
    vec3 hue = mix(vec3(1.,.31,.075),vec3(1.,.74,.39),smoothstep(2.,11.,fire.w));
    acc += hue * fall * (diffuse + wetInfo.x * 1.4 * pow(glint,18.));
  }
  int cnt = int(spotInfo.x);
  for (int i = 0; i < 16; i++) {
    if (i >= cnt) break;
    vec4 A = spotA[i], B = spotB[i];
    vec2 d = p.xz - A.xz;
    float al = dot(d, B.xy);
    if (al <= 0.05 || al >= A.w) continue;
    float side = d.x * B.y - d.y * B.x, gap = spotC[i].w, wid = al * B.z;
    if (abs(side) >= wid + gap) continue;
    float lim = A.w;
    // When the 3D shadow atlas covers this headlight, use its exact perspective depth map (headVisibility)
    // instead of the 1-frame-lagged 2D spotR wedges which would otherwise rotate gantry/tree/pole shadows with the car.
    bool atlasHead = false;
#ifdef SK242_V2
    atlasHead = headShadowed(i);
#endif
    if (!atlasHead && i < int(spotInfo.y)) {
      float u = (clamp(side / (wid + gap), -1.0, 1.0) * 0.5 + 0.5) * 31.0;
      int k = int(u);
      lim *= mix(spotR[i * 32 + k], spotR[i * 32 + min(k + 1, 31)], fract(u));
      if (al > lim + 0.15) continue;
    }
    float pitch = (p.y - A.y) / al - (i==0 ? spotInfo.z : i==1 ? spotInfo.w : 0.);
    float vf = (1.0 - smoothstep(0.12, 0.30, pitch)) * smoothstep(-0.9, -0.5, pitch);
    float c1 = cos(min(abs(side - gap) / wid, 1.0) * 1.5707963), c2 = cos(min(abs(side + gap) / wid, 1.0) * 1.5707963);
    float bell = gap > 0.0 ? c1 * c1 + c2 * c2 : 0.02 + 0.98 * c1 * c1;     // one cone per lamp
    float fall = pow(1.0 - al / A.w, 1.35);
    vec3 L = normalize(vec3(A.x - p.x, A.y - p.y, A.z - p.z));
    float ndl = 0.55 + 0.45 * clamp(dot(n, L) * 3.0, 0.0, 1.0);
    float edge = 1.0 - smoothstep(lim - 0.4, lim + 0.15, al);
#ifdef SK242_V2
    edge *= headVisibility(i,side,p.y-A.y,al);
#endif
    acc += spotC[i].rgb * (B.w * 2.6 * bell * fall * vf * ndl * edge * (1.0 + 1.2 * (1.0 - abs(n.y))));      // upright surfaces (facades, car sides, people) catch more of the beam
  }
  return acc / max(lampTint, vec3(0.06));
}
float lampKnee(float a){ return a / (1.0 + 0.4 * a); }          // soft shoulder: the middle under a lamp no longer blasts, the wide tail stays
#ifdef SK242_V2
float lampVisibility(vec3 p,vec3 bulb);
#endif
// Real street-lamp light: smooth distance falloff and Lambert per pixel, summed over the nearest lamps. Returns a multiplier-1 for the lit colour.
vec3 lampLight(vec3 p, vec3 n){
  float acc = 0.0;
  if (lampGridInfo.w > 0.5) {
    vec2 g = (p.xz - lampGridInfo.xy) * lampGridInfo.z;
    if (g.x >= 0.0 && g.y >= 0.0 && g.x < lampGridInfo.w && g.y < lampGridInfo.w) {
      vec4 ids0 = texelFetch(texture6, ivec2(int(g.x) * 2, int(g.y)), 0);
      vec4 ids1 = texelFetch(texture6, ivec2(int(g.x) * 2 + 1, int(g.y)), 0);
      for (int k = 0; k < 8; k++) {
        float id = k < 4 ? ids0[k & 3] : ids1[k & 3];
        if (id < -0.5) break;
        int ii = int(id + 0.5);
        vec4 L4 = texelFetch(texture7, ivec2(ii & 1023, ii >> 10), 0);
        vec3 d = L4.xyz - p;
        float d2 = dot(d, d), r = L4.w;
        // Negative radius packs sixteenth-metres and half the fade in its fraction.
        float gain = r < 0. ? 2.*fract(-r) : 1.;
        if(r < 0.) r = floor(-r)/16.;
        if (d2 >= r * r) continue;
        float f = 1.0 - d2 / (r * r);
#ifdef SK242_V2
        f *= sqrt(lampVisibility(p+n*0.04,L4.xyz));
#endif
        acc += gain * f * f * (0.2 + 0.8 * max(dot(n, d * inversesqrt(d2 + 0.01)), 0.0));
      }
      return vec3(1.0, 0.76, 0.42) * lampKnee(acc * lampInfo.y) / max(lampTint, vec3(0.06));
    }
  }
  int cnt = int(lampInfo.x);
  for (int i = 0; i < 16; i++) {
    if (i >= cnt) break;
    vec3 d = lampP[i].xyz - p;
    float d2 = dot(d, d), r = lampP[i].w;
    if (d2 >= r * r) continue;
    float f = 1.0 - d2 / (r * r);
#ifdef SK242_V2
    f *= sqrt(lampVisibility(p+n*0.04,lampP[i].xyz));
#endif
    acc += lampGain[i] * f * f * (0.2 + 0.8 * max(dot(n, d * inversesqrt(d2 + 0.01)), 0.0));
  }
  return vec3(1.0, 0.76, 0.42) * lampKnee(acc * lampInfo.y) / max(lampTint, vec3(0.06));
}
// Mirror streaks of the real lamps and headlights on a wet horizontal surface (analytic, no extra texture): the view ray's mirror direction is compared with the
// direction to the lamp; the streak is long along the line of sight and narrow sideways, and widens as the surface gets rougher/rippled.
vec3 lampGlint(vec3 p, vec3 R, float wide){
  vec3 acc = vec3(0.0);
  if (lampInfo.z < 0.5 || R.y < 0.02) return acc;
  vec3 hz = normalize(vec3(R.x, 0.0, R.z) + vec3(1e-4, 0.0, 0.0));
  vec3 lat = vec3(-hz.z, 0.0, hz.x);
  float sl = 0.016 + 0.05 * wide, sv = 0.06 + 0.16 * wide;
  int cnt = int(lampInfo.x);
  for (int i = 0; i < 16; i++) {
    if (i >= cnt) break;
    vec3 d = lampP[i].xyz - p;
    float L2 = dot(d, d); if (L2 > 2500.0) continue;
    vec3 e = d * inversesqrt(L2) - R;
    float g = exp(-(dot(e, lat) * dot(e, lat)) / (sl * sl) - (e.y * e.y) / (sv * sv));
#ifdef SK242_V2
    if(g>0.005) g*=lampVisibility(p,lampP[i].xyz);
#endif
    acc += vec3(1.0, 0.72, 0.4) * lampGain[i] * g * (1.0 - L2 / 2500.0) * 0.9;
  }
  int cc = int(lampInfo.w);
  for (int i = 0; i < 16; i++) {
    if (i >= cc) break;
    vec3 d = carL[2 * i].xyz - p;
    float L2 = dot(d, d); if (L2 > 6400.0) continue;
    vec3 dn = d * inversesqrt(L2);
    vec3 e = dn - R;
    float head = carL[2 * i].w;
    float face = smoothstep(-0.3, 0.6, dot(carL[2 * i + 1].xyz, -vec3(dn.x, 0.0, dn.z)));
    float g = exp(-(dot(e, lat) * dot(e, lat)) / (sl * sl * 1.4) - (e.y * e.y) / (sv * sv * 1.5));
    vec3 col = head > 0.5 ? vec3(1.0, 0.97, 0.88) * 0.9 : vec3(1.0, 0.10, 0.06) * 0.7;      // two white streaks per car (one per bike), two red at the back
    acc += col * g * face * (1.0 - L2 / 6400.0) * 0.65;                                      // 35% weaker than the first version
  }
  return acc * lampInfo.y * 0.7;
}
// The multiplier above can never lift dark asphalt past grey (dark albedo x light = dark). A real lit surface also shows the lamp's own
// colour: a soft additive hot spot under each lamp that peaks warm-white at the centre and falls off fast (cubic), so the pool saturates
// in the middle without a flat clipped plateau and without getting super bright.
vec3 lampPool(vec3 p, vec3 n, float rough){
  int cnt = int(lampInfo.x);
  if (cnt <= 0 || lampInfo.y <= 0.001) return vec3(0.0);
  float sp = 0.0;
  vec3 V = normalize(wetView - p);
  float gl = 0.25 + 0.75 * (1.0 - rough);
  float shininess = mix(14.0, 110.0, gl * gl);
  for (int i = 0; i < 16; i++) {
    if (i >= cnt) break;
    float gain = lampGain[i];
    if (gain <= 0.001) continue;
    vec3 d = lampP[i].xyz - p;
    float d2 = dot(d, d), r = lampP[i].w;
    if (d2 >= r * r) continue;
    float f = 1.0 - d2 / (r * r);
    vec3 L = d * inversesqrt(d2 + 0.01);
    float nh = max(dot(n, normalize(L + V)), 0.0);
    float s = gain * f * f * pow(nh, shininess) * gl;
    if (s <= 0.002) continue;
    sp += s * lampVisibility(p + n * 0.04, lampP[i].xyz);
  }
  return vec3(1.0, 0.86, 0.62) * (sp * 0.2) * lampInfo.y / max(lampTint, vec3(0.06));
}
vec3 geoN(vec3 p){ return normalize(cross(dFdx(p), dFdy(p))); }                           // faces the viewer for any visible surface
// bump from a height value that is already in a register: derivatives only, so it costs no texture fetches
vec3 bumpN(vec3 p, vec3 n, float h, float strength){
  vec3 dpx = dFdx(p), dpy = dFdy(p);
  vec3 r1 = cross(dpy, n), r2 = cross(n, dpx);
  float det = dot(dpx, r1);
  vec3 g = sign(det) * (dFdx(h) * r1 + dFdy(h) * r2);
  return normalize(abs(det) * n - strength * g);
}
// real-time sun shadow: 0 = lit ... shd.x = fully shadowed. Surfaces turned away from the sun keep their baked shading.
""" + renderer_v2.shader("shadows.glsl") + """
// How much of the sky's ambient light is left: half of it while the sun is low (long, dark shadows), three quarters at midday, all of it at night
// (where the night pass and the lamps take over).
float ambK(){
  float e = SUNL.y;
  float f = mix(1.0, 0.5, smoothstep(-0.12, 0.02, e));
  f = mix(f, 0.75, smoothstep(0.08, 0.8, e));
  float ak = hazeTune.y > 0.0 ? hazeTune.z : 1.0;
  return mix(f, 1.0, clamp(hazeInfo.z, 0.0, 1.0)) * ak;          // at night SUNL is the moon: the night pass decides, nothing changes
}
vec3 shade(vec3 c, float s){                                  // shadow = lit by sky only: cool blue, deepening to violet and darker as the sun sinks
  float low = clamp(1.0 - SUNL.y * 2.2, 0.0, 1.0) * (1.0 - 0.8 * hazeInfo.z);
  return c * mix(vec3(1.0), mix(vec3(0.52, 0.60, 0.75), vec3(0.38, 0.43, 0.68), low) * ambK(), s);
}
// golden-hour light: sun-facing, unshadowed surfaces take the sun's warm colour (sunrise and sunset), nothing at midday or night
vec3 golden(vec3 c, vec3 n, float s){
  float low = clamp(1.0 - SUNL.y * 2.2, 0.0, 1.0) * (1.0 - hazeInfo.z) * clamp(shd.x / 0.92, 0.0, 1.0);
  float k = low * clamp(dot(n, SUNL) * 1.2, 0.0, 1.0) * (1.0 - s / max(shd.x, 0.01));
  return c * mix(vec3(1.0), clamp(SUNCOL * 1.35, 0.0, 1.5), k * 0.75);
}
// rough: 0 = mirror (glass, wet water), 1 = chalk. Relights the baked colour for the bumped normal, adds hemisphere bounce & sun glint.
vec3 relight(vec3 c, vec3 n, vec3 nb, float rough, float k){
  float sk = clamp(shd.x / 0.92, 0.0, 1.0);                       // how much real sun there is: no relief relight or glint at night
  float d = 0.55 * (dot(nb, SUNL) - dot(n, SUNL)) * sk;
  c *= 1.0 + k * d / (0.52 + 0.55 * max(dot(n, SUNL), 0.0));
  float sm = 1.0 - rough;
  float spec = pow(max(dot(nb, SUNH), 0.0), mix(6.0, 120.0, sm * sm)) * sm * sm * 0.9 * sk;
  // Hemisphere sky/ground indirect fill + directional sun warmth (adapts smoothly to dusk/night)
  float darkK = hazeInfo.z;
  float hemi = nb.y * 0.5 + 0.5;
  vec3 skyAmb = mix(vec3(0.92, 0.99, 1.10), mix(wetSkyH * 1.15, vec3(0.76, 0.84, 1.08), darkK), clamp(darkK * 1.6, 0.0, 1.0));
  vec3 grdAmb = mix(vec3(0.76, 0.71, 0.64), vec3(0.62, 0.64, 0.72), darkK);
  vec3 ambTint = mix(grdAmb, skyAmb, hemi) * ambK();
  float wrapSun = clamp((dot(nb, SUNL) + 0.25) / 1.25, 0.0, 1.0);
  vec3 sunTint = mix(vec3(1.08, 1.03, 0.96), SUNCOL * 1.12, clamp(1.0 - SUNL.y * 1.4, 0.0, 0.75));
  c *= mix(ambTint * mix(0.90, 0.96, darkK), sunTint, wrapSun * 0.68 * sk * (1.0 - 0.75 * darkK));
  return c + SUNCOL * spec * k;
}
// Realistic 3-octave organic puddle noise (pure math, zero texture fetches).
// Returns vec2(halo, core): halo = damp dark rim around puddle, core = standing water surface.
float _pnHash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float _pnVal(vec2 p) {
  vec2 i = floor(p), f = fract(p);
  f = f * f * (3.0 - 2.0 * f);
  return mix(mix(_pnHash(i), _pnHash(i + vec2(1.0, 0.0)), f.x),
             mix(_pnHash(i + vec2(0.0, 1.0)), _pnHash(i + vec2(1.0, 1.0)), f.x), f.y);
}
vec2 puddleField(vec2 p, float wet, float scale, float bias, float thresh) {
  // Macro 1x1km regional density variation
  float macro = _pnVal(p * 0.0018 + vec2(3.7, -5.1)) * 0.65
              + _pnVal(p * 0.0062 + vec2(-8.3, 4.4)) * 0.35;
  // Connected low-frequency basins + multi-octave individual pockets + smooth per-basin depth stagger
  float basin = _pnVal(p * (scale * 0.42) + vec2(4.1, -7.3));
  float stagger = _pnVal(p * (scale * 0.58) + vec2(19.4, -13.7));
  float raw = _pnVal(p * scale) * 0.50
            + _pnVal(p * (scale * 2.3) + 11.3) * 0.30
            + _pnVal(p * (scale * 5.4) + 27.9) * 0.14
            + _pnVal(p * (scale * 12.0) + 51.2) * 0.06;
  // Deepest depressions nucleate crisp small puddles first, then expand one by one and merge across saddles.
  float pockets = smoothstep(0.18, 0.84, raw);
  float n = mix(pockets, basin, 0.32) + (stagger - 0.5) * 0.22 + bias;
  float w = pow(clamp(wet, 0.0, 1.0), 0.72);
  float t = (thresh + 0.17) - 0.40 * w + (0.5 - macro) * 0.12;
  float halo = smoothstep(t - 0.075, t + 0.015, n) * smoothstep(0.01, 0.06, wet);
  float core = smoothstep(t, t + 0.042, n) * smoothstep(0.02, 0.08, wet);
  return vec2(halo, core);
}
// Night colour for grass and leaves: the blue multiply tint of the night pass would turn them the same grey-blue as asphalt, so
// pre-compensate it (moonlit greens stay green and a little more saturated); k = how much of the pixel is vegetation.
vec3 nightGreen(vec3 c, float k) {
  float n = clamp(wetInfo.z, 0.0, 1.0) * clamp(k, 0.0, 1.0);
  if (n <= 0.001) return c;
  float l = dot(c, vec3(0.30, 0.59, 0.11));
  c = mix(vec3(l), c, 1.0 + 0.9 * n);
  return c * mix(vec3(1.0), vec3(1.55, 1.38, 0.82), 0.62 * n);
}
vec3 rainRippleN(vec3 n, vec2 p, float puddle) {
  if (wetInfo.y <= 0.01 || puddle <= 0.02) return n;
  vec2 acc = vec2(0.0);
  for (int k = 0; k < 2; k++) {
    // Rotate and scale each layer differently + random per-cell center jitter so ripples never look like a grid
    vec2 q = (k == 0) ? (p * 1.35) : (mat2(0.76, -0.65, 0.65, 0.76) * p * 1.95 + vec2(17.3, -9.1));
    vec2 cell = floor(q);
    float h1 = fract(sin(dot(cell, vec2(127.1, 311.7))) * 43758.5453);
    float h2 = fract(sin(dot(cell, vec2(269.5, 183.3))) * 43758.5453);
    float h3 = fract(sin(dot(cell, vec2(419.2, 371.9))) * 43758.5453);
    vec2 ctr = vec2(h1, h2) * 0.64 - 0.32;
    vec2 f = fract(q) - 0.5 - ctr;
    float ph = fract(wetInfo.w * (0.95 + 0.85 * h3) + h1 * 6.283 + h2 * 3.141);
    float maxR = 0.28 + 0.22 * h2;
    float r = length(f);
    float mask = (1.0 - smoothstep(maxR * 0.4, maxR, r)) * (1.0 - ph);
    float ring = sin((r - ph * maxR) * (34.0 + 18.0 * h3)) * exp(-abs(r - ph * maxR) * 15.0) * mask;
    acc += (f / (r + 0.001)) * ring;
  }
  return normalize(n + vec3(acc.x, 0.0, acc.y) * 0.95 * wetInfo.y * puddle);
}
"""
AIR_FN = renderer_v2.shader("air.glsl")
# The horizon spans tens of kilometres. Continue city fog with a soft distance
# limit so clear weather retains relief, even at the edge of the panorama.
HORIZON_FN = """
uniform vec4 ridgeSun; // true solar direction even when the shadow atlas follows the Moon
// Shared time-of-day mountain/ridge tint so 3D foothills (farview) and the 23 km panorama (selfie)
// respond identically to dawn, noon, golden hour, twilight, and moonlit/new-moon night.
vec3 horizonTint(vec3 c) {
    float el = asin(clamp(ridgeSun.y, -1.0, 1.0));
    float day = smoothstep(-0.10, 0.12, el);
    float twi = 1.0 - smoothstep(0.0, 0.31, abs(el + 0.02));
    vec3 nightCol = mix(vec3(.095,.13,.20), vec3(.22,.28,.42), moonFill);
    vec3 tint = mix(nightCol, vec3(1.), day);
    tint *= mix(vec3(1.), vec3(1.,.76,.62), twi*.48);
    return c * tint;
}
vec3 horizonAir(vec3 c, vec3 dir, float distanceM, vec3 normal) {
    float path = min(distanceM,1400.) + 2200.*(1.-exp(-max(0.,distanceM-1400.)/2200.));
    vec3 surf = c;
    float airShadow = 0.;
    // Shade mountain slopes BEFORE atmospheric scattering so the mountain base shares the exact
    // same valley haze as the far city and rises seamlessly out of it.
    if(ridgeSun.w>0.){
        float sunUp = smoothstep(-.05,.08,ridgeSun.y);
        float lit = sunUp*smoothstep(-.05,.50,dot(normal,ridgeSun.xyz));
        float back = smoothstep(-.45,.75,dot(dir,ridgeSun.xyz));
        vec3 coolShade = mix(vec3(.26,.30,.44),vec3(.46,.52,.66),smoothstep(-.12,.14,ridgeSun.y));
        vec3 warmLit = mix(vec3(1.04,.88,.76),vec3(1.18,.74,.48),smoothstep(.18,-.03,ridgeSun.y));
        vec3 lightMul = mix(coolShade,warmLit,lit);
        lightMul *= mix(1.,.65,back*(1.-lit));
        surf = mix(surf,surf*lightMul,ridgeSun.w);
        airShadow = back*(1.-lit)*ridgeSun.w*smoothstep(-.18,.00,dir.y)*.86;
    }
    if(moonFill>.001){
        float mlit = smoothstep(-.10,.65,dot(normal,SUNL));
        surf *= 1.+.52*moonFill*(.35+.65*mlit);
    }
    vec3 hazed = airAtShadowed(surf,path,wetView+dir*path,airShadow);
    float weather = clamp(hazeInfo.y + hazeInfo.x,0.,1.);
    float preserve = .16*smoothstep(1400.,4500.,distanceM)*(1.-weather);
    return mix(hazed,surf,preserve);
}
"""
BUMP_FN += renderer_v2.shader("surface.glsl") + renderer_v2.shader("reflection.glsl") + AIR_FN + """
vec3 rainHaze(vec3 c, float dist) { return airAt(c,dist,wp); }
"""
DETAIL_FS = """#version 330
in vec2 fragTexCoord; in vec4 fragColor; in vec2 wpos; in vec3 wp;
uniform sampler2D texture0; uniform sampler2D texture1; uniform sampler2D texture2; uniform vec4 colDiffuse; uniform float time;
out vec4 finalColor;
""" + BUMP_FN + renderer_v2.shader("river.glsl") + surfacepack.SHADER + """const vec3 WATER = vec3(0.337, 0.573, 0.776);
const vec3 GROUND = vec3(0.788, 0.769, 0.714);
float h21(vec2 p){ p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
const float SLAB = .010;
// Sawn slabs and pavers lie almost flush: rounded edges and a hair of difference in height, no ray needed. -> slope (xy), height (z)
vec3 slabEdge(vec2 grid, vec2 size){
  vec2 c = fract(grid) - 0.5, f = (0.5 - abs(c)) * size, tilt = vec2(h21(floor(grid) + 4.1), h21(floor(grid) + 8.7)) - 0.5;
  vec2 x = clamp((f - 0.004) / 0.022, 0.0, 1.0);
  return vec3((f.x < f.y ? vec2(-sign(c.x) * (1.0 - x.x), 0.0) : vec2(0.0, -sign(c.y) * (1.0 - x.y))) * step(0.004, min(f.x, f.y)) * SLAB / 0.011 + 0.02 * tilt, min(x.x, x.y));
}
// Keep the city-centre street finish across the whole map.
const float ROAD_WEAR_SCALE = 0.8;
vec3 wear(vec3 c, float road){
  if (road < 0.5) return c;
  float cr2 = texture(texture2, wpos / 3.1 + 0.37).r;
  c *= 1.0 - road * cr2 * 0.08 * ROAD_WEAR_SCALE;                                       // fine crazing
  float oilz = texture(texture1, wpos / 15.0 + 0.5).g, oilf = texture(texture1, wpos / 5.3).r;
  float oil = smoothstep(0.80, 0.88, oilz * 0.8 + oilf * 0.3);          // oil slicks: dark, with a faint rainbow sheen
  vec3 sheen = 0.5 + 0.5 * cos(6.2832 * (oilf * 2.0 + vec3(0.0, 0.33, 0.67)));
  c = mix(c, c * 0.55 + sheen * 0.05, road * oil * 0.75);
  vec2 cell = floor(wpos / 14.0);
  float h1 = h21(cell), h2 = h21(cell + 3.7), h3 = h21(cell + 8.1);
  {
    if (h1 < 0.8) {                                                                    // manhole cover: ring, disc, grating lines
      vec2 mc = (cell + 0.1 + 0.8 * vec2(h2, h3)) * 14.0;
      vec2 q = wpos - mc;
      float dm = length(q);
      float disc = 1.0 - smoothstep(0.40, 0.46, dm);
      float ring = smoothstep(0.34, 0.38, dm) * disc;
      float grate = 0.5 + 0.5 * sin(q.x * 38.0 + q.y * 5.0);
      c = mix(c, vec3(0.19, 0.18, 0.17) * (0.85 + 0.25 * grate), disc * 0.9);
      c = mix(c, vec3(0.34, 0.33, 0.31), ring * 0.7);
    }
  }
  return c;
}
void main(){
  vec4 base = texture(texture0, fragTexCoord) * colDiffuse * fragColor;
  vec4 w = texture(texture1, wpos / 53.0 + 0.31);                // large-scale warp + scale drift: the 3.5 m grain tile never lines up twice
  vec2 uv = wpos / (3.5 + 1.6 * w.b) + (w.gr - 0.5) * 1.3;
  vec4 d = texture(texture1, uv);
  d.a *= 0.9;
  float hl = texture(texture1, uv + vec2(0.45, 0.4) / 256.0).r - d.r;   // bump: height step towards the fixed sun (one fetch)
  float lit = clamp((0.8 + 7.0 * hl) * 1.25, 0.6, 1.25);
  float ground = 1.0 - smoothstep(0.05, 0.16, distance(base.rgb, GROUND));
  float grass = clamp((base.g - max(base.r, base.b)) * 8.0, 0.0, 1.0);
  // Probe both sides of the baked 4 px/m boundary. Only blend confirmed
  // meadow/soil pairs. Asphalt, paving and water keep the painted edge.
  float meadow = -1.0;
  vec3 meadowPaint = base.rgb;
#ifdef SK242_V2
  if (grass > 0.0 || ground > 0.0 || (base.g >= base.r && base.g > base.b + .045)) {
    vec2 stepUV = 4.0 / vec2(textureSize(texture0,0));
    float greens = 0., dirt = 0., best = 0.;
    for(int i=0;i<4;i++){
      vec2 offset = vec2((i&1)==0 ? -1. : 1., i<2 ? -1. : 1.);
      vec3 p = textureLod(texture0,fragTexCoord + stepUV*offset,1.5).rgb;
      float green = max(0.,p.g-max(p.r,p.b));
      greens += green;
      dirt += 1.-smoothstep(.035,.145,distance(p,GROUND));
      if(green>best){ best=green; meadowPaint=p; }
    }
    if(greens>.035 && dirt>.001){
      // A low mip measures area coverage continuously between the probes.
      vec3 delta = meadowPaint - GROUND;
      vec3 blurred = textureLod(texture0,fragTexCoord,2.7).rgb;
      float fraction = clamp(dot(blurred-GROUND,delta)/max(.001,dot(delta,delta)),0.,1.);
      float noise=.55*_pnVal(wpos*.91)+.30*_pnVal(wpos*3.1+7.3)+.15*_pnVal(wpos*9.7);
      meadow=smoothstep(.045,.955,fraction+(noise-.5)*1.15*fraction*(1.-fraction)*4.);
      grass=meadow;
      ground=1.-meadow;
    }
  }
#endif
  float k = max(max(ground, grass), 0.3);                          // roads keep a light asphalt grain
  if (generatedSurfaces != 0) k *= 0.45;
  vec3 baseAdj = meadow>=0. ? meadowPaint : base.rgb;
  // Natural Balkan meadow grass (replace neon cartoon lime with rich olive/meadow greens)
  if (grass > 0.01) {
    vec3 natGrass = vec3(baseAdj.r * 0.76 + 0.02, baseAdj.g * 0.74, baseAdj.b * 0.64);
    float dry = _pnVal(wpos * 0.018 + vec2(3.1, -4.7)) * 0.65 + _pnVal(wpos * 0.055) * 0.35;
    natGrass = mix(natGrass * vec3(0.86, 0.94, 0.80), natGrass * vec3(1.12, 1.00, 0.76), smoothstep(0.35, 0.78, dry));
    baseAdj = meadow>=0. ? natGrass : mix(baseAdj, natGrass, grass);
  }
  // Natural compacted Balkan soil/dirt (replace chalky peach beige with earthy warm loam/gravel)
  if (ground > 0.01) {
    float loam = _pnVal(wpos * 0.022 + vec2(-5.4, 8.2)) * 0.6 + _pnVal(wpos * 0.09) * 0.4;
    vec3 natDirt = mix(vec3(0.46, 0.41, 0.34), vec3(0.60, 0.54, 0.44), loam);
    baseAdj = meadow>=0. ? mix(baseAdj,mix(GROUND,natDirt,.88),ground) : mix(baseAdj, natDirt, ground * 0.88);
  }
  vec3 c = baseAdj * mix(1.0, lit * (0.88 + 0.24 * d.g), k);
  if (ground > 0.0) {                                              // dirt / ochre-green patches: only on bare ground (texture fetches skipped elsewhere)
    float big = texture(texture1, wpos / 41.0).b;                  // large patches of dirt / worn ground
    float big2 = w.b;                                              // the 53 m warp sample doubles as the second, incommensurate patch scale
    float macro = texture(texture1, mat2(0.6, 0.8, -0.8, 0.6) * wpos / 211.0 + 0.3).b;
    c = mix(c, c * vec3(0.93, 0.88, 0.8), ground * smoothstep(0.55, 0.8, big * 0.55 + big2 * 0.45) * 0.8);   // dirt patches
    c *= mix(vec3(1.0), mix(vec3(1.04, 0.98, 0.90), vec3(0.90, 0.93, 0.84), smoothstep(0.3, 0.7, macro)), ground * 0.42);
  }
  c = mix(c, c * vec3(0.8, 0.95, 0.75), grass * d.a * 0.6);                           // grass blades
  // Dual-octave macro terrain detail (22 m + 78 m rotated) that stays crisp at 30-400 m
  if (grass > 0.05 || ground > 0.05) {
    float m1 = _pnVal(wpos * 0.045 + vec2(1.7, -3.1));
    float m2 = _pnVal(mat2(0.8, -0.6, 0.6, 0.8) * wpos * 0.14 + vec2(9.2, 4.4));
    float m3 = _pnVal(wpos * 0.42 - vec2(4.1, 7.8));
    float macroMod = (m1 * 0.45 + m2 * 0.35 + m3 * 0.20) - 0.5;
    c *= 1.0 + macroMod * (0.34 * max(grass, ground));
    vec3 varTint = mix(vec3(0.92, 0.96, 0.88), vec3(1.08, 1.00, 0.88), m1);
    c *= mix(vec3(1.0), varTint, 0.55 * max(grass, ground));
  }
  float lum = dot(base.rgb, vec3(0.333));
  float grey = 1.0 - clamp((max(base.r, max(base.g, base.b)) - min(base.r, min(base.g, base.b))) * 9.0, 0.0, 1.0);
  float paved = grey * (1.0 - grass) * (1.0 - ground);                                 // asphalt and concrete: cracks and patches
  if (paved > 0.0) {
    vec4 cr = texture(texture2, wpos / 7.0);
    float crack = cr.r * smoothstep(0.45, 0.75, texture(texture1, wpos / 29.0).b + 0.25);   // cracks come in worn zones
    float asphalt = 1.0 - smoothstep(0.38, 0.52, lum);
    float wearK = mix(1.0, ROAD_WEAR_SCALE, asphalt);
    c *= 1.0 - wearK * paved * crack * (lum > 0.5 ? 0.35 : 0.55);
    c = mix(c, c * 0.82, wearK * paved * cr.g * 0.7);                            // tar patches / potholes
    float road = paved * asphalt;
    c = wear(c, road);
  }
  vec3 shAx = vec3(0.047, 0.133, 0.243) - WATER;                       // towards the bridge deck shadow baked onto the river (bake.py)
  float shK = clamp(dot(base.rgb - WATER, shAx) / dot(shAx, shAx), 0.0, 0.6);                      // shadowed water is still water
  float wet = 1.0 - smoothstep(0.04, 0.12, distance(base.rgb, WATER + shAx * shK));   // rivers / lakes: moving ripples
  vec4 material = vec4(0.5);
  float materialBump = 0.0;
  if (generatedSurfaces != 0) {
    float asphalt = grey * (1.0 - smoothstep(0.47, 0.59, lum));
    float paving = (1.0 - smoothstep(0.025, 0.085, distance(base.rgb, vec3(0.72, 0.70, 0.66)))) * (1.0 - ground);
    // Organic noise-warped grass-to-dirt edge blending (breaks up blurry 4 px/m chunk edges)
    float edgeN = (_pnVal(wpos * 0.48) * 0.62 + _pnVal(wpos * 1.65 + 7.3) * 0.38) - 0.5;
    float gDelta = (base.g - max(base.r, base.b)) + edgeN * 0.075;
    float plants = smoothstep(0.015, 0.085, gDelta);
    float soil = max(smoothstep(0.02, 0.14, 0.16 - distance(base.rgb, GROUND) + edgeN * 0.06),
                     smoothstep(0.04, 0.17, base.r - base.b) *
                     smoothstep(0.005, 0.09, base.r - base.g) *
                     smoothstep(0.025, 0.09, base.g - base.b));
    float transBand = meadow>=0. ? 0. : plants * (1.0 - plants) * 4.0;
    c = mix(c, c * mix(vec3(0.82, 0.77, 0.68), vec3(0.86, 0.94, 0.78), smoothstep(-0.15, 0.18, edgeN)), transBand * 0.65 * (1.0 - wet));
    float family = asphalt >= paving ? 0.0 : 1.0;
    float coverage = max(asphalt, paving);
    if (plants > coverage) { family = 2.0; coverage = plants; }
    if (soil > coverage) { family = 3.0; coverage = soil; }
    vec2 uvMaterial = wpos / 3.0;
    coverage *= 1.0 - wet;
    if (generatedSurfaces == 2 && wet > 0.5){
      family = 8.0;
      coverage = wet;
      uvMaterial = wpos / 4.0 + vec2(time * 0.017, time * 0.009);
    }
    vec2 dx=dFdx(uvMaterial), dy=dFdy(uvMaterial);
    if(meadow>=0.){ family=meadow>=.5 ? 2. : 3.; coverage=1.; }
    float finer = family==2. || family==3. ? 2. : 1.;          // blades and pebbles at their real size: 1.5 m a picture
    uvMaterial*=finer; dx*=finer; dy*=finer;
    material = surfaceSampleGrad(uvMaterial,wpos,family,coverage,dx,dy);
    materialBump = surfaceAmplitude(family);
    if(meadow>0. && meadow<1.){
      // Use the same weight for colour, relief, AO and the rain response.
      float other = 5.-family;
      float weight = min(meadow,1.-meadow);
      material = mix(material,surfaceSampleGrad(uvMaterial,wpos,other,1.,dx,dy),weight);
      materialBump = mix(materialBump,surfaceAmplitude(other),weight);
    }
    materialBump /= finer;
    if (generatedSurfaces == 1) c *= material.rgb * 2.0;
  }
  vec2 paver = vec2(0.0);
  {                                                                          // paving: real slabs with joints, plaza stone instead of noise
    float pav = (1.0 - smoothstep(0.025, 0.09, distance(base.rgb, vec3(0.72, 0.70, 0.66)))) * (1.0 - ground) * (1.0 - wet);
    if (pav > 0.01) {
      vec2 g = mat2(0.9988, 0.05, -0.05, 0.9988) * wpos / 0.75;
      vec2 fq = abs(fract(g) - 0.5);
      float near = 1.0 - smoothstep(18.0, 55.0, 1.0 / max(gl_FragCoord.w, 1e-4));
      float joint = smoothstep(0.455, 0.485, max(fq.x, fq.y));
      float slab = fract(sin(dot(floor(g), vec2(127.1, 311.7))) * 43758.5453);
      c *= 1.0 + (slab - 0.5) * 0.18 * pav;
      c *= 1.0 - joint * 0.34 * pav * near;
      paver = pav * (1.0 - smoothstep(0.02, 0.09, fwidth(wpos.x) + fwidth(wpos.y))) * slabEdge(g, vec2(0.75)).xy;
    }
  }
  float wh = 0.0;
  float rim = (1.0 - smoothstep(0.12, 0.45, distance(base.rgb, WATER))) * smoothstep(0.03, 0.10, base.b - base.r);     // where the map's blue runs out into the bank: wet stone
  c = mix(c, dot(c, vec3(0.40, 0.42, 0.18)) * vec3(0.74, 0.70, 0.60), rim);
  if (wet > 0.0) {
    vec3 waterCol = riverColor(wet, shK, wh);                                          // river.glsl
    c = mix(c, waterCol, smoothstep(0.15, 0.65, wet));
  }
  {
    float fadeb = 1.0 - smoothstep(40.0, 130.0, gl_FragCoord.z / gl_FragCoord.w);          // relief only up close
    vec3 n0 = geoN(wp);
    // Slope-dependent dry earth, gravel & stratified limestone exposure on hillsides and embankments
    float slope = 1.0 - clamp(n0.y, 0.0, 1.0);
    float slopeN = (_pnVal(wpos * 0.24) * 0.6 + _pnVal(wpos * 0.85 + 3.7) * 0.4) - 0.5;
    float screeMask = smoothstep(0.06, 0.24, slope + slopeN * 0.06) * (1.0 - wet) * (1.0 - paved);
    float rockMask  = smoothstep(0.18, 0.42, slope + slopeN * 0.08) * (1.0 - wet) * (1.0 - paved);
    if (screeMask > 0.01) {
      float strata = 0.85 + 0.28 * sin(wp.y * 3.8 + _pnVal(wpos * 0.5) * 4.2);
      float gritS = _pnVal(wpos * 2.1 + wp.y * 1.4);
      vec3 dryEarth = vec3(0.47, 0.41, 0.33) * (0.86 + 0.28 * gritS);
      vec3 limestone = vec3(0.52, 0.50, 0.46) * strata * (0.84 + 0.30 * gritS);
      c = mix(c, dryEarth, screeMask * 0.72);
      c = mix(c, limestone, rockMask * 0.82);
      materialBump *= 1.0 + rockMask * 1.8;
    }
    float hb = mix(d.r, wh, wet);
    float strg = mix(mix(0.10, 0.05, grass), 0.012, wet);
    if (generatedSurfaces != 0) strg *= mix(0.45, 1.0, wet);
    vec3 nb = bumpN(wp, n0, hb, strg * 1.25);
    nb = normalize(nb - vec3(paver.x, 0.0, paver.y));
    if (generatedSurfaces == 2){
      c *= mix(vec3(1.0), material.rgb * 2.0, 1.0 - wet);
      // Micro-relief normal boost + height-derived cavity AO + sunlit grazing grass sheen
      float aoScale = mix(1.0, 2.8, max(grass, ground));
      nb = surfaceNormal(wp, nb, material.a, materialBump * aoScale);
      float cavAO = mix(0.62, 1.18, smoothstep(0.14, 0.84, material.a));
      c *= mix(1.0, cavAO, max(grass, ground) * (1.0 - wet) * 0.92);
      if (grass > 0.05 && wet < 0.2) {
        vec3 Vg = normalize(wetView - wp);
        float graze = pow(1.0 - max(dot(n0, Vg), 0.0), 2.2);
        float backLit = pow(max(dot(-Vg, SUNL), 0.0), 2.2);
        float bladeTip = smoothstep(0.38, 0.86, material.a);
        vec3 fuzzCol = vec3(0.76, 0.80, 0.42) * SUNCOL;
        c += fuzzCol * grass * bladeTip * (0.24 * graze + 0.18 * backLit) * clamp(shd.x / 0.92, 0.0, 1.0);
      }
    }
    float rough = mix(mix(0.92, 0.97, grass), 0.86, paved);                                // grass / dirt chalky, asphalt a little tighter
    rough = mix(rough, 0.12, wet);                                                         // water: glossy
    float rainPuddle = 0.0;
    float sheenMask = 0.0;
    if (wetInfo.x > 0.005 && wet < 0.5) {
      // Grass: damp darker green + transparent shallow rainwater layer in low spots (grass visible underneath)
      c *= mix(1.0, 0.84, wetInfo.x * grass);
      // Independent puddle domains: paved roads, bare dirt, and grass (never crossing surface boundaries)
      vec2 pfP = puddleField(wpos, wetInfo.x, 0.16, (0.5 - d.r) * 0.14, 0.69) * paved;
      vec2 pfG = puddleField(wpos + vec2(-61.3, 37.9), wetInfo.x, 0.28, (0.5 - d.r) * 0.16, 0.74) * ground * (1.0 - grass);
      vec2 pfGr = puddleField(wpos + vec2(83.1, -47.5), wetInfo.x, 0.22, (0.5 - d.r) * 0.16, 0.71) * grass;
      float halo = max(pfP.x, pfG.x);
      rainPuddle = max(max(pfP.y, pfG.y), pfGr.y);
      c *= mix(1.0, 0.76, wetInfo.x * paved);
      c *= mix(1.0, 0.82, wetInfo.x * ground * (1.0 - grass));
      c *= 1.0 - 0.10 * halo - 0.10 * max(pfP.y, pfG.y) - 0.08 * pfGr.y;
      // Muddy brown tint in dirt puddles only (grass puddles stay transparent green)
      c = mix(c, c * vec3(0.68, 0.60, 0.50), pfG.y * 0.65);
      nb = mix(nb, rainRippleN(n0, wpos, rainPuddle), rainPuddle);
      rough = mix(rough, 0.26, wetInfo.x * max(paved, ground * 0.5));
      rough = mix(rough, 0.02, rainPuddle);
      sheenMask = max(max(paved, pfG.y * 0.75), pfGr.y * 0.58);
    }
    c = mix(groundLight(c,n0,nb,rough),c,wet);
    c = nightGreen(c, grass * (1.0 - wet));
    sheenMask=max(sheenMask,.83-.39*grass);
    c *= 1.0 + lampLight(wp, nb);
    { vec3 sl_ = spotLight(wp, nb); c = c * (1.0 + 0.9 * sl_) + sl_ * 0.38; }
    c += lampPool(wp, nb, rough);
    if (wetInfo.x > 0.005 && wet < 0.5 && (sheenMask > 0.05 || rainPuddle > 0.02)) {
      float wetFade = 1.0 - smoothstep(120.0, 280.0, gl_FragCoord.z / gl_FragCoord.w);
      c = wetSheen(c, wp, nb, rainPuddle, max(wetInfo.x * sheenMask, rainPuddle * 0.88), wetFade);
    }
  }
  c = rainHaze(c, length(wp - wetView));
  finalColor = vec4(c, base.a);
}"""
# the road / prop mesh (one material for both): only flat dark-grey surfaces get the road wear, walls and trees stay as baked
STREET_BASE = renderer_v2.shader("streets.glsl")
ROAD_WEAR = STREET_BASE + """
// The street here (roadwear.py): x = metres to the kerb, y = half the width, zw = across it, as cos and sin of twice the angle.
vec4 street(){
  float seen = 1.0 - smoothstep(280.0, 400.0, distance(wp, wetView));
  vec4 t = texture(texture0, wpos / 960.0);
  return mix(vec4(1.7, 5.0, 0.0, 0.0), vec4(t.xy * 16.0, t.zw * 2.0 - 1.0), seen);
}
// A dug-up trench closed by a hand crew: x = new asphalt, y = the tar poured along its rough edge.
vec2 repair(float px){
  vec2 cell = floor(wpos / 41.0);
  float roll = h21(cell + 11.3);
  vec2 centre = (cell + 0.5) * 41.0 + (vec2(h21(cell + 2.1), h21(cell + 5.9)) - 0.5) * 20.0, q = wpos - centre;
  roll /= ROAD_WEAR_SCALE;
  if (roll > 0.35 || dot(q, q) > 90.0) return vec2(0.0);
  vec2 twice = textureLod(texture0, centre / 960.0, 0.0).zw * 2.0 - 1.0;                             // (across the street, see street())
  float turn = 0.5 * atan(twice.y, twice.x + 1e-7) + (roll < 0.175 ? 0.0 : 1.5708) + (h21(cell + 7.7) - 0.5) * 0.12;
  q = mat2(cos(turn), -sin(turn), sin(turn), cos(turn)) * q;
  vec2 a = abs(q) - vec2(2.2 + 4.0 * h21(cell + 1.1), 0.55 + 0.5 * h21(cell + 4.4));
  float rough = (_pnVal(wpos * 1.1 + 2.0) - 0.5) * 0.50 + (_pnVal(wpos * 3.7 + 21.0) - 0.5) * 0.26 + (_pnVal(wpos * 13.0) - 0.5) * 0.11;
  float rim = length(max(a + 0.25, 0.0)) + min(max(a.x, a.y) + 0.25, 0.0) - 0.25 + rough;             // (rounded corners)
  float tar = 0.03 + 0.05 * _pnVal(wpos * 2.1 + 7.0);
  return vec2(1.0 - smoothstep(-0.015 - px, 0.015 + px, rim), 1.0 - smoothstep(tar, tar + 0.02 + px, abs(rim)));
}
// How weathered this spot is, 0..1 each: whole districts (x), stretches of a street (y), streaks drawn out by the traffic (z).
// The streaks are noise smeared along the street, so they follow its bends; on junctions they dissolve.
vec3 weathering(vec4 st, float px){
  vec2 p = mat2(0.80, 0.60, -0.60, 0.80) * wpos;
  float a = _pnVal(p / 290.0 + 4.7), b = _pnVal(p / 83.0 + vec2(a * 1.7, 9.1)), c = _pnVal(p / 31.0 + vec2(b, a) * 1.5);
  float turn = 0.5 * atan(st.w, st.z + 1e-5), wide = 0.0, thin = 0.0;
  vec2 along = vec2(-sin(turn), cos(turn)) * smoothstep(0.1, 0.5, length(st.zw));
  for (int i = -3; i <= 3; i++) wide += _pnVal((wpos + along * float(i) * 1.5) / 1.3 + 3.3) / 7.0;
  if (px < 0.5) for (int i = -3; i <= 3; i++) thin += _pnVal((wpos + along * float(i) * 0.42) / 0.34 + 8.1) / 7.0;
  else thin = 0.5;
  return vec3(smoothstep(0.22, 0.78, a * 0.5 + b * 0.5), smoothstep(0.2, 0.8, b * 0.35 + c * 0.65), smoothstep(0.28, 0.72, wide * 0.6 + thin * 0.4));
}
// Where the tyres run, 0..1: the street's width is shared out in lanes, each with two wheel paths.  y = the lane's rim, z = its middle.
vec3 lanes(vec4 st){
  float n = max(1.0, floor(st.y * 2.0 / 3.4 + 0.5)), w = st.y * 2.0 / n;
  float off = abs(fract(st.x / w) - 0.5) * w;                                                        // metres from the middle of the lane
  vec2 at = wpos / 960.0, e = vec2(5.0 / 960.0, 0.0);                                                 // where the street widens nobody keeps to a track
  float flare = length(vec2(textureLod(texture0, at + e, 0.0).g - textureLod(texture0, at - e, 0.0).g, textureLod(texture0, at + e.yx, 0.0).g - textureLod(texture0, at - e.yx, 0.0).g)) * 1.6;
  float sure = smoothstep(0.45, 0.85, length(st.zw)) * (1.0 - smoothstep(0.03, 0.14, flare)) * (1.0 - smoothstep(0.25, 0.48, abs(st.y * 2.0 / 3.4 - n)) * step(1.5, n));
  return vec3(1.0 - smoothstep(0.05, 0.70, abs(off - 0.80)), smoothstep(0.60, 1.0, off / (w * 0.5)), 1.0 - smoothstep(0.1, 0.45, off)) * sure;
}
// Sun-bleached asphalt: silt in the gutter, a film of dust thinning out towards the lanes, tyres that sweep and polish their paths.
vec3 dusty(vec3 c, vec4 st, float wetK, vec3 age, vec3 lane){
  float fine = _pnVal(wpos * 6.1) * 0.6 + _pnVal(wpos * 19.0) * 0.4;
  c = binder(c, age.xy);
  c *= 0.96 + 0.08 * age.z;
  c *= 1.0 - lane.x * (0.02 + 0.09 * age.z + 0.05 * age.y) - lane.z * 0.05 * age.z;                                 // rubber, and oil dripped between the wheels
  float reach = clamp(st.y * (0.10 + 0.08 * age.x + 0.14 * age.y), 0.35, 2.0);
  float drift = 1.0 - smoothstep(0.25 * reach, reach, st.x + (age.z - 0.5) * 0.55 * reach + (fine - 0.5) * 0.25);
  float film = exp(-st.x / (st.y * 0.30 + 0.2)) * (0.38 + 0.22 * age.y + 0.16 * age.z);
  float left = lane.y * (0.02 + 0.15 * age.z * (0.4 + 0.6 * age.y));                                        // what the tyres leave between the lanes
  float dust = clamp(max(drift * (0.50 + 0.22 * age.z + 0.30 * fine), film + left) * (1.0 - 0.30 * lane.x), 0.0, 0.85);
  return mix(c, mix(vec3(0.655, 0.615, 0.540), vec3(0.36, 0.325, 0.27), wetK), dust * ROAD_WEAR_SCALE * (1.0 - 0.35 * wetK));
}
// How much of a road marking is gone: rubbed off in patches, most under the wheels, and split by fine cracks.
float paintLoss(float crack, vec3 age, float tyre){
  vec2 at = mat2(0.83, 0.56, -0.56, 0.83) * wpos + 0.12 * vec2(_pnVal(wpos * 7.0), _pnVal(wpos * 7.0 + 40.0));      // (warped: no grid shows)
  float chips = _pnVal(at * 5.3 + 2.0) * 0.36 + _pnVal(at * 15.0) * 0.32 + _pnVal(at * 43.0) * 0.32;
  float worn = 0.10 + 0.20 * age.x + 0.18 * age.y + 0.14 * age.z + 0.12 * tyre;
  float soft = 0.035 + clamp(fwidth(wpos.x) + fwidth(wpos.y), 0.0, 0.3);
  float split = smoothstep(0.25, 0.6, texture(texture2, wpos / 1.9 + 0.13).r) * (1.0 - smoothstep(0.03, 0.12, fwidth(wpos.x) + fwidth(wpos.y)));
  return clamp(max(1.0 - smoothstep(worn - soft, worn + soft, chips), max(split * (0.4 + 0.5 * age.y), crack * 0.8)), 0.0, 1.0);
}
"""
RUNOFF = """
// Rainwater on the move (runoff.py).  runoffMap: x = metres to the edge, yz = velocity.  poolMap: x = how full the pools are,
// y = how much water runs, zw = the same a step earlier.  poolState: 0 none of it known, else 1 + how far between the two steps.
uniform sampler2D runoffMap, poolMap;
uniform float poolState;
vec3 noiseD(vec2 p){                                                       // value noise with its gradient in yz
  vec2 i = floor(p), f = fract(p), u = f * f * (3.0 - 2.0 * f), du = 6.0 * f * (1.0 - f);
  float a = _pnHash(i), b = _pnHash(i + vec2(1.0, 0.0)), c = _pnHash(i + vec2(0.0, 1.0)), d = _pnHash(i + vec2(1.0, 1.0));
  float k = a - b - c + d;
  return vec3(a + (b - a) * u.x + (c - a) * u.y + k * u.x * u.y, du * (vec2(b - a, c - a) + k * u.yx));
}
// -> how much of the ground the running water hides (x), crests of its ripples (y), tilt of its surface (zw).  stone: height of the cobble here, relief: how clearly they stand up
vec4 runningWater(vec4 run, float much, float px, float stone, float relief){
  float speed = length(run.yz), wide = mix(0.20, 1.25, much) * (0.75 + 0.5 * _pnVal(wpos * 0.45));
  float deep = 1.0 - run.x / wide, clear = 1.0 - smoothstep(0.035, 0.14, px);
  if (much < 0.015 || (deep < -0.5 && clear <= 0.0)) return vec4(0.0);
  float h = 0.5; vec2 tilt = vec2(0.0);
  if (clear > 0.0) {                                                       // streaks drawn out along the current; two copies take turns so they never stretch
    vec2 dir = run.yz / max(speed, 1e-3);
    vec3 sum = vec3(0.0);
    for (int k = 0; k < 2; k++) {
      float turn = fract(wetInfo.w / 1.1 + 0.5 * float(k)), share = 1.0 - abs(2.0 * turn - 1.0);
      vec2 at = wpos - run.yz * 1.1 * (turn - 0.5) + float(k) * 17.3;
      vec3 n = noiseD(at / 0.31) * vec3(0.35, vec2(0.35 / 0.31));
      for (int i = -2; i <= 2; i++) n += noiseD((at + dir * float(i) * 0.085) / 0.075) * vec3(0.13, vec2(0.13 / 0.075));
      sum += share * n;
    }
    h = clamp(0.5 + (sum.x - 0.5) * 2.0 * clear, 0.0, 1.0);
    tilt = sum.yz * clear * (0.020 + 0.045 * smoothstep(0.1, 1.5, speed));
  }
  float stream = smoothstep(0.0, 0.25, deep + (h - 0.5) * 1.1) * smoothstep(0.015, 0.10, much);
  float veins = smoothstep(0.52, 0.72, h) * 0.75 * smoothstep(0.02, 0.12, much) * clear;                    // on its way to the side
  float cover = max(stream, veins);
  float level = max(clamp(deep, 0.0, 1.0) * (0.45 + 0.75 * much), 0.34 * smoothstep(0.015, 0.12, much)) + (h - 0.5) * 0.25;
  cover = mix(cover, smoothstep(-0.10, 0.10, level - stone), relief);      // among cobbles it finds its way round the stones
  return vec4(cover, cover * smoothstep(0.58, 0.88, h) * smoothstep(0.1, 1.2, speed), tilt);
}
"""
SOLID_FS = DETAIL_FS[:DETAIL_FS.index("void main(){")] + PAVER_GAPS + STONE_RELIEF + ROAD_WEAR + RUNOFF + """void main(){
  vec4 base = colDiffuse * fragColor;                              // (texture0 holds the shape of the street)
  float paint = step(distance(base.rgb, vec3(236.0, 233.0, 216.0) / 255.0), 0.006);          // road_candidate.PAINT, laid over asphalt
  // A pixel's world-space footprint controls the handover, independently
  // of whether the detailed chunk or the street stream owns the surface.
  vec3 area = cross(dFdx(wp), dFdy(wp));
  vec3 nrm = normalize(area);
  float footprint = sqrt(length(area));
  float dist = length(wp - wetView);
  float filtered = 0.;
  vec4 average = vec4(0.);
  if (footprint > .16 && dist > 85. && abs(nrm.y) > .92 && fragTexCoord.y < 42.) {
    vec3 rgb = base.rgb * 255.;
    vec2 delta = abs(rgb.rb - rgb.g * vec2(57.,66.) / 61.);
    bool tar = rgb.g > 30. && rgb.g < 70. && max(delta.x,delta.y) < 2.1;
    bool lawn = distance(rgb,vec3(94.,146.,72.)) < .5 || distance(rgb,vec3(109.,135.,80.)) < .5;
    if (tar || lawn || paint > .5) {
      // Preserve the near water film throughout its reflection range.
      filtered = smoothstep(.16,.42,footprint) * smoothstep(85.,165.,dist);
      if (wetInfo.x > .005) filtered *= smoothstep(180.,280.,1./gl_FragCoord.w);
      average = streetAverage(base.rgb,footprint);
      if (filtered >= 1.) {
        vec3 n = nrm.y < 0. ? -nrm : nrm;
        finalColor = vec4(rainHaze(streetLight(average.rgb,n,n,average.a),dist),base.a);
        return;
      }
    }
  }
  base.rgb = mix(base.rgb, vec3(57.0, 61.0, 66.0) / 255.0, paint);
  float aged = 0.0, lost = 0.0;
  float upkeep = 0.0;
  float laid = step(49.5, fragTexCoord.y) * step(fragTexCoord.x, -0.5);       // the stone of the squares (paving.py), alpha = its bearing
  vec2 slabPos = wpos, slabSize = vec2(0.95, 0.62);
  float old = 0.0, flagged = 0.0, bazaar = 0.0;                                        // lanes of the Old Bazaar (tools/centar_lanes.py): cobbles, warm flagstones
  float relief = 0.0; vec4 stone = vec4(wpos, 1.0, 0.0); vec2 slope = vec2(0.0);    // how clearly the stones stand up, see stoneTrace
  if (laid > 0.5) {
    float turn = fragColor.a * 3.14159265;
    if (fragColor.b > fragColor.r) { old = 1.0; base.rgb = base.bgr; }
    flagged = (1.0 - old) * step(0.11, fragColor.r - fragColor.b);
    bazaar = max(max(old, flagged), step(min(distance(base.rgb, vec3(190.0, 182.0, 166.0) / 255.0), distance(base.rgb, vec3(140.0, 133.0, 121.0) / 255.0)), 0.006));
    flagWarp = flagged * 0.04 * (vec2(_pnVal(wpos * 1.3), _pnVal(wpos * 1.3 + 9.0)) - 0.5) * 2.0;
    worn = max(old, flagged) * smoothstep(0.42, 0.66, _pnVal(wpos * 0.085 + 31.0) * 0.65 + _pnVal(wpos * 0.31 + 7.0) * 0.35);
    relief = max(old, flagged) * (1.0 - smoothstep(0.05, 0.30, fwidth(wpos.x) + fwidth(wpos.y)));
    if (relief > 0.0) stone = stoneTrace(wpos, old > 0.5 ? -1.0 : turn, (old > 0.5 ? COBBLE : FLAG) * relief, normalize(wetView - wp), slope);
    slabPos = flagGrid(stone.xy, turn);
    base.a = colDiffuse.a;
  }
  bool coping = fragTexCoord.y >= 41.99 && fragTexCoord.y <= 43.01;  // the edging of planted medians (medians.py), 19 cm wide
  if (coping || (fragTexCoord.y > 49.5 && laid < 0.5)) {                            // paving (pathwear.py): wear, 50 + metres to the edge
    float approach = 0.0;
    aged = coping ? smoothstep(0.35, 0.70, _pnVal(wpos * 0.09)) : fragTexCoord.x;
    if (!coping) {
      float centre = 1.0 - smoothstep(120.0, 850.0, length(wpos - vec2(286.65, 152.30)));
      approach = smoothstep(1.0, 1.6, (1.0 - fragColor.a) * (255.0 / 127.0));
      upkeep = max(0.6 * centre, clamp((1.0 - fragColor.a) * (255.0 / 127.0), 0.0, 1.0));
      aged *= (1.0 - 0.14 * upkeep) * (1.0 - 0.65 * approach);
      base.a = colDiffuse.a;
    }
    float n = _pnVal(wpos * 2.7) * 0.6 + _pnVal(wpos * 8.3) * 0.4;
    float rimAt = coping ? 0.12 + (fragTexCoord.y - 42.0) * 0.19 : fragTexCoord.y - 50.0;
    lost = smoothstep(0.0, 0.07, 0.30 * aged + 0.02 - rimAt + (n - 0.5) * 0.45);
    vec2 slabAt = wpos / vec2(0.95, 0.62);                          // the slabs drawn below: some are gone
    vec2 rim = 0.5 - abs(fract(slabAt) - 0.5);
    float gone = coping ? 0.0 : step(h21(floor(slabAt) + 5.1), (aged - 0.6) * 0.2);
    lost = max(lost, gone * smoothstep(0.02, 0.07, min(rim.x, rim.y) + (n - 0.5) * 0.12));
    vec2 gap = coping ? vec2(0.0) : paverGap(slabAt, aged, n - 0.5);
    gap.x *= 1.0 - approach;
    lost *= 1.0 - approach;
    lost = max(lost, gap.x * (1.0 - gap.y));
    float plants = smoothstep(0.42, 0.62, _pnVal(wpos * 1.4 + 4.0) * 0.7 + n * 0.3);
    base.rgb = mix(base.rgb, mix(vec3(0.42, 0.36, 0.27), vec3(0.48, 0.62, 0.36), plants), lost);
    base.rgb *= 1.0 - 1.4 * lost * (1.0 - lost);
    base.rgb = mix(base.rgb, vec3(0.27, 0.27, 0.275), gap.x * gap.y) * (1.0 - 1.6 * gap.y * gap.x * (1.0 - gap.x));
    lost *= 1.0 - gap.x * gap.y;
  }
  vec3 c = base.rgb;
  float lum = dot(c, vec3(0.333));
  float grey = 1.0 - clamp((max(c.r, max(c.g, c.b)) - min(c.r, min(c.g, c.b))) * 9.0, 0.0, 1.0);
  float road = grey * (1.0 - smoothstep(0.38, 0.52, lum)) * step(0.92, abs(nrm.y)) * (1.0 - laid);
  float crack = texture(texture2, wpos / 7.0).r * smoothstep(0.45, 0.75, texture(texture1, wpos / 29.0).b + 0.25);
  vec4 st = street();
  float inside = st.x, px = fwidth(wpos.x) + fwidth(wpos.y);
  vec3 age = road > 0.5 ? weathering(st, px) : vec3(0.0), lane = lanes(st);
  if (road > 0.5) c = dusty(c, st, wetInfo.x, age, lane);
  c *= 1.0 - road * crack * 0.3 * ROAD_WEAR_SCALE;
  c = wear(c, road);
  vec2 mended = road > 0.5 ? repair(px) : vec2(0.0);
  float tamped = _pnVal(wpos * 2.3 + 14.0) * 0.6 + _pnVal(wpos * 11.0) * 0.4;                  // newer than the street: no cracks, little dust
  c = mix(c, vec3(0.262, 0.262, 0.264) * (0.90 + 0.20 * tamped) + 0.05 * age.x * age.y, mended.x);
  c = mix(c, vec3(0.165, 0.163, 0.165), mended.y * (0.35 + 0.45 * tamped));
  if (paint > 0.5) {
    float grime = _pnVal(wpos * 1.3 + 5.0) * 0.6 + _pnVal(wpos * 9.0) * 0.4;
    float intact = (0.95 - 0.22 * age.x - 0.12 * age.y) * (1.0 - paintLoss(crack, age, lane.x));
    // A formerly half-visible stripe now retains 54-66% across neighbourhoods.
    float zone = smoothstep(0.18, 0.82, _pnVal(wpos / 360.0 + vec2(17.3, 9.6)));
    float remaining = mix(0.54, 0.66, zone);
    float paintAlpha = 1.0 - (1.0 - intact) * ROAD_WEAR_SCALE * (2.0 * (1.0 - remaining));
    c = mix(c, lanePaint(grime), paintAlpha * (1.0 - max(mended.x, mended.y)));         // the digging took the paint too
  }
  float flatSurface = step(0.92, abs(nrm.y));
  float sw = smoothstep(0.53, 0.60, lum) * (1.0 - smoothstep(0.78, 0.83, lum))
             * (1.0 - smoothstep(0.06, 0.14, max(c.r, max(c.g, c.b)) - min(c.r, min(c.g, c.b))))
             * flatSurface * (1.0 - road);                        // warm pale concrete: sidewalks, islands and ramps
  sw = max(sw, laid * flatSurface);
  float grass = smoothstep(0.05, 0.105, base.g - max(base.r, base.b)) * flatSurface;
  if (grass > 0.01) c = mix(c, verge(c), grass);
  vec4 grain = texture(texture1, wpos / 2.3);
  float detailStrength = generatedSurfaces == 0 ? 1.0 : 0.65;
  c *= 1.0 + detailStrength * ((0.24 * road + 0.34 * grass) * (grain.r - 0.5) - 0.14 * grass * grain.a);
  if (sw > 0.0) {
    vec2 sp = slabPos / slabSize;
    vec2 cell = floor(sp);
    float tone = h21(cell + 3.7);
    vec2 f = abs(fract(sp) - 0.5);
    float fw = fwidth(wpos.x) + fwidth(wpos.y);
    float seam = smoothstep(0.455, 0.485, max(f.x, f.y)) * (1.0 - smoothstep(0.05, 0.2, fw));
    if (old > 0.5) {                                                          // cobbles: cells round scattered points, dark earth between them
      vec2 q = stone.xy / 0.52, id = floor(q), fr = q - id;
      float d1 = 9.0, d2 = 9.0;
      for (int i = -1; i <= 1; i++) for (int j = -1; j <= 1; j++) {
        vec2 o = vec2(i, j), c0 = id + o;
        float d = distance(o + 0.12 + 0.76 * vec2(h21(c0 + 5.7), h21(c0 + 11.3)), fr);
        if (d < d1) { d2 = d1; d1 = d; cell = c0; } else d2 = min(d2, d);
      }
      tone = h21(cell + 3.7);
      seam = (1.0 - smoothstep(0.03, 0.14, d2 - d1)) * (1.0 - smoothstep(0.08, 0.3, fw));
    }
    float grit = texture(texture1, wpos / 1.7).r - 0.5;
    float stain = smoothstep(0.55, 0.8, texture(texture1, wpos / 23.0).b);
    c *= 1.0 + sw * detailStrength * ((tone - 0.5) * mix(0.09, 0.3, max(old, flagged)) + grit * 0.1 - stain * 0.07 - seam * mix(0.16, 0.42, max(old, flagged * 0.6)));
    c *= mix(vec3(1.0), mix(vec3(1.06, 1.0, 0.9), vec3(0.94, 0.97, 1.02), h21(cell + 1.3)), max(old, flagged));
    c = mix(c, vec3(0.30, 0.36, 0.17), sw * seam * smoothstep(0.25, 0.9, aged) * 0.4);          // moss in the joints
  }
  // Dust catches in slab joints and along the verge. Busier walks keep a lighter film.
  if (fragTexCoord.y > 49.5 && sw > .01) {
    float fleck = _pnVal(wpos * 23.)*.45 + _pnVal(wpos * 6.)*.55;
    float drift = _pnVal(wpos * .84 + 2.8)*.55 + _pnVal(wpos * 2.2)*.25 + fleck*.2;
    float lip = 1. - smoothstep(0., .38 + drift*.7, fragTexCoord.y - 50.);
    vec2 jointDist = (.5 - abs(fract(slabPos / slabSize) - .5)) * slabSize;
    float joint = 1. - smoothstep(0., .028 + .08*drift, min(jointDist.x, jointDist.y));
    float amount = clamp(.05 + .46*lip + .36*joint + .18*aged + 1.65*(drift-.48) + .5*(fleck-.5), 0., .92);
    vec3 dust = mix(vec3(.39,.30,.21), vec3(.75,.655,.495), fleck);
    c = mix(c, dust, amount * sw * (1.-lost) * (1.-.7*laid) * mix(1.08, .84, upkeep) * (1.-wetInfo.x*.55));
  }
  // Use the same street bearing on the stone cap and its sloping face.
  // Snap to eight axes so slight changes in the distance field cannot stretch the joints.
  bool cap = distance(fragColor.rgb, vec3(200.,194.,178.) / 255.) < .005;
  bool face = abs(nrm.y) > .2 && flatSurface < .5 && lum >= .30 && inside <= .4
              && distance(fragColor.rgb / fragColor.r, vec3(1.,148./154.,136./154.)) < .025;
  if (cap || face) {
    float angle = round(atan(st.w, st.z + 1e-6) * 1.27323954) * .39269908;
    vec2 across = vec2(cos(angle), sin(angle));
    float u = dot(wpos, vec2(-across.y, across.x)) * 2.;
    float stone = h21(vec2(floor(u), floor(dot(wpos, across) * .25)));
    float d = .5 * min(fract(u), 1. - fract(u));
    float grit = _pnVal(wpos * 36.);
    float chip = smoothstep(.86, .98, stone) * smoothstep(.36, .76, grit);
    float gap = .004 + .002 * grit + .021 * chip;
    float aa = max(.001, px * .32);
    float joint = 1. - smoothstep(gap - aa, gap + aa, d);
    float bevel = 1. - smoothstep(gap, gap + .008 + aa, d);
    float closeUp = 1. - smoothstep(.012, .055, px);
    c = mix(c, vec3(.54,.51,.46), .24);
    c *= (.92 + .16 * grit) * mix(1., .94 + .12 * stone + .09 * bevel - .55 * joint - .16 * chip, closeUp);
  }
  vec4 material = vec4(0.5);
  float materialBump = 0.0;
  if (generatedSurfaces != 0) {
    float family = road >= sw ? 0.0 : 1.0;
    float weight = max(road, sw);
    vec2 uv = wpos / (road >= sw ? 1.7 : 1.0);
    if (grass > weight) {
      family = 2.0;
      weight = grass;
      uv = wpos / 2.7;
    }
    if (laid > 0.5) {                                            // sawn slabs: grain only, no setts of the paving pictures
      family = generatedSurfaces == 2 ? 23.0 : 4.0;
      weight *= 0.45;
      uv = wpos / 1.7;
    }
    if (lost > 0.5) {
      family = grass > 0.5 ? 2.0 : 3.0;
      weight = lost;
      uv = wpos / 1.5;
    }
    if (generatedSurfaces == 2 && weight < 0.20){
      float leafy = smoothstep(0.045, 0.14, base.g - max(base.r, base.b));
      float bark = smoothstep(0.04, 0.14, base.r - base.b) *
                   smoothstep(0.02, 0.16, lum) * (1.0 - smoothstep(0.45, 0.65, lum));
      float upright = 1.0 - smoothstep(0.60, 0.95, abs(nrm.y));
      family = leafy > 0.25 ? 10.0 : (bark > 0.23 ? 9.0 : (lum > 0.45 ? 23.0 : 7.0));
      weight = max(leafy, upright * max(bark, 0.36)) * (1.0 - smoothstep(0.68, 0.85, lum));
      uv = surfaceProjection(wp, nrm) / (family >= 23.0 ? 2.4 : 1.2);
    }
    material = relief > 0.0 ? surfaceSampleGrad(stone.xy / 1.7, stone.xy, family, weight, dFdx(wpos) / 1.7, dFdy(wpos) / 1.7)
                            : surfaceSample(uv, wpos, family, weight);
    materialBump = surfaceAmplitude(family);
    if (max(road, sw) > 0.5) materialBump *= mix(road > 0.5 ? 0.30 : 0.6, 0.16, wetInfo.x);         // fine grain; water fills it
    c *= mix(vec3(0.5), material.rgb, road > 0.5 ? 0.6 : 1.0) * 2.0;
  }
  {
    float fadeb = 1.0 - smoothstep(35.0, 110.0, gl_FragCoord.z / gl_FragCoord.w);
    // Median coping: shallow longitudinal grooves, a worn lip and joints between cast blocks.
    if (fragTexCoord.y >= 41.99 && fragTexCoord.y <= 43.01 && sw > .1) {
      float u = fragTexCoord.x, v = fragTexCoord.y - 42.0;
      float joint = smoothstep(.474, .496, abs(fract(u / 1.15) - .5));
      float rib = smoothstep(.31, .48, abs(fract(v * 5.0) - .5));
      float lip = smoothstep(.36, .50, abs(v - .5));
      float close = 1.0 - smoothstep(.09, .42, fwidth(v));
      c *= 1.0 + fadeb * (.19 * (grain.r - .5) - .42 * joint + close * (.16 * lip - .19 * rib));
    }
    float sat = max(c.r, max(c.g, c.b)) - min(c.r, min(c.g, c.b));
    float flat_ = step(0.92, abs(nrm.y));
    float hb = texture(texture1, (flat_ > 0.5 ? wpos : vec2(wp.x + wp.z, wp.y)) / 1.3).r + 0.6 * texture(texture2, wpos / 7.0).r * road * (1.0 - mended.x) + 0.5 * mended.x;   // grain, cracks sunk in
    float strg = road > 0.5 ? 0.15 : (sw > 0.5 ? 0.1 : 0.0);
    strg *= (generatedSurfaces != 0 ? 0.45 : 1.0) * mix(0.45, 0.10, wetInfo.x);
    vec3 nb = bumpN(wp, nrm, hb, strg);
    if (generatedSurfaces == 2) nb = surfaceNormal(wp, nb, material.a, materialBump);
    if (relief > 0.0) {
      nb = normalize(nb - relief * vec3(slope.x, 0.0, slope.y));
      float low = 1.0 - smoothstep(0.0, 0.55, stone.z);                                      // earth and moss at the bottom of the joints
      c = mix(c, mix(vec3(0.20, 0.185, 0.145), vec3(0.44, 0.375, 0.28) * (0.75 + 0.8 * stone.z / 0.3), pit) * (0.8 + 0.4 * grain.r), mix(0.75, 0.95, pit) * low * relief);
      c *= mix(1.0, mix(0.55 + 0.45 * smoothstep(0.0, 0.9, stone.z), 0.9, pit) * (1.0 - 0.45 * stone.w * (1.0 - wetInfo.z)), relief);
    }
    if (sw > 0.5 && !coping && relief < 1.0) {                                              // every other slab and paver
      vec3 cut = slabEdge(slabPos / slabSize, slabSize);
      float a = laid * fragColor.a * 3.14159265;
      cut.xy = vec2(cut.x * cos(a) - cut.y * sin(a), cut.x * sin(a) + cut.y * cos(a));
      float near = (1.0 - relief) * (1.0 - lost) * (1.0 - old) * (1.0 - smoothstep(0.02, 0.09, px));
      nb = normalize(nb - near * vec3(cut.x, 0.0, cut.y));
      c *= 1.0 - 0.30 * near * (1.0 - cut.z);
    }
    if (bazaar > 0.5) {                                                                      // years of feet, oil, tea and rain; the dirt stays along the joints, the shop fronts and in the gutter
      float fleck = _pnVal(wpos * 5.3) * 0.6 + _pnVal(wpos * 17.0) * 0.4;
      float film = smoothstep(0.32, 0.80, _pnVal(wpos * 0.42 + 3.0) * 0.45 + _pnVal(wpos * 1.7) * 0.30 + fleck * 0.25);
      float rim = max(1.0 - smoothstep(0.55, 0.98, stone.z), 1.0 - max(old, flagged));
      c *= mix(vec3(1.0), vec3(0.60, 0.55, 0.47), clamp(film * (0.35 + 0.35 * worn) + rim * (0.25 + 0.35 * fleck), 0.0, 0.85));
      c *= 1.0 - 0.30 * smoothstep(0.73, 0.86, _pnVal(wpos * 1.6 + 57.0) * 0.75 + fleck * 0.25);
      c = mix(c, vec3(0.47, 0.41, 0.31) * (0.7 + 0.5 * fleck), 0.35 * worn * smoothstep(0.40, 0.75, fleck));
    }
    float rough = mix(0.62, 0.9, flat_);                                                     // poles, signs, car bodies of the mesh: semi-gloss; ground-level slabs: matt
    rough = mix(rough, 0.95, max(max(road, sw), grass));                                      // road, pavement and grass: matt
    rough = mix(rough, 0.3, (1.0 - road) * (1.0 - sw) * (1.0 - flat_));                  // upright props (signs, billboards, lamp poles): smooth painted metal, no relief
    float rainPuddle = 0.0; vec4 flow = vec4(0.0);
    float sheenMask = 0.0;
    if (wetInfo.x > 0.005) {
      // Grass medians/parks: damp darker green + transparent shallow rainwater layer on top of grass
      c *= mix(1.0, 0.84, wetInfo.x * grass);
      // Strictly separate puddle domains: asphalt roads, raised sidewalks/islands, and grass (never crossing curbs!)
      // Asphalt puddles concentrate more along road edges/gutters; sidewalks & islands stay much sparser.
      float edgeBias = (1.0 - smoothstep(0.15, 1.1, inside)) * 0.20 * (0.45 + 0.55 * _pnVal(wpos * 0.08 + 5.3));
      float asphaltBias = crack * 0.14 + (0.5 - grain.r) * 0.13 + edgeBias;
      vec4 run = vec4(0.0), water = vec4(0.0);
      float full = wetInfo.x, known = 0.0;                                                    // how full the pools are: worked out near the view, the same everywhere beyond
      if (poolState > 0.0 && max(road, laid) > 0.5) {
        run = texture(runoffMap, wpos / 960.0);
        vec2 off = abs(wpos - wetView.xz);
        known = smoothstep(-0.3, 0.1, run.x) * (1.0 - smoothstep(85.0, 110.0, max(off.x, off.y)));
        vec4 two = texture(poolMap, wpos / 256.0);
        water.xy = mix(two.zw, two.xy, poolState - 1.0);
        full = mix(full, water.x * min(1.0, wetInfo.x * 4.0), known);
      }
      vec2 pfR = puddleField(wpos, full, 0.15, asphaltBias, 0.70) * road;
      vec2 pfS = puddleField(wpos + vec2(43.7, 91.3), full, 0.36, (0.5 - grain.r) * 0.12, 0.82) * sw;
      vec2 pfGr = puddleField(wpos + vec2(83.1, -47.5), wetInfo.x, 0.24, (0.5 - grain.r) * 0.16, 0.71) * grass;
      float halo = max(pfR.x, pfS.x);
      rainPuddle = max(max(pfR.y, pfS.y), pfGr.y);
      c *= mix(1.0, 0.74, wetInfo.x * road);
      c *= mix(1.0, 0.84, wetInfo.x * sw);
      c *= 1.0 - 0.10 * halo - 0.10 * max(pfR.y, pfS.y) - 0.08 * pfGr.y;
      nb = mix(nb, rainRippleN(nrm, wpos, rainPuddle), rainPuddle);
      if (known > 0.0) {
        flow = runningWater(run, water.y * known, px, stone.z, relief);
        c = mix(c, c * vec3(0.66, 0.68, 0.67) + vec3(0.020, 0.021, 0.019), flow.x);                    // a little silt in it
        nb = normalize(mix(nb, normalize(nrm - vec3(flow.z, 0.0, flow.w)), flow.x));
        rainPuddle = max(rainPuddle, flow.x * 0.8);
      }
      float wetSurf = max(road, sw);
      rough = mix(rough, 0.26, wetInfo.x * wetSurf);
      rough = mix(rough, 0.02, rainPuddle);
      // Lane paint / zebras keep crisp visibility under a thin wet film; grass puddles stay transparent reflective water
      float paint = flat_ * (1.0 - road) * (1.0 - sw) * (1.0 - grass);
      sheenMask = max(max(max(road, sw * 0.75), paint * 0.30), pfGr.y * 0.58);
    }
    if (filtered > 0.) {
      c = mix(c,average.rgb,filtered);
      rough = mix(rough,average.a,filtered);
      nb = normalize(mix(nb,nrm,filtered));
    }
    c = streetLight(c,nrm,nb,rough);
    sheenMask=max(sheenMask,.86-.38*grass);
    if (wetInfo.x > 0.005 && (sheenMask > 0.05 || rainPuddle > 0.02)) {
      float wetFade = 1.0 - smoothstep(120.0, 280.0, gl_FragCoord.z / gl_FragCoord.w);
      // The film lies flat over the grain: mirrored rays that dip below the horizon would pepper the street with black.
      vec3 film = normalize(mix(nb, nrm, 0.85 * max(road, sw) * (1.0 - rainPuddle)));
      c = wetSheen(c, wp, film, rainPuddle, max(wetInfo.x * sheenMask, rainPuddle * 0.88), wetFade);
      c = mix(c, wetSkyH * 1.08 + 0.02, flow.y * 0.55 * wetFade);                                            // crests of the running water catch the sky
    }
  }
  c = rainHaze(c, length(wp - wetView));
  finalColor = vec4(c, base.a);
}"""
# facades and roofs: physically-based opening + facade shader
_BUILD_HEADER = """#version 330
in vec2 fragTexCoord; in vec4 fragColor; in vec2 wpos; in vec3 wp;
uniform sampler2D texture0; uniform sampler2D texture1; uniform vec4 colDiffuse; uniform vec4 colSpecular;
layout(location=0) out vec4 finalColor;
layout(location=1) out vec4 facadeSample;
""" + BUMP_FN + surfacepack.SHADER
BUILD_FS = _BUILD_HEADER + _LOD_FS + renderer_v2.shader("opening.glsl") + renderer_v2.shader("facade.glsl")
_bld = None


def building_detail():
    global _bld
    if _bld is None:
        d = ground_detail()
        _bld = False
        if d is not None:
            try:
                sh = rl.load_shader_from_memory(DETAIL_VS, BUILD_FS)
                if sh.id and sh.id != rl.rl_get_shader_id_default():
                    _sun_register(sh)
                    surfacepack.register(sh)
                    sh.locs[rl.SHADER_LOC_COLOR_SPECULAR] = rl.get_shader_location(sh, "colSpecular")
                    _bld = (sh, d[1])
            except Exception as e:  # noqa: BLE001
                print(f"[gfx] building detail off: {e}")
    return _bld or None


# Atlas rows for the baked facade and roof materials. A value of 255 skips glass and trim.
_BUILD_SURFACE_FAMILIES = (4, 7, 6, 255, 1, 4, 255, 5, 1, 1, 4, 5, 4, 1, 1, 5, 7, 255, 255, 255)
_EXPANDED_BUILD_FAMILIES = (4, 7, 6, 255, 23, 4, 255, 5, 23, 23, 4, 5, 4, 23, 12, 5, 7, 7, 7, 22)


BRICK_MATS = (7, 15)                 # tools/build_world.py MAT_BRICK and the photo facades' "brkw": they keep the full bump


def apply_building_detail(model, material):
    d = building_detail()
    if d is not None and model is not None:
        model.materials[0].shader = d[0]
        model.materials[0].maps[1].texture = d[1]
        model.materials[0].maps[rl.MATERIAL_MAP_SPECULAR].color = rl.Color(
            _BUILD_SURFACE_FAMILIES[material], _EXPANDED_BUILD_FAMILIES[material], 255 if material in BRICK_MATS else 0, 255)
        if SHADOW_TEX is not None:
            model.materials[0].maps[3].texture = SHADOW_TEX
        bind_lamp_maps(model.materials[0])


# ------------------------------------------------------------------ runtime trees (src/treegen.py): leaf sprites + wind
# One shader for trunk, limbs and sprites: vertex alpha carries the wind (bit 7 = sprite, low 7 bits = sway weight, see treegen.tree_mesh),
# the fragment shader cuts the sprite texture's alpha out and lights it like every other prop (sun + shadow map).
TREE_VS = """#version 330
in vec3 vertexPosition; in vec2 vertexTexCoord; in vec4 vertexColor;
uniform mat4 mvp; uniform mat4 matModel; uniform float time; uniform float sway;      // metres the top of a tall tree swings
""" + wind.GLSL + """out float localHeight;
out vec2 fragTexCoord; out vec4 fragColor; out vec2 wpos; out vec3 wp;
flat out float leafCard;
void main(){
  fragTexCoord = vertexTexCoord; fragColor = vec4(vertexColor.rgb, 1.0);
  float a = vertexColor.a * 255.0; float leaf = step(127.5, a); float w = (a - 128.0 * leaf) / 127.0;
  leafCard = leaf;
  vec3 p = vertexPosition;
  wp = (matModel * vec4(p, 1.0)).xyz;
  vec4 air = windAt(wp.xz, time);
  float ph = wp.x * 0.11 + wp.z * 0.09;                                        // neighbours are a little out of step
  float swing = sin(time * 1.7 + ph) + 0.45 * sin(time * 2.9 + ph * 1.7);
  vec2 bend = (1.3 * air.xy + swing * vec2(0.6 * air.z - 0.2 * air.w, 0.6 * air.w + 0.2 * air.z)) * (w * sway);   // leans with the gust, swings on it
  p += vec3(bend.x, 0.0, bend.y) * mat3(matModel);
  float f1 = sin(time * 5.1 + p.x * 3.7 + p.z * 2.9 + p.y * 3.3), f2 = sin(time * 4.3 + p.x * 2.3 - p.z * 3.1);
  p += vec3(f1, 0.4 * f1, f2) * (leaf * w * 0.12 * sway * dot(air.zw, vec2(0.8, 0.6)));   // the leaves flutter
  localHeight = vertexPosition.y;
  wpos = wp.xz;
  gl_Position = mvp * vec4(p, 1.0); }"""

PLANT_ATLAS = """
// Keep both trilinear levels inside the plant's tile, including oblique cards.
vec3 plantSample(vec2 uv, vec2 size, float tile, float row, float maxLevel){
    vec2 p = uv*size;
    float footprint = max(length(dFdx(p)),length(dFdy(p)));
    float level = clamp(log2(max(footprint,1.)),0.,maxLevel);
    vec2 start = vec2(0.,row);
    vec2 origin = start + floor((p-start)/tile)*tile;
    float inset = exp2(level);
    return vec3(clamp(p,origin+inset,origin+tile-inset)/size,level);
}
"""


def tree_view_glsl():
    import treegen
    return PLANT_ATLAS + f"""
vec3 treeSample(vec2 uv, vec2 size){{
    float row = {treegen.CAPTURE_START*treegen.ATLAS_N}.;
    bool capture = uv.y*size.y >= row;
    return plantSample(uv,size,capture ? {treegen.CAPTURE_N}. : {treegen.ATLAS_N}.,
                       capture ? row : 0.,capture ? 5. : 6.);
}}
""" + """
bool edgeOnTree(vec2 uv, vec3 normal, vec3 eye){
    if(uv.y < CAPTURE_V) return false;
    float facing = abs(dot(normal.xz, normalize(eye.xz+vec2(.00001))));
    float grain = fract(52.9829189*fract(dot(floor(gl_FragCoord.yx),vec2(.06711056,.00583715))));
    return grain >= smoothstep(.30,.70,facing);
}
""".replace("CAPTURE_V", str(treegen.capture_uv(0, 0)[1]))


TREE_FS = DETAIL_FS[:DETAIL_FS.index("void main(){")] + tree_view_glsl() + _LOD_FS + """uniform float cut;       // leaves higher than this (model space) are gone: a tree shedding from the top down
flat in float leafCard;
uniform float treeFade;
in float localHeight;
float _treeH21(vec2 p){ p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
float _treeVn(vec2 p){
  vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
  return mix(mix(_treeH21(i), _treeH21(i + vec2(1.0, 0.0)), f.x),
             mix(_treeH21(i + vec2(0.0, 1.0)), _treeH21(i + vec2(1.0, 1.0)), f.x), f.y);
}
float _treeDapple(vec3 p, vec3 L){
  vec3 u = normalize(cross(L, vec3(0.0, 1.0, 0.0)) + vec3(1e-4, 0.0, 0.0));
  vec3 v = cross(L, u);
  vec2 sp = vec2(dot(p, u), dot(p, v));
  return smoothstep(0.28, 0.72, _treeVn(sp * 1.4) * 0.65 + _treeVn(sp * 3.6 + vec2(4.2, 1.7)) * 0.35);
}
void main(){
  vec3 sampleAt = treeSample(fragTexCoord,vec2(textureSize(texture0,0)));
  vec4 base = textureLod(texture0,sampleAt.xy,sampleAt.z);
  if (base.a < 0.42) discard;
  if (cut < 1e7) {
    // Organic noisy clump dissolution instead of a hard horizontal razor cut
    float clump = (_treeVn(wp.xz * 0.72 + vec2(localHeight * 0.35)) - 0.5) * 2.6;
    if (localHeight + clump > cut) discard;
  }
  vec3 dpdx = dFdx(wp), dpdy = dFdy(wp);
  vec3 nrm = normalize(cross(dpdx, dpdy) + vec3(0.0, 1e-5, 0.0));
  if (nrm.y < 0.0) nrm = -nrm;
  vec3 eyeVec = normalize(wetView - wp);
  if (leafCard > .5 && edgeOnTree(fragTexCoord, nrm, wetView - wp)) discard;
  // Cull extreme edge-on leaf frond slivers up close so cards never read as flat paper strips.
  float grazing = abs(dot(nrm, eyeVec));
  if (leafCard > 0.5 && fragTexCoord.y < WHOLE_PLANT_V && grazing < 0.20) discard;
  // Light whole plants independently of the orientation of their card planes.
  if (leafCard > 0.5 && fragTexCoord.y >= WHOLE_PLANT_V) nrm = vec3(0, 1, 0);

  vec3 c = base.rgb * colDiffuse.rgb * fragColor.rgb;
  vec4 pbr = textureLod(texture1,sampleAt.xy,sampleAt.z);
  float leafTrans = leafCard > 0.5 ? pbr.b : 0.0;
  float microAO = leafCard > 0.5 ? mix(0.66, 1.04, pbr.a) : 1.0;

  if (leafCard > 0.5 && fragTexCoord.y < WHOLE_PLANT_V) {
    vec2 mn = pbr.rg * 2.0 - 1.0;
    vec2 duvdx = dFdx(fragTexCoord), duvdy = dFdy(fragTexCoord);
    vec3 T = normalize(dpdx * duvdy.y - dpdy * duvdx.y + vec3(1e-5, 0.0, 0.0));
    vec3 B = normalize(cross(nrm, T));
    nrm = normalize(nrm + (T * mn.x + B * mn.y) * 0.48);
    c *= microAO;
  }

  if (generatedSurfaces == 2){
    bool foliage = leafCard > 0.5 || fragColor.g > fragColor.r;
    bool grate = !foliage && nrm.y > 0.72 && (abs(fragColor.r - fragColor.b) < 0.08);
    float family = foliage ? 10.0 : (grate ? 1.0 : 9.0);
    vec2 uv = surfaceProjection(wp, nrm) / (foliage ? 0.8 : (grate ? 1.8 : 1.35));
    float strength = leafCard > 0.5 ? 0.0 : (foliage ? 0.38 : (grate ? 0.45 : 0.78));
    vec4 detail = surfaceSample(uv, wpos, family, strength);
    vec3 bumped = surfaceNormal(wp, nrm, detail.a, surfaceAmplitude(family));
    c = relight(c * detail.rgb * 2.0, nrm, bumped, 0.9, 0.72);
    if (!foliage && !grate) {
      float moss = smoothstep(0.15, 0.72, nrm.y * 0.5 + 0.35 - dot(nrm, SUNL) * 0.35)
                 * smoothstep(0.48, 0.78, _treeVn(wp.xz * 2.2 + wp.y * 1.1))
                 * smoothstep(4.5, 0.3, localHeight);
      c = mix(c, c * vec3(0.74, 0.96, 0.58), moss * 0.45);
    }
    c = nightGreen(c, foliage ? 1.0 : 0.0);
  }
  lodClip(wp);
  if (treeFade != 0.0){
    float grain = fract(52.9829189*fract(dot(floor(gl_FragCoord.xy),vec2(.06711056,.00583715))));
    if ((treeFade > 0.) == (grain >= abs(treeFade))) discard;
  }
  float occ = sunShadow(wp, nrm);
  float dap = mix(0.74, 1.06, _treeDapple(wp, SUNL));
  float dayK = 1.0 - wetInfo.z;
  if (leafCard > 0.5 || fragColor.g > fragColor.r) {
    float back = pow(max(0.0, dot(normalize(wp - wetView), SUNL)), 2.6);
    float ndv = clamp(abs(dot(nrm, eyeVec)), 0.0, 1.0);
    float fres = pow(1.0 - ndv, 4.0) * smoothstep(0.20, 0.44, grazing);
    vec3 H = normalize(SUNL + eyeVec);
    float spec = pow(max(dot(nrm, H), 0.0), 28.0) * max(0.0, dot(nrm, SUNL)) * (1.0 - occ);
    float tMask = leafCard > 0.5 ? max(0.25, leafTrans) : 0.5;
    c *= vec3(0.98, 0.96, 0.96);
    c += (c * vec3(0.45, 0.58, 0.12) + vec3(0.05, 0.08, 0.01)) * back * tMask * dayK;
    c += wetSkyH * (fres * 0.11 * tMask * dayK) + SUNCOL * (spec * 0.12 * tMask * dayK);
  }
  c *= mix(sqrt(skyFill()), 1.0, max(0.0, dot(nrm, SUNL)) * (1.0 - occ) * skyLayer.z);
  float facing = max(0.42 * leafCard, dot(nrm, SUNL));
  c += (c + 0.045) * SUNCOL * (0.30 * moonFill + max(0.0, moonFill - occ / 0.48) * facing * dap);
  vec3 rootN = leafCard > 0.5 ? vec3(0, 1, 0) : nrm;
  vec3 lamps = lampLight(wp, rootN);
  vec3 beam = spotLight(wp, rootN);
  c += (c + 0.07) * lamps + (c + 0.24) * beam;
  if (wetInfo.x > 0.01) c = rainFilm(c, nrm, wp, wetView - wp, wetSkyH, wetInfo.x * 0.42);
  c = rainHaze(c, length(wp - wetView));
  float ge = max(0.0, c.g - max(c.r, c.b));
  c = vec3(c.r + ge * 0.04, c.g - ge * 0.08, c.b * 0.94);
  finalColor = vec4(c, 1.0);
}"""
import treegen as _treegen
TREE_FS = TREE_FS.replace("CAPTURE_V", str(_treegen.capture_uv(0, 0)[1]))
for _ti, _tm in enumerate(("WHOLE_PLANT_V", "SHRUB_V", "OVERHEAD_V")):
    TREE_FS = TREE_FS.replace(_tm, str(_treegen.far_uv(0, _ti * _treegen.FAR_VARIANTS)[1]))
del _treegen, _ti, _tm
_tree = None


def tree_pack():
    """(shader, atlas texture, sway uniform location, time uniform location) for the runtime trees, or None when the GPU cannot do it."""
    global _tree
    if _tree is not None:
        return _tree or None
    _tree = False
    try:
        import treegen
        px = treegen.atlas()
        pbr_px = treegen.pbr_atlas()
        def _up(arr):
            img = rl.gen_image_color(arr.shape[1], arr.shape[0], rl.BLACK)
            rl.image_format(img, rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8)
            t = rl.load_texture_from_image(img)
            rl.unload_image(img)
            rl.update_texture(t, rl.ffi.new("unsigned char[]", arr.tobytes()))
            rl.gen_texture_mipmaps(t)
            rl.set_texture_filter(t, rl.TEXTURE_FILTER_TRILINEAR)
            rl.set_texture_wrap(t, rl.TEXTURE_WRAP_CLAMP)
            return t
        tex = _up(px)
        pbr_tex = _up(pbr_px)
        sh = rl.load_shader_from_memory(TREE_VS, TREE_FS)
        if not sh.id or sh.id == rl.rl_get_shader_id_default():
            raise RuntimeError("shader did not compile")
        loc_t1 = rl.get_shader_location(sh, "texture1")
        if loc_t1 >= 0:
            rl.set_shader_value(sh, loc_t1, ffi.new("int *", 1), rl.SHADER_UNIFORM_INT)
        _sun_register(sh)
        surfacepack.register(sh)
        wind.bind(sh)
        _tree = (sh, tex, rl.get_shader_location(sh, "sway"), rl.get_shader_location(sh, "time"), rl.get_shader_location(sh, "cut"), rl.get_shader_location(sh, "treeFade"), pbr_tex)
    except Exception as e:  # noqa: BLE001 - no runtime trees then (the world is built without baked ones)
        print(f"[gfx] runtime trees off: {e}")
    return _tree or None


def tree_model(pos, uv, col):
    """A runtime tree mesh (see tree_pack); None when trees are unavailable."""
    d = tree_pack()
    if d is None:
        return None
    return bind_tree_model(make_model(pos, uv, col))


def bind_tree_model(m):
    if m is not None:
        d = tree_pack()
        m.materials[0].shader = d[0]
        m.materials[0].maps[0].texture = d[1]
        m.materials[0].maps[1].texture = d[6]
        if SHADOW_TEX is not None:
            m.materials[0].maps[3].texture = SHADOW_TEX
        bind_lamp_maps(m.materials[0])
        surfacepack.track(m)
    return m


def tree_fade(value):
    """Positive for incoming meshes, negative for outgoing, zero for full coverage."""
    d = tree_pack()
    rl.set_shader_value(d[0], d[5], rl.ffi.new("float *", value), rl.SHADER_UNIFORM_FLOAT)


def tree_cut(y):
    """Hide the leaves above model-space height y in the next tree draws (1e9: none)."""
    d = tree_pack()
    if d is not None and d[4] >= 0:
        rl.set_shader_value(d[0], d[4], rl.ffi.new("float *", float(y)), rl.SHADER_UNIFORM_FLOAT)


def tree_wind(t, amp=0.3):
    """Wind for this frame (wind.py): t seconds, sway in metres at the very top of a tall tree (the leaves flutter in proportion)."""
    d = tree_pack()
    if d is None:
        return
    rl.set_shader_value(d[0], d[2], rl.ffi.new("float *", float(amp)), rl.SHADER_UNIFORM_FLOAT)
    rl.set_shader_value(d[0], d[3], rl.ffi.new("float *", float(t)), rl.SHADER_UNIFORM_FLOAT)
    tree_cut(1e9)


_solid = None


def road_detail():
    """Wear shader for the 3D road meshes (needs the same textures as the ground detail); None when unavailable."""
    global _solid
    if _solid is None:
        d = ground_detail()
        _solid = False
        if d is not None:
            try:
                sh = rl.load_shader_from_memory(DETAIL_VS, SOLID_FS)
                if sh.id and sh.id != rl.rl_get_shader_id_default():
                    _sun_register(sh)
                    surfacepack.register(sh)
                    import runoff
                    for name, unit in (("runoffMap", runoff.UNIT), ("poolMap", runoff.WATER_UNIT)):
                        rl.set_shader_value(sh, rl.get_shader_location(sh, name), ffi.new("int *", unit), rl.SHADER_UNIFORM_INT)
                    _solid = (sh, d[1], d[3])
            except Exception as e:  # noqa: BLE001
                print(f"[gfx] road detail off: {e}")
    return _solid or None


def apply_road_detail(model):
    d = road_detail()
    if d is not None and model is not None:
        model.materials[0].shader = d[0]
        model.materials[0].maps[1].texture = d[1]
        model.materials[0].maps[2].texture = d[2]
        if SHADOW_TEX is not None:
            model.materials[0].maps[3].texture = SHADOW_TEX
        bind_lamp_maps(model.materials[0])
        return True


_detail = None


def _tileable_noise(n, rng, scale):
    f = np.fft.fftfreq(n)
    FX, FY = np.meshgrid(f, f)
    r = np.sqrt(FX ** 2 + FY ** 2) + 1e-6
    spec = np.fft.fft2(rng.standard_normal((n, n))) * np.exp(-(r * scale) ** 2) / r ** 0.5
    a = np.real(np.fft.ifft2(spec))
    return (a - a.min()) / (a.max() - a.min() + 1e-9)


def _upload(px, mip=True):
    n = px.shape[0]
    img = rl.gen_image_color(n, n, rl.BLACK)
    rl.image_format(img, rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8)
    tex = rl.load_texture_from_image(img)
    rl.unload_image(img)
    rl.update_texture(tex, rl.ffi.new("unsigned char[]", px.tobytes()))
    if mip:
        rl.gen_texture_mipmaps(tex)
        rl.set_texture_filter(tex, rl.TEXTURE_FILTER_TRILINEAR)
    rl.set_texture_wrap(tex, rl.TEXTURE_WRAP_REPEAT)
    return tex


def _crack_map(rng, n):
    """Tileable crack network (R: Voronoi cell borders, wobbly and broken) and patch blobs (G)."""
    pts = rng.random((14, 2)) * n
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float64)
    wob = (_tileable_noise(n, rng, 12) - 0.5) * 14
    xx, yy = xx + wob, yy + wob.T
    d1 = np.full((n, n), 1e9)
    d2 = np.full((n, n), 1e9)
    for px, py in pts:
        for ox in (-n, 0, n):
            for oy in (-n, 0, n):
                d = np.hypot(xx - px - ox, yy - py - oy)
                d2 = np.minimum(d2, np.maximum(d1, d))
                d1 = np.minimum(d1, d)
    edge = np.clip(1.0 - (d2 - d1) / 2.2, 0, 1)
    edge *= _tileable_noise(n, rng, 8) > 0.42                 # cracks are broken, not a full grid
    patch = (_tileable_noise(n, rng, 10) > 0.78).astype(np.float64)
    return (np.stack([edge, patch, np.zeros_like(edge), np.ones_like(edge)], -1) * 255).astype(np.uint8)


def _ground_pixels(n=256):
    """-> (grain, crack) textures of the ground shader, as RGBA pixels."""
    rng = np.random.default_rng(7)
    h = 0.6 * _tileable_noise(n, rng, 6) + 0.4 * _tileable_noise(n, rng, 40)       # pebbles + fine grain
    g = _tileable_noise(n, rng, 3)
    b = _tileable_noise(n, rng, 2)
    a = (_tileable_noise(n, rng, 60) > 0.62).astype(np.float64)                   # blade specks
    return (np.stack([h, g, b, a], -1) * 255).astype(np.uint8), _crack_map(rng, n)


def ground_detail():
    """(shader, texture) for the ground chunks, or None when the GPU / driver cannot compile it."""
    global _detail
    if _detail is not None:
        return _detail or None
    try:
        n = 256
        px, cracks = startcache.cached_art("ground_detail", (_ground_pixels, _tileable_noise, _crack_map), _ground_pixels)
        img = rl.gen_image_color(n, n, rl.BLACK)
        rl.image_format(img, rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8)
        tex = rl.load_texture_from_image(img)
        rl.unload_image(img)
        buf = rl.ffi.new("unsigned char[]", px.tobytes())
        rl.update_texture(tex, buf)
        rl.gen_texture_mipmaps(tex)
        rl.set_texture_filter(tex, rl.TEXTURE_FILTER_TRILINEAR)
        rl.set_texture_wrap(tex, rl.TEXTURE_WRAP_REPEAT)
        ctex = _upload(cracks, True)
        sh = rl.load_shader_from_memory(DETAIL_VS, DETAIL_FS)
        if not sh.id or sh.id == rl.rl_get_shader_id_default():
            raise RuntimeError("shader did not compile")
        _sun_register(sh)
        surfacepack.register(sh)
        _detail = (sh, tex, rl.get_shader_location(sh, "time"), ctex)
    except Exception as e:  # noqa: BLE001 - plain baked ground then
        print(f"[gfx] ground detail off: {e}")
        _detail = False
    return _detail or None


def apply_ground_detail(model):
    d = ground_detail()
    if d is not None and model is not None:
        model.materials[0].shader = d[0]
        model.materials[0].maps[1].texture = d[1]
        model.materials[0].maps[2].texture = d[3]
        if SHADOW_TEX is not None:
            model.materials[0].maps[3].texture = SHADOW_TEX
        bind_lamp_maps(model.materials[0])


# ------------------------------------------------------------------ pedestrian umbrellas (cached low-poly pool)
_UMBRELLAS = None
# (radius, dome_h, design, col_a, col_b): designs = "solid", "stripe", "rim", "rainbow"
_UMB_SPECS = (
    (0.56, 0.20, "solid", (28, 30, 36), (28, 30, 36)),
    (0.62, 0.22, "solid", (26, 48, 92), (26, 48, 92)),
    (0.52, 0.18, "solid", (175, 34, 42), (175, 34, 42)),
    (0.58, 0.21, "stripe", (195, 38, 44), (236, 236, 238)),
    (0.54, 0.19, "solid", (215, 175, 32), (215, 175, 32)),
    (0.64, 0.23, "stripe", (32, 62, 128), (235, 238, 244)),
    (0.48, 0.17, "solid", (36, 112, 68), (36, 112, 68)),
    (0.56, 0.20, "rim", (42, 44, 52), (220, 62, 68)),
    (0.50, 0.18, "stripe", (218, 98, 148), (244, 240, 242)),
    (0.60, 0.22, "solid", (112, 54, 132), (112, 54, 132)),
    (0.55, 0.20, "rainbow", (220, 50, 50), (50, 140, 220)),
    (0.66, 0.24, "solid", (34, 38, 44), (34, 38, 44)),
    (0.52, 0.18, "stripe", (225, 180, 36), (34, 36, 42)),
    (0.58, 0.20, "rim", (188, 212, 232), (220, 236, 248)),
    (0.49, 0.17, "solid", (44, 138, 168), (44, 138, 168)),
    (0.61, 0.21, "stripe", (42, 122, 74), (232, 234, 226)),
)
_RAINBOW = ((215, 52, 48), (232, 138, 36), (232, 204, 44), (56, 168, 76),
            (46, 148, 212), (76, 86, 196), (156, 68, 186), (216, 82, 148))


def _make_umbrella(rad, dh, design, ca, cb, rim_y=0.76):
    tris, cols = [], []
    segs = 8
    rad *= 1.32                                          # larger, realistic full-size umbrella canopy
    dh *= 1.25
    # Origin (0, 0, 0) is the hand grip; canopy sits above the head (+0.76 m)
    top_y = rim_y + dh
    # 8-panel double-sided domed canopy (outer + 4 mm inset inner shell: opaque from every angle, zero z-fighting)
    for i in range(segs):
        a0, a1 = (i / segs) * math.tau, ((i + 1) / segs) * math.tau
        c0, s0, c1, s1 = math.cos(a0), math.sin(a0), math.cos(a1), math.sin(a1)
        if design == "rainbow":
            col = _RAINBOW[i % 8]
        elif design == "stripe":
            col = ca if (i & 1) == 0 else cb
        else:
            col = ca
        col_mid = tuple(int(v * 0.92) for v in col)
        col_rim = cb if design == "rim" else tuple(int(v * 0.84) for v in col)
        col_in = tuple(int(v * 0.56) for v in col)
        r1 = rad * 0.56
        y1 = rim_y + dh * 0.68
        p_top = (0.0, top_y, 0.0)
        p_m0, p_m1 = (c0 * r1, y1, s0 * r1), (c1 * r1, y1, s1 * r1)
        p_o0, p_o1 = (c0 * rad, rim_y, s0 * rad), (c1 * rad, rim_y, s1 * rad)
        # Outer (top) surface — CCW when viewed from +Y
        tris.append((p_top, p_m1, p_m0)); cols.append(col)
        tris.append((p_m0, p_o1, p_o0)); cols.append(col_rim)
        tris.append((p_m0, p_m1, p_o1)); cols.append(col_mid)
        # Inner (underside) surface — 4 mm below outer shell, CCW when viewed from -Y
        q_top = (0.0, top_y - 0.004, 0.0)
        q_m0, q_m1 = (c0 * r1, y1 - 0.004, s0 * r1), (c1 * r1, y1 - 0.004, s1 * r1)
        q_o0, q_o1 = (c0 * rad, rim_y - 0.004, s0 * rad), (c1 * rad, rim_y - 0.004, s1 * rad)
        tris.append((q_top, q_m0, q_m1)); cols.append(col_in)
        tris.append((q_m0, q_o0, q_o1)); cols.append(col_in)
        tris.append((q_m0, q_o1, q_m1)); cols.append(col_in)

    def _add_tube(pts, r, color, sides=6):
        rings = []
        for idx, p in enumerate(pts):
            p = np.asarray(p, np.float32)
            if idx == 0:
                t = np.asarray(pts[1], np.float32) - p
            elif idx == len(pts) - 1:
                t = p - np.asarray(pts[-2], np.float32)
            else:
                t = np.asarray(pts[idx + 1], np.float32) - np.asarray(pts[idx - 1], np.float32)
            t = t / max(1e-6, float(np.linalg.norm(t)))
            ref = np.array([0.0, 0.0, 1.0], np.float32) if abs(t[2]) < 0.9 else np.array([1.0, 0.0, 0.0], np.float32)
            u = np.cross(t, ref); u /= max(1e-6, float(np.linalg.norm(u)))
            v = np.cross(t, u)
            ring = [tuple((p + (math.cos(k * math.tau / sides) * u + math.sin(k * math.tau / sides) * v) * r).tolist())
                    for k in range(sides)]
            rings.append((tuple(p.tolist()), ring))
        for (c0_, r0), (c1_, r1_) in zip(rings, rings[1:]):
            for k in range(sides):
                kn = (k + 1) % sides
                tris.append((r0[k], r0[kn], r1_[kn])); cols.append(color)
                tris.append((r0[k], r1_[kn], r1_[k])); cols.append(color)
        # End caps
        c_end, r_end = rings[-1]
        for k in range(sides):
            tris.append((c_end, r_end[k], r_end[(k + 1) % sides])); cols.append(color)

    # Metallic shaft from grip up through the canopy tip
    _add_tube([(0.0, -0.02, 0.0), (0.0, top_y + 0.09, 0.0)], 0.015, (38, 40, 46), sides=6)
    # Curved wooden J-shaped handle below the grip
    j_r = 0.056
    j_cy = -0.095
    j_pts = [(0.0, 0.02, 0.0), (0.0, j_cy, 0.0)]
    for k in range(1, 8):
        ang = math.pi + (k / 7.0) * math.pi              # curves down (-Y) then back up (+Y) on +X side
        j_pts.append((j_r + math.cos(ang) * j_r, j_cy + math.sin(ang) * j_r, 0.0))
    j_pts.append((2.0 * j_r, j_cy + 0.032, 0.0))
    _add_tube(j_pts, 0.020, (104, 66, 40), sides=6)

    pos = np.array(tris, np.float32).reshape(-1, 3)
    rgb_ = np.repeat(np.array(cols, np.uint8), 3, axis=0)
    col = np.full((len(pos), 4), 255, np.uint8)
    col[:, :3] = rgb_
    uv = np.zeros((len(pos), 2), np.float32)
    # Interpolate radial darkening across both triangles of each panel.
    for i in range(segs):
        start = i*18
        color = col[start,:3].astype(float)
        ids = slice(start,start+9)
        radius = np.linalg.norm(pos[ids][:,(0,2)],axis=1)/rad
        if design != "rim":
            col[ids,:3] = color*(1.-.16*radius[:,None])
    return object_detail(make_model(pos, uv, col, smooth_directions(pos)), "cloth")


def umbrella_models(tick=None):
    """Cached pool of 16 varied pedestrian umbrellas (built once on first rain)."""
    global _UMBRELLAS
    if _UMBRELLAS is None:
        _UMBRELLAS = []
        for spec in _UMB_SPECS:
            _UMBRELLAS.append(_make_umbrella(*spec))
            if tick is not None:
                tick()
    return _UMBRELLAS


def ground_time(t):
    """Animate the water (once per frame)."""
    d = ground_detail()
    if d is not None and d[2] >= 0:
        rl.set_shader_value(d[0], d[2], rl.ffi.new("float *", t % 10000.0), rl.SHADER_UNIFORM_FLOAT)


_uniform_driver = bind_graphics(RL)
if hasattr(_uniform_driver, "floats"):
    install(sys.modules[__name__])
else:
    _uniform_driver = None
