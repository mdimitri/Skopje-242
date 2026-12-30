"""One persistent RGBA8 packed-depth atlas. Tiles and matrices are updated together."""
import math

import numpy as np
import pyray as rl
from renderer_v2.motion import CHANGED
import raylib as RL

import gl3d
from frame_native import kernels, bind_graphics

driver = bind_graphics(RL)

TILE = 2048
# World radii, movement before refresh, maximum light direction drift.
RINGS = ((48., 9., .002), (195., 36., .006), (660., 130., .014))
BOX = np.array([[0, 0, 0], [1, 0, 0], [1, 0, 1], [0, 0, 1],
                [0, 1, 0], [1, 1, 0], [1, 1, 1], [0, 1, 1]], np.float32)
FACES = [4,5,6,4,6,7,0,1,5,0,5,4,1,2,6,1,6,5,2,3,7,2,7,6,3,0,4,3,4,7]


def lamp_tile(i):
    if i < 4:
        return TILE+(i%2)*640, TILE+(i//2)*640, 640
    return 3328+(i%2)*192, TILE+((i-4)//2)*192, 192


def beam_tile(i):
    if i < 4:
        return TILE+i*512, 3584, 512
    return 3712+(i%2)*192, TILE+((i-4)//2)*192, 192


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
                if mat not in SKIP_MATS and mat not in (18, 19):  # omit facade relief and clutter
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


def draw_depth(mesh):
    RL.rlEnableVertexArray(mesh.vaoId)
    if mesh.indices:
        RL.rlDrawVertexArrayElements(0, mesh.triangleCount*3, rl.ffi.NULL)
    else:
        RL.rlDrawVertexArray(0, mesh.vertexCount)


def draw_tile(owner, tile, view, proj, meshes, moving=(), clear=True):
    from sunshadow import _mat
    x, y, size = tile
    rl.begin_texture_mode(owner.rt)
    rl.rl_viewport(x, y, size, size)
    rl.rl_enable_scissor_test()
    rl.rl_scissor(x, y, size, size)
    if clear:
        rl.clear_background(rl.Color(255, 0, 0, 255))
    # Only material callbacks read raylib's camera matrices. Direct draws
    # supply their own MVP and need just the depth test in this 2D pass.
    material = callable(meshes)
    if material:
        rl.begin_mode_3d(owner.cam)
    else:
        RL.rlEnableDepthTest()
    try:
        rl.rl_disable_backface_culling()
        if material:
            rl.rl_set_matrix_projection(_mat(proj))
            rl.rl_set_matrix_modelview(_mat(view))
            meshes(owner.mat)
            meshes = ()
        # The depth shader only needs position and MVP. Keep the shader bound
        # across casters instead of rebinding a full material for every part.
        vp = _mat(proj @ view)
        shader = owner.mat.shader
        loc = shader.locs[RL.SHADER_LOC_MATRIX_MVP]
        RL.rlEnableShader(shader.id)
        try:
            RL.rlSetUniformMatrix(loc, vp)
            if driver:
                driver.depth(meshes)
            else:
                for mesh in meshes:
                    draw_depth(mesh)
            if moving and owner.atlas.use_packed:
                owner.atlas.packed.draw(moving, loc, vp)
            elif moving:
                groups = {}
                for mesh, transform in moving:
                    groups.setdefault(mesh.vaoId, []).append((mesh, transform))
                matrices = rl.ffi.new("Matrix[64]")
                for vao, parts in groups.items():
                    mesh = parts[0][0]
                    if len(parts) == 1 or mesh.indices:
                        for _, transform in parts:
                            RL.rlSetUniformMatrix(loc, RL.MatrixMultiply(transform, vp))
                            draw_depth(mesh)
                        continue
                    RL.rlEnableVertexArray(vao)
                    for start in range(0, len(parts), 64):
                        batch = parts[start:start+64]
                        for i, (_, transform) in enumerate(batch):
                            matrices[i] = RL.MatrixMultiply(transform, vp)
                        RL.rlSetUniformMatrices(loc, matrices, len(batch))
                        RL.rlDrawVertexArrayInstanced(0, mesh.vertexCount, len(batch))
        finally:
            RL.rlDisableVertexArray()
            RL.rlDisableShader()
        rl.rl_draw_render_batch_active()
    finally:
        if material:
            rl.end_mode_3d()
        else:
            RL.rlDisableDepthTest()
        rl.rl_disable_scissor_test()
        rl.end_texture_mode()


class ActorRanges:
    """Pack resident actor positions on the GPU so one depth draw can mix poses and models."""
    CAPACITY = 4 * 1024 * 1024  # vertices, 48 MiB

    @staticmethod
    def supported():
        import ctypes as c
        import os
        if os.name != "nt":
            return False
        from .native import I, U, P, gl
        count = I()
        gl("glGetIntegerv", None, U, P)(0x821D, c.byref(count))
        extension = gl("glGetStringi", c.c_char_p, U, U)
        return any(extension(0x1F03, i) == b"GL_ARB_shader_draw_parameters" for i in range(count.value))

    def __init__(self):
        from .native import I, U, P, Z, gl, buffer
        from .motion import LIVE
        self.live = LIVE
        self.bind = gl("glBindBuffer", None, U, U)
        self.copy = gl("glCopyBufferSubData", None, U, U, Z, Z, Z)
        self.multi = gl("glMultiDrawArrays", None, U, P, P, I)
        self.first = (I*64)()
        self.count = (I*64)()
        self.matrices = rl.ffi.new("Matrix[64]")
        import ctypes
        self.multi_address = ctypes.cast(self.multi, ctypes.c_void_p).value
        self.native = None
        self.ranges = {}
        self.end = 0
        self.vbo = buffer(0x8892, self.CAPACITY*12, usage=0x88E6)
        self.vao = RL.rlLoadVertexArray()
        RL.rlEnableVertexArray(self.vao)
        RL.rlEnableVertexBuffer(self.vbo)
        RL.rlSetVertexAttribute(0, 3, RL.RL_FLOAT, False, 12, 0)
        RL.rlEnableVertexAttribute(0)
        RL.rlDisableVertexBuffer()
        RL.rlDisableVertexArray()

    def close(self):
        from .native import delete
        RL.rlUnloadVertexArray(self.vao)
        delete(self.vbo)

    def prepare(self, actors):
        # Wrap only between frames. The generation changes when a VAO is recycled.
        if self.end > self.CAPACITY * .9:
            self.ranges.clear()
            self.end = 0
        copying = False
        ready = True
        for mesh, _ in actors:
            vao = mesh.vaoId
            entry = self.ranges.get(vao)
            if entry and self.live.get(vao) is entry[0]:
                if vao in CHANGED:
                    CHANGED.discard(vao)
                    if not copying:
                        self.bind(0x8F37, self.vbo)
                        copying = True
                    self.bind(0x8F36, mesh.vboId[0])
                    self.copy(0x8F36, 0x8F37, 0, entry[1]*12, entry[2]*12)
                continue
            CHANGED.discard(vao)
            n = mesh.vertexCount
            if mesh.indices or self.end+n > self.CAPACITY:
                ready = False
                break
            if not copying:
                self.bind(0x8F37, self.vbo)
                copying = True
            self.bind(0x8F36, mesh.vboId[0])
            self.copy(0x8F36, 0x8F37, 0, self.end*12, n*12)
            self.ranges[vao] = (self.live.setdefault(vao, object()), self.end, n)
            self.end += n
        if copying:
            self.bind(0x8F36, 0)
            self.bind(0x8F37, 0)
        self.native = None
        if ready and driver and actors:
            matrices = rl.ffi.new("Matrix[]", [m for _, m in actors])
            self.native = kernels.Shadows(memoryview(rl.ffi.buffer(matrices)).cast("f"),
                                          [self.ranges[mesh.vaoId] for mesh, _ in actors])
        return ready

    def draw(self, moving, loc, vp):
        if self.native is not None and driver:
            view = memoryview(rl.ffi.buffer(rl.ffi.addressof(vp))).cast("f")
            driver.actor_depth(self.native, self.vao, moving, loc, view, self.multi_address)
            return
        RL.rlEnableVertexArray(self.vao)
        for start in range(0, len(moving), 64):
            batch = moving[start:start+64]
            for i, (mesh, transform) in enumerate(batch):
                _, self.first[i], self.count[i] = self.ranges[mesh.vaoId]
                self.matrices[i] = RL.MatrixMultiply(transform, vp)
            RL.rlSetUniformMatrices(loc, self.matrices, len(batch))
            self.submit(len(batch))

    def submit(self, n):
        self.multi(4, self.first, self.count, n)


class Atlas:
    def __init__(self):
        self.static = None
        self.tiles = {}
        self.dirty = set()
        self.rings = [None] * 3
        self.lamps = [None] * 16
        self.beams = {}
        self.blocks = None
        self.region = None
        self.frame = 0
        self.packed = None
        self.use_packed = False

    def close(self):
        if self.packed:
            self.packed.close()
            self.packed = None
        if self.static:
            rl.unload_render_texture(self.static)
            self.static = None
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
            gl3d.free_model(self.blocks)
            self.blocks = None
            if bounds:
                lo, hi = np.asarray(bounds, np.float32).transpose(1, 0, 2)
                pos = (lo[:, None] + BOX[FACES] * (hi-lo)[:, None]).reshape(-1, 3)
                self.blocks = gl3d.make_model(pos, np.zeros((len(pos), 2), np.float32),
                                              np.full((len(pos), 4), 255, np.uint8))
            self.region = region
        return [self.blocks.meshes[0]] if self.blocks is not None else []

    def copy(self, owner, tile, save, beam=None):
        # Preserve both hardware Z and packed depth. Restoring just colour
        # would let a pedestrian behind a wall overwrite its shadow.
        from .native import I, U, gl
        x,y,s = tile
        a = (x,y,x+s,y+s)
        # Store lamps on the left and stationary beams on the right,
        # below the two directional backups.
        bx, by = (x if y == 0 else x - TILE), y
        if beam is not None:
            if beam < 4:
                bx, by = TILE + beam*s, TILE
            else:
                bx, by = TILE + ((beam-4)%6)*s, TILE+512+((beam-4)//6)*s
        b = (bx,by,bx+s,by+s)
        src,dst = owner.rt.id,self.static.id
        if not save:
            a,b,src,dst = b,a,dst,src
        bind = gl("glBindFramebuffer",None,U,U)
        bind(0x8CA8,src)
        bind(0x8CA9,dst)
        gl("glBlitFramebuffer",None,*([I]*8),U,U)(*a,*b,0x4100,0x2600)
        bind(0x8D40,0)

    def save(self, owner, tile, view, proj, x, z, reach):
        if self.static:
            self.copy(owner,tile,True)
            self.tiles[tile] = (view,proj,x,z,reach)
            self.dirty.discard(tile)

    def actors(self, owner, actors):
        for tile,(view,proj,x,z,reach) in self.tiles.items():
            if tile in self.dirty:
                self.copy(owner,tile,False)
                self.dirty.remove(tile)
            if self.use_packed and self.packed.native is not None:
                visible = self.packed.native.visible(x,z,reach)
            else:
                visible = [(mesh,M) for mesh,M in actors if (M.m12-x)**2+(M.m14-z)**2 < reach*reach]
            if not visible:
                continue
            self.dirty.add(tile)
            draw_tile(owner, tile, view, proj, (), visible, clear=False)

    def update(self, owner, renderer, light, strength, color, x, z, sim=None):
        import os
        if self.static is None and os.name == "nt":
            self.static = rl.load_render_texture(2*TILE,TILE+1536)
            if not rl.is_render_texture_valid(self.static):
                self.static = None
        self.frame += 1
        world = owner.world
        ground = world.ground_y(x, z)
        flight = getattr(renderer, "view_far", 0) > 1200
        version = getattr(owner.st,'shadow_revision',owner.st.mesh_loaded)
        # The outer tile is independent of mesh residency. Keep its silhouette through evictions.
        for i, (radius, step, drift) in enumerate(RINGS):
            if i == 2 and flight:
                radius = 1750.
            old = self.rings[i]
            if old is not None:
                cx, cz, last, r, rev, frame, vp = old
                age = self.frame - frame
                if r == radius and math.hypot(cx-x, cz-z) < step and np.max(np.abs(light-last)) < drift:
                    if i == 2 or age < 8:
                        continue
                    pad = radius + 125.
                    if age < 180 and (rev == version or owner.st.loaded_near(
                            rev, cx-pad, cz-pad, cx+pad, cz+pad) is False):
                        continue
            center = np.array([x, ground + (8 if i == 0 else 28), z])
            view, proj = fit(light, center, radius)
            if i == 2:
                city = getattr(renderer, "farview", None)
                if city and city.roots:
                    keys = list(city.shadow_keys(x,z,radius+320.))
                    meshes = lambda material: city.draw_roots(keys, material)
                else:
                    meshes = self.skyline(world,x,z,radius)
            else:
                meshes = casters(owner, renderer, x, z, radius + 125.)
            draw_tile(owner, ((i % 2)*TILE, (i // 2)*TILE, TILE), view, proj, meshes)
            if i < 2:
                self.save(owner,(i*TILE,0,TILE),view,proj,x,z,radius+24.)
            self.rings[i] = (x, z, light, radius, version, self.frame, proj @ view)
        # The first four slots hold the high-resolution maps, player beams first.
        driving = sim is not None and sim.mode == "car" and not flight and getattr(renderer, "far_keys", None) is not None
        self.light_limit = 4 if driving else 16
        self.local(owner, renderer, x, z, version)
        actors = list(renderer.shadow_actors(sim,x,z)) if renderer else []
        self.use_packed = self.packed is not None and self.packed.prepare(actors)
        self.actors(owner,actors)
        self.headlights(owner,renderer,actors)
        owner.L, owner.strength, owner.center = light, strength, (x, z)
        owner.vp = self.rings[1][-1]
        gl3d._sun_state.update(nearVP=self.rings[0][-1], farVP=self.rings[2][-1],
                               lightLimit=self.light_limit, farRadius=self.rings[2][3], shadowLamps=[l[0] if l and l[1] >= 0 else (0.,)*4 for l in self.lamps])
        gl3d.set_sun(light, strength, owner.vp, 1./TILE, .17/1109., color)

    def headlights(self, owner, renderer, actors):
        # Reserve the bottom row for the four closest cones.
        # Player lamps are first in Night's list, followed by nearby traffic.
        st = gl3d._lamp_state
        count = min(self.light_limit,st["ns"])
        for i in tuple(self.beams):
            if i>=count:
                del self.beams[i]
        for i in range(count):
            start = 4*i
            x,y,z,r = st["sa"][start:start+4]
            dx,dz,spread,intensity = st["sb"][start:start+4]
            view = np.array([[dz,0,-dx,dx*z-dz*x],[0,1,0,-y],
                             [-dx,0,-dz,dx*x+dz*z],[0,0,0,1]],float)
            # Fixed 0.5 m near plane, 128 m far. The beam shader uses the same depth mapping.
            proj = np.array([[1.,0,0,0],[0,1.,0,0],[0,0,-128.5/127.5,-128./127.5],[0,0,-1.,0]],float)
            if self.use_packed and self.packed.native is not None:
                moving = self.packed.native.visible(x,z,r,(dx,dz,spread))
            else:
                moving = []
                for mesh,M in actors:
                    u,v = M.m12-x,M.m14-z
                    along = u*dx+v*dz
                    if -4.<along<r+6. and abs(u*dz-v*dx)<max(0.,along)*spread+6.:
                        moving.append((mesh,M))
            center = r*.5
            tile = beam_tile(i)
            # Do not pay a blit for moving vehicles. A stopped car can retain
            # its static depth while people cross the beam in either direction.
            signature = (x,y,z,r,dx,dz,owner.st.mesh_loaded,getattr(owner.st,"_mesh_ver",0),
                         getattr(owner.st,"shadow_revision",0))
            previous, cached, dirty, frame = self.beams.get(i,(None,False,False,0))
            if previous is not None and previous[6:] == signature[6:]:
                if i < 2:
                    # Hero headlights: always refresh on any visible movement or turn so static shadows stick to occluders.
                    moved_far = (x - previous[0])**2 + (z - previous[2])**2 > 0.0025 or abs(y - previous[1]) > 0.02 or abs(r - previous[3]) > 0.25
                    turned_far = dx * previous[4] + dz * previous[5] < 0.99999
                    pose_changed = moved_far or turned_far
                else:
                    moved_far = (x - previous[0])**2 + (z - previous[2])**2 > 0.25 or abs(y - previous[1]) > 0.25 or abs(r - previous[3]) > 0.5
                    turned_far = dx * previous[4] + dz * previous[5] < 0.9985
                    pose_changed = moved_far or turned_far
                    # Throttle static-caster redraws for distant AI traffic headlights to ~20 Hz while actors update every frame.
                    if pose_changed and self.frame - frame < 3 and self.static:
                        pose_changed = False
            else:
                pose_changed = previous != signature
            refresh = not self.static or pose_changed or self.frame-frame>=90
            if refresh or (not cached and dirty):
                meshes = casters(owner,renderer,x+dx*center,z+dz*center,center+5.)
            if refresh:
                draw_tile(owner,tile,view,proj,meshes,moving)
                self.beams[i] = (signature,False,bool(moving),self.frame)
                continue
            if not cached:
                if dirty:
                    draw_tile(owner,tile,view,proj,meshes)
                self.copy(owner,tile,True,beam=i)
            elif dirty:
                self.copy(owner,tile,False,beam=i)
            if moving:
                draw_tile(owner,tile,view,proj,(),moving,clear=False)
            # Compare motion with the pose that produced the depth, including
            # accumulated sub-threshold movement over successive frames.
            self.beams[i] = (signature if not cached and dirty else previous,True,bool(moving),frame)

    def local(self, owner, renderer, x, z, version):
        # Retain physical slots within each resolution band as the list reorders.
        pos = gl3d._lamp_state["pos"]
        if not len(pos) and not any(self.lamps):
            return
        candidates = [tuple(pos[i:i+4]) for i in range(0, len(pos), 4)]
        retained = {l[0] for l in self.lamps[:4] if l}
        def score(l):
            return math.hypot(l[0]-x, l[2]-z) - (6 if l in retained else 0)
        wanted = sorted(set(candidates), key=lambda l: (score(l),l))[:self.light_limit]
        for start,end in ((0,4),(4,16)):
            group = wanted[start:end]
            for i in range(start,end):
                if self.lamps[i] and self.lamps[i][0] not in group:
                    self.lamps[i] = None
                    tile = lamp_tile(i)
                    self.tiles.pop(tile,None)
                    self.dirty.discard(tile)
            kept = {l[0] for l in self.lamps[start:end] if l}
            for lamp in group:
                if lamp not in kept:
                    self.lamps[self.lamps.index(None,start,end)] = (lamp, -1, -999)
        refreshed = 0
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
            tile = lamp_tile(i)
            draw_tile(owner, tile, view, proj, casters(owner, renderer, lx, lz, reach+2))
            self.save(owner,tile,view,proj,lx,lz,reach+5)
            self.lamps[i] = (lamp, version, self.frame)
            refreshed += 1
            if refreshed >= 2:
                break
