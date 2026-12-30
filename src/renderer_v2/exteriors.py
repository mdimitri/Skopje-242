"""Source-derived exterior pages. A transient depth test never becomes a texture."""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import ctypes as c
import hashlib
import os
from pathlib import Path
import numpy as np

import raylib as RL
import gl3d
import surfacepack
from buildinglod import NAMES
from . import geometry
from .clusters import ClusterDraw
from .native import I, P, U, buffer, delete, gl
from .submission import SSBO, INDIRECT


def order_faces(arrays, mat):
    p,uv,col = arrays
    n = len(p)
    if n%3 or any(len(a)!=n or a.dtype!=dtype or a.shape!=(n,width) or not a.flags.c_contiguous
                  for a,width,dtype in zip(arrays,(3,2,4),(np.float32,np.float32,np.uint8))):
        raise ValueError("invalid building streams")
    levels = np.full(n//3,15,np.uint8)
    if mat in (3,17,18,19):
        if not geometry.library().exterior_levels(n//3,p.ctypes.data,uv.ctypes.data,
                                                  levels.ctypes.data,mat==17):
            raise RuntimeError("exterior cook failed")
    keep = np.flatnonzero((levels>=2)&(levels<16))
    if not len(keep):
        return None
    bins = 15-levels[keep]
    counts = np.cumsum(np.bincount(bins,minlength=16),dtype=np.uint32)*3
    faces = keep[np.argsort(bins,kind="stable")]
    streams = tuple(a.reshape(-1,3,a.shape[1])[faces].reshape(-1,a.shape[1]) for a in arrays)
    return counts,streams


def cook_chunk(world,key):
    ch = world.chunks[key]
    result = []
    streams = {}
    for lo,hi,spans in ch["lod"]:
        groups = defaultdict(list)
        for m,start,count in spans:
            if count:
                groups[m].append((start,start+count))
        for m,runs in groups.items():
            if m not in streams:
                streams[m] = world.mesh_arrays(*ch["m"][m])
            merged = []
            for start,end in sorted(runs):
                if merged and merged[-1].stop==start:
                    start = merged.pop().start
                merged.append(slice(start,end))
            data = tuple(np.ascontiguousarray(a[merged[0]]) if len(merged)==1 else
                         np.concatenate([a[s] for s in merged]) for a in streams[m])
            page = order_faces(data,m)
            if page:
                result.append((m,lo,hi,*page))
    return result


def build(world):
    """One range per material per building. Chunk IDs control near/far ownership."""
    import startcache
    sig = world.manifest_sig()
    cache_key = (hashlib.sha256(sig).digest(),getattr(world,"ultra_key",None),
                 startcache.code_key(order_faces,cook_chunk,build),
                 hashlib.sha256(Path(geometry.__file__).with_suffix(".dll").read_bytes()).digest()) if sig else None
    if cache_key:
        saved = startcache.load_arrays("exteriors",cache_key)
        if saved is not None:
            return saved
    keys = sorted(k for k,ch in world.chunks.items() if ch.get("lod"))
    groups = defaultdict(list)
    with ThreadPoolExecutor(min(10,os.cpu_count() or 1),"exteriors") as pool:
        for i,chunk in enumerate(pool.map(lambda key:cook_chunk(world,key),keys)):
            for mat,lo,hi,counts,arrays in chunk:
                groups[mat].append((i,lo,hi,counts,arrays))
    pages = {}
    for mat in sorted(groups):
        parts = groups.pop(mat)
        ranges = np.empty((len(parts),24),np.uint32)
        bounds = ranges.view(np.float32)
        first = 0
        for j,(i,lo,hi,counts,arrays) in enumerate(parts):
            bounds[j,:3],bounds[j,4:7] = lo,hi
            ranges[j,3],ranges[j,7],ranges[j,8:] = first,i,counts
            first += len(arrays[0])
        pages[mat] = ranges,tuple(np.concatenate(group) for group in zip(*(p[-1] for p in parts)))
    if cache_key:
        startcache.save_arrays("exteriors",cache_key,(keys,pages))
    return keys,pages


def material(model,textures,mat):
    gl3d.set_texture(model,textures.get(NAMES[mat]) or textures["A"])
    gl3d.apply_building_detail(model,mat)
    surfacepack.bind(model)


class ExteriorDraw(ClusterDraw):
    """Fixed GPU pages, exclusive ownership, no per-frame mesh packing."""
    def __init__(self, cooked, textures, tick):
        super().__init__(exteriors=True)
        keys,pages = cooked
        self.ids = {k:i for i,k in enumerate(keys)}
        self.mask = np.zeros(len(keys),np.uint32)
        self.owners = buffer(SSBO,self.mask.nbytes)
        self.last = None
        self.omit = set()
        self.fade = RL.ffi.new("float[4]")
        self.zero = RL.ffi.new("float[4]")
        self.limit = RL.rlGetLocationUniform(self.program,b"cityRange")
        self.shader = gl3d.building_detail()[0]
        self.fade_loc = RL.rlGetLocationUniform(self.shader.id,b"exteriorFade")
        self.output = buffer(INDIRECT,sum(len(r) for r,_ in pages.values())*16)
        self.groups = []
        size = 0
        if self.compact:
            self.draw_count = c.cast(gl("glMultiDrawArraysIndirectCountARB",None,U,P,c.c_ssize_t,I,I),P)
            batch = np.zeros(len(pages),dtype="4u4,u8")
            self.offsets = np.zeros((len(pages),2),np.uint32)
            tables = []
            first = 0
        for i,(mat,(ranges,streams)) in enumerate(pages.items()):
            model = gl3d.make_model(*streams)
            material(model,textures,mat)
            if self.compact:
                handle = 0
                table = ranges.copy()
                table[:,7] |= i<<24
                tables.append(table)
                self.offsets[i,0] = first
                batch[i] = ((model.meshes[0].vaoId,first,len(ranges),0),geometry.pointer(model.materials[0]))
                first += len(ranges)
            else:
                handle = buffer(SSBO,ranges.nbytes,ranges.ctypes.data,0x88E4)
            self.groups.append((model,handle,len(ranges)))
            size += sum(a.nbytes for a in streams)+ranges.nbytes
            tick()
        if self.compact:
            self.batch = batch
            self.counters = buffer(SSBO,self.offsets.nbytes)
            ranges = np.concatenate(tables)
            self.table = buffer(SSBO,ranges.nbytes,ranges.ctypes.data,0x88E4)
            self._cnt_buf[0] = len(ranges)
        print("[city] exterior pages",len(keys),"chunks",sum(n for _,_,n in self.groups),
              "ranges",round(size/1048576),"MiB, compact",self.compact)

    def draw(self,fr,depth=None):
        if self.last!=self.omit:
            self.mask.fill(0)
            for key in self.omit:
                if key in self.ids:
                    self.mask[self.ids[key]]=1
            self.bind(SSBO,self.owners)
            self.subdata(SSBO,0,self.mask.nbytes,self.mask.ctypes.data)
            self.bind(SSBO,0)
            self.last = self.omit.copy()
        RL.rlDrawRenderBatchActive()
        vp = RL.MatrixMultiply(RL.rlGetMatrixModelview(),RL.rlGetMatrixProjection())
        self.pixels[0] = fr.lod_fpx
        if depth:
            self.begin_depth(*depth)
        RL.rlEnableShader(self.program)
        RL.rlSetUniform(self.limit,self.fade,RL.RL_SHADER_UNIFORM_VEC4,1)
        RL.rlEnableShader(self.shader.id)
        RL.rlSetUniform(self.fade_loc,self.fade,RL.RL_SHADER_UNIFORM_VEC4,1)
        self.base(SSBO,3,self.owners)
        try:
            if self.compact:
                self.bind(SSBO,self.counters)
                self.subdata(SSBO,0,self.offsets.nbytes,self.offsets.ctypes.data)
                self.base(SSBO,0,self.table)
                self.base(SSBO,1,self.output)
                self.base(SSBO,4,self.counters)
                RL.rlEnableShader(self.program)
                RL.rlSetUniformMatrix(self.vp,vp)
                RL.rlSetUniform(self.focal,self.pixels,RL.RL_SHADER_UNIFORM_FLOAT,1)
                RL.rlSetUniform(self.count,self._cnt_buf,RL.RL_SHADER_UNIFORM_INT,1)
                self.dispatch((self._cnt_buf[0]+63)//64,1,1)
                self.barrier(0x2240)
                for slot in (0,1,4):
                    self.base(SSBO,slot,0)
                geometry.library().draw_exteriors(geometry.ACTIVE.api,self.draw_count,self.batch.ctypes.data,
                                                  len(self.groups),self.output,self.counters)
            else:
                for model,handle,n in self.groups:
                    self.model = model
                    self.run(n,vp,model.materials[0],handle)
        finally:
            self.base(SSBO,3,0)
            RL.rlEnableShader(self.shader.id)
            RL.rlSetUniform(self.fade_loc,self.zero,RL.RL_SHADER_UNIFORM_VEC4,1)
            RL.rlDisableShader()
            if depth:
                self.end_depth()

    def close(self):
        for model,handle,_ in self.groups:
            gl3d.free_model(model)
            if handle:
                delete(handle)
        if self.compact:
            delete(self.counters,self.table)
        delete(self.owners)
        super().close()
