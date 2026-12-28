"""The City Trade Centre (GTC) with its towers, Holiday Inn and the Soravia Centre, modelled from photographs.

    python tools/centar_gtc.py [mall] [towers] [quay] [holiday] [soravia]
"""
import math
import random

import numpy as np
import shapely as sh

import centar_river as river
from centar_buildings import ring
from centar_facade import Building, Wall
from centar_ministries import walls
import mall as mall_hall  # noqa: E402  (src, on the path since square_kit)

PANEL, PANEL_D, CONCRETE, CONCRETE_D = (236, 233, 224), (206, 201, 188), (188, 180, 162), (150, 143, 128)
WHITE, YELLOW, GREY, HEDGE, GRAVEL = (232, 231, 226), (226, 176, 34), (96, 104, 112), (62, 92, 46), (158, 154, 146)
AWNING = ((28, 62, 132), (236, 234, 226), (150, 38, 36), (40, 96, 72), (224, 188, 90), (58, 62, 70))
METAL = (40, 44, 48)
STONE, PILLAR = (178, 180, 180), (120, 134, 152)


class Signs(river.Part):
    """Letters and boards that glow at night: fixtures, not windows, so they cannot be part of the building's own model."""
    dy = 0.

    def face(self, pts, col, out, **kw):
        super().face([(x, y+self.dy, z) for x, y, z in pts], col, out, **kw)

    def pane(self):
        self.light += 1
        return self.light


def offset(q, d):
    return list(sh.Polygon(q).buffer(d, join_style="mitre").exterior.coords)[:-1]


def slab(m, q, y0, y1, col):
    """Horizontal plate over any outline."""
    p = sh.constrained_delaunay_triangles(sh.Polygon(q)) if hasattr(sh, "constrained_delaunay_triangles") else None
    tris = [t for t in (p or sh.delaunay_triangles(sh.Polygon(q))).geoms if sh.Polygon(q).buffer(.01).covers(t)]
    for t in tris:
        c = list(t.exterior.coords)[:3]
        for y, up in (y0, -1), (y1, 1):
            m.face([(x, y, z) for x, z in c], col, (0, up, 0))
    for w in walls(m, q):
        w.quad(0, w.L, y0, y1, 0, col)


def hedge(m, w, v, u0, u1, d, rng):
    """Planter hedge along a wall, cut unevenly."""
    n = max(1, round((u1-u0)/1.6))
    for k in range(n):
        g = rng.uniform(.8, 1.2)
        w.bar(u0+(u1-u0)*k/n, u0+(u1-u0)*(k+1)/n, v, v+rng.uniform(.35, .75), d-.3, d+rng.uniform(.2, .34), tuple(int(c*g) for c in HEDGE))


def awning(w, u0, u1, v, col, d=1.6, base=0., stripe=None):
    """Sloping sunblind with a valance."""
    n = max(1, round((u1-u0)/.5)) if stripe else 1
    for k in range(n):
        a, b, c = u0+(u1-u0)*k/n, u0+(u1-u0)*(k+1)/n, stripe if stripe and k % 2 else col
        P = [w.at(a, v, base), w.at(b, v, base), w.at(b, v-.6, base+d), w.at(a, v-.6, base+d)]
        for up in (1, -1):
            w.m.face([(x, y-(up < 0)*.02, z) for x, y, z in P], c, (w.n[0]*up*.4, up, w.n[1]*up*.4))
        w.bar(a, b, v-.85, v-.6, base+d-.03, base+d, c, ends=False)


def rim(m, area, cut=None, least=.3):
    """Walls round an outline, holes too, without the stretches inside `cut`."""
    for p in getattr(area, "geoms", [area]):
        for r in (p.exterior, *p.interiors):
            c = list(r.coords)
            for a, b in zip(c, c[1:]):
                e = np.subtract(b, a)
                n = np.array([e[1], -e[0]])/(np.hypot(*e)+1e-9)
                if area.contains(sh.Point(np.add(a, b)/2+n*.05)):
                    n = -n
                line = sh.LineString([a, b])
                for g in sh.get_parts(line-cut if cut is not None else line).tolist():
                    if g.geom_type == "LineString" and g.length > least:
                        yield Wall(m, *g.coords, np.add(a, b)/2+n)


def plate(m, area, y0, y1, col, edge=None):
    """Horizontal slab over an outline with holes."""
    for p in sh.get_parts(area).tolist():
        for t in sh.constrained_delaunay_triangles(p).geoms:
            for y, up in (y0, -1), (y1, 1):
                m.face([(x, y, z) for x, z in t.exterior.coords[:3]], col, (0, up, 0))
    for w in rim(m, area, least=.01):
        w.quad(0, w.L, y0, y1, 0, edge or col)


def upright(w, area, d0, d1, col):
    """A sheet of concrete that stands on a wall line: any outline in (u, v), holes too, from d0 to d1."""
    for t in sh.constrained_delaunay_triangles(area).geoms:
        for d, s in (d0, -1), (d1, 1):
            w.m.face([w.at(u, v, d) for u, v in t.exterior.coords[:3]], col, (w.n[0]*s, 0, w.n[1]*s))
    for r in (area.exterior, *area.interiors):
        c = list(r.coords)
        for a, b in zip(c, c[1:]):
            n = np.array([b[1]-a[1], a[0]-b[0]])
            if area.contains(sh.Point(np.add(a, b)/2+n/(np.hypot(*n)+1e-9)*.01)):
                n = -n
            w.m.face([w.at(*a, d0), w.at(*b, d0), w.at(*b, d1), w.at(*a, d1)], col, (w.t[0]*n[0], n[1], w.t[1]*n[0]))


class Side:
    """Metres along one side of the outline (s) and inwards from it (d)."""

    def __init__(self, q, a, b):
        self.o, t = np.array(q[a]), np.subtract(q[b], q[a])
        self.L = float(np.hypot(*t))
        self.t = t/self.L
        self.n = np.array([-self.t[1], self.t[0]])
        if (np.mean(q, 0)-self.o) @ self.n < 0:
            self.n = -self.n

    def at(self, s, d):
        return self.o+self.t*s+self.n*d

    def box(self, s0, s1, d0, d1):
        return sh.Polygon([self.at(*p) for p in ((s0, d0), (s1, d0), (s1, d1), (s0, d1))])

    def wall(self, m, s0, s1, d):
        """Faces the street."""
        return Wall(m, self.at(s0, d), self.at(s1, d), self.at((s0+s1)/2, d-1))


V1, V2, TOP, GALLERY = 4.45, 9., 14.2, 4.8                  # ceilings of the two galleries, roof, floor of the upper one
SPIRAL = (605.6, 344.4)                                     # the round stair by the glass tower
RAMP = .4, 5.8                                              # both lanes of the ramp to the terrace lie between these depths


def mall_plan():
    """(outline, neighbours, shop walls, upper gallery with its terrace): the arcades run between the walls and the outline."""
    q = ring(28212881)
    own = sh.Polygon(q)
    near = sh.union_all([sh.make_valid(sh.Polygon(b["ring"])) for b in river.W.buildings
                         if 0 < len(b["ring"]) and own.distance(sh.Point(np.mean(b["ring"], 0))) < 60])
    near = sh.union_all([p for p in sh.get_parts(near).tolist() if (p & own).area < .5*p.area and p.distance(own) < 8])
    south, west = Side(q, 17, 20), Side(q, 7, 10)
    shell = own.buffer(-3.2, join_style="mitre")-south.box(-12, south.L+12, -1, 9.) | own & near.buffer(4.5, join_style="mitre")
    shell = shell-west.box(-1, 27., -1, 13.4)
    shell = shell.buffer(-1.5, join_style="mitre").buffer(1.5, join_style="mitre").simplify(.4) & own
    shell = max(sh.get_parts(shell).tolist(), key=lambda p: p.area)
    upper = own-south.box(3, 44, -2, RAMP[1]+.75)
    upper = upper-west.box(-1, 6.6, -2, 9.6)-west.box(6.5, 18.7, -2, 3.)-west.box(18.6, 23.6, -2, 9.6)
    return q, near, sh.Polygon(shell.exterior), max(sh.get_parts(upper).tolist(), key=lambda p: p.area), south, west


def arcade():
    """The ground under and before the galleries, paved by centar_ground.py."""
    q, near, shell, _, south, _ = mall_plan()
    return (sh.Polygon(q) | south.box(-2, south.L+2, -5, 1) | sh.Point(SPIRAL).buffer(7)).buffer(.6, join_style="mitre")-shell.buffer(-.4)-near


def ground_of(m, side, s):
    """Height of the street before one side, over the base of the model."""
    return float(river.W.th_v(*[np.array([v]) for v in side.at(s, -.3)])[0])-m.base


def flight(m, side, s0, s1, y0, y1, d0=0.):
    """Straight stair inwards from the street between two thick concrete parapets."""
    n = math.ceil((y1-y0)/.17)
    r = (y1-y0)/n
    for k in range(n):
        a, b, y = d0+k*.3, d0+(k+1)*.3, y0+(k+1)*r
        P = [side.at(*p) for p in ((s0, a), (s1, a), (s1, b), (s0, b))]
        m.face([(P[0][0], y-r, P[0][1]), (P[1][0], y-r, P[1][1]), (P[1][0], y, P[1][1]), (P[0][0], y, P[0][1])], CONCRETE_D, (-side.n[0], 0, -side.n[1]))
        m.face([(x, y, z) for x, z in P], CONCRETE, (0, 1, 0))
    L = n*.3
    for s, o in (s0, -1), (s1, 1):
        w = Wall(m, side.at(s, d0-.5), side.at(s, d0+L), side.at(s+o, d0))
        up = (y1-y0)/L
        upright(w, sh.Polygon([(0, y0-1.), (L+.5, y0-1.), (L+.5, y1+1.1), (L-.6, y1+1.1), (.5, y0+1.15), (0, y0+1.15)]), 0, .3, STONE)
        w.bar(L*.35, L*.35+2.6, y0+up*L*.35-.15, y0+up*L*.35+.05, .3, .34, CONCRETE_D)
    return L


def ramp(m, south):
    """The concrete ramp from the park up to the terrace: two lanes one beside the other and a turn, with the pierced fin."""
    ground = lambda s, d: float(river.W.th_v(*[np.array([v]) for v in south.at(s, d)])[0])-m.base
    mid, r, w = sum(RAMP)/2, 1.42, 1.22                     # centre line of the turn, its radius, half a lane
    S, turn = 44., 8.
    line = [(s, mid-r) for s in np.arange(S, turn, -2.)]
    line += [(turn-r*math.sin(a), mid-r*math.cos(a)) for a in np.linspace(0, math.pi, 15)]
    line += [(s, mid+r) for s in np.arange(turn+2, S+.1, 2.)]
    line = np.array(line)
    far = np.r_[0, np.cumsum(np.hypot(*np.diff(line, axis=0).T))]
    y0 = ground(S, mid-r)
    y = y0+(GALLERY-y0)*far/far[-1]
    d = np.gradient(line, axis=0)
    d /= np.hypot(*d.T)[:, None]
    side = np.column_stack((d[:, 1], -d[:, 0]))             # to the outer side of the turn
    if side[len(side)//2] @ (line[len(line)//2]-(turn, mid)) < 0:
        side = -side
    def ribbon(e0, e1, v0, v1, col, first=0, last=None):
        A = [[(*south.at(*(p+n*e)), h) for e in (e0, e1)] for p, n, h in zip(line, side, y)][first:last]
        for (a, b), (a2, b2) in zip(A, A[1:]):
            P = lambda p, v: (p[0], p[2]+v, p[1])
            m.face([P(a, v1), P(b, v1), P(b2, v1), P(a2, v1)], col, (0, 1, 0))
            m.face([P(a, v0), P(b, v0), P(b2, v0), P(a2, v0)], col, (0, -1, 0))
            for p, p2, o in (a, a2, b), (b, b2, a):
                if math.dist(p, p2) > .01:
                    m.face([P(p, v0), P(p2, v0), P(p2, v1), P(p, v1)], col, (p[0]-o[0], 0, p[1]-o[1]))
        for a, b in A[0], A[-1]:
            o = A[1][0] if a is A[0][0] else A[-2][0]
            m.face([(a[0], a[2]+v0, a[1]), (b[0], b[2]+v0, b[1]), (b[0], b[2]+v1, b[1]), (a[0], a[2]+v1, a[1])], col, (a[0]-o[0], 0, a[1]-o[1]))
    ribbon(-w+.01, w, -.32, 0., CONCRETE_D)
    ribbon(w, w+.16, -.5, 1.05, STONE)
    n = len([s for s in np.arange(S, turn, -2.)])
    for a, b in (0, n+1), (n+14, None):                     # the inner parapets end at the fin
        ribbon(-w-.02, -w+.12, -.32, 1., STONE, a, b)
    top = y0+(GALLERY-y0)*.5
    fin = south.wall(m, turn-.6, turn+4.4, mid)
    shape = sh.Polygon([(0, y0-.4), (2.2, y0-.4), (2.2, top+.6), (5., top+1.1), (1.9, top+3.1), (0, top+3.1)])-sh.Point(.95, top+2.3).buffer(.42)
    upright(fin, shape, -.15, .15, STONE)
    for s in 15., 23., 31., 39.:                            # piers under the lanes
        for e, k in (mid-r, 0), (mid+r, 1):
            h = np.interp(s, *(v[::-1] if k == 0 else v for v in (line[:n, 0] if k == 0 else line[n+15:, 0], y[:n] if k == 0 else y[n+15:])))-.3
            g = ground(s, e)
            if h-g > .5:
                x, z = south.at(s, e)
                m.block(x, g-.3, z, .9, h-g+.3, 1.1, CONCRETE_D, yaw=math.atan2(south.t[1], south.t[0]))


def spiral(m, upper):
    """The round stair: treads about a narrow eye inside one curling concrete band; it ends on the gallery."""
    c = np.array(SPIRAL)
    y0 = float(river.W.th_v(c[:1], c[1:])[0])-m.base
    p = sh.shortest_line(sh.Point(c), upper.boundary).coords[1]
    end = math.atan2(p[1]-c[1], p[0]-c[0])
    R0, R1, n = .6, 2.95, math.ceil((GALLERY-y0)/.17)
    r = (GALLERY-y0)/n
    step = math.radians(385)/n
    at = lambda a, e, v: (c[0]+math.cos(a)*e, v, c[1]+math.sin(a)*e)
    for k in range(n):
        a, b, y = end-(n-k)*step, end-(n-k-1)*step, y0+(k+1)*r
        o = (-math.sin(a), 0, math.cos(a))
        m.face([at(a, R0, y), at(a, R1, y), at(b, R1, y), at(b, R0, y)], CONCRETE, (0, 1, 0))
        m.face([at(a, R0, y-r), at(a, R1, y-r), at(a, R1, y), at(a, R0, y)], CONCRETE_D, tuple(-v for v in o))
        if k > 1:
            m.face([at(a, R0, y-r-.2), at(a, R1, y-r-.2), at(b, R1, y-.2), at(b, R0, y-.2)], CONCRETE_D, (0, -1, 0))
        for e0, e1 in (R0-.14, R0), (R1, R1+.16):
            if e0 > 1 and k > n-6:                          # the way out to the gallery
                continue
            for e, s in (e0, -1), (e1, 1):
                m.face([at(a, e, max(y0-.3, y-r-.45)), at(b, e, max(y0-.3, y-.45)), at(b, e, y+1.05), at(a, e, y-r+1.05)], STONE,
                       (math.cos(a)*s, 0, math.sin(a)*s))
            for v, up in (1.05, 1), (-.45, -1):
                m.face([at(a, e0, y-r+v), at(a, e1, y-r+v), at(b, e1, y+v), at(b, e0, y+v)], STONE, (0, up, 0))
    t = np.array([-math.sin(end), math.cos(end)])
    o = np.array([math.cos(end), math.sin(end)])
    L = math.dist(c, p)+.4
    s0, s1 = -2.2, .35                                     # the landing: where the last treads leave the band
    P = [c+o*e+t*s for s, e in ((s0, 1.95), (s1, .7), (s1, L), (s0, L))]
    plate(m, sh.Polygon(P), GALLERY-.35, GALLERY, CONCRETE_D)
    for s, k in (s0, -1), (s1, 1):
        w = Wall(m, c+o*(R1-.95 if k < 0 else .7)+t*s, c+o*(L+.3)+t*s, c+t*(s+k)+o)
        w.bar(0, w.L, GALLERY-.35, GALLERY+1.05, 0, .16, STONE)
        w.quad(0, w.L, GALLERY, GALLERY+1.05, 0, STONE)
        Wall(m, *(tuple(v) for v in (c+o*(R1-.95 if k < 0 else .7)+t*s, c+o*(L+.3)+t*s)), c+t*(s-k)+o).quad(0, w.L, GALLERY, GALLERY+1.05, 0, STONE)
    return sh.LineString([c+o*(L-.4)+t*s0, c+o*(L-.4)+t*s1]).buffer(1.3, cap_style="flat")


def mall():
    """Open shopping galleries on two levels under a floating band of ribbed white panels that hang on yellow brackets. You walk
    under the pillars, up the stairs on both sides of the main entrance, up the ramp from the park or the round stair, and along
    the upper gallery and its terrace."""
    q, near, shell, upper, south, west = mall_plan()
    m = Building(q)
    m.base = float(np.mean(river.W.th_v(*np.array(q).T)))
    rng = random.Random(1973)
    blind = near.buffer(1.4)                                 # sides that lean on the next building
    import centar_gtc_inside
    _, _, voids, doors = centar_gtc_inside.halls()           # the doorways into the hall and its skylights
    world = lambda p: sh.Polygon([mall_hall.to_world(*c) for c in p.exterior.coords])
    gates, sky = [world(g) for _, g, _, _ in doors], sh.union_all([world(v) for v in voids[1]])
    for level, (v0, v1) in enumerate(((-.6, V1), (GALLERY, V2))):
        for w in rim(m, shell):                              # over the open doors
            for g in gates:
                part = sh.LineString([w.at(0, 0)[::2], w.at(w.L, 0)[::2]]) & g
                if part.length > 1:
                    a, b = sorted(float(np.dot(np.subtract(c, w.a), w.t)) for c in part.coords)
                    street = max(v0, float(river.W.th_v(*[np.array([c]) for c in w.at((a+b)/2, 0)[::2]], quay=0.)[0])-m.base)
                    top = min(street+2.9, v1-.25)
                    w.quad(a, b, top, v1, 0, METAL)
                    w.bar(a-.1, b+.1, top, top+.15, 0, .25, YELLOW)
                    if top+1. < v1:
                        w.text("ГТЦ", (a+b)/2, top+.35, .6, 0, .08, WHITE)
        for w in rim(m, shell, sh.union_all(gates)):         # the shop fronts
            if blind.contains(sh.Point(w.at(w.L/2, 0)[::2])):
                continue
            n = max(1, round(w.L/4.))
            s = w.L/n
            low = max(v0, 0)
            w.bar(0, w.L, v1-.75, v1, 0, .12, CONCRETE_D, ends=False)
            w.quad(0, w.L, -2.4 if level == 0 else v0, low+.3, 0, METAL)
            for k in range(n):
                a, b = k*s, (k+1)*s
                w.quad(a, b, low+.3, v1, 0, (52, 66, 76), mat=2, light=m.pane())
                for x in (a, (a+b)/2):
                    w.bar(x-.05, x+.05, low, v1-.7, 0, .1, METAL, ends=False)
                w.bar(a, b, low+2.5, low+2.6, 0, .1, METAL, ends=False)
                if s > 3 and rng.random() < .75:             # blank boards of the shops
                    w.bar(a+.4, b-.4, v1-.68, v1-.12, .1, .24, rng.choice(((206, 36, 40), (24, 78, 150), (30, 34, 38), (240, 238, 230), (28, 128, 84), (238, 176, 30))))
                if s > 3 and level and rng.random() < .7:
                    awning(w, a+.15, b-.15, v1-.75, rng.choice(AWNING), 1.7, stripe=(236, 234, 226) if rng.random() < .25 else None)
    plate(m, upper-shell.buffer(-.2), V1, GALLERY, CONCRETE_D, WHITE)
    done = spiral(m, upper)
    L = flight(m, west, 1.6, 6.6, ground_of(m, west, 4), GALLERY)
    flight(m, west, 18.6, 23.6, ground_of(m, west, 21), GALLERY)
    ramp(m, south)
    gaps = sh.union_all([blind, done, west.box(1.3, 6.9, L-1., L+1.4), west.box(18.3, 23.9, L-1., L+1.4),
                         south.box(42, 45.4, sum(RAMP)/2+.1, RAMP[1]+.1)])
    ways = sh.union_all([sh.LineString([mall_hall.to_world(*p), mall_hall.to_world(*o)]).buffer(3.4) for p, o in
                         ((np.subtract((a, n), np.multiply(o, 4)), np.add((a, n), np.multiply(o, 9))) for _, _, (a, n), o in doors)])
    pillars = []
    for w in rim(m, upper, blind | shell.buffer(.5), 2.):    # pillars of the arcade
        n = max(1, round(w.L/6.8))
        for k in range(n+1):
            p = np.array(w.at(min(max(k*w.L/n, .5), w.L-.5), 0, -.55)[::2])
            if all(math.dist(p, o) > 2.6 for o in pillars) and upper.buffer(-.4).contains(sh.Point(p)) and (done | ways).distance(sh.Point(p)) > .8:
                pillars.append(p)
                m.block(p[0], -2.2, p[1], .55, V1+2.2, .55, PILLAR, yaw=math.atan2(w.t[1], w.t[0]))
    band = [w for w in rim(m, upper.buffer(.7, join_style="mitre"), gaps)]
    for w in band:                                           # gallery parapet with its planters
        a, b = GALLERY-.65, GALLERY+.95
        w.bar(0, w.L, a, b, -.7, 0, WHITE)
        w.quad(0, w.L, a, b, 0, WHITE)
        Wall(m, w.at(0, 0, -.7)[::2], w.at(w.L, 0, -.7)[::2], w.at(w.L/2, 0, -2)[::2]).quad(0, w.L, GALLERY, b, 0, CONCRETE)
        if w.L > 3:
            hedge(m, w, b-.1, .3, w.L-.3, -.35, rng)
        for k in range(1, int(w.L/3.4)+1):
            w.bar(k*3.4-.03, k*3.4+.03, a, b, 0, .02, CONCRETE_D, ends=False)
    roof = (shell.buffer(2.1, join_style="mitre") & sh.Polygon(q).buffer(.55, join_style="mitre"))-near.buffer(.1)
    roof = max(sh.get_parts(roof.buffer(-.8, join_style="mitre").buffer(.8, join_style="mitre")).tolist(), key=lambda p: p.area)
    for w in rim(m, roof, near.buffer(.6)):                  # the hanging panels
        n = max(1, round(w.L/7.6))
        s = w.L/n
        w.quad(0, w.L, V2-.1, TOP, -.35, (60, 58, 54))
        for k in range(n):
            a, b = k*s+(.22 if k else 0), (k+1)*s-(.22 if k < n-1 else 0)
            w.bar(a, b, V2-.1, TOP, -.35, 0, PANEL)
            r = max(1, round((b-a)/1.15))
            for j in range(1, r):
                x = a+(b-a)*j/r
                w.bar(x-.03, x+.03, V2, TOP-.1, 0, .05, PANEL_D, ends=False)
            if k:                                            # yellow steel hangers in the joints
                w.bar(k*s-.09, k*s+.09, V2+.1, TOP-.2, -.3, .02, METAL, mat=1)
                for v in (V2+.25, TOP-1.55):
                    w.bar(k*s-.24, k*s+.24, v, v+1.2, -.3, .16, YELLOW, mat=1)
                    w.bar(k*s-.42, k*s+.42, v+.35, v+.8, -.2, .26, YELLOW, mat=1)
        w.bar(0, w.L, TOP, TOP+.25, -.4, .05, METAL)
    plate(m, roof-shell.buffer(-.5), V2-.1, V2+.2, CONCRETE_D)
    plate(m, sh.Polygon(roof.exterior)-sky, TOP-.05, TOP+.05, GRAVEL)
    for v in voids[1]:                                       # glass roofs over the atriums: clear from below
        a0, n0, a1, n1 = v.bounds
        at = lambda a, n, y: (*np.insert(mall_hall.to_world(a, n), 1, y),)
        for a in np.arange(a0, a1-.1, 1.5):
            b = min(a+1.5, a1)
            for n, o in (n0, (mall_hall.SA, 1, -mall_hall.CA)), (n1, (-mall_hall.SA, 1, mall_hall.CA)):
                m.face([at(a, n, TOP+.6), at(b, n, TOP+.6), at(b, 0, TOP+2.), at(a, 0, TOP+2.)], (92, 116, 128), o, mat=2, light=m.pane())
                m.face([at(a, n, TOP), at(b, n, TOP), at(b, n, TOP+.6), at(a, n, TOP+.6)], WHITE, (o[0], 0, o[2]))
        for a, k in (a0, -1), (a1, 1):
            m.face([at(a, n0, TOP+.6), at(a, n1, TOP+.6), at(a, 0, TOP+2.)], WHITE, (mall_hall.CA*k, 0, mall_hall.SA*k))
            m.face([at(a, n0, TOP), at(a, n1, TOP), at(a, n1, TOP+.6), at(a, n0, TOP+.6)], WHITE, (mall_hall.CA*k, 0, mall_hall.SA*k))
    for s in 62., 118.:                                      # the café pavilions of the terrace
        w = south.wall(m, s, s+9, 2.6)
        for u in .2, 3., 6., 8.8:
            for d in -.1, -3.3:
                w.bar(u-.05, u+.05, GALLERY, GALLERY+2.7, d-.1, d, METAL)
        for k in range(9):                                   # corrugated roof
            pts = [(k+i/6, GALLERY+2.7+.32*math.sin(math.pi*i/6)) for i in range(7)]
            for (a, va), (b, vb) in zip(pts, pts[1:]):
                for up in 1, -1:
                    m.face([w.at(a, va, .3), w.at(b, vb, .3), w.at(b, vb, -3.7), w.at(a, va, -3.7)], (92, 98, 104), (0, up, 0))

    # ---- the roof: hedges at the edge, lawns, rooflights and plant rooms, clear of the towers
    towers = sh.union_all([sh.Polygon(ring(w)).buffer(1.5) for w in TOWERS]+[sky.buffer(1.)])
    free = roof.buffer(-2.2).difference(towers)
    for w in rim(m, roof.buffer(-1.4, join_style="mitre")):
        if w.L > 4:
            for a in np.arange(1., w.L-3, 7.6):
                b = min(a+5.6, w.L-1)
                if free.buffer(2.).covers(sh.LineString([w.at(a, 0)[::2], w.at(b, 0)[::2]])):
                    w.bar(a, b, TOP, TOP+.5, -.55, .45, WHITE)
                    hedge(m, w, TOP+.45, a+.1, b-.1, 0., rng)
    t = np.subtract(q[0], q[1])
    t = t/np.hypot(*t)
    s = np.array([-t[1], t[0]])
    yaw = math.atan2(t[1], t[0])
    o = np.mean(q, 0)
    for i in range(-14, 15):
        for j in range(-9, 10):
            c = o+t*i*9.5+s*j*8.
            foot = sh.Polygon([c+t*a+s*b for a, b in ((-3.9, -3), (3.9, -3), (3.9, 3), (-3.9, 3))])
            if not free.covers(foot) or rng.random() < .3:
                continue
            kind = (i*7+j*3) % 5
            if kind in (0, 3):                               # roof garden
                m.block(c[0], TOP, c[1], 7.4, .35, 5.6, WHITE, yaw=yaw)
                m.block(c[0], TOP+.3, c[1], 7., .12, 5.2, (96, 128, 62), yaw=yaw)
                for _ in range(7):
                    p = c+t*rng.uniform(-3, 3)+s*rng.uniform(-2.1, 2.1)
                    r = rng.uniform(.4, .85)
                    m.ball((p[0], TOP+.4+r*.6, p[1]), (0, 1, 0), r, r*.9, r, tuple(int(k*rng.uniform(.75, 1.2)) for k in HEDGE), st=5, sl=7)
            elif kind == 1:                                  # saw-tooth rooflights
                for k in (-2.2, 0, 2.2):
                    p = c+t*k
                    P = [p+t*a+s*b for a, b in ((-1, -2.4), (1, -2.4), (1, 2.4), (-1, 2.4))]
                    A, B, C, D = [(x, TOP+h, z) for (x, z), h in zip(P, (0, 1.3, 1.3, 0))]
                    m.face([A, B, C, D], (92, 116, 128), (-t[0], 1, -t[1]), mat=2, light=m.pane())
                    m.face([(B[0], TOP, B[2]), B, C, (C[0], TOP, C[2])], WHITE, (t[0], 0, t[1]))
                    m.face([(B[0], TOP, B[2]), B, A], WHITE, (-s[0], 0, -s[1]))
                    m.face([(C[0], TOP, C[2]), C, D], WHITE, (s[0], 0, s[1]))
            elif kind == 2 and rng.random() < .5:
                m.block(c[0], TOP, c[1], 3.6, 2.2, 2.8, (170, 172, 172), yaw=yaw)
                m.pipe((c[0], TOP+2.2, c[1]), (c[0], TOP+2.7, c[1]), .7, .7, GREY, n=14, mat=1)
    m.write("osm_28212881_GTC", "Градски трговски центар", noSkirt=True, walls=[[round(v, 2) for v in p] for p in list(shell.exterior.coords)[:-1]],
            gates=[[[round(v, 2) for v in p] for p in list(g.exterior.coords)[:-1]] for g in gates])


TOWERS = {1459100261: "osm_1459100261_GTC_Tower_1", 1373264751: "osm_1373264751_GTC_Tower_2", 1459332359: "osm_1459332359_GTC_Tower_3",
          1111175157: "osm_1111175157_GTC_Tower_4", 1459379765: "osm_1459379765_GTC_Tower_5"}


def flats(way, name, address, floors, seed, crown=True):
    """Block of flats of the centre in exposed concrete: deep loggias that their owners glazed or shaded each in their own
    way, ribbed panels between them, and a folded plate roof that shades the penthouse."""
    q = ring(way)
    m = Building(q)
    rng = random.Random(seed)
    F, G = 3.05, 4.3
    top = G+floors*F
    tone = rng.uniform(.95, 1.05)
    wall, dark = [tuple(int(c*tone) for c in col) for col in (CONCRETE, CONCRETE_D)]
    for i, w in enumerate(walls(m, q)):
        if w.L < 1.5:
            w.quad(0, w.L, 0, top, 0, wall)
            continue
        n = max(1, round(w.L/4.2))
        s = w.L/n
        us = [(k+.5)*s for k in range(n)]
        shops = [(u, .25, s-.7, 3.2, False) for u in us]
        w.wall(0, G, shops, dark, depth=.8)
        for h in shops:
            w.window(h, .8, cols=3, rows=(.75,), frame=METAL)
        w.bar(-.1, w.L+.1, G-.3, G+.1, 0, .35, wall)
        deep, holes = [], []
        phase = rng.randint(0, 1)
        for f in range(floors):
            v = G+f*F
            for k, u in enumerate(us):
                if (k+phase) % 2 == 0 or n < 3:
                    deep.append((u, v+.2, s-.5, F-.45, False))
                else:
                    holes += [(u-s*.22, v+1., s*.3, 1.45, False), (u+s*.22, v+1., s*.3, 1.45, False)]
        w.wall(G, top, deep+holes, wall, depth=.25)
        for h in holes:
            w.window(h, .2, cols=2, rows=(), frame=(226, 224, 216) if rng.random() < .5 else (96, 74, 54))
            if rng.random() < .3:                            # roller shutter, half down
                w.bar(h[0]-h[2]/2, h[0]+h[2]/2, h[1]+h[3]*rng.uniform(.3, .7), h[1]+h[3], -.12, -.06, (214, 208, 190))
            if rng.random() < .28:
                w.bar(h[0]-.42, h[0]+.42, h[1]-.68, h[1]-.12, 0, .34, (226, 226, 222))
                w.prism([(h[0]-.14+.2*math.cos(a*math.tau/10), h[1]-.4+.2*math.sin(a*math.tau/10)) for a in range(10)], .34, .36, (70, 74, 78))
        for h in deep:
            u, lo, wd, hh, _ = h
            a, b = u-wd/2, u+wd/2
            w.reveal(h, 0, 1.3, wall, dark)
            style = rng.random()
            if style < .35:                                  # glazed in by the owner
                w.window((u, lo+.95, wd, hh-.95, False), .12, cols=4, rows=(), frame=(232, 230, 224) if rng.random() < .6 else (70, 60, 50))
            else:
                w.window((u, lo, wd, hh, False), 1.3, cols=3, rows=(.75,), frame=(214, 210, 200))
                if style > .62:
                    awning(w, a+.05, b-.05, lo+hh-.05, rng.choice(AWNING), 1.1, stripe=(236, 234, 226) if rng.random() < .4 else None)
            w.bar(a, b, lo, lo+.95, -.14, .1, wall if rng.random() < .85 else (170, 120, 80))
            for k in range(1, 6):
                w.bar(a+wd*k/6-.02, a+wd*k/6+.02, lo+.06, lo+.9, .1, .13, dark, ends=False)
        for f in range(1, floors+1):
            w.bar(0, w.L, G+f*F-.12, G+f*F+.1, 0, .08, dark, ends=False)
        for k in range(n+1):
            u = min(max(k*s, .14), w.L-.14)
            w.bar(u-.14, u+.14, G, top, 0, .14, wall)
    if not crown:
        for w in walls(m, q):
            w.bar(-.1, w.L+.1, top, top+.8, -.25, .12, wall)
            w.quad(0, w.L, top, top+.8, -.25, dark)
        slab(m, q, top-.1, top, GRAVEL)
        for _ in range(3):
            c = np.mean(q, 0)+[rng.uniform(-4, 4), rng.uniform(-4, 4)]
            if sh.Polygon(q).buffer(-2).contains(sh.Point(c)):
                m.block(c[0], top, c[1], 2.2, 2., 1.8, (176, 172, 164), yaw=.4)
        return m.write(name, address)
    slab(m, q, top-.1, top+.1, GRAVEL)
    inner = offset(q, -2.)
    for w in walls(m, inner):                                # the penthouse behind its terrace
        n = max(1, round(w.L/3.))
        hs = [((k+.5)*w.L/n, top+.3, w.L/n-.6, 2.3, False) for k in range(n)]
        w.wall(top, top+3., hs, wall)
        for h in hs:
            w.window(h, .2, cols=2, rows=(), frame=(110, 84, 60))
    for w in walls(m, q):
        w.bar(0, w.L, top, top+1., -.2, .06, wall)
        w.quad(0, w.L, top, top+1., -.2, dark)
    y = top+3.
    for w in walls(m, inner):                                # folded plate of the roof, tilted up from the penthouse wall
        n = max(1, round(w.L/.75))
        for k in range(n):
            a, b, c = k*w.L/n, (k+.5)*w.L/n, (k+1)*w.L/n
            R = lambda u: (u/w.L-.5)*2*2.7                    # corners reach out to both sides
            for p, r, e0, e1 in (a, b, 0, .28), (b, c, .28, 0):
                P = [w.at(p, y+e0*.3, 0), w.at(r, y+e1*.3, 0), w.at(r+R(r), y+.75+e1, 2.7), w.at(p+R(p), y+.75+e0, 2.7)]
                for up in (1, -1):
                    m.face(P, wall if up > 0 else dark, (0, up, 0))
                Q = [w.at(p+R(p), y+.75+e0, 2.7), w.at(r+R(r), y+.75+e1, 2.7), w.at(r+R(r), y+1.2+e1, 2.7), w.at(p+R(p), y+1.2+e0, 2.7)]
                m.face(Q, wall, (w.n[0], 0, w.n[1]))
                m.face([Q[3], Q[2], w.at(r, y+1.5, 0), w.at(p, y+1.5, 0)], (206, 196, 172), (0, 1, 0))
    slab(m, inner, y+1.4, y+1.5, GRAVEL)
    c = np.mean(q, 0)
    m.block(c[0], y+1.9, c[1], 4.6, 2.4, 3.6, wall, yaw=math.atan2(*np.subtract(q[1], q[0])[::-1]))
    for _ in range(4):
        p = c+[rng.uniform(-5, 5), rng.uniform(-5, 5)]
        m.pipe((p[0], y+1.9, p[1]), (p[0], y+1.9+rng.uniform(2, 4.5), p[1]), .04, .03, GREY, n=5, mat=1)
    m.write(name, address)


def towers():
    for k, (way, name) in enumerate(TOWERS.items()):
        flats(way, name, f"ГТЦ Кула {k+1}", 9, 100+k)


def quay():
    """The lower riverside wings that join the towers along the quay."""
    for k, (way, floors) in enumerate({1458590529: 4, 1459100262: 4, 1459379766: 4}.items()):
        flats(way, f"osm_{way}_Centar", "Станбен блок, Кеј 13 Ноември", floors, 200+k, crown=False)


def holiday():
    """Holiday Inn: yellow slab with paired white windows, white strip, green steel stair and the green sign."""
    q = ring(28212860)
    m = Building(q)
    rng = random.Random(9)
    OCHRE, OCHRE_D, GREEN = (226, 184, 92), (204, 162, 74), (24, 104, 70)
    G, F, n_f = 4.8, 3.15, 8
    top = G+F*n_f
    all_ = list(walls(m, q))
    # the river front is the longest wall that looks north
    front = max((w for w in all_ if w.n[1] < 0), key=lambda w: w.L)
    for w in all_:
        n = max(1, round(w.L/3.6))
        s = w.L/n
        us = [(k+.5)*s for k in range(n)] if s > 2.2 else []
        shops = [(u, .3, s-.5, 3.4, False) for u in us]
        w.wall(0, G, shops, (206, 200, 188), depth=.7)
        for h in shops:
            w.window(h, .7, cols=3, rows=(.75,), frame=METAL)
        w.bar(0, w.L, G-.55, G+.1, 0, .5, WHITE)
        strip = {round(n*.45)} if w is front else set()
        flip = w is front and w.at(0, 0)[0] < w.at(w.L, 0)[0]
        stair = ({1, 2} if flip else {n-3, n-2}) if w is front else set()
        holes, blank = [], strip | stair
        for f in range(n_f):
            holes += [(u, G+f*F+.95, s*.66, 1.5, False) for k, u in enumerate(us) if k not in blank]
        w.wall(G, top, holes, OCHRE, depth=.22)
        for h in holes:
            w.window(h, .2, cols=2, rows=(), frame=WHITE, glass=(58, 74, 86))
            w.surround(h, WHITE, .1, .05, sill=False)
            if rng.random() < .55:                           # drawn curtains
                e = rng.choice((-1, 1))
                w.bar(h[0]+e*h[2]*.05, h[0]+e*h[2]*.42, h[1]+.1, h[1]+1.4, -.19, -.16, (238, 236, 226))
        for k in strip:
            u = us[k]
            w.bar(u-s*.36, u+s*.36, G, top, 0, .12, WHITE)
            for f in range(n_f):
                w.bar(u-s*.27, u+s*.27, G+f*F+1., G+f*F+2.4, .12, .16, (120, 140, 150), mat=2, light=m.pane())
        if stair:                                            # escape stair in a green steel lattice before a dark recess
            a, b = us[min(stair)]-s*.45, us[max(stair)]+s*.45
            w.bar(a, b, G, top, 0, .04, (52, 56, 56))
            for u in (a, (a+b)/2, b):
                for d in (.25, 2.3):
                    p, r = w.at(u, 0, d), w.at(u, top+.4, d)
                    m.pipe(p, r, .13, .13, GREEN, n=6, mat=1)
            for f in range(n_f+1):
                v = G+f*F
                for d in (.25, 2.3):
                    w.bar(a, b, v-.09, v+.09, d-.07, d+.07, GREEN, mat=1)
                for u in (a, (a+b)/2, b):
                    w.bar(u-.06, u+.06, v-.07, v+.07, .2, 2.3, GREEN, mat=1)
                w.bar(a, a+1.3, v, v+.06, .2, 2.3, (110, 116, 112), mat=1)
                w.bar(b-1.3, b, v+F/2, v+F/2+.06, .2, 2.3, (110, 116, 112), mat=1) if f < n_f else None
                if f < n_f:
                    for u0, u1, v0, v1 in (a, (a+b)/2, v, v+F), ((a+b)/2, b, v+F, v):
                        m.pipe(w.at(u0, v0, 2.3), w.at(u1, v1, 2.3), .05, .05, GREEN, n=5, mat=1)
                    for u0, v0, u1, v1, d in (a+1.3, v, b-1.3, v+F/2, .8), (b-1.3, v+F/2, a+1.3, v+F, 1.8):
                        P = [w.at(u0, v0, d-.45), w.at(u1, v1, d-.45), w.at(u1, v1, d+.45), w.at(u0, v0, d+.45)]
                        for up in (1, -1):
                            m.face(P, (120, 126, 122), (0, up, 0), mat=1)
                        m.pipe(w.at(u0, v0+1., d+.45), w.at(u1, v1+1., d+.45), .04, .04, GREEN, n=4, mat=1)
            for u in (a, (a+b)/2, b):
                x, _, z = w.at(u, 0, 2.3)
                m.solid(x, z, .25, 0, 8)
        for f in range(1, n_f):
            w.bar(0, w.L, G+f*F-.03, G+f*F+.03, 0, .025, OCHRE_D, ends=False)
        w.bar(-.6, w.L+.6, top, top+.45, -.3, .7, WHITE)
        w.bar(-.6, w.L+.6, top+.45, top+.7, -.3, .8, (214, 214, 208))
        w.quad(-.3, w.L+.3, top, top+.7, -.3, WHITE)
    slab(m, q, top+.1, top+.2, GRAVEL)
    c = sh.Polygon(q).representative_point()
    yaw = math.atan2(*w.t[::-1])
    m.block(c.x, top+.2, c.y, 7., 3.2, 4.4, WHITE, yaw=yaw)
    for k in (-1, 1):
        p = np.array([c.x, c.y])+w.t*k*2.2
        m.pipe((p[0], top+3.4, p[1]), (p[0], top+5.2, p[1]), .06, .05, GREY, n=6, mat=1)
        m.ball((p[0], top+5.3, p[1]), (w.n[0], .5, w.n[1]), .25, 1., 1., (214, 216, 218), st=6, sl=12, mat=1)
    m.write("osm_28212860_Holiday_Inn", "Хотел Холидеј Ин")


def soravia():
    """Soravia Centre with the operator's signs of the time: green glass, two set-back floors, white boards, red mast."""
    q = ring(28212854)
    m = Building(q)
    rng = random.Random(14)
    TEAL = ((42, 112, 104), (50, 126, 116), (36, 98, 94), (62, 140, 130), (46, 118, 122))

    def glazed(q, v0, floors, F=3.45):
        for w in walls(m, q):
            n = max(1, round(w.L/1.45))
            for f in range(floors):
                v = v0+f*F
                for k in range(n):
                    a, b = k*w.L/n, (k+1)*w.L/n
                    lit = m.pane() if rng.random() < .5 else 0
                    w.quad(a, b, v+.95, v+F, 0, rng.choice(TEAL), mat=2 if rng.random() < .22 else 1, light=lit)
                    w.quad(a, b, v, v+.95, 0, (30, 84, 82), mat=1)
                    w.bar(a-.03, a+.03, v, v+F, 0, .07, (150, 170, 168), ends=False, mat=1)
                w.bar(0, w.L, v+.91, v+.99, 0, .08, (150, 170, 168), ends=False, mat=1)
                w.bar(0, w.L, v-.05, v+.05, 0, .1, (150, 170, 168), ends=False, mat=1)
        return v0+floors*F
    for w in walls(m, q):
        n = max(1, round(w.L/4.8))
        hs = [((k+.5)*w.L/n, .2, w.L/n-.8, 4., False) for k in range(n)]
        w.wall(0, 4.8, hs, (176, 178, 176), depth=1.2)
        for h in hs:
            w.window(h, 1.2, cols=3, rows=(.7,), frame=METAL)
    top = glazed(q, 4.8, 7)
    for w in walls(m, q):
        w.bar(-.1, w.L+.1, top, top+.7, -.3, .18, (206, 210, 208))
        w.quad(0, w.L, top, top+.7, -.3, (206, 210, 208))
    slab(m, q, top-.05, top+.05, GRAVEL)
    q2 = offset(q, -3.2)
    top2 = glazed(q2, top, 2)
    slab(m, q2, top2-.05, top2+.3, (206, 210, 208))
    inner = [w for w in walls(m, offset(q, -4.2)) if w.L > 8]
    for w in inner:                                          # plain white parapet boards
        u, wd = w.L/2, min(w.L*.8, 17.)
        w.bar(u-wd/2, u+wd/2, top2+.3, top2+3.4, -.5, 0, (244, 244, 242))
    c = np.mean(q, 0)
    y0, H = top2+.3, 13.
    P = [(c[0]+x, c[1]+z) for x, z in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    for k in range(8):                                       # lattice mast, red and white
        col = (206, 40, 36) if k % 2 == 0 else (236, 236, 232)
        a, b = y0+H*k/8, y0+H*(k+1)/8
        s0, s1 = 1-k*.07, 1-(k+1)*.07
        for i in range(4):
            (x0, z0), (x1, z1) = P[i], P[(i+1) % 4]
            A = lambda x, z, y, s: (c[0]+(x-c[0])*s, y, c[1]+(z-c[1])*s)
            m.pipe(A(x0, z0, a, s0), A(x0, z0, b, s1), .09, .09, col, n=5, mat=1)
            m.pipe(A(x0, z0, a, s0), A(x1, z1, b, s1), .045, .045, col, n=4, mat=1)
            m.pipe(A(x0, z0, b, s1), A(x1, z1, b, s1), .045, .045, col, n=4, mat=1)
    m.write("osm_28212854_Soravia", "Деловен центар Соравија")


BUILD = {"mall": mall, "towers": towers, "quay": quay, "holiday": holiday, "soravia": soravia}

if __name__ == "__main__":
    river.BUILD = BUILD
    river.main()
