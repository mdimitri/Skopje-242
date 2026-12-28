"""The Archaeological Museum with the State Archives and the Constitutional Court in its two rotundas: one colonnade on
three OpenStreetMap outlines. Sizes come from two photographs whose cameras were solved together with the columns.

    python tools/centar_museum.py [archives museum court]
"""
import math
import random
import sys

import numpy as np

from centar_buildings import ring
from centar_facade import Building, Wall

LIME, WARM, SHADE, GROOVE = (226, 219, 206), (218, 208, 192), (196, 187, 174), (128, 120, 110)
DARK, BAR, LEAD, SLATE = (26, 29, 32), (44, 46, 48), (74, 76, 82), (62, 66, 74)
MID = np.array([536.475, 52.325])                            # halfway between the rotundas
S, T = np.array([.73364174, .67953646]), np.array([-.67953646, .73364174])     # along the front, towards the river
FOOT, TOP = 1.4, 17.9                                        # height of the pedestal tops; column height over them
R = 38.81                                                    # MID to the centre of a rotunda
COLUMNS = [1.85-.47*k for k in range(9)]                     # round a rotunda, from the axis that points away from MID
WINGS = [(31.37, 10.46), (25.7, 11.07), (20.04, 11.68)]
PORTICO = [((k-2.5)*5.66, 15.9) for k in range(6)]
BACK = 9.6                                                   # the wall behind the portico
GLASS_R = 8.2


def P(s, t):
    return tuple(MID+S*s+T*t)


def neck(s):
    """Glass behind the columns of a wing."""
    return 9.4-(s-18)*.136


JOIN = next(s for s in np.arange(31, 38, .02) if math.hypot(R-s, neck(s)) <= GLASS_R)     # where it meets the round glass
REAR = next(s for s in np.arange(29, 38, .02) if math.hypot(R-s, 5.2+(s-18)*.1) <= GLASS_R)


def shell(side):
    """The walls people bump into: the glass and not the columns before it."""
    a, b = math.atan2(neck(JOIN), JOIN-R), -math.atan2(5.2+(REAR-18)*.1, REAR-R)
    arc = [(R+GLASS_R*math.cos(q), GLASS_R*math.sin(q)) for q in np.linspace(a, b, 24)]
    return [P(side*s, t) for s, t in [(18, 9.4), *arc, (18, -5.2)]]


def museum_shell():
    half = [(13.7, BACK), (13.7, 13.1), (15.5, 13.1), (15.5, 9.4), (18, 9.4), (18, -9.2)]
    return [P(s, t) for s, t in [(-s, t) for s, t in half[::-1]]+half]


class Model(Building):
    def __init__(self, way, base, foot=FOOT):
        super().__init__(ring(way))
        self.base = base
        self.y = foot-base                                   # height 0 of the walls here is the top of the pedestals

    def face(self, pts, col, out, **kw):
        super().face([(x, y+self.y, z) for x, y, z in pts], col, out, **kw)

    def block(self, x, y, z, *a, **kw):
        super().block(x, y+self.y, z, *a, **kw)

    def turned(self, x, z, prof, col, **kw):
        super().turned(x, z, [(r, y+self.y) for r, y in prof], col, **kw)

    def pipe(self, a, b, *r, **kw):
        super().pipe((a[0], a[1]+self.y, a[2]), (b[0], b[1]+self.y, b[2]), *r, **kw)

    def ball(self, c, *a, **kw):
        super().ball((c[0], c[1]+self.y, c[2]), *a, **kw)

    def flat(self, pts, col, up=1):
        """Convex polygon [(s, t, v), ...] in world axes of the front."""
        q = [(*P(s, t), v) for s, t, v in pts]
        q = [(x, v, z) for x, z, v in q]
        for i in range(1, len(q)-1):
            self.face([q[0], q[i], q[i+1]], col, (0, up, 0))


def shaft(m, x, z, levels, col=LIME, n=44):
    """Fluted shaft through [(height, radius), ...]."""
    a, i = np.arange(n)*math.tau/n, np.arange(n)
    k, j = np.where(i % 2, .925, 1.), (i+1) % n
    v = np.concatenate([np.column_stack((x-m.cx+q*k*np.cos(a), np.full(n, y+m.y), z-m.cz+q*k*np.sin(a))) for y, q in levels])
    tris = np.concatenate([np.concatenate((np.column_stack((i, n+i, n+j)), np.column_stack((i, n+j, j))))+n*e for e in range(len(levels)-1)])
    m.add_mesh(v.astype(np.float32), tris.astype(np.uint32), col)


def column(m, x, z, out, ground):
    """Fluted Ionic column on its pedestal; `out` is the direction it faces."""
    yaw = math.atan2(out[1], out[0])
    lo = ground-FOOT-.25
    for w, a, b in ((3.3, lo, lo+.7), (2.8, lo+.7, -.32), (3.2, -.32, 0)):
        m.block(x, a, z, w, b-a, w, WARM, yaw=yaw)
    for s, t in ((1.41, 0), (-1.41, 0), (0, 1.41), (0, -1.41)):      # sunk panels
        c, d = math.cos(yaw), math.sin(yaw)
        m.block(x+s*c-t*d, lo+1., z+s*d+t*c, .05 if s else 1.9, -.75-lo-1., 1.9 if s else .05, LIME, yaw=yaw)
    m.solid(x, z, 1.6, lo+FOOT-m.base, FOOT-m.base+TOP)
    r = 1.02
    m.block(x, 0, z, 2.5, .25, 2.5, LIME, yaw=yaw)
    m.turned(x, z, [(1.2, .25), (1.27, .38), (1.2, .5), (1.08, .56), (1.08, .66), (1.17, .74), (1.12, .86), (r, .95)], LIME, n=28, cap_bot=False, cap_top=False)
    shaft(m, x, z, [(.95, r), (7, .99), (TOP-1.25, .87)])
    m.turned(x, z, [(.87, TOP-1.25), (.95, TOP-1.15), (.87, TOP-1.05), (.9, TOP-.95), (1.25, TOP-.55), (1.2, TOP-.3)], LIME, n=24, cap_bot=False)
    o, side = np.array(out), np.array([-out[1], out[0]])
    for q in -1, 1:                                          # volutes, their rolls run from front to back
        c = np.array((x, z))+side*q*1.18
        a, b = c+o*1.1, c-o*1.1
        m.pipe((a[0], TOP-.72, a[1]), (b[0], TOP-.72, b[1]), .47, .47, LIME, n=16)
        for e in a, b:
            f = o if e is a else -o
            m.pipe((*(e+f*0)[:1], TOP-.72, e[1]), (e[0]+f[0]*.05, TOP-.72, e[1]+f[1]*.05), .33, .3, SHADE, n=14)
            m.pipe((e[0], TOP-.72, e[1]), (e[0]+f[0]*.1, TOP-.72, e[1]+f[1]*.1), .15, .13, LIME, n=10)
    m.block(x, TOP-.42, z, 2.1, .2, 2.5, LIME, yaw=yaw)
    m.block(x, TOP-.22, z, 2.35, .22, 2.75, LIME, yaw=yaw)


def dentils(w, v, h, u0, u1, d, pitch=.62):
    n = max(1, round((u1-u0)/pitch))
    for k in range(n):
        c = u0+(u1-u0)*(k+.5)/n
        w.bar(c-.17, c+.17, v, v+h, 0, d, LIME)


def entablature(w, marks, back=-2.1, u0=0., u1=None):
    """Architrave, frieze with triglyphs at `marks` and dentils, on the wall over the columns; returns its top."""
    u1 = w.L if u1 is None else u1
    v = TOP
    w.quad(u0, u1, v, v+2.6, -.04, GROOVE)
    for a, b, d in (0, .84, 0), (.88, 1.7, .03), (1.74, 2.55, .06):
        w.bar(u0, u1, v+a, v+b, back, d, LIME)
    w.cornice(v+2.55, [(.1, .16), (.12, .26)], WARM, u0, u1, back=back)
    w.bar(u0, u1, v+2.77, v+5., back, 0, LIME)
    for u in marks:
        for k in -1, 0, 1:
            w.bar(u+k*.42-.15, u+k*.42+.15, v+2.77, v+4.72, 0, .13, LIME)
        w.quad(u-.6, u+.6, v+2.77, v+4.72, .02, SHADE)
        w.bar(u-.68, u+.68, v+4.72, v+4.9, 0, .2, LIME)
        w.bar(u-.66, u+.66, v+2.32, v+2.5, .06, .2, LIME)
        for k in range(6):
            w.bar(u-.55+k*.22-.06, u-.55+k*.22+.06, v+2.1, v+2.32, .06, .17, LIME)
    w.cornice(v+4.98, [(.1, .16), (.12, .28)], WARM, u0, u1, back=back)
    w.bar(u0, u1, v+5.2, v+5.8, back, .1, WARM)
    dentils(w, v+5.24, .5, u0, u1, .5)
    return w.cornice(v+5.8, [(.12, .62), (.16, .74)], LIME, u0, u1, back=back)


def curtain(m, w, u0, u1, v0, v1, pitch=1.05, row=1.55, seed=1):
    """Dark reflecting glass in thin bars; a few panes are lit at night."""
    rng = random.Random(seed)
    cols, rows = max(1, round((u1-u0)/pitch)), max(1, round((v1-v0)/row))
    for c in range(cols):
        for r in range(rows):
            lit = rng.random() < .05                         # only these mirror the sky, the rest stays dark as in the photographs
            w.quad(u0+(u1-u0)*c/cols, u0+(u1-u0)*(c+1)/cols, v0+(v1-v0)*r/rows, v0+(v1-v0)*(r+1)/rows, 0,
                   tuple(int(q*rng.uniform(.85, 1.35)) for q in DARK), mat=2 if lit else 0, light=m.pane() if lit else 0)
    for c in range(cols+1):
        u = u0+(u1-u0)*c/cols
        w.bar(max(u0, u-.03), min(u1, u+.03), v0, v1, 0, .06, BAR, ends=False)
    for r in range(rows+1):
        v = v0+(v1-v0)*r/rows
        w.bar(u0, u1, v-.03, v+.03, 0, .06, BAR, ends=False)


def rotunda(way, name, address, side, base, ground):
    m = Model(way, base)
    c = P(side*R, 0)

    def local(q):                                            # angle from the axis that points away from the museum
        return math.atan2(S[1], S[0])+(q if side > 0 else math.pi-q)

    def drum(q0, q1, r):
        return Wall(m, local(q0), local(q1), centre=c, r=r)

    def at(s, t):
        return P(side*s, t)
    # ---- the round colonnade
    low = min(ground(*p) for p in m.ring)-FOOT-.4
    for q in COLUMNS:
        a = local(q)
        x, z = c[0]+10.45*math.cos(a), c[1]+10.45*math.sin(a)
        column(m, x, z, (math.cos(a), math.sin(a)), ground(x, z))
    qa, qb = math.atan2(neck(JOIN), JOIN-R), -math.atan2(5.2+(REAR-18)*.1, REAR-R)
    g = drum(qa, qb, GLASS_R)
    curtain(m, g, 0, g.L, low, TOP+.3, seed=way)
    m.turned(*c, [(9.4, TOP+.3), (GLASS_R-.3, TOP+.3)], WARM, n=64, smooth=False, cap_top=False, cap_bot=False)
    m.turned(*c, [(GLASS_R-.3, TOP+.28), (9.4, TOP+.28)], WARM, n=64, smooth=False, cap_top=False, cap_bot=False)
    w = drum(math.pi, -math.pi, 11.4)
    marks = [(math.pi-q)*11.4 for q in [1.85+.47*k for k in range(1, 3)]+COLUMNS+[-1.91-.47*k for k in range(1, 3)]]
    v = entablature(w, marks)
    w.bar(0, w.L, v, v+.7, -1, .3, LIME)
    n = 26
    for k in range(n):                                       # brackets under the wide cornice
        u = w.L*(k+.5)/n
        w.bar(u-.32, u+.32, v+.22, v+.7, .3, 2.1, LIME)
        w.bar(u-.32, u+.32, v+.02, v+.22, .3, 1.2, LIME)
    v = w.cornice(v+.7, [(.12, 2.2), (.42, 2.45), (.16, 2.6), (.14, 2.5)], LIME, back=-2)
    m.turned(*c, [(14.0, v), (5.5, v+.25)], SHADE, n=64, smooth=False, cap_top=False, cap_bot=False)
    # ---- drum and dome
    d = drum(math.pi, -math.pi, 6.45)
    k = 14
    holes = [((i+.5)*d.L/k, v+1.35, 1.35, 1.65, False) for i in range(k)]
    d.wall(v, v+4.1, holes, LIME, depth=.3)
    d.bar(0, d.L, v, v+.75, 0, .22, WARM)
    for h in holes:
        d.window(h, .3, cols=2, rows=(), frame=LIME, glass=(48, 62, 78))
        d.surround(h, WARM, .22, .12)
        d.surround((h[0], h[1]-.2, h[2]+.7, h[3]+.55, False), LIME, .16, .07, sill=False)
        u = h[0]+d.L/k/2
        d.bar(u-.4, u+.4, v+.75, v+4.1, 0, .16, LIME)
        d.bar(u-.2, u+.2, v+4.1, v+4.45, 0, .75, LIME)
    v = d.cornice(v+4.1, [(.12, .25), (.23, .4), (.12, .85), (.3, 1.), (.14, 1.1)], LIME, back=-1.2)
    dome = [(6.25*math.cos(q)**.96, v+5.5*math.sin(q)) for q in np.linspace(0, math.pi/2-.05, 12)]
    m.turned(*c, [(7.4, v), (6.25, v+.12)], SHADE, n=48, smooth=False, cap_top=False, cap_bot=False)
    m.turned(*c, [*dome, (.02, v+5.5)], LEAD, n=56, cap_bot=False, cap_top=False)
    for i in range(56):                                      # standing seams
        a = math.tau*i/56
        o = np.array((math.cos(a), math.sin(a)))
        for (r0, y0), (r1, y1) in zip(dome[:-3:2], dome[2::2]):
            p, q, e = np.array(c)+o*(r0+.05), np.array(c)+o*(r1+.05), np.array((-o[1], o[0]))*.05
            m.face([(*(p-e)[:1], y0+.03, (p-e)[1]), ((p+e)[0], y0+.03, (p+e)[1]), ((q+e)[0], y1+.03, (q+e)[1]), ((q-e)[0], y1+.03, (q-e)[1])],
                   (92, 94, 100), (o[0], 1, o[1]))
    m.turned(*c, [(.5, v+5.35), (.45, v+5.75), (.14, v+5.9), (.11, v+9), (.07, v+13.6), (.12, v+13.7), (.02, v+13.9)], (120, 62, 48), n=10, cap_bot=False)
    m.flag(c[0], v+13.4+m.y, c[1], 2.4)
    # ---- the wing up to the portico
    for s, t in WINGS:
        x, z = at(s, t)
        column(m, x, z, tuple(T), ground(x, z))
    out = tuple(np.array(at(24, 40)))
    g = Wall(m, at(15.5, neck(15.5)), at(JOIN, neck(JOIN)), out=out)
    curtain(m, g, 0, g.L, low, TOP+.3, seed=way+1)

    def line(s):
        return 10.46+(31.37-s)*.1108+.95
    a, b = 33.6, 15.1
    w = Wall(m, at(a, line(a)), at(b, line(b)), out=out)
    v = entablature(w, [(a-s)*1.006 for s, _ in WINGS])
    v = w.cornice(v, [(.3, .5), (.35, .62), (.12, .5)], LIME, back=-1.5)
    r = Wall(m, at(a, line(a)), at(a, 8.5), out=at(60, 8))   # its end beside the round part
    for y0, y1 in (TOP, TOP+5.), (TOP+5., v):
        r.quad(0, r.L, y0, y1, 0, LIME)
    m.flat([(side*q, t, TOP+.3) for q, t in ((a, line(a)-2), (b, line(b)-2), (b, neck(b)-.2), (JOIN, neck(JOIN)-.2))], WARM, -1)
    m.flat([(side*q, t, v-.05) for q, t in ((a+1, line(a)), (15, line(15)), (15, -5.1), (a+1, -6.8))], SHADE)
    # ---- the plain back
    w = Wall(m, at(18, -5.2), at(REAR, -5.2-(REAR-18)*.1), out=at(24, -40))
    holes = [((i+.5)*w.L/4, y, 1.5, 2.2, False) for i in range(4) for y in np.arange(-.6, TOP, 3.7)]
    w.wall(low, v, holes, LIME, depth=.25)
    for h in holes:
        w.window(h, .25, cols=2, rows=(.7,), frame=BAR, glass=(40, 48, 56), lit=(h[1] > 0))
        w.surround(h, WARM, .2, .08)
    w.bar(0, w.L, low, -1.6, 0, .12, WARM)
    w.cornice(TOP, [(.5, .1), (.2, .22)], WARM)
    w.cornice(v-.9, [(.25, .3), (.4, .5), (.25, .4)], LIME)
    m.write(name, address, noSkirt=True, walls=shell(side))


def figure(m, w, u, v, h, d, seated=False):
    """One robed figure of the pediment."""
    n = w.normal(u)
    for du, dv, a, b, e in ((0, .3, .2, .34, .2), (0, .62, .16, .22, .17), (0, .9, .085, .11, .09), (-.17, .6, .06, .2, .07), (.17, .6, .06, .2, .07)):
        x, y, z = w.at(u+du*h, v+dv*h, d)
        m.ball((x, y, z), (0, 1, 0), a*h, b*h, e*h, LIME, st=6, sl=9)
    if seated:
        x, y, z = w.at(u, v+.3*h, d+.25*h)
        m.block(x, y-.3*h, z, .3*h, .5*h, .5*h, LIME, yaw=math.atan2(n[1], n[0]))


def museum(ground):
    m = Model(229930502, BASE["museum"])
    low = min(ground(*p) for p in m.ring)-FOOT-.4
    for s, t in PORTICO:
        x, z = P(s, t)
        column(m, x, z, tuple(T), ground(x, z))
    river = P(0, 60)
    # ---- entablature of the portico: front and two sides
    f, X = 16.85, 15.2
    w = Wall(m, P(-X, f), P(X, f), out=river)
    v = entablature(w, [s+X for s, _ in PORTICO])
    flanks = [Wall(m, P(q*X, f), P(q*X, 11.5), out=P(q*60, 0)) for q in (-1, 1)]
    for q in flanks:
        entablature(q, [.95])
    walls = [w, *flanks]
    top = v+2.35
    for q in walls:
        q.bar(0, q.L, v, top, -2.1, .12, LIME)
        q.bar(0, q.L, top, top+.65, -2.1, .3, LIME)
        n = round(q.L/2.55)
        for k in range(n+1):
            u = .35+(q.L-.7)*k/n
            q.bar(u-.3, u+.3, top+.2, top+.65, .3, 1.9, LIME)
            q.bar(u-.3, u+.3, top, top+.2, .3, 1.1, LIME)
    w.text("АРХЕОЛОШКИ МУЗЕЈ НА МАКЕДОНИЈА", X, v+.75, .95, .12, .2, (62, 60, 58))
    e = top+.65                                              # eaves
    over = 2.4
    for q in -1, 1:
        g = Wall(m, P(q*X, f+over), P(q*X, -9.2), out=P(q*60, 0))
        g.cornice(e, [(.14, over-.35), (.45, over-.1), (.2, over)], LIME, back=-2)
    w.cornice(e, [(.14, over-.35), (.45, over-.1)], LIME, u0=-over, u1=2*X+over, back=-1)
    e += .59
    W, rise = X+over, 7.7                                    # half width and height of the pediment

    def slope(u):
        return e+rise*(1-abs(u-X)/W)
    for g in w, Wall(m, P(X, -9.2), P(-X, -9.2), out=P(0, -60)):
        g.prism([(X-W, e), (X+W, e), (X, e+rise)], -1.2, -.5 if g is w else 0, LIME)
        for q in -1, 1:
            o = X+q*W
            d0, d1 = (-.6, over) if g is w else (-.6, .3)
            g.prism([(o, e-.05), (X, slope(X)-.05), (X, slope(X)+.75), (o, e+.35)], d0, d1, LIME)
            if g is not w:
                continue
            g.prism([(o-q*1.6, e), (X, slope(X)-.75), (X, slope(X)), (o, e)], -.55, .35, LIME)
            for k in range(26):
                u = o-q*(2.6+k*(W-2.9)/26)
                y = slope(u)-1.05
                g.prism([(u-.16, y-.16*rise/W*q*-1), (u+.16, y+.16*rise/W*q*-1), (u+.16, y+.45), (u-.16, y+.45)], -.5, -.12, LIME)
    for q in -1, 1:                                          # slate roof with seams
        for col, r in ((SLATE, 0),):
            a, b = P(q*W, f+over), P(q*W, -9.5)
            c, d = P(0, f+over), P(0, -9.5)
            y0, y1 = e+.36, e+rise+.76
            m.face([(a[0], y0, a[1]), (b[0], y0, b[1]), (d[0], y1, d[1]), (c[0], y1, c[1])], col, (q*S[0], 2, q*S[1]))
        for k in range(30):
            t = f+over-.9-k*.93
            a, b, o = np.array(P(q*W, t)), np.array(P(0, t)), T*.04
            m.face([(*(a-o)[:1], e+.41, (a-o)[1]), ((a+o)[0], e+.41, (a+o)[1]), ((b+o)[0], e+rise+.81, (b+o)[1]), ((b-o)[0], e+rise+.81, (b-o)[1])],
                   (84, 88, 96), (q*S[0], 2, q*S[1]))
    for u, y, h, s in ((0, .15, 3.7, True), (-1.9, .15, 2.9, False), (1.9, .15, 2.9, False), (-3.6, .15, 2.3, False), (3.6, .15, 2.3, False),
                       (-5.2, .1, 1.7, True), (5.2, .1, 1.7, True), (-6.7, .1, 1.2, True), (6.7, .1, 1.2, True)):
        figure(m, w, X+u, e+y, h, -.3, s)
    w.prism([(X-8, e), (X+8, e), (X+4.6, e+1.7), (X+1, e+3.4), (X-1, e+3.4), (X-4.6, e+1.7)], -.5, -.32, WARM)
    for t in 14.5, -5.:                                      # poles on the ridge
        x, z = P(0, t)
        m.turned(x, z, [(.3, e+rise+.5), (.28, e+rise+1), (.1, e+rise+1.2), (.06, e+rise+8.5), (.02, e+rise+8.7)], (120, 62, 48), n=8, cap_bot=False)
    x, z = P(0, 14.5)
    m.flag(x, e+rise+8.3+m.y, z, 2.4)
    # ---- inside the portico
    b = Wall(m, P(-13.7, BACK), P(13.7, BACK), out=river)
    gaps = [((k+.5)*b.L/5, low, 2.7, 13.2-low, False) for k in range(5)]
    b.wall(low, TOP+.3, gaps, LIME, depth=.8)
    for h in gaps:
        q = Wall(m, b.at(h[0]-h[2]/2, 0, -.8)[::2], b.at(h[0]+h[2]/2, 0, -.8)[::2], out=river)
        curtain(m, q, 0, q.L, low, 13.2, 1.3, 1.9, seed=int(h[0]*7))
    for k in range(6):
        u = min(max(k*b.L/5, .8), b.L-.8)
        b.bar(u-.75, u+.75, low, .1, 0, .75, WARM)
        b.bar(u-.6, u+.6, .1, 12.2, 0, .55, LIME)
        b.bar(u-.8, u+.8, 12.2, 12.5, 0, .7, LIME)
        for q in -1, 1:
            x, y, z = b.at(u+q*.68, 12.75, .75)
            x1, _, z1 = b.at(u+q*.68, 0, .1)
            m.pipe((x, y, z), (x1, y, z1), .3, .3, LIME, n=12)
        b.bar(u-.85, u+.85, 13., 13.2, 0, .8, LIME)
    b.cornice(13.2, [(.7, .5), (.7, .55), (.2, .75)], LIME)
    b.cornice(16.4, [(.4, .3), (.3, .5), (.8, .35)], LIME)
    for k in range(5):
        u = (k+.5)*b.L/5
        for j in -1, 0, 1:
            b.bar(u+j*.42-.15, u+j*.42+.15, 14.95, 16.2, 0, .12, LIME)
    for k, s in ((1, "МУЗЕЈ"), (3, "MUSEUM")):               # the long banners between the pilasters
        u = (k+.5)*b.L/5
        b.bar(u-1.25, u+1.25, .6, 10.6, -.1, 0, (82, 58, 112))
        b.text(s, u, 8.9, .5, 0, .03, (232, 226, 214))
        b.prism([(u-.75, 1.6), (u+.75, 1.6), (u+.6, 3.2), (u+.35, 4.9), (u-.35, 4.9), (u-.6, 3.2)], 0, .03, (206, 196, 180))
        b.bar(u-.9, u+.9, 7.9, 8.0, 0, .03, (232, 226, 214))
    u = b.L/2                                                # the doors
    g = ground(*P(0, BACK))-FOOT
    b.bar(u-1.35, u+1.35, g+3.3, g+3.6, -.8, .1, WARM)
    for k in -1, 1:
        b.bar(u+k*.66-.6, u+k*.66+.6, g+.03, g+3.3, -.8, -.68, (92, 66, 42))
        b.quad(u+k*.66-.42, u+k*.66+.42, g+.5, g+3., -.67, (60, 66, 70), mat=2, light=m.pane())
    m.flat([(-15., f-1.9, TOP+.32), (15., f-1.9, TOP+.32), (15., BACK, TOP+.32), (-15., BACK, TOP+.32)], WARM, -1)
    for s in range(6):                                       # beams of the ceiling
        a, c = P((s-2.5)*5.4, f-1.9), P((s-2.5)*5.4, BACK)
        q = Wall(m, a, c, out=P(60, 0))
        q.bar(0, q.L, TOP-.1, TOP+.34, -.35, .35, LIME, ends=False)
    for q in -1, 1:                                          # the piers that end the wings
        for a, c, o in (((q*13.7, BACK), (q*13.7, 13.1), (0, 11)), ((q*13.7, 13.1), (q*15.5, 13.1), (0, 60)), ((q*15.5, 13.1), (q*15.5, 8.4), (q*60, 11))):
            r = Wall(m, P(*a), P(*c), out=P(*o))
            r.quad(0, r.L, low, TOP+.4, 0, LIME)
            r.bar(-.1, r.L+.1, low, -.3, 0, .14, WARM)
            r.bar(-.15, r.L+.15, -.3, 0, 0, .2, WARM)
            r.bar(-.1, r.L+.1, TOP-1.1, TOP-.8, 0, .12, LIME)
            r.bar(-.15, r.L+.15, TOP-.3, TOP, 0, .2, LIME)
    # ---- body over the wings and the back
    for q in -1, 1:
        g = Wall(m, P(q*X, 12), P(q*X, -9.2), out=P(q*60, 0))
        g.quad(0, g.L, TOP, e, 0, LIME)
        g.bar(0, g.L, e-.9, e-.55, 0, .3, LIME)
        g = Wall(m, P(q*18, -5.0), P(q*18, -9.2), out=P(q*60, -7))
        g.quad(0, g.L, low, TOP+6.7, 0, LIME)
        m.flat([(q*X, -4.9, TOP+6.7), (q*18, -4.9, TOP+6.7), (q*18, -9.2, TOP+6.7), (q*X, -9.2, TOP+6.7)], SHADE)
    g = Wall(m, P(18, -9.2), P(-18, -9.2), out=P(0, -60))
    holes = [((k+.5)*g.L/9, y, 1.7, 2.3, False) for k in range(9) for y in np.arange(-.6, TOP, 3.7) if not (k == 4 and y < 0)]
    door = (g.L/2, low, 3.2, 3.4-low, False)
    g.wall(low, TOP+6.7, holes+[door], LIME, depth=.3)
    g.window(door, .3, cols=2, rows=(.8,), frame=BAR, glass=(40, 48, 56))
    for h in holes:
        g.window(h, .3, cols=2, rows=(.7,), frame=BAR, glass=(40, 48, 56))
        g.surround(h, WARM, .22, .1)
    for k in range(10):
        u = min(max(k*g.L/9, .55), g.L-.55)
        g.bar(u-.5, u+.5, low, TOP, 0, .3, LIME)
        g.bar(u-.62, u+.62, TOP-.5, TOP, 0, .42, LIME)
    g.bar(0, door[0]-1.7, low, -1.6, 0, .36, WARM)
    g.bar(door[0]+1.7, g.L, low, -1.6, 0, .36, WARM)
    g.cornice(TOP, [(1.2, .3), (1.2, .34), (.2, .6), (2.2, .3), (.2, .6), (.5, .4), (.3, .9), (.4, 1.1), (.2, 1.)], LIME)
    g.quad(18-X, 18+X, TOP+6.7, e, 0, LIME)
    g.bar(18-X, 18+X, e-.9, e-.55, 0, .3, LIME)
    m.write("osm_229930502_Archaeological_Museum", "Археолошки музеј на Македонија", noSkirt=True, walls=museum_shell())


BASE = {}


def main():
    import os
    os.environ["SK242_ULTRA_BLD"] = "0"
    args = sys.argv[1:]
    from centar_facade import ROOT
    path = str(ROOT/"data"/"cache"/"world")
    if "--world" in args:
        k = args.index("--world")
        path = args[k+1]
        del args[k:k+2]
    import world
    W = world.World(path)
    for key, way in ("archives", 1562150984), ("museum", 229930502), ("court", 1562150985):
        BASE[key] = float(np.mean(W.th_v(*np.array(ring(way)).T)))

    def ground(x, z):
        return float(W.th_v(np.array([x]), np.array([z]))[0])
    for key in args or BASE:
        if key == "museum":
            museum(ground)
        elif key == "archives":
            rotunda(1562150984, "osm_1562150984_State_Archives", "Државен архив на Македонија", -1, BASE[key], ground)
        else:
            rotunda(1562150985, "osm_1562150985_Constitutional_Court", "Уставен суд на Македонија", 1, BASE[key], ground)


if __name__ == "__main__":
    main()
