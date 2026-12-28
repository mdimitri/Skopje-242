"""The Vardar bridges, quay edges and square furniture of Centar, built on the game's own ground.

They stand on the baked world and on the paving of centar_ground.py, which has to be built first, and a bridge that replaces a built-in one says so in its manifest (src/ultrabld.py): `hide` removes the old
structure, `deck` is the surface people walk on and `solids` are the parapets, piers, lamps and statues they bump into.

    python tools/centar_river.py [name ...] [--world data/cache/world]
"""
import math
from pathlib import Path
import random
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from square_kit import MeshBuilder, write_ultra_asset  # noqa: E402

MARBLE, MARBLE_D = (232, 228, 218), (206, 201, 190)
GRANITE, GRANITE_D = (150, 148, 144), (118, 116, 113)
ASHLAR = ((206, 190, 160), (196, 179, 148), (186, 168, 138), (212, 198, 170), (176, 160, 134), (199, 186, 162))
COPING, VOUSSOIR = (222, 212, 192), ((214, 200, 172), (194, 178, 150))
PATINA, BROWN = (72, 104, 90), (92, 62, 42)
IRON, GOLD, LANTERN, STEEL = (30, 34, 34), (190, 150, 62), (255, 234, 184), (150, 153, 156)
WOOD = (126, 84, 50)
STEP = 0.55                                                 # spacing of the parapet colliders (radius 0.3)
W = None                                                    # the built world, set by main()


# ---------------------------------------------------------------------------------------------- pieces
class Part(MeshBuilder):
    """MeshBuilder in world coordinates, relative to (cx, cz), that also collects colliders and lamps."""

    def __init__(self, cx, cz):
        super().__init__()
        self.cx, self.cz = cx, cz
        self.solids, self.lamps, self.light = [], [], 0

    def face(self, pts, col, out, **kw):
        """Triangle or quad in world coordinates, turned to face `out`."""
        p = [(x - self.cx, y, z - self.cz) for x, y, z in pts]
        if np.dot(np.cross(np.subtract(p[1], p[0]), np.subtract(p[2], p[0])), out) < 0:
            p = p[::-1]
        (self.quad if len(p) == 4 else self.tri)(*p, col, **kw)

    def block(self, x, y, z, sx, sy, sz, col, yaw=0.0, **kw):
        self.box(x - self.cx, y, z - self.cz, sx, sy, sz, col, yaw=yaw, **kw)

    def turned(self, x, z, prof, col, **kw):
        self.lathe(x - self.cx, z - self.cz, prof, col, **kw)

    def flag(self, x, y, z, h):
        super().flag(x - self.cx, y, z - self.cz, h)

    def pipe(self, a, b, r0, r1, col, **kw):
        self.tube((a[0] - self.cx, a[1], a[2] - self.cz), (b[0] - self.cx, b[1], b[2] - self.cz), r0, r1, col, **kw)

    def ball(self, c, ax, rx, ry, rz, col, **kw):
        self.ellipsoid((c[0] - self.cx, c[1], c[2] - self.cz), ax, rx, ry, rz, col, **kw)

    def solid(self, x, z, r, lo, hi):
        self.solids.append([round(float(v), 2) for v in (x, z, r, lo, hi)])

    def sweep(self, stations, section, col, caps=True, **kw):
        """Carry a convex section [(side, up), ...] along stations [(x, y, z, side x, side z), ...]."""
        cs, cu = np.mean(section, 0)
        rings = [[(x + nx * s, y + u, z + nz * s) for s, u in section] for x, y, z, nx, nz in stations]
        for k in range(len(rings) - 1):
            nx, nz = stations[k][3:]
            for i, (s, u) in enumerate(section):
                j = (i + 1) % len(section)
                t, v = section[j]
                ds, du = (s + t) / 2 - cs, (u + v) / 2 - cu
                e = np.array([v - u, s - t], float)
                e *= 1 if e @ (ds, du) >= 0 else -1
                self.face([rings[k][i], rings[k][j], rings[k + 1][j], rings[k + 1][i]], col,
                          (nx * e[0], e[1], nz * e[0]), **kw)
        for ring, other in ((rings[0], rings[1]), (rings[-1], rings[-2])) if caps else ():
            out = np.subtract(np.mean(ring, 0), np.mean(other, 0))
            for i in range(1, len(ring) - 1):
                self.face([ring[0], ring[i], ring[i + 1]], col, out)

    def write(self, name, ring, address, **extra):
        extra["solids"] = self.solids
        return write_ultra_asset(self, name, self.cx, self.cz, ring, address=address, status="centar_river",
                                 elevation_mode="absolute", lamps=self.lamps, extra=extra)


def lamp(m, x, y, z, yaw, h=4.6, arms=4):
    """Black and gilt candelabra of the bridges and the square: a raised lantern over a ring of arms."""
    m.light += 1
    m.turned(x, z, [(.27, y), (.27, y+.16), (.2, y+.24), (.19, y+.62), (.12, y+.78), (.085, y+1.0), (.07, y+h-1.0),
                    (.1, y+h-.92), (.06, y+h-.8), (.05, y+h-.2)], IRON, n=8, mat=1, cap_bot=False, cap_top=False)
    for u, r in ((.66, .21), (1.0, .12), (h * .55, .1), (h - .95, .13)):
        m.turned(x, z, [(r*.8, y+u), (r, y+u+.05), (r*.8, y+u+.1)], GOLD, n=8, mat=1, cap_bot=False, cap_top=False)

    def lantern(px, py, pz, k):
        m.turned(px, pz, [(.05*k, py), (.12*k, py+.06*k), (.19*k, py+.42*k)], LANTERN, n=6, mat=2, light=m.light, smooth=False, cap_top=False)
        m.turned(px, pz, [(.24*k, py+.42*k), (.13*k, py+.56*k), (.02, py+.74*k)], IRON, n=6, mat=1, smooth=False)
    lantern(x, y+h-.2, z, 1.15)
    for i in range(arms):
        a = yaw + math.tau * i / arms
        c, s = math.cos(a), math.sin(a)
        m.pipe((x, y+h-1.0, z), (x+c*.38, y+h-1.12, z+s*.38), .03, .03, GOLD, n=5, mat=1, cap0=False, cap1=False)
        m.pipe((x+c*.38, y+h-1.12, z+s*.38), (x+c*.6, y+h-.86, z+s*.6), .03, .03, GOLD, n=5, mat=1, cap0=False, cap1=False)
        lantern(x+c*.6, y+h-.86, z+s*.6, 1.)
    m.lamps.append([round(x, 2), round(z, 2), round(y, 2)])


def statue(m, x, y, z, yaw, col, rng, h=2.25, suit=False):
    """Standing bronze figure in a coat or robe; every one has its own arms, stance, hair, hat or cloak."""
    k = h / 1.8
    c, s = math.cos(yaw), math.sin(yaw)

    def T(f, u, v):
        return x + (c*f - s*v)*k, y + u*k, z + (s*f + c*v)*k
    robe, cloak = rng.random() < .45 and not suit, rng.random() < .4 and not suit
    m.block(x, y, z, .62*k, .06*k, .62*k, col, yaw=yaw, mat=1)
    lead = rng.choice((-1, 1)) * .09
    if robe:
        m.turned(x, z, [(.27*k, y+.06*k), (.24*k, y+.3*k), (.2*k, y+.75*k), (.17*k, y+1.0*k)], col, n=9, mat=1, cap_bot=False, cap_top=False)
    else:
        for v in (-.1, .1):
            f = lead if v > 0 else -lead
            m.pipe(T(f, .08, v), T(f*.4, .52, v), .06*k, .078*k, col, n=7, mat=1)
            m.pipe(T(f*.4, .52, v), T(0, .95, v*.8), .078*k, .1*k, col, n=7, mat=1)
            m.ball(T(f+.06, .1, v), (c, 0, s), .13*k, .05*k, .055*k, col, st=4, sl=7, mat=1)
        m.turned(x, z, [(.215*k, y+(.55+.2*rng.random())*k), (.175*k, y+1.0*k)], col, n=9, mat=1, scale_x=.8, yaw=yaw, cap_top=False)
    m.turned(x, z, [(.15*k, y+.93*k), (.165*k, y+1.08*k), (.2*k, y+1.28*k), (.205*k, y+1.38*k), (.13*k, y+1.45*k), (.05*k, y+1.48*k)],
             col, n=10, mat=1, scale_x=.62, yaw=yaw, cap_bot=False, cap_top=False)
    m.pipe(T(0, 1.42, 0), T(.02, 1.56, 0), .055*k, .05*k, col, n=6, mat=1)
    m.ball(T(.025, 1.67, 0), (0, 1, 0), .13*k, .1*k, .085*k, col, st=6, sl=9, mat=1)
    top = rng.random()
    if top < .3:                                            # hat
        m.turned(x, z, [(.17*k, y+1.725*k), (.17*k, y+1.745*k), (.095*k, y+1.75*k), (.085*k, y+1.86*k)], col, n=9, mat=1)
    elif top < .75:                                         # hair, beard
        m.ball(T(-.02, 1.71, 0), (0, 1, 0), .11*k, .11*k, .1*k, col, st=5, sl=8, mat=1)
        m.ball(T(.09, 1.57, 0), (0, 1, 0), .09*k, .045*k, .055*k, col, st=4, sl=7, mat=1)
    for v in (-1, 1):
        elbow = T(rng.uniform(-.06, .08), 1.12, v*.29)
        hand = rng.choice((T(.05, .86, v*.28), T(.27, 1.13, v*.12), T(.36, 1.2, v*.26), T(.2, 1.02, v*.02)))
        m.pipe(T(0, 1.4, v*.21), elbow, .062*k, .05*k, col, n=6, mat=1)
        m.pipe(elbow, hand, .05*k, .035*k, col, n=6, mat=1)
        m.ball(hand, (0, 1, 0), .05*k, .04*k, .04*k, col, st=4, sl=6, mat=1)
    if rng.random() < .3:                                   # book
        m.block(*T(.3, 1.08, .05), .05*k, .22*k, .17*k, col, yaw=yaw, mat=1)
    if cloak:
        m.sweep([(*T(-.1, .3, 0), -s, c), (*T(-.12, .9, 0), -s, c), (*T(-.08, 1.42, 0), -s, c)],
                [(-.24*k, -.0), (.24*k, 0), (.2*k, .06), (-.2*k, .06)], col, mat=1)


def baluster(m, x, y, z):
    m.turned(x, z, [(.05, y), (.092, y+.17), (.045, y+.4), (.07, y+.52)], MARBLE, n=6, cap_bot=False, cap_top=False)


def resample(pts, step):
    p = np.asarray(pts, float)
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]
    q = np.linspace(0, s[-1], max(2, round(s[-1] / step) + 1))
    return np.column_stack((np.interp(q, s, p[:, 0]), np.interp(q, s, p[:, 1])))


def stations(pts, height):
    """Points -> sweep stations with the left-hand side vector."""
    t = np.gradient(np.asarray(pts, float), axis=0)
    t /= np.hypot(*t.T)[:, None]
    return [(x, height(x, z), z, -tz, tx) for (x, z), (tx, tz) in zip(pts, t)]


def balustrade(m, pts, height, plinth=6.4):
    """White marble balustrade with block plinths. -> [(x, y top, z, yaw)] of the plinths."""
    st = stations(resample(pts, 1.0), height)
    m.sweep(st, [(-.17, 0), (.17, 0), (.17, .2), (-.17, .2)], MARBLE_D)
    m.sweep(st, [(-.14, .72), (.14, .72), (.2, .78), (.2, .88), (-.2, .88), (-.2, .78)], MARBLE)
    fine = resample(pts, .3)
    n = max(1, round((len(fine) - 1) * .3 / plinth))
    marks = {round(i * (len(fine) - 1) / n) for i in range(n + 1)}
    tops = []
    for i, (x, z) in enumerate(fine):
        a, b = fine[max(0, i-1)], fine[min(len(fine)-1, i+1)]
        y, yaw = height(x, z), math.atan2(b[1]-a[1], b[0]-a[0])
        if i in marks:
            m.block(x, y, z, .72, .16, .6, MARBLE_D, yaw=yaw)
            m.block(x, y+.16, z, .58, .78, .48, MARBLE, yaw=yaw)
            m.block(x, y+.94, z, .72, .1, .6, MARBLE_D, yaw=yaw)
            tops.append((x, y+1.04, z, yaw))
        elif not any(abs(i-j) < 2 for j in marks):
            baluster(m, x, y+.2, z)
    for x, z in resample(pts, STEP):
        y = height(x, z)
        m.solid(x, z, .3, y-.3, y+1.1)
    return tops


# ---------------------------------------------------------------------------------------------- white bridges
class Axis:
    def __init__(self, a, b):
        self.a, d = np.array(a, float), np.subtract(b, a)
        self.L = float(np.hypot(*d))
        self.t = d / self.L
        self.yaw = math.atan2(d[1], d[0])

    def at(self, u, v=0.0):
        """u along, v to the left (-z, +x turned)."""
        return self.a[0] + self.t[0]*u - self.t[1]*v, self.a[1] + self.t[1]*u + self.t[0]*v

    def ring(self, half, over=0.0, n=24):
        us = np.linspace(-over, self.L + over, n)
        w = half if callable(half) else (lambda u: half)
        return [[round(c, 2) for c in self.at(u, w(u))] for u in us] + [[round(c, 2) for c in self.at(u, -w(u))] for u in us[::-1]]


def white_bridge(name, address, a, b, half, camber, piers, bronze, seed, centre_lamps):
    """Concrete arch footbridge in white marble dress: one river arch between the piers and a half arch to each bank."""
    ax = Axis(a, b)
    ya, yb = W.ground_y(*a) + .02, W.ground_y(*b) + .02
    m = Part(*ax.at(ax.L/2))
    rng = random.Random(seed)

    def top(u):
        t = min(1., max(0., u/ax.L))
        return ya + (yb-ya)*t + camber*math.sin(math.pi*t)
    us = np.linspace(0, ax.L, 61)
    for u0, u1 in zip(us, us[1:]):                          # paving, soffit, fascia
        for k in range(8):
            f0, f1 = -1 + k/4, -1 + (k+1)/4
            shade = rng.uniform(.9, 1.04)
            m.face([(*np.insert(ax.at(u, half(u)*f), 1, top(u)),) for u, f in ((u0, f0), (u1, f0), (u1, f1), (u0, f1))],
                   tuple(int(c*shade) for c in ((172, 170, 165) if k not in (0, 7) else MARBLE_D)), (0, 1, 0))
        m.face([(*np.insert(ax.at(u, half(u)*f), 1, top(u)-.5),) for u, f in ((u0, -1), (u1, -1), (u1, 1), (u0, 1))], MARBLE_D, (0, -1, 0))
        for side in (-1, 1):
            out = (-ax.t[1]*side, 0, ax.t[0]*side)
            for lo, hi, off in ((-.5, -.16, 0), (-.16, .02, .14)):
                m.face([(*np.insert(ax.at(u, side*(half(u)+off)), 1, top(u)+y),) for u, y in ((u0, lo), (u1, lo), (u1, hi), (u0, hi))], MARBLE, out)
            m.face([(*np.insert(ax.at(u, side*(half(u)+o)), 1, top(u)-.16),) for u, o in ((u0, 0), (u1, 0), (u1, .14), (u0, .14))], MARBLE_D, (0, -1, 0))
    # arch ribs. The springing sits just over the water at the piers, the crown meets the deck
    p0, p1 = piers[0]*ax.L, piers[1]*ax.L
    foot = max(W.th(*ax.at(p0)), W.th(*ax.at(p1))) + .3

    def arch(u):
        if p0 <= u <= p1:
            q = abs(2*(u-p0)/(p1-p0) - 1)
        else:
            q = 1 - min(1, (p0-u if u < p0 else u-p1) / (p0 if u < p0 else ax.L-p1))*.75
        crown = top(u) - .95
        return crown - (crown-foot)*q*q
    for v in (-.88, -.3, .3, .88):
        st = [(x, arch(u), z, -ax.t[1], ax.t[0]) for u in np.linspace(1.2, ax.L-1.2, 49) for x, z in (ax.at(u, v*4.3),)]
        m.sweep(st, [(-.3, -.5), (.3, -.5), (.3, .5), (-.3, .5)], MARBLE if abs(v) > .5 else MARBLE_D)
        for c in (p0, p1):                                  # the raking struts between rib and deck
            for d0, d1 in ((.4, 3.6), (-.4, -3.6), (8.2, 5.0), (-8.2, -5.0)):
                u0, u1 = c+d0, c+d1
                if 0 < u1 < ax.L and top(u1) - arch(u0) > 1.3:
                    (x0, z0), (x1, z1) = ax.at(u0, v*4.3), ax.at(u1, v*4.3)
                    st = [(x, y, z, -ax.t[1], ax.t[0]) for x, y, z in ((x0, arch(u0), z0), (x1, top(u1)-.45, z1))]
                    lean = .42*math.hypot(1, (u1-u0)/(st[1][1]-st[0][1]))
                    for side in (-.24, .24):
                        q = [(x - ax.t[0]*w + nx*side, y, z - ax.t[1]*w + nz*side) for (x, y, z, nx, nz), w in
                             ((st[0], -lean), (st[0], lean), (st[1], lean), (st[1], -lean))]
                        m.face(q, MARBLE, (st[0][3]*side, 0, st[0][4]*side))
                    for w in (-lean, lean):
                        q = [(x + ax.t[0]*w + nx*sd, y, z + ax.t[1]*w + nz*sd) for (x, y, z, nx, nz), sd in
                             ((st[0], -.24), (st[0], .24), (st[1], .24), (st[1], -.24))]
                        m.face(q, MARBLE_D, (ax.t[0]*w, 0, ax.t[1]*w))
    for c in (p0, p1):
        x, z = ax.at(c)
        bed = W.th(x, z) - 1.5
        m.block(x, bed, z, 3.4, foot-bed+.25, 10.4, MARBLE_D, yaw=ax.yaw)
        for v in np.arange(-4.4, 4.5, 1.1):
            m.solid(*ax.at(c, v), .9, bed, foot+1.6)
    for u, out in ((1.2, -1), (ax.L-1.2, 1)):               # abutments
        x, z = ax.at(u)
        bed = min(W.th(*ax.at(u, v)) for v in (-4, 0, 4)) - 1.
        m.block(x, bed, z, 2.4, top(u)-.5-bed, 9.4, MARBLE_D, yaw=ax.yaw)
    # parapets with a statue or a lamp on every plinth
    for side in (-1, 1):
        line = [ax.at(u, side*(half(u)-.3)) for u in np.linspace(.3, ax.L-.3, 80)]

        def y_at(x, z):
            return top((x-ax.a[0])*ax.t[0] + (z-ax.a[1])*ax.t[1])
        plinths = balustrade(m, line, y_at, 3.3)
        for i, (x, y, z, yaw) in enumerate(plinths):
            if i % 2 == 0:
                statue(m, x, y, z, yaw - side*math.pi/2 + rng.uniform(-.25, .25), bronze, rng)
            else:
                lamp(m, x, y, z, yaw + math.pi/4, h=3.7)
    if centre_lamps:
        for u in np.arange(6, ax.L-5, 7.5):
            x, z = ax.at(u)
            m.block(x, top(u), z, .6, .18, .6, MARBLE_D, yaw=ax.yaw)
            lamp(m, x, top(u)+.18, z, ax.yaw, h=4.4)
            m.solid(x, z, .3, top(u)-.3, top(u)+4)
    deck = [[*(round(c, 2) for c in ax.at(u)), round(top(u), 3), round(half(u), 2)] for u in np.linspace(0, ax.L, 25)]
    m.write(name, ax.ring(12), address, deck=deck,
            hide=[{"ring": ax.ring(lambda u: half(u)+2.4, 1.0), "above": .2}])


def eye_bridge():
    def half(u):
        return 4.6 + 3.4*math.exp(-((u-45.6)/11.)**4)
    white_bridge("osm_square_eye_bridge", "Мост на цивилизациите (Око)", (462.5, 140.5), (517.4, 68.0), half, 1.0,
                 (.25, .74), PATINA, 11, False)


def art_bridge():
    white_bridge("osm_square_art_bridge", "Мост на уметноста", (638.3, 213.6), (670.6, 137.2), lambda u: 4.7, 1.1,
                 (.17, .8), BROWN, 7, True)


# ---------------------------------------------------------------------------------------------- Stone Bridge
def stone_bridge():
    ax = Axis((352.6, 93.6), (514.5, -52.8))
    m = Part(*ax.at(ax.L/2))
    rng = random.Random(242)
    hw = 3.35
    # pier centres, set so that both river paths and the two north quay paths pass mid-arch
    piers = [16., 28.5, 45.5, 63.5, 82.5, 101.5, 116.5, 133., 148., 158., 173., 185.]
    pier_w = 3.4

    def top(u):
        u = min(ax.L-.2, max(.2, u))
        return W.deck_h(*ax.at(u))

    def bed(u, v=0.):
        return W.th(*ax.at(min(ax.L, max(0., u)), v))
    arches = []
    for p, q in zip(piers, piers[1:]):
        u0, u1 = p+pier_w/2, q-pier_w/2
        crown = min(top(u) for u in np.linspace(u0+1, u1-1, 5)) - 1.0
        low = min(bed(u) for u in np.linspace(u0, u1, 5)) + .25
        rise = max(1.0, min((u1-u0)/2, crown-low))
        arches.append((u0, u1, crown-rise, rise))

    def under(u):
        for u0, u1, y, r in arches:
            if u0 - 1e-6 <= u <= u1 + 1e-6:
                return y + r*math.sqrt(max(0., 1-(2*(u-u0)/(u1-u0)-1)**2))
        return None

    def pt(u, y, v):
        x, z = ax.at(u, v)
        return x, y, z

    def tint(c, u, y):
        k = rng.uniform(.93, 1.05) * (.84 if y < bed(u) + 1.2 else 1)
        return tuple(min(255, int(v*k)) for v in c)
    cuts = []
    edges = [0.] + [e for a in arches for e in a[:2]] + [ax.L]
    for i, (e0, e1) in enumerate(zip(edges, edges[1:])):    # odd spans are arches
        n = max(1, round((e1-e0) / (.62 if i % 2 else .85)))
        if i % 2:
            cuts += [((e0+e1)/2 - (e1-e0)/2*math.cos(math.pi*k/n), (e0+e1)/2 - (e1-e0)/2*math.cos(math.pi*(k+1)/n), True) for k in range(n)]
        else:
            cuts += [(e0+(e1-e0)*k/n, e0+(e1-e0)*(k+1)/n, False) for k in range(n)]
    H = .5
    for u0, u1, open_ in cuts:
        t0, t1 = top(u0)-.2, top(u1)-.2
        for side in (-1, 1):
            out = (-ax.t[1]*side, 0, ax.t[0]*side)
            b0, b1 = (under(u0), under(u1)) if open_ else (bed(u0, side*hw)-.8, bed(u1, side*hw)-.8)
            row = math.floor(min(b0, b1)/H)
            while row*H < max(t0, t1):                      # ashlar courses, trimmed to the arch below and the deck above
                lo0, hi0 = np.clip((row*H, (row+1)*H), b0, max(b0, t0))
                lo1, hi1 = np.clip((row*H, (row+1)*H), b1, max(b1, t1))
                if hi0-lo0 > .01 or hi1-lo1 > .01:
                    mid = u0 + (u1-u0)*(.5 if row % 2 else .18)
                    for p, q in ((u0, mid), (mid, u1)):
                        f, g = (p-u0)/(u1-u0), (q-u0)/(u1-u0)
                        m.face([pt(p, lo0+(lo1-lo0)*f, side*hw), pt(q, lo0+(lo1-lo0)*g, side*hw), pt(q, hi0+(hi1-hi0)*g, side*hw),
                                pt(p, hi0+(hi1-hi0)*f, side*hw)], tint(rng.choice(ASHLAR), p, row*H), out)
                row += 1
            if open_:                                       # voussoirs stand 8 cm proud of the wall
                (_, _, y, r), = [a for a in arches if a[0]-1e-6 <= u0 and u1 <= a[1]+1e-6]
                a0, a1, *_ = [a for a in arches if a[0]-1e-6 <= u0 and u1 <= a[1]+1e-6][0]
                c, half = (a0+a1)/2, (a1-a0)/2
                q = []
                for u, b in ((u0, b0), (u1, b1)):
                    n = np.array([(u-c)/half**2, (b-y)/r**2])
                    n /= np.hypot(*n)
                    q.append((u, b, u+n[0]*.62, b+n[1]*.62))
                (ua, ba, uc, bc), (ub, bb, ud, bd) = q
                col = VOUSSOIR[round(u0*7) % 2]
                v = side*(hw+.08)
                m.face([pt(ua, ba, v), pt(ub, bb, v), pt(ud, bd, v), pt(uc, bc, v)], tint(col, u0, b0), out)
                m.face([pt(uc, bc, v), pt(ud, bd, v), pt(ud, bd, side*hw), pt(uc, bc, side*hw)], tint(col, u0, b0), (0, 1, 0))
        if open_:
            b0, b1 = under(u0), under(u1)
            inside = (-ax.t[0]*(b1-b0), (u1-u0)*-1, -ax.t[1]*(b1-b0)) if b1 > b0 else (ax.t[0]*(b0-b1), -(u1-u0), ax.t[1]*(b0-b1))
            for k in range(6):
                v0, v1 = -hw-.08+(2*hw+.16)*k/6, -hw-.08+(2*hw+.16)*(k+1)/6
                m.face([pt(u0, b0, v0), pt(u1, b1, v0), pt(u1, b1, v1), pt(u0, b0, v1)], tint(ASHLAR[4], u0, b0+2), inside)
    # pier flanks under the springing, cutwaters with stepped caps, footings
    for i, p in enumerate(piers):
        lo = bed(p) - 1.2
        for a in arches:
            for e, d in ((a[0], 1), (a[1], -1)):
                if abs(e-p) < pier_w/2 + .01 and a[2] > lo:
                    m.face([pt(e, lo, -hw), pt(e, lo, hw), pt(e, a[2], hw), pt(e, a[2], -hw)], ASHLAR[2], (ax.t[0]*d, 0, ax.t[1]*d))
        spring = max([a[2]+.55*a[3] for a in arches if min(abs(a[0]-p), abs(a[1]-p)) < pier_w/2+.01] or [0])
        if bed(p) > -4.5:
            continue
        for side, reach in ((1, 2.9), (-1, 2.2)):
            for lift, grow in ((bed(p)+.9, .45), (spring, 0.)):
                base = [pt(p-pier_w/2-grow, 0, side*hw), pt(p-pier_w/2-grow, 0, side*(hw+reach*.45+grow)), pt(p, 0, side*(hw+reach+grow)),
                        pt(p+pier_w/2+grow, 0, side*(hw+reach*.45+grow)), pt(p+pier_w/2+grow, 0, side*hw)]
                mid = np.mean(base, 0)
                rows = np.arange(lo, lift, .5).tolist() + [lift]
                for (x0, _, z0), (x1, _, z1) in zip(base, base[1:]):
                    out = ((x0+x1)/2-mid[0], 0, (z0+z1)/2-mid[2])
                    for y0, y1 in zip(rows, rows[1:]):
                        m.face([(x0, y0, z0), (x1, y0, z1), (x1, y1, z1), (x0, y1, z0)], tint(rng.choice(ASHLAR), p, y0), out)
                    if grow:
                        m.face([(x0, lift, z0), (x1, lift, z1), (mid[0], lift, mid[2])], COPING, (0, 1, 0))
            apex = pt(p, spring+1.25, side*(hw+.05))
            for (x0, _, z0), (x1, _, z1) in zip(base, base[1:]):
                m.face([(x0, spring, z0), (x1, spring, z1), apex], tint(COPING, p, 9), ((x0+x1)/2-mid[0], 1, (z0+z1)/2-mid[2]))
            m.solid(*ax.at(p, side*(hw+reach*.45)), 1.5, lo, spring+.6)
        for v in np.linspace(-hw+.6, hw-.6, 4):
            m.solid(*ax.at(p, v), pier_w/2, lo, spring)
    # worn limestone slabs and the plain, smooth parapet
    us = np.linspace(0, ax.L, 219)
    for u0, u1 in zip(us, us[1:]):
        for k in range(6):
            v0, v1 = -hw+.42+(2*hw-.84)*k/6, -hw+.42+(2*hw-.84)*(k+1)/6
            m.face([pt(u0, top(u0)+.01, v0), pt(u1, top(u1)+.01, v0), pt(u1, top(u1)+.01, v1), pt(u0, top(u0)+.01, v1)],
                   tint(rng.choice(((178, 168, 150), (166, 157, 141), (187, 178, 160))), 0, 99), (0, 1, 0))
    for side in (-1, 1):
        runs = [(0., ax.L)] if side < 0 else [(0., 110.), (114.4, ax.L)]
        for r0, r1 in runs:
            st = [(*pt(u, top(u), side*(hw-.2)), -ax.t[1], ax.t[0]) for u in np.linspace(r0, r1, max(3, round((r1-r0)/1.6)+1))]
            m.sweep(st, [(-.22, -.05), (.22, -.05), (.22, .82), (-.22, .82)], (214, 202, 178))
            m.sweep(st, [(-.27, .82), (.27, .82), (.27, .95), (.2, 1.0), (-.2, 1.0), (-.27, .95)], COPING)
            m.sweep(st, [(side*.18, -.34), (side*.36, -.28), (side*.36, -.1), (side*.18, -.1)], COPING)
        for u in np.arange(.3, ax.L, STEP):
            m.solid(*ax.at(u, side*(hw-.2)), .3, top(u)-.3, top(u)+1.1)
    # the mihrab: a watch niche on a corbelled bay over the middle pier
    u, v = 112.2, hw+.75
    y = top(u)
    for k in range(4):
        m.block(*pt(u, y-1.3+.3*k, hw+.15+.18*k), 4.4, .32, .5+.36*k, ASHLAR[k], yaw=ax.yaw)
    m.block(*pt(u, y-.12, v-.4), 4.4, .14, 1.9, COPING, yaw=ax.yaw)
    for du in (-2.05, 2.05):
        m.block(*pt(u+du, y, v-.35), .4, 1.0, 1.6, (214, 202, 178), yaw=ax.yaw)
    m.block(*pt(u, y, v+.42), 4.4, 1.0, .4, (214, 202, 178), yaw=ax.yaw)
    for du in (-.95, .95):
        m.block(*pt(u+du, y+1., v+.42), .55, 2.1, .5, ASHLAR[3], yaw=ax.yaw)
    m.block(*pt(u, y+1., v+.55), 1.5, 2.1, .2, ASHLAR[4], yaw=ax.yaw)
    m.block(*pt(u, y+3.1, v+.42), 2.6, .5, .6, ASHLAR[0], yaw=ax.yaw)
    m.block(*pt(u, y+3.6, v+.42), 2.9, .16, .8, COPING, yaw=ax.yaw)
    for k in range(3):
        m.block(*pt(u, y+3.76+.22*k, v+.42), 1.9-.55*k, .22, .5, COPING, yaw=ax.yaw)
    # warm wash lights at the arch springings
    for a in arches:
        m.light += 1
        for side in (-1, 1):
            m.block(*pt((a[0]+a[1])/2, a[2]+a[3]-.2, side*(hw-.3)), 1.4, .1, .16, LANTERN, yaw=ax.yaw, mat=2, light=m.light)
        x, z = ax.at((a[0]+a[1])/2)
        m.lamps.append([round(x, 2), round(z, 2), round(max(a[2], bed((a[0]+a[1])/2)), 2)])
    m.write("osm_square_stone_bridge", ax.ring(7), "Камен мост", hide=[{"ring": ax.ring(hw+3.9, .6), "above": .2}])


def vardar_willows():
    """Three weeping willows in stone tubs standing in the river between the Stone Bridge and the ships."""
    m = Part(446., 47.)
    rng = random.Random(3)
    for x, z in ((437., 37.), (446., 47.), (455., 57.)):
        y = W.th(x, z)
        assert W.surface(x, z) == 1, (x, z)
        m.turned(x, z, [(2.5, y-2.), (2.5, y+.9), (2.75, y+.95), (2.75, y+1.2), (2.3, y+1.2), (2.3, y+1.05)], GRANITE, n=14, smooth=False, cap_bot=False, cap_top=False)
        m.turned(x, z, [(2.3, y+1.05), (.3, y+1.25)], (74, 96, 48), n=14, cap_bot=False)
        m.solid(x, z, 2.6, y-2, y+8)
        crown = (x+.2, y+4.6, z)
        m.pipe((x, y+1.1, z), (x+.1, y+2.8, z), .34, .24, (84, 68, 50), n=8)
        m.pipe((x+.1, y+2.8, z), crown, .24, .16, (84, 68, 50), n=8)
        for i in range(17):
            a = math.tau*i/17 + rng.uniform(-.2, .2)
            r, rise = rng.uniform(1.2, 2.7), rng.uniform(.7, 2.2)
            tip = (crown[0]+r*math.cos(a), crown[1]+rise, crown[2]+r*math.sin(a))
            m.pipe((x+.1, y+rng.uniform(2.8, 4.4), z), tip, .09, .03, (92, 78, 54), n=5)
            for _ in range(17):                             # hanging withies: narrow leafy ribbons
                b, d = rng.uniform(0, math.tau), rng.uniform(.05, 1.)
                hx, hz, hy = tip[0]+d*math.cos(b), tip[2]+d*math.sin(b), tip[1]+rng.uniform(-.2, .35)
                low = max(y+.35, hy-rng.uniform(1.8, 4.6))
                g = rng.uniform(.75, 1.2)
                col = (int(104*g), int(134*g), int(58*g))
                w, t = rng.uniform(.12, .24), rng.uniform(0, math.pi)
                wx, wz = w*math.cos(t), w*math.sin(t)
                ox, oz = .5*math.cos(a), .5*math.sin(a)     # they swing outwards first
                mid = (hx+ox, (hy*2+low)/3, hz+oz)
                for (p, pw), (q, qw) in ((((hx, hy, hz), .5), (mid, 1.)), ((mid, 1.), ((hx+ox, low, hz+oz), .25))):
                    quad = [(p[0]-wx*pw, p[1], p[2]-wz*pw), (p[0]+wx*pw, p[1], p[2]+wz*pw), (q[0]+wx*qw, q[1], q[2]+wz*qw), (q[0]-wx*qw, q[1], q[2]-wz*qw)]
                    for face in (1, -1):
                        m.face(quad, col, (-wz*face, 0, wx*face))
    m.write("osm_square_vardar_willows", [(430, 30), (462, 30), (462, 64), (430, 64)], "Врби во Вардар")


# ---------------------------------------------------------------------------------------------- quays and square
def free(x, z, r=1.0, trees=1.8):
    """Clear pedestrian ground: no asphalt, water, deck, building, tree or furniture within r."""
    for dx, dz in ((0, 0), (r, 0), (-r, 0), (0, r), (0, -r)):
        if W.surface(x+dx, z+dz) in (1, 2) or W._asphalt(x+dx, z+dz) or W.deck_h(x+dx, z+dz) is not None:
            return False
    for ax, az, bx, bz in W.edges_near(x, z, r+.4):
        dx, dz = bx-ax, bz-az
        t = min(1., max(0., ((x-ax)*dx + (z-az)*dz) / (dx*dx + dz*dz or 1.)))
        if math.hypot(x-ax-dx*t, z-az-dz*t) < r+.4:
            return False
    return all(math.hypot(p[0]-x, p[1]-z) > r + (trees-r if p[2] >= .5 else p[2]) for p in W.points_near(x, z, max(r, trees)))


def bench(m, x, z, yaw):
    y = W.ground_y(x, z)
    for d in (-.7, .7):
        m.block(x+math.cos(yaw)*d, y, z+math.sin(yaw)*d, .08, .44, .5, IRON, yaw=yaw, mat=1)
    for k in range(4):
        o = -.2+.13*k
        m.block(x-math.sin(yaw)*o, y+.44, z+math.cos(yaw)*o, 1.8, .05, .1, WOOD, yaw=yaw)
    for k in range(3):
        m.block(x-math.sin(yaw)*(.27+.03*k), y+.56+.13*k, z+math.cos(yaw)*(.27+.03*k), 1.8, .1, .04, WOOD, yaw=yaw)
    m.solid(x, z, .45, y-.2, y+1.)


def planter(m, x, z, yaw, rng):
    """Octagonal granite tub with a clipped shrub, as on the square."""
    y = W.ground_y(x, z)
    m.turned(x, z, [(.72, y-.1), (.8, y+.1), (.86, y+.62), (.74, y+.62), (.7, y+.5)], GRANITE, n=8, smooth=False, yaw=yaw, cap_bot=False)
    for _ in range(7):
        a, d = rng.uniform(0, math.tau), rng.uniform(0, .38)
        r = rng.uniform(.26, .42)
        g = rng.uniform(.8, 1.15)
        m.ball((x+math.cos(a)*d, y+rng.uniform(.7, 1.05), z+math.sin(a)*d), (0, 1, 0), r, r, r, (int(58*g), int(92*g), int(44*g)), st=4, sl=7, smooth=False)
    m.solid(x, z, .85, y-.2, y+1.4)


def quay_edges():
    """Upper edges of both river embankments between the Goce Delčev bridge and GTC: lines of (x, z)."""
    import contourpy
    import shapely as sh
    xs, zs = np.arange(330., 730., 1.), np.arange(-120., 260., 1.)
    X, Z = np.meshgrid(xs, zs)
    cut = W.quay_cut_v(X.ravel(), Z.ravel()).reshape(X.shape)
    lines = [sh.LineString(p).simplify(.5) for p in contourpy.contour_generator(xs, zs, cut).lines(-.12) if len(p) > 60]
    holes = [sh.LineString(e["pts"]).buffer((e.get("w") or 3)/2 + 1.) for e in W.edges
             if sh.box(330, -120, 730, 260).intersects(sh.LineString(e["pts"]))]
    import centar_ground
    centar_ground.W = W
    holes.append(centar_ground.outlines()[2].buffer(.6))
    holes += [sh.Polygon(b["ring"]).buffer(1.) for b in W.buildings if sh.box(330, -120, 730, 260).intersects(sh.Polygon(b["ring"]))]
    clear = sh.union_all(holes)
    out = []
    for line in lines:
        for part in getattr(line.difference(clear), "geoms", [line.difference(clear)]):
            if part.length > 6:
                out.append(np.array(part.coords))
    return out


def vardar_quays():
    m = Part(520., 80.)
    rng = random.Random(5)
    for pts in quay_edges():
        pts = resample(pts, 1.)
        mid = pts[len(pts)//2]
        # river side: the ground falls towards it
        t = pts[min(len(pts)-1, len(pts)//2+1)] - mid
        t = t/np.hypot(*t)
        left = np.array([-t[1], t[0]])
        land = left if W.th(*(mid+left*4)) > W.th(*(mid-left*4)) else -left
        pts = pts + land*.5
        ok = [W.surface(*p) not in (1, 2) and W.deck_h(*p) is None and not W._asphalt(*p) for p in pts]
        run = []
        for p, good in [*zip(pts, ok), (None, False)]:
            if good:
                run.append(p)
                continue
            if len(run) > 6:
                quay_wall(m, np.array(run), land, rng)
            run = []
    m.write("osm_square_vardar_quays", [(340, -100), (720, -100), (720, 250), (340, 250)], "Вардарски кеј")


def quay_wall(m, pts, land, rng):
    x, z = pts[len(pts)//2]
    north = z < 143 + (x-481)*.62 - 25                      # which bank: the river runs from (360, -20) to (720, 200)
    if north:
        balustrade(m, pts, W.ground_y, 4.8)
    else:                                                   # low stone wall along Kej 13 Noemvri
        st = stations(resample(pts, 1.5), W.ground_y)
        m.sweep(st, [(-.2, -.3), (.2, -.3), (.2, .62), (-.2, .62)], ASHLAR[2])
        m.sweep(st, [(-.27, .62), (.27, .62), (.27, .74), (-.27, .74)], COPING)
        for px, pz in resample(pts, STEP):
            y = W.ground_y(px, pz)
            m.solid(px, pz, .3, y-.3, y+.8)
    for k in range(6, len(pts)-3, 24):
        t = pts[k+1]-pts[k-1]
        yaw = math.atan2(t[1], t[0])
        px, pz = pts[k] + land*1.5
        if free(px, pz, .5):
            y = W.ground_y(px, pz)
            lamp(m, px, y, pz, yaw+math.pi/4)
        px, pz = pts[min(len(pts)-1, k+9)] + land*1.9
        if free(px, pz, .9):
            toward = math.atan2(-land[1], -land[0])         # look at the river
            bench(m, px, pz, toward + math.pi/2 if math.sin(toward+math.pi/2-yaw) == 0 else yaw + (0 if np.dot((-math.sin(yaw), math.cos(yaw)), land) > 0 else math.pi))


SQUARE_LAMPS = [(250.6, 140.3), (248.6, 158.3), (260.6, 174.3), (278.6, 186.3), (298.6, 186.3), (316.6, 176.3), (326.6, 160.3), (328.6, 140.3),
                (310.6, 108.3), (334.6, 128.3), (280.6, 112.3), (260.6, 124.3)]
STREET_LAMPS = [(266.0, 209.1), (253.0, 207.1), (261.0, 241.3), (248.0, 239.2), (256.0, 273.4), (243.0, 271.4), (251.0, 305.6), (238.0, 303.6),
                (246.0, 337.8), (233.0, 335.7), (241.0, 369.9), (228.0, 367.9), (328.6, 199.3), (313.9, 205.0), (341.1, 231.5), (326.4, 237.2),
                (353.6, 263.8), (338.9, 269.5), (366.1, 296.0), (351.4, 301.7), (358.7, 117.6), (353.1, 130.5), (386.6, 129.7), (381.0, 142.6),
                (414.5, 141.9), (408.9, 154.8), (442.4, 154.0), (436.8, 166.9), (470.2, 166.1), (464.6, 179.0), (498.1, 178.2), (492.5, 191.1),
                (526.0, 190.4), (520.4, 203.3), (553.9, 202.5), (548.3, 215.4)]


MASTS = [(306., 96.), (346., 126.), (258., 112.), (246., 172.), (322., 186.)]
BEDS = [(x, z) for x, z in ((330+.67*u+.74*v, 26+.74*u-.67*v) for u in range(10, 100, 2) for v in range(-14, 16, 2))]    # tried in turn


def nearest_free(x, z, r):
    for d in np.arange(0, 6, .75):
        for a in np.arange(0, math.tau, .7) if d else (0.,):
            if free(x+d*math.cos(a), z+d*math.sin(a), r):
                return x+d*math.cos(a), z+d*math.sin(a)


def furniture(name, address, ring, spots, seed, tubs):
    """Lamps with benches and planters between them, on the paving of centar_ground.py."""
    cx, cz = np.mean(ring, 0)
    m = Part(float(cx), float(cz))
    rng = random.Random(seed)
    placed = []
    for i, (x, z) in enumerate(spots):
        p = nearest_free(x, z, .6)
        if p:
            lamp(m, p[0], W.ground_y(*p), p[1], rng.uniform(0, 1.5))
            placed.append(p)
        a = math.atan2(z-152.3, x-286.65)                   # face the Warrior
        q = nearest_free(x-3.2*math.sin(a), z+3.2*math.cos(a), 1.1)
        if q and all(math.dist(q, o) > 1.8 for o in placed):
            (planter(m, *q, a, rng) if i % tubs == 0 else bench(m, *q, a-math.pi/2))
            placed.append(q)
    return m, rng, placed


def mast(m, x, z):
    """Tall floodlight mast of the square: a steel pole with four heads on a crossarm."""
    y = W.ground_y(x, z)
    m.light += 1
    m.turned(x, z, [(.42, y-.1), (.42, y+.12), (.2, y+.2), (.16, y+1.6), (.13, y+1.7), (.08, y+13.4)], STEEL, n=12, mat=1, cap_bot=False)
    m.ball((x, y+13.45, z), (0, 1, 0), .1, .1, .1, STEEL, st=5, sl=8, mat=1)
    for k in range(4):
        a = math.pi/4 + math.pi/2*k
        c, s = math.cos(a), math.sin(a)
        m.pipe((x, y+13.1, z), (x+c*1.05, y+13.25, z+s*1.05), .045, .04, STEEL, n=6, mat=1)
        m.block(x+c*1.15, y+13.12, z+s*1.15, .5, .16, .62, IRON, yaw=a, mat=1)
        m.block(x+c*1.15, y+13.08, z+s*1.15, .4, .05, .5, LANTERN, yaw=a, mat=2, light=m.light)
    m.solid(x, z, .4, y-.3, y+13)
    m.lamps.append([round(x, 2), round(z, 2), round(y, 2)])


def flower_bed(m, x, z, yaw, rng, lx=5.6, lz=3.4):
    """Bed of marigolds and begonias in a dark granite frame, as on the terrace by the Stone Bridge."""
    c, s = math.cos(yaw), math.sin(yaw)
    at = lambda u, v: (x+c*u-s*v, z+s*u+c*v)
    corners = [W.ground_y(*at(u, v)) for u in (-lx/2, lx/2) for v in (-lz/2, lz/2)]
    y0, y = min(corners)-.1, max(corners)+.3
    for u, v, w, d in ((0, -lz/2, lx+.3, .3), (0, lz/2, lx+.3, .3), (-lx/2, 0, .3, lz-.3), (lx/2, 0, .3, lz-.3)):
        m.block(*(lambda p: (p[0], y0, p[1]))(at(u, v)), w, y-y0, d, (92, 90, 90), yaw=yaw)
    m.block(x, y0, z, lx-.3, y-.08-y0, lz-.3, (74, 60, 46), yaw=yaw)
    for i in range(int(lx/.26)-1):
        for j in range(int(lz/.26)-1):
            u, v = -lx/2+.32+i*.26+rng.uniform(-.07, .07), -lz/2+.32+j*.26+rng.uniform(-.07, .07)
            rim = min(lx/2-abs(u), lz/2-abs(v))
            tint = (226, 92, 32) if rim > .95 else (238, 186, 40) if rim > .55 else (196, 40, 52)
            k = rng.uniform(.85, 1.1)
            p = at(u, v)
            h = rng.uniform(.1, .19)
            m.turned(*p, [(.05, y-.09), (.12, y-.08+h*.6)], (70, 104, 52), n=5, smooth=False, cap_bot=False, cap_top=False)
            m.turned(*p, [(.12, y-.08+h*.6), (.09, y-.08+h), (.0, y-.05+h)], tuple(int(min(255, q*k)) for q in tint), n=5, smooth=False, cap_bot=False, cap_top=False)
    for i in range(int(lx/.7)+1):
        for v in (-lz/2, 0, lz/2):
            m.solid(*at(-lx/2+i*lx/int(lx/.7), v), .5, y0, y)


def plaza():
    import centar_ground
    m, rng, placed = furniture("osm_square_plaza_paving", "Плоштад Македонија", [(240, 100), (340, 100), (340, 200), (240, 200)], SQUARE_LAMPS, 1, 2)
    for x, z in MASTS:
        if p := nearest_free(x, z, .9):
            mast(m, *p)
            placed.append(p)
    yaw = math.atan2(43, 39)                                # along the river
    beds = []
    for x, z in BEDS:
        if all(math.dist((x, z), b) > 11 for b in beds) and len(beds) < 7 and centar_ground.STREETS["river"].contains(centar_ground.sh.Point(x, z).buffer(3)) and all(free(x+u*math.cos(yaw)-v*math.sin(yaw), z+u*math.sin(yaw)+v*math.cos(yaw), .7, 1.4) for u in (-3, -1, 1, 3) for v in (-1.9, 0, 1.9)):
            flower_bed(m, x, z, yaw, rng)
            beds.append((x, z))
            placed.append((x, z))
    print("osm_square_plaza_paving", len(placed), "pieces")
    m.write("osm_square_plaza_paving", [(240, 40), (400, 40), (400, 200), (240, 200)], "Плоштад Македонија")


def promenades():
    m, _, placed = furniture("osm_square_promenades_ext", "Улица Македонија, Пела и Кеј", [(220, 100), (560, 100), (560, 380), (220, 380)], STREET_LAMPS, 2, 3)
    print("osm_square_promenades_ext", len(placed), "pieces")
    m.write("osm_square_promenades_ext", [(220, 100), (560, 100), (560, 380), (220, 380)], "Улица Македонија, Пела и Кеј")


BUILD = {"stone": stone_bridge, "eye": eye_bridge, "art": art_bridge, "willows": vardar_willows, "quays": vardar_quays, "plaza": plaza, "promenades": promenades}


def main():
    global W
    import os
    os.environ["SK242_ULTRA_BLD"] = "0"                     # the built-in city, without the models made here
    args = sys.argv[1:]
    path = ROOT / "data" / "cache" / "world"
    if "--world" in args:
        i = args.index("--world")
        path = args[i+1]
        del args[i:i+2]
    sys.path.insert(0, str(ROOT / "src"))
    import world
    W = world.World(str(path))
    import json
    import paving
    paving.lay(W, [a for p in sorted((ROOT / "assets/buildings").glob("osm_square_ground_*/manifest.json")) for a in json.loads(p.read_text(encoding="utf-8"))])
    for name in args or BUILD:
        BUILD[name]()


if __name__ == "__main__":
    main()
