"""The City Trade Centre (GTC) with its towers, Holiday Inn and the Soravia Centre, modelled from photographs.

    python tools/centar_gtc.py [mall] [towers] [quay] [holiday] [soravia] [signs [--world PATH]]
"""
import copy
import math
import random

import numpy as np
import shapely as sh

import centar_river as river
from centar_buildings import ring
from centar_facade import Building, Wall
from centar_ministries import walls

PANEL, PANEL_D, CONCRETE, CONCRETE_D = (222, 214, 194), (196, 187, 166), (188, 180, 162), (150, 143, 128)
WHITE, YELLOW, GREY, HEDGE, GRAVEL = (232, 231, 226), (226, 176, 34), (96, 104, 112), (62, 92, 46), (158, 154, 146)
AWNING = ((28, 62, 132), (236, 234, 226), (150, 38, 36), (40, 96, 72), (224, 188, 90), (58, 62, 70))
METAL = (40, 44, 48)


SIGNS = None                                                # the model of the lit signs while signs() collects them


class Signs(river.Part):
    """Letters and boards that glow at night: fixtures, not windows, so they cannot be part of the building's own model."""
    dy = 0.

    def face(self, pts, col, out, **kw):
        super().face([(x, y+self.dy, z) for x, y, z in pts], col, out, **kw)

    def pane(self):
        self.light += 1
        return self.light


def sign(w):
    """The same wall for its sign: drawn into the model of the signs, or not at all."""
    w = copy.copy(w)
    if SIGNS:
        SIGNS.dy = float(np.mean(river.W.th_v(*np.array(w.m.ring).T)))
    w.m = SIGNS or Signs(w.m.cx, w.m.cz)
    return w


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
            w.m.face(P, c, (w.n[0]*up*.4, up, w.n[1]*up*.4))
        w.bar(a, b, v-.85, v-.6, base+d-.03, base+d, c, ends=False)


def mall():
    """Two shopping galleries under a floating band of ribbed white panels that hang on yellow brackets."""
    q = ring(28212881)
    m = Building(q)
    rng = random.Random(1973)
    V1, V2, TOP = 4.3, 9., 14.2
    for level, (inner, v0, v1) in enumerate(((offset(q, -2.2), .0, V1), (offset(q, -1.6), 5.4, V2))):
        for w in walls(m, inner):                            # the shop fronts, set back under the slabs
            n = max(1, round(w.L/4.))
            s = w.L/n
            w.bar(0, w.L, v1-.75, v1, 0, .12, CONCRETE_D, ends=False)
            for k in range(n):
                a, b = k*s, (k+1)*s
                w.quad(a, b, v0, v0+.3, 0, METAL)
                w.quad(a, b, v0+.3, v1, 0, (52, 66, 76), mat=2, light=m.pane())
                for x in (a, (a+b)/2):
                    w.bar(x-.05, x+.05, v0, v1-.7, 0, .1, METAL, ends=False)
                w.bar(a, b, v0+2.5, v0+2.6, 0, .1, METAL, ends=False)
                if s > 3 and rng.random() < .75:             # name boards of the shops
                    w.bar(a+.4, b-.4, v1-.68, v1-.12, .1, .24, rng.choice(((206, 36, 40), (24, 78, 150), (30, 34, 38), (240, 238, 230), (28, 128, 84), (238, 176, 30))))
                if s > 3 and (level or k % 3) and rng.random() < .8:
                    c = rng.choice(AWNING)
                    awning(w, a+.15, b-.15, v1-.75, c, 1.9 if level else 1.5, stripe=(236, 234, 226) if rng.random() < .25 else None)
    slab(m, q, V1, V1+.35, CONCRETE)
    slab(m, q, V2, V2+.3, CONCRETE_D)
    for w in walls(m, q):
        n = max(1, round(w.L/6.8))
        for k in range(n+1):                                 # pillars of the arcade
            u = min(max(k*w.L/n, .45), w.L-.45)
            w.bar(u-.32, u+.32, 0, V1, -.75, -.1, CONCRETE)
            w.bar(u-.22, u+.22, V1+.3, V2, -.6, -.2, CONCRETE)
    for w in walls(m, offset(q, .9)):                        # gallery parapet with its planters
        w.bar(0, w.L, V1-.35, V1+1.15, -.25, 0, WHITE)
        w.quad(0, w.L, V1-.35, V1+1.15, -.95, CONCRETE_D)
        w.quad(0, w.L, V1-.35, V1+1.15, -.25, WHITE)
        for v, up in (V1-.35, -1), (V1+1., 1):
            m.face([w.at(0, v, -.95), w.at(w.L, v, -.95), w.at(w.L, v, 0), w.at(0, v, 0)], CONCRETE_D, (0, up, 0))
        if w.L > 3:
            hedge(m, w, V1+1., .3, w.L-.3, -.55, rng)
        for k in range(1, int(w.L/3.4)+1):
            w.bar(k*3.4-.03, k*3.4+.03, V1-.3, V1+1.1, 0, .02, CONCRETE_D, ends=False)
    band = [w for w in walls(m, offset(q, .55))]
    for w in band:                                           # the hanging panels
        n = max(1, round(w.L/7.6))
        s = w.L/n
        for v, up in (V2-.1, -1), (TOP, 1):
            m.face([w.at(0, v, -.6), w.at(w.L, v, -.6), w.at(w.L, v, 0), w.at(0, v, 0)], PANEL_D, (0, up, 0))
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
    # signs over the west entrance, the park side and the river side
    big = sorted(band, key=lambda w: -w.L)
    west = min(band, key=lambda w: (w.a[0]+w.t[0]*w.L/2) if w.L > 25 else 1e9)
    for w in {id(w): w for w in (west, big[0], big[1], big[2])}.values():
        u, c = w.L/2, (214, 226, 238)
        right = np.sign(np.array([w.n[1], -w.n[0]]) @ w.t)   # +1 when u runs to the right of the onlooker
        w = sign(w)
        lit = w.m.pane()
        w.text("ГТЦ", u+right*2.4, V2+1.5, 1.9, .06, .3, c, mat=2, light=lit)
        x = u-right*3.1
        for k in range(4):                                   # the grid emblem
            w.bar(x-1.5, x+1.5, V2+1.5+k*.58, V2+1.62+k*.58, .06, .3, c, mat=2, light=lit)
            w.bar(x-1.5+k*.96, x-1.38+k*.96, V2+1.5, V2+3.36, .06, .3, c, mat=2, light=lit)
    slab(m, q, TOP-.05, TOP+.05, GRAVEL)

    # ---- the roof: hedges at the edge, lawns, rooflights and plant rooms, clear of the towers
    towers = sh.union_all([sh.Polygon(ring(w)).buffer(1.5) for w in TOWERS])
    free = sh.Polygon(q).buffer(-2.2).difference(towers)
    for w in walls(m, offset(q, -1.4)):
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
    m.write("osm_28212881_GTC", "Градски трговски центар")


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
    w, u = front, front.L/2
    right = np.sign(np.array([w.n[1], -w.n[0]]) @ w.t)
    v = top+1.7
    for d in (-1.6,):
        x = u-right*7.6
        s = sign(w)
        s.bar(x-1.5, x+1.5, v, v+3., d-.3, d+.1, (30, 150, 84), mat=2, light=s.m.pane())
        s.text("H", x, v+.55, 1.9, d+.1, d+.2, (240, 246, 240), mat=2, light=s.m.pane())
        s.text("Holiday Inn", u+right*1.6, v+.5, 2., d-.2, d+.1, (40, 190, 96), mat=2, light=s.m.pane())
        for k in range(9):
            p, r = w.at(u-9+k*2.2, top+.2, d-.1), w.at(u-9+k*2.2, v+.6, d-.1)
            m.pipe(p, r, .06, .06, GREY, n=5, mat=1)
        w.bar(u-9, u+9, v-.1, v+.02, d-.16, d-.04, GREY, mat=1)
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
    for w in inner:                                          # white boards with the red heart
        right = np.sign(np.array([w.n[1], -w.n[0]]) @ w.t)
        u, h = w.L/2, 3.1
        wd = min(w.L*.8, 17.)
        w.bar(u-wd/2, u+wd/2, top2+.3, top2+.3+h, -.5, 0, (244, 244, 242))
        w.text("vip", u-right*wd*.22, top2+1.1, 1.5, 0, .12, (40, 42, 46))
        c, y = u+right*wd*.25, top2+1.05
        w = sign(w)
        lit = w.m.pane()
        for e in (-1, 1):
            w.prism([(c+e*.5+.55*math.cos(k*math.tau/12), y+1.05+.55*math.sin(k*math.tau/12)) for k in range(12)], 0, .14, (222, 34, 40), mat=2, light=lit)
        w.prism([(c-.98, y+.8), (c+.98, y+.8), (c, y-.25)], 0, .14, (222, 34, 40), mat=2, light=lit)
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


def evn():
    """The red letters and sun wheel on the roof truss of the EVN tower, towards the square."""
    q = ring(1366550563)
    c, (a, b) = np.mean(q, 0), (np.array((358.6, 266.7)), np.array((387.6, 249.3)))
    w = sign(Wall(Building(q), c-(b-a)/2, c+(b-a)/2, (a+b)/2))
    red, u, k = (222, 34, 40), w.L/2, np.sign(np.array([w.n[1], -w.n[0]]) @ w.t)
    w.text("EVN", u+k*2.6, 36.6, 4.2, .3, .7, red, mat=2, light=w.m.pane())
    for i in range(12):
        t = math.tau*i/12
        x, y = u-k*7.6+1.35*math.cos(t), 38.7+1.35*math.sin(t)
        p = np.array((math.cos(t), math.sin(t)))
        r = np.array((-p[1], p[0]))*.17
        w.prism([(x, y)+p*g+r*e for g, e in ((-.75, .5), (-.75, -.5), (.75, -1), (.75, 1))], .3, .6, red, mat=2, light=w.m.pane())


def signs():
    global SIGNS
    SIGNS = Signs(580., 310.)
    for model in mall, holiday, soravia, evn:
        model()
    m, SIGNS = SIGNS, None
    m.write("osm_square_centar_signs", [(380, 200), (720, 200), (720, 400), (380, 400)], "Светлечки натписи, Центар")


BUILD = {"mall": mall, "towers": towers, "quay": quay, "holiday": holiday, "soravia": soravia, "signs": signs}

if __name__ == "__main__":
    river.BUILD = BUILD
    river.main()
