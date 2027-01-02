"""Gradski Zid and the towers beside the hospital, by Kocho Racin Boulevard, from photographs: eight concrete point towers, the
stepped green and beige high-rise, the long slab with its bay windows and roof terraces, the brown-glass house by the mall,
Grand Offices. The storeys use the bays of centar_town.py. Entrances and courtyard sides are composed.

    python tools/centar_towers.py [name ...] [--world data/cache/world]
"""
import math
import random

import numpy as np
import shapely as sh

import centar_river as river
import centar_town as town
from centar_bazaar import shade
from centar_buildings import ring
from centar_east import GRAVEL, form
from centar_facade import Building, Wall
from centar_gtc import plate
from centar_stack import STEEL, Frame, cooler, dish, edges, lid, mast, panes, parapet, plant, rails, seams, stack

CONC, CONC_D, JOINT = (190, 182, 166), (160, 152, 137), (140, 132, 118)


def look(wall, **kw):
    d = dict(wall=wall, second=shade(wall, .8), base=shade(wall, .8), trim=None, pilaster=None, frame=(232, 232, 226), shopframe=(62, 66, 70), iron=(70, 72, 74),
             glass=(50, 64, 74), rail="solid", parapet=None, reach=1.25, sill=.92, hood=None, cool=True, shop=4.2, mix=True, step=.12, door=(70, 76, 82), shutter=None,
             slate=(84, 82, 84), room=3.)
    return {**d, **kw}


def program(bays, lk, closed=.35, belt=None):
    """Skin that lays the same bays (letters of centar_town.py) on every storey."""
    def skin(w, u0, u1, v, F, k, c):
        rng, L = c["rng"], u1-u0
        sub = Shift(w, u0, L)
        kinds = bays if isinstance(bays, str) else bays[c["side"] % len(bays)]
        for kind, a, b in town.layout(kinds, L):
            if kind == "l" and rng.random() < closed:
                kind = "g"
            town.bay(w.m, sub, kind, a, b, v, F, lk, rng, 4., True)
        if belt and L > .6:
            w.bar(u0, u1, v-.14, v+.1, 0, .07, belt, ends=False)
    return skin


class Shift(Wall):
    """A stretch of another wall with its own zero."""

    def __init__(self, w, u0, L):
        self.__dict__.update(w.__dict__)
        self.a, self.L = w.a+w.t*u0, L


def concrete(w, u0, u1, v, F, k, c):
    w.quad(u0, u1, v, v+F, 0, CONC)
    form(w, u0, u1, v, v+F, 0, .7)
    w.quad(u0, u1, v, v+.05, .012, JOINT)


def lobby(frame=(70, 72, 74), base=CONC_D):
    def skin(w, u0, u1, v, F, k, c):
        L = u1-u0
        w.quad(u0, u1, v-1.2, v+.35, 0, base)
        if L < 2.2:
            return w.quad(u0, u1, v+.35, v+F, 0, base)
        panes(w, u0, u1, v+.35, v+F-.9, -.08, 1.5, frame, rows=(.72,), open_=c["rng"])
        w.quad(u0, u1, v+F-.9, v+F, 0, base)
        w.bar(u0, u1, v+F-.55, v+F-.4, 0, .9, shade(base, .9))
    return skin


TOWERS = {38001874: ("M13", 0), 38107826: ("M14", 1), 445297811: ("B15", 2), 38081361: ("B16", 3), 38001880: ("B17", 1), 38001881: ("B18", 2), 38001882: ("B19", 0), 38001884: ("B20", 3)}


def point(way):
    """Concrete point tower: every front has a bay that steps forward, blank fins at its corners, stacks of balconies."""
    title, turn = TOWERS[way]
    q, rng = ring(way), random.Random(way)
    m = Building(q)
    site = sh.Polygon(q)
    r = list(site.minimum_rotated_rectangle.exterior.coords)
    r = r[turn:-1]+r[:turn]
    f = Frame(r[0], r[1])
    if f.back(r[3])[1] < 0:
        f.n = -f.n
    A, B = math.dist(r[0], r[1]), math.dist(r[1], r[2])
    k = .9 if way in (38001884, 38107826) else 0.
    R = f.box
    tint = rng.choice((1., .97, 1.03))
    wall = shade(CONC, tint)
    lk = look(wall, second=shade(wall, .88), parapet=shade(wall, 1.05), reach=1.15)
    warm = look((178, 150, 122), frame=(226, 224, 216), parapet=shade(wall, 1.05), reach=1.15)
    n = 13
    face, flank = program("wbbw", warm, .5, CONC_D), program("wiw", lk, .5)
    slim = lambda w, u0, u1, v, F, k_, c: program("l", lk, .45)(w, u0, u1, v, F, k_, c) if u1-u0 > 2.3 else concrete(w, u0, u1, v, F, k_, c)
    core = R(1.7, 1.7, A-1.7, B-1.7)
    def bump(w, u0, u1, v, F, k_, c):
        return face(w, u0, u1, v, F, k_, c) if u1-u0 > 6 else concrete(w, u0, u1, v, F, k_, c)
    def bump2(w, u0, u1, v, F, k_, c):
        return flank(w, u0, u1, v, F, k_, c) if u1-u0 > 6 else concrete(w, u0, u1, v, F, k_, c)
    e = A*.2
    vols = [(core, 1, n, slim, GRAVEL), (R(e, k, A-e, 3), 1, n-1, bump, GRAVEL), (R(e, B-3, A-e, B-k), 1, n-1, bump, GRAVEL),
            (R(k, e, 3, B-e), 1, n, bump2, GRAVEL), (R(A-3, e, A-k, B-e), 1, n, bump2, GRAVEL), (R(2.6, 2.6, A-2.6, B-2.6), 0, 1, lobby(), None)]
    vols += [(R(A*.34, B*.34, A*.66, B*.66), n, n+1, concrete, GRAVEL)]
    lv = stack(m, vols, rng, [3.6]+[2.85]*(n-1)+[3.3])
    for (p, a, b, *_), hh in zip(vols[:5], (.9, .9, .9, 1.1, 1.1)):
        rest = sh.union_all([v[0] for v in vols[:6] if v[2] > b or (v[2] == b and v[0] is not p and v[0] is core)] or [sh.Polygon()])
        for g in sh.get_parts(p.difference(rest.buffer(.01))):
            if g.area > 2:
                parapet(m, g, lv[b], hh, wall)
    # fins at the corners of the bays run from the street to above the roof
    for u, v, su, sv in [(x, y, .42, 1.5) for x in (e, A-e) for y in (k+.35, B-k-.35)]+[(x, y, 1.5, .42) for x in (k+.35, A-k-.35) for y in (e, B-e)]:
        x, z = f(u, v)
        m.block(x, -1.2, z, su, lv[n]+2.4, sv, wall, yaw=f.yaw)
    for u, v in (2.1, 2.1), (A-2.1, 2.1), (2.1, B-2.1), (A-2.1, B-2.1):   # corner pillars at street level
        x, z = f(u, v)
        m.block(x, -1.2, z, .7, lv[1]+1.2, .7, wall, yaw=f.yaw)
    plant(m, core.difference(R(A*.3, B*.3, A*.7, B*.7)), lv[n], rng, 12, CONC_D)
    x, z = f(A*.5, B*.5)
    mast(m, x, lv[n+1], z, rng.uniform(4, 7), red=False)
    for i in range(3):
        a = rng.uniform(0, 6.2)
        dish(m, x+math.cos(a)*2, lv[n+1], z+math.sin(a)*2, rng.uniform(1, 2.2), .5, .6)
    w = Wall(m, f(0, k), f(A, k), out=f(A/2, -50))           # way in with canopy, steps, letter boxes' panel, number
    c = A/2
    w.bar(c-2.8, c+2.8, 2.75, 3., -2, 1.6, shade(wall, .9))
    for s in (-2.6, 2.6):
        w.bar(c+s-.12, c+s+.12, -1.2, 2.75, 1.25, 1.5, CONC_D)
    for s in range(2):
        w.bar(c-2.4, c+2.4, -1.2, .34-.17*s, -2.2+.36*(s+6), -2.2+.36*(s+7), CONC_D)
    w.text(title, c, 3.05, .55, 1.5, 1.56, (52, 56, 62), mat=1)
    m.write(f"osm_{way}_Tower_{title}", f"Кула {title}")


PINKISH, SAGE, SAGE_D = (196, 176, 156), (140, 168, 142), (108, 134, 112)


def green_ribs(w, u0, u1, v, F, k, c):
    """Beige ribs between stacks of windows with pale green spandrels."""
    L, rng = u1-u0, c["rng"]
    if L < 3:
        w.quad(u0, u1, v, v+F, 0, PINKISH)
        return w.quad(u0, u1, v, v+.04, .01, shade(PINKISH, .8))
    n = max(1, round(L/2.3))
    s = L/n
    blank = c["side"] % 3 == 1 and L > 8
    for i in range(n):
        a, b = u0+s*i, u0+s*(i+1)
        if blank and i < n*.55:
            w.quad(a, b, v, v+F, 0, PINKISH)
            w.quad(a, b, v, v+.04, .01, shade(PINKISH, .8))
            continue
        w.quad(a+.3, b-.3, v, v+.95, -.14, SAGE)
        w.quad(a+.34, b-.34, v+.1, v+.85, -.13, shade(SAGE, 1.06))
        h = ((a+b)/2, v+.95, s-.6, F-1.2, False)
        w.window(h, .2, cols=2, rows=(), frame=(226, 226, 220))
        if rng.random() < .45:
            w.quad(a+.34, b-.34, v+F-.25-(F-1.2)*rng.uniform(.3, 1), v+F-.25, -.12, rng.choice(((206, 210, 200), (170, 188, 168), (214, 206, 188))))
        w.quad(a+.3, b-.3, v+F-.25, v+F, -.14, SAGE_D)
        for e, g in (a, a+.3), (b-.3, b):
            w.bar(e, g, v, v+F, -.2, .26 if i % 2 == (e == a) else 0., PINKISH)
        if rng.random() < .22:
            cooler(w, (a+b)/2, v+.25)


def shaft_green(w, u0, u1, v, F, k, c):
    """Ribbed green stair tower with pairs of square holes."""
    L = u1-u0
    w.quad(u0, u1, v, v+F, 0, SAGE)
    for u in np.arange(u0+.2, u1-.1, .4):
        w.bar(u-.06, u+.06, v, v+F, 0, .07, shade(SAGE, 1.05), ends=False)
    if L > 3:
        for e in (-.7, .7):
            u = (u0+u1)/2+e
            w.bar(u-.5, u+.5, v+1.1, v+2.1, .07, .16, SAGE_D)
            w.quad(u-.36, u+.36, v+1.24, v+1.96, .17, (40, 50, 48), mat=2, light=w.m.pane())


def petal(m, x, z, yaw, y, r, rng, green):
    """Balcony on a corner: five sides, parapet of green plates, glazed in by some owners."""
    P = [(x+r*math.cos(yaw+a), z+r*math.sin(yaw+a)) for a in np.linspace(-1.9, 1.9, 6)]
    lid(m, sh.Polygon(P), y, shade(PINKISH, .9), 1)
    lid(m, sh.Polygon(P), y-.16, shade(PINKISH, .7), -1)
    shut = rng.random() < .25
    for a, b in zip(P, P[1:]):
        w = Wall(m, a, b, out=(x+9*r*math.cos(yaw), z+9*r*math.sin(yaw)))
        w.bar(0, w.L, y-.16, y+.95, -.08, 0, green)
        w.quad(0, w.L, y, y+.95, -.08, shade(green, .8))
        w.quad(.06, w.L-.06, y+.1, y+.8, .012, shade(green, 1.07))
        w.bar(-.02, w.L+.02, y+.95, y+1.02, -.11, .04, (222, 222, 214))
        if shut:
            w.window((w.L/2, y+1.02, w.L-.06, 1.6, False), .05, cols=2, rows=(), frame=(234, 234, 230))


def stepped():
    way = 197388436
    q, rng = ring(way), random.Random(17)
    m = Building(q)
    f = Frame(q[3], q[4])
    if f.back(q[9])[1] < 0:
        f.n = -f.n
    R, site = f.box, sh.Polygon(q)
    tall, mid, right, low = R(-3, 6.3, 13, 33), R(13, 2, 18.5, 32.8), R(18.4, .3, 32, 22), R(18.4, 9.4, 42.2, 37.2)
    vols = [(tall, 1, 18, green_ribs, GRAVEL), (mid, 1, 20, shaft_green, GRAVEL), (right, 1, 15, green_ribs, GRAVEL), (low, 1, 12, green_ribs, GRAVEL),
            (R(0, .2, 13.1, 6.4), 1, 8, green_ribs, GRAVEL), (site.buffer(-.6, join_style="mitre"), 0, 1, lobby(SAGE_D, shade(PINKISH, .85)), GRAVEL)]
    lv = stack(m, vols, rng, [4.]+[2.85]*19)
    for p, a, b, *_ in vols[:5]:
        rest = sh.union_all([v[0] for v in vols if v[2] > b or v[2] == b and v[0] is not p] or [sh.Polygon()])
        for g in sh.get_parts(p.difference(rest.buffer(.01))):
            if g.area > 3:
                parapet(m, g, lv[b], .9, PINKISH)
                plant(m, g, lv[b], rng, 5, SAGE_D)
        for A, B, o in edges(p):                             # ribs end above the roof like teeth
            w = Wall(m, A, B, out=o)
            n = max(1, round(w.L/2.3))
            for i in range(n+1) if p is not mid else ():
                u = min(max(w.L*i/n, .2), w.L-.2)
                if not rest.buffer(.1).contains(sh.Point(w.at(u, 0)[::2])):
                    w.bar(u-.2, u+.2, lv[b]-.1, lv[b]+1.5, -.3, .26, PINKISH)
    for u, v, yaw, n in (-3, 6.3, -2.36, 18), (-3, 33, 2.36, 18), (32, .3, -.79, 15), (42.2, 37.2, .79, 12), (42.2, 9.4, -.79, 12), (18.4, 37.2, 2.36, 12):
        x, z = f(u, v)
        for k in range(1, n):
            petal(m, x, z, f.yaw+yaw, lv[k]+.1, 1.75, rng, SAGE)
    for u, v, su, sv in (4, 2.5, 3, 1), (36, 23, 1, 4):      # street canopy
        pass
    plate(m, site.buffer(1.3, join_style="mitre").difference(site.buffer(-.5)), lv[1]-.5, lv[1]-.2, SAGE_D)
    for p in site.buffer(.9, join_style="mitre").exterior.coords[:-1]:
        m.block(p[0], -1.2, p[1], .5, lv[1]+.7, .5, PINKISH, yaw=f.yaw)
    x, z = f(15.7, 17)
    mast(m, x, lv[20], z, 7)
    m.write("osm_197388436_Hospital_Tower", "Кула кај болницата")


def long_slab():
    """Block 14: shops and a mezzanine, blank fins, stacks of bay windows in white frames between brick-clad bays, two
    storeys of terraces on beams that reach out over the front."""
    way = 38081362
    q, rng = ring(way), random.Random(14)
    m = Building(q)
    f = Frame(q[1], q[2])
    if f.back(q[3])[1] < 0:
        f.n = -f.n
    R, A, B = f.box, 112.9, 21.6
    TAN = (184, 134, 96)
    wall = CONC
    lk, warm = look(wall, parapet=shade(wall, 1.04)), look(TAN, frame=(232, 230, 222), parapet=shade(wall, 1.04))
    F, G = 2.9, 4.2
    unit, N = 9.4, 12
    s = A/N
    def front(w, u0, u1, v, F_, k, c):
        L = u1-u0
        if L < 30:
            return program("nsn" if c["side"] % 2 else "n", lk)(w, u0, u1, v, F_, k, c)
        sub = lambda a, b: Shift(w, a, b-a)
        for i in range(N):
            a = u0+s*i
            x = sub(a, a+s)
            x.wall(v, v+F_, [], wall, 0, 1.7)
            form(x, 0, 1.7, v, v+F_, 0, .72)
            town.bay(m, x, "w", 1.7, 3.9, v, F_, warm, c["rng"], 4., True)
            town.bay(m, x, "e", 3.9, 7.2, v, F_, {**lk, "trim": (236, 234, 228), "wall": (222, 218, 208) if (k+i) % 3 else TAN}, c["rng"], 4., True)
            town.bay(m, x, "w", 7.2, s, v, F_, warm, c["rng"], 4., True)
    def street(w, u0, u1, v, F_, k, c):
        L = u1-u0
        sub = Shift(w, u0, L)
        town.shops(m, sub, v+F_, v, lk, c["rng"], CONC_D)
    def mezz(w, u0, u1, v, F_, k, c):
        w.quad(u0, u1, v, v+.5, 0, CONC_D)
        panes(w, u0, u1, v+.5, v+F_-.35, -.15, 1.5, (76, 78, 80), open_=c["rng"])
        w.quad(u0, u1, v+F_-.35, v+F_, 0, CONC_D)
    def terrace(w, u0, u1, v, F_, k, c):
        if u1-u0 < 30:
            return concrete(w, u0, u1, v, F_, k, c)
        program("fWf", warm if k % 2 else lk, .2)(w, u0, u1, v, F_, k, c)
    vols = [(R(0, 1.6, A, B-1.6), 0, 1, street, None), (R(0, 1.6, A, B-1.6), 1, 2, mezz, None), (R(0, 0, A, B), 2, 6, front, GRAVEL),
            (R(0, 1.9, A, B-1.9), 6, 7, terrace, GRAVEL), (R(0, 3.6, A, B-3.6), 7, 8, terrace, GRAVEL)]
    for i in range(4):
        a = s*(1.5+3*i)
        vols.append((R(a, 7.5, a+4, 14), 8, 9, concrete, GRAVEL))
    lv = stack(m, vols, rng, [G, 3.]+[F]*6+[2.6])
    for side, v0, out in (Wall(m, f(0, 0), f(A, 0), out=f(50, -50)), 0, 1), (Wall(m, f(0, B), f(A, B), out=f(50, 90)), 0, 1):
        for i in range(N+1):
            u = min(max(s*i, .25), A-.25)
            side.bar(u-.25, u+.25, -1.2, lv[2], -1.6, 0, CONC)   # piers of the arcade
            for k, d in (6, 1.1), (7, .2):                   # beams and terrace walls
                side.bar(u-.18, u+.18, lv[k]-.55, lv[k]+1.1, -1.9-1.7*(k-6), d, CONC)
        for k, d in (6, .9), (7, -.9):
            for i in range(N):
                a, b = s*i+.2, s*(i+1)-.2
                side.bar(a, b, lv[k]-.25, lv[k]-.02, d-1.6, d, CONC_D)
                side.bar(a, b, lv[k], lv[k]+.95, d-.12, d, (200, 192, 176) if (i+k) % 4 else TAN)
                side.quad(a, b, lv[k], lv[k]+.95, d-.12, CONC_D)
                if rng.random() < .3:
                    town.awning(side, a+.6, b-.6, lv[k]+2.4, rng.choice(((196, 48, 40), (206, 150, 60), (60, 104, 150))), 1.2, base=-1.9-1.7*(k-6))
        side.bar(0, A, lv[8]-.02, lv[8]+.35, -3.9, -2.4, (92, 90, 90))
    for i in range(4):
        x, z = f(s*(1.5+3*i)+2, 10.7)
        m.block(x, lv[9], z, 1.2, 1.1, 1.2, CONC_D)
        dish(m, x+1.5, lv[9], z, 1.9, .9, .6)
    plant(m, R(2, 5, A-2, B-5), lv[8], rng, 26, CONC_D)
    m.write("osm_38081362_Gradski_Zid_Slab", "Градски ѕид")


def slab_end():
    """The corner house that closes the long slab: bare stair shaft with louvres on top, loggias round it."""
    way = 197388433
    q, rng = ring(way), random.Random(33)
    m = Building(q)
    site = sh.simplify(sh.Polygon(q), .3)
    f = Frame(q[3], q[4])
    if f.back(q[10])[1] < 0:
        f.n = -f.n
    lk = look(CONC, parapet=shade(CONC, 1.05))
    def skin(w, u0, u1, v, F, k, c):
        L = u1-u0
        return concrete(w, u0, u1, v, F, k, c) if L < 5 else program("wbw" if L < 13 else "wbwbw", lk, .5, CONC_D)(w, u0, u1, v, F, k, c)
    shaft_ = f.box(7, 1, 12.5, 7.5)
    vols = [(site, 1, 9, skin, GRAVEL), (site.buffer(-.8, join_style="mitre"), 0, 1, lobby(), None), (shaft_, 9, 11, concrete, GRAVEL)]
    lv = stack(m, vols, rng, [3.9]+[2.9]*8+[2.9, 2.9])
    parapet(m, site, lv[9], 1., CONC)
    parapet(m, shaft_, lv[11], .4, CONC)
    for a, b, o in edges(shaft_):
        w = Wall(m, a, b, out=o)
        for u in np.linspace(1.1, w.L-1.1, 3):
            w.prism([(u+.55*math.cos(t), lv[11]-1.3+.55*math.sin(t)) for t in np.linspace(0, math.tau, 14, endpoint=False)], 0, .1, CONC_D)
            w.prism([(u+.38*math.cos(t), lv[11]-1.3+.38*math.sin(t)) for t in np.linspace(0, math.tau, 14, endpoint=False)], .1, .11, (48, 46, 44))
    plant(m, site, lv[9], rng, 9, CONC_D)
    m.write("osm_197388433_Gradski_Zid_Corner", "Градски ѕид")


def brown_house():
    """Flats by the mall: brown glass parapets and white slab edges that run round the whole house, set-back top."""
    way = 1316799647
    q, rng = ring(way), random.Random(47)
    m = Building(q)
    site, BROWN, EDGE = sh.Polygon(q), (98, 72, 54), (232, 230, 224)
    inner, top = site.buffer(-1.7, join_style="mitre"), site.buffer(-4.2, join_style="mitre")
    def skin(w, u0, u1, v, F, k, c):
        L = u1-u0
        n = max(1, round(L/3.4))
        for i in range(n):
            a, b = u0+L*i/n, u0+L*(i+1)/n
            if (i*5+c["side"]) % 4 == 0:
                w.quad(a, b, v, v+F, 0, (134, 104, 80))
                for y in np.arange(v+.3, v+F, .3):
                    w.quad(a, b, y, y+.03, .006, (104, 80, 62))
            else:
                w.quad(a, b, v, v+.14, 0, (70, 66, 62))
                panes(w, a, b, v+.14, v+F-.3, -.04, (b-a)/2, (66, 62, 58), glass=(58, 66, 70), open_=c["rng"])
                w.quad(a, b, v+F-.3, v+F, 0, EDGE)
    def street(w, u0, u1, v, F, k, c):
        town.shops(m, Shift(w, u0, u1-u0), v+F, v, look((96, 88, 82), shop=6.5), c["rng"], (96, 88, 82))
    vols = [(inner, 1, 10, skin, GRAVEL), (top, 10, 11, skin, GRAVEL), (site.buffer(-1., join_style="mitre"), 0, 1, street, None)]
    lv = stack(m, vols, rng, [4.6]+[3.05]*10)
    for k in range(1, 11):
        p = (site if k < 10 else inner.buffer(.5)).difference(inner.buffer(-.1) if k < 10 else top)
        plate(m, p, lv[k]-.24, lv[k]+.08, EDGE)
        if k == 10:
            continue
        for s, (a, b, o) in enumerate(edges(site)):
            w = Wall(m, a, b, out=o)
            n = max(1, round(w.L/1.45))
            for i in range(n):
                u0, u1 = w.L*i/n, w.L*(i+1)/n
                if (i//4+k+s) % 5 == 0:
                    w.bar(u0, u1, lv[k]+.08, lv[k]+1.1, -.16, -.04, EDGE)
                else:
                    w.bar(u0+.03, u1-.03, lv[k]+.1, lv[k]+1.05, -.1, -.07, BROWN, mat=2)
            w.bar(0, w.L, lv[k]+1.05, lv[k]+1.11, -.13, -.03, STEEL, mat=1)
            for u in np.arange(w.L/4, w.L-1, max(6., w.L/5)):    # walls between two balconies, plants on them
                w.bar(u-.09, u+.09, lv[k]+.08, lv[k+1]-.24, -1.7, -.15, EDGE)
                if rng.random() < .5:
                    w.bar(u+.5, u+1.5, lv[k]+.08, lv[k]+.45, -.6, -.25, (120, 84, 60))
                    for e in (.65, .95, 1.3):
                        m.ball(w.at(u+e, lv[k]+.75, -.42), (0, 1, 0), .38, .25, .25, (72, 104, 52), st=4, sl=7)
    parapet(m, top, lv[11], .5, EDGE)
    rails(m, list(inner.buffer(.3).simplify(.4).exterior.coords), lv[10]+.08)
    plant(m, top, lv[11], rng, 9, EDGE)
    m.write("osm_1316799647_Kocho_Racin_Flats", "Кочо Рацин")


def grand():
    """Office block beside the hospital: glass fronts in a stone frame, fins on the long sides, a round-cornered roof storey."""
    way = 1559393329
    q, rng = ring(way), random.Random(39)
    m = Building(q)
    site, STONE, DARK, BLUE = sh.Polygon(q), (208, 204, 196), (58, 62, 68), (62, 92, 112)
    f = Frame(q[3], q[0])
    if f.back(q[1])[1] < 0:
        f.n = -f.n
    A, B, R = 86.2, 30.2, f.box
    def skin(w, u0, u1, v, F, k, c):
        L = u1-u0
        n = max(1, round(L/4.3))
        for i in range(n):
            a, b = u0+L*i/n, u0+L*(i+1)/n
            panes(w, a+.3, b-.3, v+.35, v+F-.2, -.3, (b-a-.6)/3, DARK, glass=BLUE, rows=(.78,), open_=c["rng"])
            w.quad(a+.3, b-.3, v, v+.35, -.28, DARK)
            w.quad(a+.3, b-.3, v+F-.2, v+F, -.28, DARK)
            for e in (.25, .5, .75):
                u = a+(b-a)*e
                w.bar(u-.03, u+.03, v, v+F, -.28, .16, (150, 154, 158), mat=1)
        for i in range(n+1):
            u = min(max(u0+L*i/n, u0+.3), u1-.3)
            w.bar(u-.3, u+.3, v, v+F, -.3, .2, STONE)
        w.bar(u0, u1, v-.15, v+.2, -.3, .26, STONE)
    def street(w, u0, u1, v, F, k, c):
        w.quad(u0, u1, v-1.2, v+.15, 0, DARK)
        panes(w, u0, u1, v+.15, v+F-.6, -.05, 2.1, DARK, glass=(50, 66, 78), rows=(.7,))
        w.quad(u0, u1, v+F-.6, v+F, 0, STONE)
    def roof(w, u0, u1, v, F, k, c):
        panes(w, u0, u1, v+.1, v+F-.3, 0, 1.6, (150, 154, 158), glass=BLUE, open_=c["rng"])
        w.bar(u0-.9, u1+.9, v+F-.3, v+F, -.5, .9, STONE, ends=True)
    glass = R(33, -.45, 53, B+.45)
    def hall(w, u0, u1, v, F, k, c):
        if u1-u0 < 3:
            return w.quad(u0, u1, v, v+F, 0, DARK)
        panes(w, u0, u1, v, v+F, 0, 1.45, (150, 154, 158), glass=(74, 112, 134), rows=(.5,), group=1)
    vols = [(site, 1, 6, skin, GRAVEL), (site.buffer(-2.2, join_style="mitre"), 0, 1, street, None), (glass, 1, 6, hall, GRAVEL), (R(3, 4, A-3, B-4), 6, 7, roof, GRAVEL)]
    lv = stack(m, vols, rng, [4.9]+[3.7]*5+[3.6])
    parapet(m, site, lv[6], 1., STONE)
    for a, b, o in edges(site):
        w = Wall(m, a, b, out=o)
        n = round(w.L/8.6)
        for i in range(n+1):
            u = min(max(w.L*i/n, .45), w.L-.45)
            w.bar(u-.45, u+.45, -1.2, lv[1], -.95, -.05, STONE)
    for v0, out in (0, -1), (B, 1):
        w = Wall(m, f(0, v0), f(A, v0), out=f(40, v0+50*out))
        w.bar(36, 50, 3.5, 3.85, -1, 3., DARK)
        for u in (36.4, 49.6):
            w.bar(u-.15, u+.15, -1.2, 3.5, 2.5, 2.8, (150, 154, 158))
    plant(m, R(5, 6, A-5, B-6), lv[7], rng, 26, STONE)
    m.write("osm_1559393329_Offices_Mirche_Acev", "Мирче Ацев")


BUILD = {**{t.lower(): (lambda w=w: point(w)) for w, (t, _) in TOWERS.items()}, "stepped": stepped, "long_slab": long_slab, "slab_end": slab_end,
         "brown_house": brown_house, "grand": grand}

if __name__ == "__main__":
    river.BUILD = BUILD
    river.main()
