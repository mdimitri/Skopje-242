"""Spatial triangle clusters with nested detail ranges for the GPU city pass."""
import numpy as np
import raylib as RL
from frame_native import kernels
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

from .native import U, gl, buffer, delete
from .submission import City, SSBO, INDIRECT, compile_kernel


def clusters(arrays):
    """Sort whole connected parts by projected importance, never cut a continuous surface."""
    pos, uv, _ = arrays
    # Weld for connectivity only. UV, colour and hard normal seams remain intact.
    xyz = np.ascontiguousarray(pos)
    if kernels is not None and hasattr(kernels,"part_sizes"):
        labels = kernels.triangle_parts(xyz.view(np.uint32))
        size = kernels.part_sizes(xyz,np.ascontiguousarray(uv),labels)
    else:
        _, ids = np.unique(xyz.view("V12").ravel(), return_inverse=True)
        ids = ids.reshape(-1, 3)
        a = ids.ravel()
        b = ids[:, (1, 2, 0)].ravel()
        graph = coo_matrix((np.ones(len(a),np.uint8),(a,b)),shape=(a.max()+1,)*2)
        n, labels = connected_components(graph,directed=False)
        part = labels[a]
        lo = np.full((n,3),np.inf,np.float32)
        hi = -lo
        np.minimum.at(lo,part,pos)
        np.maximum.at(hi,part,pos)
        diameter = np.linalg.norm(hi-lo,axis=1)
        # A lit point can be visible even when the mesh is subpixel.
        diameter[part[uv[:,1] <= -4097.]] = np.inf
        size = diameter[part[::3]]
    centers = pos.reshape(-1,3,3).mean(1)
    x,y,z = np.floor(centers.T/4).astype(np.int32)
    order = np.lexsort((x,y,z))
    # A descending list lets the shader binary-search a prefix at any depth.
    group = np.arange(len(order))//128
    order = order[np.lexsort((-size[order],group))]
    streams = tuple(np.ascontiguousarray(v.reshape(-1,3,v.shape[1])[order].reshape(v.shape)) for v in arrays)
    first = np.arange(0,len(order),128)*3
    bounds = np.zeros((len(first),136),np.float32)
    bounds[:,:3] = np.minimum.reduceat(streams[0],first,axis=0)
    bounds[:,4:7] = np.maximum.reduceat(streams[0],first,axis=0)
    bounds[:,3] = first
    bounds[:,7] = np.minimum(384,len(pos)-first)
    bounds[group,np.arange(len(order))%128+8] = size[order]
    return streams,bounds


class ClusterDraw(City):
    def __init__(self,exteriors=False):
        self._init_kernel(clusters=True,exteriors=exteriors)
        try:
            self.reduce = compile_kernel(name="last_depth.comp")
        except RuntimeError:
            gl("glDeleteProgram",None,U)(self.program)
            raise
        self.tiles = self.tile_capacity = 0
        self.depth_loc = RL.rlGetLocationUniform(self.program,b"depthInfo")
        self.depth_info = RL.ffi.new("float[4]")
        self.focal = RL.rlGetLocationUniform(self.program,b"focal")
        self.pixels = RL.ffi.new("float *")
        self.output = 0
        self.capacity = 0
        self.ranges = {}

    def begin_depth(self, texture, width, height):
        x,y = (width+15)//16,(height+15)//16
        if x*y > self.tile_capacity:
            if self.tiles:
                delete(self.tiles)
            self.tiles = buffer(SSBO,x*y*4)
            self.tile_capacity = x*y
        RL.rlDrawRenderBatchActive()
        self.base(SSBO,2,self.tiles)
        RL.rlEnableShader(self.reduce)
        RL.rlActiveTextureSlot(0)
        RL.rlEnableTexture(texture)
        self.dispatch(x,y,1)
        self.barrier(0x2000)
        RL.rlDisableTexture()
        proj = RL.rlGetMatrixProjection()
        self.depth_info[0:4] = [width,height,proj.m10,proj.m14]
        RL.rlEnableShader(self.program)
        RL.rlSetUniform(self.depth_loc,self.depth_info,RL.RL_SHADER_UNIFORM_VEC4,1)
        RL.rlDisableShader()

    def end_depth(self):
        self.depth_info[0] = 0
        RL.rlEnableShader(self.program)
        RL.rlSetUniform(self.depth_loc,self.depth_info,RL.RL_SHADER_UNIFORM_VEC4,1)
        RL.rlDisableShader()
        self.base(SSBO,2,0)

    def add(self, model, bounds):
        vao = model.meshes[0].vaoId
        lo, hi = bounds[:,:3].min(0), bounds[:,4:7].max(0)
        center = tuple(map(float,(lo+hi)*.5))
        radius = float(np.linalg.norm(hi-lo)*.5)
        # Dispatch only when enough work could actually be culled.
        sizes = bounds[:,8:].ravel()[:model.meshes[0].triangleCount]
        index = len(sizes)//10
        cut = float(np.partition(sizes,index)[index])
        self.ranges[vao] = (buffer(SSBO,bounds.nbytes,bounds.ctypes.data,0x88E4),
                            len(bounds),center,radius,cut)
        if len(bounds)>self.capacity:
            if self.output:
                delete(self.output)
            self.capacity = 1 << (len(bounds)-1).bit_length()
            self.output = buffer(INDIRECT,self.capacity*16)

    def forget(self, model):
        entry = self.ranges.pop(model.meshes[0].vaoId,None)
        if entry:
            delete(entry[0])

    def draw_model(self, model, fr):
        entry = self.ranges.get(model.meshes[0].vaoId)
        if not entry:
            return False
        self.input, count, center, radius, cut = entry
        depth = fr.depth(*center)
        if not self.depth_info[0] and (depth+radius)*.8 < cut*fr.lod_fpx:
            delta = tuple(a-b for a,b in zip(center,fr.p))
            x = abs(sum(a*b for a,b in zip(delta,fr.r)))
            y = abs(sum(a*b for a,b in zip(delta,fr.u)))
            if x+radius*fr.kh < depth*fr.th and y+radius*fr.kv < depth*fr.tv:
                return False
        self.model = model
        self.pixels[0] = fr.lod_fpx
        vp = RL.MatrixMultiply(RL.rlGetMatrixModelview(),RL.rlGetMatrixProjection())
        self.run(count,vp,model.materials[0])
        return True

    def close(self):
        if self.tiles:
            delete(self.tiles)
        gl("glDeleteProgram",None,U)(self.reduce)
        if self.output:
            delete(self.output)
        gl("glDeleteProgram",None,U)(self.program)


class StaticDraw(City):
    """Exact parent or child ranges of nearby buildings, including walk-in interiors."""
    def __init__(self):
        self._init_kernel(hierarchy=True)
        self.identity = RL.MatrixIdentity()
        self.capacity = self.output = 0
        self.ranges = {}

    def add(self,model,nodes):
        import gl3d
        vao = model.meshes[0].vaoId
        parents = nodes[::33]
        lo = parents[:,:3].min(axis=0)
        hi = parents[:,4:7].max(axis=0)
        count = len(parents)*32
        handle = buffer(SSBO,nodes.nbytes,nodes.ctypes.data,0x88E4)
        self.ranges[vao] = handle,count,tuple(map(float,(lo+hi)*.5)),float(np.linalg.norm(hi-lo)*.5)
        gl3d.CLUSTER_OWNER[vao] = self
        if count > self.capacity:
            if self.output:
                delete(self.output)
            self.capacity = 1 << (count-1).bit_length()
            self.output = buffer(INDIRECT,self.capacity*16)

    def draw_model(self,model,fr):
        from . import geometry
        vao = model.meshes[0].vaoId
        scene = geometry.ACTIVE
        if scene is not None:
            if vao in scene.live:
                if scene.submit(scene.live[vao],model.materials[0],self.identity):
                    return True
            else:
                scene.request(vao)
        entry = self.ranges.get(vao)
        if entry is None:
            return False
        self.input,count,center,radius = entry
        # A mesh wholly in view needs no compute dispatch.
        depth = fr.depth(*center)
        if depth*fr.th > radius*fr.kh and depth*fr.tv > radius*fr.kv:
            delta = tuple(a-b for a,b in zip(center,fr.p))
            x = abs(sum(a*b for a,b in zip(delta,fr.r)))
            y = abs(sum(a*b for a,b in zip(delta,fr.u)))
            if x+radius*fr.kh < depth*fr.th and y+radius*fr.kv < depth*fr.tv:
                return False
        self.model = model
        vp = RL.MatrixMultiply(RL.rlGetMatrixModelview(),RL.rlGetMatrixProjection())
        self.run(count,vp,model.materials[0])
        return True

    def forget(self,vao):
        delete(self.ranges.pop(vao)[0])

    def close(self):
        import gl3d
        for vao in list(self.ranges):
            gl3d.CLUSTER_OWNER.pop(vao,None)
            self.forget(vao)
        if self.output:
            delete(self.output)
        gl("glDeleteProgram",None,U)(self.program)
