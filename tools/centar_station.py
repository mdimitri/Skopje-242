"""The railway and bus station from photographs: barrel vaults side by side over the platforms on the viaduct, blue steel arches inside,
the outer vault closed as a tube of white and rusty metal with oval louvres; concrete deck on thick columns, glazed hall with shops and
the bus bays underneath.  Tracks and heights are those of the game's railway, so its trains run through.

    python tools/centar_station.py [name ...] [--world data/cache/world]
"""
import math
import os
import pickle
import random
import sys

import numpy as np
import shapely as sh

import centar_river as river
from centar_buildings import ring
from centar_facade import Building, Wall
from centar_gtc import Signs, plate
from centar_stack import STEEL, Frame, cooler, edges, lid, panes, rails

CONC, CONC_D, CONC_L = (158, 154, 146), (128, 124, 116), (176, 172, 164)
BLUE, BLUE_D, SHEET, SHEET_D, LIGHT = (34, 84, 148), (24, 62, 112), (112, 112, 110), (88, 88, 88), (188, 196, 200)
WHITE, RUST, LOUVRE, REDP = (204, 200, 190), (132, 96, 74), (104, 78, 58), (186, 34, 38)
TILE, TILE_D, TILE_G = (150, 96, 82), (128, 80, 70), (150, 148, 142)
END, BACK = -7., 66.                                       # the vaults run past both outlines
BAYS = [(13, 24), (24, 41.5), (41.5, 61.6), (61.6, 80.2), (80.2, 92.5)]


def ground(x, z):
    return float(river.W.th_v(np.array([x]), np.array([z]))[0])


class Hall:
    """Plan and heights shared by both buildings."""

    def __init__(self):
        q = ring(144759771)
        self.f = f = Frame(q[0], q[1])
        world = sys.argv[sys.argv.index("--world")+1] if "--world" in sys.argv else "data/cache/world"
        with open(os.path.join(world, "props.pkl"), "rb") as h:
            lines = pickle.load(h)["track"]["lines"]
        self.tracks = []
        for L in lines:
            P = sorted((*f.back(p[:2]), float(p[2])) for p in L if abs(f.back(p[:2])[0]-30) < 120)
            if len(P) > 6 and P[0][0] < -20 and P[-1][0] > 80 and 0 < P[len(P)//2][1] < 100:
                self.tracks.append(np.array(P))
        self.rail = float(np.mean([np.interp(30, t[:, 0], t[:, 2]) for t in self.tracks]))

    def track(self, u):
        return sorted(float(np.interp(u, t[:, 0], t[:, 1])) for t in self.tracks)

    def strips(self, u0, u1, half):
        """Outline of every track between u0 and u1."""
        out = []
        for t in self.tracks:
            us = np.linspace(u0, u1, 8)
            vs = np.interp(us, t[:, 0], t[:, 1])
            out.append(sh.Polygon([self.f(u, v-half) for u, v in zip(us, vs)]+[self.f(u, v+half) for u, v in zip(us[::-1], vs[::-1])]))
        return sh.union_all(out)


def deck(m, h, base, u0, u1, rng):
    """Concrete slab of the upper level with the platforms on it, open where the game's own track decks run."""
    f, rail = h.f, h.rail-base
    slab = f.box(u0, -1, u1, 92.5)
    gaps = h.strips(u0-5, u1+5, 3.02)
    top, low = rail-.36, rail-1.9
    for g in sh.get_parts(slab.difference(gaps)):
        if g.area > 2:
            plate(m, g, low, top, CONC, edge=CONC_D)
    near = h.strips(u0-5, u1+5, 1.75)
    P = rail+.45
    for g in sh.get_parts(slab.difference(near).difference(f.box(u0-9, 90.3, u1+9, 99))):
        x = [f.back(c)[1] for c in g.exterior.coords]
        if g.buffer(-1.5).area < 5:
            continue
        plate(m, g, top, P, TILE, edge=CONC_L)
        v0, v1 = min(x), max(x)
        for a, b, o in edges(g):                            # white line and ribbed strip along the edge of the platform
            w = Wall(m, a, b, out=o)
            if w.L > 15 and abs(float(w.t @ f.t)) > .9:
                for d0, d1, col in (-.32, 0, CONC_L), (-.52, -.4, (226, 222, 210)), (-1.15, -.75, (196, 168, 60)):
                    m.face([w.at(0, P+.012, d0), w.at(w.L, P+.012, d0), w.at(w.L, P+.012, d1), w.at(0, P+.012, d1)], col, (0, 1, 0))
        for u in np.arange(u0+1.2, u1, 1.2):                # paving pattern of small red and grey tiles
            c = np.interp(u, [u0, u1], [0, 1])
            line = sh.LineString([f(u, v0-1), f(u, v1+1)]).intersection(g.buffer(-1.25))
            for s in sh.get_parts(line):
                if s.length > .5:
                    a, b = [np.array(p) for p in s.coords]
                    k = .05 if round(c*40) % 3 else .3
                    t = np.array(f.t)*k
                    m.face([(a[0]-t[0], P+.01, a[1]-t[1]), (b[0]-t[0], P+.01, b[1]-t[1]), (b[0]+t[0], P+.01, b[1]+t[1]), (a[0]+t[0], P+.01, a[1]+t[1])], TILE_D if k < .1 else TILE_G, (0, 1, 0))
    return P, low


def arch(v0, v1, y, rise, n=14):
    c, a = (v0+v1)/2, (v1-v0)/2
    return [(c-a*math.cos(t), y+rise*math.sin(t)) for t in np.linspace(0, math.pi, n+1)]


def vault(m, f, v0, v1, y, rise, u0, u1, ends):
    """Ribbed sheet on blue arches, a light strip in the crown and lattice purlins."""
    at = lambda u, v, h: (*f(u, v)[:1], h, f(u, v)[1])
    S = arch(v0, v1, y, rise)
    c = (v0+v1)/2
    for i, ((va, ya), (vb, yb)) in enumerate(zip(S, S[1:])):
        mv, my = (va+vb)/2-c, ((ya+yb)/2-y)*1.3
        out = (f.n[0]*mv, my+.01, f.n[1]*mv)
        light = i in (5, 8)
        m.face([at(u0, va, ya+.14), at(u1, va, ya+.14), at(u1, vb, yb+.14), at(u0, vb, yb+.14)], LIGHT if light else SHEET, out, mat=2 if light else 1)
        m.face([at(u0, va, ya), at(u1, va, ya), at(u1, vb, yb), at(u0, vb, yb)], LIGHT if light else (74, 84, 96), tuple(-x for x in out), mat=2 if light else 0)
        for u in np.arange(u0+.6, u1, 1.2):                 # standing seams
            k = .05
            m.face([at(u-k, va, ya+.2), at(u+k, va, ya+.2), at(u+k, vb, yb+.2), at(u-k, vb, yb+.2)], SHEET_D, out, mat=1)
        for u in ends:                                      # fascia
            s = 1 if u == max(ends) and len(ends) > 1 or u > 30 else -1
            m.face([at(u, va, ya-.45), at(u, va, ya+.2), at(u, vb, yb+.2), at(u, vb, yb-.45)], BLUE, (f.t[0]*s, 0, f.t[1]*s), mat=1)
    I = arch(v0+.25, v1-.25, y-.1, rise-.75)
    for u in np.arange(math.ceil(u0/4.5)*4.5, u1, 4.5):     # arches: two chords with lacing
        O = [(v, h-.05) for v, h in S]
        for (a, b), (d, e) in zip(zip(O, O[1:]), zip(I, I[1:])):
            for s in -1, 1:
                n = (f.t[0]*s, 0, f.t[1]*s)
                k = .09*s
                m.face([at(u+k, a[0], a[1]), at(u+k, b[0], b[1]), at(u+k, b[0]*.9+e[0]*.1, b[1]*.7+e[1]*.3), at(u+k, a[0]*.9+d[0]*.1, a[1]*.7+d[1]*.3)], BLUE, n)
                m.face([at(u+k, d[0], d[1]), at(u+k, e[0], e[1]), at(u+k, e[0], e[1]+.16), at(u+k, d[0], d[1]+.16)], BLUE, n)
            m.face([at(u-.09, *d), at(u+.09, *d), at(u+.09, *e), at(u-.09, *e)], BLUE_D, (0, -1, 0))
            m.pipe(at(u, *a), at(u, *e), .045, .045, BLUE_D, n=4, cap0=False, cap1=False)
            m.pipe(at(u, *d), at(u, *b), .045, .045, BLUE_D, n=4, cap0=False, cap1=False)
        if u+4.5 < u1:
            for i in range(1, len(S)-1, 2):                 # purlins
                m.pipe(at(u, S[i][0], S[i][1]-.12), at(u+4.5, S[i][0], S[i][1]-.12), .05, .05, BLUE_D, n=4, cap0=False, cap1=False)


def upper(m, h, base, u0, u1, rng, ends):
    """Vaults, their gutters and columns, the closed tube, furniture of the platforms."""
    f = h.f
    P, low = deck(m, h, base, u0, u1, rng)
    at = lambda u, v, y: (*f(u, v)[:1], y, f(u, v)[1])
    yaw, S = f.yaw, P+4.3
    for (a, b), rise in zip(BAYS, (3.4, 5.4, 6.2, 5.6, 3.6)):
        vault(m, f, a, b, S, rise, u0, u1, ends)
    L, c = u1-u0, (u0+u1)/2
    for v in [b[1] for b in BAYS]:                          # gutter beams on their columns
        x, z = f(c, v)
        m.block(x, S-.55, z, L, .75, .9, BLUE, yaw=yaw)
        m.block(x, S+.2, z, L, .05, .6, SHEET_D, yaw=yaw)
        for u in np.arange(math.ceil(u0/9)*9, u1, 9.):
            clear = min(abs(v-t) for t in h.track(u))
            if clear < 1.9 and v < 92:
                continue
            x, z = f(u, v)
            y0 = P if v < 90 else P-.8
            m.block(x, y0, z, .5, S-.55-y0, .34, BLUE, yaw=yaw)
            m.block(x, y0, z, .62, .9, .46, (226, 190, 48), yaw=yaw)
            for s in -1, 1:
                m.pipe(at(u, v, S-1.5), at(u, v+s*1.3, S-.3), .07, .07, BLUE, n=5)
    for (a, b) in BAYS:                                     # lamps in the crowns, clocks, loudspeakers, signs
        for u in np.arange(math.ceil(u0/9)*9+4.5, u1, 9.):
            x, z = f(u, (a+b)/2)
            m.block(x, S+2.6, z, 1.5, .1, .25, (250, 246, 232), yaw=yaw, light=m.pane())
            m.pipe((x, S+2.7, z), (x, S+4., z), .015, .015, STEEL, n=3)
    spots = [(u, v) for v in (18, 20.5, 29, 32, 36, 38, 61.6, 80.2) for u in np.arange(u0+5, u1-3, 8.)]
    for u, v in spots:                                      # benches, bins, boards, vending machines where no train passes
        if min(abs(v-t) for t in h.track(u)) < 3.6:
            continue
        x, z = f(u+rng.uniform(-.5, .5), v)
        t = rng.random()
        if t < .5:
            for k in range(4):
                a, b = f(u-.9+.6*k, v+.55)
                m.block(a, P+.42, b, .5, .05, .45, BLUE, yaw=yaw)
                a, b = f(u-.9+.6*k, v+.33)
                m.block(a, P+.5, b, .5, .45, .05, BLUE, yaw=yaw)
            x, z = f(u, v+.55)
            m.block(x, P+.32, z, 2.6, .08, .08, STEEL, yaw=yaw, mat=1)
            for k in -1, 1:
                x, z = f(u+k, v+.55)
                m.block(x, P, z, .08, .34, .4, STEEL, yaw=yaw, mat=1)
        elif t < .7:
            m.turned(x, z, [(.2, P), (.24, P+.7), (.26, P+.72), (.22, P+.72)], (70, 92, 74), n=10)
        elif t < .85:
            m.block(x, P, z, 1., 1.95, .8, rng.choice(((178, 40, 40), (44, 84, 140))), yaw=yaw)
            x, z = f(u, v+.41)
            m.block(x, P+.7, z, .74, 1., .02, (170, 200, 214), yaw=yaw, mat=2, light=m.pane())
        else:
            for k in -.8, .8:
                a, b = f(u+k, v)
                m.pipe((a, P, b), (a, P+2.2, b), .035, .035, STEEL, n=6, mat=1)
            m.block(x, P+.95, z, 1.6, 1.15, .08, (236, 234, 226), yaw=yaw)
            m.block(x, P+1.8, z, 1.5, .2, .1, BLUE, yaw=yaw)
    for v, n in (61.6, "3"), (80.2, "4"), (33, "1"), (20, "2"):
        for u in np.arange(u0+12, u1-4, 22.):
            x, z = f(u, v)
            m.pipe((x, S-.5, z), (x, S-1.2, z), .02, .02, STEEL, n=4)
            m.block(x, S-1.9, z, .12, .75, 1.9, (24, 52, 110), yaw=yaw)
            for s in 1, -1:
                w = Wall(m, f(u+.065*s, v-.95*s), f(u+.065*s, v+.95*s), out=f(u+50*s, v))
                w.text("ПЕРОН "+n, .95, S-1.68, .3, .0, .02, (250, 250, 250), light=m.pane())
    tube(m, h, P, low, u0, u1, ends)
    return P, low


def tube(m, h, P, low, u0, u1, ends):
    f = h.f
    at = lambda u, v, y: (*f(u, v)[:1], y, f(u, v)[1])
    S = [(13, P-.9), (4, P-1.7), (1.2, P-1.1), (-.7, P+.5), (-1.45, P+2.6), (-1.5, P+4.), (-.8, P+5.7), (1., P+7.3), (4., P+8.5), (7.3, P+8.8), (10.6, P+7.9), (13, P+6)]
    c = (6, P+3.6)
    for i, ((va, ya), (vb, yb)) in enumerate(zip(S, S[1:])):
        dv, dy = vb-va, yb-ya
        k = np.array([dy, -dv])*-1
        if k @ np.array([(va+vb)/2-c[0], (ya+yb)/2-c[1]]) < 0:
            k = -k
        out = (f.n[0]*k[0], k[1], f.n[1]*k[0])
        col = WHITE if i < 5 else SHEET
        m.face([at(u0, va, ya), at(u1, va, ya), at(u1, vb, yb), at(u0, vb, yb)], col, out, mat=0 if i < 5 else 1)
        k = lambda v, y: (v+(c[0]-v)*.03, y+(c[1]-y)*.03)
        m.face([at(u0, *k(va, ya)), at(u1, *k(va, ya)), at(u1, *k(vb, yb)), at(u0, *k(vb, yb))], (70, 74, 80), tuple(-x for x in out))
        N = np.array(out)/np.linalg.norm(out)*.045
        for u in np.arange(u0+.3, u1, .6 if i >= 5 else 2.2):
            q = [np.add(at(u-.05, va, ya), N), np.add(at(u+.05, va, ya), N), np.add(at(u+.05, vb, yb), N), np.add(at(u-.05, vb, yb), N)]
            m.face([tuple(p) for p in q], SHEET_D if i >= 5 else (176, 170, 158), out, mat=1)
        if i >= 5:                                          # rust that runs from the seams
            rng = random.Random(i+int(u0))
            for u in np.arange(u0+2, u1-1, 2.3):
                if rng.random() < .45:
                    r, N2 = rng.uniform(.2, .8), np.array(out)/np.linalg.norm(out)*.03
                    q = [np.add(at(u-r, va, ya), N2), np.add(at(u+r, va, ya), N2), np.add(at(u+r*.3, vb, yb), N2), np.add(at(u-r*.3, vb, yb), N2)]
                    m.face([tuple(p) for p in q], RUST, out)
    w = Wall(m, f(u0, -1.48), f(u1, -1.48), out=f(0, -60))
    flip = w.t @ f.t < 0
    for u in np.arange(math.ceil((u0+1)/8.2)*8.2, u1-4, 8.2):   # oval windows with brown louvres
        c = (u1-u if flip else u-u0)
        if not 3.4 < c < w.L-3.4:
            continue
        pill = lambda a, r: [(c+s*a+r*math.cos(t), P+3.3+r*math.sin(t)) for s, ts in ((1, np.linspace(-math.pi/2, math.pi/2, 9)), (-1, np.linspace(math.pi/2, math.pi*1.5, 9))) for t in ts]
        w.prism(pill(2., 1.12), -.5, .1, (182, 176, 164))
        w.prism(pill(2., .92), .1, .14, (66, 50, 40))
        for k in np.arange(-.8, .81, .2):
            x = 2.+math.sqrt(max(0, .92**2-k*k))
            w.bar(c-x+.05, c+x-.05, P+3.3+k-.055, P+3.3+k+.055, .14, .24, LOUVRE, ends=False)
    for u in ends:                                          # open ends: lattice and a dark inside
        for a, b in zip(S, S[1:]+S[:1]):
            m.pipe(at(u, *a), at(u, *b), .12, .12, BLUE, n=5)
        for a, b in zip(S[::2], S[2::2]):
            m.pipe(at(u, *a), at(u, *c_(S)), .06, .06, BLUE_D, n=4)
    x, z = f((u0+u1)/2, 6)
    m.block(x, P-.05, z, u1-u0, .1, 13, TILE_G, yaw=f.yaw)


def c_(S):
    return sum(s[0] for s in S)/len(S), sum(s[1] for s in S)/len(S)


def column(m, f, u, v, low, red=False, r=.75):
    x, z = f(u, v)
    P8 = lambda R: [(R*math.cos(math.pi/8+k*math.pi/4), R*math.sin(math.pi/8+k*math.pi/4)) for k in range(8)]
    m.turned(x, z, [(r*1.15, -1.2), (r*1.15, .25), (r, .3), (r, low-1.1), (r*1.9, low-.35), (r*1.9, low)], CONC, n=8, smooth=False)
    if red:
        m.turned(x, z, [(r+.02, .3), (r+.02, 2.3)], REDP, n=8, smooth=False, cap_top=False, cap_bot=False)


def station():
    h, rng = Hall(), random.Random(77)
    q = ring(144759771)
    m = Building(q)
    f = h.f
    site = sh.Polygon(q)
    base = float(np.mean([ground(*p) for p in q]))
    P, low = upper(m, h, base, END, 37.6, rng, (END,))
    yaw = f.yaw
    # ground floor: glazed hall behind a colonnade, a second glazed storey under the tube, shops with awnings
    hall = f.box(9, 7, 37.55, 84)
    def glass(w, v0, v1, pitch=1.7):
        panes(w, .2, w.L-.2, v0, v1, -.06, pitch, (52, 58, 64), glass=(64, 84, 96), rows=(.33, .72), open_=rng, bar=.08)
    for a, b, o in edges(hall):
        w = Wall(m, a, b, out=o)
        w.bar(0, w.L, -1.2, .35, -.1, .06, CONC_D, ends=False)
        if f.back(np.add(a, b)/2)[0] > 37:                  # joins the bus station
            w.quad(0, w.L, .35, low, 0, CONC)
            continue
        glass(w, .35, 3.2)
        w.bar(0, w.L, 3.2, low, -.1, .12, CONC_L, ends=False)
        n = max(2, round(w.L/7.7))
        for i in range(n):
            u = w.L*(i+.5)/n
            if i % 3 == 1 and w.L > 50 or w.L < 40 and i == 1:  # doors under a steel canopy
                w.bar(u-2.6, u+2.6, 3.05, 3.25, 0, 2.4, STEEL, mat=1)
                w.bar(u-2.2, u+2.2, .0, 2.9, -.05, .1, (70, 76, 82))
                panes(w, u-2.1, u+2.1, .1, 2.8, .12, 1.05, (60, 66, 72), glass=(84, 110, 122))
                w.text("ВЛЕЗ", u, 3.35, .42, .12, .16, (24, 52, 110), light=m.pane())
            else:                                           # shop: awning, counter, lit board without a name
                col = rng.choice(((178, 40, 40), (36, 92, 60), (214, 160, 40), (40, 84, 140), (110, 60, 120)))
                w.bar(u-2.9, u+2.9, 3.3, 3.95, .12, .2, col)
                w.text(rng.choice(("ПЕКАРА", "КАФЕ", "ВЕСНИЦИ", "БИЛЕТИ", "БУРЕК", "ЦВЕЌЕ", "МЕНУВАЧНИЦА", "АПТЕКА")), u, 3.43, .4, .2, .24, (250, 248, 240), light=m.pane())
                P0, P1 = [w.at(u+s*2.9, 3.25, .12) for s in (-1, 1)]
                Q0, Q1 = [w.at(u+s*2.9, 2.7, 1.5) for s in (-1, 1)]
                m.face([P0, P1, Q1, Q0], col, (w.n[0], 1, w.n[1]))
                m.face([P0, P1, Q1, Q0], tuple(int(x*.7) for x in col), (-w.n[0], -1, -w.n[1]))
                w.bar(u-2.9, u+2.9, 2.5, 2.7, 1.48, 1.5, (240, 236, 226))
                w.bar(u+.4, u+2.4, -.2, .95, .1, .7, (206, 204, 196))
                for k in range(6):
                    w.bar(u+.5+.31*k, u+.72+.31*k, .95, 1.15, .2, .6, rng.choice(((214, 160, 40), (178, 40, 40), (70, 120, 60), (226, 220, 200))))
    up = f.box(3, 1.5, 36, 7)                               # glazed upper storey under the tube
    for a, b, o in edges(up):
        w = Wall(m, a, b, out=o)
        mid = f.back(np.add(a, b)/2)
        if 6.5 < mid[1] or mid[0] > 35.5:
            w.quad(0, w.L, 2.9, low, 0, CONC)
            continue
        w.bar(0, w.L, 2.9, 3.35, -.1, .15, (52, 62, 74))
        panes(w, 0, w.L, 3.35, low-.05, -.02, 1.5, (52, 58, 64), glass=(64, 84, 96), open_=rng)
    lid(m, up, 2.9, CONC_D, -1)
    for u in np.arange(1.5, 37, 9.):                        # thick columns under everything
        for v in np.arange(2.2, 92, 9.7):
            if hall.buffer(.5).contains(sh.Point(f(u, v))) or min(abs(v-t) for t in h.track(u)) < 1.2:
                continue
            column(m, f, u, v, low)
    # the front towards the boulevard: edge beam with the name, railings, a clock
    w = Wall(m, f(END, -1), f(END, 92.5), out=f(-60, 40))
    for v in np.arange(1, w.L, 2.1):
        pass
    g = f.box(END-.02, 14, END, 41)
    n = Wall(m, f(END, 14.5), f(END, 41), out=f(-60, 30))
    n.bar(0, n.L, P, P+1.9, -.25, .05, (28, 56, 116))
    n.text("ЖЕЛЕЗНИЧКА СТАНИЦА СКОПЈЕ", n.L/2, P+.62, .95, .06, .16, (250, 250, 250), light=m.pane())
    for v0, v1 in (0, 14), (57.5, 66), (76.5, 84.3), (90, 92.4):
        rails(m, [f(END+.15, v0), f(END+.15, v1)], P, 1.15, CONC_L, 1.2)
    for s in range(0, 40, 9):                               # drain pipes and lamps under the deck
        for v in 4, 88:
            x, z = f(s+1.5, v)
            m.block(x, low-.12, z, 1.3, .12, .3, (250, 240, 214), yaw=yaw, light=m.pane())
    # stairs from the forecourt to the platforms beside the tube, with a landing
    flight(m, f, -6.2, 21, P, 3.2)
    flight(m, f, -6.2, 33, P, 3.2)
    m.write("osm_144759771_Railway_Station", "Железничка станица Скопје", walls=[[round(float(c), 3) for c in p] for p in list(hall.exterior.coords)[:-1]], noSkirt=True)


def flight(m, f, u, v, P, wide):
    """Open stair along the front edge, in two runs."""
    n = 2*math.ceil(P/.17/2)
    r, t = P/n, .3
    for k in range(n):
        y = r*(k+1)
        s = k*t+(1.4 if k >= n//2 else 0)
        a = v-(n*t+1.4)/2+s
        x, z = f(u-1.7, a+t/2)
        m.block(x, y-r-.06, z, wide, r+.06, t+.02, CONC_L, yaw=f.yaw)
    for s in -1, 1:
        a, b = f(u-1.7+s*wide/2, v-(n*t+1.4)/2), f(u-1.7+s*wide/2, v+(n*t+1.4)/2)
        m.pipe((a[0], 1., a[1]), (b[0], P+1., b[1]), .035, .035, STEEL, n=6, mat=1)
        for i in range(9):
            e = i/8
            x, z = a[0]+(b[0]-a[0])*e, a[1]+(b[1]-a[1])*e
            m.pipe((x, P*e-.1, z), (x, P*e+1., z), .025, .025, STEEL, n=4, mat=1)
    x, z = f(u-1.7, v)
    m.block(x, P/2-.2, z, wide, .2, 1.45, CONC_L, yaw=f.yaw)
    x, z = f(u-1.7, v+(n*t+1.4)/2+1)
    m.block(x, P-.3, z, wide, .3, 2., CONC_L, yaw=f.yaw)


def buses():
    h, rng = Hall(), random.Random(78)
    q = ring(1512281050)
    m = Building(q)
    f = h.f
    base = float(np.mean([ground(*p) for p in q]))
    P, low = upper(m, h, base, 37.6, BACK, rng, (BACK,))
    yaw = f.yaw
    back = f.box(37.6, 7, 43.5, 84)                         # ticket hall and waiting room against the railway hall
    for a, b, o in edges(back):
        w = Wall(m, a, b, out=o)
        if f.back(np.add(a, b)/2)[0] < 38:
            continue
        w.bar(0, w.L, -1.2, .35, -.1, .06, CONC_D, ends=False)
        panes(w, .2, w.L-.2, .35, 2.9, -.06, 1.6, (52, 58, 64), glass=(64, 84, 96), rows=(.74,), open_=rng)
        w.bar(0, w.L, 2.9, low, -.1, .1, (226, 224, 216), ends=False)
        if w.L > 20:
            w.text("АВТОБУСКА СТАНИЦА СКОПЈЕ", w.L/2, 3.35, .75, .1, .18, REDP, light=m.pane())
            for u in np.arange(6, w.L-3, 9.5):
                w.bar(u-1.1, u+1.1, .0, 2.5, -.02, .1, (70, 76, 82))
                panes(w, u-1., u+1., .1, 2.4, .12, 1., (60, 66, 72), glass=(84, 110, 122))
                w.bar(u+1.8, u+3.4, 1., 2.3, .0, .1, (28, 30, 34))
                for k in range(5):
                    w.bar(u+1.9, u+3.3, 2.08-.22*k, 2.16-.22*k, .1, .11, (240, 176, 50), light=m.pane())
    for i, v in enumerate(np.arange(6.5, 90, 6.3)):         # bays: raised wedges, number boards, yellow lines
        for u in 47.5, 61.5:
            if min(abs(v-t) for t in h.track(u)) > .8:
                column(m, f, u, v, low, red=True)
        x, z = f(48.6, v)
        m.block(x, -.6, z, 9., .78, 1.5, CONC_L, yaw=yaw)
        x, z = f(44.8, v+3.1)
        m.block(x, low-1.3, z, .12, .75, 1.3, (24, 52, 110), yaw=yaw)
        m.pipe((x, low-.55, z), (x, low, z), .02, .02, STEEL, n=4)
        w = Wall(m, f(44.87, v+2.45), f(44.87, v+3.75), out=f(99, v))
        w.text(str(i+1), .65, low-1.16, .48, 0, .03, (250, 250, 250), light=m.pane())
        x, z = f(50, v+3.1)
        m.block(x, low-.12, z, 2.6, .12, .3, (250, 240, 214), yaw=yaw, light=m.pane())
        if i % 2:
            for k in range(3):
                x, z = f(46.2, v-.5+.5*k)
                m.block(x, .6, z, 1.6, .06, .42, BLUE, yaw=yaw)
    for v0, v1 in (0, 14), (57.5, 66), (76.5, 84.3), (90, 92.4), (14, 41):
        rails(m, [f(BACK-.15, v0), f(BACK-.15, v1)], P, 1.15, CONC_L, 1.2)
    m.write("osm_1512281050_Bus_Station", "Автобуска станица Скопје", walls=[[round(float(c), 3) for c in p] for p in list(back.exterior.coords)[:-1]], noSkirt=True)


def forecourt():
    """Kiosks, taxi stand, bicycle racks, planters and bollards on the boulevard side, masts of the overhead line; takes the game's own
    platform roof and station house out of the hall."""
    h, rng = Hall(), random.Random(79)
    f = h.f
    o = f(-14, 46)
    m = Signs(*o)
    base = 0.                                               # this one stands on real heights
    G_ = lambda u, v: ground(*f(u, v))-base
    yaw = f.yaw
    for v, col in (6, (40, 84, 140)), (11.5, (178, 40, 40)), (64, (36, 92, 60)):    # kiosks
        x, z = f(-15.5, v)
        y = G_(-15.5, v)
        m.block(x, y-.4, z, 2.6, .55, 3.6, CONC_D, yaw=yaw)
        m.block(x, y+.15, z, 2.4, 2.5, 3.4, (222, 220, 212), yaw=yaw)
        m.block(x, y+2.65, z, 3.1, .22, 4.1, col, yaw=yaw)
        w = Wall(m, f(-16.72, v-1.5), f(-16.72, v+1.5), out=f(-60, v))
        panes(w, .1, 2.9, y+1.05, y+2.3, .01, .7, (60, 64, 70), glass=(120, 146, 156))
        w.bar(0, 3, y+.95, y+1.05, 0, .45, (200, 198, 190))
        w.text("ВЕСНИЦИ" if v < 8 else "БУРЕК" if v < 20 else "КАФЕ", 1.5, y+2.36, .24, .02, .05, col)
        for k in range(8):
            w.bar(.15+.34*k, .42+.34*k, y+.35, y+.8, .02, .06, rng.choice(((214, 160, 40), (178, 40, 40), (60, 110, 150), (236, 232, 220))))
    for v in np.arange(70, 90, 1.1):                        # bicycle racks
        x, z = f(-13, v)
        y = G_(-13, v)
        for a, b in ((-.35, 0), (-.35, .8)), ((-.35, .8), (.35, .8)), ((.35, .8), (.35, 0)):
            p, q = f(-13+a[0], v), f(-13+b[0], v)
            m.pipe((p[0], y+a[1]-.1*(a[1] == 0), p[1]), (q[0], y+b[1]-.1*(b[1] == 0), q[1]), .03, .03, STEEL, n=6, mat=1)
    for v in np.arange(38, 60, 7.):                         # planters with a bench round them
        x, z = f(-14, v)
        y = G_(-14, v)
        m.block(x, y-.4, z, 2., 1., 2., CONC_L, yaw=yaw)
        m.block(x, y+.38, z, 2.7, .09, 2.7, (122, 84, 54), yaw=yaw)
        for k in range(12):
            a, b = f(-14+rng.uniform(-.75, .75), v+rng.uniform(-.75, .75))
            m.ball((a, y+.75+rng.uniform(0, .25), b), (0, 1, 0), .3, .28, .3, rng.choice(((62, 84, 46), (74, 96, 52), (88, 104, 58))), st=5, sl=7)
    for v in np.arange(0, 90, 3.):
        x, z = f(-19.5, v)
        y = G_(-19.5, v)
        m.pipe((x, y-.3, z), (x, y+.85, z), .08, .07, (70, 74, 80), n=8, mat=1)
        m.pipe((x, y+.62, z), (x, y+.74, z), .084, .08, (226, 226, 220), n=8, mat=1)
    for u in END-9, BACK+9:                                 # portals of the overhead line: lattice masts beside the decks, wires through the hall
        T = h.track(u)
        R = h.rail-base
        for pair in ((T[0]-3.6, T[1]+3.6), (T[2]-3.6, T[3]+3.6), (T[4]-3.6, T[4]+3.6)):
            for v in pair:
                x, z = f(u, v)
                y = G_(u, v)
                m.block(x, y-.5, z, 1., 1., 1., CONC, yaw=yaw)
                for a, b in (-.2, -.2), (.2, -.2), (.2, .2), (-.2, .2):
                    p = f(u+a, v+b)
                    m.pipe((p[0], y, p[1]), (p[0], R+7.4, p[1]), .035, .035, (170, 172, 170), n=4, mat=1)
                for k in range(int((R+7-y)/1.2)):
                    p, q = f(u-.2, v-.2 if k % 2 else v+.2), f(u-.2, v+.2 if k % 2 else v-.2)
                    m.pipe((p[0], y+k*1.2, p[1]), (q[0], y+k*1.2+1.2, q[1]), .02, .02, (170, 172, 170), n=3)
                    p, q = f(u+.2, v-.2 if k % 2 else v+.2), f(u+.2, v+.2 if k % 2 else v-.2)
                    m.pipe((p[0], y+k*1.2, p[1]), (q[0], y+k*1.2+1.2, q[1]), .02, .02, (170, 172, 170), n=3)
            x, z = f(u, sum(pair)/2)
            for e in 0, .7:
                m.block(x, R+6.5+e, z, .1, .1, pair[1]-pair[0], (170, 172, 170), yaw=yaw, mat=1)
            n = round((pair[1]-pair[0])/.9)
            for k in range(n):
                p, q = [f(u, pair[0]+(pair[1]-pair[0])*(k+e)/n) for e in (0, 1)]
                m.pipe((p[0], R+6.55+.7*(k % 2), p[1]), (q[0], R+6.55+.7*(1-k % 2), q[1]), .025, .025, (170, 172, 170), n=3)
    A, B = h.track(END-9), h.track(BACK+9)
    for a, b in zip(A, B):
        for y in 5.2, 5.9:
            p, q = f(END-9, a), f(BACK+9, b)
            m.pipe((p[0], h.rail-base+y, p[1]), (q[0], h.rail-base+y, q[1]), .015, .015, (60, 56, 52), n=3)
    c = np.array((1463.8, 691.5))
    t, n = np.array((math.cos(-.8914), math.sin(-.8914))), np.array((-math.sin(-.8914), math.cos(-.8914)))
    box = lambda a, b, d, e: [[round(float(v), 2) for v in c+t*x+n*y] for x, y in ((a, d), (b, d), (b, e), (a, e))]
    ring_ = [[round(float(v), 2) for v in f(u, v)] for u, v in ((-20.5, -1), (-10, -1), (-10, 91), (-20.5, 91))]
    m.write("osm_square_station_forecourt", ring_, "Железничка станица Скопје", hide=[{"ring": box(-31, 31, 3.05, 6.9), "above": 5.9}, {"ring": box(-13, 13, 7.5, 18), "above": .3}])


BUILD = dict(station=station, buses=buses, forecourt=forecourt)

if __name__ == "__main__":
    river.BUILD = BUILD
    river.main()
