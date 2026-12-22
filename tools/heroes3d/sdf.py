"""Signed-distance sculpting + low-poly part builders (y up, character faces +z, his/her left is +x)."""
import math
import numpy as np
import bpy, bmesh
from skimage.measure import marching_cubes

def rot(rx=0, ry=0, rz=0):
    a, b, c = map(math.radians, (rx, ry, rz))
    X = np.array([[1,0,0],[0,math.cos(a),-math.sin(a)],[0,math.sin(a),math.cos(a)]])
    Y = np.array([[math.cos(b),0,math.sin(b)],[0,1,0],[-math.sin(b),0,math.cos(b)]])
    Z = np.array([[math.cos(c),-math.sin(c),0],[math.sin(c),math.cos(c),0],[0,0,1]])
    return Y @ X @ Z

def _loc(P, c, r):
    q = P - np.asarray(c, np.float32)
    return q if r is None else q @ rot(*r).astype(np.float32)

def ell(c, r, a=None):
    r = np.asarray(r, np.float32)
    def f(P):
        q = _loc(P, c, a)
        k0 = np.sqrt(((q / r) ** 2).sum(-1)); k1 = np.sqrt(((q / (r * r)) ** 2).sum(-1))
        return k0 * (k0 - 1) / np.maximum(k1, 1e-9)
    return f

def box(c, h, rd=0., a=None):
    h = np.asarray(h, np.float32)
    def f(P):
        q = np.abs(_loc(P, c, a)) - (h - rd)
        return np.sqrt((np.maximum(q, 0) ** 2).sum(-1)) + np.minimum(q.max(-1), 0) - rd
    return f

def cap(a, b, ra, rb=None):
    a, b = np.asarray(a, np.float32), np.asarray(b, np.float32); rb = ra if rb is None else rb
    ab = b - a; L = max(float(ab @ ab), 1e-12)
    def f(P):
        q = P - a; t = np.clip(q @ ab / L, 0, 1)
        return np.sqrt(((q - t[:, None] * ab) ** 2).sum(-1)) - (ra + (rb - ra) * t)
    return f

def chain(pts, k=0.):
    """pts: (x,y,z,radius) polyline"""
    fs = [cap(p[:3], q[:3], p[3], q[3]) for p, q in zip(pts, pts[1:])]
    return U(k, *fs)

def tor(c, R, r, a=None, s=(1, 1, 1)):      # ring in the local xy plane
    s = np.asarray(s, np.float32)
    def f(P):
        q = _loc(P, c, a) / s
        return (np.sqrt((np.sqrt(q[:, 0]**2 + q[:, 1]**2) - R)**2 + q[:, 2]**2) - r) * float(s.min())
    return f

def half(n, d):                               # keeps the side where n.p < d
    n = np.asarray(n, np.float32); n = n / np.linalg.norm(n)
    return lambda P: P @ n - d

def U(k, *fs):
    def f(P):
        d = fs[0](P)
        for g in fs[1:]:
            e = g(P)
            if k > 0:
                h = np.clip(.5 + .5 * (e - d) / k, 0, 1); d = e * (1 - h) + d * h - k * h * (1 - h)
            else: d = np.minimum(d, e)
        return d
    return f

def D(k, a, *bs):
    def f(P):
        d = a(P)
        for b in bs:
            e = -b(P)
            if k > 0:
                h = np.clip(.5 - .5 * (e - d) / k, 0, 1); d = e * (1 - h) + d * h + k * h * (1 - h)
            else: d = np.maximum(d, e)
        return d
    return f

def I(k, a, b): return D(k, a, lambda P: -b(P))
def off(f, r): return lambda P: f(P) - r
def disp(f, g): return lambda P: f(P) - g(P)
def mirx(f): return lambda P: f(np.concatenate((np.abs(P[:, :1]), P[:, 1:]), 1))
def place(f, c, s=1., a=None):                # local sculpt -> placed
    return lambda P: f((_loc(P, c, a) / s).astype(np.float32)) * s

def zsurf(f, x, y, z0=3., z1=-.5):
    """front surface depth of f at (x, y)"""
    z = np.linspace(z0, z1, 700); P = np.stack((np.full(700, x), np.full(700, y), z), 1).astype(np.float32)
    i = np.argmax(f(P) < 0)
    return float(z[i])

class Part:
    def __init__(s, V, F, mat, bone=None, W=None, seams=(), sharp=None, smooth=True, uv='smart', boost=1.):
        s.V = np.asarray(V, float).reshape(-1, 3); s.F = [tuple(int(i) for i in f) for f in F]
        s.mat = mat if isinstance(mat, list) else [mat] * len(s.F)
        s.bone, s.W, s.seams, s.smooth, s.uv, s.boost = bone, W, set(map(frozenset, seams)), smooth, uv, boost
    @property
    def tris(s): return sum(len(f) - 2 for f in s.F)
    def moved(s, c=(0,0,0), k=1., a=None):
        R = np.eye(3) if a is None else rot(*a)
        s.V = (s.V * k) @ R.T + np.asarray(c, float); return s
    def copy(s):
        p = Part(s.V.copy(), s.F, list(s.mat), s.bone, s.W, smooth=s.smooth, uv=s.uv, boost=s.boost); p.seams = set(s.seams); return p
    def mirror(s):
        p = s.copy(); p.V[:, 0] *= -1; p.F = [f[::-1] for f in p.F]
        if isinstance(p.bone, str): p.bone = p.bone[:-1] + '-1' if p.bone.endswith('1') and not p.bone.endswith('-1') else p.bone
        return p

def _decimate(V, F, target):
    me = bpy.data.meshes.new('d'); me.from_pydata([tuple(v) for v in V], [], [tuple(int(i) for i in f) for f in F]); me.update()
    o = bpy.data.objects.new('d', me); bpy.context.scene.collection.objects.link(o)
    m = o.modifiers.new('d', 'DECIMATE'); m.ratio = min(1., target / len(F)); m.use_collapse_triangulate = True
    dg = bpy.context.evaluated_depsgraph_get(); e = o.evaluated_get(dg).to_mesh()
    bm = bmesh.new(); bm.from_mesh(e)
    V2 = np.array([v.co[:] for v in bm.verts]); F2 = [tuple(v.index for v in f.verts) for f in bm.faces]
    B = np.array([v.is_boundary for v in bm.verts]); bm.free()
    bpy.data.objects.remove(o); bpy.data.meshes.remove(me)
    return V2, F2, B

def solid(f, lo, hi, n, tris, mat, bone, sym=True, open_top=False, **kw):
    """mesh f inside the box lo..hi with n cells on the longest side, reduced to about `tris` triangles"""
    lo, hi = np.array(lo, float), np.array(hi, float)
    if sym: lo[0] = 0.
    h = (hi - lo).max() / n
    ax = [np.arange(lo[i], hi[i] + h, h, dtype=np.float32) for i in range(3)]
    G = np.stack(np.meshgrid(*ax, indexing='ij'), -1).reshape(-1, 3)
    vals = np.concatenate([f(G[i:i + 400000]) for i in range(0, len(G), 400000)]).reshape([len(a) for a in ax]).astype(np.float32)
    for a in range(3):                         # close the box sides (not the mirror plane)
        sl = [slice(None)] * 3
        for e in (0, -1):
            if a == 0 and e == 0 and sym or a == 1 and e == -1 and open_top: continue
            sl[a] = e; vals[tuple(sl)] = np.maximum(vals[tuple(sl)], h * .5)
    V, F, _, _ = marching_cubes(vals, 0., spacing=(h,) * 3, gradient_direction='descent')
    V = V + lo
    V, F, B = _decimate(V, F, tris / (2 if sym else 1))
    if sym:
        B &= V[:, 0] < h * 1.5; V[B, 0] = 0.
        n0 = len(V); idx = np.where(B, np.arange(n0), np.arange(n0) + n0)
        F = F + [tuple(int(idx[i]) for i in f[::-1]) for f in F]
        V = np.concatenate((V, V * (-1, 1, 1)))
        used = sorted({i for f in F for i in f}); m = {i: j for j, i in enumerate(used)}
        V = V[used]; F = [tuple(m[i] for i in f) for f in F]
        F = [f for f in F if len(set(f)) == 3]
    return Part(V, F, mat, bone, **kw)

def lathe(prof, n, mat, bone, mats=None, caps=(True, True), a0=0., **kw):
    """prof: (y, radius) bottom-up, spun about y"""
    V, F, M = [], [], []
    S = set()
    for y, r in prof:
        for k in range(n):
            t = a0 + math.tau * k / n; V.append((r * math.cos(t), y, r * math.sin(t)))
    for j in range(len(prof) - 1):
        for k in range(n):
            a, b = j * n + k, j * n + (k + 1) % n
            F.append((a, a + n, b + n, b)); M.append(mats[j] if mats else mat)
        S.add(frozenset((j * n, j * n + n)))
    if caps[0]: F.append(tuple(range(n))); M.append(mats[0] if mats else mat)
    if caps[1]: F.append(tuple(range((len(prof) - 1) * n, len(prof) * n))[::-1]); M.append(mats[-1] if mats else mat)
    return Part(V, F, M, bone, seams=S, **kw)

def tube(path, sides, mat, bone, flat=1., closed=False, tip=True, up=(0, 0, 1), **kw):
    """path: (x,y,z,r); a tapered tube (hair locks, chains, frames)"""
    P = np.array([p[:3] for p in path], float); R = [p[3] for p in path]; n = len(P)
    V, F = [], []
    for i in range(n):
        d = P[(i + 1) % n] - P[i - 1] if closed else P[min(i + 1, n - 1)] - P[max(i - 1, 0)]
        d /= np.linalg.norm(d) + 1e-12
        u = np.cross(up, d); u = u / np.linalg.norm(u) if np.linalg.norm(u) > .05 else np.cross((1, .1, 0), d)
        u /= np.linalg.norm(u); w = np.cross(d, u)
        for k in range(sides):
            t = math.tau * (k + .5) / sides; V.append(P[i] + R[i] * (math.cos(t) * u + math.sin(t) * w * flat))
    for i in range(n if closed else n - 1):
        for k in range(sides):
            a, b = i * sides + k, i * sides + (k + 1) % sides; c = ((i + 1) % n) * sides
            F.append((a, b, c + (k + 1) % sides, c + k))
    if not closed:
        F.append(tuple(range(sides))[::-1])
        e = (n - 1) * sides
        F.append(tuple(range(e, e + sides)))
    p = Part(V, F, mat, bone, **kw)
    if not closed and R[-1] < 1e-4:            # collapse to a point
        m = lambda i: min(i, e)
        p.F = [f for f in (tuple(dict.fromkeys(m(i) for i in f)) for f in p.F) if len(f) > 2]; p.V = p.V[:e + 1]; p.mat = p.mat[:len(p.F)]
    return p

def eye(c, r, gaze=(0, 0), iris='Iris', seg=10, ir=.5, pr=.24):
    """front half of an eyeball: pupil, iris and white as real face loops"""
    V, F, M = [(0, 0, 1.)], [], []
    ang = [math.asin(pr), math.asin(ir), math.radians(62), math.radians(100)]
    for a in ang:
        for k in range(seg):
            t = math.tau * k / seg; V.append((math.sin(a) * math.cos(t), math.sin(a) * math.sin(t), math.cos(a)))
    for k in range(seg): F.append((0, 1 + k, 1 + (k + 1) % seg)); M.append('Pupil')
    for j, m in enumerate((iris, 'EyeWhite', 'EyeWhite')):
        for k in range(seg):
            a, b = 1 + j * seg + k, 1 + j * seg + (k + 1) % seg; F.append((a, a + seg, b + seg, b)); M.append(m)
    p = Part(V, F, M, 'head', uv='front'); return p.moved(c, r, (gaze[0], gaze[1], 0))

def lid(c, r, open_deg, tilt=0., mat='Skin', seg=6, upper=True, th=1.09, yaw=0, lash=None):
    """eyelid: a slice of a slightly larger sphere, hinged on the x axis; open_deg = angle above/below the view axis"""
    V, F, M = [], [], []
    s = 1 if upper else -1
    A = [open_deg, open_deg + (96 - open_deg) * .5, 100]
    rows = [(A[0], 1.), (A[0], th), (A[1], th), (A[2], th)]
    for a, k in rows:
        for i in range(seg + 1):
            u = math.radians(-88 + 176 * i / seg); e = math.radians(a) * s
            x = math.sin(u); d = math.cos(u); V.append((k * x, k * d * math.sin(e), k * d * math.cos(e)))
    for j in range(3):
        for i in range(seg):
            a = j * (seg + 1) + i; q = (a, a + 1, a + seg + 2, a + seg + 1); F.append(q if upper else q[::-1]); M.append(lash if lash and j == 0 else mat)
    return Part(V, F, M, 'head').moved(c, r, (0, yaw, tilt))
