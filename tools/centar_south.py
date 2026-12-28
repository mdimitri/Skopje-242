"""The south and east side of the square modelled from photographs: the City Gallery, the Pelister corner and its long row of flats.

    python tools/centar_south.py [pelagonija gallery pelister flats arm offices tower] [--world data/cache/world]
"""
import copy
import math
import random
import sys

import numpy as np
import shapely as sh

import centar_core as core
from centar_core import dentils, model, roof
from centar_facade import ROOT, Wall
from centar_gtc import Signs
from centar_ministries import pilaster, walls

TRAV, SAND, ROSE, YELLOW = (222, 206, 166), (206, 186, 144), (190, 168, 146), (228, 206, 150)
CREAM, WARM, SALMON, TERRA = (226, 216, 196), (216, 204, 180), (222, 182, 144), (184, 134, 100)
DARK, GLASS, GREY, IRON = (52, 48, 46), (44, 56, 70), (128, 126, 122), (34, 32, 32)
RED, WHITE, CANVAS = (190, 28, 34), (232, 230, 224), (222, 212, 160)


def wall(m, a, b):
    """The wall from a to b of an outline, its outer side away from the middle of the building."""
    e = np.subtract(b, a)
    n = np.array([e[1], -e[0]])
    mid = np.add(a, b)/2
    return Wall(m, a, b, mid+n*(-1 if n @ (np.array([m.cx, m.cz])-mid) > 0 else 1))


def line(w, u0, u1, v, h, d0, d1, col, pitch=.42):
    """Balusters between a foot and a handrail."""
    w.bar(u0, u1, v, v+.14, d0, d1, col)
    w.bar(u0, u1, v+h-.14, v+h, d0-.03, d1+.03, col)
    n = max(1, round((u1-u0)/pitch))
    for k in range(n):
        x, _, z = w.at(u0+(u1-u0)*(k+.5)/n, 0, (d0+d1)/2)
        w.m.turned(x, z, [(.06, v+.14), (.11, v+h*.38), (.05, v+h*.68), (.08, v+h-.14)], col, n=6, cap_bot=False, cap_top=False)


def balcony(w, c, half, v, d, col, h=.95):
    """Stone balcony with corner posts and balusters."""
    w.bar(c-half, c+half, v-.18, v, 0, d+.08, col)
    line(w, c-half+.2, c+half-.2, v, h, d-.16, d, col, .3)
    for s in -1, 1:
        u = c+s*(half-.13)
        w.bar(u-.13, u+.13, v, v+h+.04, 0, d+.03, col)


def rail(w, c, half, v, d=.12, h=.9):
    """Black iron rail in front of a french window."""
    for y in v+.08, v+h:
        w.bar(c-half, c+half, y-.03, y+.03, d-.03, d+.03, IRON)
    for u in np.linspace(c-half, c+half, max(3, round(half*2/.16))):
        w.bar(u-.014, u+.014, v+.08, v+h, d-.014, d+.014, IRON, ends=False)


def machines(m, room, y, seed, n):
    """Plant on a flat roof."""
    rng = random.Random(seed)
    x0, z0, x1, z1 = room.bounds
    for _ in range(n):
        p = rng.uniform(x0, x1), rng.uniform(z0, z1)
        if room.contains(sh.Point(p)):
            m.block(p[0], y, p[1], *rng.choice(((2.4, 1.6, 1.2, (186, 188, 188)), (1.2, 1., .8, (190, 192, 192)), (3., 2.3, 3.4, WARM))), yaw=.72)


# ---------------------------------------------------------------- City Gallery (the NAMA department store)

def gallery():
    m, low = model(28212898)
    q = m.ring
    lights = Signs(m.cx, m.cz)                               # what glows is a model of its own, see centar_gtc.Signs
    lights.dy = m.base+m.y

    def lit(w):
        w = copy.copy(w)
        w.m = lights
        return w, dict(light=lights.pane())
    G, B, E, T = 4.3, 5.1, 14.5, 16.4                        # arcade, foot of the giant order, its entablature, terrace

    def bay(w, c, s, kind):
        """One axis of the two upper floors and the shop front under it."""
        hw = min(1.5, s*.42)
        if kind == "arch":
            tall = [(c, B+.75, hw, 3.1, True), (c, 10.6, hw, 3.1, True)]
        else:
            tall = [(c, B+.9, hw, 2.5, False), (c, 10.6, hw, 2.6, False)]
        w.wall(B, E, tall, TRAV, u0=c-s/2, u1=c+s/2, depth=.35)
        for k, h in enumerate(tall):
            w.window(h, .35, cols=2, rows=(.68,), frame=DARK, glass=GLASS)
            if kind == "arch":
                w.archivolt(h, SAND, .2, .12)
                for x in -hw/2-.1, hw/2+.1:
                    w.bar(c+x-.1, c+x+.1, h[1], h[1]+h[3]-hw/2, 0, .12, SAND)
            else:
                w.surround(h, SAND, .18, .1, sill=False, hood="flat")
            if k:
                w.bar(c-hw*.72, c+hw*.72, 9.55, 10.6, 0, .5, SAND)      # box balcony on brackets
                w.bar(c-hw*.8, c+hw*.8, 10.5, 10.68, 0, .6, TRAV)
                w.bar(c-hw*.55, c+hw*.55, 9.75, 10.35, .5, .54, TRAV)
                for x in -hw*.55, hw*.55:
                    w.bar(c+x-.12, c+x+.12, 9.15, 9.55, 0, .36, SAND)
            else:
                line(w, c-hw*.62, c+hw*.62, B+.02, .72, .06, .2, SAND, .26)
        g = (c, low+.02, s-.9, 3.6-low, True) if kind == "arch" else (c, low+.02, s-.5, 3.1-low, False)
        w.wall(low, G, [g], TRAV, u0=c-s/2, u1=c+s/2, depth=.5)
        w.window(g, .5, cols=3, rows=(.72,), frame=DARK, glass=GLASS)
        if kind == "arch":
            w.archivolt(g, SAND, .22, .1)

    def giant(w, u):
        """Rose half column of the giant order on a pedestal, a short pair of columns under it."""
        w.bar(u-.42, u+.42, B, B+.8, 0, .5, SAND)
        w.column(u, B+.8, E-B-.8, .3, ROSE, d=.14, n=12)
        x, _, z = w.at(u, 0, .12)
        m.turned(x, z, [(.3, low), (.3, low+.5), (.24, low+.62), (.2, G-.5), (.3, G-.2), (.3, G)], WHITE, n=10)

    def crown(w, end=None):
        w.cornice(G, [(.2, .18), (.18, .42), (.16, .5), (.26, .3)], SAND, 0, end)
        w.cornice(E, [(.4, .34), (.5, .3), (.12, .4)], TRAV, 0, end)
        dentils(w, 0, end or w.L, E+1.02, .26, .55, SAND, .5, .25)
        w.cornice(E+1.02, [(.26, .36), (.18, .75), (.16, .86), (.28, .5)], SAND, 0, end)

    def statue(w, u):
        """White draped figure as high as the arcade, between two arches."""
        x, _, z = w.at(u, 0, .36)
        n = w.normal(u)
        yaw, side = math.atan2(n[1], n[0]), 1 if int(u*7) % 2 else -1
        foot = low+.75
        k = (G-.3-foot)/3.3
        T = lambda f, v, y: (x+(n[0]*f-n[1]*v)*k, foot+y*k, z+(n[1]*f+n[0]*v)*k)
        w.bar(u-.38, u+.38, low, foot, 0, .74, SAND)
        m.turned(x, z, [(r*k, foot+y*k) for r, y in ((.33, 0), (.26, 1.), (.23, 1.6), (.26, 1.95), (.19, 2.25), (.25, 2.6), (.1, 2.82), (.075, 2.92))], WHITE, n=12, scale_x=.72, yaw=yaw, cap_bot=False)
        m.ball(T(.02, 0, 3.1), (0, 1, 0), .2*k, .15*k, .14*k, WHITE, st=6, sl=9)
        m.ball(T(-.08, 0, 3.16), (0, 1, 0), .13*k, .14*k, .15*k, (214, 212, 206), st=5, sl=8)
        for v in -.16, -.05, .07, .17:                       # folds
            m.pipe(T(.23, v, .02), T(.15, v*.6-side*.05, 2.), .05*k, .03*k, WHITE, n=5)
        for v, elbow, hand in ((side, T(.06, side*.36, 2.05), T(.24, side*.1, 2.25)), (-side, T(.02, -side*.33, 2.), T(.14, -side*.27, 1.45))):
            m.pipe(T(0, v*.22, 2.55), elbow, .08*k, .07*k, WHITE, n=6)
            m.pipe(elbow, hand, .07*k, .045*k, WHITE, n=6)

    # ---- the front to the square: the corner, two bays, the screen, two square-headed bays under a relief; then the older house
    f = wall(m, q[6], q[8])
    L = f.L
    end = 35.6
    crown(f, end)
    f.wall(low, E, [], TRAV, u0=0, u1=.95)
    bay(f, 2.75, 3.6, "square")
    s = 3.9
    for k in range(2):
        bay(f, 4.55+s*(k+.5), s, "arch")
    a, b = 4.55+2*s, 27.2
    f.wall(B, E, [], TRAV, u0=a, u1=b)
    n = 4
    shops = [(a+(b-a)*(k+.5)/n, low+.02, (b-a)/n-.7, 3.2-low, False) for k in range(n)]
    f.wall(low, G, shops, TRAV, u0=a, u1=b, depth=.5)
    for h in shops:
        f.window(h, .5, cols=3, rows=(.72,), frame=DARK, glass=GLASS)
    f.bar(a+.5, b-.5, B+.25, E-.25, 0, .4, DARK)             # the giant screen
    g, kw = lit(f)
    f.bar(a+.7, b-.7, B+.45, E-1.3, .4, .42, (178, 18, 96))
    g.text("СКОПЈЕ 242", (a+b)/2, B+4.3, 1.3, .42, .46, WHITE, **kw)
    g.text("ПЛОШТАД МАКЕДОНИЈА", (a+b)/2, B+2.6, .62, .42, .45, WHITE, **kw)
    for k in range(9):                                       # canvas awning over the terrace of the café
        u0, u1 = a+.3+(b-a-.6)*k/9, a+.3+(b-a-.6)*(k+1)/9
        P = [f.at(u0, 3.95, .1), f.at(u1, 3.95, .1), f.at(u1, 3.1, 2.4), f.at(u0, 3.1, 2.4)]
        for up in 1, -1:
            m.face(P, CANVAS if k % 2 else (240, 234, 214), (0, up, 0))
        f.quad(u0, u1, 2.85, 3.1, 2.4, CANVAS if k % 2 else (240, 234, 214))
    e, d = b+8.4, 4.2
    for k in range(2):
        bay(f, b+d*(k+.5), d, "square")
    f.prism([(b+d-3.2*math.cos(t), T-.1+2.*math.sin(t)) for t in np.linspace(0, math.pi, 14)], -.4, .5, SAND)
    rng = random.Random(4)
    for _ in range(16):
        t, r = rng.uniform(.3, 2.84), rng.uniform(.1, .8)
        m.ball(f.at(b+d-3*r*math.cos(t), T+.15+1.7*r*math.sin(t), .5), (0, 1, 0), .32, .24, .16, TRAV, st=4, sl=7)
    for u in (.35, .95, 4.4, 5., 4.55+s-.3, 4.55+s+.3, a+.05, b-.05, b+d, e-.35):
        giant(f, u)
    for u in 4.55+s-.75, 4.55+s+.75:
        statue(f, u)

    # ---- the older house beside it, still with its concrete bands: a grey metal front, a terrace, three rows of windows set back
    P, S = 10.9, 2.3
    k = 6
    s2 = (L-e)/k
    shops = [(e+s2*(i+.5), low+.02, s2-.3, 3.3-low, False) for i in range(k)]
    f.wall(low, P, shops, (150, 152, 150), u0=e, u1=L, depth=.6)
    for h in shops:
        f.window(h, .6, cols=2, rows=(.75,), frame=DARK, glass=GLASS)
    for u in np.arange(e+.6, L, .62):                        # upright ribs of the metal sheets
        f.bar(u-.04, u+.04, 4.7, P-.7, 0, .1, (176, 178, 176), ends=False)
    f.bar(e, L, 4.3, 4.7, 0, .2, (110, 112, 112))
    f.bar(e, L, P-.6, P+.9, -.25, .16, (160, 158, 150))
    for i in range(k):                                       # dark awnings of the cafes
        u0, u1 = e+s2*i+.1, e+s2*(i+1)-.1
        for up in 1, -1:
            m.face([f.at(u0, 4.1, .1), f.at(u1, 4.1, .1), f.at(u1, 3.2, 2.2), f.at(u0, 3.2, 2.2)], (74, 36, 40), (0, up, 0))
        f.quad(u0, u1, 2.95, 3.2, 2.2, (74, 36, 40))

    # ---- the front that bends into the street: the corner, four bays, the entrance under square-headed bays, then one bay a facet
    r = wall(m, q[5], q[6])
    crown(r)
    r.wall(low, E, [], TRAV, u0=r.L-.95, u1=r.L)
    bay(r, r.L-2.75, 3.6, "square")
    s = (r.L-4.55)/4
    for k in range(4):
        bay(r, s*(k+.5), s, "arch")
    for u in (.05, s*2-.3, s*2+.3, r.L-5., r.L-4.4, r.L-.95, r.L-.35):
        giant(r, u)
    for u in s-.35, s+.35, 3*s-.35, 3*s+.35:
        statue(r, u)
    for i in (4, 3, 2, 1, 0, *range(40, 33, -1)):
        w = wall(m, q[i], q[(i+1) % len(q)])
        crown(w)
        if i in (2, 3):
            bay(w, w.L/2, w.L, "square")
            w.bar(.1, w.L-.1, 3.15, 3.95, 0, .3, DARK)
        else:
            bay(w, w.L/2, w.L, "arch")
        giant(w, .02)

    # ---- the plain back
    for i in range(8, 34):
        w = wall(m, q[i], q[i+1])
        n = round(w.L/3.6) if w.L > 2.1 else 0
        holes = [((k+.5)*w.L/n, y, 1.5, h, False) for k in range(n) for y, h in ((low+.5, 2.4), (6.2, 2.), (10.9, 2.))]
        u = S if i == 8 else 0                               # beside the terrace this wall is lower
        w.wall(low, P, [h for h in holes if h[1] < 10], SAND, depth=.25)
        w.wall(P, T, [h for h in holes if h[1] > 10], SAND, u0=u, depth=.25) if i == 8 else w.wall(P, T, [], SAND)
        for h in holes:
            w.window(h, .25, cols=2, rows=(), frame=DARK, glass=GLASS)
        w.bar(0, w.L, G, G+.35, 0, .12, TRAV)
        w.cornice(T-.4, [(.2, .2), (.2, .35)], TRAV, u, w.L)
        w.quad(u, w.L, T-.6, T, -.3, SAND)

    # ---- two more storeys, set back behind the cornice
    c, x, z = np.array(q[6]), f.t, -r.t
    strip = sh.Polygon([c+x*e-z*2, c+x*(L+2)-z*2, c+x*(L+2)+z*S, c+x*e+z*S])
    roof(m, [tuple(p) for p in sh.orient_polygons(sh.Polygon(q)-strip).exterior.coords[:-1]], T-.25, GREY)
    roof(m, [tuple(p) for p in sh.orient_polygons(sh.Polygon(q) & strip).exterior.coords[:-1]], P, GREY)
    m.face([f.at(e, P, 0), f.at(e, T, 0), f.at(e, T, -S), f.at(e, P, -S)], TRAV, (x[0], 0, x[1]))
    box = sh.Polygon([c, c+x*L, c+x*L+z*30, c+z*30])
    top = sh.orient_polygons(sh.Polygon(q).buffer(-2.3, join_style="mitre") & box).simplify(.4)
    ring = [tuple(p) for p in list(top.exterior.coords)[:-1]]
    for w in walls(m, ring):
        if abs(w.t @ x) > .99 and abs((np.array(w.a)-c) @ z-S) < .3:      # the side to the square
            k0, k1 = sorted(float((w.a+w.t*u-c) @ x) for u in (0, w.L))
            w = wall(m, c+x*k0+z*S, c+x*e+z*S)
            g = wall(m, c+x*e+z*S, c+x*k1+z*S)
            n = round(g.L/1.35)
            rows = [((i+.5)*g.L/n, y, .95, 1.45, False) for i in range(n) for y in (13.1, 16.2, 19.2)]
            g.wall(P, 22.2, rows, (206, 196, 172), depth=.3)
            for h in rows:
                g.window(h, .3, cols=1, rows=(), frame=(96, 92, 86), glass=GLASS)
            for y in 12.6, 15.7, 18.7:
                g.bar(0, g.L, y, y+.32, 0, .22, (190, 180, 156))
            g.bar(0, g.L, 11.3, 12.5, 0, .3, (44, 70, 132))              # blue band over the terrace
            g.cornice(21.6, [(.5, .3), (.45, .12)], (190, 180, 156))
            for u in g.L*.32, g.L*.95:                                   # legs and frame of the roof board
                g.bar(u-.1, u+.1, 22.5, 24., -.5, -.3, IRON)
            g.bar(g.L*.28, g.L-.2, 23.2, 26.6, -.3, -.05, IRON)
            g.bar(g.L*.28+.12, g.L-.32, 23.32, 26.48, -.05, 0, (38, 78, 140))
            g.text("СКОПЈЕ", g.L*.64-.1, 24.3, 1.25, 0, .04, WHITE)
        n = max(1, round(w.L/1.55))
        s = w.L/n
        holes = [((k+.5)*s, y, .72, 1.45, False) for k in range(n) for y in (T+.55, 20.)] if w.L > 5 else []
        w.wall(T-.3, 22.2, holes, YELLOW, depth=.25)
        for h in holes:
            w.window(h, .25, cols=1, rows=(), frame=DARK, glass=GLASS)
            for g in -1, 1:                                  # stone posts between the windows
                w.bar(h[0]+g*.46-.1, h[0]+g*.46+.1, h[1]-.1, h[1]+1.55, 0, .12, SAND)
        for y in T+.25, 19.7:
            w.bar(0, w.L, y, y+.2, 0, .18, SAND)
            w.bar(0, w.L, y+1.8, y+2.05, 0, .16, SAND)
        w.cornice(22.2, [(.2, .2), (.16, .5), (.16, .62), (.3, .2)], SAND)
        dentils(w, 0, w.L, 22.02, .18, .32, SAND, .45, .22)
    roof(m, ring, 22.85, GREY)
    machines(m, top.buffer(-4), 22.85, 5, 26)
    m.write("osm_28212898_City_Gallery", "Сити галери (НА-МА)", noSkirt=True)
    lights.write("osm_square_gallery_signs", [tuple(p) for p in q], "Светлечки натписи")


# ---------------------------------------------------------------- the Pelister corner

F0, FH = 7.9, 3.05                                           # first floor over the stone arcade, storey


def arcade(w, low, arches, u0=0., u1=None):
    """Terracotta stone in courses with tall arches through ground floor and mezzanine."""
    u1 = w.L if u1 is None else u1
    top = 7.1
    holes = [(c, low+.02, s, h-low, a) for c, s, h, a in arches]
    w.wall(low, top, holes, TERRA, u0=u0, u1=u1, depth=.55)
    w.rustic(low+.5, top-.5, holes, TERRA, d=.05, course=.62, u0=u0, u1=u1)
    for h in holes:
        w.window(h, .55, cols=3 if h[2] > 2 else 2, rows=(.42, .62), frame=DARK, glass=GLASS)
        w.bar(h[0]-h[2]/2, h[0]+h[2]/2, 3.5, 4.5, -.5, -.3, DARK)
        for s in -1, 1:                                      # brackets under the belt
            u = h[0]+s*(h[2]/2+.35)
            if u0+.3 < u < u1-.3:
                w.prism([(u-.2, top), (u+.2, top), (u+.1, top-1.1), (u-.1, top-1.1)], 0, .3, TERRA)
    w.cornice(top, [(.2, .22), (.36, .4), (.24, .55)], CREAM, u0=u0, u1=u1)


def crown(w, top, u0=0., u1=None):
    v = w.cornice(top, [(.16, .1), (.6, .04), (.1, .2)], CREAM, u0=u0, u1=u1)
    u1 = w.L if u1 is None else u1
    dentils(w, u0, u1, v, .24, .42, CREAM, .52, .26)
    w.cornice(v, [(.24, .22), (.16, .62), (.16, .74), (.22, .5)], CREAM, u0=u0, u1=u1)


def capital(w, u, v0, v1):
    """Ribbed pilaster with a salmon capital."""
    pilaster(w, u, v0, v1-.5, .3, CREAM)
    w.bar(u-.34, u+.34, v1-.75, v1-.05, 0, .36, SALMON)


def pelister():
    """Hotel and café on the corner of the square: 1370697124 has the corner and the loggia, 1447160519 the side to the street."""
    top = F0+4*FH
    for way in 1370697124, 1447160519:
        m, low = model(way)
        q = m.ring
        hotel = way == 1370697124
        for i in range(len(q)):
            w = wall(m, q[i], q[(i+1) % len(q)])
            if hotel and i == 2:                             # the front to the square: a blank corner, the loggia, a blank end
                a, b = 4.2, w.L-3.9
                arcade(w, low, [(w.L-1.95, 2.1, 5.9, True)], b, w.L)
                arcade(w, low, [(2.1, 2.3, 5.9, True)], 0, a)
                for u0, u1 in (0, a), (b, w.L):
                    w.wall(F0, top, [], CREAM, u0=u0, u1=u1)
                    for k in range(7):                       # courses scored in the plaster
                        w.bar(u0+.1, u1-.1, F0+1.6*k+1.1, F0+1.6*k+1.14, 0, .02, WARM, ends=False)
                poster(w, w.L-1.95, 1.3, F0+1.1, top-.8)
                arch = (2.1, F0+1.6, 2.3, top-F0-3., True)
                w.archivolt(arch, WARM, .18, .1, key=False)
                for s in -1, 1:
                    w.bar(2.1+s*1.24-.09, 2.1+s*1.24+.09, arch[1], arch[1]+arch[3]-1.15, 0, .1, WARM)
                D = 2.                                       # depth of the loggia
                for u, s in (a, 1), (b, -1):                 # its two ends
                    e = np.subtract(w.at(u+s, 0), w.at(u, 0))
                    m.face([w.at(u, low, 0), w.at(u, low, -D), w.at(u, top, -D), w.at(u, top, 0)], CREAM, e)
                n = 5
                s = (b-a)/n
                for f in range(4):
                    y = F0+f*FH
                    holes = [(a+(k+.5)*s, y+.1, s-.55, 2.45, False) for k in range(n)]
                    w.wall(y, y+FH, holes, WARM, u0=a, u1=b, depth=.2, d=-D)
                    for h in holes:
                        w.window(h, .2, d=-D, cols=2, rows=(.72,), frame=DARK, glass=GLASS)
                    big = f % 2 == 0
                    w.bar(a, b, y-(.75 if big else .22), y+.02, -D, .3 if big else -.1, CREAM)
                    if big:
                        w.bar(a, b, y-.12, y+.08, .1, .45, CREAM)
                        w.bar(a, b, y+.08, y+.95, -.05, .2, CREAM)
                    else:
                        rail(w, (a+b)/2, (b-a)/2, y, -.2)
                w.bar(a, b, top-.55, top+.1, -D, .1, CREAM)
                for k in range(n+1):                         # columns two storeys high
                    for f in 0, 2:
                        y = F0+f*FH+.95
                        w.column(min(max(a+k*s, a+.3), b-.3), y, 2*FH-1.5, .24, CREAM, d=-.02, n=12)
                # ---- the winter garden under the loggia
                w.quad(a, b, low, 6.9, -D, DARK)
                holes = [(a+(k+.5)*s, low+.02, s-.5, 3.4-low, False) for k in range(n)]
                for h in holes:
                    w.bar(h[0]-h[2]/2, h[0]+h[2]/2, h[1], h[1]+h[3], -D, -D+.05, GLASS, mat=2, light=m.pane())
                for k in range(2*n):
                    u0, u1 = a+(b-a)*k/(2*n), a+(b-a)*(k+1)/(2*n)
                    P = [w.at(u0+.05, 7., -.2), w.at(u1-.05, 7., -.2), w.at(u1-.05, 4., 1.7), w.at(u0+.05, 4., 1.7)]
                    for up in 1, -1:
                        m.face(P, (70, 84, 92), (0, up, 0))
                    m.pipe(w.at(u0, 7., -.2), w.at(u0, 4., 1.7), .06, .06, DARK, n=6)
                w.bar(a, b, 3.75, 4.05, 1.55, 1.8, DARK)
                for k in range(n+1):
                    u = min(max(a+k*s, a+.2), b-.2)
                    g = low
                    w.bar(u-.07, u+.07, g, 3.8, 1.6, 1.74, DARK)
                    x, _, z = w.at(u, 0, 1.67)
                    m.solids.append([float(x), float(z), .12, g+m.y, 3.8+m.y])
                crown(w, top)
                continue
            street = (hotel and i in (1, 3)) or (not hotel and i in (1, 2))
            if not street:
                back = not hotel and i in (5, 6)
                n = round(w.L/3.2) if back else 0
                holes = [((k+.5)*w.L/n, F0+f*FH+.9, 1.5, 1.5, False) for k in range(n) for f in range(4)]
                w.wall(low, top+1.6, holes, WARM, depth=.2)
                for h in holes:
                    w.window(h, .2, cols=2, rows=(), frame=WHITE, glass=GLASS)
                continue
            n = {(True, 1): 2, (True, 3): 2, (False, 1): 2, (False, 2): 4}[hotel, i]
            s = w.L/n
            arcade(w, low, [((k+.5)*s, min(2.5, s-1.1), 6.1, True) for k in range(n)])
            wide = hotel and i == 3
            axes = [(k+.5)*s for k in range(n) if not (wide and k == 0)]
            holes = [(c, F0+f*FH+.12, min(1.7, s-1.1), 2.2, False) for c in axes for f in range(4)]
            w.wall(F0, top, holes, CREAM, depth=.3)
            for h in holes:
                w.window(h, .3, cols=2, rows=(), frame=WHITE, glass=GLASS)
                balcony(w, h[0], h[2]/2+.28, h[1]-.02, .5, CREAM, .85)
            for k in range(n+1):
                if not (wide and k == 1):
                    capital(w, min(max(k*s, .42), w.L-.42), F0, top)
            if wide:
                poster(w, s/2+.1, 1.5, F0+.9, top-.6)
            crown(w, top)
        # ---- dark mansard with dormers
        room = sh.Polygon(q)
        roof(m, q, top+1.5, GREY)
        up, g = top+1.5, sh.orient_polygons(room.buffer(-.9, join_style="mitre"))
        ring = [tuple(p) for p in list(g.exterior.coords)[:-1]]
        for w in walls(m, ring):
            n = round(w.L/3.4) if w.L > 5 else 0
            holes = [((k+.5)*w.L/n, up+.5, 1.5, 1.2, False) for k in range(n)]
            w.wall(up, up+2.4, holes, (74, 68, 66), depth=.15)
            for h in holes:
                w.window(h, .15, cols=2, rows=(), frame=WHITE, glass=GLASS)
                w.bar(h[0]-1., h[0]+1., up+1.8, up+1.95, 0, .5, (92, 86, 84))
            w.bar(0, w.L, up+2.3, up+2.5, -.1, .2, (92, 86, 84))
        roof(m, ring, up+2.4, (96, 92, 90))
        machines(m, g.buffer(-2), up+2.4, way % 97, 7)
        m.write("osm_1370697124_Pelister" if hotel else "osm_1447160519_Pelister_Block", "Пелистер", noSkirt=True)


def poster(w, c, half, v0, v1):
    """Framed banner of the city on a blank wall."""
    w.bar(c-half, c+half, v0, v1, 0, .16, DARK)
    w.bar(c-half+.07, c+half-.07, v0+.07, v1-.07, .16, .18, RED)
    k = (v1-v0)
    for s, t in enumerate(("СКО", "ПЈЕ", "242")):
        w.text(t, c, v1-k*(.3+.17*s), half*.62, .18, .21, WHITE)
    core.disc(w, c, v1-k*.72, half*.5, .18, .2, (240, 196, 40), 20)
    core.disc(w, c, v1-k*.72, half*.3, .2, .22, RED, 20)


# ---------------------------------------------------------------- the flats between the square and Porta Makedonija

def flats():
    m, low = model(1447160520)
    q = m.ring
    G, FL, n = 4.6, 3.05, 5
    top = G+.7+n*FL
    fronts = 11, 10, 9, 8, 7, 6, 5                           # the long side to the street, from the square on
    count = 0
    for i in range(len(q)):
        w = wall(m, q[i], q[(i+1) % len(q)])
        if i == 12:
            w.wall(low, top+1.4, [], WARM)
            continue
        front = i in fronts
        if not front or w.L < 4:
            k = round(w.L/3.6) if w.L > 5 else 0
            holes = [((j+.5)*w.L/k, G+.7+f*FL+.95, 1.7 if (j+f) % 3 else 1.1, 1.45, False) for j in range(k) for f in range(n)]
            w.wall(low, top+1.4, holes, WARM if i % 2 else CREAM, depth=.2)
            for h in holes:
                w.window(h, .2, cols=2, rows=(), frame=WHITE, glass=GLASS)
            continue
        parts = max(1, round(w.L/9.8))
        S = w.L/parts
        for p in range(parts):                               # houses of three axes, cream and salmon in turn
            col = (CREAM, SALMON)[count % 2]
            pale = tuple(min(255, int(c*1.05)) for c in col)
            count += 1
            u0 = p*S
            d = S/3
            shops = [(u0+(k+.5)*d, low+.02, d-.55, 3.5-low, False) for k in range(3)]
            w.wall(low, G, shops, TERRA, u0=u0, u1=u0+S, depth=.5)
            for h in shops:
                w.window(h, .5, cols=2, rows=(.74,), frame=DARK, glass=GLASS)
            holes = [(u0+(k+.5)*d, G+.7+f*FL+.12, (1.35, 2.3, 1.45)[k], 2.25, False) for k in range(3) for f in range(n)]
            w.wall(G+.7, top, holes, col, u0=u0, u1=u0+S, depth=.35)
            for j, h in enumerate(holes):
                k, f = divmod(j, n)
                w.window(h, .35, cols=2, rows=(), frame=WHITE, glass=GLASS)
                y = h[1]-.02
                if k == 1:                                   # bowed balcony with a solid parapet
                    r, half = 1.15, 1.6
                    line_ = [(h[0]+half*math.cos(t), r*math.sin(t)) for t in np.linspace(math.pi, 0, 9)]
                    P = [w.at(a, 0, b) for a, b in line_]
                    mid = np.array(w.at(h[0], 0, 0))
                    for a, b in zip(P, P[1:]):
                        a, b = np.array(a), np.array(b)
                        o = (a+b)/2-mid
                        for s, off in (1, 0.), (-1, .1):
                            e, g = a-off*(a-mid), b-off*(b-mid)
                            m.face([(e[0], y-.22, e[2]), (g[0], y-.22, g[2]), (g[0], y+.9, g[2]), (e[0], y+.9, e[2])], pale, o*s)
                        for v, up in (y-.22, -1), (y, 1):
                            m.face([(mid[0], v, mid[2]), (a[0], v, a[2]), (b[0], v, b[2])], pale, (0, up, 0))
                        e, g = a-.12*(a-mid), b-.12*(b-mid)
                        m.face([(a[0], y+.9, a[2]), (b[0], y+.9, b[2]), (g[0], y+.9, g[2]), (e[0], y+.9, e[2])], WHITE, (0, 1, 0))
                elif (k == 0) == (f % 2 == 0):
                    balcony(w, h[0], h[2]/2+.25, y, .5, pale, .85)
                else:
                    rail(w, h[0], h[2]/2+.1, y, .1)
            for k in 0, 1, 2, 3:
                capital(w, min(max(u0+k*d, u0+.38), u0+S-.38), G+.7, top)
            w.cornice(G, [(.3, .3), (.2, .5), (.2, .3)], pale, u0=u0, u1=u0+S)
            crown(w, top, u0, u0+S)
            if count % 3 == 1:                               # curved gable with a round window
                c, y = u0+S/2, top+1.6
                w.prism([(c-2.3, y), (c+2.3, y), (c+2.2, y+.8), (c+1.5, y+1.05), *((c+1.15*math.cos(t), y+1.3+.75*math.sin(t)) for t in np.linspace(.2, math.pi-.2, 9)),
                         (c-1.5, y+1.05), (c-2.2, y+.8)], -.3, .3, pale)
                core.disc(w, c, y+1.1, .5, .3, .36, WHITE, 16)
                core.disc(w, c, y+1.1, .36, .36, .4, GLASS, 16)
            else:
                line(w, u0+.2, u0+S-.2, top+1.6, .8, -.1, .1, pale, .4)
            # ---- café awnings with barrel ends
            for k in range(3):
                c, r = u0+(k+.5)*d, d/2-.12
                for a, b in zip(np.linspace(0, math.pi, 9), np.linspace(0, math.pi, 9)[1:]):
                    A, B = (c-r*math.cos(a), 2.75+.95*math.sin(a)), (c-r*math.cos(b), 2.75+.95*math.sin(b))
                    P = [w.at(*A, .1), w.at(*B, .1), w.at(*B, 2.6), w.at(*A, 2.6)]
                    o = np.array(w.at((A[0]+B[0])/2, (A[1]+B[1])/2, 1))-np.array(w.at(c, 2.75, 1))
                    m.face(P, CANVAS, o)
                    m.face(P, tuple(int(v*.8) for v in CANVAS), -o)
                    n0 = w.normal(c)
                    m.face([w.at(c, 2.75, 2.6), w.at(*A, 2.6), w.at(*B, 2.6)], DARK, (n0[0], 0, n0[1]))
                w.bar(c-r, c+r, 2.5, 2.75, 2.55, 2.62, CANVAS)
            for u in u0+.15, u0+S-.15:
                x, _, z = w.at(u, 0, 2.55)
                m.turned(x, z, [(.05, low), (.05, 2.6)], DARK, n=8)
                m.solids.append([float(x), float(z), .08, low+m.y, 2.6+m.y])
    roof(m, q, top+1.45, GREY)
    machines(m, sh.Polygon(q).buffer(-3), top+1.45, 8, 24)
    name = next(p.name for p in (ROOT/"assets"/"buildings").glob("osm_1447160520_*"))
    m.write(name, "Плоштад Македонија", noSkirt=True)


# ---------------------------------------------------------------- ARM House

PLASTER, CONCRETE, RAW, PANEL = (226, 222, 212), (204, 190, 164), (182, 168, 144), (142, 154, 166)
WOOD, BRICK = (122, 78, 50), (170, 92, 66)


def fascia(w, y, h, col, d):
    """Heavy edge of a roof, scored upright, under a metal lip."""
    w.bar(0, w.L, y, y+h, -.3, d, col)
    for u in np.arange(.4, w.L-.2, .62):
        w.bar(u-.03, u+.03, y+.1, y+h-.12, d, d+.03, tuple(int(c*.86) for c in col), ends=False)
    w.bar(0, w.L, y+h, y+h+.12, -.4, d+.12, (196, 200, 202))


def arm():
    """Raw concrete round the Feudal Tower and a low hall with an open porch to the plaza (Mandicheva and Micevska, 1972)."""
    m, low = model(32688908)
    q = [np.array(p) for p in m.ring]
    TOP, HIGH = 5.6, 8.2                                     # roof slab of the hall, of the offices
    D = 4.
    e = (q[25]-q[24])/np.linalg.norm(q[25]-q[24])
    n = np.array([-e[1], e[0]])
    n = n if n @ (q[26]-q[25]) > 0 else -n                   # into the building
    back = [q[24]+n*D, q[25]+n*D]
    glass = q[:24]+[q[24], *back]+q[26:]                     # the walls behind the porch

    # ---- the wing behind the tower: two storeys of raw concrete, heavy bands, windows in groups
    for i in range(8, 24):
        w = wall(m, q[i], q[i+1])
        k = max(1, round(w.L/3.9))
        d = w.L/k
        holes = [((j+.5)*d, y, d-1.1, h, False) for j in range(k) for y, h in ((low+.9, 2.1-low), (5.1, 1.9))] if w.L > 3.5 else []
        w.wall(low, HIGH, holes, CONCRETE, depth=.4)
        for h in holes:
            w.window(h, .4, cols=max(2, round(h[2]/1.1)), rows=(.68,), frame=(88, 66, 48), glass=GLASS)
        w.bar(0, w.L, 3.4, 4.5, 0, .55, CONCRETE)            # the band between the storeys, scored in boards
        for v in 3.75, 4.1:
            w.bar(0, w.L, v, v+.03, .55, .57, RAW, ends=False)
        for j in range(k+1):
            u = min(max(j*d, .22), w.L-.22)
            w.bar(u-.22, u+.22, low, HIGH, 0, .3, RAW)
            w.bar(u-.18, u+.18, 3.2, 3.55, .3, .85, CONCRETE)
        fascia(w, HIGH, .95, CONCRETE, .6)
    high = q[8:25]
    roof(m, high, HIGH+.8, GREY)
    w = Wall(m, q[24], q[8], np.mean([q[28], q[2]], 0))      # what rises over the hall
    k = round(w.L/4.)
    holes = [((j+.5)*w.L/k, 6.9, 2.6, .9, False) for j in range(k)]
    w.wall(TOP, HIGH, holes, CONCRETE, depth=.25)
    for h in holes:
        w.window(h, .25, cols=2, rows=(), frame=WHITE, glass=GLASS)
    fascia(w, HIGH, .95, CONCRETE, .3)
    machines(m, sh.Polygon(high).buffer(-3), HIGH+.8, 3, 18)

    # ---- the hall: raw concrete posts and beams, glass between them, stepped towards the Parliament
    for i in [*range(0, 8), *range(25, 32)]:
        w = wall(m, q[i], q[(i+1) % 32])
        k = max(1, round(w.L/4.2))
        d = w.L/k
        gate = i in (27, 30)
        bays = [((j+.5)*d, low+(.02 if gate and j == k//2 else .8), d-.7, 4.1-low-(.02 if gate and j == k//2 else .8), False) for j in range(k)] if w.L > 3.5 else []
        w.wall(low, TOP, bays, CONCRETE, depth=.5)
        for h in bays:
            w.window(h, .5, cols=max(2, round(h[2]/1.2)), rows=(.7,), frame=(88, 66, 48), glass=GLASS)
        for j in range(k+1):
            u = min(max(j*d, .25), w.L-.25)
            w.bar(u-.25, u+.25, low, TOP, 0, .28, RAW)
            w.bar(u-.2, u+.2, TOP-1.15, TOP+.25, .28, .95, CONCRETE)       # ends of the beams
        fascia(w, TOP, .95, CONCRETE, .6)
    hall = [q[24], q[25], *q[26:], *q[:9]]
    roof(m, hall, TOP+.8, (150, 146, 138))

    # ---- the porch: wooden ceiling, beams on square posts, glass doors
    f = Wall(m, q[24], q[25], (q[24]+q[25])/2-n*5)
    fascia(f, TOP, .95, CONCRETE, .6)
    f.bar(0, f.L, TOP-1., TOP, -.45, .1, CONCRETE)
    k = 6
    d = f.L/k
    for j in range(k+1):
        u = min(max(j*d, .3), f.L-.3)
        f.bar(u-.25, u+.25, 4., TOP, -D, .95, CONCRETE)      # the beams run out over the posts
        x, _, z = f.at(u, 0, -.25)
        g = core.ground(x, z)-m.base-m.y
        f.bar(u-.24, u+.24, g-.2, 4., -.5, 0, RAW)
        f.quad(u-.24, u+.24, g-.2, 4., -.5, RAW)
        if 0 < j < k:
            m.solid(x, z, .34, g+m.y, 4.+m.y)
    for j in range(k):
        a, b = j*d+.25, (j+1)*d-.25
        for t in range(14):                                  # boards of the ceiling
            c0, c1 = -.45-(D-.45)*t/14, -.45-(D-.45)*(t+1)/14
            m.face([f.at(a, 4.55, c0), f.at(b, 4.55, c0), f.at(b, 4.55, c1), f.at(a, 4.55, c1)], tuple(int(v*(1, .9, 1.08)[t % 3]) for v in WOOD), (0, -1, 0))
        f.bar(a+.6, b-.6, 4.5, 4.54, -2.2, -2., (246, 244, 234))
    r = Wall(m, back[0], back[1], (q[24]+q[25])/2)
    s = r.L/12
    doors = [((j+.5)*s, low+.02, s-.12, 4.5-low, False) for j in range(12)]
    r.wall(low, TOP, doors, RAW, depth=.12)
    for h in doors:
        r.window(h, .12, cols=2, rows=(.52, .74), frame=(96, 62, 40), glass=(34, 40, 46))
    for side, c in ((0, q[24]), (1, q[25])):
        t = Wall(m, c, back[side], c+e*(5 if side == 0 else -5))
        t.wall(low, TOP, [], CONCRETE)
    core.floor(m, sh.Polygon([q[24], q[25], back[1], back[0]]), (176, 156, 122))
    f.text("ДОМ НА АРМ", f.L/2, TOP+.22, .5, .64, .72, (60, 56, 52))
    # ---- the theatre rises over the roof
    c = (q[2]+q[27]+q[8])/3
    a = np.array([c-e*13-n*7.5, c+e*13-n*7.5, c+e*13+n*7.5, c-e*13+n*7.5])
    box = sh.orient_polygons(sh.Polygon(a) & sh.Polygon(hall).buffer(-1.5))
    ring = [tuple(p) for p in list(box.exterior.coords)[:-1]]
    for w in walls(m, ring):
        w.wall(TOP+.7, 10.4, [], PLASTER)
        for u in np.arange(1.2, w.L-.6, 2.4):
            w.bar(u-.16, u+.16, TOP+.7, 10.4, 0, .22, CONCRETE)
        fascia(w, 10.4, .8, PLASTER, .35)
    roof(m, ring, 11.1, GREY)
    machines(m, box.buffer(-2), 11.1, 11, 8)
    m.write("osm_32688908_ARM_House", "Дом на АРМ", noSkirt=True, walls=[tuple(p) for p in glass])


def offices():
    """The white slab north of the plaza: strips of windows over blue-grey panels, as behind the tower in the photographs of 2015."""
    m, low = model(1001162494)
    q = m.ring
    HIGH = 13.4

    def panes(w, y, h, u0, u1, blue):
        """A strip of windows over panels, white fins between them."""
        k = max(1, round((u1-u0)/1.45))
        d = (u1-u0)/k
        for j in range(k):
            a = u0+j*d
            w.quad(a, a+d, y, y+1., .34, blue)
            w.quad(a, a+d, y+1., y+h, .3, GLASS, mat=2, light=m.pane())
            w.bar(a+.05, a+d-.05, y+1., y+1.08, .3, .38, WHITE, ends=False)
            w.bar(a+.05, a+d-.05, y+h*.72, y+h*.72+.06, .3, .37, WHITE, ends=False)
        for j in range(k+1):
            a = u0+j*d
            w.bar(a-.06, a+.06, y, y+h, .3, .46, WHITE)

    # ---- offices: three storeys of strips carried over a dark ground floor
    for i in range(len(q)):
        w = wall(m, q[i], q[(i+1) % len(q)])
        s = max(1, round(w.L/7.))
        k = max(1, round(w.L/3.2))
        shops = [((j+.5)*w.L/k, low+.9, w.L/k-.5, 3.-low-.9, False) for j in range(k)] if w.L > 3.5 else []
        w.wall(low, 3.4, shops, RAW, depth=.35)
        for h in shops:
            w.window(h, .35, cols=2, rows=(.6,), frame=(92, 78, 62), glass=GLASS)
        w.bar(0, w.L, 3.4, 4., 0, .5, PLASTER)
        for f in range(3):
            y = 4.+f*3.05
            if w.L < 4.:
                w.bar(0, w.L, y, y+3.05, 0, .5, PLASTER)
                continue
            w.bar(0, w.L, y+2.55, y+3.05, 0, .5, PLASTER)
            for j in range(s):
                a, b = w.L*j/s, w.L*(j+1)/s
                panes(w, y, 2.55, a+.45, b-.45, PANEL if (i+j) % 5 else (120, 134, 150))
            for j in range(s+1):
                u = min(max(w.L*j/s, .22), w.L-.22)
                w.bar(u-.45, u+.45, y, y+2.55, 0, .52, PLASTER) if .45 < u < w.L-.45 else w.bar(max(0, u-.45), min(w.L, u+.45), y, y+2.55, 0, .52, PLASTER)
        w.bar(0, w.L, 4.+9.15, HIGH, 0, .5, PLASTER)
        fascia(w, HIGH, .95, PLASTER, .66)
    roof(m, q, HIGH+.8, GREY)
    machines(m, sh.Polygon(q).buffer(-3), HIGH+.8, 3, 18)
    m.write("osm_1001162494_Centar", "Даме Груев", noSkirt=True)


# ---------------------------------------------------------------- the Feudal Tower

def tower():
    m, low = model(428486276)
    q = m.ring
    H, B = 13.4, 9.3                                         # eaves, the brick course under the top storey
    stones = ((186, 172, 148), (168, 158, 142), (196, 184, 162), (146, 138, 126), (178, 154, 122), (158, 152, 144))
    for i in range(4):
        w = wall(m, q[i], q[(i+1) % 4])
        front, bow = i == 0, i == 3
        c = w.L/2
        r = 1.75 if w.L > 8 else 1.45
        top = [(c-r, 10.2, .95, 1.35, False), (c+r, 10.2, .95, 1.35, False)] if not bow else [(c+2.1, 10.2, .85, 1.3, False)]
        lower = [(c-1.6, 2.9, .8, 1.35, False)] if front else [(c, 5.8, .5, .9, False)]
        if i == 1:
            lower.append((c+1.5, low+.02, 1.2, 2.3-low, False))              # the door
        holes = top+lower
        w.wall(low, H, holes, (164, 152, 132), depth=.6)
        rng = random.Random(i+3)
        y = low+.05
        while y < H-.1:                                      # rubble in rough courses
            h = min(rng.uniform(.2, .38), H-y)
            u = .5
            while u < w.L-.55:
                b = min(w.L-.52, u+rng.uniform(.22, .62))
                if b-u > .1 and not any(abs((u+b)/2-g[0]) < g[2]/2+(b-u)/2 and y+h > g[1]-.05 and y < g[1]+g[3]+.05 for g in holes):
                    k = rng.uniform(.82, 1.14)
                    j = rng.uniform(0, .05)
                    w.prism([(u+.03, y+j), (b-.05, y+rng.uniform(0, .04)), (b, y+h*.6), (b-.06, y+h-.03), (u+.06, y+h-.02), (u, y+h*.5)], 0, rng.uniform(.03, .08),
                            tuple(min(255, int(v*k)) for v in rng.choice(stones)))
                u = b+.03
            y += h
        for n, y in enumerate(np.arange(low, H-.2, .4)):     # squared blocks at the corners
            b = .72 if n % 2 else .48
            for u0, u1 in (0, b), (w.L-(1.2-b), w.L):
                w.bar(u0, u1, y+.02, min(H, y+.38), 0, .09, rng.choice(((204, 192, 166), (212, 198, 168), (192, 180, 156))))
        w.bar(0, w.L, B, B+.13, 0, .1, BRICK)
        for h in top+(lower if front else []):               # pointed brick arches over a wooden lintel
            u, v, a = h[0], h[1]+h[3], h[2]/2+.24
            w.bar(u-a-.12, u+a+.12, v, v+.16, 0, .14, (70, 50, 38))
            half = [(u-a*math.cos(t), v+.16+a*1.05*math.sin(t)*(1+.14*math.sin(t)**8)) for t in np.linspace(0, math.pi, 13)]
            for p0, p1 in zip(half, half[1:]):
                w.prism([(u, v+.16), p0, p1], 0, .1, (176, 104, 78) if half.index(p0) % 2 else BRICK)
            w.window(h, .4, cols=2, rows=(.5,), frame=(60, 44, 34), glass=GLASS)
        for h in [] if front else lower:
            if h[1] > 1:
                w.window(h, .5, cols=1, rows=(), frame=(60, 44, 34), glass=(28, 28, 30))
            else:
                w.bar(h[0]-h[2]/2, h[0]+h[2]/2, h[1], h[1]+h[3], -.5, -.4, (84, 56, 38))
                w.bar(h[0]-.85, h[0]+.85, h[1]+h[3], h[1]+h[3]+.22, 0, .12, (70, 50, 38))
        if front:
            w.bar(.1, c-.9, 4.75, 4.95, 0, .3, (74, 54, 42))             # old beams and the plaque
            w.bar(.3, c-.3, 4.55, 4.72, 0, .2, (66, 48, 38))
            for u in np.linspace(c-1.95, c-1.25, 4):
                w.bar(u-.02, u+.02, 2.9, 4.25, -.08, -.04, IRON)
            w.bar(c-3.1, c-2.5, 2.4, 3.3, 0, .08, (232, 230, 224))
        if bow:                                              # wooden bay window on brackets
            for u in c-1.6, c-.5, c+.6:
                w.prism([(u-.1, 9.5), (u+.1, 9.5), (u+.1, 10.), (u-.1, 10.)], 0, .9, (70, 50, 38))
            w.bar(c-1.8, c+.8, 10., 12.4, 0, 1.05, (86, 60, 44))
            for j in range(3):
                h0 = c-1.68+j*.83
                w.bar(h0, h0+.7, 10.9, 12.15, 1.05, 1.07, GLASS, mat=2, light=m.pane())
                w.bar(h0+.32, h0+.38, 10.9, 12.15, 1.07, 1.1, (60, 44, 34), ends=False)
            for u in np.arange(c-1.75, c+.8, .21):
                w.bar(u-.01, u+.01, 10.05, 10.85, 1.05, 1.07, (58, 40, 30), ends=False)
            for up in 1, -1:
                m.face([w.at(c-2., 12.95, 0), w.at(c+1., 12.95, 0), w.at(c+1., 12.4, 1.35), w.at(c-2., 12.4, 1.35)], (120, 66, 50), (0, up, 0))
        # ---- saw-tooth brick cornice in three courses
        for r in range(3):
            y, d = H+r*.14, .1+.12*r
            w.bar(-.02, w.L+.02, y+.1, y+.14, -.3, d+.12, BRICK)
            k = round(w.L/.3)
            for j in range(k):
                u = (j+.5)*w.L/k
                P = [w.at(u-.13, y, d-.06), w.at(u, y, d+.1), w.at(u+.13, y, d-.06)]
                for a, b in zip(P, P[1:]):
                    a, b = np.array(a), np.array(b)
                    m.face([a, b, b+(0, .1, 0), a+(0, .1, 0)], (184, 104, 76) if j % 2 else BRICK, (a+b)/2-np.array(w.at(u, y, d-.4)))
            w.quad(0, w.L, y, y+.12, d-.08, (122, 62, 46))
    # ---- low hipped roof of round tiles
    ring = [np.array(p) for p in sh.orient_polygons(sh.Polygon(q).buffer(.62, join_style="mitre")).exterior.coords][:-1]
    c, E = np.mean(ring, 0), H+.42
    long = max(range(2), key=lambda i: np.linalg.norm(ring[i+1]-ring[i]))
    ax = (ring[long+1]-ring[long])/np.linalg.norm(ring[long+1]-ring[long])
    R = [c-ax*1., c+ax*1.]
    for i in range(4):
        a, b = ring[i], ring[(i+1) % 4]
        ra, rb = (min(R, key=lambda r: np.linalg.norm(r-p)) for p in (a, b))
        o = (a+b)/2-c
        m.face([(a[0], E, a[1]), (b[0], E, b[1]), (rb[0], E+1.5, rb[1]), (ra[0], E+1.5, ra[1])], (126, 64, 48), (o[0], 6, o[1]))
        m.face([(p[0], E, p[1]) for p in (a, b, c)], (96, 66, 50), (0, -1, 0))
        k = round(np.linalg.norm(b-a)/.3)
        for j in range(k+1):
            t = j/k
            p = a+(b-a)*t
            s = np.array([*(ra+(rb-ra)*t)])
            m.pipe((p[0], E+.03, p[1]), (s[0], E+1.53, s[1]), .075, .06, ((150, 78, 58), (136, 68, 50), (162, 88, 66))[j % 3], n=5)
    x, z = c+ax*.4
    m.block(x, E+1.1, z, .9, 1.5, .7, BRICK, yaw=math.atan2(ax[1], ax[0]))
    m.block(x, E+2.6, z, 1.05, .12, .85, (150, 78, 58), yaw=math.atan2(ax[1], ax[0]))
    m.block(x, E+2.72, z, .7, .3, .5, BRICK, yaw=math.atan2(ax[1], ax[0]))
    m.write("osm_428486276_Centar", "Феудална кула", noSkirt=True)


# ---------------------------------------------------------------- Pelagonija beside Porta Makedonija

def seated(m, x, y, z, yaw, h, col):
    """Bronze man in a suit on a chair, h metres from his soles to the top of his head."""
    k = h/1.36
    c, s = math.cos(yaw), math.sin(yaw)

    def T(f, u, v):
        return x+(c*f-s*v)*k, y+u*k, z+(s*f+c*v)*k

    def rod(a, b, r0, r1, n=9):
        m.pipe(T(*a), T(*b), r0*k, r1*k, col, n=n, mat=1)

    def lump(a, axis, u, v, w):
        m.ball(T(*a), axis, u*k, v*k, w*k, col, st=7, sl=12, mat=1)
    fwd, up = (c, 0, s), (0, 1, 0)
    for v in -1, 1:
        rod((.5, .06, v*.13), (.46, .5, v*.12), .072, .088)               # shins, knees, thighs, shoes
        lump((.45, .5, v*.12), up, .1, .1, .1)
        rod((.45, .5, v*.12), (-.02, .5, v*.1), .1, .125)
        lump((.56, .045, v*.14), fwd, .15, .055, .06)
        rod((-.06, .98, v*.22), (.04, .74, v*.29), .088, .076)            # upper arm, forearm on the rest, hand
        lump((-.06, .99, v*.19), up, .09, .13, .11)
        rod((.04, .74, v*.29), (.3, .7, v*.26), .074, .052)
        lump((.36, .7, v*.25), fwd, .08, .03, .045)
        rod((-.22, .02, v*.27), (-.2, .46, v*.27), .022, .03, 6)         # the chair
        rod((.32, .02, v*.27), (.28, .46, v*.27), .022, .035, 6)
        rod((-.2, .46, v*.27), (-.26, 1.08, v*.24), .03, .025, 6)
        rod((-.22, .66, v*.29), (.3, .66, v*.28), .025, .03, 6)
        rod((.28, .46, v*.28), (.3, .66, v*.28), .025, .025, 6)
        m.face([T(.1, 1.04, v*.03), T(.14, .72, 0), T(.09, .97, v*.14)], tuple(int(q*1.2) for q in col), fwd)      # lapels
    m.block(*T(.05, .4, 0), .56*k, .07*k, .58*k, col, yaw=yaw, mat=1)
    m.block(*T(-.25, .52, 0), .04*k, .5*k, .46*k, col, yaw=yaw, mat=1)
    m.turned(*T(-.05, 0, 0)[::2], [(r*k, y+u*k) for r, u in ((.25, .47), (.235, .62), (.225, .75), (.25, .9), (.235, .99), (.16, 1.07), (.085, 1.1))],
             col, n=16, mat=1, scale_x=.72, yaw=yaw, cap_bot=False)
    for a, b in ((.155, .84), (.15, .72)):
        lump((a-.03, b, 0), fwd, .02, .012, .012)
    rod((-.04, 1.05, 0), (-.02, 1.17, 0), .075, .068)
    lump((-.005, 1.235, 0), up, .135, .105, .092)
    lump((-.03, 1.28, 0), up, .095, .11, .1)
    lump((.1, 1.225, 0), up, .03, .02, .016)


def seated_statue(m, x, z, yaw, g, up=0.):
    """Bronze man in an armchair on a white pedestal with reliefs; one stands on either side of Porta Makedonija. g: height
    of the ground in the model, up: what lies between that and the heights of the solids."""
    for v, h, r in ((-.4, .75, 4.9), (.35, .45, 4.3), (.8, .3, 3.7), (1.1, 1.75, 3.2), (2.85, .2, 3.5), (3.05, .22, 3.8)):
        m.block(x, g+v, z, r, h, r, WHITE, yaw=yaw)
    c = np.array([x, z])
    for k in range(4):                                       # reliefs in their frames
        a = yaw+k*math.pi/2
        o, t = np.array([math.cos(a), math.sin(a)]), np.array([-math.sin(a), math.cos(a)])
        w = Wall(m, c+o*1.6-t*1.6, c+o*1.6+t*1.6, c+o*5)
        w.bar(.4, 2.8, g+1.3, g+2.65, 0, .06, CREAM)
        w.bar(.52, 2.68, g+1.42, g+2.53, .06, .09, WHITE)
        for j in range(14):
            e = j*math.tau/14
            m.ball(w.at(1.6+.62*math.cos(e), g+1.97+.36*math.sin(e), .1), (0, 1, 0), .12, .09, .05, CREAM, st=4, sl=6)
        m.ball(w.at(1.6, g+1.97, .1), (0, 1, 0), .24, .2, .07, CREAM, st=5, sl=8)
    seated(m, x, g+3.27, z, yaw, 3.6, (120, 92, 58))
    for a in np.linspace(-1.75, 1.75, 5):
        for b in np.linspace(-1.75, 1.75, 5):
            if max(abs(a), abs(b)) > 1.7:
                p = c+a*np.array([math.cos(yaw), math.sin(yaw)])+b*np.array([-math.sin(yaw), math.cos(yaw)])
                m.solid(*p, .65, g-.3+up, g+6.5+up)


def pelagonija():
    m, low = model(1447160524)
    q = m.ring
    G, FL, n = 4.6, 3.05, 7
    top = G+n*FL
    PLAIN, DIRT, JOINT = (232, 230, 224), (210, 206, 196), (150, 146, 138)
    rng = random.Random(24)

    def strip(w, a, b, cols):
        """White parapets with windows between them, blinds half down, here and there an air conditioner."""
        for f in range(n):
            y = G+f*FL
            holes = [(a+(b-a)*(k+.5)/cols, y+1.35, (b-a)/cols-.14, 1.4, False) for k in range(cols)]
            w.wall(y, y+FL, holes, PLAIN, u0=a, u1=b, depth=.22)
            w.bar(a, b, y+1.24, y+1.33, 0, .07, DIRT)
            w.bar(a, b, y+2.76, y+2.84, 0, .05, DIRT)
            for h in holes:
                w.window(h, .22, cols=2, rows=(), frame=(198, 194, 184), glass=GLASS)
                x = rng.random()
                if x < .6:
                    v = h[1]+h[3]*(1-rng.uniform(.25, .6))
                    w.bar(h[0]-h[2]/2, h[0]+h[2]/2, v, h[1]+h[3], -.14, -.1, rng.choice(((176, 164, 140), (196, 190, 176), (168, 160, 146))))
                if x > .8:
                    u = h[0]+rng.uniform(-.3, .3)*h[2]
                    w.bar(u-.4, u+.4, h[1]-.75, h[1]-.2, .05, .36, (222, 222, 218))
                    core.disc(w, u-.1, h[1]-.47, .2, .36, .37, (96, 98, 100), 12)

    def shops(w, a, b, awn):
        k = max(1, round((b-a)/3.4))
        d = (b-a)/k
        holes = [(a+(j+.5)*d, low+.02, d-.4, 3.3-low, False) for j in range(k)]
        w.wall(low, G, holes, (188, 184, 176), u0=a, u1=b, depth=.4)
        for h in holes:
            w.window(h, .4, cols=2, rows=(.76,), frame=DARK, glass=GLASS)
        if awn:                                              # the red canvas of the cafés
            w.bar(a+.1, b-.1, 3.5, 4.25, 0, .16, RED)
            for j in range(k):
                u0, u1 = a+j*d+.06, a+(j+1)*d-.06
                P = [w.at(u0, 3.45, .1), w.at(u1, 3.45, .1), w.at(u1, 2.7, 2.6), w.at(u0, 2.7, 2.6)]
                for up in 1, -1:
                    m.face(P, RED, (0, up, 0))
                w.bar(u0, u1, 2.45, 2.7, 2.56, 2.6, (206, 40, 46))

    for i in range(len(q)):
        w = wall(m, q[i], q[(i+1) % len(q)])
        if i in (0, 6):                                      # against the neighbours
            w.wall(low, top+1.1, [], DIRT)
            continue
        if i == 2:                                           # the end to Porta Makedonija: the blank wall
            a, b = 6.4, 8.3
            shops(w, 0, a, True)
            shops(w, a, w.L, True)
            w.bar(0, a, G-.1, top+1.1, 0, .35, PLAIN)
            strip(w, a, b, 1)
            w.bar(b, b+.6, low, top+1.1, 0, .16, JOINT)
            m_ = (b+.6+w.L-.6)/2
            strip(w, b+.6, m_-.25, 2)
            w.bar(m_-.25, m_+.25, G, top, 0, .12, DIRT)
            strip(w, m_+.25, w.L-.6, 2)
            w.bar(w.L-.6, w.L, low, top+1.1, 0, .16, JOINT)
        elif w.L > 8:
            k = max(2, round(w.L/2.6))
            shops(w, 0, w.L, i == 4)
            strip(w, 0, w.L, k)
            for u in np.linspace(.3, w.L-.3, max(2, round(w.L/8))):
                w.bar(u-.3, u+.3, G, top, 0, .14, JOINT)
            if i == 4:                                       # the big screen beside the café
                w.bar(1., 5.4, G+.2, G+3.2, .1, .5, DARK)
        else:
            shops(w, 0, w.L, "")
            strip(w, 0, w.L, max(1, round(w.L/2.6)))
        w.cornice(top, [(.9, .12), (.2, .24)], PLAIN)
    roof(m, q, top+.9, GREY)
    machines(m, sh.Polygon(q).buffer(-3), top+.9, 24, 16)

    seated_statue(m, 349.7, 324.1, .96, core.ground(349.7, 324.1)-m.base-m.y, m.y)
    m.write("osm_1447160524_Centar", "Пелагонија", noSkirt=True)


def corner():
    """The hotel behind the statue of Čento: a glass front between two pale piers, the inner one under a curved gable, plain
    plaster with pairs of windows to the north, a row of framed windows along the side street."""
    m, low = model(1300285451)
    q, G, FL, n = m.ring, 4.4, 3.25, 5
    top = G+n*FL
    PLASTER, BAND, PALE, BROWN, BLACK = (206, 190, 162), (128, 108, 86), (232, 230, 238), (152, 132, 106), (40, 44, 52)

    def shops(w):
        k = max(1, round(w.L/3.6))
        holes = [((j+.5)*w.L/k, low+.02, w.L/k-.5, 3.4-low, False) for j in range(k)]
        w.wall(low, G, holes, BROWN, depth=.4)
        for h in holes:
            w.window(h, .4, cols=2, rows=(.76,), frame=DARK, glass=GLASS)

    def rows(w, a, b, cols, wide):
        """Plaster floors with a dark band under each and white windows of four panes."""
        for f in range(n):
            y = G+f*FL
            holes = [(a+(b-a)*(k+.5)/cols, y+.95, wide, 1.75, False) for k in range(cols)]
            w.wall(y, y+FL, holes, PLASTER, u0=a, u1=b, depth=.25)
            w.bar(a, b, y, y+.26, 0, .1, BAND)
            for h in holes:
                w.window(h, .25, cols=2, rows=(.62,), frame=(236, 234, 228), glass=GLASS)

    def pier(w, a, b, up):
        w.bar(a, b, low, top+up, 0, .55, PALE)
        for f in range(n):
            w.bar(a-.08, b+.08, G+f*FL, G+f*FL+.14, .0, .66, (200, 198, 206))
        m.light += 1                                         # lit from the edges at night
        for u in a+.1, b-.22:
            w.bar(u, u+.12, G+.2, top-.1, .55, .6, (176, 164, 246), light=m.light)

    for i in range(len(q)):
        w = wall(m, q[i], q[(i+1) % len(q)])
        shops(w)
        if w.n[0] > .7:                                      # to the square, the side street is on the left
            south = w.at(0, 0)[2] > w.at(w.L, 0)[2]
            U = lambda a, b: (a, b) if south else (w.L-b, w.L-a)
            for f in range(n):
                y = G+f*FL
                a, b = U(1.5, 6.4)
                hole = ((a+b)/2, y+.5, b-a, FL-.5, False)
                w.wall(y, y+FL, [hole], BLACK, u0=a, u1=b, depth=.12)
                w.window(hole, .12, cols=4, rows=(.3,), frame=BLACK, glass=(38, 44, 54))
                w.bar(a, b, y+.36, y+.46, 0, .12, (196, 52, 44), light=m.light)
            pier(w, *U(0, 1.5), 0)
            pier(w, *U(6.4, 8.6), .4)
            rows(w, *U(8.6, w.L), 2, 1.5)
            c, v = sum(U(6.4, 8.6))/2, top+.4                # curved gable with shoulders and a round shield
            w.bar(c-2.5, c+2.5, v, v+.3, -.3, .95, PALE)
            w.bar(c-1.75, c+1.75, v+.3, v+1., -.2, .7, PALE)
            w.prism([(c+1.35*math.cos(t), v+1.+1.15*math.sin(t)) for t in np.linspace(0, math.pi, 13)], -.2, .7, PALE)
            for t0, t1 in zip(np.linspace(0, math.pi, 13), np.linspace(0, math.pi, 13)[1:]):
                w.prism([(c+r*math.cos(t), v+1.+(r-.2)*math.sin(t)) for r, t in ((1.3, t0), (1.6, t0), (1.6, t1), (1.3, t1))], .5, .95, WHITE)
            core.disc(w, c, v+1.1, .52, .7, .8, (120, 104, 78), 20)
            core.disc(w, c, v+1.1, .36, .8, .84, (176, 158, 122), 20)
        elif w.n[1] > .7:                                    # the side street
            for f in range(n):
                y = G+f*FL
                k = max(2, round(w.L/2.1))
                holes = [((j+.5)*w.L/k, y+.7, 1.15, 2.05, False) for j in range(k)]
                w.wall(y, y+FL, holes, WARM, depth=.3)
                w.bar(0, w.L, y, y+.2, 0, .16, CREAM)
                for h in holes:
                    w.window(h, .3, cols=2, rows=(.35, .68), frame=(240, 236, 224), glass=GLASS)
                    w.surround(h, CREAM, .12, .06)
        elif w.L > 9.5 and w.n[1] < -.7:
            rows(w, 0, w.L, max(2, round(w.L/3.4)), 1.5)
        else:
            rows(w, 0, w.L, max(1, round(w.L/4)), 1.2)
        w.cornice(top, [(.28, .3), (.7, .04)], BAND)
    roof(m, q, top+.8, GREY)
    back = sh.Polygon(q).buffer(-2.6, join_style="mitre")    # the storey that stands back
    c = [tuple(p) for p in sh.geometry.polygon.orient(back, 1).exterior.coords[:-1]]
    for a, b in zip(c, [*c[1:], c[0]]):
        w = wall(m, a, b)
        k = max(1, round(w.L/2.4))
        holes = [((j+.5)*w.L/k, top+1.1, w.L/k-.5, 1.9, False) for j in range(k)]
        w.wall(top+.7, top+3.5, holes, BROWN, depth=.15)
        for h in holes:
            w.window(h, .15, cols=1, rows=(), frame=DARK, glass=GLASS)
        w.cornice(top+3.5, [(.2, .45)], BAND)
    roof(m, c, top+3.7, GREY)
    m.write("osm_1300285451_Centar", "Хотел на плоштадот", noSkirt=True)


BUILD = {"corner": corner, "pelagonija": pelagonija, "gallery": gallery, "pelister": pelister, "flats": flats, "arm": arm, "offices": offices, "tower": tower}


def main():
    import os
    os.environ["SK242_ULTRA_BLD"] = "0"
    args, path = sys.argv[1:], str(ROOT/"data"/"cache"/"world")
    if "--world" in args:
        k = args.index("--world")
        path = args[k+1]
        del args[k:k+2]
    import world
    core.W = world.World(path)
    for name in args or BUILD:
        BUILD[name]()


if __name__ == "__main__":
    main()
