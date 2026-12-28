"""Isa Beg, Ishak Beg (Aladža), Sultan Murat with the Clock Tower, the smaller mosques of the bazaar, the Church of the
Ascension with its timber belfry, and the tombs, from photographs.

    python tools/centar_mosques.py [name ...] [--world data/cache/world]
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
from centar_carsija import (ASHLAR, DOOR, LIME, MARBLE, TILE, WHITE, Frame, arcade, ashlar, bars, dome, drum, feet, fountain, grille, hidden,
                            lattice, leaf, minaret, pointed, porch, railing, start, teeth)
from centar_core import LEAD, masonry
from centar_facade import Wall

OCHRE, PLASTER = (224, 200, 122), (206, 192, 164)


def rect(f, s0, s1, t0, t1):
    return [f(s0, t0), f(s1, t0), f(s1, t1), f(s0, t1)]


def sides(m, q):
    """Walls of an outline that face outwards, whatever its turn."""
    P = sh.Polygon(q)
    for a, b in zip(q, q[1:]+q[:1]):
        a, b = np.array(a, float), np.array(b, float)
        L = np.hypot(*(b-a))
        if L < .05:
            continue
        o = np.array([(b-a)[1], -(b-a)[0]])/L
        yield Wall(m, a, b, (a+b)/2+(o if not P.contains(sh.Point((a+b)/2+o*.05)) else -o))


def lid(m, q, y, col=LEAD, over=.3):
    for t in sh.constrained_delaunay_triangles(sh.Polygon(q).buffer(over, join_style="mitre")).geoms:
        m.face([(x, y, z) for x, z in t.exterior.coords[:3]], col, (0, 1, 0))


def tent(m, q, y, rise, col=LEAD, over=.35):
    """Pyramid of lead sheets over a rectangle."""
    c = np.mean(q, 0)
    o = list(sh.Polygon(q).buffer(over, join_style="mitre").exterior.coords)[:-1]
    for a, b in zip(o, o[1:]+o[:1]):
        out = np.mean([a, b], 0)-c
        m.face([(a[0], y, a[1]), (b[0], y, b[1]), (c[0], y+rise, c[1])], col, (out[0], 4, out[1]))
        n = max(2, int(math.dist(a, b)/.7))
        for k in range(1, n):
            p = np.array(a)+(np.array(b)-a)*k/n
            m.pipe((p[0], y+.03, p[1]), (c[0], y+rise+.02, c[1]), .03, .01, shade(col, 1.15), n=3, cap0=False, cap1=False)


def tiles(m, q, y, rng, slope=.42, over=.6, col=TILE):
    pts = [np.array(p) for p in sh.geometry.polygon.orient(sh.Polygon(q), 1).exterior.coords[:-1]]
    return bazaar.roof(m, pts, [True]*len(pts), y, col, rng, slope=slope, over=over, wood=WOOD[2])


def plain(w, h, d=-.4):
    w.quad(h[0]-h[2]/2, h[0]+h[2]/2, h[1], h[1]+h[3], d, (36, 42, 48), mat=2, light=w.m.pane())


def pierced(w, h, frame=ASHLAR):
    """Upper window: white plaster lattice before the glass."""
    plain(w, h)
    lattice(w, h, (236, 234, 226))
    w.surround(h, frame, .16, .05, sill=False)


def block(m, q, lo, top, seed, low=(), up=(), skip=None, stone=masonry, dress=grille, over=pierced):
    """A mass of the building: walls with rows of windows given as (height, width, height, pitch)."""
    for i, w in enumerate(sides(m, q)):
        if skip and skip(w):
            continue
        rows = []
        for r, kind in [(r, 0) for r in low]+[(r, 1) for r in up]:
            v, a, h, pitch = r
            n = int((w.L-1.)/pitch)
            rows.append((kind, [((k+.5)*w.L/n, v, a, h, False) for k in range(n)]))
        hs = [h for _, r in rows for h in r]
        if stone is masonry:
            masonry(w, 0, w.L, lo-.6, top, seed+i, hs)
        else:
            stone(w, lo-.6, top, hs)
        for kind, r in rows:
            for h in r:
                (over if kind else dress)(w, h)
        teeth(w, top)
        w.bar(-.1, w.L+.1, top+.05, top+.18, -.25, .42, LEAD)


def rear(f, q, first):
    """(s0, s1, t) of the part that steps out at the back: corners `first` and the next one."""
    a, b = (np.array(q[k])-f.o for k in (first, first+1))
    s = sorted((float(a@f.s), float(b@f.s)))
    return s[0], s[1], float(max(a@f.t, b@f.t))


def isa():
    """Isa Beg, 1475: two domes one behind the other, lower wings, a porch of five arches."""
    q = ring(44038732)
    m = start(q)
    f = Frame(q[0], q[1], q[2])
    lo, hi = feet(m, q)
    S, T = f.S, f.T
    s0, s1, back = rear(f, q, 4)
    D, floor = 5.4, hi+.6
    wide = rect(f, 0, S, D, T)
    hall = rect(f, s0, s1, D, back)
    front = f.wall(m, (0, D), (S, D), (S/2, D+3))
    block(m, wide, lo, hi+6.8, 300, low=[(hi+1.1, 1.05, 1.55, 3.6)], up=[(hi+4.2, .8, 1.15, 3.6)])
    m2 = list(sides(m, hall))
    for i, w in enumerate(m2):
        n = max(1, int(w.L/5))
        us = [(k+.5)*w.L/n for k in range(n)]
        up = [(u, hi+7.9, .85, 1.25, False) for u in us]
        low = [(u, hi+1.1, 1.1, 1.6, False) for u in us] if i == 2 else []
        mid = [(u, hi+4.6, .85, 1.25, False) for u in us] if i == 2 else []
        masonry(w, 0, w.L, lo-.6 if i in (1, 2, 3) else hi+6.6, hi+10.6, 340+i, up+low+mid)
        for h in up+mid:
            pierced(w, h)
        for h in low:
            grille(w, h)
        teeth(w, hi+10.6)
        w.bar(-.1, w.L+.1, hi+10.65, hi+10.78, -.25, .42, LEAD)
    lid(m, wide, hi+6.95)
    lid(m, hall, hi+10.8)
    R = (s1-s0)/2*.86
    yaw = math.atan2(f.s[1], f.s[0])
    mid = (D+back)/2
    for k, t in enumerate((D+(mid-D)/2+.6, back-(back-mid)/2-.2)):
        r = min(R, (mid-D)/2*1.02)
        drum(m, *f((s0+s1)/2, t), hi+10.8, r, 1.5+.3*k, LIME, seed=40+k, yaw=yaw, windows=False)
        dome(m, *f((s0+s1)/2, t), hi+12.4+.3*k, r*.93, r*.68, ribs=40)
    for s in (s0/2, (S+s1)/2):
        r = min(s0*.42, 2.6)
        for t in (D+(T-D)*.27, D+(T-D)*.75):
            drum(m, *f(s, t), hi+6.95, r, .7, LIME, seed=int(s*3+t), yaw=yaw, windows=False)
            dome(m, *f(s, t), hi+7.7, r*.92, r*.6, ribs=20, n=28)
    porch(m, f, 0, S, D, floor, floor+3.2, floor+6.2, ASHLAR, 5, floor, t0=D)
    leaf(front, S/2, floor, floor+3., 1.8, .04)
    front.surround((S/2, floor, 1.8, 3., False), MARBLE, .5, .2, sill=False)
    x, z = f(-.6, D+1.)
    minaret(m, x, z, hi, (214, 204, 182), 9., 27., 37.5, r=1.4)
    m.write("osm_44038732_Isa_Beg_Mosque", "Иса-бегова џамија", noSkirt=True, porch=[f(-.5, -.5), f(S+.5, -.5), f(S+.5, D-.02), f(-.5, D-.02)], hide=near(q))


def near(q):
    """The plain minarets the world builder set beside this mosque go."""
    P = sh.Polygon(q).buffer(4)
    out = []
    for b in river.W.buildings:
        if b["area"] < 16 and len(b["ring"]) == 4 and b["h"] > 13 and P.contains(sh.Polygon(b["ring"]).centroid):
            c = sh.Polygon(b["ring"]).centroid
            out += hidden(c.x, c.y, 2.8)
    return out


def spot(q, default):
    for h in near(q):
        c = np.mean(h["ring"], 0)
        return float(c[0]), float(c[1])
    return default


def aladza():
    """Ishak Beg, 1438: a cube with a lead dome on an ochre drum between two wings under lead tents, white pierced windows."""
    q = ring(44038943)
    m = start(q)
    f = Frame(q[0], q[1], q[2])
    lo, hi = feet(m, q)
    S, T = f.S, f.T
    s0, s1, back = rear(f, q, 4)
    D, floor = 4.2, hi+.5
    wide, hall = rect(f, 0, S, D, T), rect(f, s0, s1, D, back)
    ochre = lambda w, h: pierced(w, h, OCHRE)
    block(m, wide, lo, hi+6.2, 400, low=[(hi+.7, .95, 1.15, 3.4)], up=[(hi+3.4, .95, 1.75, 3.4)])
    for i, w in enumerate(sides(m, hall)):
        us = [w.L*k for k in (.25, .75)]
        up = [(u, hi+5.6 if i != 2 else hi+5., .95, 1.8, False) for u in us]
        low = [(u, hi+.7, 1.1, 1.6, False) for u in us] if i == 2 else []
        masonry(w, 0, w.L, lo-.6 if i in (1, 2, 3) else hi+6., hi+8.4, 440+i, up+low)
        for h in up:
            ochre(w, h)
        for h in low:
            grille(w, h)
            w.surround(h, OCHRE, .3, .04, sill=False)
        teeth(w, hi+8.4)
        w.bar(-.1, w.L+.1, hi+8.45, hi+8.58, -.25, .42, LEAD)
    lid(m, hall, hi+8.6)
    tent(m, rect(f, 0, s0, D, T), hi+6.3, 2.2)
    tent(m, rect(f, s1, S, D, T), hi+6.3, 2.2)
    lid(m, rect(f, 0, S, D, T), hi+6.28)
    c, R = f((s0+s1)/2, (D+back)/2), min((s1-s0), back-D)/2
    drum(m, *c, hi+8.6, R*.86, 1.6, OCHRE, seed=44, yaw=math.atan2(f.s[1], f.s[0]), windows=False, stones=False)
    dome(m, *c, hi+10.3, R*.8, R*.62, ribs=36)
    porch(m, f, 0, S, D, floor, floor+2.9, floor+5.2, ASHLAR, 5, floor, lead=False, t0=D)
    w = f.wall(m, (0, D), (S, D), (S/2, D+3))
    leaf(w, S/2, floor, floor+2.7, 1.7, .04)
    w.surround((S/2, floor, 1.7, 2.7, False), OCHRE, .4, .12, sill=False)
    minaret(m, *spot(q, f(-.5, D+1)), hi, (206, 196, 172), 7.5, 21., 30., r=1.25)
    stones(m, f, S, back)
    m.write("osm_44038943_Ishak_Beg_Mosque", "Исхак-бегова (Алаџа) џамија", noSkirt=True, porch=[f(-.5, -.5), f(S+.5, -.5), f(S+.5, D-.02), f(-.5, D-.02)], hide=near(q))


def stones(m, f, S, back):
    """Old gravestones in the grass behind the mosque, some leaning, some with a turban."""
    rng = random.Random(12)
    for _ in range(46):
        s, t = rng.uniform(-2, S+6), rng.uniform(back+2, back+13)
        x, z = f(s, t)
        if river.W.surface(x, z) or any(sh.Polygon(b["ring"]).distance(sh.Point(x, z)) < 1. for b in (river.W.buildings[i] for i in TREE.query(sh.Point(x, z).buffer(1.)))):
            continue
        y = float(bazaar.terrain([(x, z)])[0])-m.base
        h, col = rng.uniform(.5, 1.35), shade((206, 204, 194), rng.uniform(.82, 1.05))
        yaw = math.atan2(f.s[1], f.s[0])+rng.uniform(-.3, .3)
        if rng.random() < .45:
            m.turned(x, z, [(.13, y-.2), (.15, y+h), (.1, y+h+.05), (.2, y+h+.12), (.2, y+h+.3), (.05, y+h+.38)], col, n=8, cap_bot=False)
        else:
            m.block(x, y-.2, z, .42, .2+h, .11, col, yaw=yaw)
            m.block(x, y+h, z, .26, .1, .11, col, yaw=yaw)


TREE = None


def sultan():
    """Sultan Murat, 1436: a long hall under one hipped roof of tiles, a porch of five pointed arches on marble columns, plaster worn grey."""
    q = ring(44026574)
    m = start(q)
    f = Frame(q[0], q[1], q[2])
    lo, hi = feet(m, q)
    S, T = f.S, f.T
    D, floor, top = 6., hi+.55, hi+8.6
    P = sh.Polygon(q)-sh.Polygon(rect(f, -1, S+1, -1, D))
    body = [tuple(c) for c in P.exterior.coords[:-1]]
    front = lambda w: abs((w.a+w.t*w.L/2-f.o)@f.t-D) < .1
    for i, w in enumerate(sides(m, body)):
        n = max(1, int(w.L/3.8))
        us = [(k+.5)*w.L/n for k in range(n)]
        door = [(w.L/2, floor, 1.7, 2.9, False)] if front(w) else []
        low = [(u, hi+1.3, 1.15, 1.75, False) for u in us if not (door and abs(u-w.L/2) < 2.4)]
        up = [(u, hi+5.3, .85, 1.5, True) for u in us]
        w.wall(lo-.6, top, low+up+door, PLASTER, depth=.45)
        for h in low:
            grille(w, h)
        for h in up:
            plain(w, h)
            lattice(w, h, (236, 234, 226))
        for h in door:
            leaf(w, h[0], h[1], h[1]+h[3], h[2], -.35, (42, 104, 72))
            for k in range(2):
                w.surround(h, (142, 178, 172) if k else MARBLE, .3+.3*k, .16-.08*k, sill=False)
        for k in range(int(w.L*1.2)):                        # patches of brick where the plaster has gone
            rng = random.Random(i*100+k)
            u, v = rng.uniform(.5, max(.6, w.L-1.2)), rng.uniform(lo+.3, top-1)
            if rng.random() < .3 and not any(abs(u+.35-h[0]) < h[2]/2+.8 and h[1]-.6 < v < h[1]+h[3]+.5 for h in low+up+door):
                for r in range(3):
                    w.quad(u+rng.uniform(0, .15), u+rng.uniform(.5, .8), v+r*.1, v+r*.1+.06, .012, BRICK)
        w.cornice(top-.25, [(.12, .1), (.13, .25)], ASHLAR)
    porch(m, f, 0, S, D, floor, floor+3.5, top, ASHLAR, 5, floor, lead=False, t0=D)
    tiles(m, q, top+.14, random.Random(8), slope=.36, over=.8)
    minaret(m, *spot(q, f(S+.6, D+1.4)), hi, (212, 200, 174), 9.5, 26., 36., r=1.4)
    m.write("osm_44026574_Sultan_Murat_Mosque", "Султан-муратова џамија", noSkirt=True, porch=[f(-.5, -.5), f(S+.5, -.5), f(S+.5, D-.02), f(-.5, D-.02)], hide=near(q))


def clock():
    """Clock Tower, 1566-1572: six-sided foot of stone and brick, an eight-sided shaft of red brick with a clock on four sides, gallery and small dome."""
    q = ring(44038503)
    m = start(q)
    lo, hi = feet(m, q)
    x, z = np.mean(q, 0)
    R = float(np.mean([math.hypot(a-x, b-z) for a, b in q]))

    def shaft(n, r0, r1, v0, v1, paint, k0=0):
        for k in range(n):
            a, b = math.tau*k/n, math.tau*(k+1)/n
            P = [(x+r*math.cos(t), z+r*math.sin(t)) for r, t in ((r0, a), (r0, b), (r1, b), (r1, a))]
            m.face([(P[0][0], v0, P[0][1]), (P[1][0], v0, P[1][1]), (P[2][0], v1, P[2][1]), (P[3][0], v1, P[3][1])], paint, (math.cos((a+b)/2), 0, math.sin((a+b)/2)))
    for k in range(6):                                       # foot
        a, b = math.tau*k/6, math.tau*(k+1)/6
        r = R*.98
        w = Wall(m, (x+r*math.cos(a), z+r*math.sin(a)), (x+r*math.cos(b), z+r*math.sin(b)), (x+2*r*math.cos((a+b)/2), z+2*r*math.sin((a+b)/2)))
        door = [(w.L/2, hi+.1, 1.05, 2.3, True)] if k == 1 else [(w.L/2, hi+6., .5, 1.3, True)]
        masonry(w, 0, w.L, lo-.6, hi+13., 500+k, door)
        for h in door:
            if k == 1:
                leaf(w, h[0], h[1], h[1]+h[3]-.03, h[2], -.4, WOOD[1], 3)
            else:
                plain(w, h)
            w.archivolt(h, ASHLAR, .2, .07)
        for e in (0, w.L-.4):
            w.bar(e, e+.4, lo-.6, hi+13., 0, .08, ASHLAR)
        w.cornice(hi+13., [(.2, .1), (.2, .3), (.15, .5)], ASHLAR)
    lid6 = [(x+R*1.05*math.cos(math.tau*k/6), z+R*1.05*math.sin(math.tau*k/6)) for k in range(6)]
    lid(m, lid6, hi+13.5, (150, 140, 120), .3)
    shaft(8, R*.74, R*.7, hi+13.4, hi+25.6, BRICK)
    for k in range(8):                                       # shaft: ribs of brick at the corners, sunk panels, clock
        a, b = math.tau*k/8, math.tau*(k+1)/8
        r = R*.72
        w = Wall(m, (x+r*math.cos(a), z+r*math.sin(a)), (x+r*math.cos(b), z+r*math.sin(b)), (x+2*r*math.cos((a+b)/2), z+2*r*math.sin((a+b)/2)))
        for e in (0, w.L-.34):
            w.bar(e, e+.34, hi+13.5, hi+25.6, 0, .16, shade(BRICK, 1.12))
        for v in (hi+17.3, hi+21.2, hi+25.2):
            w.bar(0, w.L, v, v+.34, 0, .2, shade(BRICK, 1.16))
        for v in np.arange(hi+13.8, hi+25.2, .42):
            w.quad(.36, w.L-.36, v, v+.035, .03, (196, 178, 154))
        w.window((w.L/2, hi+14.6, .7, 1.7, True), -.05, cols=1, rows=(.5,), frame=WHITE)
        if k % 2 == 0:
            core.disc(w, w.L/2, hi+23.3, 1.05, 0, .12, (236, 232, 220), 24)
            core.disc(w, w.L/2, hi+23.3, 1.18, 0, .09, (60, 54, 48), 24)
            for j in range(12):
                t = math.tau*j/12
                w.bar(w.L/2+.86*math.sin(t)-.03, w.L/2+.86*math.sin(t)+.03, hi+23.3+.86*math.cos(t)-.09, hi+23.3+.86*math.cos(t)+.09, .12, .135, (40, 36, 34))
            for t, l, wd in ((math.radians(305), .5, .05), (math.radians(60), .78, .035)):
                p, e = np.array((w.L/2, hi+23.3)), np.array((math.sin(t), math.cos(t)))
                o = np.array((e[1], -e[0]))*wd
                w.prism([tuple(p-o), tuple(p+o), tuple(p+e*l+o*.5), tuple(p+e*l-o*.5)], .13, .15, (30, 28, 28))
    m.turned(x, z, [(R*.74, hi+25.5), (R*.98, hi+26.1), (R*.98, hi+26.3), (R*.5, hi+26.3)], ASHLAR, n=8, smooth=False, cap_bot=False)
    for k in range(8):                                       # gallery
        a, b = math.tau*k/8, math.tau*(k+1)/8
        r = R*.93
        w = Wall(m, (x+r*math.cos(a), z+r*math.sin(a)), (x+r*math.cos(b), z+r*math.sin(b)), (x+2*r*math.cos((a+b)/2), z+2*r*math.sin((a+b)/2)))
        for u in np.linspace(.05, w.L-.05, 10):
            m.pipe(w.at(u, hi+26.3, 0), w.at(u, hi+27.3, 0), .018, .018, IRON, n=3, mat=1)
        w.bar(0, w.L, hi+27.28, hi+27.34, -.03, .03, IRON)
    shaft(8, R*.56, R*.54, hi+26.3, hi+30.4, shade(BRICK, 1.1))
    for k in range(8):
        a, b = math.tau*k/8, math.tau*(k+1)/8
        r = R*.555
        w = Wall(m, (x+r*math.cos(a), z+r*math.sin(a)), (x+r*math.cos(b), z+r*math.sin(b)), (x+2*r*math.cos((a+b)/2), z+2*r*math.sin((a+b)/2)))
        h = (w.L/2, hi+27., .9, 2.4, True)
        w.window(h, -.04, cols=2, rows=(.6,), frame=WOOD[0])
        w.archivolt(h, ASHLAR, .14, .08, key=False)
        w.cornice(hi+30.3, [(.12, .1), (.14, .3)], ASHLAR)
    dome(m, x, z, hi+30.6, R*.58, R*.5, col=(112, 118, 108), ribs=16, n=24)
    m.write("osm_44038503_Clock_Tower", "Саат-кула", noSkirt=True)


def tomb(way, name, title, n, high, wall, tile=None):
    """An open or closed tomb with n sides under a dome."""
    q = ring(way)
    m = start(q)
    lo, hi = feet(m, q)
    x, z = np.mean(q, 0)
    R = float(np.mean([math.hypot(a-x, b-z) for a, b in q]))
    for k in range(n):
        a, b = math.tau*(k-.5)/n, math.tau*(k+.5)/n
        P = lambda r, t: (x+r*math.cos(t), z+r*math.sin(t))
        w = Wall(m, P(R, a), P(R, b), P(2*R, (a+b)/2))
        arch = (w.L/2, hi+.4, w.L*.72, high-.9, True)
        hs = [(w.L/2, hi+.8 if k else hi+.1, min(.95, w.L*.35), 1.5 if k else 2.1, False)]
        ashlar(w, lo-.6, hi+high, hs, wall, seed=way % 97+k)
        for h in hs:
            if k:
                grille(w, h)
            else:
                leaf(w, h[0], h[1], h[1]+h[3], h[2], -.4, WOOD[1])
        w.archivolt(arch, MARBLE, .2, .07, key=False)
        w.cornice(hi+high, [(.12, .12), (.12, .28), (.12, .42)], MARBLE)
        r = R*.86
        w = Wall(m, P(r, a), P(r, b), P(2*r, (a+b)/2))
        w.quad(0, w.L, hi+high+.2, hi+high+1.7, 0, tile or wall)
        if tile:                                             # band of blue tiles
            for i in range(int(w.L/.3)):
                for j in range(4):
                    if (i+j) % 2:
                        u, v = i*.3+.15, hi+high+.42+j*.27
                        w.prism([(u-.12, v), (u, v-.12), (u+.12, v), (u, v+.12)], 0, .02, (36, 96, 150) if j % 2 else (236, 236, 226))
        w.cornice(hi+high+1.7, [(.12, .14), (.12, .3)], MARBLE)
    m.turned(x, z, [(R+.35, hi+high+.36), (R*.86, hi+high+.5)], LEAD, n=n, smooth=False, cap_bot=False, cap_top=False)
    dome(m, x, z, hi+high+1.95, R*.86, R*.66, col=(104, 88, 76) if tile else LEAD, ribs=24)
    m.write(name, title, noSkirt=True)


def tombs():
    tomb(1559869040, "osm_1559869040_Ishak_Beg_Tomb", "Турбе кај Алаџа џамија", 6, 4.6, (206, 202, 190), tile=(74, 142, 182))
    tomb(393237748, "osm_393237748_Gazi_Ishak_Bey_Tomb", "Турбе на Гази Исхак-бег", 8, 4.8, (210, 204, 188))
    tomb(1559869027, "osm_1559869027_Jigit_Pasha_Tomb", "Турбе на Јигит-паша", 6, 3.2, (214, 208, 194))


def quarter(way, name, title, stone, floors, dome_r, seed):
    """A small mosque among the houses: a plain block with a tiled roof or a dome, a glazed entrance, its minaret."""
    q = ring(way)
    m = start(q)
    lo, hi = feet(m, q)
    top, rng = hi+floors, random.Random(seed)
    for i, w in enumerate(sides(m, q)):
        n = max(1, int(w.L/3.4))
        us = [(k+.5)*w.L/n for k in range(n)]
        door = [(us[n//2], hi+.1, 1.5, 2.6, True)] if i == 0 else []
        low = [(u, hi+1.1, 1.05, 1.7, False) for u in us if not (door and u == us[n//2])]
        up = [(u, hi+4.2, .75, 1.35, True) for u in us] if floors > 6 else []
        if stone:
            masonry(w, 0, w.L, lo-.6, top, seed+i, low+up+door)
            teeth(w, top)
        else:
            w.wall(lo-.6, top, low+up+door, WHITE, depth=.45)
            w.bar(0, w.L, lo-.6, hi+.5, 0, .05, STONE)
            w.cornice(top-.25, [(.12, .1), (.13, .25)], WHITE)
        for h in low:
            grille(w, h)
        for h in up:
            w.window(h, .3, cols=2, rows=(.5,), frame=WHITE)
        for h in door:
            leaf(w, h[0], h[1], h[1]+h[3]-.04, h[2], -.35)
            w.archivolt(h, ASHLAR, .34, .1, base=.02)
    if dome_r:
        lid(m, q, top+.15)
        c = np.mean(q, 0)
        drum(m, *c, top+.15, dome_r, 1.1, LIME, seed=seed, windows=False)
        dome(m, *c, top+1.4, dome_r*.92, dome_r*.58)
    else:
        tiles(m, q, top+.02, rng, over=.6)
    a = np.array(q[0])+(np.array(q[0])-np.mean(q, 0))*.06
    minaret(m, *spot(q, tuple(a)), hi, (232, 230, 222) if not stone else (206, 196, 174), floors*.8, floors+8.5, floors+16., r=.95)
    m.write(name, title, noSkirt=True, hide=near(q))


def small():
    quarter(479135286, "osm_479135286_Hadzi_Balaban_Mosque", "Хаџи Балабан џамија", False, 6.6, 0, 61)
    quarter(1559869046, "osm_1559869046_Hudaverdi_Mosque", "Худаверди џамија", False, 5.6, 0, 62)
    quarter(465669604, "osm_465669604_Dukandzik_Mosque", "Дуќанџик џамија", True, 6.4, 5.6, 63)


def spas():
    """Church of the Ascension: low walls of field stone, half in the ground, clay tiles, iron shutters, reliefs of marble let into the wall."""
    q = ring(1137300477)
    m = start(q)
    core.W = river.W
    lo, hi = feet(m, q)
    top, rng = hi+3.3, random.Random(3)
    for i, w in enumerate(sides(m, q)):
        n = int(w.L/2.9)
        hs = [((k+.5)*w.L/n, hi+1.3, .95, 1.3, False) for k in range(n)] if w.L > 6 else []
        masonry(w, 0, w.L, lo-.6, top, 600+i, hs)
        w.bar(0, w.L, lo-.6, hi+.35, 0, .1, (222, 220, 210))
        for h in hs:
            plain(w, h, -.3)
            for s in (-1, 1):                                # shutters, closed on every other window
                u = h[0]+s*(h[2]/4 if rng.random() < .5 else h[2]*.76)
                w.bar(u-h[2]*.24, u+h[2]*.24, h[1], h[1]+h[3], .02 if abs(u-h[0]) > .4 else -.12, .06 if abs(u-h[0]) > .4 else -.08, WOOD[2])
        for k in range(int(w.L/4)):
            u = 2.+k*4
            if u < w.L-1:
                w.bar(u-.3, u+.3, hi+.42, hi+1.15, 0, .07, MARBLE)
                w.bar(u-.2, u+.2, hi+.52, hi+1.05, .07, .1, shade(MARBLE, .9))
    tiles(m, q, top, rng, slope=.45, over=.45)
    m.write("osm_1137300477_St_Spas", "Црква Вознесение Христово (Св. Спас)", noSkirt=True)
    lodge(1137300483, "osm_1137300483_St_Spas_Lodge", 1)
    lodge(1137300478, "osm_1137300478_St_Spas_Belfry", 2, belfry=True)


def lodge(way, name, seed, belfry=False):
    """The low ranges round the churchyard: rough wall to the street, dark posts on marble feet to the court."""
    q = ring(way)
    m = start(q)
    lo, hi = feet(m, q)
    top, rng = hi+3.1, random.Random(seed)
    yard = np.array((645., -392.))
    for i, w in enumerate(sides(m, q)):
        mid = w.a+w.t*w.L/2
        open_ = (yard-mid)@w.n > 0 and w.L > 5
        if open_:
            w.wall(lo-.6, top, [(w.L/2, hi+.1, 1.1, 2.2, True)], WHITE, d=-.0, depth=.3)
            leaf(w, w.L/2, hi+.1, hi+2.2, 1.1, -.25, WOOD[2], 3)
            for u in np.arange(1.6, w.L-1, 2.6):
                if abs(u-w.L/2) > 1.2:
                    w.window((u, hi+1., .7, 1.2, True), -.03, cols=1, rows=(.6,), frame=WOOD[2])
                    w.archivolt((u, hi+1., .7, 1.2, True), WHITE, .1, .06, key=False)
            w.bar(1., w.L-1., hi+.45, hi+.52, 0, .5, WOOD[2])
        else:
            masonry(w, 0, w.L, lo-.6, top, 620+seed*10+i)
    tiles(m, q, top, rng, slope=.42, over=.75)
    if belfry:                                               # four storeys of timber, each with its own little roof
        x, z = np.mean(q, 0)
        y = hi+3.6
        for k, (r, h) in enumerate(((1.9, 2.5), (1.65, 2.3), (1.45, 2.2))):
            for a in range(4):
                t = math.pi/4+a*math.pi/2+.3
                m.pipe((x+r*1.15*math.cos(t), y, z+r*1.15*math.sin(t)), (x+(r-.2)*1.15*math.cos(t), y+h, z+(r-.2)*1.15*math.sin(t)), .13, .12, WOOD[2], n=4)
                t2 = t+math.pi/2
                p, e = np.array((x+r*1.1*math.cos(t), z+r*1.1*math.sin(t))), np.array((x+r*1.1*math.cos(t2), z+r*1.1*math.sin(t2)))
                w = Wall(m, p, e, (p+e)-np.array((x, z)))
                w.bar(0, w.L, y+.9, y+1., -.04, .04, WOOD[2])
                w.bar(0, w.L, y, y+.16, -.06, .06, WOOD[2])
                for u in np.linspace(.2, w.L-.2, 7):
                    w.bar(u-.025, u+.025, y+.16, y+.9, -.03, .02, WOOD[2])
                m.pipe(w.at(.1, y+1., 0), w.at(w.L*.45, y+h-.1, 0), .05, .05, WOOD[2], n=4)
                m.pipe(w.at(w.L-.1, y+1., 0), w.at(w.L*.55, y+h-.1, 0), .05, .05, WOOD[2], n=4)
            m.turned(x, z, [((r+.75)*1.3, y+h-.05), ((r+.75)*1.3, y+h+.05), ((r-.1)*1.1, y+h+.55)], shade(WOOD[2], .8), n=4, smooth=False)
            if k == 1:
                m.turned(x, z, [(.42, y+.9), (.4, y+1.05), (.27, y+1.3), (.2, y+1.7), (.05, y+1.78)], (120, 96, 52), n=12, mat=1)
            y += h+.4
        m.turned(x, z, [(2.4, y-.35), (.1, y+.75)], shade(WOOD[2], .8), n=4, smooth=False)
        m.block(x, y+.7, z, .06, 1.1, .06, (170, 150, 90), mat=1)
        m.block(x, y+1.35, z, .5, .06, .06, (170, 150, 90), mat=1)
    m.write(name, "Св. Спас, двор", noSkirt=True)


def baths():
    """Şengül hammam: broken walls of the old bath and one dome that still stands."""
    q = ring(1559869013)
    m = start(q)
    lo, hi = feet(m, q)
    rng = random.Random(2)
    for i, w in enumerate(sides(m, q)):
        us = np.linspace(0, w.L, max(3, int(w.L/1.7)))
        tops = [hi+rng.uniform(2.2, 4.6) for _ in us]
        for (a, b), h in zip(zip(us, us[1:]), tops):
            masonry(w, a, b, lo-.5, h, 700+i*20+int(a))
            w.bar(a, b, h-.02, h, -.7, .02, (160, 146, 122))
            w.quad(a, b, lo-.5, h, -.7, (150, 136, 114))
    c = np.mean(q, 0)
    drum(m, *c, hi+2.9, 3.6, 1.2, LIME, seed=9, windows=False)
    dome(m, *c, hi+4.2, 3.3, 2.3, col=(150, 134, 112), ribs=0)
    m.write("osm_1559869013_Sengul_Amam", "Шенѓул амам", noSkirt=True)


def tree(f):
    def run():
        global TREE
        TREE = sh.STRtree([sh.Polygon(b["ring"]) for b in river.W.buildings])
        f()
    return run


if __name__ == "__main__":
    river.BUILD = {"isa": isa, "aladza": tree(aladza), "sultan": sultan, "clock": clock, "tombs": tombs, "small": small, "spas": spas, "baths": baths}
    river.main()
