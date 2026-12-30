"""Chunk baking, streaming (LRU) and the whole-city overview texture.

Each 120 m chunk of the map is rasterised ONCE into a GPU render texture (4 px/m, mipmapped) from the
pre-indexed OSM-derived geometry; per frame the game just draws a handful of textured quads.
"""
import math
import os
import random
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pyray as rl

from gfx import disc, fill_tris, quad, rect_rot, seg
import gl3d
import grass
import medians
import pathwear
import paving
import roadwear
import runoff
import surfacepack
import treegen
import yardground
from frame_native import kernels

PPM = 4.0                       # chunk texture resolution, pixels per metre
SKEW = 0.22                     # apparent roof lift per metre of building height
GROUND = (201, 196, 182)

ROAD_FILL = {
    "motorway": (92, 94, 102), "trunk": (88, 90, 98), "primary": (88, 90, 98), "secondary": (92, 94, 101),
    "tertiary": (97, 99, 106), "unclassified": (100, 102, 108), "residential": (102, 104, 110),
    "living_street": (126, 124, 124), "service": (118, 118, 122), "pedestrian": (206, 198, 184),
    "footway": (194, 188, 176), "path": (182, 168, 138), "steps": (168, 164, 160), "cycleway": (186, 150, 140),
    "track": (160, 140, 110),
}
SIDEWALK = {"motorway", "trunk", "primary", "secondary", "tertiary", "unclassified", "residential",
            "primary_link", "secondary_link", "tertiary_link", "trunk_link", "motorway_link"}
MARK = {"primary", "secondary", "tertiary", "trunk", "motorway", "unclassified", "residential"}


def road_col(cls):
    return ROAD_FILL.get(cls.replace("_link", ""), (100, 102, 108))


def _turn(pts, k):
    """True when vertex k needs a round join (end or noticeable bend)."""
    if k == 0 or k >= len(pts) - 1:
        return True
    ax, ay = pts[k][0] - pts[k - 1][0], pts[k][1] - pts[k - 1][1]
    bx, by = pts[k + 1][0] - pts[k][0], pts[k + 1][1] - pts[k][1]
    d = math.hypot(ax, ay) * math.hypot(bx, by)
    return d > 0 and (ax * bx + ay * by) / d < 0.99


def _road_pass(world, items, mode):
    roads = world.roads
    for ri, k in items:
        rd = roads[ri]
        pts = rd["pts"]
        (x1, y1), (x2, y2) = pts[k], pts[k + 1]
        cls, w = rd["cls"], rd["w"]
        if mode == "side":
            if cls not in SIDEWALK:
                continue
            hw, col = w / 2 + 1.7, (184, 180, 170)
        elif mode == "case":
            hw, col = w / 2 + (0.9 if rd["bridge"] else 0.3), ((72, 72, 78) if rd["bridge"] else (66, 68, 74))
        elif mode == "fill":
            hw, col = w / 2, road_col(cls)
        else:  # markings
            if cls not in MARK or w < 5.5:
                continue
            dx, dy = x2 - x1, y2 - y1
            d = math.hypot(dx, dy)
            if d < 4:
                continue
            ux, uy = dx / d, dy / d
            t = 1.0
            mc = (232, 228, 205) if w >= 8 else (200, 200, 196)
            while t + 3.0 < d:
                seg(x1 + ux * t, y1 + uy * t, x1 + ux * (t + 3.0), y1 + uy * (t + 3.0), 0.11 if w < 8 else 0.15, mc)
                t += 9.0
            continue
        seg(x1, y1, x2, y2, hw, col)
        if _turn(pts, k):
            disc(x1, y1, hw, col, 8)
        if k == len(pts) - 2:
            disc(x2, y2, hw, col, 8)



def _crosswalk(xw):
    x, y, ax, ay, w = xw[0], xw[1], xw[2], xw[3], xw[4]
    rx, ry = ay, -ax                                  # across the road
    white = (236, 234, 226, 230)
    k = -w / 2 + 0.6
    while k < w / 2 - 0.3:                            # zebra bars run along the road
        seg(x + rx * k - ax * 1.5, y + ry * k - ay * 1.5, x + rx * k + ax * 1.5, y + ry * k + ay * 1.5, 0.26, white)
        k += 1.0
    stop = xw[6] if len(xw) > 6 else 1
    if stop:
        x, y = x + ax * 2.6, y + ay * 2.6
        divider = xw[7] if len(xw) > 7 else 0.0
        lo, hi = (-w / 2 + 0.3 if stop == 2 else divider), w / 2 - 0.3
        seg(x + rx * lo, y + ry * lo, x + rx * hi, y + ry * hi, 0.14, white)


def _quay_cells(w, x0, z0, side, n, sub=4, tol=0.025):
    """Ground mesh refinement along the river quays: the n x n cells of `side / n` m whose 1 m heights leave the bilinear
    of their corners by more than `tol` (revetments, embankment edges) are split into sub x sub quads.  A refined cell's
    border next to a coarse cell follows the coarse edge exactly (no cracks).  -> None, or (mask (n, n), triangle
    positions (k, 3))."""
    if getattr(w, "qidx", None) is None:
        return None
    c = side / n
    if (w.quay_cut_v(np.array([x0, x0 + side, x0, x0 + side, x0 + side / 2]),
                     np.array([z0, z0, z0 + side, z0 + side, z0 + side / 2])) == 0).all():
        span = w.qtile * w.qstep                           # quick out: no quay tile under this chunk at all
        tx0, tx1 = int((x0 - c + w.hx) // span), int((x0 + side + c + w.hx) // span)
        ty0, ty1 = int((z0 - c + w.hy) // span), int((z0 + side + c + w.hy) // span)
        a = w.qidx_a[max(0, ty0):max(0, ty1 + 1), max(0, tx0):max(0, tx1 + 1)]
        if not (a >= 0).any():
            return None
    m = (n + 2) * sub + 1                                   # 1 m posts over the chunk plus one cell all round
    g = x0 - c + np.arange(m) * (c / sub)
    h = z0 - c + np.arange(m) * (c / sub)
    GX, GZ = np.meshgrid(g, h)
    F = w.th_v(GX, GZ).astype(np.float64)
    C = F[::sub, ::sub]                                     # cell corners (n + 3) ^ 2
    t = np.arange(sub + 1) / sub
    B = np.lib.stride_tricks.sliding_window_view(F, (sub + 1, sub + 1))[::sub, ::sub]     # (n+2, n+2, sub+1, sub+1)
    c00, c01, c10, c11 = C[:-1, :-1, None, None], C[:-1, 1:, None, None], C[1:, :-1, None, None], C[1:, 1:, None, None]
    tv, tu = t[None, None, :, None], t[None, None, None, :]
    L = (c00 * (1 - tu) + c01 * tu) * (1 - tv) + (c10 * (1 - tu) + c11 * tu) * tv
    bent = np.abs(B - L).max(axis=(2, 3)) > tol             # (n+2, n+2), padded
    fine = bent[1:-1, 1:-1]
    if not fine.any():
        return None
    ci, cj = np.nonzero(fine)
    blk = B[ci + 1, cj + 1].copy()                          # (k, sub+1, sub+1) heights; rows = z, cols = x
    Lb = L[ci + 1, cj + 1]
    for side_, nb in (("w", bent[ci + 1, cj]), ("e", bent[ci + 1, cj + 2]), ("n", bent[ci, cj + 1]), ("s", bent[ci + 2, cj + 1])):
        k = ~nb                                             # coarse neighbour: follow its straight edge
        if not k.any():
            continue
        if side_ == "w":
            blk[k, :, 0] = Lb[k, :, 0]
        elif side_ == "e":
            blk[k, :, -1] = Lb[k, :, -1]
        elif side_ == "n":
            blk[k, 0, :] = Lb[k, 0, :]
        else:
            blk[k, -1, :] = Lb[k, -1, :]
    xs = (x0 + cj * c)[:, None, None] + (t * c)[None, None, :] + np.zeros((1, sub + 1, 1))
    zs = (z0 + ci * c)[:, None, None] + (t * c)[None, :, None] + np.zeros((1, 1, sub + 1))
    V = np.stack([xs, blk, zs], -1).reshape(len(ci), -1, 3)
    q = (np.arange(sub)[:, None] * (sub + 1) + np.arange(sub)[None, :]).ravel()
    # adaptive min-height-diff quad diagonal: aligns triangle creases with embankment / cutting / quay contours (no sawtooth spikes)
    h00 = blk[:, :-1, :-1].reshape(len(ci), -1)
    h01 = blk[:, :-1, 1:].reshape(len(ci), -1)
    h10 = blk[:, 1:, :-1].reshape(len(ci), -1)
    h11 = blk[:, 1:, 1:].reshape(len(ci), -1)
    diag0 = np.abs(h00 - h11) <= np.abs(h01 - h10)
    t_a = np.stack([q, q + 1, q + sub + 2, q, q + sub + 2, q + sub + 1], 1)
    t_b = np.stack([q, q + 1, q + sub + 1, q + 1, q + sub + 2, q + sub + 1], 1)
    tri = np.where(diag0[:, :, None], t_a[None, :, :], t_b[None, :, :]).reshape(len(ci), -1)
    return fine, V[np.arange(len(ci))[:, None], tri, :].reshape(-1, 3).astype(np.float32)


QUAY_STONE, QUAY_GRASS = (150, 144, 134), (118, 146, 86)


def _quay_pixels(world, ox, oy, span, res=0.5):
    """Stone revetments / walls and grass embankments along the river quays: wherever the quay cut slopes, coloured by
    the class of the 1 m posts around (tools/quays.py: 1 water, 2 stone, 3 promenade, 4 grass, 5 wall)."""
    w = world
    if getattr(w, "qidx", None) is None:
        return
    st, T = w.qstep, w.qtile
    sp = T * st
    a = w.qidx_a[max(0, int((oy + w.hy) // sp)):max(0, int((oy + span + w.hy) // sp) + 1),
                 max(0, int((ox + w.hx) // sp)):max(0, int((ox + span + w.hx) // sp) + 1)]
    if not (a >= 0).any():
        return
    N = int(round(span / res))
    c = ox + (np.arange(N) + 0.5) * res
    r = oy + (np.arange(N) + 0.5) * res
    X, Y = np.meshgrid(c, r)
    cut = w.quay_cut_v(X, Y)
    if not (cut < -0.05).any():
        return
    yield                                                  # the numpy phases are 5-10 ms each on a big chunk: one per call, so the bake can stop between them
    H = w.th_v(X, Y, quay=cut).astype(np.float64)
    gy, gx = np.gradient(H, res)
    slope = np.hypot(gx, gy)
    yield
    fx, fy = (X + w.hx) / st, (Y + w.hy) / st
    tx, ty = np.floor(fx / T).astype(np.int64), np.floor(fy / T).astype(np.int64)
    ok = (tx >= 0) & (ty >= 0) & (tx < w.qntx) & (ty < w.qnty)
    ti = np.full(X.shape, -1, np.int64)
    ti[ok] = w.qidx_a[ty[ok], tx[ok]]
    m = ti >= 0
    ix = np.zeros(X.shape, np.int64)
    iy = np.zeros(X.shape, np.int64)
    ix[m] = np.minimum((fx[m] - tx[m] * T).astype(np.int64), T - 1)
    iy[m] = np.minimum((fy[m] - ty[m] * T).astype(np.int64), T - 1)
    k = np.where(m, ti, 0)
    u, v = fx - np.floor(fx), fy - np.floor(fy)
    wg = np.zeros(X.shape)                                 # bilinear share of grass posts / of stone and water posts
    wh = np.zeros(X.shape)
    for cc, wt in ((w.qcls[k, iy, ix], (1 - u) * (1 - v)), (w.qcls[k, iy, ix + 1], u * (1 - v)),
                   (w.qcls[k, iy + 1, ix], (1 - u) * v), (w.qcls[k, iy + 1, ix + 1], u * v)):
        wg += wt * (cc == 4)
        wh += wt * ((cc == 1) | (cc == 2) | (cc == 5))
    yield
    t_ = np.clip((slope - 0.12) / 0.2, 0.0, 1.0)
    alpha = np.where(m & (cut < -0.05), t_ * t_ * (3 - 2 * t_), 0.0)
    g = np.clip(wg / np.maximum(wg + wh, 1e-6) * 1.6 - 0.3, 0.0, 1.0)
    g = np.where(wg + wh < 1e-6, 1.0, g)
    rng = np.random.default_rng(int(ox * 7 + oy * 13) & 0xFFFF)
    tint = rng.integers(-9, 10, X.shape)
    courses = ((np.floor(X / 0.9) + np.floor(Y / 0.9)) % 2 == 0) * (1 - g) * 10      # a hint of stone courses
    rgba = np.zeros(X.shape + (4,), np.uint8)
    for ch in range(3):
        rgba[..., ch] = np.clip(QUAY_STONE[ch] * (1 - g) + QUAY_GRASS[ch] * g + tint - courses, 0, 255)
    rgba[..., 3] = (alpha * 255).astype(np.uint8)
    if not rgba[..., 3].any():
        return
    yield np.ascontiguousarray(rgba)


def _draw_quays(rgba, ox, oy, span):
    N = len(rgba)
    img = rl.Image(gl3d.ffi.from_buffer(rgba), N, N, 1, rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8)
    tex = rl.load_texture_from_image(img)
    rl.set_texture_filter(tex, rl.TEXTURE_FILTER_BILINEAR)
    rl.draw_texture_pro(tex, rl.Rectangle(0, 0, N, N), rl.Rectangle(ox, oy, span, span), rl.Vector2(0, 0), 0.0, rl.WHITE)
    rl.rl_draw_render_batch_active()                    # draw now: the texture is freed right after
    rl.unload_texture(tex)


def _paint_quays(world, ox, oy, span, res=0.5):
    for pixels in _quay_pixels(world,ox,oy,span,res):
        yield
        if pixels is not None:
            _draw_quays(pixels,ox,oy,span)


def bake_steps(world, cx, cy, rt, decals=(), terrain=None, budget=None):
    """Ground only: land use, water, roads, markings, building footprints, decals.
    Buildings / trees / lamps are real 3D meshes (see Streamer).
    Keep consecutive stages in one render pass until the frame budget expires or a worker is needed."""
    S, M = world.chunk, world.margin
    ox, oy = cx * S - M, cy * S - M
    ch = world.chunks.get((cx, cy))
    span = S + 2 * M
    rng = random.Random(cx * 7919 + cy * 104729)

    def stages():
        if ch is not None:
            def blotches():
                for _ in range(46):          # ground variation: soft blotches
                    c = rng.choice(((190, 184, 168, 20), (212, 208, 194, 20), (178, 182, 156, 18)))
                    disc(ox + rng.uniform(0, span), oy + rng.uniform(0, span), rng.uniform(4, 14), c, 8)
            yield blotches
            A = world.areas

            def areas(built):
                for ai, ks in ch["a"]:
                    a = A[ai]
                    if (a["kind"] in ("residential", "commercial", "industrial")) == built:
                        fill_tris(a["v"], a["tri"], world.area_style[a["kind"]][1], 0, 0, ks)
            yield lambda: areas(True)
            if terrain is None:
                yard = yardground.pixels(world, ox, oy, span)
            else:
                while not terrain.done():
                    yield None
                yard = terrain.result()[2]
            if yard is not None:                      # lawns between the blocks; parks, car parks and pitches go over them
                yield lambda: _draw_quays(yard, ox, oy, span)
            yield lambda: areas(False)

            def tufts(rows):
                for ai, _ks in rows:        # grass tufts
                    a = A[ai]
                    if a["kind"] in ("park", "grass", "wood", "scrub", "cemetery"):
                        x0, y0, x1, y1 = a["bb"]
                        if x1 > ox and x0 < ox + span and y1 > oy and y0 < oy + span:
                            col = world.area_style[a["kind"]][1]
                            for _ in range(14):
                                disc(rng.uniform(max(x0, ox), min(x1, ox + span)), rng.uniform(max(y0, oy), min(y1, oy + span)),
                                     rng.uniform(.8, 2.2), (col[0] - 14, col[1] - 10, col[2] - 14, 70), 6)
            if terrain is None:
                yield lambda: tufts(ch["a"])
            else:
                for start in range(0, len(ch["a"]), 8):
                    yield lambda start=start: tufts(ch["a"][start:start+8])

            def water_rail():
                for wi, k in ch["wl"]:
                    w = world.wlines[wi]
                    (x1, y1), (x2, y2) = w["pts"][k], w["pts"][k + 1]
                    seg(x1, y1, x2, y2, w["w"] / 2, (86, 146, 198))
                    disc(x1, y1, w["w"] / 2, (86, 146, 198), 8)
            yield water_rail
            if terrain is None:
                quay = _paint_quays(world, ox, oy, span)
                for _ in range(5):
                    yield lambda: next(quay, None)
            else:
                pixels = terrain.result()[1]
                if pixels is not None:
                    yield lambda: _draw_quays(pixels,ox,oy,span)

            def rails():
                for ri, k in ch["rail"]:
                    pts = world.rails[ri]["pts"]
                    (x1, y1), (x2, y2) = pts[k], pts[k + 1]
                    seg(x1, y1, x2, y2, 1.5, (150, 140, 128))
                    seg(x1, y1, x2, y2, 0.12, (80, 80, 86))
            yield rails
            ground = [it for it in ch["r"] if not world.roads[it[0]]["bridge"]]
            bridges = [it for it in ch["r"] if world.roads[it[0]]["bridge"]]

            def deck_shadow():
                for ri, k in bridges:                    # soft deck shadow on the water below
                    rd_ = world.roads[ri]
                    (bx1, by1), (bx2, by2) = rd_["pts"][k], rd_["pts"][k + 1]
                    seg(bx1 + 1.5, by1 + 1.8, bx2 + 1.5, by2 + 1.8, rd_["w"] / 2 + 1.0, (12, 34, 62, 70))
            yield deck_shadow
            if not getattr(world, "roads3d", False):          # otherwise the roads are real 3D meshes
                for grp in (ground, bridges):
                    for mode in ("side", "case", "fill", "mark"):
                        yield lambda grp=grp, mode=mode: _road_pass(world, grp, mode)
                xws = getattr(world, "xwalks", ())

                def zebras():
                    for i in ch.get("x", ()):         # zebra crossings + stop lines
                        _crosswalk(xws[i])
                yield zebras
            B = world.buildings

            def footprints(ids):
                for i in ids:                 # ground contact (shadows are real-time, see sunshadow.py)
                    b = B[i]
                    fill_tris(b["v"], b["tri"], (120, 116, 112, 255))
            buildings = ch["b"]
            if terrain is None:
                yield lambda: footprints(buildings)
            else:
                for start in range(0, len(buildings), 32):
                    yield lambda start=start: footprints(buildings[start:start+32])
        if not getattr(world, "roads3d", False):
            def decal_pass():
                for d in decals:
                    draw_decal(d)
            yield decal_pass

    rl.begin_texture_mode(rt)
    rl.clear_background(rl.Color(*GROUND, 255))
    rl.end_texture_mode()
    yield
    camera = rl.Camera2D(rl.Vector2(0, 0), rl.Vector2(ox, oy), 0.0, PPM)
    work = stages()
    for stage in work:
        if stage is None:
            yield False
            continue
        rl.begin_texture_mode(rt)
        rl.rl_disable_backface_culling()
        rl.begin_mode_2d(camera)
        try:
            stage()
            while budget is not None and time.perf_counter() < budget.deadline:
                stage = next(work, None)
                if stage is None:
                    break
                stage()
        finally:
            rl.end_mode_2d()
            rl.end_texture_mode()
        if stage is None and terrain is not None and not terrain.done():
            yield False
        else:
            yield


def bake_chunk(world, cx, cy, rt, decals=()):
    for _ in bake_steps(world, cx, cy, rt, decals):
        pass


def draw_decal(d):
    if d[0] == "l":
        _, x1, y1, x2, y2, w, col = d
        seg(x1, y1, x2, y2, w, col)
    else:
        _, x, y, r, col = d
        disc(x, y, r, col, 8)


CAR_COLORS = gl3d.CAR_COLORS


def _sphere(x0, z0, x1, z1, y0, y1):
    """Bounding sphere of a box (x0..x1, y0..y1, z0..z1)."""
    return ((x0 + x1) * 0.5, (y0 + y1) * 0.5, (z0 + z1) * 0.5, 0.5 * math.sqrt((x1 - x0) ** 2 + (y1 - y0) ** 2 + (z1 - z0) ** 2) + 1.0)


TREE_NEAR, TREE_FAR = 3, 1                # tree detail level inside / beyond the full-detail ring (src/treegen.py)
TREE_RINGS = ((60.0, 4), (150.0, 3), (300.0, 2))   # metres from the avatar to the chunk -> tree level (4 = most detailed); beyond the last ring: TREE_FAR. Same in every view
TREE_SLICE = 40                          # trees made per step of a chunk's tree job (spreads a dense chunk's ~90 ms over frames)
TREE_BLEND = .35  # seconds of complementary screen-door blending between mesh levels
TREE_DOWN_AFTER = 120                    # updates a chunk must stay in the far ring before its trees drop to TREE_FAR (no flip-flop at the border)
PARTS = 4                        # chunks loading side by side (one waits for the prep thread while another uploads)
TREES_FROM = 78                      # world format version from which tree meshes are made at runtime (tools/build_world.py VERSION)


def _median_grass(world, pos, col, beds=None):
    """Only raised median tops: the same colours also occur on lower curbs and verges."""
    rgb = col[::3, :3]
    curb = (rgb[:, 0] == 200) & (rgb[:, 1] == 194) & (rgb[:, 2] == 178)
    lawn = (rgb[:, 0] == 109) & (rgb[:, 1] == 135) & (rgb[:, 2] == 80)
    ids = np.flatnonzero(curb | lawn)
    if len(ids):
        tri = pos.reshape(-1, 3, 3)[ids]
        lift = tri[:, :, 1] - world.th_v(tri[:, :, 0], tri[:, :, 2])
        # RoadNet uses 6 cm for asphalt plus twice the 14.5 cm sidewalk rise.
        median = ids[(np.abs(lift - .35) < .005).all(axis=1)]
        if len(median):
            if beds is not None:
                beds.append(median)
            col = col.copy()
            col.reshape(-1, 3, 4)[median, :, :3] = (94, 146, 72)
    return col


class Streamer:
    tree_k = 1.                                  # below 1 trees take their simpler shapes sooner
    """LRU caches of baked ground textures and uploaded 3D chunk meshes, with a per-frame time budget."""

    def __init__(self, world, tex, max_ground=120, max_mesh=110):
        self.world = world
        self.tex = tex
        self.max_ground, self.max_mesh = max_ground, max_mesh
        self.lite_keys = {}                  # published lite meshes and their conservative height bounds
        self.tree_fades = {}  # key -> start time and outgoing visible tree models
        self.tree_lvl = {}                       # key -> detail level of the tree meshes now loaded for the chunk (src/treegen.py)
        self.focus = None                        # (x, y) the avatar: chunks pick their tree level by distance from it (main.py sets it every frame)
        self._tree_dirty = set()                 # chunks whose trees changed (shed / felled): their tree meshes are redone in place
        self._tj = {}                            # key -> unfinished tree job (see _tree_models)
        self._lite_run = {}                      # key -> consecutive updates spent in the far ring (hysteresis for downgrades)
        self.stale = set()                       # chunks whose meshes are redone (a prop broke) while the old ones keep drawing
        self.detail = 2                          # the ДЕТАЛИ setting (main.py): 0 leaves out facade relief, 0-1 the clutter
        self.ground = {}      # key -> [rt, last_used]
        self.grass = {}       # key -> static sprited grass VBO Model (or None)
        self.meshes = {}      # key -> [{mat: model}, last_used]
        self.bad = set()
        if getattr(world, "version", 0) >= TREES_FROM:
            treegen.warm()                           # runtime trees: every species / variant mesh made during loading
        self.frame = 0
        self.baked = 0
        self.bake_ms = 0.0
        self.mesh_loaded = 0
        self.shadow_revision = 0
        self.recent = []      # (load number, bb) of the latest mesh loads
        self.sph = {}         # key -> bounding sphere (x, y, z, r) of its meshes / of its ground mesh: view-frustum culling
        self.gsph = {}
        self.size = int((world.chunk + 2 * world.margin) * PPM)
        self.pool = []
        self._baking = None   # [key, render texture, bake_steps generator, ms so far]: the ground bake in progress
        self.decals = {}      # key -> history list (replayed on rebake)
        self.pending = {}     # key -> new decals to draw this frame
        self.errors = 0
        self.clock = None     # set by main: decals (blood, scorch) fade out after DECAL_MIN in-game minutes
        self.born = {}        # id(decal) -> clock.minutes when it was added
        self._purge_t = 0
        self._part = {}       # key -> unfinished mesh upload (see _load_meshes)
        self._prep = {}       # key -> {material: future of _mesh_data} for the chunks in _part
        self.uploads = {}
        paving.prepare_clear(world)
        self._prep_ex = ThreadPoolExecutor(PARTS, "chunk-prep")
        self.terrain = ThreadPoolExecutor(2, "terrain-prep")
        self._terrain_jobs = {}
        self.grass_stream = None
        self.building_stream = None
        self.hierarchy = None
        if hasattr(world, "_ultra") and not os.environ.get("SK242_BUILDING_TIER"):
            from renderer_v2.streaming import BuildingStream
            self.building_stream = BuildingStream()

    def set_texture_pack(self, mode):
        if surfacepack.select(mode):
            for _, _, model in self.ground.values():
                surfacepack.bind(model)
            for cache in (self.meshes, self._part):
                for entry in cache.values():
                    for model in entry[0].values():
                        surfacepack.bind(model)
        return surfacepack.current_mode()

    # ---- ground mesh: the terrain under one chunk, textured with its baked ground texture
    def _ground_arrays(self, key):
        w = self.world
        S, M = w.chunk, w.margin
        side = S + 2 * M
        n = int(round(side / 4.0)) if w.hilly else 1
        x0, z0 = key[0] * S - M, key[1] * S - M
        xs = x0 + np.arange(n + 1) * (side / n)
        zs = z0 + np.arange(n + 1) * (side / n)
        X, Z = np.meshgrid(xs, zs)
        Y = w.th_v(X, Z) if w.hilly else np.zeros_like(X, np.float32)
        P = np.stack([X, Y, Z], -1).astype(np.float32)
        U = np.stack([(X - x0) / side, 1.0 - (Z - z0) / side], -1).astype(np.float32)
        i00 = (np.arange(n)[:, None] * (n + 1) + np.arange(n)[None, :]).ravel()
        fine = _quay_cells(w, x0, z0, side, n) if n > 1 else None
        if fine is not None:
            i00 = i00[~fine[0].ravel()]                     # 4 m cells the river quays bend are drawn at 1 m instead
        idx = np.stack([i00, i00 + 1, i00 + n + 2, i00, i00 + n + 2, i00 + n + 1], 1).ravel()
        pos = P.reshape(-1, 3)[idx]
        uv = U.reshape(-1, 2)[idx]
        if fine is not None:
            fp = fine[1]
            pos = np.concatenate([pos, fp])
            uv = np.concatenate([uv, np.stack([(fp[:, 0] - x0) / side, 1.0 - (fp[:, 2] - z0) / side], -1).astype(np.float32)])
            Y = np.concatenate([Y.ravel(), fp[:, 1]])
            idx = np.arange(len(pos))
        col = np.full((len(idx), 4), 255, np.uint8)
        sphere = _sphere(x0, z0, x0 + side, z0 + side, float(Y.min()), float(Y.max()))
        return (pos,uv,col), sphere

    def _terrain(self, key):
        w = self.world
        x,z = key
        S,M = w.chunk,w.margin
        pixels = next((p for p in _quay_pixels(w,x*S-M,z*S-M,S+2*M) if p is not None),None)
        return self._ground_arrays(key), pixels, yardground.pixels(w,x*S-M,z*S-M,S+2*M)

    def _ground_model(self, key, rt, data=None):
        arrays, self.gsph[key] = data if data is not None else self._ground_arrays(key)
        m = gl3d.make_model(*arrays)
        if m is not None:
            gl3d.set_texture(m, rt.texture)
            gl3d.apply_ground_detail(m)
            surfacepack.bind(m)
        return m

    def _recycle_ground_rt(self, rt):
        if len(self.pool) < 16:
            self.pool.append(rt)
        else:
            rl.unload_render_texture(rt)

    # ---- ground textures
    def _abandon_bake(self):
        if self._baking is not None:
            if self._baking[4]:
                self._baking[4].cancel()
            self._recycle_ground_rt(self._baking[1])                  # half-painted: the next bake clears it again
            self._baking = None

    def _bake(self, key, deadline):
        """Paints one chunk's ground texture stage by stage; True when finished, False when the frame's time is up (call again)."""
        if self._baking is not None and self._baking[0] != key:
            self._abandon_bake()
        if self._baking is None:
            if self.pool:
                rt = self.pool.pop()
            else:
                from present import _color_target
                rt = _color_target(self.size, self.size, hdr=False)
            terrain = self._terrain_jobs.pop(key,None)
            if terrain is None and self.terrain:
                terrain = self.terrain.submit(self._terrain,key)
            self._baking = [key,rt,bake_steps(self.world,*key,rt,self.decals.setdefault(key,[]),terrain,self),0.,terrain]
        bk = self._baking
        self.deadline = deadline
        t0 = time.perf_counter()
        try:
            while True:
                if next(bk[2]) is False or time.perf_counter() >= deadline:
                    bk[3] += (time.perf_counter() - t0) * 1000
                    return False
        except StopIteration:
            pass
        if bk[4] and not bk[4].done():
            return False
        rt = bk[1]
        self._baking = None
        rl.gen_texture_mipmaps(rt.texture)
        rl.set_texture_filter(rt.texture, rl.TEXTURE_FILTER_TRILINEAR)
        rl.set_texture_filter(rt.texture, rl.TEXTURE_FILTER_ANISOTROPIC_4X)
        rl.set_texture_wrap(rt.texture, rl.TEXTURE_WRAP_CLAMP)
        old = self.ground.get(key)
        self.ground[key] = [rt, self.frame, self._ground_model(key, rt, bk[4].result()[0] if bk[4] else None)]
        old_g = self.grass.pop(key, None)
        if old_g is not None:
            gl3d.free_model(old_g)
        # Defer expensive grass builds until chunks are within 90 m (grass only draws within 76 m)
        self.grass[key] = None
        gp = getattr(self, "_grass_pending", None)
        if gp is None:
            gp = self._grass_pending = set()
        gp.add(key)
        self.baked += 1
        self.bake_ms = bk[3] + (time.perf_counter() - t0) * 1000
        return True

    def _mesh_data(self, key, mat, off, n, lite, tiers=None, cook_tiers=False):
        """One material of a chunk, ready to upload: (pos, uv, col, lowest y, highest y, shadow proxy, flowers), or None when it is not drawn.
        Reads from the disk and filters up to 700,000 vertices, so in play it runs on the chunk-prep thread."""
        ch = self.world.chunks[key]
        if mat == 25:
            import courtyards
            arrays = courtyards.cached(self.world, key)
            if arrays is None:
                return None, 1e9, -1e9
            y = arrays[0][:, 1]
            return (*arrays, None, None, None), float(y.min()), float(y.max())
        pos, uv, col = self.world.mesh_arrays(off, n)
        if mat == 17 and off >= 1 << 44:
            from renderer_v2.pages import visual_tier
            tier = tiers or os.environ.get("SK242_BUILDING_TIER", "ultra")
            pos, uv, col = visual_tier(self.world._ultra, off, (pos, uv, col), tier,
                                       allow_cook=cook_tiers or tiers is None)
        if mat == 3 and key in getattr(self.world, "stair_spans", {}):
            import firestairs
            added = n - self.world._ultra.entries[off][0][1] if off >= 1 << 44 else 0
            pos, uv, col = firestairs.mesh(self.world.stair_spans[key], pos, uv, col, added)
        y0, y1 = (float(pos[:, 1].min()), float(pos[:, 1].max())) if n else (1e9, -1e9)
        if mat == 6 and ("graf" not in self.tex or lite):
            return None, y0, y1                          # atlas failed: no decals rather than facade-textured ones
        if (mat == 18 and (lite or self.detail < 1)) or (mat == 19 and (lite or self.detail < 2)):
            return None, y0, y1                          # facade relief / clutter (src/archkit.py TIER): detail setting, far ring
        if self.world.broken or getattr(self.world, "broken_extra", None):
            pos = self.world.hide_broken(pos, ch.get("bb"))
        flowers = None
        if mat == 3 and getattr(self.world, "roads3d", False):
            roadwear.measure(self.world, key)
            runoff.measure(self.world, key)
            beds = []
            col = _median_grass(self.world, pos, col, beds)
            if beds and not lite:
                tops = pos.reshape(-1, 3, 3)
                edging, flowers = medians.detail(self.world, key, tops[beds[0]])
                pos = pos.copy()
                pos.reshape(-1, 3, 3)[beds[0], :, 1] -= medians.RECESS
                if edging is not None:
                    pos, uv, col = (np.concatenate(pair) for pair in zip((pos, uv, col), edging))
            if not lite:
                pos, uv, col, tufts = pathwear.decay(self.world, key, pos, uv, col, self.detail)
                if tufts is not None:
                    flowers = tufts if flowers is None else tuple(np.concatenate(pair) for pair in zip(flowers, tufts))
            pos, uv, col = roadwear.markings(self.world, key, pos, uv, col)
            (pos, uv, col), flowers = paving.clear(self.world, key, (pos, uv, col), flowers)
        shadow = None
        if mat == 3 and not lite and len(pos) >= 3:
            # Shadow-only proxy (mat 23): elevated street furniture (bus stops, gantries, signs, lamps, bridge decks)
            # extracted from mat 3 without flat road asphalt so roads never self-shadow.
            tris = pos[:len(pos) - len(pos) % 3].reshape(-1, 3, 3)
            tri_x = tris[:, :, 0].mean(axis=1)
            tri_z = tris[:, :, 2].mean(axis=1)
            g_tri = self.world.th_v(tri_x, tri_z)
            elev = tris[:, :, 1].max(axis=1) > g_tri + 0.50
            if elev.any():
                sp = np.ascontiguousarray(tris[elev].reshape(-1, 3), dtype=np.float32)
                shadow = (sp, np.zeros((len(sp), 2), dtype=np.float32), np.full((len(sp), 4), 255, dtype=np.uint8))
        # Tier gathers and assembled Ultra pages already own resident CPU
        # storage. The upload only reads them and holds a reference until done.
        if off >= 1 << 44:
            pos,uv,col = np.ascontiguousarray(pos,np.float32),np.ascontiguousarray(uv,np.float32),np.ascontiguousarray(col,np.uint8)
        else:
            pos,uv,col = np.array(pos,np.float32,order="C"),np.array(uv,np.float32,order="C"),np.array(col,np.uint8,order="C")
        nodes = None
        if self.hierarchy and mat in (17,18,19) and 98304 <= len(pos) <= 16777216:
            nodes = kernels.static_nodes(pos)
        return (pos, uv, col, shadow, flowers, nodes), y0, y1

    def _mesh_part(self, key, lite, prepare):
        ch = self.world.chunks.get(key)
        part = self._part.get(key)
        if part is not None and part[4] != lite:
            self._drop_part(key)
            part = None
        if part is None:
            todo0 = list(ch["m"].items()) if ch else []
            if ch and ch.get("b") and not lite and self.detail and "courtyard" in self.tex:
                todo0.append((25, (0, 0)))
            if ch and ch.get("t") and getattr(self.world, "version", 0) >= TREES_FROM:
                todo0.append(("trees", None))                    # the world stores only tree positions: their meshes are made here (src/treegen.py)
            low,high = 1e9,-1e9
            if not lite and key in self.meshes and key in self.lite_keys and key not in self.stale:
                # A lite-to-full promotion changes road dressing, decals, kit
                # details and trees. Keep the resident shells unless their
                # target tier has also changed. Transfer ownership only on publish.
                low,high = self.lite_keys[key]
                resident = self.meshes[key][0]
                for i,(mat,span) in enumerate(todo0):
                    if mat not in resident or mat not in (0,1,2,4,5,7,8,9,10,11,12,13,14,15,16,17):
                        continue
                    if mat == 17 and self.building_stream:
                        levels = self.building_stream.levels(self,key,span[0])
                        previous = self.building_stream.current.get(key,())
                        if levels != (previous or (0,)*len(levels)):
                            continue
                    todo0[i] = mat,None
            part = self._part[key] = [{}, todo0, low, high, lite]
        if prepare and key not in self._prep:
            prep = self._prep[key] = {}
            for mat, span in part[1]:
                if span is None:
                    continue
                tiers = self.building_stream.prepare(self,key,span[0]) if mat == 17 and self.building_stream else None
                prep[mat] = self._prep_ex.submit(self._mesh_data,key,mat,*span,lite,tiers)
        return part

    def _load_meshes(self, key, lite=False, deadline=None):
        """Uploads a chunk's meshes one material at a time; past `deadline` (perf_counter) it stops and the next call
        carries on, so one big chunk cannot cost a whole frame.  Returns True when the chunk is complete."""
        ch = self.world.chunks.get(key)
        part = self._mesh_part(key,lite,deadline is not None and deadline-time.perf_counter()<.02)
        out, todo = part[0], part[1]
        processed = False
        while todo:
            if deadline is not None and (out or processed) and time.perf_counter() > deadline:
                return False
            if todo[0][1] is None and todo[0][0] != "trees":
                out[todo.pop(0)[0]] = None
                continue
            # A job can outlive the budget that scheduled it. Never block on
            # result() when the next frame has a different deadline.
            if todo[0][0] != "trees" and self._prep.get(key) and not self._prep[key][todo[0][0]].done():
                return False
            staged = None
            if (self.terrain and os.name == "nt" and todo[0][0] != "trees" and self._prep.get(key)):
                material = todo[0][0]
                future = self._prep[key][material]
                arrays = future.result()[0]
                if arrays and len(arrays[0]) >= 16384:
                    from renderer_v2.upload import Upload
                    if key not in self.uploads:
                        self.uploads[key] = Upload(arrays[:3])
                    staged = self.uploads[key].advance(deadline)
                    if staged is None:
                        return False
                    del self.uploads[key]
            mat, (off, n) = todo.pop(0) if todo[0][0] != "trees" else (todo.pop(0)[0], (0, 0))
            processed = True
            if mat == "trees":
                if not self._tree_models(key, ch, self._tree_want(key, lite), out, part, deadline):
                    todo.insert(0, ("trees", None))              # unfinished: carries on next frame
                    return False
                continue
            prep = self._prep.get(key)
            if prep:
                data, y0, y1 = prep.pop(mat).result()
            else:
                tiers = self.building_stream.prepare(self, key, off) if mat == 17 and self.building_stream else None
                data, y0, y1 = self._mesh_data(key, mat, off, n, lite, tiers)
            part[2], part[3] = min(part[2], y0), max(part[3], y1)
            if data is None:
                continue
            pos, uv, col, shadow, flowers, nodes = data
            if flowers is not None and self.detail > 0:
                fm = grass.flower_model(flowers)
                if fm is not None:
                    out[24] = fm
            m = staged if staged is not None else gl3d.make_model(pos, uv, col)
            if m is not None:
                names = ("A", "B", "roof", "white", "panel", "house", "graf", "brick", "conc", "concg", "cream", "mix") + gl3d.SURF_NAMES + ("glaz", "glaz")
                gl3d.set_texture(m, self.tex.get("courtyard" if mat == 25 else names[mat]) or self.tex["A"])
                if lite and mat not in (0,1,2,3,4,5,7,8,9,10,11,12,13,14,15,16,17):
                    pass
                elif mat == 3 and getattr(self.world, "roads3d", False):
                    if gl3d.apply_road_detail(m):                    # manholes, cracks, patches, oil on the asphalt
                        gl3d.set_texture(m, roadwear.texture(self.world))
                        runoff.bind(self.world, m)
                elif mat in (3, 25):
                    gl3d.object_detail(m, "concrete", key[0] * 7 + key[1] * 11, courtyard=mat == 25)
                elif mat in (0, 1, 2, 4, 5, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19):
                    gl3d.apply_building_detail(m, mat)               # facade / roof relief towards the sun, grit, streaks
                surfacepack.bind(m)
                if mat not in (6,20,21,22,23,24) and len(pos)>=9216:
                    gl3d.queue_geometry(m,(pos,uv,col))
                if nodes is not None and gl3d.building_detail():
                    self.hierarchy.add(m,nodes)
                out[mat] = m
                if shadow is not None:
                    sm = gl3d.make_model(*shadow)
                    if sm is not None:
                        out[23] = sm
        del self._part[key]
        self._prep.pop(key, None)
        self.stale.discard(key)
        old = self.meshes.get(key)
        shared_detail = False
        if old:                                                  # low-quality set swapped for the full one only now
            for mat, model in out.items():
                if model is None:
                    out[mat] = old[0].pop(mat)
                    shared_detail |= mat == 17
            if len(part) > 5:
                self._begin_tree_fade(key, old[0], out, part[5])
            for m in old[0].values():
                gl3d.free_model(m)
        y0, y1 = part[2], part[3]
        if self.building_stream and not shared_detail:
            self.building_stream.published(key)
        self.meshes[key] = [out, self.frame]
        self._mesh_ver = getattr(self, "_mesh_ver", 0) + 1
        if lite:
            self.lite_keys[key] = y0,y1
        else:
            self.lite_keys.pop(key,None)
        if len(part) > 5:
            self.tree_lvl[key] = part[5]
        bb = ch.get("bb") if ch else None
        self.caster_changed(key)
        self.sph[key] = _sphere(bb[0], bb[1], bb[2], bb[3], y0, y1) if bb is not None and y1 >= y0 else None
        self.mesh_loaded += 1
        return True

    @staticmethod
    def _placed_trees(rows, lvl):
        # Share one deterministic placement between solids, leaves and shadows.
        groups = [[], [], []]
        for row in rows:
            x, z, radius, kind, ground = row[:5]
            bare = len(row) > 5 and row[5]
            grate = row[6] if len(row) > 6 else None
            species, variant, yaw, scale, tint = treegen.pick(x, z, radius, kind)
            solid, cards = treegen.tree_mesh(species, max(lvl, 3) if bare else lvl, variant)
            shadow = treegen.tree_mesh(species, 1, variant, shadow=True)[0] if lvl > TREE_FAR and not bare else None
            pose = x, z, ground, scale, math.cos(yaw), math.sin(yaw), tint
            for group, mesh in zip(groups, (solid, None if bare else cards, shadow)):
                if mesh is not None and len(mesh[0]):
                    group.append((mesh, *pose))
            if grate is not None and lvl >= 3:
                g_style, g_y = grate
                g_mesh = treegen.grate_mesh(g_style)
                g_sc = min(1.35, max(0.85, scale * 0.92))
                groups[0].append((g_mesh, x, z, g_y, g_sc, 1.0, 0.0, 1.0))
        for group in groups:
            if not group:
                yield None
                continue
            n = sum(len(piece[0][0]) for piece in group)
            arrays = np.empty((n,3), np.float32), np.empty((n,2), np.float32), np.empty((n,4), np.uint8)
            kernels.place_trees(group, *arrays)
            yield arrays

    @staticmethod
    def _tree_arrays(rows, lvl):
        if kernels and hasattr(kernels, "place_trees"):
            solid, cards, shadow = Streamer._placed_trees(rows, lvl)
        else:
            solid, cards = treegen.place(rows, lvl)
            shadow = treegen.place([r for r in rows if len(r) < 6 or not r[5]], 1, shadow=True)[0] if lvl > TREE_FAR else None
        result = {}
        for mat, arrays in ((20, solid), (21, cards), (22, shadow)):
            if arrays is not None:
                heights = arrays[0][:, 1]
                result[mat] = (arrays, float(heights.min()), float(heights.max()))
        return result

    def _cancel_tree(self, key):
        job = self._tj.pop(key, None)
        if not job:
            return
        if "future" in job:
            job["future"].cancel()
        if "upload" in job:
            job["upload"].cancel()
        for model in job.get("ready", {}).values():
            gl3d.free_model(model)

    def _tree_models(self, key, ch, lvl, out, part, deadline=None):
        """Runtime trees of one chunk: mat 20 = trunks / limbs, 21 = alpha-cut leaf sprites, 22 = a plain crown blob that
        only the sun-shadow pass draws (sprites would cast square shadows).  The trees are made TREE_SLICE at a time and the job stops once
        `deadline` has passed (a dense chunk at the finest level takes ~90 ms in one go); returns True when the meshes are in `out`."""
        job = self._tj.get(key)
        if job is None or job["lvl"] != lvl:
            if job:
                self._cancel_tree(key)
            w = self.world
            ti = np.asarray(ch["t"], np.int64)
            tk = getattr(w, "tree_keep", None)
            tr = w.trees[ti[tk[ti]] if tk is not None else ti]
            S = w.chunk
            own = (np.floor(tr[:, 0] / S) == key[0]) & (np.floor(tr[:, 1] / S) == key[1])      # a tree near an edge is listed by both chunks
            tr = tr[own]
            if not len(tr) or gl3d.tree_pack() is None:
                self._tj.pop(key, None)
                return True
            rows = np.c_[tr, w.th_v(tr[:, 0], tr[:, 1])].tolist()
            ts = getattr(w, "tree_state", None)
            if ts:                                           # felled trees are gone (they lie as models of their own), shed ones are bare
                sd = getattr(w, "shedding", {})
                rows = [r + [ts.get((r[0], r[1]), (0,))[0] == 1] for r in rows if ts.get((r[0], r[1]), (0,))[0] != 2 and (r[0], r[1]) not in sd]
            else:
                rows = [r + [False] for r in rows]
            # Attach tree grates / stone surrounds / cast-iron grilles for urban trees on paved sidewalks & plazas.
            if lvl >= 3 and rows:
                paved_areas = []
                green_areas = []
                for entry in ch.get("a", ()):
                    ai, ks = entry if isinstance(entry, tuple) else (entry, None)
                    a = w.areas[ai]
                    ak = a.get("kind")
                    if ak in ("plaza", "square", "pedestrian", "promenade"):
                        paved_areas.append((a, ks))
                    elif ak in ("park", "grass", "wood", "scrub", "cemetery", "farmland", "pitch", "playground"):
                        green_areas.append((a, ks))
                rs_tiles = getattr(w, "road_surface_tiles", None)
                def _in_area(ax, az, alist):
                    for a, ks in alist:
                        bb = a.get("bb")
                        if bb and not (bb[0] <= ax <= bb[2] and bb[1] <= az <= bb[3]):
                            continue
                        v = a.get("v")
                        tri = a.get("tri")
                        if v and tri:
                            it = range(len(tri) // 3) if ks is None else ks
                            for k in it:
                                p0 = v[tri[3 * k]]
                                p1 = v[tri[3 * k + 1]]
                                p2 = v[tri[3 * k + 2]]
                                d1 = (p1[0] - p0[0]) * (az - p0[1]) - (p1[1] - p0[1]) * (ax - p0[0])
                                d2 = (p2[0] - p1[0]) * (az - p1[1]) - (p2[1] - p1[1]) * (ax - p1[0])
                                d3 = (p0[0] - p2[0]) * (az - p2[1]) - (p0[1] - p2[1]) * (ax - p2[0])
                                if not ((d1 < 0.0 or d2 < 0.0 or d3 < 0.0) and (d1 > 0.0 or d2 > 0.0 or d3 > 0.0)):
                                    return True
                    return False
                for r in rows:
                    tx, tz, rad, kind = r[0], r[1], r[2], r[3]
                    if int(kind) == treegen.BUSH_KIND or rad >= 5.0:
                        r.append(None)
                        continue
                    on_sidewalk = False
                    if rs_tiles:
                        h_cm = w._road_surface_height(tx, tz)
                        on_sidewalk = h_cm is not None and 14 <= h_cm <= 28
                    else:
                        on_sidewalk = bool(w.kerb(tx, tz))
                    on_plaza = (not on_sidewalk) and bool(paved_areas) and _in_area(tx, tz, paved_areas)
                    if (on_sidewalk or on_plaza) and not (green_areas and _in_area(tx, tz, green_areas)):
                        gy_surf = w.ground_y(tx, tz)
                        r[4] = gy_surf
                        r.append((treegen.grate_style_at(tx, tz, is_plaza=on_plaza), gy_surf + 0.004))
                    else:
                        r.append(None)
            job = self._tj[key] = {"lvl": lvl, "rows": rows, "i": 0, "p": {20: [], 21: [], 22: []}}
        rows, acc = job["rows"], job["p"]
        if deadline is not None:
            if "future" not in job:
                job["future"] = self._prep_ex.submit(self._tree_arrays,rows,lvl)
                return False
        if "future" in job:
            if not job["future"].done():
                return False
            ready = job.setdefault("ready", {})
            batches = job["future"].result()
            for mat, (arrays, lo, hi) in batches.items():
                if mat in ready:
                    continue
                if os.name == "nt" and len(arrays[0]) >= 16384:
                    from renderer_v2.upload import Upload
                    if "upload" not in job:
                        job["upload"] = Upload(arrays)
                    model = job["upload"].advance(deadline)
                    if model is None:
                        return False
                    del job["upload"]
                    ready[mat] = gl3d.bind_tree_model(model)
                else:
                    ready[mat] = gl3d.tree_model(*arrays)
                if deadline is not None and time.perf_counter() >= deadline:
                    return False
            # _retree supplies a new temporary output on every call. Publish
            # trunks, leaves and their shadow together after the last upload.
            for mat, (_, lo, hi) in batches.items():
                part[2], part[3] = min(part[2], lo), max(part[3], hi)
                if ready[mat] is not None:
                    out[mat] = ready[mat]
            acc = {}
        while "future" not in job:                              # synchronous fallback
            i0 = job["i"]
            sl = rows[i0:i0 + TREE_SLICE]
            job["i"] = i0 + len(sl)
            sol, crd = treegen.place(sl, lvl)
            got = {20: sol, 21: crd, 22: treegen.place([r for r in sl if len(r) < 6 or not r[5]], 1, shadow=True)[0] if lvl > TREE_FAR else None}
            for mat, arr in got.items():
                if arr is not None:
                    acc[mat].append(arr)
            if job["i"] >= len(rows):
                break
            if deadline is not None and time.perf_counter() > deadline:
                return False
        del self._tj[key]
        w = self.world
        for mat, lst in acc.items():
            if not lst:
                continue
            pos, uv, col = (np.concatenate([a[k] for a in lst]) for k in range(3))
            part[2], part[3] = min(part[2], float(pos[:, 1].min())), max(part[3], float(pos[:, 1].max()))
            m = gl3d.tree_model(pos, uv, col)
            if m is not None:
                out[mat] = m
        if len(part) > 5:
            part[5] = lvl
        else:
            part.append(lvl)
        return True

    def _tree_want(self, key, lite):
        """Tree detail level a chunk should have: by its distance from the avatar (the same for the top-down and the chase view)."""
        if self.focus is None:
            return TREE_FAR if lite else TREE_NEAR
        S, (fx, fy) = self.world.chunk, self.focus
        gap = math.hypot(max(key[0] * S - fx, 0.0, fx - (key[0] + 1) * S), max(key[1] * S - fy, 0.0, fy - (key[1] + 1) * S))
        # Match the building projection, including zoom, altitude and the
        # reduced resolution of secondary views. Keep the existing tree fades.
        stream = getattr(self, "building_stream", None)
        scale = stream.scale if stream else 1.
        gap = math.hypot(gap, max(0., getattr(self, "eye_height", 0.) - 20.)) / (self.tree_k * scale)
        for r, lv in TREE_RINGS:
            if gap < r:
                return lv
        return TREE_FAR

    def _end_tree_fade(self, key):
        previous = self.tree_fades.pop(key, None)
        if previous:
            for model in previous[1]:
                gl3d.free_model(model)

    def _begin_tree_fade(self, key, old, new, lvl):
        self._end_tree_fade(key)
        if self.tree_lvl.get(key) != lvl and 21 in old and 21 in new:
            models = [old.pop(mat) for mat in (20, 21) if mat in old]
            from renderer_v2.streaming import sweep
            size = self.world.chunk
            x, z = key[0]*size, key[1]*size
            fx, fz = self.focus or (x, z)
            box = ((x-10, 0., z-10), (x+size+10, 0., z+size+10))
            params = sweep([box], (fx, 0., fz), lvl > self.tree_lvl.get(key, 0), 40., 0.)
            self.tree_fades[key] = time.perf_counter(), models, params

    def _retree(self, key, lvl, deadline=None):
        """Swap only the tree meshes of a loaded chunk for another level of detail (the rest of the chunk stays)."""
        ch = self.world.chunks.get(key)
        e = self.meshes.get(key)
        if not ch or not e:
            return True
        new, tmp = {}, [None, None, 1e9, -1e9]
        if not self._tree_models(key, ch, lvl, new, tmp, deadline):
            return False
        self._begin_tree_fade(key, e[0], new, lvl)
        for mat in (20, 21, 22):
            old = e[0].pop(mat, None)
            if old is not None:
                gl3d.free_model(old)
        e[0].update(new)
        self.caster_changed(key)
        self.tree_lvl[key] = lvl
        return True

    def _drop_part(self, key):
        if key in self.uploads:
            self.uploads.pop(key).cancel()
        if self.building_stream:
            self.building_stream.preparing.pop(key, None)
        self._cancel_tree(key)
        for f in self._prep.pop(key, {}).values():
            f.cancel()
        part = self._part.pop(key, None)
        if part:
            for m in part[0].values():
                gl3d.free_model(m)

    def caster_changed(self, key):
        self.shadow_revision += 1
        self.recent.append((self.shadow_revision,self.world.chunks[key].get("bb")))
        if len(self.recent) > 256:
            del self.recent[:128]

    def loaded_near(self, since, x0, z0, x1, z1):
        """Did a caster in the box change after this revision? None if the log is too short."""
        if not self.recent or self.recent[0][0] > since + 1:
            return None
        for n, bb in reversed(self.recent):
            if n <= since:
                break
            if bb is None or (bb[2] >= x0 and bb[0] <= x1 and bb[3] >= z0 and bb[1] <= z1):
                return True
        return False

    def get_ground(self, key):
        e = self.ground.get(key)
        if e:
            e[1] = self.frame
            return e[0]
        return None

    def get_ground_model(self, key):
        e = self.ground.get(key)
        if e:
            e[1] = self.frame
            return e[2]
        return None

    def reload_near(self, x, y):
        """Drop uploaded chunk meshes around (x, y) so they reload with broken props hidden."""
        for key in list(self.meshes):
            ch = self.world.chunks.get(key)
            bb = ch.get("bb") if ch else None
            if bb is None or (bb[0] - 5 < x < bb[2] + 5 and bb[1] - 5 < y < bb[3] + 5):
                self.stale.add(key)                              # old meshes stay on screen until the new ones are complete (freeing them made the chunk blink out)
                self._drop_part(key)

    def tree_changed(self, x, y):
        """A tree at (x, y) was stripped or felled: redo the tree meshes of its chunk (the rest of the chunk stays)."""
        if getattr(self.world, "version", 0) < TREES_FROM:
            return self.reload_near(x, y)
        S = self.world.chunk
        key = (int(x // S), int(y // S))
        self._cancel_tree(key)
        self._end_tree_fade(key)
        self._tree_dirty.add(key)

    def get_meshes(self, key):
        e = self.meshes.get(key)
        if e:
            e[1] = self.frame
            return e[0]
        return None

    def update(self, wanted, want_meshes, budget_ms=8.0, lite=()):
        """lite: keys loaded at low quality (no facade/road detail, no graffiti) until they leave the set, then reloaded in full."""
        self.frame += 1
        t0 = time.perf_counter()
        if len(wanted):
            roadwear.place(self.world, wanted[0])
            runoff.place(self.world, wanted[0])
        # Prepare independent ground maps while the render thread uploads
        # earlier chunks. Let the first job initialize the shared yard index.
        if self.terrain and hasattr(self.world,"_yard_blocks"):
            for key in list(self._terrain_jobs):
                if key not in wanted:
                    self._terrain_jobs.pop(key).cancel()
            for key in wanted:
                if len(self._terrain_jobs) >= 4:
                    break
                if key in self.ground or key in self.bad or key in self._terrain_jobs:
                    continue
                if not self._baking or self._baking[0] != key:
                    self._terrain_jobs[key] = self.terrain.submit(self._terrain,key)
        # Mesh reads and filtering do not depend on the ground texture. Get
        # them moving while the first ground map is still being rasterized.
        if want_meshes and self.terrain and budget_ms < 20 and len(self._part) < PARTS:
            for key in wanted:
                if len(self._part) >= PARTS or time.perf_counter()-t0 >= budget_ms*.001:
                    break
                # Include upgrades in distance order. Filling every slot with
                # new outer chunks would starve a closer tree or street.
                if key in self._part or key in self.bad or key not in self.world.chunks:
                    continue
                if key not in self.meshes or key in self.stale or (key in self.lite_keys and key not in lite):
                    self._mesh_part(key,key in lite,True)
        if self.building_stream and self.building_stream.fades:
            from renderer_v2.streaming import SWEEP_SECONDS
            for key, (start, _, _) in list(self.building_stream.fades.items()):
                if t0-start >= SWEEP_SECONDS:
                    self.building_stream.end_fade(key)
        for key, (start, _, _) in list(self.tree_fades.items()):
            if t0-start >= TREE_BLEND:
                self._end_tree_fade(key)
        n = 0
        if self._baking is not None and self._baking[0] in wanted:       # finish the half-painted chunk first: a turn of the camera must not throw it away
            self._bake(self._baking[0], t0 + budget_ms / 1000.0)
            n = 1
        for key in wanted:
            need_g = key not in self.ground and key not in self.bad
            up = key in self.meshes and ((key in self.lite_keys and key not in lite) or key in self.stale)           # came close: swap the low-quality meshes for full ones
            need_m = want_meshes and (key not in self.meshes or up) and key not in self.bad and key in self.world.chunks
            if key in self.ground:
                self.ground[key][1] = self.frame
            if key in self.meshes:
                self.meshes[key][1] = self.frame
            if key in self.meshes and key not in self._part and self.tree_lvl.get(key) is not None:
                want = self._tree_want(key, key in lite)
                if key in self._tj and want == self.tree_lvl[key] and key not in self._tree_dirty:
                    self._cancel_tree(key)
                run = self._lite_run[key] = self._lite_run.get(key, 0) + 1 if want < self.tree_lvl[key] else 0
                dirty = key in self._tree_dirty
                if (dirty or (self.tree_lvl[key] != want and (want > self.tree_lvl[key] or run >= TREE_DOWN_AFTER))) and not need_m:
                    if n and (time.perf_counter() - t0) * 1000 > budget_ms:
                        break
                    if not self._retree(key, self.tree_lvl[key] if dirty else want, t0 + budget_ms / 1000.0):      # approaching: sprites at once; receding: silhouettes after a while
                        if len(self._tj) < PARTS and time.perf_counter()-t0 < budget_ms*.001:
                            continue
                        break
                    self._tree_dirty.discard(key)
                    n += 1
            if not (need_g or need_m):
                continue
            if n and (time.perf_counter() - t0) * 1000 > budget_ms:
                break
            try:
                # Keep the half-painted texture when a worker yields or the
                # camera turns. Use remaining time to upload independent meshes.
                if need_g and not (self.terrain and self._baking and self._baking[0] in wanted):
                    self._bake(key, t0 + budget_ms / 1000.0)
                if need_g and time.perf_counter() - t0 >= budget_ms * .001:
                    break
                if need_m:
                    if key not in self._part and len(self._part) >= PARTS:
                        continue
                    if not self._load_meshes(key, key in lite, t0 + budget_ms / 1000.0):
                        if time.perf_counter() - t0 > budget_ms / 1000.0:
                            break                                # unfinished: carries on next frame
                        continue                                 # waits for the prep thread: the next chunks get ready meanwhile
            except Exception as e:  # noqa: BLE001 - never let one chunk kill the game
                self.errors += 1
                self.bad.add(key)
                if self._baking is not None and self._baking[0] == key:
                    self._abandon_bake()
                print(f"[stream] chunk {key} failed: {e}")
            n += 1
        for k in list(self._tj):
            if k not in wanted and k not in self._part:
                self._cancel_tree(k)
        if self._baking is not None and self._baking[0] not in wanted:
            self._abandon_bake()                                 # walked away from a half-painted chunk
        for key in list(self._part):
            if key not in wanted or (key in self.meshes and key in self.lite_keys and key in lite and key not in self.stale):
                self._drop_part(key)                             # left the chunk or reversed an unfinished upgrade
        # Build at most 1 deferred nearby grass chunk when within 90 m and frame budget remains
        gp = getattr(self, "_grass_pending", None)
        available = self.grass_stream is None or self.grass_stream.poll(self)
        if available and gp and self.focus is not None and (time.perf_counter() - t0) * 1000 < budget_ms:
            fx_, fy_ = self.focus
            S = self.world.chunk
            lim_ = 90.0 + S * 0.72
            for gk in list(gp):
                ge = self.ground.get(gk)
                if ge is None:
                    gp.discard(gk)
                    continue
                if math.hypot((gk[0] + 0.5) * S - fx_, (gk[1] + 0.5) * S - fy_) <= lim_:
                    gp.discard(gk)
                    if (self.detail or hasattr(self.world, "lawns")) and os.name == "nt":
                        if self.grass_stream is None:
                            from renderer_v2.grass_stream import GrassStream
                            self.grass_stream = GrassStream(self.size)
                        self.grass_stream.request(gk, ge, self.detail)
                    else:
                        self.grass[gk] = grass.build_chunk(self.world, gk, ge[0], self.detail)
                    break
        self._evict()
        if self.building_stream and want_meshes and (time.perf_counter()-t0)*1000 < budget_ms:
            self.building_stream.update(self, wanted, t0 + budget_ms / 1000.)
        self._purge_decals()
        self._flush_decals()

    def _evict(self):
        if len(self.ground) > self.max_ground:
            for key, e in sorted(self.ground.items(), key=lambda kv: kv[1][1])[: len(self.ground) - self.max_ground]:
                if e[1] < self.frame - 2:
                    self._recycle_ground_rt(e[0])
                    gl3d.free_model(e[2])
                    del self.ground[key]
                    gm = self.grass.pop(key, None)
                    if gm is not None:
                        gl3d.free_model(gm)
        if len(self.meshes) > self.max_mesh:
            ultra = getattr(self.world, "_ultra", None)
            for key, e in sorted(self.meshes.items(), key=lambda kv: kv[1][1])[: len(self.meshes) - self.max_mesh]:
                if e[1] < self.frame - 2 and key not in self._part:
                    for m in e[0].values():
                        gl3d.free_model(m)
                    if self.building_stream:
                        self.building_stream.forget(key)
                    if ultra is not None:
                        ch = self.world.chunks.get(key)
                        if ch:
                            offs = [off for off, _ in ch.get("m", {}).values() if off >= 1 << 44]
                            if offs:
                                ultra.evict(offs)
                    del self.meshes[key]
                    self.caster_changed(key)
                    self.lite_keys.pop(key,None)
                    self._mesh_ver = getattr(self, "_mesh_ver", 0) + 1
                    self._end_tree_fade(key)
                    self.tree_lvl.pop(key, None)
                    self._lite_run.pop(key, None)
                    self._cancel_tree(key)

    # ---- decals: skid marks, blood, scorch burn into the ground textures and persist
    def add_decal(self, d):
        """d = ('l', x1,y1,x2,y2, halfwidth, rgba) or ('d', x,y,r, rgba)."""
        S = self.world.chunk
        x, y = (d[1], d[2])
        key = (math.floor(x / S), math.floor(y / S))
        hist = self.decals.setdefault(key, [])
        if len(hist) < 700:
            hist.append(d)
            self._decal_ver = getattr(self, "_decal_ver", 0) + 1
            if self.clock is not None and d[0] == "d":
                self.born[id(d)] = self.clock.minutes
        self.pending.setdefault(key, []).append(d)

    DECAL_MIN = 20.0

    def _purge_decals(self):
        """Blood and scorch blobs disappear DECAL_MIN in-game minutes after they were made (skid lines stay)."""
        if self.clock is None or not self.born:
            return
        self._purge_t += 1
        if self._purge_t < 30:
            return
        self._purge_t = 0
        now = self.clock.minutes
        baked = not getattr(self.world, "roads3d", False)
        for key, hist in self.decals.items():
            old = [d for d in hist if now - self.born.get(id(d), now) > self.DECAL_MIN]
            if not old:
                continue
            gone = {id(d) for d in old}
            hist[:] = [d for d in hist if id(d) not in gone]
            self._decal_ver = getattr(self, "_decal_ver", 0) + 1
            for i in gone:
                self.born.pop(i, None)
            e = self.ground.get(key)
            if baked and e:                                   # the texture has them burnt in: rebake without
                self._recycle_ground_rt(e[0])
                gl3d.free_model(e[2])
                del self.ground[key]
                gm = self.grass.pop(key, None)
                if gm is not None:
                    gl3d.free_model(gm)

    def _flush_decals(self):
        if not self.pending:
            return
        if getattr(self.world, "roads3d", False):          # decals are drawn as 3D quads above the road instead
            self.pending.clear()
            return
        S, M = self.world.chunk, self.world.margin
        done = 0
        for key in list(self.pending):
            ds = self.pending.pop(key)
            e = self.ground.get(key)
            if not e:
                continue
            rt = e[0]
            rl.begin_texture_mode(rt)
            rl.begin_mode_2d(rl.Camera2D(rl.Vector2(0, 0), rl.Vector2(key[0] * S - M, key[1] * S - M), 0.0, PPM))
            for d in ds:
                draw_decal(d)
            rl.end_mode_2d()
            rl.end_texture_mode()
            rl.gen_texture_mipmaps(rt.texture)
            done += 1
            if done >= 3:
                break


# ------------------------------------------------------------------ overview / minimap
def bake_overview(world, size, path, progress=None, loading=None):
    """Whole city in one texture (far LOD, minimap, map). Cached as PNG. Returns (texture, width)."""
    P = progress or (lambda f, note="": None)
    stamp = f"{int(world.stamp)}"
    while size >= 1024:
        sizeh = int(round(size * world.hy / world.hx))
        png = f"{path}_{size}_{stamp}c.png"          # "c": bumped when building shadows changed ("b": face culling fix)
        if os.path.exists(png) and os.path.exists(png + ".ok"):
            try:
                data = open(png, "rb").read()
                if len(data) >= int(open(png + ".ok").read().strip()):
                    def decode():
                        return rl.load_image_from_memory(".png", data, len(data))
                    img = loading(decode) if loading is not None else decode()
                    if rl.is_image_valid(img) and img.width == size and img.height == sizeh:
                        tex = rl.load_texture_from_image(img)
                        rl.unload_image(img)
                        P(1.0, "cached")
                        break
            except Exception:  # noqa: BLE001 - corrupt cache -> rebake
                pass
        rt = rl.load_render_texture(size, sizeh)
        if not rl.is_render_texture_valid(rt):
            size //= 2
            continue
        cam = rl.Camera2D(rl.Vector2(0, 0), rl.Vector2(-world.hx, -world.hy), 0.0, size / (2 * world.hx))
        first = [True]

        def pass_(fn, items, step, label, lo, hi):
            for i in range(0, max(1, len(items)), step):
                rl.begin_texture_mode(rt)
                if first[0]:
                    rl.clear_background(rl.Color(*GROUND, 255))
                    first[0] = False
                rl.begin_mode_2d(cam)
                fn(items[i:i + step])
                rl.end_mode_2d()
                rl.end_texture_mode()
                P(lo + (hi - lo) * min(1.0, (i + step) / max(1, len(items))), label)

        def f_areas(chunk):
            for a in chunk:
                fill_tris(a["v"], a["tri"], world.area_style[a["kind"]][1])

        def f_water(chunk):
            for w in chunk:
                for (x1, y1), (x2, y2) in zip(w["pts"], w["pts"][1:]):
                    seg(x1, y1, x2, y2, w["w"] / 2, (86, 146, 198))

        def f_roads(chunk):
            for rd in chunk:
                hw = max(rd["w"] / 2, 1.1 if rd["cls"] in ("footway", "path", "steps", "cycleway") else 2.0)
                col = road_col(rd["cls"]) if rd["drive"] else (214, 208, 196)
                p = rd["pts"]
                for (x1, y1), (x2, y2) in zip(p, p[1:]):
                    seg(x1, y1, x2, y2, hw, col)

        def f_bld(chunk):
            for b in chunk:
                fill_tris(b["v"], b["tri"], (176, 164, 154))

        def f_trees(chunk):
            for t in chunk:
                disc(t[0], t[1], 2.4, (84, 132, 70, 140), 6)

        pass_(f_areas, world.areas, 60, "land use & parks", 0.0, 0.2)
        pass_(f_water, world.wlines, 200, "rivers", 0.2, 0.25)
        pass_(f_roads, [r for r in world.roads if not r["bridge"] and not r.get("worn")], 160, "roads", 0.25, 0.55)
        pass_(f_roads, [r for r in world.roads if r["bridge"]], 160, "bridges", 0.55, 0.6)
        pass_(f_bld, world.buildings, 128, "buildings", 0.6, 0.85)
        pass_(f_trees, world.trees[::3], 500, "trees", 0.85, 0.92)
        P(0.93, "saving the map")
        img = rl.load_image_from_texture(rt.texture)
        rl.image_flip_vertical(img)
        def save_png():
            try:
                rl.export_image(img, png)
                with open(png + ".ok", "w") as f:
                    f.write(str(os.path.getsize(png)))
            except Exception:  # noqa: BLE001 - cache is optional
                pass

        if loading is None:
            save_png()
        else:
            loading(save_png)
        tex = rl.load_texture_from_image(img)
        rl.unload_image(img)
        rl.unload_render_texture(rt)
        break
    else:
        raise RuntimeError("cannot create the overview texture")
    rl.gen_texture_mipmaps(tex)
    rl.set_texture_filter(tex, rl.TEXTURE_FILTER_TRILINEAR)
    rl.set_texture_filter(tex, rl.TEXTURE_FILTER_ANISOTROPIC_4X)
    rl.set_texture_wrap(tex, rl.TEXTURE_WRAP_CLAMP)
    return tex, size
