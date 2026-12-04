"""Procedural "Warrior on a Horse" monument (Alexander the Great) in the fountain of Macedonia Square.

Stands at the centre of the OSM fountain basin (way 176160189, ~11.5 m radius): a stone plinth in the water, a lion-guarded
base tier, a relief pedestal, a tall column, and on top a bronze rearing horse with a sword-raising rider; a stone rim and
water jets ring the basin. Plain numpy triangles (material 'solid'), like furniture.py. x east, y up, z south.
"""
import math

import numpy as np

from furniture import G

CX, CZ = 287.3, 151.6          # basin centre in world metres (centroid of the OSM fountain polygon)
YAW = 0.35                      # statue faces east-north-east, towards the Vardar / Stone Bridge
STONE, STONE2, RELIEF = (206, 198, 182), (170, 164, 152), (120, 98, 62)
BRONZE, BRONZE2, STEEL = (150, 116, 58), (122, 94, 46), (200, 204, 208)
WATER = (196, 226, 246)


def _unit(v):
    v = np.asarray(v, float)
    return v / (np.linalg.norm(v) or 1.0)


def ring_pts(c, ax, r, n, u, v):
    return [tuple(np.asarray(c) + r * (math.cos(2 * math.pi * i / n) * u + math.sin(2 * math.pi * i / n) * v)) for i in range(n)]


def tube(g, a, b, r0, r1, col, n=8):
    """Tapered tube from a to b (radius r0 at a, r1 at b), open ends."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    ax = _unit(b - a)
    u = _unit(np.cross(ax, (0, 1, 0)) if abs(ax[1]) < 0.95 else np.cross(ax, (1, 0, 0)))
    v = np.cross(ax, u)
    A, B = ring_pts(a, ax, r0, n, u, v), ring_pts(b, ax, r1, n, u, v)
    for i in range(n):
        j = (i + 1) % n
        m = math.pi * (i + 0.5) * 2 / n
        nrm = math.cos(m) * u + math.sin(m) * v
        g.quad(A[i], A[j], B[j], B[i], col, tuple(nrm))


def blob(g, c, ax, rx, ry, rz, col, st=5, sl=9):
    """Ellipsoid centred at c; ax = unit direction of the first (rx) axis, ry along world-up-ish, rz sideways."""
    c = np.asarray(c, float)
    e1 = _unit(ax)
    e3 = _unit(np.cross(e1, (0, 1, 0) if abs(e1[1]) < 0.95 else (1, 0, 0)))
    e2 = np.cross(e3, e1)
    def P(i, j):
        th, ph = math.pi * i / st, 2 * math.pi * j / sl
        return c + rx * math.cos(th) * e1 + math.sin(th) * (ry * math.cos(ph) * e2 + rz * math.sin(ph) * e3)
    for i in range(st):
        for j in range(sl):
            p = [P(i, j), P(i + 1, j), P(i + 1, j + 1), P(i, j + 1)]
            if i == 0:
                tri = [p[0], p[1], p[2]]
            elif i == st - 1:
                tri = [p[0], p[1], p[3]]
            else:
                tri = None
            if tri is not None:
                n = _unit(np.cross(tri[1] - tri[0], tri[2] - tri[0]))
                if np.dot(n, (tri[0] + tri[1] + tri[2]) / 3 - c) < 0:
                    n = -n
                    tri = [tri[0], tri[2], tri[1]]
                g.tri(*[tuple(q) for q in tri], col, tuple(n))
            else:
                n = _unit(np.cross(p[1] - p[0], p[3] - p[0]))
                if np.dot(n, p[0] - c) < 0:
                    n = -n
                g.quad(*[tuple(q) for q in p], col, tuple(n))


def disc(g, cx, y, cz, r0, r1, h, col, n=24):
    """Stepped cylinder / frustum from y to y+h."""
    c0, c1 = (cx, y, cz), (cx, y + h, cz)
    tube(g, c0, c1, r0, r1, col, n)
    top = [(cx + r1 * math.cos(2 * math.pi * i / n), y + h, cz + r1 * math.sin(2 * math.pi * i / n)) for i in range(n)]
    for i in range(1, n - 1):
        g.tri(top[0], top[i + 1], top[i], col, (0, 1, 0))


def build_statue():
    g = G()
    x0, z0 = CX, CZ
    fx, fz = math.cos(YAW), math.sin(YAW)
    sx, sz = -fz, fx

    def W(f, h, s=0.0, base=0.0):
        return (x0 + fx * f + sx * s, base + h, z0 + fz * f + sz * s)

    def L(f, s):                                 # horizontal direction for a local (fwd, side) offset
        return fx * f + sx * s, fz * f + sz * s

    # ---- plinth in the water, base tier with 4 inner lions + 4 outer basin lions, relief pedestal, column ----
    disc(g, x0, 0.0, z0, 5.8, 5.5, 0.9, STONE2, 20)
    disc(g, x0, 0.9, z0, 4.7, 4.5, 0.5, STONE, 20)
    yb = 1.4
    g.box(x0, yb, z0, 6.4, 1.2, 6.4, STONE, YAW)
    g.box(x0, yb + 1.2, z0, 5.6, 0.25, 5.6, STONE2, YAW)
    for fa, sa in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
        lion(g, x0 + fx * fa * 3.4 + sx * sa * 3.4, z0 + fz * fa * 3.4 + sz * sa * 3.4, YAW + math.atan2(sa, fa), yb)
        # Four outer bronze lions perched on the fountain rim facing outward (authentic 8-lion layout)
        ang_l = YAW + math.atan2(sa, fa) + math.pi / 4
        lx, lz = x0 + math.cos(ang_l) * 11.7, z0 + math.sin(ang_l) * 11.7
        g.box(lx, 0.0, lz, 2.2, 0.9, 1.4, STONE, ang_l)
        lion(g, lx, lz, ang_l, -0.3)
    yp = yb + 1.45
    g.box(x0, yp, z0, 4.5, 3.0, 4.5, STONE, YAW)                           # relief pedestal
    for k in range(4):                                                      # bronze relief panels + corner phalanx guards
        a = YAW + k * math.pi / 2
        px, pz = math.cos(a), math.sin(a)
        for t in (-0.95, 0.95):
            g.box(x0 + px * 2.28 - pz * t, yp + 0.4, z0 + pz * 2.28 + px * t, 0.12, 2.2, 1.4, RELIEF, a)
        # Bronze phalanx sentinel figures guarding the pedestal faces
        gx_, gz_ = x0 + px * 2.75, z0 + pz * 2.75
        tube(g, (gx_, yp, gz_), (gx_, yp + 1.45, gz_), 0.26, 0.22, BRONZE, 6)
        blob(g, (gx_, yp + 1.72, gz_), (px, 0, pz), 0.18, 0.2, 0.18, BRONZE, 4, 6)
        tube(g, (gx_ - pz * 0.28, yp + 0.2, gz_ + px * 0.28), (gx_ - pz * 0.28, yp + 2.8, gz_ + px * 0.28), 0.04, 0.03, STEEL, 4)
    g.box(x0, yp + 3.0, z0, 5.1, 0.32, 5.1, STONE2, YAW)
    yc = yp + 3.32
    disc(g, x0, yc, z0, 1.95, 1.55, 0.6, STONE, 18)
    disc(g, x0, yc + 0.6, z0, 1.32, 1.16, 7.2, STONE, 18)                   # the column
    for h in (1.6, 3.6, 5.6, 6.8):                                          # bronze relief rings around the marble shaft
        disc(g, x0, yc + 0.6 + h, z0, 1.40, 1.40, 0.24, RELIEF, 18)
    disc(g, x0, yc + 7.8, z0, 1.16, 1.95, 0.7, STONE2, 18)                  # capital
    g.box(x0, yc + 8.5, z0, 3.5, 0.35, 3.5, STONE, YAW)                     # abacus
    top = yc + 8.85

    # ---- horse (local f = forward, h = up above the abacus, s = side) ----
    def T(f, h, s=0.0):
        return W(f, h, s, top)

    ax = (fx * 0.62, 0.78, fz * 0.62)
    blob(g, T(-0.2, 3.5), ax, 2.4, 0.95, 0.85, BRONZE)                     # barrel, rearing ~50 deg
    blob(g, T(0.9, 4.5), ax, 1.0, 1.0, 0.95, BRONZE)                        # chest
    blob(g, T(-1.4, 2.7), ax, 1.0, 1.0, 0.95, BRONZE)                       # rump
    tube(g, T(1.0, 4.7), T(2.3, 6.6), 0.62, 0.38, BRONZE, 8)                # neck
    tube(g, T(2.3, 6.6), T(3.5, 6.05), 0.40, 0.26, BRONZE, 8)               # head
    tube(g, T(3.5, 6.05), T(3.75, 5.9), 0.26, 0.2, BRONZE2, 8)              # muzzle
    for s in (-0.28, 0.28):
        tube(g, T(2.45, 6.95, s), T(2.3, 7.35, s), 0.1, 0.02, BRONZE2, 5)   # ears
        tube(g, T(1.0, 4.4, s * 1.6), T(2.2, 5.5, s * 1.6), 0.3, 0.2, BRONZE, 7)       # raised forelegs: upper
        tube(g, T(2.2, 5.5, s * 1.6), T(3.1, 5.0, s * 1.6), 0.2, 0.13, BRONZE, 7)      # lower (bent)
        tube(g, T(3.1, 5.0, s * 1.6), T(3.35, 4.7, s * 1.6), 0.13, 0.17, BRONZE2, 6)   # hoof
        tube(g, T(-1.6, 2.7, s * 1.6), T(-2.4, 1.6, s * 1.6), 0.42, 0.24, BRONZE, 7)   # hind: thigh
        tube(g, T(-2.4, 1.6, s * 1.6), T(-1.7, 0.18, s * 1.6), 0.22, 0.14, BRONZE, 7)  # cannon
        hx_, hy_, hz_ = T(-1.7, 0.0, s * 1.6)
        g.box(hx_, hy_, hz_, 0.45, 0.2, 0.45, BRONZE2, YAW)
    tube(g, T(-2.0, 3.2), T(-3.2, 2.4), 0.2, 0.12, BRONZE2, 6)             # tail
    tube(g, T(-3.2, 2.4), T(-3.4, 1.0), 0.12, 0.05, BRONZE2, 6)
    tube(g, T(1.2, 5.4), T(2.1, 6.9), 0.12, 0.1, BRONZE2, 5)
    # ---- rider ----
    tube(g, T(-0.3, 4.55), T(0.15, 6.15), 0.5, 0.42, BRONZE, 8)             # torso
    blob(g, T(0.2, 6.85), (0, 1, 0), 0.3, 0.3, 0.3, BRONZE)                  # head
    tube(g, T(0.2, 6.9), T(0.2, 7.35), 0.3, 0.16, STEEL, 8)                  # helmet
    tube(g, T(0.2, 7.3), T(-0.25, 7.55), 0.06, 0.18, BRONZE2, 5)             # crest
    for s in (-0.55, 0.55):                                                  # thighs and shins either side of the horse
        tube(g, T(-0.2, 4.55, s * 0.5), T(0.35, 4.3, s * 1.2), 0.25, 0.2, BRONZE, 6)
        tube(g, T(0.35, 4.3, s * 1.2), T(0.1, 3.0, s * 1.3), 0.2, 0.12, BRONZE, 6)
    tube(g, T(0.0, 6.0, 0.35), T(0.85, 7.4, 0.65), 0.17, 0.12, BRONZE, 6)  # sword arm raised
    tube(g, T(0.85, 7.4, 0.65), T(1.2, 9.6, 0.8), 0.045, 0.01, STEEL, 5)    # sword blade
    tube(g, T(0.0, 6.0, -0.35), T(0.7, 5.3, -0.7), 0.17, 0.12, BRONZE, 6)  # shield arm
    blob(g, T(0.8, 5.3, -0.85), (0, 1, 0), 0.08, 0.5, 0.5, BRONZE2, 4, 8)   # shield
    cape = [T(-0.4, 6.1, 0.0), T(-0.4, 6.1, 0.5), T(-1.7, 3.9, 0.7), T(-1.7, 3.9, -0.4)]
    g.quad(*cape, BRONZE2, (-fz, 0, fx))
    g.quad(*cape[::-1], BRONZE2, (fz, 0, -fx))
    return g


def lion(g, x, z, yaw, y):
    """Seated bronze lion on a corner of the base tier, facing along yaw."""
    fx, fz = math.cos(yaw), math.sin(yaw)

    def T(f, h, s=0.0):
        return (x + fx * f - fz * s, y + 1.2 + h, z + fz * f + fx * s)

    blob(g, T(-0.2, 0.55), (fx, 0, fz), 0.75, 0.42, 0.4, BRONZE)
    blob(g, T(0.35, 1.15), (fx, 0.6, fz), 0.35, 0.45, 0.35, BRONZE)           # chest, raised
    blob(g, T(0.7, 1.55), (fx, 0, fz), 0.3, 0.3, 0.28, BRONZE2)               # mane
    blob(g, T(0.9, 1.5), (fx, 0, fz), 0.2, 0.2, 0.2, BRONZE)                  # head
    for s in (-0.22, 0.22):
        tube(g, T(0.45, 0.8, s), T(0.55, 0.0, s), 0.1, 0.09, BRONZE, 6)       # forelegs
        tube(g, T(-0.6, 0.3, s * 1.3), T(-0.2, 0.0, s * 1.3), 0.17, 0.1, BRONZE, 6)
    tube(g, T(-0.9, 0.4), T(-1.2, 0.05), 0.06, 0.03, BRONZE2, 5)


def build_basin():
    """Stone rim ring and water jets. Returns a list of (centre x, centre z, G)."""
    out = []
    n, R0, R1, hh = 48, 11.1, 12.5, 0.55
    for k in range(8):                                                    # rim in 8 arcs so each lands in its own chunk
        g = G()
        for i in range(k * n // 8, (k + 1) * n // 8):
            a0, a1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
            am = (a0 + a1) / 2
            p = lambda r, a, y: (CX + r * math.cos(a), y, CZ + r * math.sin(a))
            g.quad(p(R1, a0, 0), p(R1, a1, 0), p(R1, a1, hh), p(R1, a0, hh), STONE, (math.cos(am), 0, math.sin(am)))
            g.quad(p(R0, a1, 0), p(R0, a0, 0), p(R0, a0, hh), p(R0, a1, hh), STONE2, (-math.cos(am), 0, -math.sin(am)))
            g.quad(p(R0, a0, hh), p(R0, a1, hh), p(R1, a1, hh), p(R1, a0, hh), STONE, (0, 1, 0))
        out.append(g)
    g = G()                                                                 # water jets: arcs from the rim towards the centre
    for i in range(16):
        a = 2 * math.pi * i / 16 + 0.1
        ca, sa = math.cos(a), math.sin(a)
        pts = []
        for t in range(7):
            u = t / 6
            r = 10.2 - 4.2 * u
            pts.append((CX + ca * r, 0.4 + 4.0 * 4 * u * (1 - u) * (0.65 if i % 2 else 1.0), CZ + sa * r))
        for q in range(6):
            tube(g, pts[q], pts[q + 1], 0.07, 0.07, WATER, 4)
    for i in range(8):                                                      # short jets around the plinth
        a = 2 * math.pi * i / 8
        r = 6.2
        tube(g, (CX + math.cos(a) * r, 0.3, CZ + math.sin(a) * r), (CX + math.cos(a) * (r + 0.6), 2.6, CZ + math.sin(a) * (r + 0.6)), 0.09, 0.03, WATER, 4)
    out.append(g)
    return out


def build(add, chunk_of, terrain_h=None):
    """Places the monument; returns collision posts [(x, z, r, y_bottom, y_top)] for the plinth."""
    for g in [build_statue()] + build_basin():
        pos, uv, col = g.out()
        if len(pos):
            add(chunk_of(float(pos[:, 0].mean()), float(pos[:, 2].mean())), 3, pos, uv, col)
    t = float(terrain_h(CX, CZ)) if terrain_h else 0.0
    return [(CX, CZ, 3.3, t - 1.0, t + 30.0)]


# ------------------------------------------------------------------------------------------------ the Stone Bridge
BRIDGE_PTS = []                  # set by build_bridge(): centreline of the Stone Bridge; roads3d skips its generic piers there
SAND, SAND2 = (200, 182, 146), (168, 152, 122)


def on_bridge(x, z, r=0.0):
    for (ax, ay), (bx, by) in zip(BRIDGE_PTS, BRIDGE_PTS[1:]):
        dx, dy = bx - ax, by - ay
        l2 = dx * dx + dy * dy or 1e-9
        t = max(0.0, min(1.0, ((x - ax) * dx + (z - ay) * dy) / l2))
        if math.hypot(x - ax - dx * t, z - ay - dy * t) < 5.0 + r:
            return True
    return False


N_ARCH, N_RIVER = 10, 4         # Kamen Most today: ten arches, four of them over the Vardar
PIER = 4.2                       # pier thickness along the bridge (m)


def _hump(deck):
    """The deck as one long arch: a sine hump over the chord between the two ends, high enough for every height the
    generic profile needed (walkways under it), at most ~7 % at the ends."""
    L, cum = deck.len, np.array(deck.cum)
    h0, h1 = deck.h[0], deck.h[-1]
    chord = h0 + (h1 - h0) * cum / max(L, 1e-6)
    sn = np.sin(np.pi * cum / max(L, 1e-6))
    need = (np.array(deck.h) - chord) / np.maximum(sn, 0.35)
    A = float(np.clip(max(3.5, need[(cum > 0.1 * L) & (cum < 0.9 * L)].max(initial=0.0)), 3.5, 0.07 * L / math.pi))
    deck.h = [float(v) for v in chord + A * sn]
    return A


def _bays(L, ground):
    """Pier stations (arc length) for N_ARCH arches: N_RIVER equal wide ones over the lowest stretch (the river), the
    rest shared out over both banks in proportion to their lengths."""
    cum, g = ground
    low = g <= g.min() + 1.0
    s_lo, s_hi = float(cum[low].min()), float(cum[low].max())
    ab = 5.0                                                     # solid abutments at both ends
    s_lo, s_hi = max(s_lo, ab + 12.0), min(s_hi, L - ab - 12.0)
    if s_hi - s_lo < N_RIVER * 9.0:                              # a narrow low stretch: widen it around its middle
        m = (s_lo + s_hi) / 2
        s_lo, s_hi = m - N_RIVER * 6.5, m + N_RIVER * 6.5
    left, right = s_lo - ab, (L - ab) - s_hi
    nl = max(1, round((N_ARCH - N_RIVER) * left / max(left + right, 1e-6)))
    nr = max(1, N_ARCH - N_RIVER - nl)
    st = [ab + left * k / nl for k in range(nl)]
    st += [s_lo + (s_hi - s_lo) * k / N_RIVER for k in range(N_RIVER)]
    st += [s_hi + right * k / nr for k in range(nr + 1)]
    return st                                                    # N_ARCH + 1 pier / abutment stations


def build_bridge(deck, terrain_h, add_abs, chunk_of):
    """Kamen Most: the deck is reshaped into one long gentle arch; under it ten stone arches on piers with cutwaters,
    four wide ones over the river; solid sandstone body between both faces (arch soffits, spandrels), parapets and lamp
    pillars.  `deck` is terrain.Deck (its heights are changed here, before the 3D roads and the physics use them)."""
    BRIDGE_PTS[:] = list(deck.pts)
    L = deck.len
    _hump(deck)

    def at(s):
        s = max(0.0, min(L, s))
        k = 0
        while k < len(deck.cum) - 2 and deck.cum[k + 1] < s:
            k += 1
        t = (s - deck.cum[k]) / ((deck.cum[k + 1] - deck.cum[k]) or 1.0)
        (ax, ay), (bx, by) = deck.pts[k], deck.pts[k + 1]
        return (ax + (bx - ax) * t, ay + (by - ay) * t, deck.h[k] + (deck.h[k + 1] - deck.h[k]) * t,
                math.atan2(by - ay, bx - ax))

    cs = np.linspace(0.0, L, max(8, int(L / 2)))
    gr = np.array([float(terrain_h(*at(v)[:2])) for v in cs])
    st = _bays(L, (cs, gr))
    off = deck.hw + 0.35                                         # outer face of the masonry
    arches = []                                                  # (s0, s1, springing, rise)
    for a_, b_ in zip(st, st[1:]):
        s0, s1 = a_ + PIER / 2, b_ - PIER / 2
        span = s1 - s0
        gmin = min(float(terrain_h(*at(v)[:2])) for v in np.linspace(s0, s1, 6))
        top = min(at(v)[2] for v in np.linspace(s0, s1, 6)) - 1.4     # crown stays under the deck slab
        spring = gmin + 0.6
        rise = max(1.2, min(span / 2, top - spring))
        arches.append((s0, s1, spring, rise))

    def intrados(s):
        for s0, s1, sp, ri in arches:
            if s0 <= s <= s1:
                q = (2 * (s - s0) / (s1 - s0)) - 1
                return sp + ri * math.sqrt(max(0.0, 1 - q * q)), True
        return None, False

    step = 0.7
    ss = sorted(set([float(v) for v in np.arange(0.0, L, step)] + [L] + [a for s0, s1, _, _ in arches for a in (s0, s1)]))
    g = G()

    def side_pt(x, z, yaw, side, d):
        return x - math.sin(yaw) * side * d, z + math.cos(yaw) * side * d

    def q2(a, b, c, d, col, n):                                  # single-sided quad oriented outward along n (half the tris)
        nn = np.cross(np.subtract(b, a), np.subtract(c, a))
        if np.dot(nn, n) < 0:
            g.quad(a, b, c, d, col, n)
        else:
            g.quad(a, d, c, b, col, n)

    for s_a, s_b in zip(ss, ss[1:]):
        xa, za, da, ya = at(s_a)
        xb, zb, db, _ = at(s_b)
        ia, arch_a = intrados(s_a)
        ib, arch_b = intrados(s_b)
        sm = (s_a + s_b) / 2
        in_arch = intrados(sm)[1]
        for side in (-1, 1):
            pa = side_pt(xa, za, ya, side, off)
            pb = side_pt(xb, zb, ya, side, off)
            ga = float(terrain_h(*pa)) - 0.6
            gb = float(terrain_h(*pb)) - 0.6
            ba = ia if in_arch and ia is not None else ga
            bb = ib if in_arch and ib is not None else gb
            nrm = (-math.sin(ya) * side, 0.0, math.cos(ya) * side)
            band = 0.9 if in_arch else 0.0                       # voussoir ring: a darker band round each arch
            if band:
                q2((pa[0], ba, pa[1]), (pb[0], bb, pb[1]), (pb[0], bb + band, pb[1]), (pa[0], ba + band, pa[1]), SAND2, nrm)
            q2((pa[0], ba + band, pa[1]), (pb[0], bb + band, pb[1]), (pb[0], db + 1.0, pb[1]), (pa[0], da + 1.0, pa[1]), SAND, nrm)
            ia_ = side_pt(xa, za, ya, side, off - 0.45)          # parapet: cap and inner face
            ib_ = side_pt(xb, zb, ya, side, off - 0.45)
            q2((pa[0], da + 1.0, pa[1]), (pb[0], db + 1.0, pb[1]), (ib_[0], db + 1.0, ib_[1]), (ia_[0], da + 1.0, ia_[1]), SAND2, (0, 1, 0))
            q2((ia_[0], da, ia_[1]), (ib_[0], db, ib_[1]), (ib_[0], db + 1.0, ib_[1]), (ia_[0], da + 1.0, ia_[1]), SAND, (-nrm[0], 0, -nrm[2]))
        if in_arch and ia is not None and ib is not None:        # the barrel vault under each arch
            l_a, r_a = side_pt(xa, za, ya, -1, off), side_pt(xa, za, ya, 1, off)
            l_b, r_b = side_pt(xb, zb, ya, -1, off), side_pt(xb, zb, ya, 1, off)
            q2((l_a[0], ia, l_a[1]), (r_a[0], ia, r_a[1]), (r_b[0], ib, r_b[1]), (l_b[0], ib, l_b[1]), SAND2, (0, -1, 0))
    # piers: cutwaters (pointed upstream / downstream) from the river bed to just above the springing
    for k, sp_ in enumerate(st[1:-1], 1):
        x, z, dh, yaw = at(sp_)
        gl = float(terrain_h(x, z)) - 0.6
        top = min(arches[k - 1][2], arches[k][2]) + 1.6
        for side in (-1, 1):
            base_l = (x + math.cos(yaw) * PIER / 2, z + math.sin(yaw) * PIER / 2)
            base_r = (x - math.cos(yaw) * PIER / 2, z - math.sin(yaw) * PIER / 2)
            fl_ = side_pt(*base_l, yaw, side, off)
            fr_ = side_pt(*base_r, yaw, side, off)
            tip = side_pt(x, z, yaw, side, off + 2.6)
            for (a, b) in ((fl_, tip), (tip, fr_)):
                nx, nz = b[1] - a[1], -(b[0] - a[0])
                ln = math.hypot(nx, nz) or 1.0
                q2((a[0], gl, a[1]), (b[0], gl, b[1]), (b[0], top, b[1]), (a[0], top, a[1]), SAND, (nx / ln, 0, nz / ln))
            apex = ((fl_[0] + fr_[0]) / 2 * 0.7 + tip[0] * 0.3, top + 1.4, (fl_[1] + fr_[1]) / 2 * 0.7 + tip[1] * 0.3)
            for (a, b) in ((fl_, tip), (tip, fr_), (fr_, fl_)):
                p0, p1 = (a[0], top, a[1]), (b[0], top, b[1])
                if np.dot(np.cross(np.subtract(p1, p0), np.subtract(apex, p0)), (0, 1, 0)) < 0:
                    g.tri(p0, p1, apex, SAND2, (0, 1, 0))
                else:
                    g.tri(p0, apex, p1, SAND2, (0, 1, 0))
    # Central Ottoman mihrab / lookout bastion projecting from the middle pier
    mid_sp = st[len(st) // 2]
    mx, mz, mdh, myaw = at(mid_sp)
    bx_, bz_ = side_pt(mx, mz, myaw, 1, off + 1.1)
    g.box(bx_, mdh - 1.2, bz_, 4.2, 2.2, 2.2, SAND, myaw)
    g.box(bx_, mdh + 1.0, bz_, 4.4, 0.25, 2.4, SAND2, myaw)
    # Mihrab stone niche frame rising above the bastion parapet
    mx2, mz2 = side_pt(mx, mz, myaw, 1, off + 2.0)
    g.box(mx2, mdh + 1.25, mz2, 2.4, 2.6, 0.45, SAND, myaw)
    g.box(mx2, mdh + 3.85, mz2, 2.7, 0.25, 0.6, SAND2, myaw)
    pos, uv, col = g.out()
    if len(pos):                                                 # one chunk per ~40 m piece (the mesh streams with its chunk)
        tri = pos.reshape(-1, 3, 3)
        ctr = tri.mean(1)
        keys = [chunk_of(float(c[0]), float(c[2])) for c in ctr]
        colt = col.reshape(-1, 3, 4)
        for key in set(keys):
            m = np.array([k_ == key for k_ in keys])
            add_abs(key, 3, tri[m].reshape(-1, 3), np.zeros((int(m.sum()) * 3, 2), np.float32), colt[m].reshape(-1, 4))
    # lamp pillars on the parapet over each pier + gate pillars at both ends
    for k, sp_ in enumerate(st):
        x, z, dh, yaw = at(sp_)
        end = k in (0, len(st) - 1)
        for side in (-1, 1):
            px, pz = side_pt(x, z, yaw, side, off - 0.22)
            gp = G()
            h = 2.6 if end else 1.7
            w = 0.9 if end else 0.6
            gp.box(px, dh + (0.0 if end else 1.0), pz, w, h, w, SAND, yaw)
            gp.box(px, dh + (0.0 if end else 1.0) + h, pz, w + 0.2, 0.15, w + 0.2, SAND2, yaw)
            gp.box(px, dh + (0.0 if end else 1.0) + h + 0.15, pz, w * 0.6, 0.5, w * 0.6, (240, 226, 170), yaw)      # lantern
            pos, uv, col = gp.out()
            add_abs(chunk_of(px, pz), 3, pos, uv, col)
