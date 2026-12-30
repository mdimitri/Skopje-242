"""Native cluster construction and GPU cut selection for immutable triangle meshes."""
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
import ctypes as c
import hashlib
import os
import threading
from functools import lru_cache
from pathlib import Path
import sys
import numpy as np
import raylib as RL
from .native import I, U, P, gl, buffer, delete

ACTIVE = None


@lru_cache(None)
def library():
    lib = c.CDLL(str(Path(__file__).with_suffix(".dll")))
    lib.exterior_levels.argtypes = [U,P,P,P,I]
    lib.exterior_levels.restype = I
    lib.build_geometry.argtypes = [U,P,P,P,P,c.POINTER(P),c.POINTER(U),c.POINTER(P),c.POINTER(U)]
    lib.build_geometry.restype = P
    lib.free_geometry.argtypes = [P]
    lib.free_geometry.restype = None
    lib.draw_exteriors.argtypes = [P,P,P,U,U,U]
    lib.draw_exteriors.restype = None
    lib.draw_packets.argtypes = [P,P,P,I,P]
    lib.draw_packets.restype = I
    lib.draw_geometry.argtypes = [P]*5
    lib.draw_geometry.restype = c.c_bool
    return lib


def build(arrays):
    """No GL or mutable engine state on these workers. CDLL drops the interpreter lock."""
    lib = library()
    pos,uv,col = arrays[:3]
    normal = arrays[3] if len(arrays)>3 else None
    n = len(pos)
    if n%3 or not 0<n<=4194304:
        raise ValueError("invalid corner count")
    streams = [(pos,3,np.float32),(uv,2,np.float32),(col,4,np.uint8)]
    if normal is not None:
        streams.append((normal,3,np.float32))
    for a,width,kind in streams:
        if a.dtype!=kind or a.shape!=(n,width) or not a.flags.c_contiguous:
            raise ValueError("invalid geometry stream")
    nodes, ids, nc, ic = P(),P(),U(),U()
    handle = lib.build_geometry(n,pos.ctypes.data,uv.ctypes.data,col.ctypes.data,
                                normal.ctypes.data if normal is not None else None,
                                c.byref(nodes),c.byref(nc),c.byref(ids),c.byref(ic))
    if not handle:
        raise MemoryError("cluster construction")
    try:
        # Keep only the GPU streams. Native group tables are transient.
        return c.string_at(nodes,nc.value*64), c.string_at(ids,ic.value*4)
    finally:
        lib.free_geometry(handle)


class CookCache:
    """Bounded, direct-mapped cache. A slot collision costs a rebuild only."""
    def __init__(self, path):
        self.path = path
        self.version = hashlib.sha256(Path(__file__).with_suffix(".dll").read_bytes()).digest()
        self.hits = self.misses = 0

    def cook(self, arrays):
        # Both digesting and reading happen on the same workers as construction.
        # A standalone material change need not recook unchanged vertex streams.
        h = hashlib.sha256(self.version)
        for a in arrays:
            if a is not None:
                if not a.flags.c_contiguous:
                    raise ValueError("invalid geometry stream")
                h.update(str((a.shape,a.dtype.str)).encode("ascii"))
                h.update(a)
        key = h.digest()
        n = len(arrays[0])
        # Each size class owns 512 MiB. Never scan or evict the cache at startup.
        shift = 18 if n<=45000 else 21 if n<=350000 else 24
        limit = 1 << shift
        slot = int.from_bytes(key[:4],"little") % (1 << (29-shift))
        path = self.path / f"{shift}-{slot}.bin"
        try:
            with path.open("rb") as stream:
                if stream.read(32)==key:
                    checksum = stream.read(32)
                    block = stream.read(limit+1)
                    if 4<len(block)<=limit and hashlib.sha256(key+block).digest()==checksum:
                        end = 4+int.from_bytes(block[:4],"little")
                        if 4<end<len(block) and (end-4)%64==0 and (len(block)-end)%4==0:
                            self.hits += 1
                            return block[4:end],block[end:]
        except OSError:
            pass
        self.misses += 1
        nodes,indices = build(arrays)
        if 4+len(nodes)+len(indices)<=limit:
            block = len(nodes).to_bytes(4,"little")+nodes+indices
            try:
                self.path.mkdir(exist_ok=True,parents=True)
                # Same-directory replacement never exposes partial data to a
                # second process or a simultaneous request for this slot.
                temp = path.with_suffix(f".{os.getpid()}.{threading.get_ident()}.tmp")
                try:
                    with temp.open("wb") as stream:
                        stream.write(key+hashlib.sha256(key+block).digest())
                        stream.write(block)
                    temp.replace(path)
                finally:
                    temp.unlink(missing_ok=True)
            except OSError:
                pass
        return nodes,indices


def pointer(value):
    return int(RL.ffi.cast("uintptr_t", RL.ffi.addressof(value)))


class Resident(c.Structure):
    _fields_ = [("vao",U),("nodes",U),("indices",U),("count",U),("corners",U),("cpu",c.c_char_p)]


class Scene:
    def __init__(self):
        from .submission import compile_kernel
        if sys.platform!="win32":
            raise RuntimeError("native cluster builder unavailable")
        lib = library()
        ffi = RL.ffi
        if ([ffi.sizeof(t) for t in ("Matrix","Shader","Material","MaterialMap")] != [64,16,40,28] or
            [RL.SHADER_LOC_MATRIX_MVP,RL.SHADER_LOC_MATRIX_PROJECTION,RL.SHADER_LOC_MATRIX_MODEL,
             RL.SHADER_LOC_COLOR_DIFFUSE,RL.SHADER_LOC_COLOR_SPECULAR,RL.SHADER_LOC_MAP_ALBEDO] != [6,8,9,12,13,15]):
            raise RuntimeError("unsupported material layout")
        calls = ("rlEnableShader","rlDisableShader","rlSetUniformMatrix","rlSetUniform",
                 "rlGetMatrixModelview","rlGetMatrixProjection","MatrixMultiply",
                 "rlEnableVertexArray","rlDisableVertexArray","rlActiveTextureSlot",
                 "rlEnableTexture","rlDisableTexture")
        functions = [int(ffi.cast("uintptr_t",ffi.addressof(RL.rl,name))) for name in calls]
        functions.extend(c.cast(gl(name,None,*args),P).value for name,args in (
            ("glBindBufferBase",(U,U,U)),("glBindBuffer",(U,U)),("glDispatchCompute",(U,U,U)),
            ("glMemoryBarrier",(U,)),("glMultiDrawElementsIndirect",(U,U,P,I,I)),
            ("glMultiDrawElements",(U,P,U,P,I))))
        if (ffi.sizeof("Mesh") != 120 or
                [ffi.offsetof("Mesh",name) for name in ("indices","boneCount","vaoId","vboId")] != [56,64,104,112]):
            raise RuntimeError("unsupported mesh layout")
        functions.extend(int(ffi.cast("uintptr_t",ffi.addressof(RL.rl,name)))
                         for name in ("rlDrawVertexArray","DrawMesh","rlGetMatrixTransform","rlIsStereoRenderEnabled"))
        self.api = (P*len(functions))(*functions)
        self.packets = lib.draw_packets
        self.commands = self.batches = 0
        program = compile_kernel(name="geometry.comp")
        self.pipeline = (I*5)(program,0,RL.rlGetLocationUniform(program,b"vp"),
                               RL.rlGetLocationUniform(program,b"limits"),0)
        self.draw = lib.draw_geometry
        from cpusched import thread_priority
        self.workers = ThreadPoolExecutor(2,"geometry",initializer=thread_priority,initargs=(-1,))
        self.cache = CookCache(Path(__file__).resolve().parents[2]/"data/cache/v2/geometry")
        self.waiting = OrderedDict()
        self.pending = {}
        self.live = {}
        self.addresses = {}
        self.capacity = self.queued = self.resident_bytes = self.frame = 0
        self.uploaded = self.submissions = 0

    def begin(self,height):
        self.frame += 1
        self.pipeline[4] = height
        # A character may be out of view by the time its geometry arrives.
        # Always drain completed work even if that VAO is never drawn again.
        for vao,job in self.pending.items():
            if job.done():
                self.finish(vao)
                break

    def register(self, model, arrays):
        # Unseen poses can turn over quickly. Only queue work for an actual draw.
        n = len(arrays[0])
        if n<9216 or n>1500000 or n%3:
            return
        vao = model.meshes[0].vaoId
        self.forget(vao)
        size = sum(a.nbytes for a in arrays if a is not None)
        self.waiting[vao] = arrays,size,None
        self.queued += size
        while self.queued > 96*1024*1024:
            _,(_,size,_) = self.waiting.popitem(last=False)
            self.queued -= size

    def forget(self,vao):
        if vao in self.waiting:
            self.queued -= self.waiting.pop(vao)[1]
        if vao in self.pending:
            self.pending.pop(vao).cancel()
        if vao in self.live:
            self.addresses.pop(vao)
            entry = self.live.pop(vao)
            self.resident_bytes -= entry.size
            delete(entry.nodes,entry.indices)

    def request(self,vao):
        item = self.waiting.get(vao)
        if item is None:
            return
        arrays,size,first = item
        # A pose used once cannot amortize a hierarchy. Count distinct frames,
        # not multiple passes or copies of the actor in one view.
        if first is None:
            self.waiting[vao] = arrays,size,self.frame
        elif first != self.frame and len(self.pending)<8:
            del self.waiting[vao]
            self.queued -= size
            self.pending[vao] = self.workers.submit(self.cache.cook,arrays)

    def finish(self,vao):
        future = self.pending.pop(vao)
        try:
            nodes,indices = future.result()
        except (MemoryError,ValueError) as error:
            print("[geometry] drawing source mesh:",error)
            return
        # Bound optional indices and cluster tables independently of the
        # game's existing model budgets. A rejected mesh retains all faces.
        if self.resident_bytes+len(nodes)+len(indices) <= 256*1024*1024:
            self.upload(vao,nodes,indices)

    def upload(self,vao,nodes,indices,*,gpu=False):
        from .submission import SSBO, INDIRECT
        count = len(nodes)//64
        small = count<=512 and not gpu
        if not small and count>self.capacity:
            if self.pipeline[1]:
                delete(self.pipeline[1])
            self.capacity = 1 << (count-1).bit_length()
            self.pipeline[1] = buffer(INDIRECT,self.capacity*20)
        corners = np.frombuffer(nodes,np.uint32).reshape(-1,16)
        original = int(corners[corners[:,13].view(np.int32)<0,15].sum())
        entry = Resident(vao,0 if small else buffer(SSBO,len(nodes),nodes,0x88E4),
                         buffer(SSBO,len(indices),indices,0x88E4),count,original,nodes if small else None)
        entry.size = len(nodes)+len(indices)
        self.resident_bytes += entry.size
        self.live[vao] = entry
        self.addresses[vao] = c.addressof(entry)
        self.uploaded += 1
        return entry

    def submit(self,entry,material,transform):
        if self.draw(self.api,self.pipeline,c.byref(entry),pointer(material),pointer(transform)):
            self.submissions += 1
            return True
        return False

    def close(self):
        self.workers.shutdown(wait=True,cancel_futures=True)
        for vao in list(self.live):
            self.forget(vao)
        self.pending.clear()
        self.waiting.clear()
        if self.pipeline[1]:
            delete(self.pipeline[1])
        gl("glDeleteProgram",None,U)(self.pipeline[0])


class SiteTable:
    """Immutable chunk spans shared across camera queries."""
    def __init__(self, sites, ultra, side):
        self.project = library().project_sites
        self.project.argtypes = [P,P,P,U,P,P]
        self.project.restype = None
        self.index = {key:i for i,key in enumerate(sites)}
        # Same layout as geometry.cpp Site, including the two uint32 offsets.
        self.sites = np.empty(len(sites),dtype="4f8,2u4")
        boxes = []
        for (x,z),i in self.index.items():
            items,cost,_ = sites[x,z]
            first = len(boxes)
            boxes.extend((*center,size) for center,size in items)
            self.sites[i] = (((x+.5)*side,(z+.5)*side,cost,(x,z) not in ultra),(first,len(boxes)))
        self.boxes = np.asarray(boxes,np.float64)
        self.side = side

    def rank(self, sites, ultra, keys, near, selected, fr, fade):
        reach = fade - self.side*.71
        if reach < 0:
            return []
        visible = [key for key in keys if key in self.index]
        query = np.asarray([(self.index[k],(k in near)+2*(k in selected)) for k in visible],np.uint32)
        camera = (c.c_double*20)(*fr.p,*fr.f,*fr.r,*fr.u,fr.th,fr.tv,fr.kh,fr.kv,fr.far,fr.lod_fpx,reach,self.side)
        scores = np.empty((len(visible),2),np.float64)
        self.project(self.sites.ctypes.data,self.boxes.ctypes.data,query.ctypes.data,len(visible),
                     camera,scores.ctypes.data)
        return [(k not in ultra,k in near,-priority,k,sites[k][1],coverage)
                for k,(priority,coverage) in zip(visible,scores.tolist()) if priority]
