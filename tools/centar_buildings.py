"""Landmark buildings of Centar, modelled one by one from photographs on their OpenStreetMap outline.

    python tools/centar_buildings.py [name ...]
"""
import json
import math
from pathlib import Path
import random
import sys

import numpy as np
import shapely as sh

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "src"))
import geo  # noqa: E402
from centar_facade import GLASS, Building, Wall  # noqa: E402

LIME, LIME_D, BRICK, SLATE = (222, 210, 186), (200, 187, 162), (176, 112, 84), (96, 104, 104)
PLASTER, TRIM, TRIM_D = (232, 222, 194), (240, 236, 224), (222, 214, 196)


def ring(way):
    for e in json.loads((ROOT / "data/osm/buildings.json").read_text(encoding="utf-8"))["elements"]:
        if e["id"] == way:
            q = [geo.project(p["lat"], p["lon"]) for p in e["geometry"]]
            return q[:-1] if q[0] == q[-1] else q


def officers_hall():
    """Oficerski Dom as it was rebuilt, cream plaster with white trim: a drum with a belvedere and a watchtower towards the
    square, a loggia of five arches towards the river, an attic floor set back behind the balustrade."""
    q = ring(411092499)
    m = Building(q)
    mid = np.mean(q, 0)
    G, F, C = 8.2, 9.9, 22.2                                 # top of the ground floor, first floor, main cornice
    top = C+1.65

    def crown(w, **kw):
        w.cornice(C, [(.45, .14), (.3, .32), (.55, .8), (.35, 1.)], TRIM, **kw)
        for k in range(int(w.L/.62)):
            u = (k+.5)*w.L/int(w.L/.62)
            w.bar(u-.14, u+.14, C+.75, C+1.05, .3, .62, TRIM_D)
        w.balustrade(top, 1.2, TRIM, d=.25)

    def belt(w):
        w.cornice(G, [(.3, .2), (.35, .42)], TRIM)

    # ---- the drum: open arches below, giant order with pedimented windows and twin lights above
    c, r = (305.487, 49.6), 12.3
    a0, a1 = math.atan2(41.61-c[1], 317.49-c[0]), math.atan2(60.4-c[1], 296.1-c[0])
    d = Wall(m, a0, a1, centre=c, r=r)
    n = 7
    bays = [(k+.5)*d.L/n for k in range(n)]
    doors = [(u, 0., 3.1, 6.9, True) for u in bays]
    d.wall(0, G, doors, TRIM, depth=1.3)
    d.bar(0, d.L, -2.8, .12, -.2, .14, TRIM_D)                # plinth down to the slope
    d.rustic(.7, G-.1, doors, TRIM, dark=TRIM_D)
    for h in doors:
        d.window(h, depth=1.3, cols=4, rows=(.55,))
        d.archivolt(h, TRIM, .42, .16)
    belt(d)
    d.balustrade(G+.65, 1.05, TRIM, d=.22)
    low, high = [(u, F, 2.3, 3.1, False) for u in bays], [(u, 16.9, 2.9, 4.1, True) for u in bays]
    small = [(u, 14.7, 1.5, 1.35, False) for u in bays]
    d.wall(G+.65, C, low+small+high, PLASTER, depth=.45)
    for h in small:
        d.window(h, .45, rows=())
        d.surround(h, TRIM, .16, .07, sill=False)
    for h, k in zip(low, high):
        d.window(h, .45)
        d.surround(h, TRIM, .26, .1, hood="pediment")
        d.window(k, .45, rows=())
        d.archivolt(k, TRIM, .45, .2)
        d.bar(h[0]-.09, h[0]+.09, 16.9, 19.5, -.4, -.2, TRIM_D)
    for k in range(n+1):
        u = min(max(k*d.L/n, .5), d.L-.5)
        d.bar(u-.62, u+.62, G+.65, F+.35, 0, .85, TRIM)
        d.column(u, F+.35, 8.9, .42, TRIM, d=.45)
        d.bar(u-.5, u+.5, F+9.25, C, 0, .3, TRIM)
    crown(d)

    # ---- the belvedere and the tower on the drum
    x, z = c
    m.turned(x, z, [(7.2, top), (7.2, top+.4)], TRIM, n=48, cap_bot=False)
    core = Wall(m, 0, math.tau, centre=c, r=4.7)
    lights = [((k+.5)*core.L/8, top+.6, 1.5, 4.6, True) for k in range(8)]
    core.wall(top+.4, top+7, lights, PLASTER)
    for h in lights:
        core.window(h)
    colonnade = Wall(m, 0, math.tau, centre=c, r=6.3)
    for k in range(16):
        colonnade.column((k+.5)*colonnade.L/16, top+.4, 6.1, .3, TRIM, n=12)
    m.turned(x, z, [(4.7, top+6.5), (6.75, top+6.5), (6.75, top+7.1), (7., top+7.2), (7.3, top+7.6), (7.3, top+7.8), (0., top+7.8)], TRIM, n=48, smooth=False, cap_bot=False, cap_top=False)
    b1 = top+7.8
    Wall(m, 0, math.tau, centre=c, r=6.7).balustrade(b1, 1.05, TRIM, pitch=5.)
    t = np.subtract(q[3], q[2])
    t = t/np.hypot(*t)
    s, k = np.array([-t[1], t[0]]), 3.7
    corner = [np.array(c)+t*k*i+s*k*j for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    b2 = b1+10.6
    for i in range(4):
        w = Wall(m, corner[i], corner[(i+1) % 4], np.array(c)+(corner[i]+corner[(i+1) % 4]-2*np.array(c))*4)
        twin = [(w.L/2-.72, b1+2.4, 1.15, 3.1, True), (w.L/2+.72, b1+2.4, 1.15, 3.1, True)]
        w.wall(b1, b2, twin, PLASTER)
        for h in twin:
            w.window(h, cols=2, rows=(.5,))
            w.archivolt(h, TRIM, .16, .1, key=False)
        big = (w.L/2, b1+2.4, 3.1, 4.3, True)
        w.archivolt(big, TRIM, .28, .16)
        w.bar(w.L/2-1.75, w.L/2+1.75, b1+2.05, b1+2.35, 0, .35, TRIM)
        for u0, u1 in (0, .55), (w.L-.55, w.L):
            w.bar(u0, u1, b1, b2, -.02, .1, TRIM)
        w.bar(0, w.L, b1, b1+1.1, 0, .12, TRIM)
        w.prism([(w.L/2-.7, b2-2.5), (w.L/2, b2-3.1), (w.L/2+.7, b2-2.5), (w.L/2+.7, b2-1.2), (w.L/2-.7, b2-1.2)], .0, .16, TRIM)
        w.bar(-.1, w.L+.1, b2-.9, b2-.6, 0, .16, TRIM)
        for j in range(9):
            u = (j+.5)*w.L/9
            w.bar(u-.17, u+.17, b2-.6, b2+.2, 0, .75, TRIM_D)
        for h0, h1, e in (.2, .55, 1.), (.55, .85, 1.25):
            w.bar(-e, w.L+e, b2+h0, b2+h1, -.4, e, TRIM)
        w.balustrade(b2+.85, 1., TRIM, d=.75, u0=-.75, u1=w.L+.75, pitch=3.2)
    m.prism([(p-np.array([m.cx, m.cz])+(p-np.array(c))*.3) for p in corner], b2+.7, b2+.86, SLATE)
    m.pipe((x, b2+.8, z), (x, b2+9, z), .09, .05, TRIM, n=8)
    m.flag(x, b2+8.9, z, 1.75)

    # ---- the wings
    def side(a, b):
        w = Wall(m, a, b, np.add(a, b)-mid)
        n = max(1, round(w.L/3.45))
        us = [(k+.5)*w.L/n for k in range(n)]
        cell = [(u, .55, 1.0, .9, False) for u in us]
        ground = [(u, 2.5, 1.75, 4.1, True) for u in us]
        w.wall(0, G, cell+ground, TRIM_D, depth=.4)
        w.bar(0, w.L, -2.8, .1, -.2, .12, TRIM_D)
        w.rustic(1.7, G-.1, ground, TRIM, dark=TRIM_D)
        w.bar(0, w.L, 1.5, 1.72, 0, .2, TRIM)
        for h in cell:
            w.window(h, .4, cols=3, rows=())
        for h in ground:
            w.window(h, .4)
            w.archivolt(h, TRIM, .3, .13)
        belt(w)
        first, second = [], []
        for u in us:
            first += [(u-.6, F+.3, .95, 3.9, True), (u+.6, F+.3, .95, 3.9, True)]
            second += [(u-.6, 17.2, .95, 2.7, True), (u+.6, 17.2, .95, 2.7, True)]
        w.wall(G+.65, C, first+second, PLASTER)
        for h in first+second:
            w.window(h, .35, rows=(.55,))
            w.archivolt(h, TRIM, .17, .09, key=False)
        for hs, lo in (first, F+.3), (second, 17.2):
            for u in us:
                w.bar(u-1.35, u+1.35, lo-.28, lo, 0, .28, TRIM)
                w.bar(u-.11, u+.11, lo, lo+(3.4 if lo < 15 else 2.2), -.05, .12, TRIM)
        w.bar(0, w.L, 15.9, 16.3, 0, .16, TRIM)
        for u in [0, *((us[i]+us[i+1])/2 for i in range(3, n-1, 4)), w.L]:
            u = min(max(u, .5), w.L-.5)
            w.bar(u-.5, u+.5, G+.65, C, 0, .24, TRIM)
            w.bar(u-.62, u+.62, C-.7, C, .0, .36, TRIM)
        crown(w)

    side(q[0], q[22])
    side(q[0], q[1])
    side(q[1], q[2])
    side(q[21], q[22])
    side(q[3], q[4])
    river(m, side, q[2], q[3])

    # ---- roofs
    m.prism([(a-m.cx, b-m.cz) for a, b in q], top-.12, top, SLATE, bottom=False)
    o, u = np.array(q[0]), np.subtract(q[22], q[0])
    u = u/np.hypot(*u)
    v = np.array([u[1], -u[0]])
    v = v if v @ (np.array(q[2])-o) > 0 else -v

    def at(a, b, y):
        p = o+u*a+v*b
        return p[0], y, p[1]
    a0, a1, b0, b1, E = 3, 45, 3, 21, top+3.5                # the attic floor: a row of windows under a low dark roof
    P = [(a0, b0), (a1, b0), (a1, b1), (a0, b1)]
    half = (b1-b0)/2
    R = [(a0+half, b0+half), (a1-half, b0+half)]
    middle = np.array(at((a0+a1)/2, (b0+b1)/2, 0))[[0, 2]]
    for (p, s), (e, f) in zip(P, P[1:]+P[:1]):
        A, B = np.array(at(p, s, 0))[[0, 2]], np.array(at(e, f, 0))[[0, 2]]
        w = Wall(m, A, B, A+B-middle)
        n = round(w.L/3.)
        holes = [((k+.5)*w.L/n, top+1., 1.3, 1.7, False) for k in range(n)]
        w.wall(top, E, holes, PLASTER, depth=.25)
        for h in holes:
            w.window(h, .25, rows=())
            w.surround(h, TRIM, .16, .07)
        w.bar(-.6, w.L+.6, E-.1, E+.2, -.3, .6, (74, 72, 74))
    for pts in ([P[0], P[1], R[1], R[0]], [P[1], P[2], R[1]], [P[2], P[3], R[0], R[1]], [P[3], P[0], R[0]]):
        m.face([at(*p, E+.2+(1.8 if p in R else 0)) for p in pts], (74, 72, 74), (0, 1, 0))
    m.write("osm_411092499_Officers_Hall", "Офицерски дом")


def river(m, side, a, b):
    """The river front: brick bays at both ends and between them the loggia, five arches on giant columns."""
    L = math.dist(a, b)
    u0, u1 = 13.8, 41.4
    p, q = [np.add(a, np.subtract(b, a)*u/L) for u in (u0, u1)]
    side(a, p)
    side(q, b)
    mid = np.array([m.cx, m.cz])
    w = Wall(m, p, q, np.add(p, q)-mid)
    G, F, C, n = 8.2, 9.9, 22.2, 5
    s = w.L/n
    us = [(k+.5)*s for k in range(n)]
    ground = [(u, 2.3, 2.5, 4.9, True) for u in us]
    cell = [(u, .5, 1.6, .9, False) for u in us]
    w.wall(0, G, cell+ground, TRIM_D, depth=.4)
    w.bar(0, w.L, -2.8, .1, -.2, .12, TRIM_D)
    w.rustic(1.7, G-.1, ground, TRIM, dark=TRIM_D)
    w.bar(0, w.L, 1.5, 1.72, 0, .2, TRIM)
    for h in cell+ground:
        w.window(h, .4, cols=3)
    for h in ground:
        w.archivolt(h, TRIM, .38, .14)
    w.cornice(G, [(.3, .2), (.35, .42)], TRIM)
    w.balustrade(G+.65, 1.05, TRIM, d=.2, pitch=s)
    arch = [(u, G+.65, s-1.1, 12., True) for u in us]
    w.wall(G+.65, C, arch, TRIM, depth=3.2)
    back = [(u, F-.6, 2.1, 5.2, False) for u in us]
    up = [(u, 17., 2.4, 3., True) for u in us]
    w.wall(G+.65, C, back+up, PLASTER, d=-3.2)
    for h in back:
        w.window(h, d=-3.2)
        w.surround(h, TRIM, .25, .1, sill=False, hood="pediment", base=-3.2)
    for h in up:
        w.window(h, d=-3.2, rows=())
        w.archivolt(h, TRIM, .25, .1, base=-3.2)
    for h in arch:
        w.archivolt(h, TRIM, .45, .16)
    for k in range(n+1):
        u = min(max(k*s, .6), w.L-.6)
        w.bar(u-.62, u+.62, G+.65, F+.2, 0, .8, TRIM)
        w.column(u, F+.2, 9.4, .4, TRIM, d=.42)
        w.prism([(u+.42*math.cos(i*math.tau/16), 20.9+.42*math.sin(i*math.tau/16)) for i in range(16)], 0, .16, TRIM)
    top = w.cornice(C, [(.45, .14), (.3, .32), (.55, .8), (.35, 1.)], TRIM)
    for k in range(44):
        u = (k+.5)*w.L/44
        w.bar(u-.14, u+.14, C+.75, C+1.05, .3, .62, TRIM_D)
    w.balustrade(top, 1.2, TRIM, d=.25)


def classic(way, name, address, floors, wall, trim=LIME, bay=3.3, ground=5., storey=3.7, loggia=False):
    """A 2014 block in classical dress: arched shop fronts, giant pilasters, pedimented windows, cornice and balustrade."""
    q = ring(way)
    m = Building(q)
    area = sum(a[0]*b[1]-b[0]*a[1] for a, b in zip(q, q[1:]+q[:1]))
    top = ground+floors*storey
    LOFT = 3.6                                               # height of the open top floor
    for a, b in zip(q, q[1:]+q[:1]):
        e = np.subtract(b, a)
        out = np.add(a, b)/2+np.array([e[1], -e[0]])*(1 if area > 0 else -1)
        w = Wall(m, a, b, out)
        n = max(1, round(w.L/bay))
        us = [(k+.5)*w.L/n for k in range(n)]
        s = w.L/n
        shops = [(u, .5, min(2.3, s-.8), ground-1.3, True) for u in us] if s > 2 else []
        w.wall(0, ground, shops, trim, depth=.45)
        w.bar(0, w.L, -2.8, .1, -.2, .1, tuple(int(c*.92) for c in trim))
        w.rustic(.45, ground-.15, shops, trim, course=.58)
        for h in shops:
            w.window(h, .45, cols=3, rows=(.75,))
            w.archivolt(h, trim, .28, .13)
        w.cornice(ground, [(.2, .16), (.25, .34)], trim)
        holes = [(u, ground+k*storey+1.0, 1.35, 2.1, False) for u in us for k in range(floors)] if s > 2 else []
        w.wall(ground+.45, top, holes, wall)
        for h in holes:
            k = round((h[1]-ground-1)/storey)
            w.window(h, rows=(.68,))
            w.surround(h, trim, .2, .08, hood=("pediment", "flat", None)[min(k, 2)] if k < floors-1 else None)
            if k == 1:                                       # little balconies of the second floor
                w.bar(h[0]-1.05, h[0]+1.05, h[1]-.75, h[1]-.55, 0, .7, trim)
                w.balustrade(h[1]-.55, .85, trim, d=.58, u0=h[0]-1.05, u1=h[0]+1.05, pitch=2.1)
        for k in range(0, n+1, 2):
            u = min(max(k*s, .36), w.L-.36)
            w.bar(u-.33, u+.33, ground+.45, top-.55, 0, .2, trim)
            w.bar(u-.46, u+.46, top-.55, top, 0, .3, trim)
            w.bar(u-.46, u+.46, ground+.45, ground+1.1, 0, .3, trim)
        crown = w.cornice(top, [(.4, .12), (.25, .3), (.4, .65), (.25, .8)], trim)
        for k in range(max(1, int(w.L/.7))):
            u = (k+.5)*w.L/max(1, int(w.L/.7))
            w.bar(u-.15, u+.15, top+.45, top+.65, .1, .5, trim)
        w.balustrade(crown, 1.05, trim, d=.15)
        if loggia and s > 2:                                 # a gallery between short columns under a dark eave
            back = [(u, crown+.3, 1.3, 2.3, False) for u in us]
            w.wall(crown, crown+LOFT, back, wall, d=-1.4)
            for h in back:
                w.window(h, d=-1.4, rows=())
            for k in range(n+1):
                u = min(max(k*s, .4), w.L-.4)
                w.column(u, crown+1., LOFT-1., .16, trim, d=-.1, n=10)
            for u0, u1 in (0, min(4.2, w.L*.3)), (w.L-min(4.2, w.L*.3), w.L):    # corner blocks stand forward with stone courses
                for k in range(int((top-ground-.6)/.62)):
                    for u in (u0+.35, u1-.35):
                        w.bar(u-.45, u+.45, ground+.5+k*.62, ground+.5+k*.62+.5, 0, .26, trim)
    if loggia:
        slab = sh.Polygon(q).buffer(.75, join_style="mitre")
        e = [(a-m.cx, b-m.cz) for a, b in list(slab.exterior.coords)[:-1]]
        m.prism(e, crown+LOFT, crown+LOFT+.3, (74, 72, 74))
        for k in range(3):
            e = [(a-m.cx, b-m.cz) for a, b in list(slab.buffer(-1.2*(k+1), join_style="mitre").exterior.coords)[:-1]]
            m.prism(e, crown+LOFT+.3+.45*k, crown+LOFT+.75+.45*k, (84, 82, 84), bottom=False)
    m.prism([(a-m.cx, b-m.cz) for a, b in q], crown-.1, crown, SLATE, bottom=False)
    m.write(name, address)


def square_west():
    classic(411092501, "osm_411092501_Officers_Hall", "Деловен објект, Плоштад Македонија", 5, PLASTER, trim=TRIM, storey=3.45, loggia=True)


def square_west_back():
    classic(411092504, "osm_411092504_Square_West", "Деловен објект, Орце Николов", 5, PLASTER, trim=TRIM)


def rubble(w, v0, v1, holes=(), size=.62, seed=1, u0=0., u1=None):
    """Field stones of many sizes and tints set in the wall, left out where they would cover a hole."""
    rng = random.Random(seed)
    u1 = w.L if u1 is None else u1
    v, row = v0+size/2, 0
    while v < v1-size*.3:
        u = u0+size*(.3+.5*(row % 2))
        while u < u1-size*.3:
            a, b = u+rng.uniform(-.12, .12)*size, v+rng.uniform(-.1, .1)*size
            r = size*rng.uniform(.42, .56)
            if not any(abs(a-c) < hw/2+r*.8 and lo-r*.8 < b < lo+hh+r*.8 for c, lo, hw, hh, _ in holes):
                n, t = rng.randint(5, 7), rng.random()
                pts = [(a+r*rng.uniform(.82, 1.05)*math.cos(math.tau*(k+t)/n), b+r*.86*rng.uniform(.82, 1.05)*math.sin(math.tau*(k+t)/n)) for k in range(n)]
                pts = [(min(max(x, u0), u1), min(max(y, v0), v1)) for x, y in pts]
                g = rng.uniform(.78, 1.12)
                col = rng.choice(((158, 148, 132), (138, 132, 124), (170, 152, 126), (122, 112, 102), (150, 128, 104)))
                w.prism(pts, 0, rng.uniform(.05, .12), tuple(min(255, int(c*g)) for c in col))
            u += size
        v += size*.86
        row += 1


def mother_teresa():
    """Memorial House of Mother Teresa: rubble base with arches, a pleated teal glass chapel with a cross and a globe, and
    the white box covered with doves that stands on pillars at the north-east corner."""
    q = ring(176051871)
    m = Building(q)
    o, e1 = np.array(q[0]), np.subtract(q[-1], q[0])
    e1 = e1/np.hypot(*e1)
    e2 = np.array([-e1[1], e1[0]])
    TEAL, TEAL_D, WHITE, ZINC, BRONZE = (66, 128, 120), (44, 92, 90), (226, 226, 222), (176, 182, 188), (150, 104, 62)

    def at(s, t):
        return o+e1*s+e2*t

    def walls(s0, s1, t0, t1):
        """North, east, south and west wall of a box, each seen from outside with u to the right."""
        P = [at(s1, t0), at(s0, t0), at(s1, t1), at(s1, t0), at(s0, t1), at(s1, t1), at(s0, t0), at(s0, t1)]
        c = at((s0+s1)/2, (t0+t1)/2)
        return [Wall(m, P[i], P[i+1], P[i]+P[i+1]-c) for i in range(0, 8, 2)]

    def slab(s0, s1, t0, t1, y0, y1, col, **kw):
        for w in walls(s0, s1, t0, t1):
            w.quad(0, w.L, y0, y1, 0, col, **kw)
        P = [at(*p) for p in ((s0, t0), (s1, t0), (s1, t1), (s0, t1))]
        for y, up in (y0, -1), (y1, 1):
            m.face([(p[0], y, p[1]) for p in P], col, (0, up, 0), **kw)

    # ---- rubble base: the south and west fronts with their arches
    H = 7.2
    south, west = Wall(m, q[1], q[2], at(5, 30)), Wall(m, q[0], q[1], at(-9, 5))
    L = south.L
    arches = [(L-1.3-1.75*k, 0., 1.3, 2.7, True) for k in range(3)]+[(4.6, 0., 1.2, 2.8, True)]
    upper = [(L-1.6-1.15*k, 4.6, .75, 1.9, False) for k in range(3)]+[(4.2+1.1*k, 4.6, .8, 2., False) for k in range(3)]
    south.wall(0, H, arches+upper, (134, 126, 114), depth=.6)
    rubble(south, 0, H, arches+upper, seed=3)
    gate = [(2.6, 0., 2.4, 3.6, True), (west.L-5., 0., 1.2, 2.6, True)]
    west.wall(0, H, gate, (134, 126, 114), depth=.6)
    rubble(west, 0, H, gate, seed=4)
    for w, hs in (south, arches+upper), (west, gate):
        for h in hs:
            w.window(h, .6, cols=2 if h[2] > 1 else 1, rows=(.75,), frame=(120, 78, 44))
            if h[4]:
                w.archivolt(h, (168, 156, 136), .2, .1, key=False)

    # ---- the pleated glass chapel
    s0, s1, t0, t1, y1 = .7, 11.2, 5.4, 15.5, 17.
    for i, w in enumerate(walls(s0, s1, t0, t1)):
        n = round(w.L/.62)
        for k in range(n):                                   # shallow pleats, deeper at the corners
            a, b = k*w.L/n, (k+1)*w.L/n
            deep = .34 if a < 2.4 or b > w.L-2.4 else .12
            for u0, d0, u1, d1 in (a, 0, (a+b)/2, deep), ((a+b)/2, deep, b, 0):
                g = np.array(w.at((u0+u1)/2, 0, 0))
                nn = w.n+w.t*(-1 if d1 > d0 else 1)*deep*2
                m.face([w.at(u0, H-.4, d0), w.at(u1, H-.4, d1), w.at(u1, y1, d1), w.at(u0, y1, d0)], TEAL if k % 2 else (74, 138, 128), (nn[0], 0, nn[1]), mat=1, light=m.pane() if k % 3 == 0 else 0)
        for v in np.arange(H+1.6, y1, 1.9):
            w.bar(0, w.L, v-.03, v+.03, 0, .16, TEAL_D, mat=1)
            for k in range(0, n, 2):                         # steel studs of the panes
                w.bar((k+.5)*w.L/n-.05, (k+.5)*w.L/n+.05, v+.3, v+.4, .1, .4 if k < 4 or k > n-5 else .2, ZINC, mat=1)
        w.cornice(y1, [(.25, .35), (.3, .7), (.55, .55), (.2, .85)], BRONZE if i in (0, 1) else (96, 92, 84), u0=-.5, u1=w.L+.5)
    slab(s0, s1, t0, t1, y1+.9, y1+1.05, (112, 116, 112))
    north, _, sw, _ = walls(s0, s1, t0, t1)
    for w, u in (north, 5.2), (sw, 2.6):
        for col, g, d in ((72, 52, 36), .16, .5), ((206, 190, 150), 0., .58):
            w.bar(u-.3-g, u+.3+g, 9.2-g, 15.2+g, .1, d, col)
            w.bar(u-1.45-g, u+1.45+g, 12.6-g, 13.2+g, .1, d, col)
    # wedge of the same glass that runs down to the pavement at the south-west corner
    tip = at(s0+1.6, t1+.12)
    A, B, C = at(s0-.3, t1-2.4), at(s0-.2, t1+.35), at(s0+4.4, t1+.35)
    for a, b in (A, B), (B, C):
        for k in range(5):
            p, r = a+(b-a)*k/5, a+(b-a)*(k+1)/5
            out = (a+b)/2-at(5, 10)
            m.face([(p[0], H-.3, p[1]), (r[0], H-.3, r[1]), (tip[0], .1, tip[1])], TEAL if k % 2 else TEAL_D, (out[0], 0, out[1]), mat=1)
    # the wire globe on the south front
    gx, gz = at(s1-1.7, t1+.1)
    m.ball((gx, 13.2, gz), (0, 1, 0), 1.35, 1.35, 1.35, (104, 146, 146), mat=1, light=m.pane())
    for k in range(9):
        a = -1+.25*k
        r = 1.95*math.cos(a)
        ps = [(gx+r*math.cos(j*math.tau/18), 13.2+1.95*math.sin(a), gz+r*math.sin(j*math.tau/18)) for j in range(19)]
        for p, r_ in zip(ps, ps[1:]):
            m.pipe(p, r_, .035, .035, ZINC, n=4, mat=1)
    for k in range(6):
        a = k*math.pi/6
        ps = [(gx+1.95*math.sin(t)*math.cos(a), 13.2+1.95*math.cos(t), gz+1.95*math.sin(t)*math.sin(a)) for t in np.linspace(0, math.tau, 19)]
        for p, r_ in zip(ps, ps[1:]):
            m.pipe(p, r_, .035, .035, ZINC, n=4, mat=1)
    cx, cz = at((s0+s1)/2, (t0+t1)/2)
    for k in range(5):                                       # ring dome of steel hoops on the roof
        r = 2.6*math.cos(k*.3)
        ps = [(cx+r*math.cos(j*math.tau/24), y1+1.3+2.*math.sin(k*.3), cz+r*math.sin(j*math.tau/24)) for j in range(25)]
        for p, r_ in zip(ps, ps[1:]):
            m.pipe(p, r_, .06, .06, ZINC, n=5, mat=1)

    # ---- the white balcony and the tiled oriel of the west front
    for w in walls(-.9, 1., .4, 5.2):
        w.quad(0, w.L, 4.2, 8.3, 0, WHITE)
        w.bar(0, w.L, 8.3, 8.6, -.1, .2, WHITE)
        for k in range(max(1, int(w.L/1.1))):
            h = ((k+.5)*w.L/max(1, int(w.L/1.1)), 5.5, .7, 1.7, True)
            w.bar(h[0]-.45, h[0]+.45, 5.3, 7.4, 0, .05, (150, 104, 62))
            w.bar(h[0]-.35, h[0]+.35, 5.4, 7.2, .05, .08, GLASS, mat=2, light=m.pane())
    P = [at(*p) for p in ((-.9, .4), (1, .4), (1, 5.2), (-.9, 5.2))]
    m.face([(p[0], 4.2, p[1]) for p in P], WHITE, (0, -1, 0))
    m.face([(p[0], 8.55, p[1]) for p in P], ZINC, (0, 1, 0))
    ox, oz = at(0., 7.6)
    m.turned(ox, oz, [(.2, 3.), (1.35, 4.6), (1.35, 5.6)], WHITE, n=24, cap_bot=False)
    m.turned(ox, oz, [(1.2, 5.6), (1.2, 7.2)], GLASS, n=16, mat=2, light=m.pane(), cap_bot=False)
    m.turned(ox, oz, [(1.75, 7.2), (.05, 8.9)], (176, 88, 56), n=20, cap_bot=False)

    # ---- the lower north wing with its terrace, windows and flags
    wing = walls(1.2, 12., .1, 5.4)
    slits = [(wing[0].L-2.+-1.15*k, .9, .7, 3.4, False) for k in range(3)]+[(wing[0].L-6.6-.9*k, 3.9, .55, .7, False) for k in range(2)]
    wing[0].wall(0, 6.9, slits, WHITE, depth=.3)
    for h in slits:
        wing[0].window(h, .3, cols=1, rows=(.7,), frame=(170, 108, 50))
    for w in wing[1:]:
        w.quad(0, w.L, 0, 6.9, 0, WHITE)
    wing[0].bar(0, wing[0].L, 5., 5.25, 0, .3, ZINC)
    wing[0].bar(0, wing[0].L, 6.9, 7.05, -.3, .15, ZINC)
    slab(1.2, 12., .1, 5.4, 6.2, 6.3, (150, 146, 138))
    for k in range(2):
        u = wing[0].L-4.8-1.1*k
        a, b = wing[0].at(u, 5.4, .1), wing[0].at(u, 9., 2.)
        m.pipe(a, b, .04, .03, (110, 74, 44), n=6)
        m.flag(*b, 1.)

    # ---- the dove box on its pillars
    s0, s1, t0, t1, y0, y1 = 11.6, 20.2, .2, 8.4, 4.3, 10.4
    rng = random.Random(9)
    box = walls(s0, s1, t0, t1)
    for i, w in enumerate(box):
        w.quad(0, w.L, y0, y1, 0, WHITE if i < 2 else ZINC)
        eyes = {0: [w.L/2], 1: [w.L*.18, w.L*.5, w.L*.82], 2: [w.L*.5], 3: []}[i]
        for a in range(int(w.L/.62)):                        # doves cut from sheet metal
            for b in range(9):
                u, v = (a+.5+.5*(b % 2))*w.L/int(w.L/.62), y0+.45+b*.62
                if i == 3 or u > w.L-.35 or any(math.hypot(u-e, v-7.6) < 1.2 for e in eyes) or rng.random() < .12:
                    continue
                c, k = rng.choice(((206, 210, 214), (188, 194, 200), (236, 236, 234))), rng.choice((-1, 1))
                w.prism([(u-.3*k, v+.02), (u-.05*k, v-.12), (u+.24*k, v-.05), (u+.3*k, v+.06), (u+.05*k, v+.1)][::k], .02, .07, c)
                w.prism([(u-.12*k, v+.02), (u+.12*k, v+.02), (u-.02*k, v+.3)][::k], .03, .08, c)
        for e in eyes:
            x, y, z = w.at(e, 7.6, 0)
            n = np.array([w.n[0], 0, w.n[1]])
            m.pipe(np.array((x, y, z))-n*.05, np.array((x, y, z))+n*.24, .78, .78, BRONZE, n=24, mat=1)
            m.pipe(np.array((x, y, z))+n*.2, np.array((x, y, z))+n*.27, .62, .62, GLASS, n=24, mat=2, light=m.pane())
        w.cornice(y1, [(.2, .25), (.2, .55), (.2, .85), (.18, 1.1)], (206, 208, 208), u0=-1., u1=w.L+1.)
    P = [at(*p) for p in ((s0, t0), (s1, t0), (s1, t1), (s0, t1))]
    m.face([(p[0], y0, p[1]) for p in P], ZINC, (0, -1, 0))
    E = [at(*p) for p in ((s0-1.1, t0-1.1), (s1+1.1, t0-1.1), (s1+1.1, t1+1.1), (s0-1.1, t1+1.1))]
    c = at((s0+s1)/2, (t0+t1)/2)
    for a, b in zip(E, E[1:]+E[:1]):
        out = (a+b)/2-c
        m.face([(a[0], y1+.78, a[1]), (b[0], y1+.78, b[1]), (c[0], y1+1.9, c[1])], (112, 84, 66), (out[0], 30, out[1]))
    for s, t in (19.3, 1.1),:                                # white spindle with a bronze ball
        x, z = at(s, t)
        m.turned(x, z, [(.3, 0), (.42, 1.2), (.4, 2.4), (.24, 3.5), (.3, 3.6)], WHITE, n=20)
        m.ball((x, 3.95, z), (0, 1, 0), .42, .42, .42, BRONZE, mat=1)
    back = walls(12., 18.6, 3.4, 11.)
    for w in back[:2]:
        doors = [(w.L/2, 0., 1.6, 2.9, False), (w.L/2-2.4, .6, 1.2, 2.2, False), (w.L/2+2.4, .6, 1.2, 2.2, False)]
        w.wall(0, y0, doors, (196, 200, 202), depth=.2)
        for h in doors:
            w.window(h, .2, frame=(150, 92, 44))
    for k in range(9):                                       # stairs under the box with a yellow rail
        a, b = at(13.2+.42*k, 1.3), at(13.2+.42*k, 2.7)
        w = np.add(a, b)/2
        m.block(w[0], .28*k, w[1], .44, .12, 1.5, (150, 150, 148), yaw=math.atan2(e1[1], e1[0]))
    for t in (.55, 2.05):
        for h in (.5, .95):
            a, b = at(13.2, t), at(13.2+.42*8, t)
            m.pipe((a[0], h, a[1]), (b[0], 2.24+h, b[1]), .035, .035, (214, 186, 60), n=6, mat=1)

    # ---- the lantern: dove panels, a gilded band and a glass pyramid
    s, t = 12.6, 4.2
    for w in walls(s-1.5, s+1.5, t-1.5, t+1.5):
        w.quad(0, w.L, y1+.6, 13.6, 0, WHITE)
        w.bar(0, w.L, 11.6, 12., 0, .1, (212, 172, 70), mat=1)
        w.bar(0, w.L, 13.6, 13.75, -.1, .15, ZINC)
        for k in range(12):
            u, v = .35+(k % 4)*.75, 12.3+(k//4)*.42
            w.prism([(u-.28, v+.02), (u-.05, v-.12), (u+.28, v), (u+.02, v+.2)], .02, .06, (196, 202, 208))
        a, b, z = w.at(0, 13.75), w.at(w.L, 13.75), at(s, t)
        m.face([a, b, (z[0], 17., z[1])], (150, 176, 190), (w.n[0], .5, w.n[1]), mat=2, light=m.pane())
        m.pipe(a, (z[0], 17., z[1]), .05, .04, ZINC, n=5, mat=1)
    x, z = at(s, t)
    m.turned(x, z, [(.16, 16.5), (.03, 17.9)], ZINC, n=8, mat=1)

    # ---- the round stair turret with its pebbled rings
    c = at(17.2, 11.4)
    r = 4.4
    drum = Wall(m, 0, math.tau, centre=c, r=r)
    ports = [(k*drum.L/9+.9, 0., 1.3, 2.7, True) for k in range(9)]
    drum.wall(0, 7.4, ports, (134, 126, 114), depth=.5)
    rubble(drum, 0, 7.4, ports, seed=5)
    for h in ports:
        drum.window(h, .5, rows=(.7,), frame=(120, 78, 44))
    m.turned(*c, [(r, 7.4), (r+.25, 7.5), (r+.25, 7.8), (0, 7.9)], ZINC, n=40, smooth=False, cap_bot=False, cap_top=False)
    y, r = 7.8, 2.7
    m.turned(*c, [(r, y), (r, 12.4)], WHITE, n=32, cap_bot=False)
    for k in range(4):
        m.turned(*c, [(r-.55*k, 12.4+.62*k), (r+.45-.55*k, 12.6+.62*k), (r+.45-.55*k, 12.8+.62*k), (r-.55-.55*k, 13.02+.62*k)], (150, 128, 108) if k % 2 == 0 else WHITE, n=32, cap_bot=False, cap_top=False)
        for j in range(20-3*k):
            a = j*math.tau/(20-3*k)
            m.ball((c[0]+(r-.02-.55*k)*math.cos(a), 12.1+.62*k, c[1]+(r-.02-.55*k)*math.sin(a)), (0, 1, 0), .11, .11, .11, (96, 88, 80), st=4, sl=6)
    slab(10.8, 17., 8., 15., 7., 7.2, ZINC)
    m.write("osm_176051871_Mother_Teresa", "Спомен куќа на Мајка Тереза")


def rotunda():
    """The small open pavilion between the two: a ring of columns under a dome of pale stone."""
    q = ring(411092502)
    m = Building(q)
    x, z = c = (300.2, 72.7)
    r = min(math.dist(c, p) for p in q)-.1
    m.turned(x, z, [(r+.05, -.4), (r+.05, .18), (r-.3, .18), (r-.3, .35), (0., .35)], TRIM_D, n=40, smooth=False, cap_bot=False, cap_top=False)
    w = Wall(m, 0, math.tau, centre=c, r=r-.85)
    for k in range(10):
        w.column((k+.5)*w.L/10, .35, 4.35, .26, PLASTER, n=14)
        a = (k+.5)*math.tau/10
        m.solid(x+(r-.85)*math.cos(a), z+(r-.85)*math.sin(a), .35, -.4, 4.7)
    m.turned(x, z, [(r-1.25, 4.7), (r-.45, 4.7), (r-.45, 5.15), (r-.15, 5.3), (r-.15, 5.5), (r-.7, 5.6)], PLASTER, n=40, smooth=False, cap_bot=False, cap_top=False)
    m.turned(x, z, [(r-1.25, 5.6), (r-1.25, 4.7)], PLASTER, n=40, smooth=False, cap_bot=False, cap_top=False)
    dome = [((r-.7)*math.cos(t*math.pi/20), 5.6+2.3*math.sin(t*math.pi/20)) for t in range(10)]+[(0., 7.9)]
    m.turned(x, z, dome, (226, 212, 184), n=36, cap_bot=False, cap_top=False)
    m.turned(x, z, [(0., 7.6), *[(a*.93, b-.2) for a, b in dome[-2::-1]]], (206, 192, 166), n=36, cap_bot=False, cap_top=False)     # seen from below
    m.turned(x, z, [(.5, 7.8), (.5, 8.), (.2, 8.1), (.06, 8.4)], TRIM, n=12)
    m.write("osm_411092502_Rotunda", "Павилјон, Плоштад Македонија", walls=[[round(x+.05*math.cos(a), 2), round(z+.05*math.sin(a), 2)] for a in (0, 2.1, 4.2)])


BUILD = {"teresa": mother_teresa, "rotunda": rotunda, "officers": officers_hall, "west": square_west, "west_back": square_west_back}

if __name__ == "__main__":
    for name in sys.argv[1:] or BUILD:
        BUILD[name]()
