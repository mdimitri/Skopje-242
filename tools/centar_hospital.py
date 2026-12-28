"""The City Hospital (Drago Ibler, 1931) between the Parliament and Woman Warrior Park, modelled from photographs: red-brown tiles,
ribbons of windows, an open colonnade under the tall wing and balconies set into the end of the other.

    python tools/centar_hospital.py [--world data/cache/world]
"""
import json
import math
import random

import numpy as np

import centar_core as core
from centar_core import roof
from centar_facade import ROOT, Building, Wall
from centar_museum import Model
from centar_south import wall

TILE, JOINT, CAP, COLUMN = (166, 116, 98), (128, 86, 72), (128, 42, 44), (124, 36, 48)
SASH, GLASS, PANEL, AIRCON = (232, 234, 234), (78, 92, 102), (226, 226, 222), (226, 226, 222)
BLUE, WHITE, IRON, FLOOR, SLAB, DARK = (36, 62, 120), (240, 240, 240), (62, 58, 62), (150, 146, 138), (196, 150, 136), (92, 48, 44)
SOFFIT, LOW, TALL = 3.35, 13.1, 16.3                        # ceiling of the colonnade, the two roofs
ROWS, HIGH = (4.85, 8.8, 12.72), 1.76                       # window sills of the upper storeys, their height
DEPTH, WALK = 8.8, 4.6                                      # of the tall wing and of the colonnade under it


class Hospital(Model):
    def __init__(self):
        for e in json.loads((ROOT/"data/osm/buildings.json").read_text(encoding="utf-8"))["elements"]:
            if e["id"] == 4081495:                          # a relation with one outline
                q = [core_project(p) for p in e["members"][0]["geometry"]][:-1]
        Building.__init__(self, q)
        h = core.W.th_v(*np.array(q).T)
        self.base, self.y = float(h.mean()), float(h.max()-h.mean())
        self.low = float(h.min()-h.max())-.4


def core_project(p):
    import geo
    return geo.project(p["lat"], p["lon"])


def tiled(w, u0, u1, v0, v1, holes, rng, cool=True):
    """Tiles with their joints; every hole (u centre, sill, width, height) gets a ribbon of metal sashes."""
    full = [(*h[:4], False) for h in holes]
    w.wall(v0, v1, full, TILE, u0, u1, depth=.16)
    for y in np.arange(math.ceil((v0+.1)/.66)*.66, v1-.05, .66):
        cut = sorted((h[0]-h[2]/2, h[0]+h[2]/2) for h in full if h[1] < y+.03 and y < h[1]+h[3])
        for a, b in zip([u0, *(c[1] for c in cut)], [*(c[0] for c in cut), u1]):
            if b-a > .1:
                w.quad(a, b, y, y+.03, .012, JOINT)
    for u in np.arange(u0+1.05, u1-.1, 1.05):
        cut = sorted((h[1], h[1]+h[3]) for h in full if abs(u-h[0]) < h[2]/2+.03)
        for a, b in zip([v0, *(c[1] for c in cut)], [*(c[0] for c in cut), v1]):
            if b-a > .1:
                w.quad(u, u+.03, a, b, .012, JOINT)
    for h in full:
        w.window(h, .16, cols=max(1, round(h[2]/1.02)), rows=(.3,) if h[3] > 1.6 else (), frame=SASH, glass=GLASS)
        w.bar(h[0]-h[2]/2, h[0]+h[2]/2, h[1]-.05, h[1], 0, .07, SASH, ends=False)
        if cool and h[2] > 3 and rng.random() < .4:
            u = h[0]+rng.uniform(-.35, .35)*h[2]
            w.bar(u-.42, u+.42, h[1]-.72, h[1]-.1, .02, .36, AIRCON)
            w.quad(u-.3, u+.12, h[1]-.62, h[1]-.2, .365, IRON)


def cap(w, v):
    w.bar(0, w.L, v, v+.16, -.35, .07, CAP)


def sign(w, u, v):
    """The blue H of a hospital."""
    w.bar(u-.75, u+.75, v-.95, v+.95, .1, .32, WHITE)
    w.quad(u-.66, u+.66, v-.86, v+.86, .33, BLUE)
    for s in -1, 1:
        w.bar(u+s*.3-.11, u+s*.3+.11, v-.55, v+.55, .33, .37, WHITE)
    w.bar(u-.2, u+.2, v-.1, v+.1, .33, .37, WHITE)


def rails(w, u0, u1, v, d):
    for k in range(5):
        w.bar(u0, u1, v+.12+k*.21, v+.16+k*.21, d-.02, d+.02, IRON, ends=False)
    for u in np.linspace(u0, u1, max(2, round((u1-u0)/1.2)+1)):
        w.bar(u-.025, u+.025, v, v+1.02, d-.03, d+.03, IRON)


def niche(w, a, b, lo, hi, depth, doors, rng):
    """A balcony or loggia cut into the front, with glazed doors between dark piers at the back."""
    n = max(1, round((b-a)/doors))
    p = (b-a)/n
    holes = [(a+(k+.5)*p, lo+.05, p-.62, hi-lo-.5, False) for k in range(n)]
    w.wall(lo, hi, holes, DARK, a, b, depth=.12, d=-depth)
    for h in holes:
        w.window(h, .12, -depth, cols=3, rows=(.72,), frame=SASH, glass=GLASS)
    for u, q in (a, 1), (b, -1):
        w.m.face([w.at(u, lo, 0), w.at(u, hi, 0), w.at(u, hi, -depth), w.at(u, lo, -depth)], DARK, np.subtract(w.at(u+q*.1, 0), w.at(u, 0)))
    for y, up, col in (lo, 1, SLAB), (hi, -1, DARK):
        w.m.face([w.at(a, y, 0), w.at(b, y, 0), w.at(b, y, -depth), w.at(a, y, -depth)], col, (0, up, 0))


def framed(w, u0, u1, v0, v1, holes, gaps, rng):
    """`tiled` with niches left open: gaps are (from, to, bottom, top)."""
    cuts = sorted({u0, u1, *(g[0] for g in gaps), *(g[1] for g in gaps)})
    for a, b in zip(cuts, cuts[1:]):
        inside = [h for h in holes if a < h[0] < b]
        v = v0
        for g in sorted((g for g in gaps if g[0] <= a and b <= g[1]), key=lambda g: g[2]):
            tiled(w, a, b, v, g[2], [h for h in inside if v <= h[1] < g[2]], rng)
            v = g[3]
        tiled(w, a, b, v, v1, [h for h in inside if v <= h[1]], rng)


def hospital():
    m, rng = Hospital(), random.Random(1931)
    low, q = m.low, [np.array(p) for p in m.ring]           # W corner, S corner, a bend, E corner, the wing's end, inner corner, N corner
    A, S, _, E, F, G, N = q
    span = lambda a, b, y, h=HIGH: ((a+b)/2, y, b-a, h)
    # ---- the tall wing over the colonnade, towards the park
    f = wall(m, A, N)
    n = 8
    p = (f.L-.24)/n
    tiled(f, 0, f.L, SOFFIT, TALL, [span(.12+k*p, .12+(k+1)*p-.02, y) for y in ROWS for k in range(n)], rng)
    cap(f, TALL)
    f.m.face([f.at(0, SOFFIT, 0), f.at(f.L, SOFFIT, 0), f.at(f.L, SOFFIT, -WALK), f.at(0, SOFFIT, -WALK)], SLAB, (0, -1, 0))
    f.bar(0, f.L, SOFFIT-.42, SOFFIT, -.55, -.16, COLUMN)
    for k in range(10):                                     # round columns painted dark red
        x, _, z = f.at(.75+k*(f.L-1.5)/9, 0, -.62)
        m.turned(x, z, [(.36, low), (.36, SOFFIT)], COLUMN, n=20, cap_top=False, cap_bot=False)
    I = [np.array(f.at(u, 0, -WALK))[[0, 2]] for u in (0, f.L)]
    g = wall(m, *I)
    g.n = f.n
    bays = 9
    holes = []
    for k in range(bays):
        c = (k+.5)*g.L/bays
        if k in (2, 6):
            holes.append((c, .05, 2.2, 2.7, False))         # entrances
        else:
            holes.append((c, .1, 5.0, 3.0, False))
    g.wall(low, SOFFIT, holes, TILE, depth=.14)
    for h in holes:
        c, lo, wd, hh, _ = h
        g.window(h, .14, cols=max(2, round(wd)), rows=(.72,), frame=SASH, glass=GLASS)
        if wd > 3:
            g.bar(c-wd/2+.08, c+wd/2-.08, lo+.05, lo+.95, -.1, -.03, PANEL)
    for k in range(9):
        x, _, z = f.at(3.6+k*(f.L-7.2)/8, 0, -2.6)
        m.light += 1
        m.ball((x, SOFFIT-.04, z), (0, 1, 0), .07, .22, .22, (255, 240, 212), mat=2, light=m.light, st=4, sl=10)
    # the pavement of the colonnade: chequered slabs on the terrain
    for k in range(math.ceil(f.L/1.2)):
        for j in range(4):
            u, d = k*1.2, -.15-j*1.1
            P = [np.array(f.at(min(a, f.L), 0, b))[[0, 2]] for a, b in ((u, d), (u+1.2, d), (u+1.2, d-1.1), (u, d-1.1))]
            core.floor(m, core.sh.Polygon(P), FLOOR if (k+j) % 2 else (112, 108, 104), .04)
    # ---- both ends of the tall wing and its back over the lower roof
    s, t = wall(m, A, S), wall(m, N, G)
    ends = [span(.12, 5.2, y) for y in ROWS]
    for w in s, t:
        tiled(w, 0, DEPTH, SOFFIT, TALL, ends, rng)
        w.wall(low, SOFFIT, [], TILE, WALK, DEPTH)
        w.bar(0, DEPTH, TALL, TALL+.16, -.35, .07, CAP)
    back = [np.array(f.at(u, 0, -DEPTH))[[0, 2]] for u in (0, f.L)]
    b = Wall(m, *back, back[0]-f.n*9)
    b.quad(0, b.L, LOW-.5, TALL, 0, CAP)
    # ---- the side of 11 Oktomvri Street: four groups of windows, the last without one at street level
    groups = [(9.1+k*6.9, 14.3+k*6.9) for k in range(4)]
    groups = [(a, min(b, s.L-1.4)) for a, b in groups]
    rows = (1.75, 4.85, 8.8)
    tiled(s, DEPTH, s.L, low, LOW, [span(a, b, y, 1.5 if y < 2 else HIGH) for y in rows for k, (a, b) in enumerate(groups) if k < 3 or y > 2], rng)
    s.bar(DEPTH, s.L, LOW, LOW+.16, -.35, .07, CAP)
    sign(f, 1.5, TALL-.75)
    side = [(9.4, 13.6), (15., 19.2)]
    tiled(t, DEPTH, t.L, low, LOW, [span(a, b, y, 1.5 if y < 2 else HIGH) for a, b in side if b < t.L-.4 for y in rows], rng)
    t.bar(DEPTH, t.L, LOW, LOW+.16, -.35, .07, CAP)
    # ---- the long side towards the car park: stair windows, a loggia along the top, the entrance
    w = wall(m, S, E)
    end = w.L
    glass = [(6.8, 8.3, .9, 11.6), (50.2, 51.5, .9, 11.6)]
    wins = [span(a, b, 4.85) for a, b in ((10.2, 17.4), (18.4, 25.6), (26.8, 37.4), (41., 49.2), (53.3, 56.7), (58.2, 62.2))]
    wins += [span(a, b, 1.35, 1.5) for a, b in ((2.2, 4.9), (10.2, 17.4), (18.4, 26), (34, 38), (41.7, 49.2), (53.3, 56.7), (62.3, 64.2))]
    wins += [span(a, b, 9.0) for a, b in ((53.3, 56.7), (58.2, 62.2))]
    wins += [span(a, b, y, h-y) for a, b, y, h in glass]
    loggia = (10., 49.4, 8.9, 11.9)
    framed(w, 0, end, low, LOW, wins, [loggia], rng)
    niche(w, *loggia, 1.9, 3.9, rng)
    rails(w, loggia[0], loggia[1], loggia[2], -.12)
    for u in np.arange(loggia[0]+3.94, loggia[1]-1, 3.94):
        w.bar(u-.16, u+.16, loggia[2], loggia[3], -.42, -.1, COLUMN)
    cap(w, LOW)
    sign(w, 2.1, LOW-1.4)
    sign(w, end-1.9, LOW-1.4)
    c = 30.
    w.bar(c-2.4, c+2.4, low, 2.9, .02, .06, DARK)
    for k in -1, 1:
        w.window((c+k*1.05, .1, 2., 2.6, False), .02, .14, cols=2, rows=(.76,), frame=SASH, glass=GLASS)
    w.bar(c-3.2, c+3.2, 3., 3.25, 0, 2.7, SLAB)
    w.text("ГРАДСКА БОЛНИЦА", c, 3.42, .46, 2.55, 2.68, WHITE)
    w.bar(c-3.1, c+3.1, 3.25, 4.05, 2.4, 2.55, BLUE)
    for k in -1, 1:
        x, _, z = w.at(c+k*2.9, 0, 2.4)
        m.pipe((x, low, z), (x, 3.02, z), .08, .08, IRON, n=10, mat=1)
    # ---- the end with the balconies and the short way back to the court
    e = wall(m, E, F)
    small = [((k+.5)*e.L/4, .95, 1.9, 1.75) for k in range(4)]
    a, b = .9, e.L-.9
    gaps = [(a, b, 4.5, 7.8), (a, b, 8.6, 12.1)]
    framed(e, 0, e.L, low, LOW, small, gaps, rng)
    for g_ in gaps:
        niche(e, *g_, 1.7, 3.5, rng)
        e.bar(a-.1, b+.1, g_[2]-.18, g_[2]+.02, 0, 1.05, SLAB)
        rails(e, a-.1, b+.1, g_[2], 1.)
    cap(e, LOW)
    r = wall(m, F, G)
    tiled(r, 0, r.L, low, LOW, [span(a, b, y, 1.5 if y < 2 else HIGH) for a, b in ((1.4, 5.6), (7.4, 11.6)) for y in rows], rng)
    cap(r, LOW)
    # ---- roofs, plant
    P = lambda u, d: np.array(f.at(u, 0, d))[[0, 2]]
    roof(m, [A, N, back[1], back[0]], TALL, (128, 126, 122))
    roof(m, [back[0], back[1], G, S], LOW-.02, (124, 122, 118))
    roof(m, [G, F, E, S], LOW-.02, (124, 122, 118))
    for u, d, h in (14, -20, 1.8), (30, -24, 1.4), (42, -18, 2.2), (24, -33, 1.2):
        x, z = P(u, d)
        m.block(x, LOW-.05, z, 3.4, h, 2.3, AIRCON, yaw=math.atan2(f.t[1], f.t[0]))
    shell = [tuple(p) for p in (I[0], S, q[2], E, F, G, I[1])]
    m.write("osm_4081495_City_Hospital", "Градска болница", noSkirt=True, walls=shell)


if __name__ == "__main__":
    core.BUILD = {"hospital": hospital}
    core.main()
