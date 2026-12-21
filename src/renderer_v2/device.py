"""Raylib-owned context, explicit indexed page uploads and shader lifetime."""
import numpy as np
import pyray as rl
from . import shader


class Device:
    def __init__(self):
        self.program = rl.load_shader_from_memory(shader("mesh.vert"),
                                                 "#version 330\n" + shader("surface.glsl") + shader("mesh.frag"))
        if self.program.id in (0, rl.rl_get_shader_id_default()):
            raise RuntimeError("mesh shader failed")
        self.material = rl.load_material_default()
        self.material.shader = self.program
        self.meshes = []
        self.uniforms = {k: rl.get_shader_location(self.program, k) for k in ("sun", "eye", "settings")}

    def upload(self, page):
        page.validate()
        # raylib indices are u16. Bound the number of unique vertices even for triangle soup.
        for start in range(0, len(page.indices), 21845):
            faces = page.indices[start:start + 21845]
            ids, local = np.unique(faces.ravel(), return_inverse=True)
            data = page.surfaces[page.material[ids]]
            rgba = np.full((len(ids), 4), 255, np.uint8)
            rgba[:, :3] = np.clip(np.rint(page.color[ids]*data[:, 3:6]*255), 0, 255)
            streams = dict(vertices=page.position[ids], normals=page.normal[ids], colors=rgba,
                           texcoords=np.column_stack((page.feature[ids], data[:, 2])).astype(np.float32),
                           texcoords2=data[:, :2].copy(), indices=local.astype(np.uint16))
            mesh = rl.Mesh()
            mesh.vertexCount, mesh.triangleCount = len(ids), len(faces)
            for name, array in streams.items():
                setattr(mesh, name, rl.ffi.from_buffer(rl.ffi.typeof(getattr(mesh, name)).cname, array))
            rl.upload_mesh(rl.ffi.addressof(mesh), False)
            for name in streams:
                setattr(mesh, name, rl.ffi.NULL)
            # DrawMesh selects indexed submission by the CPU pointer even after upload.
            indices = streams["indices"]
            mesh.indices = rl.ffi.cast("unsigned short *", rl.mem_alloc(indices.nbytes))
            rl.ffi.memmove(mesh.indices, rl.ffi.from_buffer(indices), indices.nbytes)
            self.meshes.append(mesh)

    def draw(self, cam, sun, settings):
        eye = cam.position
        for key, value in (("sun", sun), ("eye", (eye.x, eye.y, eye.z)), ("settings", settings)):
            rl.set_shader_value(self.program, self.uniforms[key], rl.ffi.new("float[]", value),
                                rl.SHADER_UNIFORM_VEC3 if key == "eye" else rl.SHADER_UNIFORM_VEC4)
        rl.begin_mode_3d(cam)
        rl.rl_disable_backface_culling()
        for mesh in self.meshes:
            rl.draw_mesh(mesh, self.material, rl.matrix_identity())
        rl.rl_enable_backface_culling()
        rl.end_mode_3d()

    def close(self):
        for mesh in self.meshes:
            rl.unload_mesh(mesh)
        self.meshes.clear()
        rl.unload_material(self.material)  # includes the non-default shader
