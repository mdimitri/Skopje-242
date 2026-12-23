"""V2 distant traffic. One shared mesh per kind, with independent paint and motion."""
from functools import lru_cache

import raylib as RL

import carmesh
import carpaint
import gl3d
import vehicles as V
from .motion import LIVE, driver


@lru_cache(None)
def paint(kind, color, empty=False, *, pending=False):
    name = V.IDS[kind]
    # Only authored meshes with explicit paint tags can share the default body.
    entry = carmesh.index().get(name, {})
    if not entry.get("sketch") and (name in gl3d.BIG_PAINT or not entry.get("lamp_texture")):
        return None
    rgb, roof, stripe = gl3d.paint_scheme(kind, color)
    # A two-tone roof or stripe needs the finished mesh. While that builds,
    # use its body colour rather than the colour-zero body.
    if (roof or stripe) and not pending:
        return None
    # The resident mesh stores baked shading multiplied by the default paint.
    base = gl3d.paint_scheme(kind, 0)[0]
    if min(base) == 0:
        return None
    finish = carpaint.finish_of(kind, color)
    packed = 1 + finish * 1000 + (gl3d.car_material_variant(kind, color) % 1000)
    # The signs encode an empty cabin and an iridescent (pearl/chameleon) finish.
    r, g, b = (c / ref for c, ref in zip(rgb, base))
    return (-r if empty else r, g, b,
            -packed if carpaint.is_iridescent(finish) else packed)


class TrafficBatch:
    def __init__(self, motion):
        self.motion = motion
        self.groups = {}

    def add(self, model, transform, key, style):
        mesh = model.meshes[0]
        vao = mesh.vaoId
        generation = LIVE.setdefault(vao, object())
        motion = self.motion
        motion.parts[key] = (vao, generation, mesh, transform)
        previous = motion.zero
        if motion.vectors:
            old = motion.previous.get(key)
            if old and old[2] == vao and old[3] is generation:
                previous = old[1]
            motion.current[key] = (style, RL.MatrixMultiply(transform, motion.vp), vao, generation, None, mesh.vboId[0])
        if vao not in self.groups:
            self.groups[vao] = (model, [])
        self.groups[vao][1].append((transform, style, previous))

    def flush(self):
        if not self.groups:
            return
        gloss = gl3d._gloss
        shader = gloss["sh"]
        vp = RL.MatrixMultiply(RL.rlGetMatrixModelview(), RL.rlGetMatrixProjection())
        flag = RL.ffi.new("int *", 1)
        white = RL.ffi.new("float[4]", [1.]*4)
        RL.rlEnableShader(shader.id)
        RL.rlSetUniform(gloss["batch"], flag, RL.SHADER_UNIFORM_INT, 1)
        RL.rlSetUniformMatrix(shader.locs[RL.SHADER_LOC_MATRIX_MVP], vp)
        for loc in (RL.SHADER_LOC_COLOR_DIFFUSE, RL.SHADER_LOC_COLOR_SPECULAR):
            RL.rlSetUniform(shader.locs[loc], white, RL.SHADER_UNIFORM_VEC4, 1)
        if self.motion.vectors:
            RL.rlActiveDrawBuffers(2)
        bound = {}
        try:
            if driver:
                driver.traffic(self.groups, gloss["rows"])
                return
            rows = RL.ffi.new("Matrix[32]")
            for vao, (model, items) in self.groups.items():
                maps = model.materials[0].maps
                for unit in (0, 1, 3, 4, 5):
                    tex = maps[unit].texture.id
                    if bound.get(unit) != tex:
                        RL.rlActiveTextureSlot(unit)
                        RL.rlEnableTexture(tex)
                        bound[unit] = tex
                RL.rlEnableVertexArray(vao)
                for start in range(0, len(items), 16):
                    group = items[start:start+16]
                    for i, (matrix, style, previous) in enumerate(group):
                        rows[2*i] = matrix
                        row = rows[2*i]
                        row.m3, row.m7, row.m11, row.m15 = style
                        rows[2*i+1] = previous
                    RL.rlSetUniform(gloss["rows"], rows, RL.SHADER_UNIFORM_VEC4, 8*len(group))
                    RL.rlDrawVertexArrayInstanced(0, model.meshes[0].vertexCount, len(group))
        finally:
            flag[0] = 0
            RL.rlSetUniform(gloss["batch"], flag, RL.SHADER_UNIFORM_INT, 1)
            RL.rlDisableVertexArray()
            for unit in bound:
                RL.rlActiveTextureSlot(unit)
                RL.rlDisableTexture()
            RL.rlActiveTextureSlot(0)
            if self.motion.vectors:
                RL.rlActiveDrawBuffers(1)
            RL.rlDisableShader()
