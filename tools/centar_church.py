"""The church of Saints Constantine and Helena and its bell tower, modelled from photographs.

    python tools/centar_church.py [--world data/cache/world]
"""
import math

import numpy as np
import shapely as sh

import centar_river as river
from centar_buildings import ring
from centar_facade import Building, Wall
from centar_gtc import plate

STONE, JOINT, CORD = (212, 202, 182), (150, 138, 116), (148, 116, 68)
GOLD, NET, DOOR, PAPER = (214, 166, 54), (168, 122, 34), (206, 146, 52), (196, 178, 138)
RAW, RAW_D, DARK = (190, 186, 177), (152, 148, 141), (44, 44, 48)
MID, ARM, HALF, HIGH = (230., 433.65), 16.7, 4.52, 17.4    # centre of the cross, reach and half width of its arms, their cornice
NICHE = .3


def hole(h, grow=0.):
    c, lo, w, hh, arched = h
    if not arched:
        return sh.box(c-w/2-grow, lo, c+w/2+grow, lo+hh+grow)
    a = np.linspace(0, math.pi, 13)
    r = w/2+grow
    return sh.Polygon([(c+r, lo), *((c+r*math.cos(q), lo+hh-w/2+r*math.sin(q)) for q in a), (c-r, lo)])


def stones(w, area, seed, pitch=1., d=.03):
    """Irregular slabs with open joints, as on the real church."""
    rng = np.random.default_rng(seed)
    u0, v0, u1, v1 = area.bounds
    n, k = max(1, round((u1-u0)/pitch))+2, max(1, round((v1-v0)/pitch))+2
    g = np.stack(np.meshgrid(np.arange(n)-.5, np.arange(k)-.5), -1).reshape(-1, 2)+rng.uniform(-.36, .36, (n*k, 2))
    p = sh.MultiPoint(g*pitch+(u0, v0))
    for c in sh.voronoi_polygons(p, extend_to=area.envelope.buffer(2)).geoms:
        c = c.buffer(-.022, join_style="mitre").intersection(area)
        col = tuple(int(x*q) for x, q in zip(STONE, rng.uniform(.9, 1.07)*rng.uniform(.985, 1.015, 3)))
        for t in (t for q in sh.get_parts(c).tolist() if q.geom_type == "Polygon" and q.area > .02
                  for t in ([q] if len(q.exterior.coords) < 6 and not q.interiors else sh.constrained_delaunay_triangles(q.simplify(.02)).geoms)):
            pts = list(t.exterior.coords)[:-1]
            o = w.normal(np.mean([u for u, _ in pts]))
            for i in range(1, len(pts)-1):
                w.m.face([w.at(*x, d) for x in (pts[0], pts[i], pts[i+1])], col, (o[0], 0, o[1]))


def clad(w, v0, v1, holes=(), seed=1, d=0., depth=NICHE, cord=True, u0=0., u1=None, pitch=1.):
    """Stone wall between v0 and v1 with niches; what fills a niche is up to the caller."""
    u1 = w.L if u1 is None else u1
    w.wall(v0, v1, holes, JOINT, u0=u0, u1=u1, depth=depth, d=d, reveal=CORD)
    stones(w, sh.box(u0, v0, u1, v1)-sh.union_all([hole(h, .16 if cord else 0.) for h in holes]), seed, pitch, d+.03)
    for h in holes if cord else ():
        w.archivolt(h, CORD, width=.14, d=.09, key=False, base=d)
        for s in -1, 1:
            u = h[0]+s*(h[2]/2+.07)
            if u0 < u-.07 and u+.07 < u1:
                w.bar(u-.07, u+.07, h[1], h[1]+h[3]-h[2]/2, d, d+.09, CORD, ends=False)


def cornice(w, v, u0=None, u1=None, d=0.):
    u0, u1 = 0. if u0 is None else u0, w.L if u1 is None else u1
    w.bar(u0, u1, v-.32, v-.16, d, d+.1, CORD)
    w.bar(u0, u1, v-.16, v+.1, d-.4, d+.2, STONE)
    w.bar(u0, u1, v+.1, v+.2, d-.4, d+.28, CORD)


def saint(w, u, v, h, d, robe, cloak):
    """Mosaic figure: robe, cloak, hands, face and halo."""
    k = h/1.9
    disc = lambda y, r, n=14: [(u+r*k*math.cos(a), v+(y+r*math.sin(a))*k) for a in np.linspace(0, math.tau, n+1)[:-1]]
    P = lambda q: [(u+x*k, v+y*k) for x, y in q]
    w.prism(disc(1.68, .23), d, d+.02, (222, 178, 72))
    w.prism(P([(-.3, 0), (.3, 0), (.27, 1.3), (.15, 1.48), (-.15, 1.48), (-.27, 1.3)]), d, d+.03, cloak)
    w.prism(P([(-.13, .02), (.13, .02), (.09, 1.42), (-.09, 1.42)]), d, d+.045, robe)
    for y in .35, .8:
        w.prism(P([(-.13, y), (.13, y), (.12, y+.07), (-.12, y+.07)]), d, d+.055, (222, 178, 72))
    w.prism(P([(-.2, .98), (.02, 1.06), (.02, 1.13), (-.2, 1.08)]), d, d+.055, (196, 148, 112))
    w.prism(disc(1.63, .115, 10), d, d+.045, (110, 78, 56))
    w.prism(disc(1.62, .085, 10), d, d+.055, (206, 160, 124))


def pierced(w, u, v0, v1, d, r=.3):
    """Stone discs with a flower of holes, one above the other."""
    n = max(1, int((v1-v0)/(r*2.7)))
    for i in range(n):
        v = v0+(v1-v0)*(i+.5)/n
        ring_ = lambda k, m=12, c=(0., 0.): [(u+c[0]+k*math.cos(a), v+c[1]+k*math.sin(a)) for a in np.linspace(0, math.tau, m+1)[:-1]]
        w.prism(ring_(r), d, d+.05, STONE)
        for a in np.linspace(0, math.tau, 7)[:-1]:
            w.prism(ring_(r*.2, 6, (r*.62*math.cos(a), r*.62*math.sin(a))), d+.05, d+.056, DARK)
        w.prism(ring_(r*.2, 6), d+.05, d+.056, DARK)


def dome(m, c, y, r, rise, a0=0., a1=math.tau, n=16, cross=None):
    """Gilded dome under a net of ribs, with a cross on top."""
    full = a1-a0 > 6.2
    P = lambda a, q, k=1.: (c[0]+r*k*math.cos(q)*math.cos(a), y+rise*k*math.sin(q), c[1]+r*k*math.cos(q)*math.sin(a))
    A, Q = np.linspace(a0, a1, n+1), np.linspace(0, math.pi/2, 9)
    for a, b in zip(A, A[1:]):
        for p, q in zip(Q, Q[1:]):
            o = np.subtract(P((a+b)/2, (p+q)/2), (c[0], y, c[1]))
            m.face([P(a, p), P(b, p), P(b, q), P(a, q)] if q < 1.57 else [P(a, p), P(b, p), P((a+b)/2, q)], GOLD, o, mat=1)
    step = (a1-a0)/n
    for i in range(n):
        for j in range(6):
            for s in 1, -1:
                a = A[i]+step*(j % 2)/2
                if full or a0 <= min(a, a+s*step/2) and max(a, a+s*step/2) <= a1+1e-6:
                    m.pipe(P(a, Q[j], 1.005), P(a+s*step/2, Q[j+1], 1.005), .05, .05, NET, n=4, mat=1, cap0=False, cap1=False)
    if cross:
        top = y+rise
        m.turned(*c, [(.34, top-.1), (.2, top+.25), (.26, top+.42), (.06, top+.62)], GOLD, n=10, mat=1)
        m.block(c[0], top+.5, c[1], .11, cross, .11, GOLD, mat=1)
        for v, k in (.72, .62), (.5, .34):
            m.block(c[0], top+.5+cross*v, c[1], .11, .11, cross*k, GOLD, mat=1)


def drum(m, c, r, y, high, bays, rise, seed, cross):
    """Round lantern: a window under a double arch in every bay and a cornice that swings over them."""
    w = Wall(m, 0, math.tau, centre=c, r=r)
    s = w.L/bays
    outer = [(s*(k+.5), y+.5, s*.66, high-.75, True) for k in range(bays)]
    clad(w, y, y+high, outer, seed, pitch=.62)
    for h in outer:
        inner = (h[0], y+.95, s*.36, high-1.75, True)
        w.wall(y+.4, y+high-.15, [inner], STONE, u0=h[0]-s*.36, u1=h[0]+s*.36, depth=.2, d=-NICHE, reveal=CORD)
        w.archivolt(inner, CORD, width=.09, d=.06, key=False, base=-NICHE)
        w.window(inner, depth=.2, d=-NICHE, cols=2, rows=(.33, .66), frame=STONE)
        a = np.linspace(0, math.pi, 11)
        line = [(h[0]-s/2*math.cos(q), y+high+rise*math.sin(q)) for q in a]
        for p, q in zip(line, line[1:]):
            w.prism([(p[0], y+high), (q[0], y+high), q, p], -.5, .02, STONE)
            w.prism([(p[0], p[1]-.05), (q[0], q[1]-.05), (q[0], q[1]+.16), (p[0], p[1]+.16)], -.5, .22, CORD)
    dome(m, c, y+high-.05, r-.12, r*.74, n=bays*2, cross=cross)


def apse(m, c, r, a0, a1, high, bays, seed):
    w = Wall(m, a0, a1, centre=c, r=r)
    s = w.L/bays
    niches = [(s*(k+.5), .8, s*.6, high-2.2, True) for k in range(bays)]
    clad(w, -1., high, niches, seed, pitch=.85)
    for h in niches:
        w.quad(h[0]-h[2]/2, h[0]+h[2]/2, h[1], h[1]+h[3], -NICHE, STONE)
        pierced(w, h[0], h[1]+2.6, h[1]+h[3]-.5, -NICHE, r=min(.3, h[2]*.32))
        a = np.linspace(0, math.pi, 9)
        line = [(h[0]-s/2*math.cos(q), high+.34*math.sin(q)) for q in a]
        for p, q in zip(line, line[1:]):
            w.prism([(p[0], high-.15), (q[0], high-.15), q, p], -.6, .06, STONE)
            w.prism([(p[0], p[1]-.05), (q[0], q[1]-.05), (q[0], q[1]+.14), (p[0], p[1]+.14)], -.6, .26, CORD)
    dome(m, c, high-.05, r-.1, r*.6, a0, a1, n=bays*2)


def church():
    m = Building(ring(1551877723))
    c = np.array(MID)
    for k, yaw in enumerate((0, math.pi/2, math.pi, 3*math.pi/2)):     # the four arms: east, south, west, north
        t, s = np.array([math.cos(yaw), math.sin(yaw)]), np.array([-math.sin(yaw), math.cos(yaw)])
        P = lambda f, r: c+t*f+s*r
        end = Wall(m, P(ARM, -HALF), P(ARM, HALF), out=P(ARM+9, 0))
        L, u = end.L, end.L/2
        if k:
            big, door = (u, 0., 5.1, 13.4, True), (u, 0., 3.2, 7.3, True)
            clad(end, -1., HIGH, [big], 10+k)
            end.wall(0, 13.4, [door], PAPER, u0=u-2.55, u1=u+2.55, depth=.35, d=-NICHE, reveal=CORD)
            end.archivolt(door, CORD, width=.2, d=.12, key=False, base=-NICHE)
            for q in -1, 1:                                 # door leaves of light wood, the arch over them too
                end.bar(u+q*.8-.76, u+q*.8+.76, 0, 5.6, -NICHE-.35, -NICHE-.25, DOOR)
                for v in .5, 2.2, 3.9:
                    end.bar(u+q*.8-.55, u+q*.8+.55, v, v+1.4, -NICHE-.25, -NICHE-.2, (188, 128, 42))
                end.bar(u+q*.16-.04, u+q*.16+.04, 1.9, 2.9, -NICHE-.2, -NICHE-.08, GOLD, mat=1)
                saint(end, u+q*1.45, 7.1, 4.2, -NICHE, ((150, 40, 38), (190, 172, 120))[q > 0], ((52, 66, 104), (112, 34, 44))[q > 0])
            end.prism([(x, v+5.6-.02) for x, v in [(u+1.6*math.cos(a), 1.6*math.sin(a)) for a in np.linspace(0, math.pi, 13)]], -NICHE-.35, -NICHE-.3, DOOR)
            end.bar(u-.09, u+.09, 7.7, 12.3, -NICHE, -NICHE+.12, DARK)
            end.bar(u-.62, u+.62, 10.7, 10.88, -NICHE, -NICHE+.12, DARK)
            m.light += 1
        else:
            clad(end, -1., HIGH, [], 10)
        cornice(end, HIGH)
        for q in -1, 1:                                     # flanks, half hidden behind the corner apses
            w = Wall(m, P(ARM, q*HALF), P(HALF, q*HALF), out=P(9, q*30))
            tall, small = (4.75, 0., 6.6, 14.3, True), (3.0, .8, 1.9, 7.6, True)
            clad(w, -1., HIGH, [tall], 20+4*k+q)
            clad(w, 0., 14.3, [small], 40+4*k+q, d=-NICHE, u0=1.45, u1=8.05)
            w.quad(2.05, 3.95, .8, 8.4, -2*NICHE, PAPER)
            saint(w, 3., 3.2, 4., -2*NICHE, ((186, 166, 120), (140, 48, 44))[q > 0], ((96, 44, 52), (60, 84, 78))[q > 0])
            cornice(w, HIGH)
        roof = sh.Polygon([P(HALF-.1, -HALF), P(ARM, -HALF), P(ARM, HALF), P(HALF-.1, HALF)])
        plate(m, roof, HIGH-.2, HIGH+.04, (176, 168, 150))
        drum(m, tuple(P(ARM-HALF, 0)), 4.1, HIGH, 4.6, 8, .75, 60+k, 2.3)
        w = Wall(m, P(HALF, -HALF), P(HALF, HALF), out=P(9, 0))
        clad(w, HIGH, 23.2, [], 70+k)                       # the raised middle
        cornice(w, 23.2)
        a = yaw+math.pi/4                                   # corner apse
        q = c+np.array([math.copysign(6.45, math.cos(a)), math.copysign(6., math.sin(a))])
        apse(m, tuple(q), 5.55, a-1.35, a+1.35, 11.4, 6, 80+k)
    apse(m, (c[0]+ARM-.1, c[1]), 3.1, -math.pi/2, math.pi/2, 9.4, 5, 90)
    plate(m, sh.box(c[0]-HALF, c[1]-HALF, c[0]+HALF, c[1]+HALF), 23., 23.25, (176, 168, 150))
    drum(m, MID, 4.3, 23.2, 5., 8, .8, 99, 2.7)
    m.write("osm_1551877723_St_Constantine_Helena", "Црква Св. Константин и Елена", noSkirt=True)


def yard(world):
    """The paved square round the church and its bell tower, up to the pavements and the neighbours."""
    own = [sh.make_valid(sh.Polygon(ring(k))) for k in (1551877723, 1551858829)]
    area = sh.union_all(own).convex_hull.buffer(9, join_style="mitre")
    near = [sh.make_valid(sh.Polygon(b["ring"])) for b in world.buildings if area.intersects(sh.box(*b["bb"]))]
    street = [sh.LineString(r["pts"]).buffer(r["w"]/2+3.4, cap_style="flat") for r in world.roads if r["drive"] and not r["tunnel"]]
    area = area-sh.union_all(near).buffer(-.4)-sh.union_all(street)
    return max(sh.get_parts(area.buffer(-.8).buffer(.8, join_style="mitre")).tolist(), key=lambda q: q.area)


class Lean(Wall):
    """Side of the tower that leans in as it goes up."""

    def __init__(self, m, c, yaw, side, foot, top, high):
        n, t = np.array([math.cos(yaw), math.sin(yaw)]), np.array([-math.sin(yaw), math.cos(yaw)])
        super().__init__(m, c+n*foot-t*side/2, c+n*foot+t*side/2, out=c+n*99)
        self.foot, self.k = foot, (foot-top)/foot/high

    def at(self, u, v, d=0.):
        k = 1-self.k*max(v, 0)
        x, z = self.a+self.t*(self.L/2+(u-self.L/2)*k)+self.n*(d-self.foot*(1-k))
        return x, v, z


def tower():
    """Bell tower of raw board-marked concrete: eight leaning sides, arched openings and a vaulted belfry."""
    q = np.array(ring(1551858829))
    c, y = q[:4].mean(0), 38.
    m = Building(ring(1551858829))
    yaw = math.atan2(*(q[1]-q[0])[::-1])
    foot, top = 4.9, 3.15
    side = 2*foot*math.tan(math.pi/8)
    for i in range(8):
        w = Lean(m, c, yaw+i*math.pi/4, side, foot, top, y)
        u = w.L/2
        rows = [(u, 13.6, 1.75, 4.2, True), (u, 21.6, 1.35, 3.6, True), (u, 27.3, 1.0, 1.5, True), (u, 30.8, 1.0, 1.5, True)]
        if i % 2 == 0:
            rows += [(u, 35.6, 1.5, .55, False)]
        w.wall(-1., y, rows, RAW, depth=.45, reveal=RAW_D)
        for h in rows:
            w.quad(h[0]-h[2]/2, h[0]+h[2]/2, h[1], h[1]+h[3], -.45, DARK)
        for v in np.arange(1.2, y, 1.2):                    # boards and corner ribs
            if not any(h[1]-.1 < v < h[1]+h[3]+.1 for h in rows):
                w.bar(0, w.L, v-.025, v+.025, 0, .03, RAW_D, ends=False)
        for v0, v1 in ((0, 12.6), (12.6, 20.4), (20.4, 26.2), (26.2, y)):
            for s in 0, w.L:                                # facets that fold in towards the next ring of windows
                w.prism([(s, v0+.3), (abs(s-.95), v0+.3), (s, v1-.3)], 0, .1, RAW_D)
        if i == 0:
            w.bar(u-.75, u+.75, 0, 2.5, 0, .1, (70, 66, 60))
    t = lambda k: np.array([math.cos(yaw+k*math.pi/2), math.sin(yaw+k*math.pi/2)])
    b, r = 3.15, 2.05
    plate(m, sh.Polygon([c+(t(i//2) if i % 2 == 0 else (t(i//2)+t(i//2+1))/math.sqrt(2))@np.eye(2)*b*1.08 for i in range(8)]), y-.3, y, RAW)
    for i in range(4):                                      # belfry: open arches on four sides under two crossing vaults
        n, s = t(i), t(i+1)
        w = Wall(m, c+n*b-s*r, c+n*b+s*r, out=c+n*99)
        h = (w.L/2, y, 3.1, 3.2, False)
        w.wall(y, y+3.6, [h], RAW, depth=.4, reveal=RAW_D)
        a = np.linspace(0, math.pi, 13)
        arc = [(w.L/2+r*math.cos(q), y+3.6+r*math.sin(q)) for q in a]
        w.prism(arc, -.4, 0, RAW)
        w.prism([(w.L/2+(x-w.L/2)*.72, y+3.6+(v-y-3.6)*.72) for x, v in arc], 0, .06, RAW_D)
        w.bar(.1, w.L-.1, y, y+1., -.3, -.18, RAW_D)
        for (u0, v0), (u1, v1) in zip(arc, arc[1:]):
            o = w.t*((u0+u1)/2-w.L/2)
            m.face([w.at(u0, v0, .12), w.at(u1, v1, .12), w.at(u1, v1, -b), w.at(u0, v0, -b)], RAW, (o[0], (v0+v1)/2-y-3.6, o[1]))
        g = Wall(m, c+n*b+s*r, c+s*b+n*r, out=c+(n+s)*99)   # the slanting corners
        g.quad(0, g.L, y, y+3.6, 0, RAW)
        m.face([(*p[:1], y+3.6, *p[1:]) for p in (c+n*b+s*r, c+s*b+n*r, c+n*r+s*r)], RAW, (0, 1, 0))
    m.pipe((c[0]-1.9, y+3.1, c[1]), (c[0]+1.9, y+3.1, c[1]), .1, .1, DARK, n=6, mat=1)
    m.turned(*c, [(.95, y+1.2), (.86, y+1.35), (.62, y+1.9), (.5, y+2.5), (.3, y+2.85), (.08, y+3.05)], (120, 92, 48), n=16, mat=1)
    m.write("osm_1551858829_Bell_Tower", "Камбанарија на Св. Константин и Елена", noSkirt=True)


if __name__ == "__main__":
    river.BUILD = {"church": church, "tower": tower}
    river.main()
