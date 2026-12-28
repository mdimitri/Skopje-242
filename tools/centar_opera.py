"""National Opera and Ballet (Biro 71): white folded slabs over the hall, measured from two photographs of the river side
and one of the fly tower, on the OpenStreetMap outline.

    python tools/centar_opera.py [--world data/cache/world]
"""
import math
import sys

import numpy as np
import shapely
from shapely.geometry import Polygon, box

from centar_buildings import ring
from centar_facade import ROOT, Building, Wall
from world import World

WHITE, SHADE, STONE, GRAVEL, CAP = (232, 231, 226), (206, 205, 200), (158, 154, 146), (142, 140, 134), (190, 188, 182)
DARK, STEEL, INK, MURAL = (26, 32, 38), (70, 74, 78), (24, 24, 30), (196, 62, 60)
PLAZA = -2.05                                               # the square at the entrance, under the building's mean ground
FOOT = -3.6


def opera(path):
    q = ring(32854550)
    m = Building(q)
    o = np.array(q[3])
    e = np.subtract(q[0], q[3])
    e /= np.hypot(*e)
    f = np.array([-e[1], e[0]])
    st = [((np.array(p)-o) @ e, (np.array(p)-o) @ f) for p in q]
    ground = World(path)
    base = float(np.mean(ground.th_v(*np.array(q).T)))

    def land(x, z):
        """The game's ground, from the building's foot."""
        return ground.th(x, z)-base

    def at(s, t, h):
        """s along the hall away from the river, t across it, h over the square."""
        x, z = o+e*s+f*t
        return np.array([x, h+PLAZA, z])

    def corner(i, h):
        return at(*st[i], h)

    def slabs(P, w=3.6, h=1.7):
        """A sloping plane of concrete slabs laid in courses, each a little different in tone."""
        n = np.cross(P[1]-P[0], P[2]-P[0])
        n = n/np.linalg.norm(n)*(1 if n[1] > 0 else -1)
        a = np.cross((0, 1, 0), n)
        a /= np.linalg.norm(a)
        b = np.cross(n, a)
        poly = Polygon([((p-P[0]) @ a, (p-P[0]) @ b) for p in P])
        u0, v0, u1, v1 = poly.bounds
        rng = np.random.default_rng(round(abs(u0*31+v1*17)*10) % 99991)
        for r in range(math.floor(v0/h), math.ceil(v1/h)):
            for c in range(math.floor(u0/w)-1, math.ceil(u1/w)+1):
                x = (c+.5*(r % 2))*w
                for seam in 0, 1:                           # the slab, then the dark joint at its left and lower edge
                    cell = box(x+.05, r*h+.05, x+w, r*h+h) if not seam else box(x, r*h, x+w, r*h+h)-box(x+.05, r*h+.05, x+w, r*h+h)
                    k = rng.uniform(.93, 1.03) if not seam else .72
                    for g in shapely.get_parts(shapely.constrained_delaunay_triangles(poly & cell)):
                        if g.area > 1e-4:
                            m.face([P[0]+a*u+b*v for u, v in g.exterior.coords[:3]], tuple(min(255, int(k*c)) for c in WHITE), n)

    def flat(pts, col=GRAVEL):
        """A level or slightly tilted roof over any outline [(s, t, h), ...]."""
        H = {(round(s, 3), round(t, 3)): h for s, t, h in pts}
        for g in shapely.get_parts(shapely.constrained_delaunay_triangles(Polygon([p[:2] for p in pts]))):
            m.face([at(s, t, H[round(s, 3), round(t, 3)]) for s, t in g.exterior.coords[:3]], col, (0, 1, 0))

    def drop(a, b, foot, out, col=WHITE):
        """Vertical plane under the roof edge from a to b; `out` is a point (s, t) on its outer side."""
        A, B = at(*a), at(*b)
        n = np.array([-(B-A)[2], 0, (B-A)[0]])
        n *= 1 if n @ (at(*out, 0)-A) > 0 else -1
        lo = [np.array([p[0], foot+PLAZA, p[2]]) for p in (A, B)]
        m.face([lo[0], lo[1], B, A], col, n)

    def edge(i, j):
        a, b = np.array(q[i]), np.array(q[j])
        d = b-a
        n = np.array([d[1], -d[0]])*(1 if sum(p[0]*r[1]-r[0]*p[1] for p, r in zip(q, q[1:]+q[:1])) > 0 else -1)
        return Wall(m, a, b, (a+b)/2+n)

    def front(i, j, ha, hb, holes=(), col=WHITE, foot=FOOT, cap=True, **kw):
        """A wall of the outline whose top runs from ha to hb, with a coping."""
        w = edge(i, j)
        ya, yb = ha+PLAZA, hb+PLAZA
        w.wall(foot, min(ya, yb), list(holes), col, **kw)
        if abs(ya-yb) > .02:
            u = w.L if yb > ya else 0
            m.face([w.at(0, min(ya, yb)), w.at(w.L, min(ya, yb)), w.at(u, max(ya, yb))], col, (w.n[0], 0, w.n[1]))
        if cap and abs(ya-yb) < .02:
            w.bar(-.05, w.L+.05, ya-.12, ya+.22, -.35, .1, CAP)
        return w

    def glazing(w, u0, u1, v0, v1, step=1.5, deep=.3):
        """Holes for a run of full-height panes."""
        n = max(1, round((u1-u0)/step))
        s = (u1-u0)/n
        return [(u0+(k+.5)*s, v0, s-.14, v1-v0, False) for k in range(n)]

    # ---- the folded roof: fly tower edge A-B, front eave M-P-Q, the prow C and the slab that comes down to the west
    A, B, C, D = (38, 34.5, 22.4), (38, 56.5, 22.4), (5, 61.3, 14.6), (-3, 79, 6.7)
    M, P, Q = (2, 17.5, 8.), (5, 25, 7.7), (5, 44, 7.3)
    S17, S18, S19 = (*st[17], 6.8), (*st[18], 9.5), (38, st[19][1], 15.4)
    G, E, L, K, T3 = (29, 18.6, 13.1), (38, 34.5, 15.5), (38, 0, 10.5), (2, 17.5, 3.6), (0, 0, 4.)
    for tri in ((A, M, P), (A, P, Q), (A, Q, B), (Q, C, B), (B, C, D), (B, D, S17), (B, S17, S18), (B, S18, S19),
                (T3, K, G), (K, E, G), (T3, G, L), (L, G, E)):
        slabs([at(*p) for p in tri])
    drop(M, A, 3., (10, 10))                                 # west gable over the slab
    drop(M, P, 5., (0, 25))
    drop(P, (5, 42.4, 7.3), 5., (0, 35))
    W0, W1, W2 = (8, 46.5, 0), (8, 54, 4.6), (7.9, 64.9, 0)
    slabs([at(*W1), at(*C), at(*D)])                         # the lit cheek of the prow
    m.face([at(*C), at(*D), at(D[0]+6, D[1]-2, 6.5)], SHADE, (0, -1, 0))
    under = [at(*Q), at(*C), at(8, 61.3, 15.4), at(8, 46, 8.6)]
    m.face(under, SHADE, (0, -1, 0))
    g = Wall(m, at(*W0)[[0, 2]], at(*W2)[[0, 2]], at(-10, 55, 0)[[0, 2]])     # the glass under it
    light = m.pane()
    top = lambda u: 8.6+(15.3-8.6)*min(1, u/14.8)-max(0, u-14.8)*2.2+PLAZA
    n = 12
    for k in range(n):
        a, b = g.L*k/n, g.L*(k+1)/n
        m.face([g.at(a, 4.8+PLAZA), g.at(b, 4.8+PLAZA), g.at(b, top(b)), g.at(a, top(a))], DARK, (g.n[0], 0, g.n[1]), mat=2, light=light)
        m.face([g.at(b-.08, 4.8+PLAZA, .06), g.at(b, 4.8+PLAZA, .06), g.at(b, top(b), .06), g.at(b-.08, top(b), .06)], STEEL, (g.n[0], 0, g.n[1]))

    # ---- the fly tower's back towards the hammam: blank concrete with one band of louvres
    drop(A, B, 9., (60, 45))
    drop(B, S19, 9., (60, 65))
    drop(E, L, 9., (60, 15))
    drop(A, E, 10., (60, 34))
    back = Wall(m, at(*A)[[0, 2]], at(*B)[[0, 2]], at(60, 45, 0)[[0, 2]])
    back.bar(1.2, back.L-1.2, 15.9+PLAZA, 18.7+PLAZA, 0, .05, DARK)
    for k in range(9):
        y = 16.05+k*.3+PLAZA
        back.bar(1.2, back.L-1.2, y, y+.1, .05, .16, STEEL)
    for k in range(12):
        u = 1.2+(back.L-2.4)*k/11
        back.bar(u-.05, u+.05, 15.9+PLAZA, 18.7+PLAZA, .05, .2, STEEL)
    tip = at(38.4, 45, 22.4)
    m.pipe(tip, tip+(0, 5, 0), .05, .02, STEEL)

    # ---- the low roofs round it
    low = [((*st[i], h)) for i, h in ((3, 4.), (4, 4.), (5, 4.), (6, 4.))]+[K[:2]+(4.,)]
    flat(low)
    flat([(*st[i], 4.7) for i in (6, 7, 8, 12)]+[(*K[:2], 4.7)])
    drop((*st[6], 4.7), (*K[:2], 4.7), 3.9, (-15, 5))
    flat([(*st[8], 7.), (*st[9], 6.4), (*st[10], 6.4), (*st[11], 6.4), (*st[12], 7.)])
    drop((*st[8], 7.), (*st[12], 7.), 4.6, (-10, 15))
    flat([(*K[:2], 6.), (*st[12], 6.), (*st[13], 6.), (5, 42.5, 6.), P[:2]+(6.,)])
    drop((*K[:2], 6.6), (*st[12], 6.6), 4.6, (-12, 20))
    drop((*st[12], 6.6), (*K[:2], 6.6), 6., (10, 35))
    flat([(*st[i], 6.4) for i in (14, 15, 16, 17)])
    back_roof, wing = 10.5, 8.
    main = [(38, 0)]+[st[i] for i in (2, 1)]+[(133.4, 0)]+[st[i] for i in range(41, 18, -1)]+[(38, st[19][1])]
    flat([(*p, back_roof) for p in main])
    flat([(*st[i], wing) for i in (0, *range(50, 40, -1))]+[(133.4, 0, wing)])
    drop((133.4, 0, back_roof), (*st[41], back_roof), wing-.1, (150, 9))
    rng = np.random.default_rng(71)
    for s, t, a, b, h in ((58, 30, 9, 5, 1.6), (58, 62, 7, 7, 1.3), (82, 20, 12, 4, 1.2), (84, 45, 5, 12, 1.4), (84, 70, 10, 5, 1.8), (104, 30, 6, 6, 1.5),
                          (104, 60, 4, 10, 1.2)):
        x, y, z = at(s, t, back_roof)
        m.block(x, y, z, a, h, b, SHADE, yaw=math.atan2(e[1], e[0]))
        m.block(x, y+h, z, a+.4, .14, b+.4, CAP, yaw=math.atan2(e[1], e[0]))
        for k in range(3):
            x, y, z = at(s+rng.uniform(-9, 9), t+rng.uniform(5, 9), back_roof)
            m.block(x, y, z, 1.3, rng.uniform(.7, 1.2), 1.1, STEEL, yaw=math.atan2(e[1], e[0]))

    # ---- walls to the outside
    for i in 3, 4:
        front(i, i+1, 4., 4., col=SHADE)
        edge(i, i+1).rustic(FOOT, 1.2, [], STONE, d=.05, course=.6)
    w = front(5, 6, 4., 4.)                                  # the wall with the painted keyboard and dancers
    w.bar(.6, w.L-.6, -.55, -.1, 0, .03, INK)
    for k in range(24):
        w.bar(.65+k*(w.L-1.3)/24, .6+(k+.9)*(w.L-1.3)/24, -.52, -.13, .03, .04, WHITE)
    for k, col in enumerate((INK, MURAL, INK, MURAL)):
        u = w.L*(k+.7)/4.4
        w.prism([(u-.12, .1), (u+.12, .1), (u+.05, 1.), (u-.05, 1.)], 0, .03, col)
        w.prism([(u-.4, .35), (u+.4, .35), (u+.08, .75), (u-.08, .75)], .03, .04, col)
    front(6, 7, 4.7, 4.7)
    w = edge(7, 8)                                           # ticket office
    holes = glazing(w, .5, w.L-.4, -1.4, 1.35, 1.35)
    front(7, 8, 4.7, 4.7, holes)
    for h in holes:
        w.window(h, cols=1, rows=(.78,), frame=STEEL)
    w.bar(w.L*.3, w.L*.75, 1.5, 2.1, 0, .12, INK)
    w.text("БИЛЕТАРНИЦА", w.L*.525, 1.7, .24, .12, .15, WHITE)
    w = front(8, 9, 7., 6.4)
    for k in range(5):
        u = 3.2+k*(w.L-5.4)/4
        w.surround((u, .6, 1.9, 2.2, False), CAP, .07, .06, sill=False)
        w.bar(u-.95, u+.95, .6, 2.8, 0, .02, SHADE)
    porch = portal(m, edge(9, 10), land)
    front(10, 11, 6.4, 6.4)
    for i, h in (11, 7.), (12, 6.6), (13, 4.9):              # foyer glass round the forecourt
        w = edge(i, i+1)
        holes = glazing(w, .7, w.L-.7, -.6, 2.2)
        front(i, i+1, h, h, holes, cap=i != 13)
        for h_ in holes:
            w.window(h_, cols=1, rows=(.75,), frame=STEEL)
    w = edge(14, 15)
    holes = glazing(w, .6, w.L*.55, -1.3, 2.4, 1.4)
    front(14, 15, 6.4, 6.4, holes)
    for h in holes:
        w.window(h, cols=1, rows=(.75,), frame=STEEL)
    for i in 15, 16:
        front(i, i+1, 6.4, 6.4)
    front(17, 18, 6.8, 9.5)
    w = front(18, 19, 9.5, 15.6)
    for i, h in [(i, back_roof) for i in range(19, 41)]+[(i, wing) for i in range(41, 50)]+[(50, wing)]:
        w = edge(i, i+1 if i < 50 else 0)
        holes = service(w, h+PLAZA)
        front(i, i+1 if i < 50 else 0, h, h, holes)
        for h_ in holes:
            w.window(h_, cols=2, rows=(.7,), frame=STEEL)
    for i, j, ha, hb, u0 in ((0, 1, wing, wing, 0), (1, 2, back_roof, back_roof, 0), (2, 3, back_roof, back_roof, 0)):
        w = edge(i, j)
        if i == 0:                                           # low annex, then the workshops, up to corner 1
            cut = (152.4-133.4)
            low_, high = service(w, wing+PLAZA, 0, cut), service(w, back_roof+PLAZA, cut, w.L)
            w.wall(FOOT, wing+PLAZA, low_, WHITE, u1=cut)
            w.wall(FOOT, back_roof+PLAZA, high, WHITE, u0=cut)
            w.bar(0, cut, wing+PLAZA-.12, wing+PLAZA+.22, -.35, .1, CAP)
            w.bar(cut, w.L, back_roof+PLAZA-.12, back_roof+PLAZA+.22, -.35, .1, CAP)
            holes = low_+high
        elif i == 1:
            front(1, 2, ha, hb)
            holes = []
        else:                                                # from the workshops down the edge of the slab
            cut = w.L-38
            holes = service(w, back_roof+PLAZA, 0, cut)
            w.wall(FOOT, back_roof+PLAZA, holes, WHITE, u1=cut)
            w.bar(0, cut, back_roof+PLAZA-.12, back_roof+PLAZA+.22, -.35, .1, CAP)
            m.face([w.at(cut, FOOT), w.at(w.L, FOOT), w.at(w.L, 4+PLAZA), w.at(cut, back_roof+PLAZA)], WHITE, (w.n[0], 0, w.n[1]))
            w.rustic(FOOT, 1.2, [], STONE, d=.05, course=.6, u0=cut, u1=w.L)
        for h_ in holes:
            w.window(h_, cols=2, rows=(.7,), frame=STEEL)
    m.write("osm_32854550_National_Opera", "Македонска опера и балет", noSkirt=True, porch=porch)


def service(w, top, u0=0., u1=None):
    """High windows of the workshops and dressing rooms, in one or two rows."""
    u1 = w.L if u1 is None else u1
    if u1-u0 < 6:
        return []
    n = max(1, round((u1-u0-2)/3.6))
    s = (u1-u0-2)/n
    rows = [1.9, 5.3] if top > 7.5 else [2.2]
    return [(u0+1+(k+.5)*s, v, 2.3, 1.5, False) for k in range(n) for v in rows]


def portal(m, w, land):
    """The entrance: a white frame with the sign, a porch that narrows towards the glass doors, a marble wall beside it."""
    y1, top = 2.3, 6.4+PLAZA
    a, b, deep = 1.0, w.L-2.9, 11.
    A, B = a+4., b-8.2                                       # the porch at the doors
    foot = lambda u, d: land(*np.array(w.at(u, 0, d))[[0, 2]])
    w.wall(FOOT, y1, [], WHITE, u1=a)
    w.wall(FOOT, y1, [], WHITE, u0=b)
    w.wall(y1, top, [], WHITE)
    w.bar(-.05, w.L+.05, top-.12, top+.22, -.35, .1, CAP)
    for i in range(12):                                      # paving on the ground as it lies
        for k in range(10):
            P = [(a+(b-a)*x/12+((A-a)*(1-x/12)+(B-b)*x/12)*z/10, -deep*z/10) for x, z in ((i, k), (i+1, k), (i+1, k+1), (i, k+1))]
            m.face([w.at(u, foot(u, d)+.05, d) for u, d in P], STONE if (i+k) % 2 else tuple(int(c*.95) for c in STONE), (0, 1, 0))
    y2 = y1-.5
    x = np.subtract(w.at(1, 0), w.at(0, 0))
    m.face([w.at(a, y1), w.at(b, y1), w.at(B, y2, -deep), w.at(A, y2, -deep)], SHADE, (0, -1, 0))
    m.face([w.at(a, FOOT), w.at(A, FOOT, -deep), w.at(A, y2, -deep), w.at(a, y1)], SHADE, x)
    m.face([w.at(b, FOOT), w.at(B, FOOT, -deep), w.at(B, y2, -deep), w.at(b, y1)], WHITE, -x)
    light = m.pane()
    for i in range(1, 12):                                   # small round lamps in the ceiling
        for k in range(1, 10):
            f, z = i/12, k/10
            u = a+(b-a)*f+((A-a)*(1-f)+(B-b)*f)*z
            x0, y, z0 = w.at(u, y1-.5*z-.012, -deep*z)
            m.block(x0, y-.02, z0, .12, .02, .12, WHITE, mat=2, light=light)
    y0 = max(foot(A, -deep), foot(B, -deep))+.06
    n = 8
    s = (B-A)/n
    for k in range(n):
        w.window((A+(k+.5)*s, y0, s-.1, y2-y0, False), 0., d=-deep+.12, cols=1, rows=(.68,), frame=STEEL, glass=DARK)
        if k in (1, 3, 5):
            w.bar(A+(k+1)*s-.12, A+(k+1)*s-.07, y0+.9, y0+1.5, -deep+.2, -deep+.27, CAP)
    w.bar(A, B, FOOT, y0, -deep, -deep+.3, STONE)
    u0, d0, h = b-(b-a)*.52, -.9, 1.75                       # marble wall
    n = 9
    for k in range(n):
        p, q = u0+(b-u0)*k/n, u0+(b-u0)*(k+1)/n
        y = PLAZA+h
        w.bar(p, q-.02, FOOT, y, d0, d0+.4, SHADE)
        for r in range(1, 5):
            w.bar(p, q, y-r*.42, y-r*.42+.02, d0+.4, d0+.405, STONE, ends=False)
    w.bar(u0-.04, b, PLAZA+h, PLAZA+h+.08, d0-.05, d0+.45, CAP)
    for k in range(int((b-u0)/.5)+1):
        px, _, pz = w.at(u0+.2+k*.5, 0, d0+.2)
        m.solid(px, pz, .3, FOOT, PLAZA+h)
    c = w.L*.54
    w.text("МАКЕДОНСКА ОПЕРА И БАЛЕТ", c, 3.1, .82, 0, .12, INK)
    w.text("MACEDONIAN OPERA AND BALLET", c, 2.5, .42, 0, .1, INK)
    w.bar(1.5, 3.5, 2.42, 3.92, 0, .08, INK)
    for k, u in enumerate((1.9, 2.3, 2.7, 3.1)):
        w.bar(u-.05, u+.05, 2.8, 3.3+.12*k, .08, .1, WHITE)
        w.prism([(u+.13*math.cos(i*math.tau/8), 2.8+.1*math.sin(i*math.tau/8)) for i in range(8)], .08, .1, MURAL if k == 1 else WHITE)
    return [[round(float(v), 2) for v in np.array(w.at(u, 0, d))[[0, 2]]] for u, d in ((a, 0), (A, -deep), (B, -deep), (b, 0))]


if __name__ == "__main__":
    opera(sys.argv[sys.argv.index("--world")+1] if "--world" in sys.argv else str(ROOT/"data/cache/world"))
