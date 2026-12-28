"""Bit Pazar: rows of green steel stalls under shared roofs of corrugated sheet, with vegetables, clothes, brushes and tin goods
on the counters, lanes to walk between them, and the concrete gate on the boulevard.

    python tools/centar_bitpazar.py [--world data/cache/world]
"""
import math
import random

import numpy as np
import shapely as sh

import centar_bazaar as bazaar
import centar_river as river
from centar_bazaar import shade
from centar_buildings import ring
from centar_facade import Building, Wall
from market_sites import FOOTPRINT

GREEN, SHEET, CONCRETE = (34, 112, 72), ((206, 214, 206), (180, 206, 188), (196, 196, 190), (172, 164, 150)), (214, 210, 200)
FRUIT = ((198, 44, 34), (226, 134, 36), (238, 206, 70), (86, 142, 58), (122, 48, 92), (232, 224, 200), (176, 98, 44), (60, 104, 44))
CLOTH = ((178, 40, 52), (40, 62, 122), (236, 232, 222), (52, 52, 56), (216, 150, 60), (92, 128, 92), (196, 120, 150), (110, 84, 62))

TAKEN = sh.union_all([sh.Polygon(FOOTPRINT[k]).buffer(1.) for k in ("bit", "street_bit")])     # the stalls the world itself builds, with their sellers


class Row:
    """One line of stalls: s runs along it, d across it."""

    def __init__(self, m, o, t, n):
        self.m, self.o, self.t, self.n, self.yaw = m, o, t, n, math.atan2(t[1], t[0])

    def at(self, s, y, d):
        p = self.o+self.t*s+self.n*d
        return float(p[0]), y, float(p[1])

    def box(self, s, y, d, w, h, k, col, **kw):
        x, _, z = self.at(s, 0, d)
        self.m.block(x, y, z, w, h, k, col, yaw=self.yaw, **kw)


def goods(r, s, y, w, kind, rng, side):
    """The counter of one stall, 0.85 m high, its front at d = side*1.9."""
    f = side
    if kind == "shut":
        r.box(s, y, f*1.15, w-.08, 2.2, .06, GREEN)
        for k in range(8):
            r.box(s, y+.25*k+.12, f*1.19, w-.12, .03, .03, shade(GREEN, .75))
        return
    r.box(s, y, f*1.35, w-.12, .82, .9, shade(GREEN, .9) if rng.random() < .7 else (128, 96, 66))
    if kind == "veg":                                        # crates tilted to the lane, heaped
        n = 4
        for k in range(n):
            for j in range(2):
                u, d, h = s+(k-1.5)*(w-.2)/n, f*(1.12+.44*j), y+.98-.12*j
                r.box(u, h-.14, d, (w-.3)/n, .16, .42, (176, 138, 92))
                col = rng.choice(FRUIT)
                for i in range(3):
                    x, _, z = r.at(u+(i-1)*.13+rng.uniform(-.04, .04), 0, d+rng.uniform(-.1, .1))
                    r.m.turned(x, z, [(.12, h), (.09, h+.1), (.01, h+.14)], shade(col, rng.uniform(.85, 1.12)), n=5, smooth=False, cap_bot=False, cap_top=False)
    elif kind == "cloth":
        for k in range(6):
            c = rng.choice(CLOTH)
            r.box(s+(k-2.5)*(w-.3)/6, y+.82, f*(1.2+.3*(k % 2)), .34, rng.uniform(.08, .22), .3, c)
        for k in range(5):                                   # hung from the edge of the roof
            c, L = rng.choice(CLOTH), rng.uniform(.6, .95)
            r.box(s+(k-2)*(w-.3)/5, y+2.35-L, f*1.72, .36, L, .05, c)
    else:                                                    # household things: baskets, brushes, pans
        for k in range(9):
            c = rng.choice(((206, 168, 108), (176, 132, 78), (196, 198, 200), (60, 110, 160), (186, 52, 46)))
            x, _, z = r.at(s+rng.uniform(-.45, .45)*w*.9, 0, f*rng.uniform(1.05, 1.6))
            q = rng.uniform(.08, .16)
            r.m.turned(x, z, [(q*.7, y+.82), (q, y+.82+q*1.4), (q*.85, y+.82+q*1.4), (.01, y+.84)], c, n=8, smooth=False, cap_bot=False)
        for k in range(4):
            x, _, z = r.at(s+(k-1.5)*w/5, 0, f*1.72)
            r.m.pipe((x, y+1.6, z), (x, y+2.4, z), .015, .015, (170, 130, 80), n=4)
            r.box(s+(k-1.5)*w/5, y+1.5, f*1.72, .2, .16, .06, (206, 180, 120))


def market(way, name, lane=2.7, kinds=("veg", "cloth", "house")):
    """Fill one hall of the map with double rows of stalls."""
    q = ring(way)
    m = Building(q)
    m.base = float(np.mean(bazaar.terrain(q)))
    P, rng = sh.Polygon(q), random.Random(way)
    e = np.array(P.minimum_rotated_rectangle.exterior.coords)
    a, b, c = (e[0], e[1], e[2]) if math.dist(e[0], e[1]) >= math.dist(e[1], e[2]) else (e[1], e[2], e[3])
    t, n = (b-a)/math.dist(a, b), (c-b)/math.dist(b, c)
    L, W, w = math.dist(a, b), math.dist(b, c), 2.5
    rows = max(1, round(W/(3.8+lane)))
    pitch = W/rows
    ground = lambda s, d: float(bazaar.terrain([a+t*s+n*d])[0])-m.base
    for k in range(rows):
        d0 = (k+.5)*pitch
        r = Row(m, a+n*d0, t, n)
        s, run = 1.2, []
        while s < L-1.2:                                     # every 12 stalls a way across
            i = int((s-1.2)/w)
            spot = sh.box(-w/2, -1.9, w/2, 1.9)
            here = sh.Polygon([r.at(s+x, 0, z)[::2] for x, z in spot.exterior.coords[:-1]])
            fits = P.buffer(.4).contains(here) and not here.intersects(TAKEN)
            if fits and i % 12 != 11:
                run.append(s)
            elif run:
                build_run(m, r, run, w, kinds, rng, lambda s: ground(s, d0))
                run = []
            s += w
        if run:
            build_run(m, r, run, w, kinds, rng, lambda s: ground(s, d0))
    floor(m, P)
    out = P.buffer(1.2, join_style="mitre").simplify(.2)
    m.write(name, "Бит Пазар", noSkirt=True, porch=[[round(x, 2), round(z, 2)] for x, z in out.exterior.coords[:-1]])
    return m


def floor(m, P):
    """Worn concrete under the stalls, laid on the ground."""
    x0, z0, x1, z1 = P.bounds
    for x in np.arange(x0, x1, 3.):
        for z in np.arange(z0, z1, 3.):
            for g in sh.get_parts(P.intersection(sh.box(x, z, x+3, z+3))):
                if g.geom_type == "Polygon" and g.area > .01:
                    for c in sh.constrained_delaunay_triangles(g).geoms:
                        p = list(c.exterior.coords[:3])
                        m.face([(a, float(h)-m.base+.05, b) for (a, b), h in zip(p, bazaar.terrain(p))], (150, 146, 138), (0, 1, 0))


def build_run(m, r, run, w, kinds, rng, ground):
    kind = rng.choice(kinds)
    for part in [run[i:i+6] for i in range(0, len(run), 6)]:
        y = max(ground(s) for s in part)
        lo = min(ground(s) for s in part)-.3
        s0, s1, sheet = part[0]-w/2, part[-1]+w/2, rng.choice(SHEET)
        if y-lo > .35:
            r.box((s0+s1)/2, lo, 0, s1-s0, y-lo, 3.6, (150, 146, 138))
        for f in (-1, 1):
            for s in part:
                g = rng.random()
                goods(r, s, y, w, "shut" if g < .16 else kind if g < .75 else rng.choice(kinds), rng, f)
            r.box((s0+s1)/2, y+2.35, f*1.8, s1-s0, .07, .07, GREEN)
            for s in np.arange(s0, s1+.1, w):                # posts
                s = min(max(s, s0+.05), s1-.05)
                r.box(s, y-.3, f*.9, .07, 2.75, .07, GREEN)
            A, B, C, D = r.at(s0-.15, y+2.42, f*2.05), r.at(s1+.15, y+2.42, f*2.05), r.at(s1+.15, y+3.05, 0), r.at(s0-.15, y+3.05, 0)
            o = r.n*f
            m.face([A, B, C, D], sheet, (o[0], 3, o[1]))
            m.face([(p[0], p[1]-.03, p[2]) for p in (A, B, C, D)], shade(sheet, .7), (-o[0], -3, -o[1]))
            for s in np.arange(s0-.05, s1+.15, .42):         # ribs of the sheet
                a, b = r.at(s, y+2.44, f*2.06), r.at(s, y+3.07, 0)
                m.pipe(a, b, .025, .025, shade(sheet, .9), n=3, cap0=False, cap1=False)
        r.box((s0+s1)/2, y, 0, s1-s0, 2.45, .07, shade(GREEN, .8))      # partition between the two sides
        for s in part[1::2]:
            r.box(s-w/2, y, 0, .06, 2.4, 1.7, shade(GREEN, .85))


def gate():
    """The concrete portal of the green market on the boulevard with a row of small shops behind it."""
    q = ring(175917717)
    m = Building(q)
    m.base = float(np.mean(bazaar.terrain(q)))
    rng = random.Random(1)
    P = sh.Polygon(q)
    e = np.array(P.minimum_rotated_rectangle.exterior.coords)
    a, b, c = (e[0], e[1], e[2]) if math.dist(e[0], e[1]) >= math.dist(e[1], e[2]) else (e[1], e[2], e[3])
    t, n, L, W = (b-a)/math.dist(a, b), (c-b)/math.dist(b, c), math.dist(a, b), math.dist(b, c)
    if b[0] < a[0]:                                          # the boulevard is in the east
        a, t = b, -t
    r = Row(m, a+n*W/2, t, n)
    ground = lambda s: float(bazaar.terrain([r.at(s, 0, 0)[::2]])[0])-m.base
    s, w, run = 1.6, 2.5, []
    while s < L-13:
        here = sh.Polygon([r.at(s+x, 0, z)[::2] for x, z in ((-1.2, -1.9), (1.2, -1.9), (1.2, 1.9), (-1.2, 1.9))])
        if P.buffer(1.5).contains(here) and not here.intersects(TAKEN):
            run.append(s)
        s += w
    for part in [run[i:i+6] for i in range(0, len(run), 6)]:
        build_run(m, r, part, w, ("veg", "veg", "house"), rng, ground)
    y = min(ground(L-k) for k in (2, 6, 10))
    top = y+6.
    for d in (-4.6, 4.6):                                    # portal: two ribbed piers, a lintel with the name of the market
        r.box(L-3., y-.4, d, 3.2, top-y-1.2, .9, CONCRETE)
        for k in range(8):
            r.box(L-4.4+k*.4, y, d, .14, top-y-1.7, 1.06, shade(CONCRETE, .88))
    r.box(L-3., top-1.7, 0, 3.6, 1.9, 10.2, CONCRETE)
    r.box(L-3., top+.2, 0, 3.8, .14, 10.5, shade(CONCRETE, .7))
    x = np.array(r.at(L-1.15, 0, 0)[::2])
    f = Wall(m, x-n*5, x+n*5, x+t)
    f.text("БИТ ПАЗАР", 5., top-1.15, .85, .02, .07, (44, 132, 74))
    m.write("osm_175917717_Bit_Pazar_Gate", "Бит Пазар", noSkirt=True, porch=[[round(x, 2), round(z, 2)] for x, z in P.buffer(3, join_style="mitre").simplify(.2).exterior.coords[:-1]])


def halls():
    market(474871428, "osm_474871428_Bit_Pazar", kinds=("house", "cloth"))
    market(474871448, "osm_474871448_Bit_Pazar", kinds=("cloth", "cloth", "house"))
    market(1559869024, "osm_1559869024_Bit_Pazar", kinds=("house", "veg", "cloth"))
    market(474871440, "osm_474871440_Bit_Pazar", kinds=("house",))
    market(175917711, "osm_175917711_Bit_Pazar", lane=2.4, kinds=("veg", "veg", "house"))
    market(474872967, "osm_474872967_Bit_Pazar", kinds=("veg", "cloth"))


if __name__ == "__main__":
    river.BUILD = {"halls": halls, "gate": gate}
    river.main()
