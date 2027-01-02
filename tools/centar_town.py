"""Ordinary town buildings one by one: each line of tools/centar_town.json describes a facade as it looks in photographs.

    python tools/centar_town.py [osm id ...] [--world data/cache/world]

bays: the street front from left to right, one letter a bay, repeated along the wall:
    w window   W wide window   f French window with a rail   b balcony   l loggia   g loggia glazed in by its owner
    r ribbon of glass   c glass from floor to floor   a arched window   s strip of stair glass   p pilaster   n plain wall
    e bay window on three sides   o window in a thick frame with cut corners   x window behind an ornamental parapet   i narrow loggia
back: the same for sides away from the street.   ground: shops, glass, windows, tall, arches, columns, blank.   roof: flat, tile, set, mansard.
rail: solid, bars, glass.   floors: storeys above the ground floor.   jut: how far they stand out over the street.
grid: concrete frame in this colour round every bay.   band: string course in this colour at every floor.
bays can also be a list, one string a storey from below.   short: bays of the walls under 70% of the longest.   attic: low storey of small windows, this high, under the cornice.
gallery: [storey, from, to, rail]: one long balcony over that share of the front.   crest: [middle, width in metres]: small curved gables.
round: [x, z, radius]: this corner of the outline is round and carries a turret with a dome.   chamfer: [x, z, radius, facets or 1]: cut off, no turret.   shutter: colour of open shutters.
faces: [{"at": [x, z], ...}]: other bays, short, gallery, gable, crest or step (parapet raised by so much) for the wall nearest to that point.
party: colour of the walls towards the neighbours.
gable: share of the front under a curved gable.   pilaster: colour of the pilasters.
flue: this many chimneys on a tiled roof.
lived: coolers and blinds on the yard side too, rain pipes, more on the roof, stair entrances with porch, steps, bench and bin.
parts: several buildings on one outline. Each has its own keys and takes what lies right of its "cut" line, the last one the rest.
"""
import json
import random

import numpy as np
import shapely as sh

import centar_bazaar as bazaar
import centar_river as river
from centar_bazaar import Plot, grow, shade, under
from centar_blocks import GRAVEL, flat_roof
from centar_buildings import ROOT, ring
from centar_facade import Building, Wall
from centar_gtc import AWNING, METAL, awning, offset, slab
from centar_ministries import walls
from centar_stack import plant

COL = dict(white=(238, 236, 230), cream=(232, 220, 192), sand=(214, 198, 166), beige=(222, 206, 180), yellow=(232, 200, 118), ochre=(206, 160, 84),
           peach=(230, 190, 156), pink=(222, 180, 172), rose=(188, 118, 116), red=(178, 62, 52), brick=(178, 98, 70), brown=(128, 92, 70),
           grey=(180, 180, 176), light=(210, 210, 206), dark=(92, 94, 98), black=(48, 50, 54), concrete=(172, 166, 154), green=(170, 190, 160),
           mint=(196, 216, 200), blue=(146, 172, 196), glass=(52, 92, 122), stone=(206, 198, 180), marble=(228, 226, 220), wood=(120, 80, 50), orange=(206, 104, 56))
WIDE = dict(w=2.5, W=3.5, f=2.2, b=3.6, l=3.6, g=3.4, r=3.2, c=1.6, a=2.4, s=2.2, p=.7, n=1.4, e=3.4, o=3., x=3., i=1.7)
SHOP = ((178, 48, 44), (40, 78, 134), (44, 46, 50), (238, 236, 230), (44, 118, 84), (222, 168, 52), (112, 76, 52), (150, 154, 158))


def col(c, default=None):
    return tuple(c) if isinstance(c, (list, tuple)) else COL[c] if c else default


def layout(bays, L):
    """[(letter, from, to)] for a wall of length L."""
    if L < 1.3:
        return [("n", 0., L)]
    s = list(bays*max(1, round(L/sum(WIDE[b] for b in bays))))
    while len(s) > 1 and sum(WIDE[b] for b in s) > L*1.22:
        s.pop(len(s)//2)
    if len(s) == 1 and WIDE[s[0]] > L*1.5:
        s = ["n" if L < 1.8 else "w"]
    k, out, u = L/sum(WIDE[b] for b in s), [], 0.
    for b in s:
        out.append((b, u, u+WIDE[b]*k))
        u += WIDE[b]*k
    return out


def rail(w, a, b, v, d0, d, kind, paint):
    """Parapet of a balcony: front from a to b at distance d, returns back to d0."""
    if kind == "solid":
        w.bar(a, b, v-.02, v+.95, d-.1, d, paint)
        w.quad(a, b, v, v+.95, d-.1, shade(paint, .85))
        for e in (a, b-.1):
            if d0 < d-.15:
                w.bar(e, e+.1, v-.02, v+.95, d0, d-.1, paint)
        w.bar(a-.02, b+.02, v+.95, v+1., d-.13, d+.03, shade(paint, .8))
        return
    if kind == "glass":
        w.bar(a, b, v+.05, v+.92, d-.05, d-.03, (150, 178, 182), mat=2)
    else:
        for e in np.arange(a+.06, b, .15):
            w.bar(e-.011, e+.011, v, v+.97, d-.05, d-.03, paint, ends=False)
    for e0, e1, p0, p1 in ((a, b, d-.07, d), (a, a+.05, d0, d), (b-.05, b, d0, d)):
        if p1-p0 > .03:
            w.bar(e0, e1, v+.95, v+1.01, p0, p1, paint, mat=1)
    for e in (a, b-.04):
        if d0 < d-.15:
            for y in (.3, .62):
                w.bar(e, e+.04, v+y, v+y+.03, d0, d, paint)


def life(w, h, look, rng):
    """What the people inside add to a window: shutter half down, cooler, washing line."""
    u, lo, wd, hh, _ = h
    if rng.random() < .3:
        w.bar(u-wd/2, u+wd/2, lo+hh*rng.uniform(.35, .75), lo+hh, -.1, -.05, (216, 212, 200))
    if rng.random() < .2 and look["cool"]:
        e = u+rng.choice((-1, 1))*.1
        w.bar(e-.42, e+.42, lo-.72, lo-.14, .04, .36, (226, 226, 222))
        w.prism([(e-.14+.2*np.cos(a*np.pi/5), lo-.43+.2*np.sin(a*np.pi/5)) for a in range(10)], .36, .375, (76, 80, 84))


def bay(m, w, kind, a, b, v, F, look, rng, deep, side):
    """One bay of one storey."""
    c, s, wall, frame, trim = (a+b)/2, b-a, look["wall"], look["frame"], look["trim"]
    hole = None
    if kind == "n" or s < (.9 if kind != "p" else .5):
        return w.wall(v, v+F, [], wall, a, b)
    if kind == "p":
        w.wall(v, v+F, [], wall, a, b)
        return w.bar(a+.05, b-.05, v, v+F, 0, .14, look["pilaster"] or trim or shade(wall, 1.08), ends=False)
    if kind in "wWa":
        n = {"w": 1.25, "W": 2.1, "a": 1.2}[kind]
        hole = (c, v+look["sill"], min(n, s-.5), F-look["sill"]-.55, kind == "a")
        w.wall(v, v+F, [hole], wall, a, b, depth=.2)
        w.window(hole, .18, cols=3 if kind == "W" else 2, rows=(.7,) if trim else (), frame=frame)
        if trim:
            (w.archivolt(hole, trim, .15, .07) if kind == "a" else w.surround(hole, trim, .14, .07, hood=look["hood"]))
        else:
            w.bar(c-hole[2]/2-.07, c+hole[2]/2+.07, hole[1]-.08, hole[1], 0, .11, shade(wall, .85))
        for e in (-1, 1) if look["shutter"] and kind != "a" else ():
            h = c+e*(hole[2]/2+.42)
            w.bar(h-.27, h+.27, hole[1], hole[1]+hole[3], .0, .1, look["shutter"])
            for y in np.arange(hole[1]+.2, hole[1]+hole[3]-.1, .22):
                w.bar(h-.21, h+.21, y, y+.05, .1, .12, shade(look["shutter"], .75), ends=False)
        return life(w, hole, look, rng) if side else None
    if kind == "e":
        d, e = min(.9, deep-.4), min(.75, s*.25)
        P = [np.array(w.at(u, 0, o))[[0, 2]] for u, o in ((a+.1, 0), (a+.1+e, d), (b-.1-e, d), (b-.1, 0))]
        front = np.array(w.at(c, 0, 30))[[0, 2]]
        w.wall(v, v+F, [], wall, a, a+.1)
        w.wall(v, v+F, [], wall, b-.1, b)
        for k, (p, q) in enumerate(zip(P, P[1:])):
            g = Wall(m, p, q, front)
            hole = (g.L/2, v+look["sill"], max(.5, g.L-(.7 if k == 1 else .4)), F-look["sill"]-.5, False)
            g.wall(v, v+F, [hole], wall, depth=.16)
            g.window(hole, .14, cols=2 if k == 1 else 1, rows=(.7,), frame=frame)
            g.bar(0, g.L, v-.06, v+.1, 0, .07, trim or shade(wall, 1.08), ends=False)
        for y, up in ((v, -1), (v+F, 1)):
            m.face([(p[0], y, p[1]) for p in P], shade(wall, .8), (0, up, 0))
        return
    if kind == "o":
        hole = (c, v+look["sill"], min(1.75, s-.7), F-look["sill"]-.65, False)
        w.wall(v, v+F, [hole], wall, a, b, depth=.2)
        w.window(hole, .18, cols=3, rows=(), frame=frame)
        if rng.random() < .55:
            w.quad(c-hole[2]/2, c+hole[2]/2, hole[1]+hole[3]*rng.choice((0, 0, .4)), hole[1]+hole[3], -.1, (178, 182, 172))
        x0, x1, y0, y1, t, k = c-hole[2]/2, c+hole[2]/2, hole[1], hole[1]+hole[3], .2, .22
        white = trim or (226, 220, 206)
        for u0, u1, v0, v1 in ((x0-t, x0, y0+k-t, y1-k+t), (x1, x1+t, y0+k-t, y1-k+t), (x0-t+k, x1+t-k, y0-t, y0), (x0-t+k, x1+t-k, y1, y1+t)):
            w.bar(u0, u1, v0, v1, 0, .14, white)
        for x, sx in ((x0, 1), (x1, -1)):
            for y, sy in ((y0, 1), (y1, -1)):
                w.prism([(x-sx*t, y+sy*(k-t)), (x+sx*(k-t), y-sy*t), (x+sx*k, y), (x, y+sy*k)], 0, .13, white)
        return
    if kind == "x":
        hole = (c, v+.95, s-.8, F-1.45, False)
        w.wall(v, v+F, [hole], wall, a, b, depth=.2)
        w.window(hole, .18, cols=3, rows=(), frame=frame)
        white, d = trim or (238, 234, 224), min(.42, deep-.4)
        w.bar(a+.25, b-.25, v+.02, v+.14, 0, d, white)
        w.bar(a+.25, b-.25, v+.88, v+.98, 0, d, white)
        w.quad(a+.3, b-.3, v+.14, v+.88, d-.12, shade(look["second"], .55))
        for e in (a+.25, b-.33):
            w.bar(e, e+.08, v+.14, v+.88, 0, d, white)
        n = max(3, round((s-.7)/.42))
        for j in range(n):                                   # scrolls: rings side by side, dots between
            u = a+.35+(s-.7)*(j+.5)/n
            w.prism([(u+.23*np.cos(t*np.pi/4), v+.51+.23*np.sin(t*np.pi/4)) for t in range(8)], d-.12, d-.04, white)
            w.quad(u-.09, u+.09, v+.42, v+.6, d-.03, shade(look["second"], .55))
            for y in (v+.18, v+.76):
                w.quad(u-.05, u+.05, y, y+.1, d-.05, white)
        return
    if kind == "f":
        hole = (c, v+.12, min(1.3, s-.4), F-.55, False)
        w.wall(v, v+F, [hole], wall, a, b, depth=.2)
        w.window(hole, .18, cols=2, rows=(.75,), frame=frame)
        if trim:
            w.surround(hole, trim, .14, .07, sill=False)
        return rail(w, c-hole[2]/2-.12, c+hole[2]/2+.12, v+.12, 0, .24, "bars", look["iron"])
    if kind == "s":
        hole = (c, v, s*.55, F, False)
        w.wall(v, v+F, [hole], wall, a, b, depth=.12)
        return w.window(hole, .1, cols=2, rows=(.33, .66), frame=frame, glass=look["glass"])
    if kind == "r":
        w.wall(v, v+F, [(c, v+.9, s, F-1.45, False)], wall, a, b, depth=.14)
        w.window((c, v+.9, s, F-1.45, False), .12, cols=3, rows=(), frame=frame, glass=look["glass"])
        return
    if kind == "c":
        w.quad(a, b, v, v+.7, -.02, shade(look["glass"], .75), mat=1)
        w.quad(a, b, v+.7, v+F, -.02, look["glass"], mat=2, light=m.pane())
        for e0, e1, y0, y1 in ((a-.03, a+.03, v, v+F), (a, b, v+.67, v+.73), (a, b, v+F-.05, v+F)):
            w.bar(e0, e1, y0, y1, -.02, .05, frame, ends=False, mat=1)
        return
    parapet = look["parapet"] or (shade(wall, 1.03) if look["rail"] == "solid" else look["iron"])
    if kind == "b":                                          # balcony door and window side by side, slab in front
        hs = [(c-s*.18, v+.12, min(.95, s*.27), F-.6, False), (c+s*.17, v+.95, min(1.3, s*.34), F-1.43, False)]
        w.wall(v, v+F, hs, wall, a, b, depth=.2)
        for h, n in zip(hs, (1, 2)):
            w.window(h, .18, cols=n, rows=(), frame=frame)
        d = min(look["reach"], deep-.4)
        if d > .5:
            w.bar(a+.12, b-.12, v-.14, v+.06, 0, d, shade(wall, .92))
            rail(w, a+.12, b-.12, v+.06, 0, d, look["rail"], parapet)
            if side and rng.random() < .16:
                awning(w, a+.2, b-.2, v+F-.2, rng.choice(AWNING), 1.1, stripe=(236, 234, 226) if rng.random() < .4 else None)
        return
    hole = (c, v+.08, s-(.36 if kind != "i" else .26), F-.3, False)                    # loggias
    w.wall(v, v+F, [hole], wall, a, b, depth=.12 if kind == "g" else 1.25, reveal=shade(wall, .82))
    u0, u1 = c-hole[2]/2, c+hole[2]/2
    if kind == "g":
        w.quad(u0, u1, v+.08, v+1., -.1, parapet if look["rail"] == "solid" else shade(wall, .9))
        w.window((c, v+1., hole[2], F-1.22, False), .1, cols=max(3, round(hole[2]/.8)), rows=(), frame=frame if rng.random() < .6 else rng.choice(((236, 234, 228), (96, 72, 52), (150, 154, 156))))
    else:
        w.window(hole, 1.25, cols=3 if kind != "i" else 1, rows=(.78,), frame=frame)
        rail(w, u0, u1, v+.08, -.03, .04, look["rail"], parapet)


def shops(m, w, G, lo, look, rng, base):
    """Street level: every shop its own width, window, board, blind or shutter."""
    if w.L < 1.6:
        return w.quad(0, w.L, lo-.5, G, 0, base)
    n = max(1, round(w.L/look["shop"]))
    s = w.L/n
    hs, step = [], look["step"]
    for k in range(n):
        hs.append(((k+.5)*s, lo+step, s-.5, G-lo-step-.95, False))
    w.wall(lo-.5, G, hs, base, depth=.25)
    for h in hs:
        u, v, wd, hh, _ = h
        r, a, b = rng.random(), u-wd/2, u+wd/2
        paint = rng.choice(SHOP)
        if r < .16 and look["mix"]:                          # shut for the day
            w.quad(a, b, v, v+hh, -.18, (176, 178, 176), mat=1)
            for y in np.arange(v+.16, v+hh, .16):
                w.bar(a, b, y, y+.03, -.18, -.15, (150, 152, 150), ends=False, mat=1)
        else:
            w.window((u, v, wd, hh, False), .22, cols=max(2, round(wd/1.1)), rows=(.8,), frame=look["shopframe"])
            e = rng.choice((a+.6, b-.6))
            w.bar(e+.3, e+.34, v+.9, v+1.3, -.14, -.08, (206, 206, 202), mat=1)
        w.bar(a-.1, b+.1, G-.85, G-.22, 0, .1, paint)        # board without a name
        w.bar(a-.1, b+.1, G-.26, G-.22, .1, .13, shade(paint, .8))
        if rng.random() < .28 and look["mix"]:
            awning(w, a, b, G-.9, rng.choice(AWNING), min(1.2, look["room"]), stripe=(236, 234, 226) if rng.random() < .4 else None)


def ground(m, w, plot, i, G, look, rng, side):
    lo, base, kind = min(plot.ground[i]), look["base"], look["ground"] if side else look["yard"]
    top = max(plot.ground[i])
    if kind == "shops":
        return shops(m, w, G, top+.02 if top-lo < .35 else lo+.1, look, rng, base)
    if kind == "glass":
        w.quad(0, w.L, lo-.5, top+.12, 0, base)
        n = max(1, round(w.L/1.7))
        for k in range(n):
            a, b = k*w.L/n, (k+1)*w.L/n
            w.quad(a, b, top+.12, G-.5, -.12, look["glass"], mat=2, light=m.pane())
            w.bar(a-.035, a+.035, top+.12, G-.5, -.12, .02, look["shopframe"], ends=False, mat=1)
        w.bar(0, w.L, top+.12, top+.2, -.12, .02, look["shopframe"], mat=1)
        w.bar(0, w.L, G-1.3, G-1.24, -.12, .02, look["shopframe"], mat=1)
        w.wall(G-.5, G, [], look["second"])
        return
    if kind == "blank" or w.L < 1.6:
        return w.wall(lo-.5, G, [], base)
    high = kind in ("tall", "arches")                        # masonry with windows the height of the storey
    n = max(1, round(w.L/(3.4 if high else 2.9)))
    s = w.L/n
    door = n//2 if side and w.L > 3 else -1
    if high:
        hs = [((k+.5)*s, top+(.5 if k != door else .08), min(1.7, s-.7), G-top-(1.5 if k != door else 1.08), kind == "arches") for k in range(n)]
        w.wall(lo-.5, G, hs, base, depth=.3)
        for y in np.arange(top+.6, G-.5, .62):               # joints of the stone courses
            for a, b in zip([0, *(h[0]+h[2]/2+.2 for h in hs)], [*(h[0]-h[2]/2-.2 for h in hs), w.L]):
                w.quad(a, b, y, y+.05, .012, shade(base, .78))
        for k, h in enumerate(hs):
            w.window(h, .28, cols=2, rows=(.35, .7), frame=look["frame"])
            if look["trim"]:
                w.archivolt(h, look["trim"], .2, .1) if h[4] else w.surround(h, look["trim"], .18, .1)
        return
    hs = [((k+.5)*s, top+(1.05 if k != door else .08), 1.25, 1.5 if k != door else 2.35, False) for k in range(n)]
    w.wall(lo-.5, G, hs, base, depth=.2)
    for k, h in enumerate(hs):
        if k == door:
            w.quad(h[0]-h[2]/2, h[0]+h[2]/2, h[1], h[1]+h[3], -.18, look["door"])
            w.bar(h[0]-.03, h[0]+.03, h[1], h[1]+h[3], -.18, -.13, shade(look["door"], .7))
            w.quad(h[0]-.4, h[0]-.12, h[1]+1.1, h[1]+2.1, -.16, look["glass"], mat=2, light=m.pane())
            w.quad(h[0]+.12, h[0]+.4, h[1]+1.1, h[1]+2.1, -.16, look["glass"], mat=2, light=m.pane())
            w.bar(h[0]-1., h[0]+1., h[1]+h[3]+.2, h[1]+h[3]+.3, 0, min(.9, look["room"]), shade(base, .85))
        else:
            w.window(h, .18, cols=2, rows=(), frame=look["frame"])
            for e in np.arange(h[0]-.55, h[0]+.6, .18) if rng.random() < .5 else ():
                w.bar(e-.01, e+.01, h[1], h[1]+h[3], .02, .04, look["iron"], ends=False)


def entrances(m, plot, room, lanes, look, rng):
    """Stair entrances on the longest wall away from the shops: glazed door, bell plate, canopy on two posts, steps, bench and bin."""
    L = [np.hypot(*(b-a)) for a, b in zip(plot.q, plot.q[1:]+plot.q[:1])]
    shops_ = look["ground"] not in ("windows", "tall", "arches", "blank")
    ok = [i for i in range(len(L)) if plot.free[i] and L[i] > 5 and room[i] > 3]
    if not ok:
        return
    i = max(ok, key=lambda i: L[i]*(1. if plot.lane[i] != shops_ else .45))
    w, n = plot.wall(m, plot.q, i), max(1, round(L[i]/17))
    paint = rng.choice(((196, 66, 52), (54, 96, 140), (70, 118, 84), (176, 180, 178), (206, 160, 70)))
    for k in range(n):
        u = w.L*(k+.5)/n
        y = plot.level(i, u/w.L)
        if lanes.distance(sh.Point(np.array(w.at(u, 0, 1.7))[[0, 2]])) < 2.6:
            continue
        w.bar(u-1.6, u+1.6, y-.6, y+.3, 0, 1.5, (176, 170, 158))
        for j in range(2):
            w.bar(u-1.6, u+1.6, y-.6, y+.2-.1*j, 1.5+.32*j, 1.82+.32*j, (164, 158, 146))
        w.bar(u-1.15, u+1.15, y+.3, y+2.95, 0, .16, shade(look["base"], .8))
        w.quad(u-1., u+1., y+.34, y+2.75, .17, (62, 78, 86), mat=2, light=m.pane())
        for e in (-1., -.03, .94):
            w.bar(u+e, u+e+.06, y+.34, y+2.75, .17, .22, look["door"])
        for v in (.34, 2.2, 2.7):
            w.bar(u-1., u+1., y+v, y+v+.06, .17, .22, look["door"], ends=False)
        w.bar(u+1.2, u+1.42, y+1.35, y+1.85, 0, .04, METAL, mat=1)
        for a in range(4):
            w.bar(u+1.24, u+1.38, y+1.42+a*.1, y+1.48+a*.1, .04, .05, (236, 232, 214), ends=False)
        w.bar(u-1.75, u+1.75, y+2.95, y+3.1, 0, 1.75, paint)
        w.bar(u-1.7, u+1.7, y+2.86, y+2.95, .05, 1.7, (214, 212, 206))
        w.bar(u-.2, u+.2, y+2.8, y+2.86, .7, 1.1, (244, 240, 220), light=m.pane())
        for e in (-1.5, 1.42):
            w.bar(u+e, u+e+.08, y+.3, y+2.86, 1.38, 1.46, paint, mat=1)
            w.bar(u+e, u+e+.05, y+1.15, y+1.2, .1, 1.4, paint, mat=1)
        if u+4.2 < w.L:
            w.bar(u+2.2, u+3.9, y+.36, y+.43, .25, .7, (126, 84, 50))
            w.bar(u+2.2, u+3.9, y+.55, y+.85, .2, .25, (126, 84, 50))
            for e in (2.35, 3.65):
                w.bar(u+e, u+e+.1, y-.5, y+.36, .28, .66, (150, 146, 138))
        if u > 3.2:
            w.bar(u-2.6, u-2.2, y-.4, y+.75, .2, .55, (70, 104, 78))


def mansard(m, q, free, top, look, rng):
    """Steep slate storey with dormers behind the cornice."""
    slate, inner = look["slate"], offset(q, -1.25)
    ws, wi = list(walls(m, q)), sh.Polygon(inner)
    for w in ws:
        if w.L < .3:
            continue
        a, b = w.at(0, top+.3), w.at(w.L, top+.3)
        pa, pb = (min(wi.exterior.coords, key=lambda p: (p[0]-c[0])**2+(p[1]-c[2])**2) for c in (a, b))
        m.face([a, b, (pb[0], top+2.9, pb[1]), (pa[0], top+2.9, pa[1])], slate, (w.n[0], .5, w.n[1]))
        w.bar(-.1, w.L+.1, top, top+.32, -.3, .35, look["trim"] or shade(look["wall"], 1.1))
        n = int((w.L-2)/3.2)
        for k in range(n):
            u = 1+(k+.5)*(w.L-2)/n
            w.bar(u-.75, u+.75, top+.3, top+2.2, -1.25, -.15, look["wall"])
            w.window((u, top+.55, 1.1, 1.45, False), .0, d=-.12, cols=2, rows=(), frame=look["frame"])
            w.bar(u-.9, u+.9, top+2.2, top+2.34, -1.25, 0, slate)
    slab(m, inner, top+2.8, top+2.92, GRAVEL)


def rounded(q, x, z, r, n=1):
    """The corner nearest to x, z as facets of a circle"""
    k = min(range(len(q)), key=lambda i: np.hypot(q[i][0]-x, q[i][1]-z))
    c, a, b = (np.array(q[(k+d) % len(q)], float) for d in (0, -1, 1))
    ua, ub = (a-c)/np.hypot(*(a-c)), (b-c)/np.hypot(*(b-c))
    P = [c+ua*r, c+ub*r]
    mid = P[0]+P[1]-c
    arc = [mid+((P[0]-mid)*np.sin((1-t)*np.pi/2)+(P[1]-mid)*np.sin(t*np.pi/2)) for t in np.linspace(0, 1, n+1)]
    return [*q[:k], *(tuple(map(float, p)) for p in arc), *q[k+1:]]


def turret(m, q, top, look, x, z, r):
    """Lantern storey with a dome over a round corner."""
    c = np.array(sh.get_coordinates(sh.shortest_line(sh.Polygon(q).buffer(-r*.92), sh.Point(x, z)))[0])
    ring8 = lambda k, y: [(c[0]+k*np.cos(a), y, c[1]+k*np.sin(a)) for a in (np.arange(8)+.5)*np.pi/4]
    R, H = r*.72, 5.2
    low = ring8(R, top)
    for a, b in zip(low, low[1:]+low[:1]):
        w = Wall(m, np.array(a)[[0, 2]], np.array(b)[[0, 2]], np.add(a, b)[[0, 2]]-c)
        hole = (w.L/2, top+3., min(1.1, w.L-.6), 1.6, False)
        w.wall(top-.1, top+H, [hole], look["wall"], depth=.16)
        w.window(hole, .14, cols=2, rows=(), frame=look["frame"])
        w.bar(-.08, w.L+.08, top+H-.1, top+H+.15, -.2, .25, look["trim"] or shade(look["wall"], 1.08))
    rings = [ring8(R*1.04*np.cos(t), top+H+.15+R*.6*np.sin(t)) for t in np.linspace(0, np.pi*.46, 5)]
    for lo, hi in zip(rings, rings[1:]):
        for i in range(8):
            j = (i+1) % 8
            n = (lo[i][0]+lo[j][0]-2*c[0], r, lo[i][2]+lo[j][2]-2*c[1])
            m.face([lo[i], lo[j], hi[j], hi[i]], (74, 72, 76), n)
    for i in range(1, 7):
        m.face([rings[-1][0], rings[-1][i], rings[-1][i+1]], (74, 72, 76), (0, 1, 0))


def build(way, spec, near, lanes):
    q0, rng = ring(way), random.Random(way)
    m = Building(q0)
    q0, extra = bazaar.clear(q0)
    base, rest, pieces = float(np.mean(bazaar.terrain(q0))), sh.Polygon(q0), []
    for p in spec.get("parts", ({},)):
        side, rest = bazaar.halve(rest, p["cut"]) if "cut" in p else (rest, None)
        pieces.append(({**spec, **p}, side))
    for i, (s, p) in enumerate(pieces):
        others = [near, *(o for j, (_, o) in enumerate(pieces) if j != i)]
        q = list(p.exterior.coords)[:-1]
        if "round" in s:
            q, s = rounded(q, *s["round"], 3), {**s, "turret": s["round"]}
        if "chamfer" in s:
            q = rounded(q, *s["chamfer"])
        block(m, s, Plot(q, sh.union_all(others), lanes, base, spec.get("street", 13.)), sh.union_all(others), rng, extra, lanes)
    m.write(spec.get("name", f"osm_{way}_Skopje"), spec.get("title", "Скопје"), noSkirt=True, **extra)


def block(m, spec, plot, near, rng, extra, lanes):
    q, n, floors = plot.q, len(plot.q), spec["floors"]
    wall = col(spec["wall"])
    frames = dict(white=(236, 236, 232), dark=(62, 66, 70), wood=(104, 70, 44), steel=(150, 154, 156))
    look = dict(wall=wall, second=col(spec.get("second"), shade(wall, .8)), base=col(spec.get("base"), shade(wall, .82)), trim=col(spec.get("trim")), pilaster=col(spec.get("pilaster")),
                frame=frames[spec.get("frame", "white")], shopframe=frames[spec.get("shopframe", "dark")], iron=col(spec.get("iron"), (58, 60, 62)),
                glass=col(spec.get("tint"), (44, 62, 76)), rail=spec.get("rail", "solid"), parapet=col(spec.get("parapet")), reach=spec.get("reach", 1.2),
                sill=spec.get("sill", .92), hood=spec.get("hood"), cool=spec.get("cool", True), shop=spec.get("shop", rng.uniform(3.4, 4.6)), mix=spec.get("mix", True),
                step=spec.get("step", .12), ground=spec.get("ground", "shops"), yard=spec.get("yard", "windows"), door=(96, 66, 46) if rng.random() < .5 else (70, 76, 82),
                shutter=col(spec.get("shutter")), slate=col(spec.get("slate"), (84, 82, 84)))
    room = []
    for i, (a, b) in enumerate(zip(q, q[1:]+q[:1])):
        o = np.array([b[1]-a[1], a[0]-b[0]])/max(np.hypot(*(b-a)), .01)
        room.append(near.distance(sh.LineString([a+(b-a)*.1+o*.6, a+(b-a)*.9+o*.6]))+.6)
    G = max(0, max(max(g) for g, l in zip(plot.ground, plot.lane) if l))+spec.get("G", 3.9)
    F, jut = spec.get("F", 2.95), spec.get("jut", 0.)
    out = [min(jut, max(0., room[i]-1.6)) if plot.lane[i] else 0. for i in range(n)]
    q2 = grow(q, out) if jut else q
    low = q
    if look["ground"] == "columns":                          # the street level steps back behind columns
        low = grow(q, [-2.4 if l else 0. for l in plot.lane])
        extra["walls"] = [[round(float(c), 3) for c in p] for p in low]
        under(m, low, q, G-.02, shade(wall, .9))
        for i in range(n):
            w = plot.wall(m, q, i)
            if plot.lane[i]:
                k = max(1, round(w.L/4.4))
                for j in range(k+1):
                    u = min(max(j*w.L/k, .3), w.L-.3)
                    w.bar(u-.26, u+.26, min(plot.ground[i])-.4, G, -.55, -.03, look["base"])
    for i in range(n):
        w = plot.wall(m, low, i)
        if w.L < .05:
            continue
        look["room"] = room[i]*.4
        if plot.free[i]:
            kind = look["ground"]
            if kind == "columns":
                look["ground"] = "shops"
            ground(m, w, plot, i, G, look, rng, plot.lane[i])
            look["ground"] = kind
        else:
            w.quad(0, w.L, min(plot.ground[i])-.5, G, 0, shade(wall, .9))
    if jut:
        under(m, q, q2, G, shade(wall, .8))
    top = G+floors*F
    party = shade(wall, .92) if rng.random() < .6 else COL["brick"]
    longest = max(plot.wall(m, q2, i).L for i in range(n))
    party, attic = col(spec.get("party"), party), spec.get("attic", 0)
    top += attic
    whole, faces = spec, {min(range(n), key=lambda i: sh.LineString([q2[i], q2[(i+1) % n]]).distance(sh.Point(f["at"]))): f for f in spec.get("faces", ())}
    for i in range(n):
        w = plot.wall(m, q2, i)
        spec = {**whole, **faces.get(i, {})}
        if w.L < .05:
            continue
        if not plot.free[i]:
            w.quad(0, w.L, G, top, 0, party)
            continue
        side = plot.lane[i]
        kinds = spec["bays"] if side and (w.L > 5 or isinstance(spec["bays"], str)) else spec.get("back", "wnw")
        if "short" in spec and w.L < .7*longest:
            kinds = spec["short"]
        kinds = [layout(k, w.L) for k in (kinds if isinstance(kinds, list) else [kinds]*max(1, floors))]
        cells = kinds[-1]
        for f in range(floors):
            v, cells = G+f*F, kinds[f]
            for j, (kind, a, b) in enumerate(cells):
                if kind == "l" and rng.random() < spec.get("closed", .3):
                    kind = "g"
                if f == 0 and kind == "b" and jut and side:
                    kind = "W"
                look2 = {**look, "wall": look["second"]} if spec.get("check") and (f+j) % 2 or spec.get("stripe") and kind in spec["stripe"] else look
                bay(m, w, kind, a, b, v, F, look2, rng, room[i]-out[i], side or spec.get("lived"))
            if spec.get("band"):
                w.bar(0, w.L, v-.16, v+.1, 0, .1, col(spec["band"]), ends=False)
        if attic:
            hs = [((a+b)/2, top-attic+.35, 1., attic-1., False) for k, a, b in cells if k not in "np"]
            w.wall(top-attic, top, hs, wall, depth=.2)
            for h in hs:
                w.window(h, .18, cols=2, rows=(), frame=look["frame"])
        for f, a, b, kind in spec.get("gallery", ()) if side and w.L > 5 else ():
            a, b, v = a*w.L, b*w.L, G+f*F
            w.bar(a, b, v-.16, v+.06, 0, 1.1, shade(wall, .9))
            rail(w, a, b, v+.06, 0, 1.1, kind, look["parapet"] or (wall if kind == "solid" else look["iron"]))
        if spec.get("grid"):
            g = col(spec["grid"])
            for u in [0, *(b for _, _, b in cells)]:
                u = min(max(u, .14), w.L-.14)
                w.bar(u-.14, u+.14, G, top, 0, .09, g, ends=False)
            for f in range(floors+1):
                w.bar(0, w.L, G+f*F-.18, G+f*F+.08, 0, .09, g, ends=False)
        if side:
            w.bar(-.02, w.L+.02, G-.2, G+.06, 0, .14, look["second"])
        if spec.get("step"):
            w.bar(0, w.L, top, top+spec["step"], -.35, .06, wall)
            w.bar(-.08, w.L+.08, top+spec["step"], top+spec["step"]+.12, -.4, .16, look["trim"] or shade(wall, 1.05))
        arcs = [(.5, w.L*spec["gable"])] if spec.get("gable") else spec.get("crest", ()) if w.L > 5 else ()
        for at, wide in arcs if side else ():
            c, r, white = at*w.L, wide/2, look["trim"] or shade(wall, 1.1)
            arc = [(c+r*np.cos(t), top+.15+(.35+r*.38)*np.sin(t)) for t in np.linspace(0, np.pi, 13)]
            w.prism([(c+r, top-.2), *arc, (c-r, top-.2)], -.35, .12, wall)
            for (u0, y0), (u1, y1) in zip(arc, arc[1:]):
                k = 1+.22/r
                m.face([w.at(u0, y0, -.35), w.at(u1, y1, -.35), w.at(u1, top-.2, -.35), w.at(u0, top-.2, -.35)], shade(wall, .85), (-w.n[0], 0, -w.n[1]))
                w.prism([(u0, y0), (c+(u0-c)*k, y0+.2), (c+(u1-c)*k, y1+.2), (u1, y1)], -.35, .24, white)
        for u in np.arange(.35, w.L, 13.) if spec.get("lived") and w.L > 4 else ():
            w.bar(u-.05, u+.05, min(plot.ground[i])-.1, top, .0, .1, (172, 174, 172), ends=False, mat=1)
        if look["trim"]:
            w.cornice(top-.3, [(.14, .1), (.16, .26), (.1, .4)], look["trim"])
    spec = whole
    ringed, kind = [tuple(c) for c in q2], spec.get("roof", "flat")
    if kind == "tile":
        bazaar.roof(m, q2, plot.free, top, shade(rng.choice(((186, 92, 62), (172, 84, 56), (160, 78, 54))), rng.uniform(.94, 1.06)), rng, wood=(96, 70, 48), wall=party, over=spec.get("eaves", .55))
        edge, inside = sh.Polygon(q2).exterior, sh.Polygon(q2).buffer(-1.2)
        for _ in range(spec.get("flue", 0)*(not inside.is_empty)):
            x0, z0, x1, z1 = inside.bounds
            x, z = next((p for p in ((rng.uniform(x0, x1), rng.uniform(z0, z1)) for _ in range(30)) if inside.contains(sh.Point(p))), inside.representative_point().coords[0])
            h = min(3.6, bazaar.SLOPE*edge.distance(sh.Point(x, z)))+1.
            m.block(x, top-.2, z, .55, h, .5, COL["brick"])
            m.block(x, top-.2+h, z, .72, .1, .66, shade(wall, .8))
            for d in (-.13, .13):
                m.turned(x+d, z, [(.09, top-.1+h), (.08, top+.15+h)], (150, 80, 56), n=7)
    elif kind == "mansard":
        mansard(m, ringed, plot.free, top, look, rng)
    elif kind == "set" and sh.Polygon(q2).buffer(-2.4).area > 30:
        flat_roof(m, ringed, top, random.Random(1), wall)
        q3 = offset(ringed, -2.2)
        for w in walls(m, q3):
            for b, u0, u1 in layout("W", w.L):
                bay(m, w, "W" if w.L > 2.4 else "n", u0, u1, top, F, {**look, "wall": look["second"], "sill": .3}, rng, 0, False)
            w.bar(-.5, w.L+.5, top+F, top+F+.2, -.3, .7, (192, 192, 188))
        slab(m, q3, top+F, top+F+.18, GRAVEL)
    else:
        flat_roof(m, ringed, top, rng, wall)
    if spec.get("lived"):
        entrances(m, plot, room, lanes, look, rng)
        if kind in ("flat", "set"):
            p = sh.Polygon(q2).buffer(0 if kind == "flat" else -2.2)
            plant(m, p, top+(.03 if kind == "flat" else F+.18), rng, int(p.area/45), wall)
    if "turret" in spec:
        turret(m, ringed, top, look, *spec["turret"])


def town(only=()):
    import geo
    specs = {int(k): v for k, v in json.loads((ROOT / "tools/centar_town.json").read_text(encoding="utf-8")).items()}
    rows = json.loads((ROOT / "data/osm/buildings.json").read_text(encoding="utf-8"))["elements"]
    P = {e["id"]: sh.Polygon([geo.project(p["lat"], p["lon"]) for p in e["geometry"]]).buffer(0) for e in rows if len(e.get("geometry", ())) > 3}
    box = sh.box(-250, -1150, 1750, 1100)
    P = {k: p for k, p in P.items() if p.intersects(box)}
    roads = json.loads((ROOT / "data/osm/roads.json").read_text(encoding="utf-8"))["elements"]
    R = [sh.LineString([geo.project(p["lat"], p["lon"]) for p in e["geometry"]]) for e in roads if len(e.get("geometry", ())) > 1]
    keys, rt = list(P), sh.STRtree(R)
    tree = sh.STRtree([P[k] for k in keys])
    for way, spec in specs.items():
        if only and way not in only:
            continue
        zone = P[way].buffer(25)
        near = sh.union_all([P[keys[i]] for i in tree.query(zone) if keys[i] != way] or [sh.Point(1e6, 1e6)])
        lanes = sh.union_all([R[i] for i in rt.query(zone)] or [sh.Point(1e6, 1e6)])
        build(way, spec, near, lanes)


if __name__ == "__main__":
    import sys
    ways = [int(a) for a in sys.argv[1:] if a.isdigit()]
    sys.argv = [a for a in sys.argv if not a.isdigit()]
    river.BUILD = {"town": lambda: town(ways)}
    river.main()
