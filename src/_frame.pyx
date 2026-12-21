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

    def fill(self, list batch, const float[::1] vp, float[::1] matrices,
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


cdef struct Body:
    double x, y, radius
    int cx, cy
    bint awake


def body_pairs(bodies, radii):
    # The active street set is small. A contiguous pass over snapshots is
    # cheaper than 25 Python dictionary probes per awake body. Sort only
    # overlapping neighbours in the reference grid traversal order.
    cdef Body data[256]
    cdef Body *a
    cdef Body *b
    cdef int n=len(bodies), i, j
    cdef double dx, dy, r
    if n > 256:
        raise ValueError("use the spatial grid for larger sets")
    for i in range(n):
        car = bodies[i]
        a = &data[i]
        a.x, a.y, a.radius = car.x, car.y, radii[car.kind]
        a.cx, a.cy = int(car.x//20), int(car.y//20)
        a.awake = (getattr(car, "rest_n", 0) < 60 or car.player_car or car.ctl is not None
                   or car.vx != 0. or car.vy != 0. or car.w != 0.)
    out = []
    for i in range(n):
        a = &data[i]
        if not a.awake:
            continue
        hits = []
        for j in range(n):
            b = &data[j]
            if j == i or (j < i and b.awake):
                continue
            if abs(a.cx-b.cx) > 2 or abs(a.cy-b.cy) > 2:
                continue
            dx, dy, r = a.x-b.x, a.y-b.y, a.radius+b.radius
            if dx*dx + dy*dy < r*r:
                hits.append((b.cx,b.cy,j))
        hits.sort()
        for _, _, j in hits:
            out.append((i,j) if i < j else (j,i))
    return out
