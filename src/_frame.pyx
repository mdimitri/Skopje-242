cimport cython
import math
from libc.math cimport cos, sin, fabs

cdef inline (double,double,double) _arc(double x, double y, double h, double v, double w, double t) noexcept nogil:
    cdef double h2, r
    if fabs(w) < 1e-4:
        return x + cos(h)*v*t, y + sin(h)*v*t, h
    h2 = h + w*t
    r = v/w
    return x + r*(sin(h2)-sin(h)), y - r*(cos(h2)-cos(h)), h2


# One gather pass on the existing chunk and tier workers. Each worker owns
# its output. Source pages are read-only and can have interleaved strides.
def gather(const unsigned int[::1] ids, const float[:,:] pos, const float[:,:] uv,
           const unsigned char[:,:] color, float[:,::1] p, float[:,::1] u, unsigned char[:,::1] c):
    cdef Py_ssize_t i, j
    with nogil:
        for i in range(ids.shape[0]):
            j = ids[i]
            p[i,0], p[i,1], p[i,2] = pos[j,0], pos[j,1], pos[j,2]
            u[i,0], u[i,1] = uv[j,0], uv[j,1]
            c[i,0], c[i,1], c[i,2], c[i,3] = color[j,0], color[j,1], color[j,2], color[j,3]


@cython.boundscheck(False)
@cython.wraparound(False)
cdef inline int _root(int[::1] parent, int i) noexcept nogil:
    while parent[i] >= 0:
        if parent[parent[i]] >= 0:
            parent[i] = parent[parent[i]]
        i = parent[i]
    return i


@cython.boundscheck(False)
@cython.wraparound(False)
def triangle_parts(const unsigned int[:,::1] xyz):
    # Weld exact float32 bit triples. The table stores one corner per
    # position. Join its triangle to each new triangle sharing that point.
    import numpy as np
    cdef Py_ssize_t n = xyz.shape[0]
    if n % 3 or xyz.shape[1] != 3 or n > 100000000:
        raise ValueError("invalid triangle stream")
    cdef unsigned int capacity = 1
    while capacity < n*2:
        capacity *= 2
    cdef int[::1] table = np.full(capacity,-1,np.int32)
    parents = np.full(n//3,-1,np.int32)
    cdef int[::1] parent = parents
    cdef unsigned int x,y,z,h,mask=capacity-1
    cdef int i,j,a,b
    with nogil:
        for i in range(n):
            x,y,z = xyz[i,0],xyz[i,1],xyz[i,2]
            h = (x*73856093) ^ (y*19349663) ^ (z*83492791)
            h = (h ^ (h >> 16))*73244475
            h = (h ^ (h >> 16)) & mask
            while table[h] >= 0:
                j = table[h]
                if xyz[j,0]==x and xyz[j,1]==y and xyz[j,2]==z:
                    a = _root(parent,i//3)
                    b = _root(parent,j//3)
                    if a != b:
                        if parent[a] > parent[b]:
                            a,b = b,a
                        parent[a] += parent[b]
                        parent[b] = a
                    break
                h = (h+1) & mask
            else:
                table[h] = i
        for i in range(n//3):
            if parent[i] >= 0:
                parent[i] = _root(parent,i)
        for i in range(n//3):
            if parent[i] < 0:
                parent[i] = i
    return parents


@cython.boundscheck(False)
@cython.wraparound(False)
def static_nodes(const float[:,::1] xyz):
    # Keep vertex order, including coplanar decals. One 32-lane workgroup
    # owns a parent followed by 32 leaves of up to 128 consecutive faces.
    import numpy as np
    cdef Py_ssize_t n = xyz.shape[0]
    if n % 3 or xyz.shape[1] != 3 or n > 16777216:
        raise ValueError("invalid static mesh")
    nodes = np.zeros((((n+12287)//12288)*33,8),np.float32)
    cdef float[:,::1] dst = nodes
    cdef Py_ssize_t start,end,row,group,i,j
    cdef float a,b,c
    with nogil:
        for start in range(0,n,384):
            end = min(start+384,n)
            group = (start//12288)*33
            row = group+1+(start//384)%32
            for j in range(3):
                a = b = xyz[start,j]
                for i in range(start+1,end):
                    c = xyz[i,j]
                    if c < a:
                        a = c
                    if c > b:
                        b = c
                dst[row,j],dst[row,j+4] = a,b
                if row == group+1 or a < dst[group,j]:
                    dst[group,j] = a
                if row == group+1 or b > dst[group,j+4]:
                    dst[group,j+4] = b
            dst[row,3],dst[row,7] = start,end-start
            dst[group,3] = (start//12288)*12288
            dst[group,7] += end-start
    return nodes


@cython.boundscheck(False)
@cython.wraparound(False)
def part_sizes(const float[:,::1] xyz, const float[:,::1] uv, const int[::1] labels):
    # Reduce bounds by triangle component directly, without three inverse
    # maps per triangle and six repeated NumPy scatter operations.
    import numpy as np
    cdef Py_ssize_t n = labels.shape[0]
    if xyz.shape[0]!=n*3 or uv.shape[0]!=n*3 or xyz.shape[1]!=3 or uv.shape[1]!=2:
        raise ValueError("invalid cluster streams")
    cdef float[:,::1] boxes = np.empty((n,6),np.float32)
    cdef float inf = float("inf")
    sizes = np.zeros(n,np.float32)
    cdef float[::1] dst = sizes
    cdef Py_ssize_t i,k,t,j
    cdef float v
    with nogil:
        for t in range(n):
            for j in range(3):
                boxes[t,j] = inf
                boxes[t,j+3] = -inf
        for t in range(n):
            k = labels[t]
            if k < 0 or k >= n:
                raise ValueError("invalid component")
            for i in range(3*t,3*t+3):
                if uv[i,1] <= -4097.:
                    dst[k] = inf
                for j in range(3):
                    v = xyz[i,j]
                    if v < boxes[k,j]:
                        boxes[k,j] = v
                    if v > boxes[k,j+3]:
                        boxes[k,j+3] = v
        for t in range(n):
            if boxes[t,0] == inf or dst[t] == inf:
                continue
            for j in range(3):
                v = boxes[t,j+3]-boxes[t,j]
                dst[t] += v*v
    return np.sqrt(sizes)[np.asarray(labels)]


cdef class Shadows:
    cdef const float[::1] transforms
    cdef list spans

    def __init__(self, transforms, spans):
        self.transforms = transforms
        self.spans = spans
        if self.transforms.shape[0] != 16*len(spans):
            raise ValueError("matrix count")

    def visible(self, double x, double z, double radius, beam=None):
        cdef double dx=0, dz=0, spread=0, u, v, along
        cdef Py_ssize_t i
        result = []
        if beam is not None:
            dx, dz, spread = beam
        for i in range(len(self.spans)):
            u = self.transforms[16*i+3]-x
            v = self.transforms[16*i+11]-z
            if beam is None:
                if u*u + v*v < radius*radius:
                    result.append(i)
            else:
                along = u*dx + v*dz
                if -4 < along < radius+6 and fabs(u*dz-v*dx) < max(0.,along)*spread+6:
                    result.append(i)
        return result

    cpdef fill(self, list batch, const float[::1] vp, float[::1] matrices,
             int[::1] first, int[::1] count):
        # Raylib stores each row contiguously, with translation at 3, 7, 11.
        cdef Py_ssize_t i, j, row, col, a, b
        for i in range(len(batch)):
            j = batch[i]
            _, first[i], count[i] = self.spans[j]
            for row in range(4):
                a = 4*row
                for col in range(4):
                    b = j*16+col
                    matrices[i*16+a+col] = (vp[a]*self.transforms[b] + vp[a+1]*self.transforms[b+4]
                                             + vp[a+2]*self.transforms[b+8] + vp[a+3]*self.transforms[b+12])


@cython.cdivision(True)
def beam_boxes(double ax, double az, double back, const double[::1] dx, const double[::1] dz,
               const double[:,::1] boxes, double[::1] hit):
    # Clip each ray against the back of the nearest box without allocating
    # a dozen ray-by-box temporaries. Keep the four samples per direction.
    cdef Py_ssize_t i, j
    cdef double rx, rz, c, s, ux, uz, mx, mz, wx, wz, t0, t1, best
    with nogil:
        for i in range(hit.shape[0]):
            best = hit[i]
            for j in range(boxes.shape[0]):
                rx, rz = ax-boxes[j,0], az-boxes[j,1]
                c, s = boxes[j,2], boxes[j,3]
                ux = dx[i]*c + dz[i]*s
                uz = dz[i]*c - dx[i]*s
                if fabs(ux) < 1e-9:
                    ux = 1e-9
                if fabs(uz) < 1e-9:
                    uz = 1e-9
                mx, mz = -(rx*c + rz*s)/ux, -(rz*c - rx*s)/uz
                wx, wz = boxes[j,4]/fabs(ux), boxes[j,5]/fabs(uz)
                t0, t1 = max(mx-wx, mz-wz), min(mx+wx, mz+wz)
                if t1 >= t0 and t0 > back and t1 < best:
                    best = t1
            hit[i] = best


from cpython.mem cimport PyMem_Calloc, PyMem_Malloc, PyMem_Free
from libc.math cimport floor, isfinite, NAN
from libc.stdint cimport uint32_t

cdef struct Bucket:
    int x, z, head

cdef struct Body:
    double x, y, radius
    int cx, cy, link
    bint awake


cdef class SpatialGrid:
    """Immutable cell membership for one physics step. The actor references remain live."""
    cdef Bucket* table
    cdef Body* data
    cdef int mask
    cdef object actors
    cdef dict cache

    cdef inline int slot(self, int x, int z) noexcept nogil:
        cdef uint32_t h = (<uint32_t>x * <uint32_t>73856093) ^ (<uint32_t>z * <uint32_t>19349663)
        cdef int k = h & self.mask
        while self.table[k].head and (self.table[k].x != x or self.table[k].z != z):
            k = (k + 1) & self.mask
        return k

    def __cinit__(self, objects, double cell, radii=None):
        cdef int i, k, n = len(objects), cap = 8
        cdef double inv = 1. / cell
        cdef Body* a
        while cap < n * 2:
            cap *= 2
        self.mask = cap - 1
        self.actors = tuple(objects)
        self.cache = {}
        self.table = <Bucket*>PyMem_Calloc(cap, sizeof(Bucket))
        self.data = <Body*>PyMem_Malloc((n+1)*sizeof(Body))
        if self.table == NULL or self.data == NULL:
            raise MemoryError()
        # Prepend in reverse order. Zero is the end marker. Equal-cell contacts
        # must reach the solver in source order, independent of hash collisions.
        for i in range(n,0,-1):
            car = self.actors[i-1]
            a = &self.data[i]
            a.x, a.y = car.x, car.y
            if radii is None:
                a.cx, a.cy = <int>floor(a.x*inv), <int>floor(a.y*inv)
            else:
                a.cx, a.cy = <int>floor(a.x/cell), <int>floor(a.y/cell)
                a.radius = radii[car.kind]
                a.awake = (getattr(car, "rest_n", 0) < 60 or car.player_car or car.ctl is not None
                           or car.vx != 0. or car.vy != 0. or car.w != 0.)
            k = self.slot(a.cx,a.cy)
            a.link = self.table[k].head
            self.table[k].x, self.table[k].z, self.table[k].head = a.cx,a.cy,i

    def __dealloc__(self):
        PyMem_Free(self.table)
        PyMem_Free(self.data)

    def near(self, int x, int z):
        cdef int a,b,i
        key = x,z
        if key in self.cache:
            return self.cache[key]
        out = None
        for a in range(x-1,x+2):
            for b in range(z-1,z+2):
                i = self.table[self.slot(a,b)].head
                while i:
                    if out is None:
                        out = []
                    out.append(self.actors[i-1])
                    i = self.data[i].link
        self.cache[key] = out
        return out


def body_pairs(bodies, radii):
    cdef SpatialGrid g = SpatialGrid(bodies,20.,radii)
    cdef Body *a
    cdef Body *b
    cdef int n=len(bodies), i, j, x, z
    cdef double dx, dy, r
    out = []
    for i in range(1,n+1):
        a = &g.data[i]
        if not a.awake:
            continue
        for x in range(a.cx-2,a.cx+3):
            for z in range(a.cy-2,a.cy+3):
                j = g.table[g.slot(x,z)].head
                while j:
                    b = &g.data[j]
                    if j > i or (j < i and not b.awake):
                        dx, dy, r = a.x-b.x, a.y-b.y, a.radius+b.radius
                        if dx*dx + dy*dy < r*r:
                            out.append((i-1,j-1) if i < j else (j-1,i-1))
                    j = b.link
    return out


cdef struct Position:
    double x, z, y


cdef class ActorView:
    """Dense double precision bounds for all views of a tick. Order is the simulation order."""
    cdef Position* positions
    cdef Py_ssize_t ends[3]
    cdef tuple actors
    cdef readonly dict transforms

    def __cinit__(self, cars, bodies, peds):
        cdef Py_ssize_t i, n
        cdef Position* row
        self.actors = (*cars, *bodies, *peds)
        self.transforms = {}
        n = len(self.actors)
        self.ends[0], self.ends[1], self.ends[2] = len(cars), len(cars)+len(bodies), n
        self.positions = <Position*>PyMem_Malloc((n+1)*sizeof(Position))
        if self.positions == NULL:
            raise MemoryError()
        for i in range(n):
            obj = self.actors[i]
            row = &self.positions[i]
            row.x, row.z = obj.x, obj.y
            y = obj.az if self.ends[0] <= i < self.ends[1] else getattr(obj, "gz", None)
            row.y = y if y is not None else NAN

    def __dealloc__(self):
        PyMem_Free(self.positions)

    def casters(self, double x, double z):
        cdef Py_ssize_t i = 0
        cdef int kind
        cdef double dx, dz, r2
        cdef list group
        result = [], [], []
        for kind in range(3):
            group = result[kind]
            r2 = 12100. if kind == 2 else 22500.
            while i < self.ends[kind]:
                dx, dz = self.positions[i].x-x, self.positions[i].z-z
                if dx*dx+dz*dz <= r2:
                    group.append(self.actors[i])
                i += 1
        return result

    def visible(self, rect, fr, hidden, double far2, ground):
        cdef double x0,z0,x1,z1,cx,cz,dx,dy,dz,d
        cdef double px,py,pz,fx,fy,fz,rx,rz,ux,uy,uz,th,tv,kh,kv,far
        cdef Py_ssize_t i = 0
        cdef int kind
        cdef Position* p
        cdef list group
        x0,z0,x1,z1 = rect
        cx,cz = (x0+x1)*.5, (z0+z1)*.5
        x0 -= 6.
        z0 -= 6.
        x1 += 6.
        z1 += 6.
        if fr is not None:
            px,py,pz = fr.p
            fx,fy,fz = fr.f
            rx,rz = fr.r[0],fr.r[2]
            ux,uy,uz = fr.u
            th,tv,kh,kv,far = fr.th,fr.tv,10.*fr.kh,10.*fr.kv,fr.far+10.
        result = [], [], []
        for kind in range(3):
            group = result[kind]
            while i < self.ends[kind]:
                p = &self.positions[i]
                i += 1
                if not (x0 < p.x < x1 and z0 < p.z < z1):
                    continue
                if kind == 2 and (p.x-cx)*(p.x-cx)+(p.z-cz)*(p.z-cz) >= far2:
                    actor = self.actors[i-1]
                    if actor.mode not in ("dead", "ko", "fight") and actor.down_t <= 0.:
                        continue
                if not isfinite(p.y):
                    p.y = ground(p.x,p.z)
                if fr is not None and (kind != 1 or self.actors[i-1] is not hidden):
                    dx,dy,dz = p.x-px, p.y+2.-py, p.z-pz
                    d = dx*fx + dy*fy + dz*fz
                    if d < -10. or d > far or fabs(dx*rx+dz*rz)-d*th > kh:
                        continue
                    if fabs(dx*ux+dy*uy+dz*uz)-d*tv > kv:
                        continue
                group.append((self.actors[i-1], p.y))
        return result


# Win64 passes these aggregates by value. Opaque raylib structures are
# borrowed only for the duration of a call. frame_native checks their ABI.
from libc.stdint cimport uintptr_t, uint64_t
from cpython.time cimport perf_counter as _upload_clock


ctypedef void (*BindVBO)(unsigned int, unsigned int) noexcept nogil
ctypedef void (*AllocateVBO)(unsigned int, Py_ssize_t, const void*, unsigned int) noexcept nogil
ctypedef void (*WriteVBO)(unsigned int, Py_ssize_t, Py_ssize_t, const void*) noexcept nogil


cdef class StreamUpload:
    """One bounded GL submission per slice, with the owner thread outside the GIL."""
    cdef BindVBO bind
    cdef AllocateVBO allocate
    cdef WriteVBO write
    cdef unsigned int handles[3]
    cdef const unsigned char* data[3]
    cdef Py_ssize_t lengths[3]
    cdef Py_ssize_t block, offset
    cdef int index
    cdef object sources

    def __init__(self, streams, Py_ssize_t block, uintptr_t bind, uintptr_t allocate, uintptr_t write):
        if len(streams) != 3 or block <= 0 or not (bind and allocate and write):
            raise ValueError("invalid upload descriptor")
        self.bind = <BindVBO>bind
        self.allocate = <AllocateVBO>allocate
        self.write = <WriteVBO>write
        self.sources = tuple(streams)
        self.block, self.index, self.offset = block, 2, 0
        for i, (handle, a) in enumerate(self.sources):
            if not handle or not a.flags.c_contiguous or not a.nbytes:
                raise ValueError("invalid upload stream")
            self.handles[i] = handle
            self.lengths[i] = a.nbytes
            self.data[i] = <const unsigned char*><uintptr_t>a.ctypes.data

    def advance(self, double deadline):
        cdef int i
        cdef Py_ssize_t size, length
        # Always make progress on an expired slice. Never expose a partial VAO.
        with nogil:
            while self.index >= 0:
                i = self.index
                length = self.lengths[i]
                self.bind(0x8892, self.handles[i])
                if length <= self.block:
                    self.allocate(0x8892, length, self.data[i], 0x88E4)
                    self.index -= 1
                else:
                    if self.offset == 0:
                        self.allocate(0x8892, length, NULL, 0x88E4)
                    size = min(self.block, length - self.offset)
                    self.write(0x8892, self.offset, size, self.data[i] + self.offset)
                    self.offset += size
                    if self.offset == length:
                        self.offset = 0
                        self.index -= 1
                if self.index >= 0 and _upload_clock() >= deadline:
                    break
            self.bind(0x8892, 0)
        return self.index < 0

cdef extern from "stdbool.h":
    ctypedef bint cbool "bool"

ctypedef struct Mesh:
    uint64_t data[15]
ctypedef struct Shader:
    uint64_t data[2]
ctypedef struct Material:
    Shader shader
    uint64_t data[3]
ctypedef struct Matrix:
    float m[16]


ctypedef struct Packet:
    Mesh* mesh
    Material* material
    void* resident


cdef class Draw:
    cdef object ffi
    cdef object rl
    cdef void (*program)(unsigned int) noexcept
    cdef void (*unprogram)() noexcept
    cdef void (*unvao)() noexcept
    cdef unsigned int (*default_texture)() noexcept
    cdef Matrix (*projection)() noexcept
    cdef void (*matrix)(int,Matrix) noexcept
    cdef void (*base)(unsigned int,unsigned int,unsigned int) noexcept
    cdef void (*dispatch)(unsigned int,unsigned int,unsigned int) noexcept
    cdef void (*multi)(unsigned int,void*,int,int) noexcept
    cdef void (*barrier)(unsigned int) noexcept
    cdef void (*bind)(unsigned int,unsigned int) noexcept
    cdef public long calls
    cdef void (*draw_mesh)(Mesh, Material, Matrix) noexcept
    cdef void (*previous)(Shader, int, Matrix) noexcept
    cdef void (*set_value)(Shader,int,void*,int) noexcept
    cdef void (*set_values)(Shader,int,void*,int,int) noexcept
    cdef void (*buffer)(unsigned int) noexcept
    cdef void (*unbuffer)() noexcept
    cdef void (*attribute)(unsigned int,int,int,cbool,int,int) noexcept
    cdef void (*enable_attr)(unsigned int) noexcept
    cdef void (*disable_attr)(unsigned int) noexcept
    cdef void (*targets)(int) noexcept
    cdef void (*texture_slot)(int) noexcept
    cdef void (*texture)(unsigned int) noexcept
    cdef void (*untexture)() noexcept
    cdef cbool (*vao)(unsigned int) noexcept
    cdef void (*uniform)(int, void*, int, int) noexcept
    cdef void (*instances)(int, int, int) noexcept
    cdef void (*color)(unsigned char,unsigned char,unsigned char,unsigned char) noexcept
    cdef void (*uv)(float,float) noexcept
    cdef void (*vertex)(float,float,float) noexcept
    cdef void (*point)(float,float) noexcept
    cdef void (*arrays)(int,int) noexcept
    cdef void (*indexed)(int,int,void*) noexcept
    cdef void (*matrices)(int,Matrix*,int) noexcept
    cdef int vec4
    cdef int active_buffers
    cdef bint batch_motion
    cdef object scene
    cdef cbool (*draw_geometry)(void*,void*,void*,Material*,Matrix*) noexcept
    cdef int (*draw_packets)(void*,void*,Packet*,int,Matrix*) noexcept
    cdef void *gl_calls
    cdef void *pipeline

    def __init__(self, rl):
        self.ffi = rl.ffi
        self.vec4 = rl.RL_SHADER_UNIFORM_VEC4
        self.active_buffers = 1
        self.batch_motion = False
        def entry(name):
            return int(rl.ffi.cast("uintptr_t", rl.ffi.addressof(rl.rl, name)))
        self.arrays = <void (*)(int,int) noexcept><uintptr_t>entry("rlDrawVertexArray")
        self.indexed = <void (*)(int,int,void*) noexcept><uintptr_t>entry("rlDrawVertexArrayElements")
        self.matrices = <void (*)(int,Matrix*,int) noexcept><uintptr_t>entry("rlSetUniformMatrices")
        self.draw_mesh = <void (*)(Mesh,Material,Matrix) noexcept><uintptr_t>entry("DrawMesh")
        self.previous = <void (*)(Shader,int,Matrix) noexcept><uintptr_t>entry("SetShaderValueMatrix")
        self.targets = <void (*)(int) noexcept><uintptr_t>entry("rlActiveDrawBuffers")
        self.set_value = <void (*)(Shader,int,void*,int) noexcept><uintptr_t>entry("SetShaderValue")
        self.set_values = <void (*)(Shader,int,void*,int,int) noexcept><uintptr_t>entry("SetShaderValueV")
        self.buffer = <void (*)(unsigned int) noexcept><uintptr_t>entry("rlEnableVertexBuffer")
        self.unbuffer = <void (*)() noexcept><uintptr_t>entry("rlDisableVertexBuffer")
        self.attribute = <void (*)(unsigned int,int,int,cbool,int,int) noexcept><uintptr_t>entry("rlSetVertexAttribute")
        self.enable_attr = <void (*)(unsigned int) noexcept><uintptr_t>entry("rlEnableVertexAttribute")
        self.disable_attr = <void (*)(unsigned int) noexcept><uintptr_t>entry("rlDisableVertexAttribute")
        self.texture_slot = <void (*)(int) noexcept><uintptr_t>entry("rlActiveTextureSlot")
        self.texture = <void (*)(unsigned int) noexcept><uintptr_t>entry("rlEnableTexture")
        self.untexture = <void (*)() noexcept><uintptr_t>entry("rlDisableTexture")
        self.vao = <cbool (*)(unsigned int) noexcept><uintptr_t>entry("rlEnableVertexArray")
        self.uniform = <void (*)(int,void*,int,int) noexcept><uintptr_t>entry("rlSetUniform")
        self.instances = <void (*)(int,int,int) noexcept><uintptr_t>entry("rlDrawVertexArrayInstanced")
        self.color = <void (*)(unsigned char,unsigned char,unsigned char,unsigned char) noexcept><uintptr_t>entry("rlColor4ub")
        self.uv = <void (*)(float,float) noexcept><uintptr_t>entry("rlTexCoord2f")
        self.point = <void (*)(float,float) noexcept><uintptr_t>entry("rlVertex2f")
        self.vertex = <void (*)(float,float,float) noexcept><uintptr_t>entry("rlVertex3f")

        self.rl = rl
        self.program = <void (*)(unsigned int) noexcept><uintptr_t>entry("rlEnableShader")
        self.unprogram = <void (*)() noexcept><uintptr_t>entry("rlDisableShader")
        self.unvao = <void (*)() noexcept><uintptr_t>entry("rlDisableVertexArray")
        self.default_texture = <unsigned int (*)() noexcept><uintptr_t>entry("rlGetTextureIdDefault")
        self.projection = <Matrix (*)() noexcept><uintptr_t>entry("rlGetMatrixProjection")
        self.matrix = <void (*)(int,Matrix) noexcept><uintptr_t>entry("rlSetUniformMatrix")

    @cython.boundscheck(False)
    @cython.wraparound(False)
    def cloth(self, const float[:,:,::1] take, double frame, way, flag,
              mesh, material, transform, int nodes, int wind, int pole):
        """One cubic animation sample and draw. No per-node Python objects or temporary arrays."""
        cdef Py_ssize_t n = take.shape[0]
        if n < 4 or take.shape[1] != 231 or take.shape[2] != 3 or not isfinite(frame):
            raise ValueError("invalid flag take")
        cdef double whole = floor(frame), f = frame-whole
        cdef Py_ssize_t k = <Py_ssize_t>(whole % n)
        cdef const float *a = &take[(k+n-1)%n,0,0]
        cdef const float *b = &take[k,0,0]
        cdef const float *c = &take[(k+1)%n,0,0]
        cdef const float *d = &take[(k+2)%n,0,0]
        cdef float sample[693]
        cdef float direction[2]
        cdef float position[4]
        cdef float q, r
        cdef int i
        cdef Mesh *m = <Mesh*>self.ptr(mesh)
        cdef Material *mat = <Material*>self.ptr(material)
        cdef Matrix *pose = <Matrix*>self.ptr(transform)
        direction[0], direction[1] = way
        position[0], position[1], position[2], position[3] = flag
        # Coefficients in float32, time in float64, as in Motion.at.
        for i in range(693):
            q = <float>2*a[i]-<float>5*b[i]+<float>4*c[i]-d[i]
            r = <float>3*(b[i]-c[i])+d[i]-a[i]
            sample[i] = b[i]+.5*f*(c[i]-a[i]+f*(q+f*r))
        self.set_values(mat.shader,nodes,sample,2,231)
        self.set_value(mat.shader,wind,direction,1)
        self.set_value(mat.shader,pole,position,3)
        self.draw_mesh(m[0],mat[0],pose[0])

    def floats(self, shader, int slot, values, int kind, int count):
        # Raylib numbers its float, vec2, vec3, vec4 uniforms 0..3.
        cdef float local[256]
        cdef int n = len(values)
        cdef int i
        cdef Shader sh = (<Shader*>self.ptr(shader))[0]
        if kind < 0 or kind > 3 or count < 0 or count > n//(kind+1):
            raise ValueError("invalid float uniform")
        if n <= 256:
            for i in range(n):
                local[i] = values[i]
            self.set_values(sh,slot,local,kind,count)
        else:
            data = self.ffi.new("float[]",values)
            self.set_values(sh,slot,<void*><uintptr_t>self.ffi.cast("uintptr_t",data),kind,count)

    # These are the innermost calls of procedural and HUD geometry. Releasing
    # the interpreter on each vertex lets unrelated jobs interrupt a single quad.
    def vertex3f(self, float x, float y, float z):
        self.vertex(x,y,z)

    def vertex2f(self, float x, float y):
        self.point(x,y)

    def tex_coord(self, float u, float v):
        self.uv(u,v)

    def color4ub(self, unsigned char r, unsigned char g, unsigned char b, unsigned char a):
        self.color(r,g,b,a)

    def bind_geometry(self, scene):
        import ctypes
        self.scene = scene
        self.draw_packets = NULL
        if scene is not None:
            if getattr(scene,"packets",None) is not None:
                self.draw_packets = <int (*)(void*,void*,Packet*,int,Matrix*) noexcept><uintptr_t>ctypes.cast(scene.packets,ctypes.c_void_p).value
            self.gl_calls = <void*><uintptr_t>ctypes.addressof(scene.api)
            self.pipeline = <void*><uintptr_t>ctypes.addressof(scene.pipeline)
            self.draw_geometry = <cbool (*)(void*,void*,void*,Material*,Matrix*) noexcept><uintptr_t>ctypes.cast(scene.draw,ctypes.c_void_p).value

    cdef bint adaptive(self, mesh, Material* material, Matrix* transform) except -1:
        if self.scene is None or mesh.vertexCount < 9216:
            return False
        vao = mesh.vaoId
        record = self.scene.addresses.get(vao)
        if record is None:
            self.scene.request(vao)
            return False
        if self.draw_geometry(self.gl_calls,self.pipeline,<void*><uintptr_t>record,material,transform):
            self.scene.submissions += 1
            return True
        return False

    def bind_indirect(self, job):
        import ctypes
        self.base = <void (*)(unsigned int,unsigned int,unsigned int) noexcept><uintptr_t>ctypes.cast(job.base,ctypes.c_void_p).value
        self.dispatch = <void (*)(unsigned int,unsigned int,unsigned int) noexcept><uintptr_t>ctypes.cast(job.dispatch,ctypes.c_void_p).value
        self.multi = <void (*)(unsigned int,void*,int,int) noexcept><uintptr_t>ctypes.cast(job.multi,ctypes.c_void_p).value
        self.barrier = <void (*)(unsigned int) noexcept><uintptr_t>ctypes.cast(job.barrier,ctypes.c_void_p).value
        self.bind = <void (*)(unsigned int,unsigned int) noexcept><uintptr_t>ctypes.cast(job.bind,ctypes.c_void_p).value

    cdef uintptr_t ptr(self, obj) except 0:
        return <uintptr_t>self.ffi.cast("uintptr_t", self.ffi.addressof(obj))

    def indirect(self, job, int count, matrix, material, unsigned int source):
        # The compute dispatch and draw are one unit on the context thread.
        # Keep the same material slots and ordering as City.run.
        cdef Matrix vp = (<Matrix*>self.ptr(matrix))[0]
        cdef unsigned int target = job.output
        cdef int units[7]
        cdef int i, slot, loc
        cdef float color[4]
        cdef float focal
        cdef bint hierarchy = job.hierarchy
        cdef bint cluster = job.clusters
        cdef bint detailed = cluster or hierarchy
        cdef unsigned int default_texture = self.default_texture()
        cdef unsigned int vao = job.model.meshes[0].vaoId
        shader = material.shader
        maps = material.maps
        slots = shader.locs
        self.base(0x90D2,0,source)
        self.base(0x90D2,1,target)
        self.program(job.program)
        self.matrix(job.vp,vp)
        if cluster:
            focal = job.pixels[0]
            self.uniform(job.focal,&focal,self.rl.RL_SHADER_UNIFORM_FLOAT,1)
        if not hierarchy:
            self.uniform(job.count,&count,self.rl.RL_SHADER_UNIFORM_INT,1)
        self.dispatch(count//32 if hierarchy else (count+63)//64,1,1)
        self.barrier(0x2040)
        self.base(0x90D2,0,0)
        self.base(0x90D2,1,0)
        self.program(shader.id)
        self.matrix(slots[self.rl.SHADER_LOC_MATRIX_MVP],vp)
        loc = slots[self.rl.SHADER_LOC_COLOR_DIFFUSE]
        if loc >= 0:
            color[:] = [1.,1.,1.,1.]
            self.uniform(loc,color,self.vec4,1)
        if detailed:
            self.matrix(slots[self.rl.SHADER_LOC_MATRIX_PROJECTION],self.projection())
            loc = slots[self.rl.SHADER_LOC_COLOR_SPECULAR]
            if loc >= 0:
                spec = maps[self.rl.MATERIAL_MAP_SPECULAR].color
                color[:] = [spec.r/255.,spec.g/255.,spec.b/255.,spec.a/255.]
                self.uniform(loc,color,self.vec4,1)
            units[:] = [0,1,3,4,5,6,10]
        else:
            units[0], units[1] = 0,3
        for i in range(7 if detailed else 2):
            slot = units[i]
            self.texture_slot(slot)
            self.texture(maps[slot].texture.id or default_texture)
        self.vao(vao)
        self.bind(0x8F3F,target)
        self.multi(4,NULL,count,16)
        self.bind(0x8F3F,0)
        self.unvao()
        for i in range(6 if detailed else 1,-1,-1):
            self.texture_slot(units[i])
            self.untexture()
        self.unprogram()

    def begin_motion(self):
        self.batch_motion = True

    def end_motion(self):
        self.batch_motion = False
        if self.active_buffers != 1:
            self.targets(1)
            self.active_buffers = 1

    cdef void pose_stream(self, unsigned int vao, unsigned int vbo, bint enable) noexcept:
        self.vao(vao)
        self.buffer(vbo)
        self.attribute(7,3,0x1406,False,0,0)  # previousVertex, GL_FLOAT
        if enable:
            self.enable_attr(7)
        else:
            self.disable_attr(7)
        self.unbuffer()
        self.unvao()

    def actor(self, mesh, material, transform, int loc=-1, old=None,
              int deform=-1, unsigned int previous_vbo=0):
        cdef Mesh *m = <Mesh*>self.ptr(mesh)
        cdef Material *mat = <Material*>self.ptr(material)
        cdef Matrix *pose = <Matrix*>self.ptr(transform)
        cdef Matrix prev
        cdef Packet item
        cdef unsigned int vao, current_vbo
        cdef int value, kind
        if self.batch_motion and self.draw_packets != NULL and deform < 0:
            self.packet(&item,mesh,mat)
            if loc >= 0:
                self.previous(mat.shader, loc, (<Matrix*>self.ptr(old))[0])
            value = 2 if loc >= 0 else 1
            if self.active_buffers != value:
                self.targets(value)
                self.active_buffers = value
            self.replay(&item,1,pose)
            return
        if loc >= 0:
            prev = (<Matrix*>self.ptr(old))[0]
            if deform >= 0:
                # Finish all Python access before borrowing the previous buffer.
                vao, current_vbo = mesh.vaoId, mesh.vboId[0]
                value, kind = 1, self.rl.SHADER_UNIFORM_INT
                self.pose_stream(vao,previous_vbo,True)
                self.set_value(mat.shader,deform,&value,kind)
            self.previous(mat.shader, loc, prev)
            if self.batch_motion:
                if self.active_buffers != 2:
                    self.targets(2)
                    self.active_buffers = 2
                if deform >= 0 or not self.adaptive(mesh,mat,pose):
                    self.draw_mesh(m[0], mat[0], pose[0])
            else:
                self.targets(2)
                if deform >= 0 or not self.adaptive(mesh,mat,pose):
                    self.draw_mesh(m[0], mat[0], pose[0])
                self.targets(1)
            if deform >= 0:
                value = 0
                self.set_value(mat.shader,deform,&value,kind)
                # Disabled attributes still retain a reference to their VBO.
                self.pose_stream(vao,current_vbo,False)
        else:
            if self.active_buffers != 1:
                self.targets(1)
                self.active_buffers = 1
            if not self.adaptive(mesh,mat,pose):
                self.draw_mesh(m[0], mat[0], pose[0])
        self.calls += 1

    cdef void packet(self, Packet *item, object mesh, Material *mat) except *:
        item.mesh = <Mesh*>self.ptr(mesh)
        item.material = mat
        item.resident = NULL
        if mesh.vertexCount >= 9216:
            vao = mesh.vaoId
            record = self.scene.addresses.get(vao)
            if record is None:
                self.scene.request(vao)
            else:
                item.resident = <void*><uintptr_t>record

    cdef void replay(self, Packet *items, int count, Matrix *pose) except *:
        cdef int adaptive_count = self.draw_packets(self.gl_calls,self.pipeline,items,count,pose)
        self.scene.submissions += adaptive_count
        self.scene.commands += count
        self.scene.batches += 1
        self.calls += count

    def meshes(self, list models, ident):
        cdef Matrix pose = (<Matrix*>self.ptr(ident))[0]
        cdef Packet items[128]
        cdef int n = 0
        cdef Material *mat
        if self.active_buffers != 1:
            self.targets(1)
            self.active_buffers = 1
        for model in models:
            mesh = model.meshes[0]
            mat = <Material*>self.ptr(model.materials[0])
            if self.draw_packets == NULL:
                if not self.adaptive(mesh,mat,&pose):
                    self.draw_mesh((<Mesh*>self.ptr(mesh))[0], mat[0], pose)
                self.calls += 1
                continue
            self.packet(&items[n],mesh,mat)
            n += 1
            if n == 128:
                self.replay(items,n,&pose)
                n = 0
        if n:
            self.replay(items,n,&pose)

    def mm_disc(self, tuple ring, double x, double y, double radius, double u, double v, double du, double dv):
        cdef int i
        cdef double dx, dy
        for i in range(len(ring)-1):
            self.uv(u, v)
            self.point(x, y)
            dx, dy = ring[i+1]
            self.uv(u + dx*du, v + dy*dv)
            self.point(x + dx*radius, y + dy*radius)
            dx, dy = ring[i]
            self.uv(u + dx*du, v + dy*dv)
            self.point(x + dx*radius, y + dy*radius)

    def mm_quad(self, double x, double y, double r):
        self.point(x-r, y-r)
        self.point(x-r, y+r+1)
        self.point(x+r+1, y+r+1)
        self.point(x+r+1, y-r)

    def billboard_ads(self, list quad_pairs, float u0, float v0, float u1, float v1,
                      float u2, float v2, float u3, float v3):
        cdef object q0, q1, p0, p1, p2, p3
        for q0, q1 in quad_pairs:
            p0, p1, p2, p3 = q0
            self.uv(u0, v0); self.vertex(p0[0], p0[1], p0[2])
            self.uv(u1, v1); self.vertex(p1[0], p1[1], p1[2])
            self.uv(u2, v2); self.vertex(p2[0], p2[1], p2[2])
            self.uv(u3, v3); self.vertex(p3[0], p3[1], p3[2])
            p0, p1, p2, p3 = q1
            self.uv(u0, v0); self.vertex(p0[0], p0[1], p0[2])
            self.uv(u1, v1); self.vertex(p1[0], p1[1], p1[2])
            self.uv(u2, v2); self.vertex(p2[0], p2[1], p2[2])
            self.uv(u3, v3); self.vertex(p3[0], p3[1], p3[2])

    def billboard_frames(self, list static_frames, int lit):
        cdef int r, g_, b
        cdef object fquads, p0, p1, p2, p3
        for fquads in static_frames:
            for r, g_, b, p0, p1, p2, p3 in fquads:
                if r < 0:
                    self.color(43, 42, 43, 255)
                else:
                    self.color((r * lit) // 255, (g_ * lit) // 255, (b * lit) // 255, 255)
                self.vertex(p0[0], p0[1], p0[2])
                self.vertex(p1[0], p1[1], p1[2])
                self.vertex(p2[0], p2[1], p2[2])
                self.vertex(p3[0], p3[1], p3[2])

    def billboard_wear(self, list static_wear, int lit):
        cdef int alpha
        cdef float u0, v0, u1, v1, u2, v2, u3, v3
        cdef object q0, q1, uv, p0, p1, p2, p3
        for (q0, q1), uv, alpha in static_wear:
            self.color(lit, lit, lit, alpha)
            (u0, v0), (u1, v1), (u2, v2), (u3, v3) = uv
            p0, p1, p2, p3 = q0
            self.uv(u0, v0); self.vertex(p0[0], p0[1], p0[2])
            self.uv(u1, v1); self.vertex(p1[0], p1[1], p1[2])
            self.uv(u2, v2); self.vertex(p2[0], p2[1], p2[2])
            self.uv(u3, v3); self.vertex(p3[0], p3[1], p3[2])
            p0, p1, p2, p3 = q1
            self.uv(u0, v0); self.vertex(p0[0], p0[1], p0[2])
            self.uv(u1, v1); self.vertex(p1[0], p1[1], p1[2])
            self.uv(u2, v2); self.vertex(p2[0], p2[1], p2[2])
            self.uv(u3, v3); self.vertex(p3[0], p3[1], p3[2])

    def traffic(self, dict groups, int location):
        cdef Matrix rows[32]
        cdef unsigned int tex, vao
        cdef int unit, i, start, n
        cdef int bound[6]
        for unit in range(6):
            bound[unit] = -1
        try:
            for vao, (model, items) in groups.items():
                maps = model.materials[0].maps
                for unit in (0,1,3,4,5):
                    tex = maps[unit].texture.id
                    if bound[unit] != <int>tex:
                        self.texture_slot(unit)
                        self.texture(tex)
                        bound[unit] = tex
                self.vao(vao)
                for start in range(0,len(items),16):
                    n = min(16,len(items)-start)
                    for i in range(n):
                        matrix, style, previous = items[start+i]
                        rows[2*i] = (<Matrix*>self.ptr(matrix))[0]
                        rows[2*i].m[12], rows[2*i].m[13], rows[2*i].m[14], rows[2*i].m[15] = style
                        rows[2*i+1] = (<Matrix*>self.ptr(previous))[0]
                    self.uniform(location, rows, self.vec4, 8*n)
                    self.instances(0, model.meshes[0].vertexCount, n)
                    self.calls += 1
        finally:
            for unit in range(6):
                if bound[unit] != -1:
                    self.texture_slot(unit)
                    self.untexture()

    def glows(self, basis, list queue):
        cdef double bx, by, bz, r, rx, ry, rz, ux, uy, uz, a, b, c, d, e, f
        rx,ry,rz,ux,uy,uz = basis[6:12]
        for bx, by, bz, r, cr, cg, cb, ca in queue:
            a,b,c = rx*r, ry*r, rz*r
            d,e,f = ux*r, uy*r, uz*r
            self.color(cr,cg,cb,ca)
            self.uv(0,0)
            self.vertex(bx-a-d,by-b-e,bz-c-f)
            self.uv(0,1)
            self.vertex(bx-a+d,by-b+e,bz-c+f)
            self.uv(1,1)
            self.vertex(bx+a+d,by+b+e,bz+c+f)
            self.uv(1,0)
            self.vertex(bx+a-d,by+b-e,bz+c-f)

    def beams(self, list queue):
        for x,y,z,a,u,v,w,b,p,q,r,c,red,green,blue in queue:
            self.color(red,green,blue,a)
            self.vertex(x,y,z)
            self.color(red,green,blue,b)
            self.vertex(u,v,w)
            self.color(red,green,blue,c)
            self.vertex(p,q,r)

    def depth(self, meshes):
        for mesh in meshes:
            self.vao(mesh.vaoId)
            if mesh.indices:
                self.indexed(0,mesh.triangleCount*3,NULL)
            else:
                self.arrays(0,mesh.vertexCount)
            self.calls += 1

    def actor_depth(self, Shadows source, unsigned int vao, list moving, int loc,
                    const float[::1] vp, uintptr_t multi):
        cdef Matrix transforms[64]
        cdef int first[64]
        cdef int count[64]
        cdef int start, n
        self.vao(vao)
        for start in range(0,len(moving),64):
            batch = moving[start:start+64]
            n = len(batch)
            source.fill(batch,vp,<float[:1024]> &transforms[0].m[0],<int[:64]>first,<int[:64]>count)
            self.matrices(loc,transforms,n)
            (<void (*)(unsigned int,int*,int*,int) noexcept>multi)(4,first,count,n)
            self.calls += 1


def place_trees(list pieces, float[:,::1] positions, float[:,::1] texcoords, unsigned char[:,::1] colors):
    # Write straight into the final chunk buffers. Match treegen.place's
    # float32 position arithmetic and float64 tint, including wind alpha.
    cdef const float[:,::1] pos, uv
    cdef const unsigned char[:,::1] rgba
    cdef float x, z, ground, scale, ca, sa, px, pz
    cdef double tint
    cdef Py_ssize_t i, k, n, start = 0
    for (pos,uv,rgba), x,z,ground,scale,ca,sa,tint in pieces:
        n = pos.shape[0]
        with nogil:
            for i in range(n):
                px = pos[i,0]*scale
                pz = pos[i,2]*scale
                positions[start+i,0] = px*ca - pz*sa + x
                positions[start+i,1] = pos[i,1]*scale + ground
                positions[start+i,2] = px*sa + pz*ca + z
                texcoords[start+i,0] = uv[i,0]
                texcoords[start+i,1] = uv[i,1]
                for k in range(3):
                    colors[start+i,k] = <unsigned char>min(255., rgba[i,k]*tint)
                colors[start+i,3] = rgba[i,3]
        start += n
