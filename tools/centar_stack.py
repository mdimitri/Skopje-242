"""High-rises built from overlapping volumes: every storey is the outline of the volumes that reach it, so nothing hidden is
modelled, and each volume brings its own skin (a function that draws one storey of one stretch of wall)."""
import math
import random

import numpy as np
import shapely as sh

from centar_facade import Wall
from centar_gtc import plate

STEEL, GLASS, COOLER = (176, 180, 184), (38, 52, 62), (222, 222, 216)


class Frame:
    """Local metres: u along `yaw` (0 = east, turning south), v to its right, from the point o."""

    def __init__(self, o, to):
        d = np.subtract(to, o)
        self.o, self.t = np.array(o, float), d/np.hypot(*d)
        self.n = np.array([-self.t[1], self.t[0]])
        self.yaw = math.atan2(self.t[1], self.t[0])

    def __call__(self, u, v):
        return tuple(self.o+self.t*u+self.n*v)

    def back(self, p):
        d = np.subtract(p, self.o)
        return float(d @ self.t), float(d @ self.n)

    def box(self, u0, v0, u1, v1, cut=0.):
        """Rectangle, its corners cut off by `cut` metres."""
        c = cut
        p = [(u0+c, v0), (u1-c, v0), (u1, v0+c), (u1, v1-c), (u1-c, v1), (u0+c, v1), (u0, v1-c), (u0, v0+c)] if c else [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
        return sh.Polygon([self(*q) for q in p])


def edges(p):
    """(a, b, point outside) of every side of an outline, holes too."""
    p = sh.geometry.polygon.orient(p)
    for r in [p.exterior, *p.interiors]:
        c = list(r.coords)
        for a, b in zip(c, c[1:]):
            d = np.subtract(b, a)
            if (L := np.hypot(*d)) > .05:
                m = (np.array(a)+b)/2+np.array([d[1], -d[0]])/L*50
                yield a, b, m


def stack(m, vols, rng, floors, base=0., tops=None):
    """vols: [(outline, from storey, to storey, skin, colour of roof)]; floors: height of every storey.
    A skin is called as skin(w, u0, u1, v, F, storey, ctx) for the stretch of wall that is free of the other volumes."""
    lv = np.r_[base, base+np.cumsum(floors)]
    n = len(floors)
    tree = [(sh.set_precision(p, .001), a, min(b, n), s, c) for p, a, b, s, c in vols]
    for k in range(n):
        here = [t for t in tree if t[1] <= k < t[2]]
        for i, (p, a, b, skin, _) in enumerate(here):
            rest = sh.union_all([q[0].buffer(.02 if j < i else -.02, join_style="mitre") for j, q in enumerate(here) if j != i] or [sh.Point(1e6, 1e6)])
            for s, (A, B, o) in enumerate(edges(p)):
                w = Wall(m, A, B, out=o)
                for g in sh.get_parts(sh.LineString([A, B]).difference(rest)):
                    u = sorted(float(np.subtract(c, A) @ w.t) for c in g.coords) if g.length > .05 else None
                    if u:
                        skin(w, u[0], u[-1], lv[k], floors[k], k, dict(rng=rng, side=s, top=k == b-1, low=k == a, m=m))
        under = sh.union_all([t[0] for t in here]) if here else None
        below = sh.union_all([t[0] for t in tree if t[1] <= k-1 < t[2]] or [sh.Polygon()])
        if k and under is not None:                         # soffits
            for g in sh.get_parts(under.difference(below.buffer(.01))):
                if g.area > .3:
                    lid(m, g, lv[k], (120, 118, 112), -1)
        above = sh.union_all([t[0] for t in tree if t[1] <= k+1 < t[2]] or [sh.Polygon()])
        for p, a, b, skin, c in here:
            if b == k+1 and c:
                for g in sh.get_parts(p.difference(above.buffer(.01))):
                    if g.area > .3:
                        lid(m, g, lv[b], c, 1)
    return lv


def lid(m, p, y, col, up):
    for t in sh.constrained_delaunay_triangles(p).geoms:
        m.face([(x, y, z) for x, z in t.exterior.coords[:3]], col, (0, up, 0))


def parapet(m, p, y, h, col, thick=.25, cope=None):
    for A, B, o in edges(p):
        w = Wall(m, A, B, out=o)
        w.bar(0, w.L, y-.05, y+h, -thick, 0, col, ends=False)
        w.quad(0, w.L, y, y+h, -thick, tuple(int(c*.8) for c in col))
        w.bar(-.04, w.L+.04, y+h, y+h+.07, -thick-.06, .07, cope or tuple(int(c*.85) for c in col))


def rails(m, line, y, h=1.05, col=STEEL, pitch=1.6):
    """Steel railing along world points."""
    for a, b in zip(line, line[1:]):
        L = math.dist(a, b)
        k = max(1, round(L/pitch))
        for i in range(k+1):
            p = np.add(a, np.subtract(b, a)*i/k)
            m.pipe((p[0], y, p[1]), (p[0], y+h, p[1]), .025, .025, col, n=4, mat=1)
        for f in (.5, 1.):
            m.pipe((a[0], y+h*f, a[1]), (b[0], y+h*f, b[1]), .025, .025, col, n=4, mat=1)


def cooler(w, u, v):
    """Air conditioner on its brackets, with its fan and the hose."""
    w.bar(u-.42, u+.42, v, v+.58, .1, .42, COOLER)
    w.prism([(u-.13+.2*math.cos(a*math.pi/5), v+.29+.2*math.sin(a*math.pi/5)) for a in range(10)], .42, .435, (70, 74, 78))
    w.bar(u+.3, u+.34, v-.5, v, .0, .05, (206, 204, 196), ends=False)


def dish(m, x, y, z, yaw, r, tilt=.5, col=(226, 226, 222)):
    """Parabolic aerial on a post, turned to `yaw` and lifted by `tilt`."""
    ax = np.array([math.cos(yaw)*math.cos(tilt), math.sin(tilt), math.sin(yaw)*math.cos(tilt)])
    c = np.array([x, y+r*1.15, z])
    s = np.cross(ax, (0, 1, 0)); s /= np.linalg.norm(s)
    t = np.cross(s, ax)
    n, rings = 16 if r > 1 else 10, []
    for f in (0, .4, .75, 1.):
        rings.append([tuple(c+ax*(f*f*r*.35)+(s*math.cos(a)+t*math.sin(a))*r*f) for a in np.linspace(0, math.tau, n, endpoint=False)])
    for q, p in zip(rings, rings[1:]):
        for i in range(n):
            j = (i+1) % n
            f = [q[i], q[j], p[j], p[i]] if q is not rings[0] else [q[0], p[i], p[j]]
            for sign in (1, -1):
                m.face(f, col if sign > 0 else tuple(int(v*.82) for v in col), ax*sign)
    tip = c+ax*r*.95
    for a in (0, 2.1, 4.2):
        m.pipe(tuple(c+ax*.35*r+(s*math.cos(a)+t*math.sin(a))*r), tuple(tip), .02, .02, STEEL, n=4, mat=1)
    m.ball(tuple(tip), ax, .12*r, .1*r, .1*r, (90, 92, 96), st=4, sl=6)
    m.pipe((x, y, z), tuple(c-ax*.05), .09*min(r, 1.5), .07*min(r, 1.5), STEEL, n=6, mat=1)


def mast(m, x, y, z, h, red=True):
    """Lattice aerial, painted red and white."""
    n = max(3, round(h/1.1))
    r = .28
    P = [(x+r*math.cos(a), z+r*math.sin(a)) for a in (0, 2.094, 4.189)]
    for k in range(n):
        col = ((200, 48, 40) if k % 2 else (236, 236, 232)) if red else STEEL
        y0, y1 = y+h*k/n, y+h*(k+1)/n
        for i in range(3):
            a, b = P[i], P[(i+1) % 3]
            m.pipe((a[0], y0, a[1]), (a[0], y1, a[1]), .035, .035, col, n=4, mat=1, cap0=False, cap1=False)
            m.pipe((a[0], y0, a[1]), (b[0], y1, b[1]), .02, .02, col, n=3, mat=1, cap0=False, cap1=False)
    m.pipe((x, y+h, z), (x, y+h*1.35, z), .03, .015, STEEL, n=5, mat=1)


def plant(m, room, y, rng, n, wall):
    """Roof equipment inside an outline: lift house, coolers, ducts, aerials, solar heaters."""
    room = room.buffer(-1.8)
    if room.is_empty:
        return
    x0, z0, x1, z1 = room.bounds
    for k in range(n*6):
        x, z = rng.uniform(x0, x1), rng.uniform(z0, z1)
        if n <= 0:
            return
        if not room.contains(sh.Point(x, z)):
            continue
        n -= 1
        t = rng.random()
        if t < .25:
            m.block(x, y, z, 2.2, .25, 1.4, (120, 122, 122))
            m.block(x, y+.25, z, 2., 1.1, 1.2, (200, 202, 200))
            m.turned(x, z, [(.45, y+1.35), (.45, y+1.5), (.1, y+1.5)], (70, 74, 78), n=10, cap_bot=False)
        elif t < .5:
            m.block(x, y, z, .7, .7, .7, wall)
            m.turned(x, z, [(.2, y+.7), (.2, y+1.3), (.34, y+1.3), (.1, y+1.55)], STEEL, n=8, mat=1, cap_bot=False)
        elif t < .7:
            m.pipe((x, y, z), (x, y+rng.uniform(2, 4.5), z), .035, .02, STEEL, n=4, mat=1)
            for h in (1.6, 1.9):
                m.pipe((x-.5, y+h, z), (x+.5, y+h, z), .012, .012, STEEL, n=3, mat=1)
        elif t < .85:
            dish(m, x, y, z, rng.uniform(.6, 2.2), rng.uniform(.4, .7))
        else:
            m.block(x, y, z, 1.1, 1.6, .9, wall)
            m.block(x, y+1.6, z, 1.3, .1, 1.1, tuple(int(c*.8) for c in wall))


def panes(w, u0, u1, v0, v1, d, pitch, frame, glass=GLASS, group=3, lit=True, bar=.06, rows=(), open_=None):
    """Row of glass with mullions set back to d; `group` panes share one light."""
    n = max(1, round((u1-u0)/pitch))
    c = np.linspace(u0, u1, n+1)
    light = 0
    for i, (a, b) in enumerate(zip(c, c[1:])):
        if i % group == 0:
            light = w.m.pane() if lit else 0
        w.quad(a, b, v0, v1, d, glass, mat=2, light=light)
        if open_ and open_.random() < .22:                   # blind or curtain behind it
            t = open_.uniform(.25, .9)
            w.quad(a+.04, b-.04, v1-(v1-v0)*t, v1, d+.012, open_.choice(((196, 190, 176), (176, 178, 176), (206, 202, 192))))
    for u in c:
        w.quad(max(u0, u-bar/2), min(u1, u+bar/2), v0, v1, d+.05, frame, mat=1)
    for y in (v0, v1-bar, *(v0+(v1-v0)*r for r in rows)):
        w.quad(u0, u1, y, y+bar, d+.052, frame, mat=1)


def seams(w, u0, u1, v, F, col, pitch=2.4, rows=1, d=.012, wide=.035):
    """Joints of cladding panels or of the formwork."""
    for u in np.arange(u0+pitch, u1-.2, pitch):
        w.quad(u-wide/2, u+wide/2, v, v+F, d, col)
    for k in range(rows):
        w.quad(u0, u1, v+F*k/rows, v+F*k/rows+wide, d+.002, col)
