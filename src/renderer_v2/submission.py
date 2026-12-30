"""Compute culling and multi-draw submission for resident, non-indexed city ranges."""
import ctypes as c
import os
from pathlib import Path
import numpy as np
import pyray as rl
import gl3d
from . import shader
from .native import I, U, P, Z, gl, buffer, delete

SSBO, INDIRECT = 0x90D2, 0x8F3F


def compile_kernel(forest=False, name="submit.comp", clusters=False, exteriors=False, compact=False):
    code = shader(name)
    if compact:
        code = code.replace("layout(local_size", "#define COMPACT\nlayout(local_size")
    if exteriors:
        code = code.replace("layout(local_size", "#define EXTERIORS\nlayout(local_size")
    if clusters:
        code = code.replace("layout(local_size", "#define CLUSTERS\nlayout(local_size")
    if forest:
        code = code.replace("layout(local_size", "#define FOREST\nlayout(local_size")
    src = c.c_char_p(code.encode())
    kernel = gl("glCreateShader", U, U)(0x91B9)
    gl("glShaderSource", None, U, I, P, P)(kernel, 1, c.byref(src), None)
    gl("glCompileShader", None, U)(kernel)
    prog = gl("glCreateProgram", U)()
    gl("glAttachShader", None, U, U)(prog, kernel)
    gl("glLinkProgram", None, U)(prog)
    gl("glDeleteShader", None, U)(kernel)
    ok = I()
    gl("glGetProgramiv", None, U, U, P)(prog, 0x8B82, c.byref(ok))
    if not ok.value:
        log = c.create_string_buffer(1024)
        gl("glGetShaderInfoLog", None, U, I, P, P)(kernel, 1024, None, log)
        gl("glDeleteProgram", None, U)(prog)
        raise RuntimeError(log.value.decode())
    return prog


class City:
    def _init_kernel(self,forest=False,clusters=False,hierarchy=False,exteriors=False):
        count = I()
        gl("glGetIntegerv", None, U, P)(0x821D, c.byref(count))
        extension = gl("glGetStringi", c.c_char_p, U, U)
        supported = {extension(0x1F03, i) for i in range(count.value)}
        required = {b"GL_ARB_compute_shader", b"GL_ARB_shader_storage_buffer_object",
                    b"GL_ARB_shading_language_420pack", b"GL_ARB_multi_draw_indirect"}
        if forest:
            required.add(b"GL_ARB_base_instance")
        if not required <= supported:
            raise RuntimeError("missing extensions: " + str(sorted(required - supported)))
        self.multi = gl("glMultiDrawArraysIndirect", None, U, P, I, I)
        self.dispatch = gl("glDispatchCompute", None, U, U, U)
        self.barrier = gl("glMemoryBarrier", None, U)
        self.bind = gl("glBindBuffer", None, U, U)
        self.base = gl("glBindBufferBase", None, U, U, U)
        self.subdata = gl("glBufferSubData", None, U, Z, Z, P)
        import raylib as RL
        from frame_native import bind_graphics
        driver = bind_graphics(RL)
        self._indirect = getattr(driver,"indirect",None)
        if self._indirect:
            driver.bind_indirect(self)
        self.compact = exteriors and gl3d.geometry.ACTIVE is not None and b"GL_ARB_indirect_parameters" in supported
        self.clusters = clusters
        self.hierarchy = hierarchy
        self.program = compile_kernel(name="hierarchy.comp") if hierarchy else compile_kernel(forest,clusters=clusters,exteriors=exteriors,compact=self.compact)
        self.vp = rl.rl_get_location_uniform(self.program, "vp")
        self.count = rl.rl_get_location_uniform(self.program, "count")
        self._cnt_buf = rl.ffi.new("int *")
        self._white_buf = rl.ffi.new("float[4]", [1.]*4)
        self.index = {}
        self._aux = {}
        self._keys = None
        self._indices = self._uploaded = None

    def __init__(self,arrays):
        self._init_kernel()
        self.bounds = np.empty((len(arrays),8),np.float32)
        offset = 0
        for i,(key,(pos,_,_)) in enumerate(arrays.items()):
            self.index[key] = i
            self.bounds[i] = (*pos.min(0),offset,*pos.max(0),len(pos))
            offset += len(pos)
        if offset >= 1 << 24:
            gl("glDeleteProgram", None, U)(self.program)
            raise RuntimeError("city range exceeds exact float indexing")
        streams = tuple(np.concatenate(group) for group in zip(*arrays.values()))
        self.model = gl3d.make_model(*streams)
        self.bounds.flags.writeable = False
        self.record = os.getenv("SK242_RECORD_CITY") == "1"
        if self.record:
            import hashlib
            content = hashlib.sha256(self.bounds)
            for a in streams:
                content.update(a)
            self.digest = content.hexdigest()
            self.views = []
            self.directory = Path(__file__).resolve().parents[2]/"output/v2/replay"
            self.directory.mkdir(parents=True,exist_ok=True)
            np.savez(self.directory/"arena.npz",schema=1,bounds=self.bounds,position=streams[0],
                     uv=streams[1],color=streams[2],digest=self.digest)
        self.input = buffer(SSBO,self.bounds.nbytes)
        self.output = buffer(INDIRECT,len(arrays)*16)

    def draw(self, keys, material):
        if not keys:
            return
        # Probes and shadow maps use the same arena with different views.
        # Keep their range lists separate so six cube faces don't invalidate
        # the camera's resident SSBO or force it to wait for another pass.
        auxiliary = material.shader.id != self.model.materials[0].shader.id
        if auxiliary:
            key = material.shader.id
            if key not in self._aux:
                self._aux[key] = (None,None,buffer(SSBO,self.bounds.nbytes))
            previous,indices,handle = self._aux[key]
            if previous != keys:
                indices = np.fromiter(map(self.index.__getitem__,keys),np.int32,len(keys))
                if len(indices)>len(self.index):
                    raise ValueError("indirect batch exceeds arena capacity")
                batch = self.bounds[indices]
                self.bind(SSBO,handle)
                self.subdata(SSBO,0,batch.nbytes,batch.ctypes.data)
                self._aux[key] = (tuple(keys),indices,handle)
        elif isinstance(keys, tuple) and self._keys == keys:
            indices = self._indices
        else:
            indices = np.fromiter(map(self.index.__getitem__, keys),np.int32,len(keys))
            if isinstance(keys, tuple):
                self._keys, self._indices = keys, indices
        vp = rl.matrix_multiply(rl.rl_get_matrix_modelview(),rl.rl_get_matrix_projection())
        if self.record and len(self.views)<512:
            self.views.append((indices,tuple(getattr(vp,"m"+str(i)) for i in range(16))))
        if auxiliary:
            rl.rl_draw_render_batch_active()
            self.run(len(indices),vp,material,handle)
        else:
            self.submit(indices,vp,material)

    def submit(self, indices, vp, material):
        if len(indices)>len(self.index):
            raise ValueError("indirect batch exceeds arena capacity")
        rl.rl_draw_render_batch_active()
        if indices is not self._uploaded:
            batch = self.bounds[indices]
            self.bind(SSBO,self.input)
            self.subdata(SSBO,0,batch.nbytes,batch.ctypes.data)
            self._uploaded = indices if indices is self._indices else None
        self.run(len(indices),vp,material)

    def run(self,count,vp,material,handle=None):
        if self._indirect:
            self._indirect(self,count,vp,material,handle or self.input)
            return
        self.base(SSBO,0,handle or self.input)
        self.base(SSBO,1,self.output)
        rl.rl_enable_shader(self.program)
        rl.rl_set_uniform_matrix(self.vp,vp)
        if self.clusters:
            rl.rl_set_uniform(self.focal,self.pixels,rl.SHADER_UNIFORM_FLOAT,1)
        if not self.hierarchy:
            self._cnt_buf[0] = count
            rl.rl_set_uniform(self.count,self._cnt_buf,rl.SHADER_UNIFORM_INT,1)
        self.dispatch(count//32 if self.hierarchy else (count+63)//64,1,1)
        self.barrier(0x2040)
        self.base(SSBO,0,0)
        self.base(SSBO,1,0)
        sh = material.shader
        rl.rl_enable_shader(sh.id)
        rl.rl_set_uniform_matrix(sh.locs[rl.SHADER_LOC_MATRIX_MVP],vp)
        loc = sh.locs[rl.SHADER_LOC_COLOR_DIFFUSE]
        if loc>=0:
            rl.rl_set_uniform(loc,self._white_buf,rl.SHADER_UNIFORM_VEC4,1)
        units = (0,3)
        if self.clusters or self.hierarchy:
            rl.rl_set_uniform_matrix(sh.locs[rl.SHADER_LOC_MATRIX_PROJECTION],rl.rl_get_matrix_projection())
            units = (0,1,3,4,5,6,10)
            loc = sh.locs[rl.SHADER_LOC_COLOR_SPECULAR]
            if loc >= 0:
                color = material.maps[rl.MATERIAL_MAP_SPECULAR].color
                rl.rl_set_uniform(loc,rl.ffi.new("float[4]",[v/255. for v in (color.r,color.g,color.b,color.a)]),rl.SHADER_UNIFORM_VEC4,1)
        for unit in units:
            rl.rl_active_texture_slot(unit)
            rl.rl_enable_texture(material.maps[unit].texture.id or rl.rl_get_texture_id_default())
        rl.rl_enable_vertex_array(self.model.meshes[0].vaoId)
        self.bind(INDIRECT,self.output)
        self.multi(4,None,count,16)
        self.bind(INDIRECT,0)
        rl.rl_disable_vertex_array()
        for unit in reversed(units):
            rl.rl_active_texture_slot(unit)
            rl.rl_disable_texture()
        rl.rl_disable_shader()

    def close(self):
        if self.record and self.views:
            ids, matrices = zip(*self.views)
            ends = np.cumsum([len(x) for x in ids])
            np.savez(self.directory/"views.npz",schema=1,digest=self.digest,ends=ends,
                     indices=np.concatenate(ids),matrices=np.asarray(matrices,np.float32))
        delete(self.input,self.output,*(entry[2] for entry in self._aux.values()))
        gl("glDeleteProgram",None,U)(self.program)
        gl3d.free_model(self.model)
