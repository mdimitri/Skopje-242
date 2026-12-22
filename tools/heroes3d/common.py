"""Shared pieces: hands, ears, shoes."""
from sdf import *
import body as B
from body import HC, Skel, clean, recolor, rigid, rim, ring, sheet, shell, sm, split_uv, weld_hand

def hand(sk, s, L, tris=172, grip=1., weld=None, wr=.165):
    """relaxed grip, L = wrist to knuckle-end length; left hand sculpt (palm to -x, thumb forward) at the rest wrist"""
    g = grip
    palm = box((0, -.27, 0), (.125, .29, .25), .11); f = [palm, cap((0, .25 if weld else .03, 0), (0, -.15, 0), wr, .17)]
    for z, l in ((.20, .95), (.068, 1.03), (-.068, 1.), (-.195, .86)):
        a = (.015, -.50, z); b = (-.07 * g, -.50 - .26 * l, z * 1.03); c = (-.30 * g, -.52 - .30 * l, z * 1.0); d = (-.42 * g, -.42 - .20 * l, z * .97)
        f.append(chain([(*a, .082), (*b, .078), (*c, .072), (*d, .064)]))
    th = chain([(-.02, -.13, .20, .10), (-.13, -.33, .335, .088), (-.29, -.50, .33, .075)])
    p = solid(U(.035, U(.05, *f[:2]), *f[2:], th), (-.6, -.95, -.36), (.25, .02 if weld else .22, .48), 84, tris, 'Skin', 'hand1', sym=False, open_top=bool(weld))
    split_uv(p, lambda c, n: n[0] > 0)          # back of the hand / palm
    p.V *= L; p.V = p.V @ sk.armR.T + sk.J['hand1']
    p.boost = 1.1; p = p if s == 1 else p.mirror()
    if weld: weld_hand(weld, p, sk, s); return None
    return p

def grip_point(sk, s, L):
    """centre of the closed fist in rest space"""
    q = np.array((-.20, -.62, 0.)) * L @ sk.armR.T + sk.J['hand1']; return q * (s, 1, 1)

def in_hand(p, sk, s, L, out=0., pre=None):
    """place a prop modelled around the fist centre (handle along z, thumb side up = +z ... hand pointing down)"""
    if pre is not None: p.V = p.V @ np.array(pre)          # pre = the hand's posed rotation in which the prop stands upright
    p.V = p.V + np.array((-s * out, 0, 0))
    R = sk.armR if s == 1 else rot(0, 0, -(90 - sk.down)); p.V = p.V @ R.T + grip_point(sk, s, L); p.bone = 'hand1' if s == 1 else 'hand-1'; return p

def ear(c, r, a=(0, -28, 6), k=1.):
    """r = half height; one sided, use inside a mirrored head"""
    e = U(.05, ell((0, .12, 0), (.16, .84, .62)), ell((0, -.62, .12), (.13, .36, .3)))
    helix = tor((0, .15, 0), .6, .13, (0, 90, 0), (1, 1.2, 1.)); conch = ell((.24, .08, .08), (.27, .52, .36))
    return place(D(.05, U(.06, e, helix), conch), c, r, (a[0], a[1], a[2]))

def at_foot(p, sk, s, toe=8, S=1.):
    p.V = p.V * S @ rot(0, toe, 0).T + np.array((sk.J['foot1'][0], 0, sk.J['foot1'][2])); p.bone = 'foot1'
    return p if s == 1 else p.mirror()

def on_face(base, pts, lift=0.):
    """(x, y, r) -> (x, y, z on the front surface, r)"""
    return [(x, y, zsurf(base, x, y) + lift, r) for x, y, r in pts]

def sym_path(pts):
    """half path starting on x = 0 -> full path"""
    return [(-p[0], *p[1:]) for p in pts[:0:-1]] + list(pts)

def ribbon(path, width, thick, mat, bone, W=None, out=None):
    """flat strap: path points and a width vector per point (or one for all)"""
    P = np.array(path, float); w = np.asarray(width, float)
    w = np.broadcast_to(w, P.shape) if w.ndim == 1 else w
    q = sheet([[tuple(p - q), tuple(p + q)] for p, q in zip(P, w)], mat, W=W, thick=0, bone=bone); s = 0.
    for f in q.F:                              # face away from the middle of the arc, or along `out`
        v = q.V[list(f)]; s += np.cross(v[1] - v[0], v[2] - v[0]) @ (np.array(out) if out is not None else v.mean(0) - P.mean(0))
    if s < 0: q.F = [f[::-1] for f in q.F]
    return rim(q, thick)

def shoe(levels, sk, s, toe=8, p=2.6, n=12, cap=None):
    """levels bottom-up: (y, half width, z back, z front, material above); cap = (levels, material) recolours the toe"""
    V, F, M = [], [], []
    for y, w, zb, zf, m in levels:
        cz, r = (zb + zf) / 2, (zf - zb) / 2
        for k in range(n):
            t = math.tau * (k + .5) / n; c, q = math.cos(t), math.sin(t)
            x = w * math.copysign(abs(c) ** (2 / p), c); z = math.copysign(abs(q) ** (2 / p), q)
            V.append((x * (1 - .13 * max(0, -z)), y, cz + r * z))
    for j in range(len(levels) - 1):
        for k in range(n):
            a, b = j * n + k, j * n + (k + 1) % n; F.append((a, a + n, b + n, b))
            M.append(cap[1] if cap and j in cap[0] and k in (1, 2, 3, 4) else levels[j][4])
    F.append(tuple(range(n))); M.append(levels[0][4]); e = (len(levels) - 1) * n; F.append(tuple(range(e, e + n))[::-1]); M.append(levels[-1][4])
    q = Part(V, F, M, 'foot1'); return at_foot(q, sk, s, toe)

def collar(sk, r, h, fl, mat, y, gap, n=11, dz=0., sx=1.12, dip=.020, fall=.35, thick=.004):
    rows = []
    for dr, dy in ((0, 0), (.004, h), (fl, h * fall)):
        row = []
        for i in range(n):
            t = math.radians(90 + gap + (360 - 2 * gap) * i / (n - 1))
            row.append(((r + dr) * sx * math.cos(t), y + dy - dip * max(0, math.sin(t)), (r + dr) * math.sin(t) + dz))
        rows.append(row)
    q = sheet(rows, mat, thick=0, bone='torso'); q.F = [f[::-1] for f in q.F]
    return rim(q, thick)

def ears(hc, hs, c, r, a=(0, -38, 8), tris=112, mat='Skin'):
    f = place(ear(c, r, a), hc, hs); o = np.array(hc) + np.array(c) * hs; R = r * hs * 1.25
    p = solid(f, o - R, o + R, 44, tris, mat, 'head', sym=False, boost=1.2); return [p, p.mirror()]

def ik(sk, pose, s, wrist, pole=(0, -1, 0), hand=None):
    """bend arm `s` so the wrist reaches a point (sculpt units, posed space); writes arm / fore / hand rotations into pose.
    pole: where the elbow points; hand: wanted world rotation of the hand (3x3)"""
    from build import fk
    k = '1' if s == 1 else '-1'; w = fk(sk, pose); pr, _ = w['torso']; sh = w['arm' + k][1]
    d = np.array(wrist, float) - sh; L = min(np.linalg.norm(d), (sk.lu + sk.lf) * .999); d /= np.linalg.norm(d)
    x = (sk.lu ** 2 - sk.lf ** 2 + L * L) / (2 * L); p = np.array(pole, float); p -= d * (p @ d); p /= np.linalg.norm(p)
    el = sh + d * x + p * math.sqrt(max(0, sk.lu ** 2 - x * x)); wr = sh + d * L
    n = np.cross(wr - el, el - sh); n /= np.linalg.norm(n)          # hinge axis, +x for a natural forward bend
    if n[0] < 0 and abs(n[0]) > .3: n = -n
    def frame(v): y = -v / np.linalg.norm(v); z = np.cross(n, y); return np.stack((n, y, z), 1)
    A, F = frame(el - sh), frame(wr - el)
    pose['arm' + k] = pr.T @ A; pose['fore' + k] = A.T @ F; pose['hand' + k] = F.T @ np.array(hand) if hand is not None else np.eye(3)
    return pose

def rings(levels, sk, mat, W=None, thick=.004, bone=None, kind='body'):
    """closed garment tube; levels: ring() arguments, top to bottom"""
    rows = []
    for l in levels:
        h = ring(*l); rows.append(h + [(-x, y, z) for x, y, z in h[-2:0:-1]])
    q = sheet(rows, mat, thick=thick, closed=True, uv='seams'); q.F = [f[::-1] for f in q.F]
    q.W = rigid(len(q.V), bone) if bone else sk.weights(q.V, kind)
    return q

def hoop(c, rx, ry, r, mat, bone, n=9, k=3, a=None, arc=(0, 360)):
    full = arc[1] - arc[0] >= 360; t = np.radians(np.linspace(*arc, n + 1)[:-1] if full else np.linspace(*arc, n))
    q = tube([(rx * math.cos(x), ry * math.sin(x), 0, r) for x in t], k, mat, bone, closed=full, up=(0, 0, 1)); return q.moved(c, 1., a)

def band(c, r, h, mat, bone, n=9, a=None):
    return lathe([(-h, r), (h, r)], n, mat, bone, caps=(False, False)).moved(c, 1., a)

def arm_band(sk, s, t, r, h, mat, bone):
    q = lathe([(-h, r * .96), (0, r * 1.06), (h, r * .96)], 9, mat, bone, caps=(False, False)); q.V = q.V @ sk.armR.T + sk.J['arm1'] + sk.dir * t
    return q if s == 1 else q.mirror()

def coronal(p, z=None, t=.4):
    """front / back UV halves at depth z (default: t of the way from the back)"""
    if z is None: a, b = p.V[:, 2].min(), p.V[:, 2].max(); z = a + (b - a) * t
    return split_uv(p, lambda c, n: c[2] > z)
