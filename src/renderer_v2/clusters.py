"""Spatial triangle clusters with nested detail ranges for the GPU city pass."""
import numpy as np
import raylib as RL
from frame_native import kernels
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

from .native import U, gl, buffer, delete
from .submission import City, SSBO, INDIRECT


def clusters(arrays):
    """Sort whole connected parts by projected importance, never cut a continuous surface."""
    pos, uv, _ = arrays
    # Weld for connectivity only. UV, colour and hard normal seams remain intact.
    xyz = np.ascontiguousarray(pos)
    if kernels is not None and hasattr(kernels,"triangle_parts"):
        labels = kernels.triangle_parts(xyz.view(np.uint32))
        n = len(labels)
        part = np.repeat(labels,3)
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
    def __init__(self):
        self._init_kernel(clusters=True)
        self.focal = RL.rlGetLocationUniform(self.program,b"focal")
        self.pixels = RL.ffi.new("float *")
        self.output = 0
        self.capacity = 0
        self.ranges = {}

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
        delta = tuple(a-b for a,b in zip(center,fr.p))
        if (depth+radius)*.8 < cut*fr.lod_fpx:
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
        if self.output:
            delete(self.output)
        gl("glDeleteProgram",None,U)(self.program)
