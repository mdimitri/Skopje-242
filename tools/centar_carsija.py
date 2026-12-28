"""Monuments of the Old Bazaar from photographs: the three hans with their courtyards, the Čifte Hammam, the Bezisten
and the mosques. The hans are walked into through their gates.

    python tools/centar_carsija.py [name ...] [--world data/cache/world]
"""
import math
import random

import numpy as np
import shapely as sh

import centar_bazaar as bazaar
import centar_core as core
import centar_river as river
from centar_bazaar import BRICK, IRON, STONE, WOOD, shade
from centar_buildings import ring
from centar_core import LEAD, lead_dome, masonry
from centar_facade import Building, Wall

WHITE, LIME, ASHLAR, TILE = (238, 236, 230), (204, 192, 166), (214, 206, 188), (172, 90, 62)
MARBLE, DOOR = (222, 218, 208), (112, 66, 36)


class Frame:
    """Metres along the front (s) and inwards from it (t) of a rectangle given by three corners."""

    def __init__(self, a, b, c):
        a, b, c = (np.array(p, float) for p in (a, b, c))
        self.o, self.S, self.T = a, float(np.hypot(*(b-a))), float(np.hypot(*(c-b)))
        self.s = (b-a)/self.S
        t = (c-b)-((c-b)@self.s)*self.s
        self.t = t/np.hypot(*t)

    def __call__(self, s, t):
        return tuple(self.o+self.s*s+self.t*t)

    def wall(self, m, a, b, inside):
        """The wall from a to b (s, t) that turns its back on the point `inside`."""
        A, B, C = (np.array(self(*p)) for p in (a, b, inside))
        n = np.array([(B-A)[1], -(B-A)[0]])
        return Wall(m, A, B, (A+B)/2+(n if n@((A+B)/2-C) > 0 else -n))


def feet(m, pts):
    h = bazaar.terrain(pts)-m.base
    return float(h.min()), float(h.max())


def start(q):
    m = Building(q)
    m.base = float(np.mean(bazaar.terrain(q)))
    m.y = 0.
    return m


def teeth(w, v, u0=0., u1=None, col=BRICK, out=.34):
    """Two rows of brick laid on edge under the eaves, as on every Ottoman wall."""
    u1 = w.L if u1 is None else u1
    for r, d in ((0, out*.45), (1, out*.8)):
        for u in np.arange(u0+.05*r, u1-.1, .26):
            w.prism([(u, v-.36+r*.17), (u+.2, v-.36+r*.17), (u+.2, v-.21+r*.17), (u, v-.21+r*.17)], 0, d, col)
    w.bar(u0, u1, v-.03, v+.05, 0, out, shade(col, .8))


def pointed(c, v, w, h, n=7):
    """Pointed arch, left to right, on (c ± w/2, v) with rise h."""
    half = [(c-w/2+w/2*(k/n), v+h*math.sin(math.pi/2*(k/n)**.8)) for k in range(n+1)]
    return half+[(2*c-u, y) for u, y in half[-2::-1]]


def arcade(w, posts, v0, spring, top, col, band, depth, pier=.3):
    """Wall over a row of arches between posts, both faces and the soffits; the posts are the caller's."""
    for a, b in zip(posts, posts[1:]):
        a, b = a+pier, b-pier
        c = (a+b)/2
        line = pointed(c, spring, b-a, min((b-a)*.52, top-spring-.25))
        for d, back in (0., False), (-depth, True):
            for p, q in zip(line, line[1:]):
                n = w.normal(c)*(-1 if back else 1)
                w.m.face([w.at(p[0], p[1], d), w.at(q[0], q[1], d), w.at(q[0], top, d), w.at(p[0], top, d)], col, (n[0], 0, n[1]))
        for k, (p, q) in enumerate(zip(line, line[1:])):
            e = np.subtract(w.at(c, spring-.3), w.at((p[0]+q[0])/2, (p[1]+q[1])/2))
            w.m.face([w.at(*p, 0), w.at(*q, 0), w.at(*q, -depth), w.at(*p, -depth)], band, e)
            o = [(c+(x-c)*(1+.6/(b-a)), y+(.3 if y > spring+.02 else 0)) for x, y in (p, q)]
            w.prism([p, q, o[1], o[0]], 0, .035, band if k % 2 else shade(band, .85))
    for u in posts:
        for d, s in (0., 1), (-depth, -1):
            n = w.normal(u)*s
            a, b = max(0, u-pier), min(w.L, u+pier)
            w.m.face([w.at(a, spring, d), w.at(b, spring, d), w.at(b, top, d), w.at(a, top, d)], col, (n[0], 0, n[1]))


def tiled(m, a, b, c, d, rng, col=TILE):
    """One plane of clay tiles from the eaves a-b up to d-c, with its cover tiles; any trapezium."""
    a, b, c, d = (np.array(p, float) for p in (a, b, c, d))
    for k in range(6):
        p, q = k/6, (k+1)/6
        m.face([a+(d-a)*p, b+(c-b)*p, b+(c-b)*q, a+(d-a)*q], shade(col, rng.uniform(.92, 1.06)), (0, 1, 0))
    e = (b-a)/np.linalg.norm(b-a)
    up = (d-a)-((d-a)@e)*e
    if np.linalg.norm(up) < .3:
        return
    L, s0, s1 = float(np.linalg.norm(b-a)), float((d-a)@e), float((c-a)@e)
    n = max(1, int(L/.34))
    for k in range(n):
        u = (k+.5)*L/n
        f = min(1., u/s0 if s0 > .01 and u < s0 else 1., (L-u)/(L-s1) if L-s1 > .01 and u > s1 else 1.)
        lo, hi, t = a+e*u, a+e*u+up*f, shade(col, rng.uniform(.82, 1.1))
        for s in (-1, 1):
            m.face([lo+e*s*.085+(0, .004, 0), lo+(0, .085, 0), hi+(0, .085, 0), hi+e*s*.085+(0, .004, 0)], t, (e[0]*s, .8, e[2]*s))


def bars(w, h, d, col=IRON):
    for x in np.arange(h[0]-h[2]/2+.14, h[0]+h[2]/2, .17):
        w.bar(x-.012, x+.012, h[1], h[1]+h[3], d, d+.024, col, ends=False)
    for v in np.arange(h[1]+.2, h[1]+h[3], .3):
        w.bar(h[0]-h[2]/2, h[0]+h[2]/2, v-.01, v+.01, d+.02, d+.035, col, ends=False)


def leaf(w, c, v0, v1, wd, d, col=DOOR, panels=4):
    """Double door of carved panels."""
    w.quad(c-wd/2, c+wd/2, v0, v1, d, col)
    for s in (-1, 1):
        x = c+s*wd/4
        for k in range(panels):
            a, b = v0+(v1-v0)*(k+.12)/panels, v0+(v1-v0)*(k+.88)/panels
            w.bar(x-wd*.19, x+wd*.19, a, b, d, d+.03, shade(col, 1.22))
            w.bar(x-wd*.13, x+wd*.13, a+.1, b-.1, d+.03, d+.045, shade(col, .8))
    w.bar(c-.03, c+.03, v0, v1, d, d+.05, shade(col, .7))


# ---------------------------------------------------------------- the hans

def han(name, title, corners, gates, plaster=None, seed=1, fountain=True, rooms=5.4, walk=3.1, high=(4.1, 3.7)):
    """Two storeys round a court: outer walls, rooms, and in front of them stone piers with arches and a gallery."""
    f, rng = Frame(*corners[:3]), random.Random(seed)
    at = sh.Point(np.mean(corners, 0))                       # its outline on the map is a relation: ring() knows ways only
    m = start(min((b["ring"] for b in river.W.buildings if b["area"] > 900), key=lambda r: sh.Polygon(r).centroid.distance(at)))
    S, T, mid = f.S, f.T, (f.S/2, f.T/2)
    lo, hi = feet(m, [f(s, t) for s in np.linspace(-1, S+1, 7) for t in np.linspace(-1, T+1, 7)])
    G = hi+high[0]                                           # floor of the gallery
    H = G+high[1]
    gate = {side: at for side, at in gates}                  # side 0 front, 1, 2 back, 3; metres along that side from its first corner
    C = [(0, 0), (S, 0), (S, T), (0, T)]
    inset = lambda d: [(d, d), (S-d, d), (S-d, T-d), (d, T-d)]
    wide = 3.4
    for i in range(4):                                       # outer walls
        w = f.wall(m, C[i], C[(i+1) % 4], mid)
        g = feet(m, [w.at(u, 0, .5)[::2] for u in np.linspace(0, w.L, 6)])
        holes = [(u, G+1.1, .7, .95, False) for u in np.arange(2.4, w.L-1.8, 3.5) if not (i in gate and abs(u-gate[i]) < 3.2)]
        door = [(gate[i], g[0]-.5, wide, 4.6+hi-g[0], True)] if i in gate else []
        if plaster:
            w.wall(lo-.5, H, holes+door, plaster, depth=.5)
            w.bar(0, (gate[i]-wide/2) if door else w.L, lo-.5, g[1]+.6, 0, .05, STONE)
            if door:
                w.bar(gate[i]+wide/2, w.L, lo-.5, g[1]+.6, 0, .05, STONE)
        else:
            masonry(w, 0, w.L, lo-.5, H, seed*7+i, holes+door)
        for h in holes:
            w.quad(h[0]-h[2]/2, h[0]+h[2]/2, h[1], h[1]+h[3], -.4, (36, 40, 44), mat=2, light=m.pane())
            bars(w, h, -.2)
            w.surround(h, ASHLAR, .16, .05, sill=False)
        if door:                                             # portal of cut stone that stands before the wall
            w.archivolt(door[0], ASHLAR, .45, .12, base=.02)
            for s in (-1, 1):
                u = gate[i]+s*(wide/2+.25)
                w.bar(u-.25, u+.25, lo-.5, door[0][1]+door[0][3]-wide/2, 0, .16, ASHLAR)
                x = gate[i]+s*(wide/2-.06)                   # leaves of the gate, open against the passage
                a, b = w.at(x, 0, -.55), w.at(x, 0, -2.2)
                n = np.array(w.at(gate[i], 0))-np.array(w.at(x, 0))
                m.face([(a[0], g[0], a[2]), (b[0], g[0], b[2]), (b[0], hi+3.1, b[2]), (a[0], hi+3.1, a[2])], shade(WOOD[1], .9), n)
                m.face([(a[0], g[0], a[2]), (b[0], g[0], b[2]), (b[0], hi+3.1, b[2]), (a[0], hi+3.1, a[2])], shade(WOOD[1], .8), -n)
        teeth(w, H)
    I, J = inset(rooms), inset(rooms+walk)                   # fronts of the rooms, line of the piers
    out = (S/2, -1e3), (1e4, T/2), (S/2, 1e4), (-1e3, T/2)
    for i in range(4):
        w = f.wall(m, I[i], I[(i+1) % 4], out[i])            # faces the court
        g = feet(m, [w.at(u, 0, .5)[::2] for u in np.linspace(0, w.L, 5)])
        at = gate.get(i)
        at = None if at is None else at-rooms
        n = max(3, round((w.L-2)/3.5))
        us = [1+(k+.5)*(w.L-2)/n for k in range(n)]
        free = [u for u in us if at is None or abs(u-at) > wide/2+.75]
        for v0, v1, y in ((lo-.5, G-.3, hi+.12), (G, H, G+.05)):
            base = free if v0 < G-1 else us
            doors = [(u, y, 1.05, 2.15, True) for u in base[::2]]
            wins = [(u, y+.95, .95, 1.25, True) for u in base[1::2]]
            way = [(at, lo-.5, wide, 4.3+hi-lo, True)] if at is not None and v0 < G-1 else []
            w.wall(v0, v1, doors+wins+way, plaster or LIME, depth=.35)
            if not plaster:
                bricks(w, v0, v1, doors+wins+way, rng)
            for h in doors:
                w.quad(h[0]-h[2]/2, h[0]+h[2]/2, h[1], h[1]+h[3], -.3, WOOD[1])
                for x in np.linspace(h[0]-.36, h[0]+.36, 4):
                    w.bar(x-.09, x+.09, h[1]+.05, h[1]+1.6, -.3, -.27, shade(WOOD[1], 1.15), ends=False)
            for h in wins:
                w.quad(h[0]-h[2]/2, h[0]+h[2]/2, h[1], h[1]+h[3], -.3, (38, 44, 50), mat=2, light=m.pane())
                bars(w, h, -.12)
            for h in doors+wins+way:
                w.archivolt(h, BRICK, .22, .03, key=False)
        p = f.wall(m, J[i], J[(i+1) % 4], out[i])            # piers and arches
        k = max(3, round(p.L/3.7))
        posts = [j*p.L/k for j in range(k+1)]
        if at is not None:                                   # an arch stands in front of the passage
            a = at-walk
            shift = a-(posts[min(range(k), key=lambda j: abs((posts[j]+posts[j+1])/2-a))]+p.L/k/2)
            posts = [0, *(u+shift for u in posts[1:-1]), p.L]
        for j, u in enumerate(posts[:-1]):                   # (the corner belongs to the next side)
            x, _, z = p.at(u, 0, 0 if j else 0)
            yaw = math.atan2(*p.normal(0)[::-1])
            y = float(bazaar.terrain([(x, z)])[0])-m.base
            c = p.at(max(u, .0), 0, -.3 if j else -.0)
            m.block(c[0], y-.4, c[2], .78, .75, .78, shade(ASHLAR, .92), yaw=yaw)
            m.block(c[0], y+.35, c[2], .6, hi+1.95-y, .6, ASHLAR, yaw=yaw)
            m.block(c[0], hi+2.22, c[2], .76, .16, .76, shade(ASHLAR, .94), yaw=yaw)
            m.block(c[0], G+.1, c[2], .54, 1.75, .54, ASHLAR, yaw=yaw)
            m.block(c[0], G+1.8, c[2], .7, .14, .7, shade(ASHLAR, .94), yaw=yaw)
        arcade(p, posts, 0, hi+2.38, G-.12, LIME, BRICK, .6)
        arcade(p, posts, 0, G+1.94, H+.1, LIME, BRICK, .55)
        for a, b in zip(posts, posts[1:]):                   # parapet of the gallery, tie beams
            p.bar(a+.2, b-.2, G+.1, G+.85, -.42, -.2, ASHLAR)
            p.quad(a+.2, b-.2, G+.1, G+.85, -.42, shade(ASHLAR, .9))
            p.bar(a+.2, b-.2, G+.85, G+.97, -.5, -.12, shade(ASHLAR, 1.05))
            for v in (hi+2.32, G+1.88):
                m.pipe(p.at(a, v, -.3), p.at(b, v, -.3), .05, .05, WOOD[0], n=4)
        p.bar(0, p.L, G-.12, G+.1, -.6, .16, shade(ASHLAR, .95))
    ringed = sh.Polygon([f(*p) for p in I], [[f(*p) for p in J]])
    for g in sh.constrained_delaunay_triangles(ringed).geoms:            # floor of the gallery, ceilings
        t = [(x, z) for x, z in g.exterior.coords[:3]]
        m.face([(x, G, z) for x, z in t], (150, 122, 92), (0, 1, 0))
        m.face([(x, G-.3, z) for x, z in t], (188, 172, 146), (0, -1, 0))
        m.face([(x, H, z) for x, z in t], (118, 84, 56), (0, -1, 0))
    for i in gate:                                           # the passage between the gate and the court
        w = f.wall(m, C[i], C[(i+1) % 4], mid)
        for s in (-1, 1):
            u = gate[i]+s*wide/2
            a, b = np.array(w.at(u, 0, 0)), np.array(w.at(u, 0, -rooms))
            side = Wall(m, a[::2], b[::2], np.array(w.at(gate[i], 0, -rooms/2))[::2])
            masonry(side, 0, side.L, lo-.5, hi+4.1, seed*31+i*2+s)
            side.bar(.9, side.L-.4, lo-.5, hi+.5, 0, .42, ASHLAR)        # stone bench
        line = [(gate[i]-wide/2+wide*k/8, hi+4.1-1.4*(1-math.sin(math.pi*k/8))) for k in range(9)]
        for (u0, v0), (u1, v1) in zip(line, line[1:]):
            m.face([w.at(u0, v0, 0), w.at(u1, v1, 0), w.at(u1, v1, -rooms), w.at(u0, v0, -rooms)], BRICK, (0, -1, 0))
    e, r, y = .55, (rooms+walk)/2, H+.05                     # one saddle of tiles all round
    O, R, N = inset(-e), inset(r), inset(rooms+walk+.45)
    peak = y+r*.42
    for i in range(4):
        j = (i+1) % 4
        P = lambda q, v: (lambda x: (x[0], v, x[1]))(f(*q))
        tiled(m, P(O[i], y), P(O[j], y), P(R[j], peak), P(R[i], peak), rng)
        tiled(m, P(N[i], y), P(N[j], y), P(R[j], peak), P(R[i], peak), rng)
        for q0, q1, a, b in ((O[i], O[j], C[i], C[j]), (N[i], N[j], J[i], J[j])):
            m.face([P(q0, y-.03), P(q1, y-.03), P(b, y-.03), P(a, y-.03)], shade(WOOD[1], 1.2), (0, -1, 0))
        n = round((R[j][0]-R[i][0]+R[j][1]-R[i][1]).__abs__()/3.4)
        for k in range(n):                                   # a chimney over every room
            t = (k+.5)/n
            s = tuple(np.array(I[i])*(1-t)+np.array(I[j])*t+(np.array(R[i])-np.array(I[i]))*.9)
            x, z = f(*s)
            m.block(x, peak-.9, z, .62, 1.9, .5, BRICK, yaw=math.atan2(f.s[1], f.s[0]))
            m.block(x, peak+1., z, .78, .1, .66, STONE, yaw=math.atan2(f.s[1], f.s[0]))
            m.block(x, peak+1.1, z, .5, .3, .38, shade(BRICK, .75), yaw=math.atan2(f.s[1], f.s[0]))
    court(m, f, J, gate, rooms, rng, fountain)
    return m, f, gate, I, wide, name, title


def bricks(w, v0, v1, holes, rng):
    """Thin courses of brick and dabs of stone that give the plain wall behind a gallery its grain."""
    for v in np.arange(v0+.7, v1-.2, .62):
        x = 0.
        for a, b in [*sorted((c-q/2-.24, c+q/2+.24) for c, lo, q, h, _ in holes if lo-.1 < v+.12 and v < lo+h+.26), (w.L, w.L)]:
            if a-x > .1:
                w.quad(x, a, v, v+.05, .012, BRICK)
                w.quad(x, a, v+.09, v+.14, .012, shade(BRICK, .9))
                for u in np.arange(x+.2, a-.6, 1.1):
                    w.quad(u, u+rng.uniform(.3, .55), v+.24, v+.5, .012, shade(LIME, rng.uniform(.82, 1.08)))
            x = max(x, b)


def court(m, f, J, gate, rooms, rng, fountain):
    """Grass, flagged ways from the gates and a round basin."""
    yard = sh.Polygon([f(*p) for p in J])
    S, T = f.S, f.T
    c = f(S/2, T/2)
    ends = {0: lambda a: (a, 0), 1: lambda a: (S, a), 2: lambda a: (S-a, T), 3: lambda a: (0, T-a)}
    ways = sh.union_all([sh.LineString([f(*ends[i](a)), f(*(lambda p: (p[0] if i in (0, 2) else S/2, p[1] if i in (1, 3) else T/2))(ends[i](a))), c]).buffer(1.5) for i, a in gate.items()])
    hold = m.base+m.y
    core.W = river.W
    floor = sh.Polygon([f(-0.2, -.2), f(S+.2, -.2), f(S+.2, T+.2), f(-.2, T+.2)])
    gallery = floor-yard.buffer(-.02)
    core.floor(m, sh.union_all([gallery, ways]), (176, 166, 146), lift=.06)
    core.floor(m, yard-ways-sh.Point(c).buffer(2.1), (96, 124, 70), lift=.045)
    if fountain:
        y = float(bazaar.terrain([c])[0])-hold
        x, z = c
        m.turned(x, z, [(2.1, y-.2), (2.1, y+.55), (1.8, y+.6), (1.75, y+.25)], ASHLAR, n=20, cap_bot=False, cap_top=False)
        m.turned(x, z, [(1.8, y+.4), (.02, y+.41)], (74, 104, 98), n=20, mat=2, cap_bot=False)
        m.turned(x, z, [(.28, y), (.16, y+.4), (.16, y+.9), (.62, y+1.05), (.66, y+1.15), (.1, y+1.1)], ASHLAR, n=12, cap_bot=False)


def close(m, f, gate, I, wide, name, title, **extra):
    """The rooms are the building; court, galleries and passages stay open."""
    S, T = f.S, f.T
    block = sh.Polygon([f(0, 0), f(S, 0), f(S, T), f(0, T)], [[f(*p) for p in I]])
    ends = {0: ((0, 0), (S, 0)), 1: ((S, 0), (S, T)), 2: ((S, T), (0, T)), 3: ((0, T), (0, 0))}
    for i, a in gate.items():
        w = f.wall(m, *ends[i], (S/2, T/2))
        p, q = w.at(a, 0, 1)[::2], w.at(a, 0, -(abs(I[0][0])+.5))[::2]
        block = block-sh.LineString([p, q]).buffer(wide/2, cap_style="flat")
    parts = sorted(sh.get_parts(block), key=lambda g: -g.area)
    m.write(name, title, noSkirt=True, walls=[[round(v, 2) for v in p] for p in parts[0].exterior.coords[:-1]], **extra)


def suli():
    close(*han("osm_rel_Suli_An", "Сули ан", [(779.6, -474.4), (800.4, -510.1), (834.4, -491.0), (814.6, -455.4)], [(0, 20.5), (2, 20.5)], seed=3, rooms=5.6)[:7])


def kursumli():
    close(*han("osm_rel_Kursumli_An", "Куршумли ан", [(768., -621.4), (726.8, -621.4), (725., -663.), (765.4, -663.)], [(0, 20.6)], seed=5, rooms=6.4, walk=3.4, high=(4.5, 4.1))[:7])


def kapan():
    close(*han("osm_rel_Kapan_An", "Капан ан", [(705.6, -297.), (739.2, -287.8), (749.3, -325.), (716., -334.)], [(0, 19.), (2, 17.4)], seed=9, plaster=WHITE, rooms=4.8, walk=2.8)[:7])


# ---------------------------------------------------------------- hammam and bezisten

def cifte():
    """Two baths side by side under thirteen domes of lead, rough stone with brick, teeth under the eaves."""
    q = ring(180363121)
    m = start(q)
    core.W = river.W
    lo, hi = feet(m, q)
    f = Frame(q[0], q[1], q[2])                              # s runs along the straight south-west side
    P = sh.Polygon(q)
    L, B = f.S, f.T
    top = hi+5.4
    n = len(q)
    for i in range(n):
        a, b = np.array(q[i]), np.array(q[(i+1) % n])
        c = np.array(P.representative_point().coords[0])
        o = np.array([(b-a)[1], -(b-a)[0]])/np.hypot(*(b-a))
        w = Wall(m, a, b, (a+b)/2+(o if not P.contains(sh.Point((a+b)/2+o*.1)) else -o))
        g = feet(m, [w.at(u, 0, .4)[::2] for u in np.linspace(0, w.L, 5)])
        holes = [(u, top-1.9, .6, 1., False) for u in np.arange(4.5, w.L-3, 8.)]
        doors = []
        if w.L > 17:
            doors = [(w.L*k, g[0]-.4, 1.1, 2.9+g[1]-g[0], True) for k in ((.2, .72) if w.L > 40 else (.5,))]
        masonry(w, 0, w.L, lo-.5, top, 100+i, holes+doors)
        for h in holes:
            w.quad(h[0]-h[2]/2, h[0]+h[2]/2, h[1], h[1]+h[3], -.45, (36, 40, 44), mat=2, light=m.pane())
            bars(w, h, -.2)
        for h in doors:
            leaf(w, h[0], h[1], h[1]+h[3]-.02, h[2], -.45, (48, 46, 46))
            for s in (-1, 1):
                w.bar(h[0]+s*.78-.22, h[0]+s*.78+.22, h[1], h[1]+h[3]-.55, 0, .14, (196, 192, 184))
            w.archivolt(h, (196, 192, 184), .4, .12, base=.02)
        teeth(w, top)
        w.bar(-.1, w.L+.1, top+.05, top+.16, -.3, .45, LEAD)
        for h in doors[:1] if w.L > 40 else ():              # old basins along the wall
            for k in range(5):
                x, _, z = w.at(h[0]+2.4+k*2.3, 0, .55)
                y = float(bazaar.terrain([(x, z)])[0])-m.base
                m.block(x, y-.05, z, .95, .55, .6, (206, 202, 190), yaw=math.atan2(w.t[1], w.t[0]))
                m.block(x, y+.5, z, .74, .012, .4, (120, 116, 104), yaw=math.atan2(w.t[1], w.t[0]))
    for t in sh.constrained_delaunay_triangles(P).geoms:
        m.face([(x, top+.16, z) for x, z in t.exterior.coords[:3]], LEAD, (0, 1, 0))
    # two great halls for undressing at the south end, warm rooms down to the north
    long = [(9.5, 6.9, 5.4, 4.3, 2.1, 36), (22.5, 8.8, 5.3, 4.2, 2.1, 36), (33.4, 4.6, 2.9, 2.1, 1., 20), (33.4, 12.6, 2.9, 2.1, 1., 20),
            (40.6, 4.6, 2.9, 2.1, 1., 20), (40.6, 12.6, 2.9, 2.1, 1., 20), (47.6, 4.6, 2.5, 1.7, .8, 20), (47.6, 12., 2.5, 1.7, .8, 20),
            (54.2, 4.4, 2.4, 1.6, .8, 20), (54.2, 10.8, 2.4, 1.6, .8, 20), (60.6, 4., 2.2, 1.5, .8, 20), (60.6, 10., 2.2, 1.5, .8, 20)]
    for s, t, r, rise, drum, ribs in long:
        x, z = f(L-s, t)
        room = P.exterior.distance(sh.Point(x, z)) if P.contains(sh.Point(x, z)) else 0
        r = min(r, (room-.25)/1.16)
        if r > 1.3:
            lead_dome(m, x, z, top+.2, r, rise*r/max(r, 2.2) if r < 2.2 else rise, drum, ribs, knobs=8 if r > 2.4 and r < 4 else 0, seed=int(s*3+t))
    m.write("osm_180363121_Cifte_Amam", "Чифте амам", noSkirt=True)


def bezisten():
    """The covered market as rebuilt in 1899: white fronts with arched windows and dark iron shutters round a lane, gates of cut stone at both ends."""
    q = ring(1559868985)
    m = start(q)
    core.W = river.W
    lo, hi = feet(m, q)
    rng = random.Random(7)
    f = Frame(q[1], q[2], q[3])                              # front: the narrow end
    S, T = f.S, f.T
    top, half = hi+4.3, 1.55                                 # eaves, half the width of the lane
    c = S/2
    for sign in (-1, 1):
        a, b = c+sign*half, S if sign > 0 else 0
        inner = f.wall(m, (a, 0), (a, T), (b, T/2))
        outer = f.wall(m, (b, 0), (b, T), (a, T/2))
        n = max(3, round(T/3.2))
        us = [(k+.5)*T/n for k in range(n)]
        holes = [(u, hi+(.1 if k % 3 == 1 else 1.05), 1.0 if k % 3 == 1 else 1.15, 2.45 if k % 3 == 1 else 2., True) for k, u in enumerate(us)]
        inner.wall(lo-.5, top, holes, WHITE, depth=.25)
        inner.bar(0, T, lo-.5, hi+.3, 0, .05, (96, 72, 62))
        for k, h in enumerate(holes):
            if k % 3 == 1:
                inner.quad(h[0]-h[2]/2, h[0]+h[2]/2, h[1], h[1]+h[3], -.22, (62, 44, 36))
                leaf(inner, h[0], h[1], h[1]+h[3]-.4, h[2]-.04, -.2, (74, 52, 42), 3)
            else:
                inner.window(h, .2, cols=3, rows=(.33, .66), frame=(62, 44, 36))
                bars(inner, h, -.05, (58, 46, 42))
                for s in (-1, 1):                            # iron leaf folded back on the wall
                    u = h[0]+s*(h[2]*.5+.3)
                    inner.bar(u-.27, u+.27, h[1], h[1]+h[3]-.35, .02, .06, (56, 46, 44))
        outer.wall(lo-.5, top, [], shade(WHITE, .96))
        inner.cornice(top-.5, [(.12, .06), (.14, .16), (.12, .28), (.14, .4)], WHITE)
        for e in (0, T):
            w = f.wall(m, (a, e), (b, e), (c, T/2))
            w.quad(0, w.L, lo-.5, top, 0, WHITE)
        y = top+.05
        P = lambda s, t, v: (lambda x: (x[0], v, x[1]))(f(s, t))
        r = (a+b)/2
        rise = y+abs(b-a)/2*.5
        tiled(m, P(a-sign*.4, -.2, y), P(a-sign*.4, T+.2, y), P(r, T+.2, rise), P(r, -.2, rise), rng)
        tiled(m, P(b, -.2, y), P(b, T+.2, y), P(r, T+.2, rise), P(r, -.2, rise), rng)
        for e in (0, T):
            w = f.wall(m, (a, e), (b, e), (c, T/2))
            m.face([w.at(0, y-.05), w.at(w.L, y-.05), w.at(w.L/2, rise-.02)], WHITE, (w.n[0], 0, w.n[1]))
    for e in (0., T):                                        # gates
        for face in (-1, 1):
            t = e+face*.35
            w = Wall(m, f(c-half-.5, t), f(c+half+.5, t), np.array(f(c, t+face)))
            g = feet(m, [f(c, t)])[0]
            h = (w.L/2, g-.4, 2.5, 3.75, True)
            w.wall(g-.4, hi+5.1, [h], (176, 120, 96) if face*(e-T/2) > 0 else WHITE, depth=.35)
            w.archivolt(h, ASHLAR, .36, .08)
            for s in (-1, 1):
                u = w.L/2+s*1.43
                w.bar(u-.18, u+.18, g-.4, g+2.1, 0, .1, ASHLAR)
                w.bar(u-.26, u+.26, g+2.1, g+2.28, 0, .16, ASHLAR)
            w.cornice(hi+4.7, [(.14, .1), (.12, .25), (.14, .34)], WHITE)
            w.prism([(-.1, hi+5.1), (w.L+.1, hi+5.1), (w.L/2, hi+5.95)], -.35, .3, WHITE)
        for s in (-1, 1):
            p = Wall(m, f(c+s*(half+.5), e-.35), f(c+s*(half+.5), e+.35), np.array(f(c+s*(half+1), e)))
            p.quad(0, p.L, lo-.4, hi+5.1, 0, WHITE)
    lane = sh.Polygon([f(c-half, -.4), f(c+half, -.4), f(c+half, T+.4), f(c-half, T+.4)])
    core.floor(m, lane, (150, 146, 134), lift=.06)
    sides = [sh.Polygon([f(0, 0), f(c-half, 0), f(c-half, T), f(0, T)]), sh.Polygon([f(c+half, 0), f(S, 0), f(S, T), f(c+half, T)])]
    link = sh.Polygon([f(c-half-.1, T/2-.01), f(c+half+.1, T/2-.01), f(c+half+.1, T/2+.01), f(c-half-.1, T/2+.01)])
    body = sh.union_all(sides)
    m.write("osm_1559868985_Bezisten", "Безистен", noSkirt=True, walls=[[round(v, 2) for v in p] for p in sides[0].exterior.coords[:-1]])


# ---------------------------------------------------------------- mosques

def minaret(m, x, z, foot, col, base, gallery, tip, r=1.25, cap=LEAD, body=None):
    """Polygonal foot, slender round shaft with flat flutes, stalactites under the gallery, a lead cone and its crescent."""
    n = 16
    m.turned(x, z, [(r*1.55, foot), (r*1.55, foot+base), (r, foot+base+1.6)], body or col, n=8, smooth=False, cap_bot=False, cap_top=False)
    y = foot+base+1.6
    m.turned(x, z, [(r*1.08, y), (r*1.08, y+.25), (r, y+.3), (r*.93, foot+gallery-1.7)], col, n=n, smooth=False, cap_bot=False, cap_top=False)
    v = foot+gallery-1.7
    for k in range(4):                                       # stalactites
        a, b = r*(.95+.2*k), r*(1.13+.2*k)
        m.turned(x, z, [(a, v+k*.42), (b, v+k*.42+.3), (b, v+k*.42+.42)], shade(col, .96), n=n, smooth=False, cap_bot=False, cap_top=False)
        for j in range(n):
            t = math.tau*(j+.5*(k % 2))/n
            m.block(x+math.cos(t)*b*.98, v+k*.42+.02, z+math.sin(t)*b*.98, .16, .3, .16, shade(col, .88), yaw=t)
    g, R = foot+gallery, r*1.78
    m.turned(x, z, [(R, g-.05), (R, g+.12), (r*.8, g+.12)], col, n=n, smooth=False, cap_bot=False, cap_top=False)
    for j in range(n):                                       # pierced slabs of the parapet
        a0, a1 = math.tau*j/n, math.tau*(j+1)/n
        w = Wall(m, (x+R*math.cos(a0), z+R*math.sin(a0)), (x+R*math.cos(a1), z+R*math.sin(a1)), (x+2*R*math.cos((a0+a1)/2), z+2*R*math.sin((a0+a1)/2)))
        w.bar(0, w.L, g+.1, g+.3, -.08, .02, col)
        w.bar(0, w.L, g+.95, g+1.1, -.1, .05, col)
        for u in np.linspace(.08, w.L-.08, 4):
            w.bar(u-.04, u+.04, g+.3, g+.95, -.06, 0, col)
    s = foot+gallery
    m.turned(x, z, [(r*.78, s+.1), (r*.74, foot+tip-6.6), (r*.95, foot+tip-6.5), (r*.95, foot+tip-6.3)], col, n=n, smooth=False, cap_bot=False)
    m.turned(x, z, [(r*1.05, foot+tip-6.35), (r*.5, foot+tip-3.2), (.06, foot+tip-.6)], cap, n=n, smooth=False, cap_bot=False)
    m.turned(x, z, [(.05, foot+tip-.7), (.16, foot+tip-.45), (.05, foot+tip-.2), (.1, foot+tip-.05), (.03, foot+tip+.15), (.03, foot+tip+.4)], (186, 160, 84), n=8, mat=1)
    for k in range(10):                                      # crescent
        a, b = math.radians(-60+30*k+0), math.radians(-60+30*(k+1))
        if k < 10:
            m.pipe((x+.2*math.sin(a), foot+tip+.62-.2*math.cos(a), z), (x+.2*math.sin(b), foot+tip+.62-.2*math.cos(b), z), .025, .025, (186, 160, 84), n=4, mat=1)
    x0 = x+r*.8
    m.block(x0, s+.15, z, .12, 1.7, .62, WOOD[0])


def dome(m, x, z, y, r, rise, col=LEAD, ribs=32, n=40):
    line = [(r*math.cos(t), y+rise*math.sin(t)) for t in np.linspace(0, math.pi/2-.04, 9)]
    m.turned(x, z, [(r+.22, y-.1), (r+.2, y+.04), *line], col, n=n, cap_bot=False)
    for k in range(ribs):
        a = math.tau*k/ribs
        o, t = np.array((math.cos(a), math.sin(a))), np.array((-math.sin(a), math.cos(a)))*.035
        for (r0, y0), (r1, y1) in zip(line[:-2], line[1:-1]):
            p, q = np.array((x, z))+o*(r0+.03), np.array((x, z))+o*(r1+.03)
            m.face([((p-t)[0], y0+.02, (p-t)[1]), ((p+t)[0], y0+.02, (p+t)[1]), ((q+t)[0], y1+.03, (q+t)[1]), ((q-t)[0], y1+.03, (q-t)[1])], shade(col, 1.2), (o[0], 1, o[1]))
    m.turned(x, z, [(.12, y+rise-.05), (.22, y+rise+.2), (.07, y+rise+.45), (.16, y+rise+.65), (.04, y+rise+.85), (.03, y+rise+1.5)], (186, 160, 84), n=8, mat=1)


def drum(m, x, z, y, r, h, col, sides=8, windows=True, seed=1, yaw=0., stones=True):
    for k in range(sides):
        a, b = yaw+math.tau*(k-.5)/sides, yaw+math.tau*(k+.5)/sides
        w = Wall(m, (x+r*math.cos(a), z+r*math.sin(a)), (x+r*math.cos(b), z+r*math.sin(b)), (x+2*r*math.cos((a+b)/2), z+2*r*math.sin((a+b)/2)))
        hs = [(w.L/2, y+h*.25, min(.9, w.L*.35), h*.58, True)] if windows else []
        if stones:
            masonry(w, 0, w.L, y-.3, y+h, seed*17+k, hs)
        else:
            w.wall(y-.3, y+h, hs, col, depth=.3)
        for q in hs:
            w.window(q, .3, cols=2, rows=(.5,), frame=WHITE)
            w.archivolt(q, ASHLAR, .14, .05, key=False)
        teeth(w, y+h, out=.28)
        w.bar(-.1, w.L+.1, y+h+.05, y+h+.16, -.2, .4, LEAD)


def porch(m, f, s0, s1, depth, foot, spring, top, col, n, floor, lead=True, t0=0.):
    """Open porch on marble columns in front of a mosque (t from -depth to 0), small domes over its bays."""
    xs = np.linspace(s0+.35, s1-.35, n+1)
    front = f.wall(m, (s0, t0-depth), (s1, t0-depth), (s0, t0))
    for s in xs:
        x, z = f(s, t0-depth+.35)
        y = float(bazaar.terrain([(x, z)])[0])-m.base
        yaw = math.atan2(f.s[1], f.s[0])
        m.block(x, min(y, foot)-.3, z, 1., foot+.25-min(y, foot)+.3, 1., MARBLE, yaw=yaw)
        m.turned(x, z, [(.42, foot+.25), (.42, foot+.4), (.33, foot+.5), (.29, spring-.55), (.33, spring-.5), (.52, spring-.12)], MARBLE, n=14, cap_bot=False)
        m.block(x, spring-.12, z, 1.02, .14, 1.02, MARBLE, yaw=yaw)
    arcade(front, [float(s-s0) for s in xs], 0, spring, top, col, shade(col, .9), .7, pier=.36)
    for s, side in ((s0, -1), (s1, 1)):
        w = f.wall(m, (s, t0-depth), (s, t0), (s-side*5, t0-depth/2))
        arcade(w, [.35, w.L], 0, spring, top, col, shade(col, .9), .7, pier=.36)
        w.bar(0, w.L, top, top+.14, -.2, .25, LEAD)
    front.bar(0, front.L, top, top+.14, -.2, .25, LEAD)
    P = sh.Polygon([f(s0, t0-depth), f(s1, t0-depth), f(s1, t0), f(s0, t0)])
    for t in sh.constrained_delaunay_triangles(P).geoms:
        c = t.exterior.coords[:3]
        m.face([(x, top-.05, z) for x, z in c], WHITE, (0, -1, 0))
        m.face([(x, top+.12, z) for x, z in c], LEAD, (0, 1, 0))
        m.face([(x, foot, z) for x, z in c], MARBLE, (0, 1, 0))
    for w in (front, f.wall(m, (s0, t0-depth), (s0, t0), (s1, t0)), f.wall(m, (s1, t0-depth), (s1, t0), (s0, t0))):
        g = feet(m, [w.at(u, 0, .4)[::2] for u in (0, w.L/2, w.L)])
        w.quad(0, w.L, g[0]-.4, foot, 0, shade(MARBLE, .9))
    g = feet(m, [f((s0+s1)/2, t0-depth-.9)])[0]              # steps in the middle bay
    k = max(1, math.ceil((foot-g)/.17))
    a = (s1-s0)/2
    for i in range(k):
        front.bar(a-1.6, a+1.6, g-.4, g+(foot-g)*(i+1)/k-(foot-g)/k*0-(.0 if i < k-1 else .005), 0, .32*(k-i), MARBLE)
    if lead:
        r = min((s1-s0)/n, depth)*.42
        for a, b in zip(xs, xs[1:]):
            x, z = f((a+b)/2, t0-depth/2)
            m.turned(x, z, [(r*1.12, top+.1), (r*1.12, top+.6), (r, top+.7)], col, n=8, smooth=False, cap_bot=False)
            dome(m, x, z, top+.7, r, r*.62, ribs=16, n=24)


def grille(w, h, lit=True):
    """Window of a mosque: frame of cut stone, iron bars, the brick arch above."""
    w.quad(h[0]-h[2]/2, h[0]+h[2]/2, h[1], h[1]+h[3], -.4, (34, 38, 44), mat=2, light=w.m.pane())
    bars(w, h, -.16)
    w.surround(h, ASHLAR, .26, .05, sill=False)
    a = [(u, v) for u, v in pointed(h[0], h[1]+h[3]+.3, h[2]+.5, .55, 5)]
    for (u0, v0), (u1, v1) in zip(a, a[1:]):
        w.prism([(u0, v0), (u1, v1), (h[0]+(u1-h[0])*1.2, v1+.2), (h[0]+(u0-h[0])*1.2, v0+.2)], 0, .05, BRICK)


def quoins(w, v0, v1, col=ASHLAR):
    for k in range(int((v1-v0)/.45)):
        a = .75 if k % 2 else .45
        for u0, u1 in ((0, a), (w.L-a, w.L)):
            w.bar(u0, u1, v0+k*.45+.02, v0+k*.45+.43, 0, .06, col)


def mustafa():
    """Mustafa Pasha, 1492: cube of dressed stone, dome on an eight-sided drum, porch of three domes, a minaret of 42 m."""
    q = ring(172178304)
    m = start(q)
    f = Frame(q[0], q[3], q[2])                              # the porch looks north-west
    S, T = f.S, f.T
    lo, hi = feet(m, q)
    D, floor, top = 6.6, hi+.7, hi+10.6
    C = [(0, D), (S, D), (S, T), (0, T)]
    for i in range(4):
        w = f.wall(m, C[i], C[(i+1) % 4], (S/2, D+3))
        hs = [] if i == 0 else [(w.L*k, hi+1.7, 1.25, 1.9, False) for k in (.25, .75)]
        up = [(w.L*k, hi+6.1, 1.05, 1.9, True) for k in (.25, .5, .75)]
        door = [(w.L/2, floor, 1.9, 3.3, False)] if i == 0 else []
        ashlar(w, lo-.6, top, hs+up+door, (186, 142, 114) if i else MARBLE)
        for h in hs:
            grille(w, h)
        for h in up:
            w.quad(h[0]-h[2]/2, h[0]+h[2]/2, h[1], h[1]+h[3], -.4, (40, 46, 52), mat=2, light=m.pane())
            lattice(w, h)
            w.archivolt(h, ASHLAR, .18, .05, key=False)
        for h in door:                                       # portal with a crown of palmettes
            leaf(w, h[0], h[1], h[1]+h[3], h[2], -.38)
            for k in range(3):
                w.bar(h[0]-2.1+k*.28, h[0]-1.9+k*.28, floor, floor+5.7, 0, .3-k*.08, MARBLE)
                w.bar(h[0]+1.9-k*.28, h[0]+2.1-k*.28, floor, floor+5.7, 0, .3-k*.08, MARBLE)
            w.bar(h[0]-2.1, h[0]+2.1, floor+5.5, floor+5.8, 0, .32, MARBLE)
            a = pointed(h[0], floor+3.5, 2.4, 1.3)
            for (u0, v0), (u1, v1) in zip(a, a[1:]):
                w.prism([(u0, v0), (u1, v1), (h[0]+(u1-h[0])*1.16, v1+.18), (h[0]+(u0-h[0])*1.16, v0+.18)], 0, .14, shade(MARBLE, .92))
            w.bar(h[0]-.7, h[0]+.7, floor+3.6, floor+4.2, 0, .05, (170, 156, 120))
            for k in range(5):
                u = h[0]-1.6+k*.8
                w.prism([(u-.28, floor+5.8), (u+.28, floor+5.8), (u+.16, floor+6.15), (u, floor+6.4), (u-.16, floor+6.15)], 0, .16, MARBLE)
        w.cornice(top, [(.12, .1), (.12, .24), (.12, .4)], ASHLAR)
    mid = f(S/2, (D+T)/2)
    P = sh.Polygon([f(*c) for c in C])
    for t in sh.constrained_delaunay_triangles(P.buffer(.35, join_style="mitre")).geoms:
        m.face([(x, top+.37, z) for x, z in t.exterior.coords[:3]], LEAD, (0, 1, 0))
    R = min(S, T-D)/2
    yaw = math.atan2(f.s[1], f.s[0])
    drum(m, *mid, top+.4, R*1.0, 2.6, BRICK, seed=3, yaw=yaw)
    dome(m, *mid, top+3.2, R*.93, R*.62, ribs=48, n=48)
    porch(m, f, 0, S, D, floor, floor+3.6, floor+7.2, MARBLE, 3, floor, t0=D)
    x, z = f(-.2, D+1.5)
    minaret(m, x, z, hi, (206, 192, 166), 9.4, 31.5, 42., r=1.5, body=(200, 184, 158))
    m.write("osm_172178304_Mustafa_Pasha_Mosque", "Мустафа-пашина џамија", noSkirt=True, porch=[f(-.5, -.5), f(S+.5, -.5), f(S+.5, D-.02), f(-.5, D-.02)],
            hide=hidden(599, -520, 3.2))


def hidden(x, z, r):
    """The plain minaret the world builder set here goes."""
    return [{"ring": [[round(x+r*math.cos(a), 1), round(z+r*math.sin(a), 1)] for a in np.linspace(0, math.tau, 9)[:-1]], "above": -2.}]


def ashlar(w, v0, v1, holes, col, course=.52, seed=1):
    """Blocks of dressed stone with a band of brick every third course."""
    rng = random.Random(seed*1000+int(w.L*10))
    w.wall(v0, v1, holes, col, depth=.45)
    n = int((v1-v0)/course)
    for k in range(n):
        y = v0+k*course
        x = 0.
        for a, b in [*sorted((c-q/2-.2, c+q/2+.2) for c, lo, q, h, _ in holes if y+course > lo and y < lo+h), (w.L, w.L)]:
            u = x-(k % 2)*.4
            while u < a-.1:
                e = min(a, u+rng.uniform(.75, 1.15))
                s = max(u, x)
                if e-s > .12:
                    w.quad(s+.012, e-.012, y+.012, y+course-(.1 if k % 3 == 0 else .012), .018, shade(col, rng.uniform(.88, 1.12)))
                u = e
            if k % 3 == 0 and a-x > .05:
                w.quad(x, a, y+course-.085, y+course-.02, .02, BRICK)
            x = max(x, b)


def lattice(w, h, col=(214, 210, 198)):
    """Plaster grating with round holes, here as diagonal bars."""
    for s in (-1, 1):
        for k in np.arange(-1.2, 1.21, .24):
            a = h[0]+k*h[2]/1.2
            u0, v0, u1, v1 = a-s*h[3]/2, h[1], a+s*h[3]/2, h[1]+h[3]-h[2]*.3
            lim = (h[0]-h[2]/2+.04, h[0]+h[2]/2-.04)
            t = sorted(((lim[0]-u0)/(u1-u0), (lim[1]-u0)/(u1-u0)))
            t0, t1 = max(0, t[0]), min(1, t[1])
            if t1-t0 > .05:
                w.m.pipe(w.at(u0+(u1-u0)*t0, v0+(v1-v0)*t0, -.2), w.at(u0+(u1-u0)*t1, v0+(v1-v0)*t1, -.2), .022, .022, col, n=3)


def fountain(m, x, z, r, n, wood, stone=False):
    """Ablution fountain: a ring of posts under a low tent roof, benches round a basin."""
    y = float(np.max(bazaar.terrain([(x+r*math.cos(a), z+r*math.sin(a)) for a in np.linspace(0, 6, 8)])))-m.base
    low = float(np.min(bazaar.terrain([(x+r*math.cos(a), z+r*math.sin(a)) for a in np.linspace(0, 6, 8)])))-m.base
    m.turned(x, z, [(r+.3, low-.4), (r+.3, y+.12), (.02, y+.12)], (176, 170, 156), n=n, smooth=False, cap_bot=False)
    for k in range(n):
        a, b = math.tau*(k+.5)/n, math.tau*(k+1.5)/n
        p, q = (x+r*math.cos(a), z+r*math.sin(a)), (x+r*math.cos(b), z+r*math.sin(b))
        if stone:
            m.turned(p[0], p[1], [(.26, y+.1), (.26, y+.3), (.2, y+.4), (.19, y+2.3), (.3, y+2.5)], MARBLE, n=10, cap_bot=False)
            w = Wall(m, p, q, (np.array(p)+q)/2*2-np.array((x, z)))
            arcade(w, [0, w.L], 0, y+2.5, y+3.8, MARBLE, shade(MARBLE, .92), .35, pier=.14)
            if k != 1:
                w.bar(.1, w.L-.1, y+.12, y+.75, -.3, 0, MARBLE)
        else:
            m.block(p[0], y+.1, p[1], .16, 2.7, .16, wood, yaw=a)
            w = Wall(m, p, q, (np.array(p)+q)/2*2-np.array((x, z)))
            w.bar(0, w.L, y+2.6, y+2.8, -.08, .08, wood)
    e = y+(3.8 if stone else 2.8)
    m.turned(x, z, [(r+.7, e), (r+.7, e+.08), (r*.4, e+.9), (.1, e+1.25), (.05, e+1.8)], LEAD if stone else (96, 100, 98), n=n, smooth=False)
    m.turned(x, z, [(.95, y+.1), (.95, y+.95), (.8, y+1.), (.78, y+.8), (.02, y+.8)], MARBLE, n=n, smooth=False, cap_bot=False)
    for k in range(n):
        a = math.tau*k/n
        m.pipe((x+.95*math.cos(a), y+.75, z+.95*math.sin(a)), (x+1.12*math.cos(a), y+.7, z+1.12*math.sin(a)), .02, .02, (170, 150, 90), n=4, mat=1)
        m.block(x+1.55*math.cos(a), y+.1, z+1.55*math.sin(a), .34, .38, .34, MARBLE, yaw=a)


def railing(m, pts, h=1.15, stone=(182, 118, 78), gate=None):
    """Low wall of brown stone with posts and bent iron bars between them, along points on the ground."""
    for a, b in zip(pts, pts[1:]):
        a, b = np.array(a, float), np.array(b, float)
        L = np.hypot(*(b-a))
        n = max(1, round(L/2.8))
        t = (b-a)/L
        for k in range(n+1):
            p = a+(b-a)*k/n
            y = float(bazaar.terrain([p])[0])-m.base
            m.block(p[0], y-.3, p[1], .42, .3+h+.12, .42, stone, yaw=math.atan2(t[1], t[0]))
            m.block(p[0], y+h+.12, p[1], .54, .1, .54, (214, 196, 168), yaw=math.atan2(t[1], t[0]))
            if k == n or (gate is not None and np.hypot(*(p+(b-a)/n/2-gate)) < L/n/2+.01):
                continue
            q = a+(b-a)*(k+1)/n
            y1 = float(bazaar.terrain([q])[0])-m.base
            w = Wall(m, p, q, (p+q)/2+(-t[1], t[0]))
            for s in (-1, 1):
                m.face([w.at(.2, y-.3, s*.16), w.at(w.L-.2, y1-.3, s*.16), w.at(w.L-.2, y1+.42, s*.16), w.at(.2, y+.42, s*.16)], shade(stone, .95), (w.n[0]*s, 0, w.n[1]*s))
            m.face([w.at(.2, y+.42, -.2), w.at(w.L-.2, y1+.42, -.2), w.at(w.L-.2, y1+.42, .2), w.at(.2, y+.42, .2)], (214, 196, 168), (0, 1, 0))
            for r in np.linspace(.3, w.L-.3, max(3, int(w.L/.16))):
                g = y+(y1-y)*r/w.L
                e = h-.05+.12*math.sin(math.pi*r/w.L)
                m.pipe(w.at(r, g+.42, 0), w.at(r, g+e, 0), .011, .011, IRON, n=3, mat=1, cap0=False, cap1=False)
            for v in (.55, .95):
                m.pipe(w.at(.2, y+v, 0), w.at(w.L-.2, y1+v, 0), .014, .014, IRON, n=4, mat=1, cap0=False, cap1=False)


def arasta():
    """Arasta mosque as restored in 2014: rough stone with brick, pale quoins, dome on a low drum, porch, fountain, garden fence."""
    q = ring(295526113)
    m = start(q)
    f = Frame(q[2], q[1], q[0])                              # porch towards the north
    S, T = f.S, f.T
    lo, hi = feet(m, q)
    D, floor, top = 4., hi+.55, hi+7.
    C = [(0, D), (S, D), (S, T), (0, T)]
    for i in range(4):
        w = f.wall(m, C[i], C[(i+1) % 4], (S/2, D+3))
        hs = [(w.L*k, hi+1.4, 1.1, 1.5, False) for k in (.24, .76)]
        up = [] if i == 0 else [(w.L*k, hi+4.7, .7, 1.05, False) for k in (.24, .76)]
        door = [(w.L/2, floor, 1.7, 2.9, True)] if i == 0 else []
        masonry(w, 0, w.L, lo-.6, top, 200+i, hs+up+door)
        for h in hs:
            grille(w, h)
        for h in up:
            w.quad(h[0]-h[2]/2, h[0]+h[2]/2, h[1], h[1]+h[3], -.4, (44, 50, 56), mat=2, light=m.pane())
            w.surround(h, ASHLAR, .16, .05, sill=False)
        for h in door:
            leaf(w, h[0], h[1], h[1]+h[3]-.05, h[2], -.38, (138, 72, 36))
            w.archivolt(h, ASHLAR, .4, .1, base=.02)
            w.archivolt((h[0], h[1], h[2]+.8, h[3]+.4, True), BRICK, .4, .06, key=False)
        quoins(w, hi-.2, top)
        w.cornice(top, [(.12, .1), (.14, .3)], ASHLAR)
    mid = f(S/2, (D+T)/2)
    for t in sh.constrained_delaunay_triangles(sh.Polygon([f(*c) for c in C]).buffer(.25, join_style="mitre")).geoms:
        m.face([(x, top+.27, z) for x, z in t.exterior.coords[:3]], LEAD, (0, 1, 0))
    R = min(S, T-D)/2-.5
    drum(m, *mid, top+.3, R, 1.1, BRICK, windows=False, seed=5, yaw=math.atan2(f.s[1], f.s[0]))
    dome(m, *mid, top+1.6, R*.92, R*.55)
    porch(m, f, 0, S, D, floor, floor+2.7, floor+4.9, MARBLE, 3, floor, lead=False, t0=D)
    x, z = f(-.4, D+1.4)
    minaret(m, x, z, hi, WHITE, 6.2, 15.5, 24., r=.95)
    x, z = f(S/2+1, -5.2)
    fountain(m, x, z, 2.5, 8, None, stone=True)
    m.write("osm_295526113_Arasta_Mosque", "Араста џамија", noSkirt=True, porch=[f(-.5, -.5), f(S+.5, -.5), f(S+.5, D-.02), f(-.5, D-.02)], hide=hidden(732, -515, 2.6))


def murat():
    """Murat Pasha mosque: a white hall under a wide tiled roof, small arched windows above, barred ones below, a stout white minaret,
    the blue fountain house and a white fence towards the square."""
    q = ring(442934201)
    m = start(q)
    P = sh.Polygon(q)
    lo, hi = feet(m, q)
    top = hi+7.4
    rng = random.Random(4)
    f = Frame(q[0], q[1], q[2])
    n = len(q)
    for i in range(n):
        a, b = np.array(q[i]), np.array(q[(i+1) % n])
        o = np.array([(b-a)[1], -(b-a)[0]])/np.hypot(*(b-a))
        w = Wall(m, a, b, (a+b)/2+(o if not P.contains(sh.Point((a+b)/2+o*.1)) else -o))
        k = int(w.L/3.6)
        us = [(j+.5)*w.L/max(k, 1) for j in range(k)] if w.L > 5 else []
        big = [(u, hi+1., 1.15, 2.1, True) for j, u in enumerate(us) if not (w.L > 20 and j == k//2)]
        small = [(u, hi+5., .75, 1.35, True) for u in us]
        door = [(us[k//2], hi+.15, 1.7, 2.9, True)] if w.L > 20 else []
        w.wall(lo-.6, top, big+small+door, WHITE, depth=.35)
        w.bar(0, w.L, lo-.6, hi+.55, 0, .05, (176, 138, 74))
        for h in big:
            w.window(h, .3, cols=2, rows=(.5,), frame=(58, 40, 32))
            bars(w, h, -.05)
            w.archivolt(h, WHITE, .2, .05, key=False)
        for h in small:
            w.window(h, .3, cols=2, rows=(.5,), frame=(70, 60, 54))
        for h in door:
            leaf(w, h[0], h[1], h[1]+h[3]-.04, h[2], -.3, (166, 112, 50), 5)
            w.archivolt(h, (190, 184, 170), .34, .1, base=.02)
            w.bar(h[0]-1.8, h[0]+1.8, hi+4.4, hi+4.55, 0, 1.5, IRON)
        w.cornice(top-.3, [(.12, .08), (.18, .2)], WHITE)
    pts = [np.array(p) for p in (q if sum(a[0]*b[1]-b[0]*a[1] for a, b in zip(q, q[1:]+q[:1])) > 0 else q[::-1])]
    bazaar.roof(m, pts, [True]*n, top, TILE, rng, slope=.36, over=.75, wood=WOOD[2])
    x, z = 770., -382.
    minaret(m, x, z, hi, (232, 226, 212), 8., 19.5, 30.5, r=1.25)
    # towards the square in the east: the fountain house at the door, cypresses, a white fence and a tap wall of brick
    a, b = np.array(q[0]), np.array(q[1])
    t = (b-a)/np.hypot(*(b-a))
    o = np.array([t[1], -t[0]])
    at = lambda s, d: tuple(a+t*s+o*d)
    L = float(np.hypot(*(b-a)))
    fountain(m, *at(L/2, 3.2), 2.5, 8, (160, 196, 200))
    railing(m, [at(.4, .4), at(.4, 6.8), at(L-.4, 6.8), at(L-.4, .4)], stone=(236, 234, 226), gate=at(L*.28, 6.8))
    for s, d in ((3.2, 5.2), (5.4, 5.6), (L-5.6, 5.6), (L-3.2, 5.2)):
        cypress(m, *at(s, d), 5.2)
    x, z = at(L/2, 7.6)
    y = float(bazaar.terrain([(x, z)])[0])-m.base
    yaw = math.atan2(t[1], t[0])
    for w, d, h in ((5.2, 1.5, .5), (3.6, 1.1, .95), (1.7, .7, 2.1)):
        m.block(x, y-.3, z, w, h+.3, d, BRICK, yaw=yaw)
        m.block(x, y+h, z, w+.12, .08, d+.12, shade(BRICK, .8), yaw=yaw)
    m.write("osm_442934201_Murat_Pasha_Mosque", "Мурат-пашина џамија", noSkirt=True, hide=hidden(770, -382, 2.8))


def kose():
    """Köse Kadi mosque over a vaulted lane: white hall, tall round windows, hipped tiles and a short brick minaret with an open lantern."""
    q = ring(1559869005)
    m = start(q)
    P = sh.Polygon(q)
    lo, hi = feet(m, q)
    top, rng = hi+7.6, random.Random(6)
    n = len(q)
    for i in range(n):
        a, b = np.array(q[i]), np.array(q[(i+1) % n])
        o = np.array([(b-a)[1], -(b-a)[0]])/np.hypot(*(b-a))
        w = Wall(m, a, b, (a+b)/2+(o if not P.contains(sh.Point((a+b)/2+o*.1)) else -o))
        k = int(w.L/2.6)
        us = [(j+.5)*w.L/max(k, 1) for j in range(k)] if w.L > 4 else []
        hs = [(u, hi+4., 1.05, 2.3, True) for u in us]
        low = [(u, hi+.9, 1.5, 1.6, False) for u in us[::2]]
        w.wall(lo-.6, top, hs+low, WHITE, depth=.25)
        for h in hs:
            w.window(h, .22, cols=2, rows=(.35, .7), frame=(116, 84, 56))
            w.archivolt(h, (226, 214, 190), .12, .04, key=False)
        for h in low:
            w.window(h, .22, cols=2, rows=(.7,), frame=WOOD[0])
        w.cornice(top-.25, [(.12, .08), (.14, .2)], WHITE)
    pts = [np.array(p) for p in (q if sum(a[0]*b[1]-b[0]*a[1] for a, b in zip(q, q[1:]+q[:1])) > 0 else q[::-1])]
    bazaar.roof(m, pts, [True]*n, top, TILE, rng, slope=.42)
    x, z = 720.9, -422.6
    m.turned(x, z, [(.95, lo-.4), (.95, top+1.9)], BRICK, n=8, smooth=False, cap_bot=False)
    m.turned(x, z, [(.95, top+1.9), (1.3, top+2.5), (1.3, top+3.4)], WHITE, n=8, smooth=False, cap_bot=False)
    for k in range(8):
        a = math.tau*(k+.5)/8
        m.block(x+1.2*math.cos(a), top+3.4, z+1.2*math.sin(a), .18, .95, .18, WHITE, yaw=a)
    m.turned(x, z, [(1.45, top+4.35), (1.45, top+4.45), (.12, top+6.9)], (74, 72, 66), n=8, smooth=False)
    m.turned(x, z, [(.05, top+6.8), (.22, top+7.1), (.05, top+7.4), (.03, top+8.1)], (120, 108, 80), n=8, mat=1)
    m.write("osm_1559869005_Kose_Kadi_Mosque", "Ќосе Кади џамија", noSkirt=True)


def cypress(m, x, z, h):
    y = float(bazaar.terrain([(x, z)])[0])-m.base
    rng = random.Random(int(x*10))
    m.pipe((x, y-.1, z), (x, y+.6, z), .09, .08, WOOD[0], n=5)
    prof = [(.12, .3), (.62, .8), (.78, 1.6), (.7, 2.8), (.46, 4.), (.2, 4.9), (.02, 5.4)]
    k = h/5.4
    for j in range(3):
        a = rng.uniform(0, 6)
        m.turned(x+.1*math.cos(a), z+.1*math.sin(a), [(r*k*rng.uniform(.85, 1.1)*(1-.12*j), y+v*k) for r, v in prof], shade((48, 74, 44), 1-.1*j), n=7+j, smooth=False, cap_bot=False)


def shadirvan():
    """The fountain house before the porch of Mustafa Pasha."""
    q = ring(618007305)
    m = start(q)
    x, z = np.mean(q, 0)
    fountain(m, x, z, 3.7, 8, (72, 58, 50))
    m.write("osm_618007305_Fountain", "Шадрван на Мустафа-пашината џамија", noSkirt=True, porch=[(x+4.6*math.cos(a), z+4.6*math.sin(a)) for a in np.linspace(0, math.tau, 9)[:-1]])


def turbe():
    """Tomb of Mustafa Pasha: six sides of white marble, a moulded cornice and a lead dome."""
    q = ring(1559869002)
    m = start(q)
    lo, hi = feet(m, q)
    x, z = np.mean(q, 0)
    R = float(np.mean([math.hypot(a-x, b-z) for a, b in q]))
    top = hi+5.2
    for k in range(6):
        a, b = math.tau*(k-.5)/6, math.tau*(k+.5)/6
        w = Wall(m, (x+R*math.cos(a), z+R*math.sin(a)), (x+R*math.cos(b), z+R*math.sin(b)), (x+2*R*math.cos((a+b)/2), z+2*R*math.sin((a+b)/2)))
        door = k == 2
        hs = [(w.L/2, hi+.15, 1.05, 2.2, False)] if door else [(w.L/2, hi+1.1, 1., 1.6, False), (w.L/2, hi+3.5, .7, 1.1, True)]
        ashlar(w, lo-.6, top, hs, (216, 212, 200), seed=k+3)
        for h in hs:
            if door:
                leaf(w, h[0], h[1], h[1]+h[3], h[2], -.4)
            else:
                w.quad(h[0]-h[2]/2, h[0]+h[2]/2, h[1], h[1]+h[3], -.4, (36, 40, 46), mat=2, light=m.pane())
                bars(w, h, -.15)
            if not h[4]:
                for k2 in range(2):
                    w.surround(h, MARBLE, .14+.22*k2, .1-.04*k2, sill=False)
        w.bar(0, w.L, lo-.6, hi+.45, 0, .14, (168, 160, 142))
        w.cornice(top, [(.12, .1), (.1, .2), (.14, .34)], MARBLE)
    m.turned(x, z, [(R+.1, top+.34), (R*.9, top+.42), (R*.9, top+.8)], (200, 194, 180), n=6, smooth=False, cap_bot=False)
    dome(m, x, z, top+.8, R*.88, R*.7, ribs=24)
    m.write("osm_1559869002_Mustafa_Pasha_Turbe", "Турбе на Мустафа-паша", noSkirt=True)


if __name__ == "__main__":
    river.BUILD = {"suli": suli, "kursumli": kursumli, "kapan": kapan, "cifte": cifte, "bezisten": bezisten, "mustafa": mustafa, "arasta": arasta, "murat": murat, "kose": kose, "turbe": turbe, "shadirvan": shadirvan}
    river.main()
