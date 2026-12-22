"""Quad-loop body: torso, legs and arms are one welded surface with three loops at every joint."""
import math
import numpy as np
from sdf import Part, rot

def sm(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)

BONES = ['pelvis', 'torso', 'head', 'thigh1', 'calf1', 'foot1', 'arm1', 'fore1', 'hand1', 'thigh-1', 'calf-1', 'foot-1', 'arm-1', 'fore-1', 'hand-1']
PARENT = {'pelvis': None, 'torso': 'pelvis', 'head': 'torso', **{f'{c}{s}': (f'{p}{s}' if p not in ('pelvis', 'torso') else p) for s in ('1', '-1')
          for c, p in (('thigh', 'pelvis'), ('calf', 'thigh'), ('foot', 'calf'), ('arm', 'torso'), ('fore', 'arm'), ('hand', 'fore'))}}

class Skel:
    """joints of the left (+x) side; the arm chain lies on a straight line `down` degrees below horizontal"""
    def __init__(s, pelvis, waist, neck, hip, knee, ankle, shoulder, l_up, l_fo, down=48.):
        a = math.radians(down); s.down = down
        s.dir = np.array((math.cos(a), -math.sin(a), 0.))
        sh = np.array(shoulder, float)
        J = {'pelvis': pelvis, 'torso': waist, 'head': neck, 'thigh1': hip, 'calf1': knee, 'foot1': ankle,
             'arm1': sh, 'fore1': sh + s.dir * l_up, 'hand1': sh + s.dir * (l_up + l_fo)}
        s.J = {k: np.array(v, float) for k, v in J.items()}
        for k in list(s.J):
            if k.endswith('1'): s.J[k[:-1] + '-1'] = s.J[k] * (-1, 1, 1)
        s.lu, s.lf = l_up, l_fo
        s.armR = rot(0, 0, 90 - down)          # hanging-down hand sculpt -> rest direction (left side)

    def weights(s, V, kind='body', soft=1.):
        """kind: body (all), leg / arm limit what the limb regions may use"""
        V = np.asarray(V); n = len(V); J = s.J; W = {b: np.zeros(n) for b in BONES}
        y = V[:, 1]; ax = np.abs(V[:, 0]); side = V[:, 0] >= 0
        u = (y - J['torso'][1]) / (J['head'][1] - J['torso'][1])
        wt = sm(-.16, .20, u); wh = sm(.86, 1.04, u) * (ax < J['arm1'][0] * .7)
        hip, knee, ank = J['thigh1'], J['calf1'], J['foot1']
        L = hip[1] - knee[1]
        th = sm(hip[1] + .22 * L, hip[1] - .45 * L, y)          # pelvis -> thigh
        b = max(1e-4, hip[0] * .38); lr = np.where(y > hip[1] - .30 * L, sm(-b, b, V[:, 0]), side * 1.)
        rk = .26 * L * soft; ca = sm(knee[1] + rk, knee[1] - rk, y); fo = sm(ank[1] + .10 * L, ank[1] - .06 * L, y)
        # arm coordinates
        q = np.stack((ax, y, V[:, 2]), 1) - J['arm1']; t = q @ s.dir; rad = np.linalg.norm(q - t[:, None] * s.dir, axis=1)
        arm = sm(-.30 * s.lu, .34 * s.lu, t) if kind != 'leg' else np.zeros(n)
        if kind == 'body': arm = arm * (1 - sm(.35 * s.lu, .85 * s.lu, rad)) * sm(J['arm1'][1] - .75 * s.lu, J['arm1'][1] - .35 * s.lu, y)
        re = .24 * s.lf; fa = sm(s.lu - re, s.lu + re, t); ha = sm(s.lu + s.lf - .16 * s.lf, s.lu + s.lf + .06 * s.lf, t)
        if kind == 'arm': th = th * 0; wt = np.ones(n); wh = wh * 0
        core = 1 - arm; legw = th * core * (1 - wt) if kind != 'leg' else th
        W['head'] = core * wh; W['torso'] = core * (1 - wh) * wt * (1 if kind != 'leg' else (1 - th))
        W['pelvis'] = np.maximum(0, core * (1 - wt) - legw) if kind != 'leg' else (1 - th) * (1 - wt)
        for S, m in (('1', lr), ('-1', 1 - lr)):
            W['thigh' + S] = legw * m * (1 - ca); W['calf' + S] = legw * m * ca * (1 - fo); W['foot' + S] = legw * m * ca * fo
            z = (side if S == '1' else ~side) * 1.
            W['arm' + S] = arm * z * (1 - fa); W['fore' + S] = arm * z * fa * (1 - ha); W['hand' + S] = arm * z * fa * ha
        M = np.stack([W[b] for b in BONES], 1)
        return clean(M)

def clean(M):
    k = np.argsort(-M, 1)[:, 4:]; np.put_along_axis(M, k, 0., 1); M[M < .012] = 0
    return M / np.maximum(M.sum(1, keepdims=True), 1e-9)

def rigid(n, bone):
    M = np.zeros((n, len(BONES))); M[:, BONES.index(bone)] = 1; return M

HC = 9          # half-ring vertices, back centre -> side -> front centre
def ring(y, rx, zf, zb, cz=0., p=2., tilt=0.):
    out = []
    for i in range(HC):
        t = -math.pi / 2 + math.pi * i / (HC - 1); c, s = math.cos(t), math.sin(t)
        x = rx * abs(c) ** (2 / p) if 0 < i < HC - 1 else 0.; q = math.copysign(abs(s) ** (2 / p), s) if abs(s) > 1e-9 else 0.
        z = cz + (zf if s > 0 else zb) * q
        out.append((x, y + tilt * q, z))
    return out

def bump(V, c, r, amt, d=None):
    """soft muscle / cloth bulge mirrored left-right; d None = push away from the centre line"""
    c = np.array(c, float); r = np.array(r if hasattr(r, '__len__') else (r,) * 3, float)
    q = (np.abs(V * (1, 0, 0)) + V * (0, 1, 1) - c) / r; w = np.exp(-(q ** 2).sum(1))[:, None]
    D_ = np.array(d, float) if d is not None else None
    s = np.where(V[:, :1] >= 0, 1., -1.)
    return V + amt * w * (D_ * np.concatenate((s, np.ones_like(s), np.ones_like(s)), 1))

def body(sk, torso, legs, arms, hole, bumps=(), crotch=.012):
    """torso rows: (y, rx, zf, zb, cz, p, tilt, material above); legs rows: (y, cx, cz, rx, rz, material below)
    arms rows: (t, r_across, r_up, material after); hole: first torso row of the 3-row arm opening"""
    V, F, M, S = [], [], [], []
    def add(r): V.extend(r); return list(range(len(V) - len(r), len(V)))
    R = [add(ring(*t[:7])) for t in torso]
    for j in range(len(R) - 1):
        for i in range(HC - 1):
            if hole <= j < hole + 3 and i in (3, 4): continue
            F.append((R[j][i], R[j + 1][i], R[j + 1][i + 1], R[j][i + 1])); M.append(torso[j][7])
        S.append((R[j][0], R[j + 1][0]))
        if torso[j][7] == torso[0][7] : S.append((R[j][8], R[j + 1][8]))
        if j and torso[j][7] != torso[j - 1][7]: S += list(zip(R[j], R[j][1:]))
    # leg: 9 half-ring verts + 3 on the crotch line
    a, b = np.array(V[R[0][0]]), np.array(V[R[0][8]])
    cr = add([tuple(b + (a - b) * k / 4 + (0, -crotch * math.sin(math.pi * k / 4), 0)) for k in (1, 2, 3)])
    S += list(zip([R[0][8]] + cr, cr + [R[0][0]]))
    prev = R[0] + cr
    for j, (y, cx, cz, rx, rz, mat) in enumerate(legs):
        cur = add([(cx + rx * math.cos(math.radians(30 * (i - 4))), y, cz + rz * math.sin(math.radians(30 * (i - 4)))) for i in range(12)])
        for i in range(12):
            F.append((cur[i], prev[i], prev[(i + 1) % 12], cur[(i + 1) % 12])); M.append(legs[max(0, j - 1)][5])
        S.append((prev[10], cur[10]))
        if j > 1 and legs[j - 1][5] != legs[j - 2][5]: S += list(zip(prev, prev[1:] + prev[:1]))
        prev = cur
    leg_end = prev
    arm0 = len(V)
    # arm: ten-sided, bridged to the opening
    h = hole; loop = [R[h][3], R[h][4], R[h][5], R[h + 1][5], R[h + 2][5], R[h + 3][5], R[h + 3][4], R[h + 3][3], R[h + 2][3], R[h + 1][3]]
    S += list(zip(loop, loop[1:] + loop[:1]))
    d = sk.dir; fwd = np.array((0, 0, 1.)); up = np.cross(fwd, d); o = sk.J['arm1']
    if up[1] < 0: up = -up
    lc = np.mean([V[i] for i in loop], 0); ang = np.unwrap([math.atan2((np.array(V[i]) - lc) @ up, (np.array(V[i]) - lc) @ fwd) for i in loop])
    sgn = 1 if ang[-1] > ang[0] else -1; a0 = np.mean(ang - sgn * math.tau / 10 * np.arange(10))
    prev = loop; f0 = len(F)
    for j, (t, ra, ru, mat, *oz) in enumerate(arms):
        c = o + d * t + (np.array((0, 0, oz[0])) if oz else 0)
        cur = add([tuple(c + fwd * ra * math.cos(a0 + sgn * math.tau * i / 10) + up * ru * math.sin(a0 + sgn * math.tau * i / 10)) for i in range(10)])
        for i in range(10):
            F.append((prev[i], prev[(i + 1) % 10], cur[(i + 1) % 10], cur[i])); M.append(arms[max(0, j - 1)][3])
        S.append((prev[0], cur[0]))
        if j > 1 and arms[j - 1][3] != arms[j - 2][3]: S += list(zip(prev, prev[1:] + prev[:1]))
        prev = cur
    arm_end = prev
    q = np.array([V[i] for i in F[f0 + 10]]); c = q.mean(0) - o          # wind the sleeve outwards
    if np.cross(q[1] - q[0], q[2] - q[0]) @ (c - d * (c @ d)) < 0: F[f0:] = [f[::-1] for f in F[f0:]]
    V = np.array(V, float)
    # mirror and weld on x = 0
    n = len(V); on = np.abs(V[:, 0]) < 1e-9; idx = np.where(on, np.arange(n), np.arange(n) + n)
    V2 = np.concatenate((V, V * (-1, 1, 1)))
    F2 = F + [tuple(int(idx[i]) for i in f[::-1]) for f in F]; M2 = M + M
    S2 = [tuple(e) for e in S] + [(int(idx[a]), int(idx[b])) for a, b in S]
    used = sorted({i for f in F2 for i in f}); m = {i: k for k, i in enumerate(used)}
    p = Part(V2[used], [tuple(m[i] for i in f) for f in F2], M2, seams=[(m[a], m[b]) for a, b in S2 if a in m and b in m], uv='seams')
    for bp in bumps: p.V = bump(p.V, *bp)
    p.R = lambda j, i: m[R[j][i]]; p.Rm = lambda j, i: m[int(idx[R[j][i]])]
    # relax the shoulder seam so the sleeve flows out of the chest
    nb = [set() for _ in p.V]
    for f in p.F:
        for x, y_ in zip(f, f[1:] + f[:1]): nb[x].add(y_); nb[y_].add(x)
    near = set(m[i] for i in loop) | set(m[int(idx[i])] for i in loop); near |= {k for i in list(near) for k in nb[i]}
    for _ in range(3):
        Q = p.V.copy()
        for i in near:
            if abs(Q[i][0]) > 1e-6: p.V[i] = Q[i] * .45 + .55 * Q[list(nb[i])].mean(0)
    p.W = sk.weights(p.V); am = np.array([(i % n) >= arm0 for i in used]); p.W[am] = sk.weights(p.V[am], 'arm'); p.hole = hole
    p.arm_end = {1: [m[i] for i in arm_end], -1: [m[int(idx[i])] for i in arm_end]}; p.leg_end = [m[i] for i in leg_end]
    return p

def shell(p, rows, cols, offset, mat, thick=.004, shape=None, drop=None):
    """garment panel lying on the torso grid (both sides): rows j0..j1, half columns i0..i1; follows the body weights.
    offset(j, i) -> distance off the surface; drop: extra rows hanging below as (dy, dz, widen)"""
    N = normals(p.V, p.F); V, F, W, S = [], [], [], []
    for side in (1, -1):
        g = {}
        for j in range(rows[0], rows[1] + 1):
            for i in range(cols[0], cols[1] + 1):
                if i == 4 and p.hole < j < p.hole + 3: continue
                k = p.R(j, i) if side == 1 else p.Rm(j, i)
                if side == -1 and i in (0, HC - 1) and (1, j, i) in glob: g[j, i] = glob[1, j, i]; continue
                n = N[k].copy(); n[1] *= .3 if j < p.hole + 2 else 1; n /= np.linalg.norm(n)
                v = p.V[k] + n * offset(j, i)
                if shape: v = shape(v, j, i, side)
                g[j, i] = len(V); V.append(v); W.append(p.W[k])
        if side == 1: glob = {(1, *k): v for k, v in g.items()}
        for j in range(rows[0], rows[1]):
            for i in range(cols[0], cols[1]):
                if i in (3, 4) and p.hole <= j < p.hole + 3: continue
                q = (g[j, i], g[j + 1, i], g[j + 1, i + 1], g[j, i + 1]); F.append(q if side == 1 else q[::-1])
    return rim(Part(V, F, mat, W=np.array(W), uv='smart'), thick)

def normals(V, F):
    N = np.zeros_like(V)
    for f in F:
        q = V[list(f)]; n = np.cross(q[1] - q[0], q[2] - q[0]) + (np.cross(q[2] - q[0], q[3] - q[0]) if len(f) > 3 else 0)
        for i in f: N[i] += n
    return N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)

def rim(p, thick):
    """give an open panel a visible edge: a strip of faces folded inward along its border"""
    if thick <= 0: return p
    cnt = {}
    for f in p.F:
        for a, b in zip(f, f[1:] + f[:1]): cnt[a, b] = 1
    edge = [(a, b) for a, b in cnt if (b, a) not in cnt]
    N = normals(p.V, p.F); m = {}; V = list(p.V); W = list(p.W) if p.W is not None else None
    for a, b in edge:
        for i in (a, b):
            if i not in m:
                m[i] = len(V); V.append(p.V[i] - N[i] * thick)
                if W is not None: W.append(p.W[i])
    mats = list(p.mat); em = {}
    for f, mm in zip(p.F, p.mat):
        for a, b in zip(f, f[1:] + f[:1]): em[a, b] = mm
    F = list(p.F)
    for a, b in edge: F.append((b, a, m[a], m[b])); mats.append(em[a, b])
    q = Part(V, F, mats, p.bone, np.array(W) if W is not None else None, uv=p.uv); return q

def sheet(rows, mat, W=None, thick=.004, closed=False, bone=None, uv='smart', flip=False):
    """grid of points rows[j][i]; closed joins last column to the first"""
    n = len(rows[0]); V = [v for r in rows for v in r]; F = []; S = []
    for j in range(len(rows) - 1):
        for i in range(n if closed else n - 1):
            a, b = j * n + i, j * n + (i + 1) % n; F.append((a, a + n, b + n, b))
        if closed: S.append((j * n, j * n + n))
    if flip: F = [f[::-1] for f in F]
    p = Part(V, F, mat, bone, W, seams=S, uv=uv)
    q = rim(p, thick); q.seams = p.seams
    return q

def recolor(p, a, b, where):
    for k, f in enumerate(p.F):
        if p.mat[k] == a and where(p.V[list(f)].mean(0)): p.mat[k] = b

def weld_hand(p, h, sk, s):
    """stitch an open-wristed hand mesh onto the last arm ring, so arm and hand are one surface"""
    n = len(p.V); cnt = {(a, b) for f in h.F for a, b in zip(f, f[1:] + f[:1])}
    nxt = {b: a for a, b in cnt if (b, a) not in cnt}          # walks the open border
    st = next(iter(nxt)); L = [st]
    while nxt[L[-1]] != st: L.append(nxt[L[-1]])
    assert len(L) == len(nxt), (len(L), len(nxt))
    d = sk.dir * (s, 1, 1); u = np.array((0, 0, 1.)); v = np.cross(d, u); R = p.arm_end[s]
    def angs(P):
        q = P - P.mean(0); return np.arctan2(q @ v, q @ u)
    p.V = np.concatenate((p.V, h.V)); H = [i + n for i in L]
    aR, aH = angs(p.V[R]), angs(p.V[H])
    if np.sum(np.angle(np.exp(1j * np.diff(aR)))) < 0: R = R[::-1]; aR = aR[::-1]
    if np.sum(np.angle(np.exp(1j * np.diff(aH)))) < 0: H = H[::-1]; aH = aH[::-1]
    k = int(np.argmin(np.abs(np.angle(np.exp(1j * (aH - aR[0])))))); H = H[k:] + H[:k]; aH = np.roll(aH, -k)
    aR = np.unwrap(aR); aH = np.unwrap(aH); aH += math.tau * round((aR[0] - aH[0]) / math.tau)
    aR = np.append(aR, aR[0] + math.tau); aH = np.append(aH, aH[0] + math.tau); i = j = 0; F = []
    while i < len(R) or j < len(H):
        if j >= len(H) or (i < len(R) and aR[i + 1] <= aH[j + 1]): F.append((R[i % len(R)], R[(i + 1) % len(R)], H[j % len(H)])); i += 1
        else: F.append((R[i % len(R)], H[(j + 1) % len(H)], H[j % len(H)])); j += 1
    c = p.V[R].mean(0); q = p.V[list(F[0])]
    if np.cross(q[1] - q[0], q[2] - q[0]) @ (q.mean(0) - (c + p.V[H].mean(0)) / 2) < 0: F = [f[::-1] for f in F]
    p.F += F + [tuple(i + n for i in f) for f in h.F]; p.mat += ['Skin'] * len(F) + h.mat
    p.seams |= {frozenset(i + n for i in e) for e in h.seams}
    p.seams |= {frozenset(e) for e in zip(R, R[1:] + R[:1])} | {frozenset((H[0], R[0]))}
    b = 'hand1' if s == 1 else 'hand-1'; p.W = np.concatenate((p.W, sk.weights(h.V, 'arm')))
    w = p.W[n:]; w[:, BONES.index(b)] = np.maximum(w[:, BONES.index(b)], 1e-3); t = (h.V * (s, 1, 1) - sk.J['arm1']) @ sk.dir
    w[t > sk.lu + sk.lf + .01] = rigid(1, b)

def split_uv(p, side, rounds=2):
    """cut the UVs of a closed blob in two: side(face centre, face normal) -> bool, edges between the halves become seams"""
    c = np.array([p.V[list(f)].mean(0) for f in p.F]); n = np.array([np.cross(p.V[f[1]] - p.V[f[0]], p.V[f[2]] - p.V[f[0]]) for f in p.F]); n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
    lab = np.array([bool(side(a, b)) for a, b in zip(c, n)]); E = {}
    for k, f in enumerate(p.F):
        for a, b in zip(f, f[1:] + f[:1]): E.setdefault(frozenset((a, b)), []).append(k)
    nb = [[] for _ in p.F]
    for ks in E.values():
        if len(ks) == 2: nb[ks[0]].append(ks[1]); nb[ks[1]].append(ks[0])
    for _ in range(rounds + 2): lab = np.array([(sum(lab[j] for j in nb[k]) > len(nb[k]) / 2) if nb[k] and sum(lab[j] == lab[k] for j in nb[k]) < 2 else lab[k] for k in range(len(lab))])
    p.seams |= {e for e, ks in E.items() if len(ks) == 2 and lab[ks[0]] != lab[ks[1]]}; p.uv = 'seams'; return p
