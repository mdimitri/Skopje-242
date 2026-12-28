"""The white hotel with the round front on Macedonia Square, modelled from photographs, without its name.

    python tools/centar_hotel.py [--world data/cache/world]
"""
import math
import random

import numpy as np
import shapely as sh

import centar_river as river
from centar_buildings import ring
from centar_facade import Building, Wall
from centar_gtc import METAL, plate
from centar_ristic import Curve

WHITE, SHADE, PANEL = (240, 238, 232), (222, 218, 208), (232, 229, 221)
IRON, STEEL, SASH, GRAVEL = (34, 34, 38), (40, 40, 46), (66, 62, 60), (168, 164, 156)
CURTAIN, SHOP = (96, 104, 112), (40, 44, 50)
ARCH1, ARCH2, GALLERY, UPPER, FH, TOP = 4.1, 8.2, 13.2, 16.9, 3.25, 33.2       # feet of the arches, gallery floor, feet of the bays, storey, cornice


def iron(w, u, v, half, d, h=.8, curl=False):
    """Wrought-iron front of a window."""
    for y in v, v+h:
        w.bar(u-half, u+half, y, y+.05, d, d+.06, IRON, mat=1)
    n = max(3, round(half*2/.28))
    for k in range(n+1):
        x = u-half+2*half*k/n
        w.quad(x-.022, x+.022, v, v+h, d+.03, IRON, mat=1)
    if curl:
        for e in -1, 1:
            a = [(u+e*half*.45+math.cos(q)*.3, v+h*.5+math.sin(q)*.3) for q in np.linspace(0, math.tau, 9)]
            for p, q in zip(a, a[1:]):
                w.m.pipe(w.at(*p, d+.05), w.at(*q, d+.05), .025, .025, IRON, n=3, mat=1, cap0=False, cap1=False)


def ledge(w, v, steps, u0=0., u1=None):
    return w.cornice(v, steps, WHITE, u0=u0, u1=u1, back=-.05)


def lower(w, u0, u1, n, rng):
    """Two storeys of tall arches over the shops, twin half columns between them."""
    s = (u1-u0)/n
    us = [u0+(k+.5)*s for k in range(n)]
    a = min(2.3, s-1.15)
    shops = [(u, .35, a, 3.05, False) for u in us]
    arches = [(u, v, a, 3.55, True) for u in us for v in (ARCH1, ARCH2)]
    w.wall(-1.6, GALLERY, shops+arches, WHITE, u0=u0, u1=u1, depth=.45)
    for k, h in enumerate(shops):
        w.window(h, .4, cols=2, rows=(.8,), frame=METAL, glass=SHOP)
        w.bar(h[0]-a/2, h[0]+a/2, 2.75, 3.2, -.3, -.12, rng.choice(((30, 30, 34), (222, 220, 212), (120, 30, 40), (28, 60, 110))))
        w.surround(h, SHADE, .14, .08, sill=False)
    for h in arches:
        w.window(h, .4, cols=2, rows=(.55, .8), frame=IRON, glass=CURTAIN)
        w.archivolt(h, WHITE, .26, .2)
        w.bar(h[0]-a/2-.1, h[0]+a/2+.1, h[1]-.18, h[1], 0, .3, SHADE)
        iron(w, h[0], h[1], a/2-.05, .1, 1.05, curl=isinstance(w, Curve))
    for k in range(n+1):
        c = u0+k*s
        for e in (-1, 1) if 0 < k < n else ((1,) if k == 0 else (-1,)):
            u = c+e*.27
            x, _, z = w.at(u, 0, .16)
            w.bar(u-.25, u+.25, -1.6, .85, 0, .45, SHADE)
            w.m.turned(x, z, [(.27, .85), (.27, 1.), (.2, 1.12), (.18, 11.3), (.23, 11.4), (.2, 11.5), (.3, 12.1)], WHITE, n=10, cap_bot=False)
            w.bar(u-.28, u+.28, 12.1, 12.3, 0, .48, WHITE)
    ledge(w, 12.3, [(.25, .3), (.2, .5), (.3, .75), (.15, 1.05)], u0, u1)


def gallery(w, u0, u1, n):
    """The open gallery between the two halves: balustrade, piers and shaded doors behind."""
    s = (u1-u0)/n
    hs = [(u0+(k+.5)*s, GALLERY+.05, s-.9, 2.75, False) for k in range(n)]
    w.wall(GALLERY, UPPER-.6, hs, SHADE, u0=u0, u1=u1, depth=1.2)
    for h in hs:
        w.window(h, 1.15, cols=3, rows=(.75,), frame=SASH)
    w.balustrade(GALLERY, 1.05, WHITE, d=.75, u0=u0, u1=u1, pitch=s)
    ledge(w, UPPER-.8, [(.25, .25), (.25, .5), (.2, .75)], u0, u1)


def upper(w, u0, u1, n):
    """Five storeys of bays: shallow boxes with hooded windows, iron fronts and ornaments between them."""
    s = (u1-u0)/n
    half = min(1.35, s/2-.45)
    w.wall(UPPER-.2, TOP, (), WHITE, u0=u0, u1=u1)
    for k in range(n):
        c, d = u0+(k+.5)*s, .42
        hs = []
        for f in range(5):
            v = UPPER+.75+f*FH
            h = (c, v, half*1.25, 2.05, f == 4)
            hs.append(h)
            w.window(h, .25, d=d, cols=2, rows=(.72,), frame=SASH, glass=CURTAIN)
            w.bar(c-half, c+half, v-.22, v, d, d+.24, SHADE)
            iron(w, c, v, half*.8, d+.12, .55)
            if f < 4:
                y = v+2.05
                w.bar(c-half*.86, c+half*.86, y+.02, y+.16, d, d+.12, WHITE)
                if f % 2:
                    w.prism([(c-half*.9, y+.16), (c+half*.9, y+.16), (c+half*.45, y+.4), (c-half*.45, y+.4)], d, d+.2, WHITE)
                else:
                    w.prism([(c-half*.9, y+.16), (c+half*.9, y+.16), (c, y+.52)], d, d+.2, WHITE)
        w.wall(UPPER-.2, TOP, hs, PANEL, u0=c-half, u1=c+half, d=d, depth=.25)
        for x, e in (c-half, -1), (c+half, 1):
            n0 = np.subtract(w.at(x+e*.05, 0), w.at(x, 0))
            w.m.face([w.at(x, UPPER-.2, 0), w.at(x, UPPER-.2, d), w.at(x, TOP, d), w.at(x, TOP, 0)], WHITE, n0)
        for f in range(5):                                   # medallions on the piers
            if k:
                x, v = u0+k*s, UPPER+1.9+f*FH
                w.bar(x-.16, x+.16, v-.75, v+.75, 0, .07, SHADE)
                w.prism([(x+.2*math.cos(a), v+.27*math.sin(a)) for a in np.linspace(0, math.tau, 9)[:-1]], 0, .13, WHITE)
    ledge(w, TOP-.35, [(.2, .5), (.25, .7), (.2, 1.), (.2, 1.15)], u0, u1)
    w.balustrade(TOP+.5, 1.05, WHITE, d=.6, u0=u0, u1=u1, pitch=s)


def middle(m, w, c, half, rng):
    """The flat centre of the round front: entrance under a domed awning, a clock among garlands, paired windows above."""
    s = 2*half/3
    lower_holes = [(c+e*s, v, 1.9, 3.3, True) for e in (-1, 1) for v in (.4, 4.4)]+[(c, .15, 2.6, 3.9, True)]
    hs = [(c+e*s*.98, UPPER+.75+f*FH-(.1 if f < 0 else 0), 2.1, 2.05, False) for e in (-1, 0, 1) for f in range(-1, 5)]
    w.wall(-1.6, UPPER-.2, lower_holes+[h for h in hs if h[1] < UPPER], WHITE, u0=c-half, u1=c+half, depth=.45, d=.3)
    for h in lower_holes:
        w.window(h, .4, d=.3, cols=2, rows=(.55, .8), frame=IRON, glass=CURTAIN)
        w.archivolt(h, WHITE, .26, .2, base=.3)
    for e in (-1, 1):
        iron(w, c+e*s, 4.4, .9, .4, 1., curl=True)
        for k in (.5, 1.42):
            x, _, z = w.at(c+e*s*k, 0, .5)
            m.turned(x, z, [(.3, -.6), (.3, .9), (.2, 1.05), (.18, 8.6), (.24, 8.7), (.32, 9.3)], WHITE, n=10, cap_bot=False)
    x, _, z = w.at(c, 0, .35)                                # half a dome of dark cloth over the door
    for i in range(5):
        a0, a1 = math.pi/2*i/5, math.pi/2*(i+1)/5
        for k in range(10):
            b0, b1 = math.pi*k/10, math.pi*(k+1)/10
            q = lambda a, b: w.at(c-1.9*math.cos(a)*math.cos(b), 4.3+1.5*math.sin(a), .35+1.9*math.cos(a)*math.sin(b))
            P = [q(a0, b0), q(a0, b1), q(a1, b1), q(a1, b0)]
            o = np.mean(P, 0)-np.array(w.at(c, 4.3, .35))
            m.face(P, (38, 38, 42), o)
            m.face(P, (30, 30, 34), -o)
    for i, (r, d, col) in enumerate(((1.25, .55, SHADE), (1.02, .62, IRON), (.9, .66, (244, 242, 236)))):       # the clock
        w.prism([(c+r*math.cos(a), 7.75+r*math.sin(a)) for a in np.linspace(0, math.tau, 25)[:-1]], .3, d, col)
    w.prism([(c-.04, 7.75), (c+.04, 7.75), (c+.03, 8.4), (c-.03, 8.4)], .66, .7, IRON)
    w.prism([(c, 7.71), (c+.48, 7.95), (c+.48, 8.01), (c, 7.79)], .66, .7, IRON)
    for k in range(60):                                      # garlands and scrolls round it
        a = rng.uniform(0, math.pi)
        r = rng.uniform(1.5, 3.8)
        u, v = c+r*1.12*math.cos(a), 7.7+r*math.sin(a)*.95
        if abs(u-c) < half-.3 and v < 12.:
            m.ball(w.at(u, v, .32), (0, 1, 0), .3, .24, .3, WHITE, st=4, sl=7)
    m.ball(w.at(c, 11.4, .5), (0, 1, 0), .7, .45, .45, WHITE, st=6, sl=9)
    w.cornice(12.3, [(.25, .5), (.2, .7), (.25, .95)], WHITE, u0=c-half, u1=c+half)
    w.wall(UPPER-.2, TOP+1.2, [h for h in hs if h[1] > UPPER], WHITE, u0=c-half, u1=c+half, d=.3)
    for h in hs:
        w.window(h, .3, d=.3, cols=4, rows=(.72,), frame=SASH, glass=CURTAIN)
        w.surround(h, SHADE, .16, .1, hood="flat", base=.3)
        w.bar(h[0]-.07, h[0]+.07, h[1], h[1]+2.05, .05, .34, WHITE)
        iron(w, h[0], h[1], 1., .45, .55)
    for x in (c-half, c+half):
        n0 = np.subtract(w.at(x, 0), w.at(c, 0))
        m.face([w.at(x, -1.6, 0), w.at(x, -1.6, .3), w.at(x, TOP+1.2, .3), w.at(x, TOP+1.2, 0)], WHITE, n0)
    top = [(c-half*math.cos(a), TOP+1.2+1.5*math.sin(a)) for a in np.linspace(0, math.pi, 15)]
    w.prism(top, -.2, .5, WHITE)                             # segmental gable with a fanlight
    w.prism([(c+(u-c)*.6, TOP+1.3+(v-TOP-1.2)*.62) for u, v in top], .5, .56, (44, 56, 68), mat=2, light=m.pane())
    for p, q in zip(top, top[1:]):
        w.prism([p, q, (q[0], q[1]+.28), (p[0], p[1]+.28)], -.3, .85, WHITE)
    w.cornice(TOP+.9, [(.15, .5), (.2, .8)], WHITE, u0=c-half, u1=c+half)


def crown(m, walls_):
    """The black steel cage of the roof bar: ribs that curve inwards, rings and panels with rhombs."""
    line = []
    for w, u0, u1 in walls_:
        for u in np.arange(u0, u1, 1.9):
            line.append((np.array(w.at(u, 0)[::2]), w.normal(u)))
    prof = [(1.3, TOP+.4), (1.5, TOP+2.4), (2.4, TOP+4.2), (4.2, TOP+5.7), (6.8, TOP+6.7)]
    n = len(line)
    fade = [min(1., .25+k/7, .25+(n-1-k)/7) for k in range(n)]
    P = [[(*(p-o*i), TOP+.4+(v-TOP-.4)*f) for i, v in prof] for (p, o), f in zip(line, fade)]
    Q = lambda p: (p[0], p[2], p[1])
    for k, rib in enumerate(P):
        for a, b in zip(rib, rib[1:]):
            m.pipe(Q(a), Q(b), .13, .11, STEEL, n=5, mat=1, cap0=False, cap1=False)
        if k:
            for j in range(1, len(rib)):
                m.pipe(Q(P[k-1][j]), Q(rib[j]), .07, .07, STEEL, n=4, mat=1, cap0=False, cap1=False)
            for j in (1, 2, 3):                              # a dark rhomb in every other panel
                if (k+j) % 2:
                    a, b, c, d = (np.array(Q(v)) for v in (P[k-1][j], rib[j], rib[j+1], P[k-1][j+1]))
                    o = np.cross(b-a, d-a)
                    R = [(a+b)/2, (b+c)/2, (c+d)/2, (d+a)/2]
                    m.face(R, STEEL, o, mat=1)
                    m.face(R, STEEL, -o, mat=1)
    floor = sh.Polygon([p-o*7.2 for p, o in line]).buffer(0)
    floor = max(sh.get_parts(floor).tolist(), key=lambda p: p.area)
    c = list(floor.simplify(.3).exterior.coords)
    y0, y1 = TOP+.3, TOP+6.
    for a, b in zip(c, c[1:]):                               # the glass room inside
        e = np.subtract(b, a)
        o = np.array([e[1], -e[0]])
        if floor.contains(sh.Point(np.add(a, b)/2+o/np.hypot(*o)*.1)):
            o = -o
        m.face([(a[0], y0, a[1]), (b[0], y0, b[1]), (b[0], y1, b[1]), (a[0], y1, a[1])], (44, 56, 68), (o[0], 0, o[1]), mat=2, light=m.pane())
    plate(m, floor, y1, y1+.35, STEEL)


def hotel():
    q = [np.array(p) for p in ring(223386513)]
    m, rng, mid = Building(ring(223386513)), random.Random(242), np.mean(q, 0)
    out = lambda a, b: (a+b)/2+((a+b)/2-mid)
    front = Curve(m, [q[k] for k in (13, 14, 15, 16, 17, 0, 1, 2, 3, 4, 5, 6)], q[17]+(q[17]-mid)*3)
    north, south = Wall(m, q[13], q[10], out(q[13], q[10])), Wall(m, q[6], q[8], out(q[6], q[8]))
    rear = [Wall(m, q[8], q[9], out(q[8], q[9])), Wall(m, q[9], q[10], out(q[9], q[10]))]
    c, half = front.L/2, 5.2
    parts = [(front, 0., c-half), (front, c+half, front.L), *((w, 0., w.L) for w in (north, south, *rear))]
    for w, u0, u1 in parts:
        n = max(1, round((u1-u0)/3.7))
        lower(w, u0, u1, n, rng)
        gallery(w, u0, u1, n)
        upper(w, u0, u1, n)
    middle(m, front, c, half, rng)
    plate(m, sh.Polygon(q), TOP+.4, TOP+.5, GRAVEL)
    crown(m, [(Wall(m, north.at(20, 0)[::2], q[13], out(q[13], q[10])), 0., 20.), (front, 0., front.L), (south, 0., 20.)])
    for u, d in (32, 8), (38, 12), (26, 14):                 # plant at the back of the roof
        p = south.at(u, 0, -d)
        m.block(p[0], TOP+.4, p[2], 5., 2.3, 4., (196, 196, 194), yaw=math.atan2(south.t[1], south.t[0]))
    m.write("osm_223386513_Marriott_Hotel", "Хотел на Плоштад Македонија")


if __name__ == "__main__":
    river.BUILD = {"hotel": hotel}
    river.main()
