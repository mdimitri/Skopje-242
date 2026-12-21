"""One persistent RGBA8 packed-depth atlas. Tiles and matrices are updated together."""
import math

import numpy as np
import pyray as rl

import gl3d

TILE = 2048
# World radii, movement before refresh, maximum light direction drift.
RINGS = ((48., 9., .002), (195., 36., .006), (660., 130., .014))
BOX = np.array([[0, 0, 0], [1, 0, 0], [1, 0, 1], [0, 0, 1],
                [0, 1, 0], [1, 1, 0], [1, 1, 1], [0, 1, 1]], np.float32)
FACES = [4,5,6,4,6,7,0,1,5,0,5,4,1,2,6,1,6,5,2,3,7,2,7,6,3,0,4,3,4,7]


def fit(light, center, radius):
    from sunshadow import _look_at, _ortho
    view = _look_at(center + light * (radius + 360), center)
    # Snap in the light basis. Rounding world XZ instead still lets the shadow crawl.
    pitch = 2 * radius / TILE
    view[:2, 3] = np.round(view[:2, 3] / pitch) * pitch
    proj = _ortho(-radius, radius, -radius, radius, 1., 2 * radius + 720.)
    return view, proj


def casters(owner, renderer, x, z, pad):
    from sunshadow import SKIP_MATS
    for key, (models, _) in owner.st.meshes.items():
        bb = owner.world.chunks.get(key, {}).get("bb")
        if bb is not None and bb[2] >= x-pad and bb[0] <= x+pad and bb[3] >= z-pad and bb[1] <= z+pad:
            for mat, model in models.items():
                if mat not in SKIP_MATS:
                    yield model.meshes[0]
    art = getattr(renderer, "cmp_art", None)
    if getattr(art, "cells", None):
        for _, pieces in art.cells.values():
            for x0, z0, x1, z1, model in pieces:
                if x1 >= x-pad and x0 <= x+pad and z1 >= z-pad and z0 <= z+pad:
                    yield model.meshes[0]
    board = owner._billboard_shadow_mesh(x, z, pad)
    if board is not None:
        yield board


def draw_tile(owner, tile, view, proj, meshes):
    from sunshadow import _mat
    x, y, size = tile
    rl.begin_texture_mode(owner.rt)
    rl.rl_viewport(x, y, size, size)
    rl.rl_enable_scissor_test()
    rl.rl_scissor(x, y, size, size)
    rl.clear_background(rl.Color(255, 0, 0, 255))
    rl.begin_mode_3d(owner.cam)
    try:
        rl.rl_set_matrix_projection(_mat(proj))
        rl.rl_set_matrix_modelview(_mat(view))
        rl.rl_disable_backface_culling()
        ident = rl.matrix_identity()
        for mesh in meshes:
            rl.draw_mesh(mesh, owner.mat, ident)
        rl.rl_draw_render_batch_active()
    finally:
        rl.end_mode_3d()
        rl.rl_disable_scissor_test()
        rl.end_texture_mode()


class Atlas:
    def __init__(self):
        self.rings = [None] * 3
        self.lamps = [None] * 4
        self.blocks = None
        self.region = None
        self.frame = 0

    def close(self):
        gl3d.free_model(self.blocks)
        self.blocks = None

    def skyline(self, world, x, z, radius):
        # Use the same conservative per-building bounds as the far facade pass.
        s = world.chunk
        region = (math.floor(x/s), math.floor(z/s), radius)
        if region != self.region:
            reach = math.ceil((radius + 420.) / s)
            bounds = [record[:2] for i in range(region[0]-reach, region[0]+reach+1)
                      for j in range(region[1]-reach, region[1]+reach+1)
                      for record in world.chunks.get((i, j), {}).get("lod", ())]
            self.close()
            if bounds:
                lo, hi = np.asarray(bounds, np.float32).transpose(1, 0, 2)
                pos = (lo[:, None] + BOX[FACES] * (hi-lo)[:, None]).reshape(-1, 3)
                self.blocks = gl3d.make_model(pos, np.zeros((len(pos), 2), np.float32),
                                              np.full((len(pos), 4), 255, np.uint8))
            self.region = region
        return [self.blocks.meshes[0]] if self.blocks is not None else []

    def update(self, owner, renderer, light, strength, color, x, z):
        self.frame += 1
        world = owner.world
        ground = world.ground_y(x, z)
        flight = getattr(renderer, "view_far", 0) > 1200
        version = owner.st.mesh_loaded
        # The outer tile is independent of mesh residency. Keep its silhouette through evictions.
        for i, (radius, step, drift) in enumerate(RINGS):
            if i == 2 and flight:
                radius = 1750.
            old = self.rings[i]
            if old is not None:
                cx, cz, last, r, rev, frame, vp = old
                if (r == radius and math.hypot(cx-x, cz-z) < step and np.max(np.abs(light-last)) < drift
                        and (i == 2 or (rev == version and self.frame-frame < 180) or self.frame-frame < 8)):
                    continue
            center = np.array([x, ground + (8 if i == 0 else 28), z])
            view, proj = fit(light, center, radius)
            if i == 2:
                city = getattr(renderer, "farview", None)
                meshes = city.shadow_meshes(x,z,radius+320.) if city and city.roots else self.skyline(world,x,z,radius)
            else:
                meshes = casters(owner, renderer, x, z, radius + 125.)
            draw_tile(owner, ((i % 2)*TILE, (i // 2)*TILE, TILE), view, proj, meshes)
            self.rings[i] = (x, z, light, radius, version, self.frame, proj @ view)
        self.local(owner, renderer, x, z, version)
        owner.L, owner.strength, owner.center = light, strength, (x, z)
        owner.vp = self.rings[1][-1]
        gl3d._sun_state.update(nearVP=self.rings[0][-1], farVP=self.rings[2][-1],
                               farRadius=self.rings[2][3], shadowLamps=[l[0] if l and l[1] >= 0 else (0.,)*4 for l in self.lamps])
        gl3d.set_sun(light, strength, owner.vp, 1./TILE, .17/1109., color)

    def local(self, owner, renderer, x, z, version):
        # Four stable downward spot projections. Match by lamp position even when grid order changes.
        pos = gl3d._lamp_state["pos"]
        candidates = [tuple(pos[i:i+4]) for i in range(0, len(pos), 4)]
        retained = {l[0] for l in self.lamps if l}
        def score(l):
            return math.hypot(l[0]-x, l[2]-z) - (6 if l in retained else 0)
        wanted = sorted(set(candidates), key=lambda l: (score(l),l))[:4]
        self.lamps = [l if l and l[0] in wanted else None for l in self.lamps]
        for lamp in wanted:
            if lamp in retained:
                continue
            self.lamps[self.lamps.index(None)] = (lamp, -1, -999)
        for i, item in enumerate(self.lamps):
            if item is None:
                continue
            lamp, rev, frame = item
            if rev >= 0 and self.frame-frame < 180 and (rev == version or self.frame-frame < 16
                    or owner.st.loaded_near(rev, lamp[0]-lamp[3], lamp[2]-lamp[3],
                                            lamp[0]+lamp[3], lamp[2]+lamp[3]) is False):
                continue
            lx, ly, lz, reach = lamp
            # Camera looking down -Y with +Z up. Shader uses the same 2.5 tangent.
            view = np.array([[1,0,0,-lx], [0,0,1,-lz], [0,1,0,-ly], [0,0,0,1]], float)
            proj = np.array([[.4,0,0,0], [0,.4,0,0], [0,0,-1.02,-1.01], [0,0,-1,0]], float)
            size = TILE//2
            tile = (TILE + (i%2)*size, TILE + (i//2)*size, size)
            draw_tile(owner, tile, view, proj, casters(owner, renderer, lx, lz, reach+2))
            self.lamps[i] = (lamp, version, self.frame)
            break  # admit one local refresh per frame
