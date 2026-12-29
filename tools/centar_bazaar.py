"""Houses and shops of the Old Bazaar, each on its own outline: timber and iron shop fronts, storeys that lean out over the
lane on beams, clay tiles, blind walls towards the neighbours.

    python tools/centar_bazaar.py [osm id ...] [--world data/cache/world]

The list of buildings is tools/centar_bazaar.json: {"osm id": {"name": asset folder, "kind": shop|house|han, "floors": n, ...}};
what a photo shows of a house stands there (wall, wood, front, jetty, balcony, base, canvas, stripe, flue, worn, pediment), the
rest is drawn by lot from the lane. An outline with several houses lists them in "row", from the end nearest to "from": [x, z];
"w" is the share of the length each one takes. An angled outline lists "wings" instead: each has its own "from" and "row" and takes
what lies right of its "cut" line, seen from the first point; the last wing takes the rest. "behind" gives other colours to the
sides that face "to". Front "plain" has barred windows between the doors, no shops.
"""
import json
import math
import random

import numpy as np
import shapely as sh
import shapely.affinity
from shapely.ops import nearest_points

import centar_river as river
from centar_buildings import ROOT, ring
from centar_facade import Building, Wall
from centar_gtc import awning

PLASTER = ((240, 234, 220), (238, 236, 230), (226, 198, 138), (216, 178, 112), (214, 160, 104), (206, 214, 194), (232, 220, 190), (196, 176, 150))
WOOD = ((66, 44, 30), (84, 54, 34), (52, 38, 30), (104, 62, 40), (96, 38, 30), (48, 58, 50))
TILE = ((176, 92, 62), (160, 80, 56), (186, 104, 70), (148, 84, 64), (170, 98, 74))
STONE, BRICK, IRON, TIN = (166, 158, 142), (158, 92, 70), (34, 34, 36), (150, 156, 160)
CANVAS = ((236, 230, 214), (226, 220, 200), (168, 36, 40), (120, 30, 36), (52, 78, 66), (196, 168, 120))
BOARD = ((58, 40, 30), (110, 30, 30), (34, 58, 74), (40, 66, 50), (226, 220, 204), (30, 30, 32), (184, 142, 60))
GOODS = ((172, 110, 60), (198, 144, 84), (120, 70, 44), (178, 40, 44), (212, 176, 60), (60, 84, 130), (228, 220, 206), (74, 110, 84))
SHAPE = (1., .8, .95, .7, 1., .85, .75, 1., .8)              # outline of a patch of bare brick
STEP, SLOPE = .62, .44                                       # length of a course of tiles, pitch of the roofs


def shade(c, k):
    return tuple(int(min(255, max(0, v*k))) for v in c)


def terrain(pts):
    return np.asarray(river.W.th_v(*np.array(pts, float).reshape(-1, 2).T), float)


def level(x, z):
    """Street level: the terrain or the roof slab over the boulevard, with the strip between its two carriageways."""
    y = float(river.W.th(x, z))
    for u in river.W.underpass:
        line = sh.LineString(u["pts"])
        if line.distance(sh.Point(x, z)) < u["hw"]+1.1:
            y = max(y, float(np.interp(line.project(sh.Point(x, z)), np.r_[0, np.cumsum(np.hypot(*np.diff(u["pts"], axis=0).T))], u["roof"])))
    return y


class Plot:
    """The outline of a house, which of its walls stand free and how high the ground is along them."""

    def __init__(self, q, near, lanes, base, reach=6.5):
        p = sh.Polygon(q).simplify(.12)
        self.q = q = [np.array(c) for c in sh.geometry.polygon.orient(p, 1).exterior.coords[:-1]]
        self.base = base
        self.free, self.lane, self.ground = [], [], []
        for a, b in zip(q, q[1:]+q[:1]):
            L = np.hypot(*(b-a))
            t = (b-a)/L
            n = np.array([t[1], -t[0]])
            s = [a+(b-a)*k for k in (.15, .5, .85)]
            self.free.append(sum(near.distance(sh.Point(c+n*.7)) > .05 for c in s) >= 2)
            c = (a+b)/2
            self.lane.append(self.free[-1] and L > 1.9 and near.distance(sh.Point(c+n*2.2)) > .4 and lanes.distance(sh.Point(c+n*2)) < reach)
            self.ground.append([level(*(a+(b-a)*k+n*.5))-self.base for k in np.linspace(0, 1, 5)])
        if not any(self.free):
            self.free = [True]*len(q)
        if not any(self.lane):
            i = max((i for i in range(len(q)) if self.free[i]), key=lambda i: np.hypot(*(q[(i+1) % len(q)]-q[i])))
            self.lane[i] = True

    def level(self, i, k):
        g = self.ground[i]
        return float(np.interp(min(max(k, 0), 1)*4, range(5), g))

    def wall(self, m, q, i):
        a, b = q[i], q[(i+1) % len(q)]
        return Wall(m, a, b, (a+b)/2+np.array([b[1]-a[1], a[0]-b[0]]))


def grow(q, d):
    """The outline with every side pushed out by its own distance; keeps the number of corners."""
    out, n = [], len(q)
    for i in range(n):
        a, b, c = q[i-1], q[i], q[(i+1) % n]
        t0, t1 = (b-a)/np.hypot(*(b-a)), (c-b)/np.hypot(*(c-b))
        n0, n1 = np.array([t0[1], -t0[0]]), np.array([t1[1], -t1[0]])
        cross = t0[0]*t1[1]-t0[1]*t1[0]
        if abs(cross) < .3:
            out.append(b+(n0+n1)/2*(d[i-1]+d[i])/2)
        else:
            s = float((n1*d[i]-n0*d[i-1])@t1)                # meet of the two pushed lines
            k = ((n1*d[i]-n0*d[i-1])[0]*t1[1]-(n1*d[i]-n0*d[i-1])[1]*t1[0])/cross
            out.append(b+n0*d[i-1]+t0*k if abs(k) < 3 else b+n0*d[i-1]+t1*s)
    return out


def under(m, inner, outer, y, col):
    """The underside between two outlines."""
    gap = sh.Polygon(outer).buffer(0).difference(sh.Polygon(inner).buffer(.0))
    for g in sh.get_parts(gap):
        if g.geom_type == "Polygon" and g.area > .01:
            for t in sh.constrained_delaunay_triangles(g).geoms:
                m.face([(x, y, z) for x, z in t.exterior.coords[:3]], col, (0, -1, 0))


def roof(m, q, free, y, col, rng, slope=SLOPE, over=.5, wood=WOOD[0], wall=None, cap=3.6):
    """Clay tiles over any outline: they climb from the free sides, neighbours' sides end in a gable. Courses overlap by a
    lip, rows of cover tiles run up every side."""
    n = len(q)
    e = grow(q, [over if f else 0. for f in free])
    P = sh.Polygon(e).buffer(0)
    if P.geom_type != "Polygon":
        P = max(P.geoms, key=lambda g: g.area)
    eaves = [sh.LineString([e[i], e[(i+1) % n]]) for i in range(n) if free[i]]
    E = sh.union_all(eaves)
    x0, z0, x1, z1 = P.bounds
    gx, gz = np.meshgrid(np.arange(x0, x1, .4), np.arange(z0, z1, .4))
    pts = sh.points(gx.ravel(), gz.ravel())
    inside = pts[sh.contains(P, pts)]
    far = float(sh.distance(E, inside).max()) if len(inside) else 1.
    slope = min(slope, cap/far)
    step, k, d = max(STEP, far/16), 0, 0.
    up = lambda x, z: y+slope*E.distance(sh.Point(x, z))
    while d < far:
        course = P.intersection(E.buffer(d+step, quad_segs=4)).difference(E.buffer(d, quad_segs=4)) if d else P.intersection(E.buffer(step, quad_segs=4))
        tint = shade(col, rng.uniform(.9, 1.08))
        for g in sh.get_parts(course):
            if g.geom_type != "Polygon" or g.area < .01:
                continue
            for t in sh.constrained_delaunay_triangles(g).geoms:
                c = [(x, up(x, z), z) for x, z in t.exterior.coords[:3]]
                if t.area > .002:
                    m.face(c, tint, (0, 1, 0))
        d += step
        k += 1
    for i in range(n):                                       # cover tiles, eaves board and rafters
        if not free[i]:
            continue
        a, b = e[i], e[(i+1) % n]
        L = np.hypot(*(b-a))
        if L < .5:
            continue
        t = (b-a)/L
        inn = np.array([-t[1], t[0]])
        others = sh.union_all([g for g in eaves if g.distance(sh.Point((a+b)/2)) > .02] or [sh.Point(1e6, 1e6)])
        rows = max(1, int(L/.34))
        S = np.arange(0, far+.31, .3)
        G = a+t*((np.arange(rows)+.5)*L/rows)[:, None, None]+inn*S[None, :, None]
        g = sh.points(G)
        good = (sh.distance(others, g) >= S-.05) & sh.contains(P.buffer(.02), g)
        for r in range(rows):
            stop = int(np.argmin(good[r])) if not good[r].all() else len(S)
            if stop < 2:
                continue
            run, c = S[stop-1], shade(col, rng.uniform(.82, 1.12))
            f, h = G[r, 0]-inn*.05, G[r, 0]+inn*run
            y0, y1 = y+.0-slope*.05, y+slope*run
            for s in (-1, 1):
                m.face([((f+t*s*.085)[0], y0+.004, (f+t*s*.085)[1]), (f[0], y0+.085, f[1]), (h[0], y1+.085, h[1]),
                        ((h+t*s*.085)[0], y1+.004, (h+t*s*.085)[1])], c, (t[0]*s, .8, t[1]*s))
            m.face([((f-t*.085)[0], y0, (f-t*.085)[1]), (f[0], y0+.085, f[1]), ((f+t*.085)[0], y0, (f+t*.085)[1])], shade(c, .7), (-inn[0], 0, -inn[1]))
        w = Wall(m, a, b, (a+b)/2-inn)
        w.bar(0, L, y-.12, y+.0, -.04, .0, wood)
        if over > .3:
            for r in range(max(1, int(L/.62))):
                u = (r+.5)*L/max(1, int(L/.62))
                w.bar(u-.045, u+.045, y-.13, y-.02, -over, -.05, wood)
    under(m, q, e, y-.02, shade(wood, 1.25))
    if wall:                                                 # gables over the walls shared with neighbours
        for i in range(n):
            a, b = q[i], q[(i+1) % n]
            w, L = Wall(m, a, b, (a+b)/2+np.array([b[1]-a[1], a[0]-b[0]])), float(np.hypot(*(b-a)))
            if free[i]:
                w.quad(0, L, y-.02, y+slope*over*.8, 0, wall)
                continue
            us = np.linspace(0, L, max(2, math.ceil(L/1.2))+1)
            hs = [up(*(a+(b-a)*u/L)) for u in us]
            for u0, u1, h0, h1 in zip(us, us[1:], hs, hs[1:]):
                m.face([w.at(u0, y-.02), w.at(u1, y-.02), w.at(u1, h1+.05), w.at(u0, h0+.05)], wall, (w.n[0], 0, w.n[1]))
    return lambda x, z: y+slope*E.distance(sh.Point(x, z)), P


def shutters(w, h, col, d=0.):
    """Two leaves of planks folded open beside a window."""
    for s in (-1, 1):
        u = h[0]+s*h[2]*.76
        w.bar(u-h[2]*.23, u+h[2]*.23, h[1], h[1]+h[3], d+.02, d+.07, col)
        for v in (h[1]+h[3]*.15, h[1]+h[3]*.82):
            w.bar(u-h[2]*.2, u+h[2]*.2, v, v+.09, d+.07, d+.1, shade(col, .75), ends=False)


def goods(w, u0, u1, v, rng, kind):
    """What hangs and stands in front of an open shop."""
    if kind == "slippers":
        for u in np.arange(u0+.15, u1-.1, .24):
            for k in range(rng.randint(2, 4)):
                c = rng.choice(GOODS[:3])
                w.bar(u-.05, u+.05, v-.3-k*.27, v-.08-k*.27, .3, .4, c)
    elif kind == "cloth":
        for u in np.arange(u0+.3, u1-.2, .5):
            c = rng.choice(GOODS[3:])
            w.bar(u-.19, u+.19, v-rng.uniform(.9, 1.3), v-.1, .28, .33, c)
            w.bar(u-.19, u+.19, v-.55, v-.47, .33, .34, shade(c, .6), ends=False)
    elif kind == "copper":
        for u in np.arange(u0+.25, u1-.1, .42):
            x, _, z = w.at(u, 0, .34)
            y = v-rng.uniform(.35, .7)
            w.m.turned(x, z, [(.05, y), (.13, y+.05), (.15, y+.14), (.06, y+.26), (.09, y+.32)], (176, 112, 62), n=7, mat=1)


def front(m, w, plot, i, G, look, rng):
    """Ground floor on a lane: bays of shops with a stone sill, each in its own trade."""
    wall, wood = look["wall"], look["wood"]
    lo = min(plot.ground[i])-.5
    if look["front"] == "plain":                             # an inn: barred windows between doors, no shops
        n = max(1, round(w.L/2.6))
        g = [plot.level(i, (k+.5)/n) for k in range(n)]
        hs = [((k+.5)*w.L/n, g[k]+(.12 if k % 4 == 1 else 1.), 1., G-g[k]-.75-(0 if k % 4 == 1 else .88), False) for k in range(n)] if w.L > 1.8 else []
        w.wall(lo, G, hs, wall, depth=.24)
        for k, h in enumerate(hs):
            w.surround(h, look["trim"] or wall, .11, .05, sill=k % 4 != 1)
            w.window(h, .2, rows=(.7,), frame=wood)
            if k % 4 == 1:
                w.quad(h[0]-.42, h[0]+.42, h[1]+.08, h[1]+h[3]*.62, -.15, shade(wood, 1.15))
                w.bar(h[0]-.6, h[0]+.6, lo, h[1], 0, .32, STONE)
            else:
                for x in np.arange(h[0]-.36, h[0]+.4, .18):
                    w.bar(x-.01, x+.01, h[1], h[1]+h[3], .0, .02, IRON, ends=False)
        return
    n = max(1, round(w.L/look.get("bay", 3.5)))
    s = w.L/n
    if s < 1.9:
        w.wall(lo, G, [], wall)
        return
    hs, fill = [], []
    for k in range(n):
        u, e = (k+.5)*s, .16 if s < 3 else .24
        g = max(plot.level(i, k/n), plot.level(i, (k+1)/n))
        door = min(.95, s*.34)
        a, b = k*s+e, (k+1)*s-e
        if rng.random() < .5:
            d0, d1, s0, s1 = a, a+door, a+door+.1, b
        else:
            d0, d1, s0, s1 = b-door, b, a, b-door-.1
        sill = g+look.get("sill", rng.choice((.45, .6, .75)))
        top = max(min(G-.42, g+2.75), g+2.15)
        hs += [((d0+d1)/2, g+.12, d1-d0, top-g-.12, False), ((s0+s1)/2, sill, s1-s0, top-sill, False)]
        fill.append((u, a, b, g, top))
    w.wall(lo, G, hs, look["base"] or wall, depth=.26)
    w.bar(0, w.L, lo, min(plot.ground[i])+.1, 0, .05, STONE)
    trade = look.get("front") or rng.choice(("timber", "timber", "shutter", "iron", "kepenci", "timber"))
    for k, (u, a, b, g, top) in enumerate(fill):
        door, shop = hs[2*k], hs[2*k+1]
        kind = trade if rng.random() < .7 else rng.choice(("timber", "shutter", "iron"))
        frame = wood if kind != "iron" else rng.choice((TIN, (232, 232, 228), IRON))
        w.bar(door[0]-door[2]/2-.05, door[0]+door[2]/2+.05, lo, g+.12, 0, .3, STONE)   # doorstep
        w.window(door, .2, cols=1, rows=(.36, .82), frame=frame)
        w.quad(door[0]-door[2]/2+.09, door[0]+door[2]/2-.09, door[1]+.09, door[1]+door[3]*.34, -.15, shade(frame, 1.15))
        if kind == "shutter":
            w.quad(shop[0]-shop[2]/2, shop[0]+shop[2]/2, shop[1], shop[1]+shop[3], -.14, TIN)
            for v in np.arange(shop[1]+.05, shop[1]+shop[3]-.05, .16):
                w.bar(shop[0]-shop[2]/2, shop[0]+shop[2]/2, v, v+.07, -.14, -.115, shade(TIN, .84), ends=False)
            w.bar(shop[0]-shop[2]/2, shop[0]+shop[2]/2, shop[1]+shop[3]-.24, shop[1]+shop[3], -.14, .04, shade(TIN, .9))
        elif kind == "kepenci":                              # the old way: the lower leaf is the counter, the upper one the roof
            w.window(shop, .24, cols=3, rows=(.5,), frame=wood)
            p, r = shop[0]-shop[2]/2, shop[0]+shop[2]/2
            w.bar(p, r, shop[1]-.07, shop[1], -.05, .55, shade(wood, 1.2))
            for v in (p+.1, r-.16):
                w.prism([(v, shop[1]-.5), (v+.06, shop[1]-.5), (v+.06, shop[1]-.07), (v, shop[1]-.07)], 0, .4, wood)
            T = shop[1]+shop[3]
            for y, up in (0, -1), (.05, 1):
                m.face([w.at(p, T+y, .02), w.at(r, T+y, .02), w.at(r, T+.28+y, .75), w.at(p, T+.28+y, .75)], shade(wood, 1.1), (0, up, 0))
            for x in np.arange(p+.2, r-.1, .42):
                w.bar(x-.13, x+.13, shop[1], shop[1]+rng.uniform(.1, .28), .1, .42, rng.choice(GOODS))
        else:
            w.window(shop, .2, cols=max(1, round(shop[2]/(.75 if kind == "timber" else 1.3))), rows=(.72,) if kind == "iron" else (.36, .72), frame=frame)
            w.bar(shop[0]-shop[2]/2-.06, shop[0]+shop[2]/2+.06, shop[1]-.08, shop[1], 0, .14, shade(frame, 1.1))
        if G-top > .34 and rng.random() < .8:                # name board, left blank
            w.bar(a, b, top+.06, min(G-.06, top+.42), 0, .06, look.get("board") or rng.choice(BOARD))
            w.bar(a+.06, b-.06, top+.1, top+.13, .06, .075, (206, 184, 120), ends=False)
        if (kind in ("timber", "iron") and rng.random() < .62) or look["canvas"]:
            v, d = top+.04, look["reach"]
            if d > .5:
                style = rng.random()*(.59 if look["canvas"] else 1)
                c = look["canvas"] or rng.choice(CANVAS)
                if style < .6:                               # canvas blind on two arms
                    awning(w, a, b, v+.05, c, d, stripe=(238, 234, 222) if look["stripe"] or not look["canvas"] and rng.random() < .25 else None)
                    for x in (a+.04, b-.07):
                        m.pipe(w.at(x, v-.55, .02), w.at(x, v-.54, d-.04), .015, .015, IRON, n=4, mat=1)
                else:                                        # sheet of corrugated tin
                    for r in range(int((b-a)/.16)):
                        x = a+r*.16
                        col = (166, 60, 62) if c[0] > 150 and c[1] < 60 else shade(TIN, .95 if r % 2 else .78)
                        for up in (1, -1):
                            m.face([w.at(x, v, .0), w.at(x+.16, v, .0), w.at(x+.16, v-.38, d), w.at(x, v-.38, d)], col, (0, up, 0), mat=1)
            if rng.random() < .55:
                goods(w, shop[0]-shop[2]/2, shop[0]+shop[2]/2, top-max(.12, .26/max(d, .4)), rng, rng.choice(("slippers", "cloth", "copper")))


def back(m, w, plot, i, G, look, rng):
    """Ground floor away from the lanes: plaster worn off in places, a door and barred windows."""
    lo = min(plot.ground[i])-.5
    g = max(plot.ground[i])
    n = int(w.L/3.6)
    hs = [((k+.5)*w.L/n, g+1.15, .8, 1.05, False) for k in range(n) if G-g > 2.6 and rng.random() < .6]
    w.wall(lo, G, hs, look["wall"], depth=.22)
    for h in hs:
        w.window(h, .2, frame=look["wood"], rows=())
        for x in np.arange(h[0]-h[2]/2+.13, h[0]+h[2]/2, .16):
            w.bar(x-.01, x+.01, h[1], h[1]+h[3], .0, .02, IRON, ends=False)


def storey(m, w, v0, v1, look, rng, lane, first):
    """Upper floor: windows with timber frames, shutters, mouldings or a small iron balcony."""
    wall, wood, H = look["wall"], look["wood"], v1-v0
    n = max(0, int(w.L/look["pitch"])) if w.L > 1.5 else 0
    if w.L > 1.5 and not n:
        n = 1
    if not lane:
        n = int(n*.6)
    wd = min(look["width"], w.L/max(n, 1)-.45)
    hs = [((k+.5)*w.L/n, v0+.85, wd, min(look["height"], H-1.25), look["arched"]) for k in range(n)] if wd > .4 else []
    mid = hs[len(hs)//2] if hs and lane and first and look["balcony"] else None
    if mid:
        hs[hs.index(mid)] = mid = (mid[0], v0+.12, max(mid[2], .95), mid[3]+.73, mid[4])
    w.wall(v0, v1, hs, wall, depth=.2)
    if look["worn"]:
        worn(w, v0, v1, hs, look["worn"], random.Random(w.L))
    for h in hs:
        w.window(h, .16, rows=(.64,), frame=wood)
        if look["trim"] and lane:
            c = look["trim"]
            (w.archivolt(h, c, .12, .05, key=False) if h[4] else w.surround(h, c, .11, .05, sill=h is not mid, hood="flat" if look["hood"] else None))
        elif h is not mid:
            w.bar(h[0]-h[2]/2-.07, h[0]+h[2]/2+.07, h[1]-.07, h[1], 0, .1, wood)
        if look["shutters"] and lane and h[2]*2.1 < w.L/max(n, 1):
            shutters(w, h, look["shutters"], .05 if look["trim"] else 0)
    if mid:
        balcony(m, w, mid[0], v0, min(1.05, w.L/2-.15))
    elif hs and rng.random() < .35:                          # cooler under the eaves
        u = hs[0][0]+hs[0][2]/2+.55
        if u+.4 < w.L:
            w.bar(u-.38, u+.38, v1-.95, v1-.4, .06, .34, (226, 226, 220))
            w.bar(u-.3, u+.12, v1-.88, v1-.47, .34, .35, (120, 122, 122), ends=False)


def worn(w, v0, v1, holes, n, rng):
    """Patches where the plaster has come off the brick."""
    for _ in range(n):
        u, v, a, b = rng.uniform(.5, w.L-.5), rng.uniform(v0+.4, v1-.4), rng.uniform(.3, .8), rng.uniform(.25, .6)
        if w.L < 2 or u-a < .05 or u+a > w.L-.05 or v-b < v0+.15 or v+b > v1-.15 or any(abs(u-h[0]) < a+h[2]/2+.15 and h[1]-b-.1 < v < h[1]+h[3]+b+.1 for h in holes):
            continue
        for d, k, c in ((.012, 1., (206, 196, 176)), (.024, .82, BRICK)):
            rim = [w.at(u+a*k*q*math.cos(t), v+b*k*q*math.sin(t), d) for t, q in zip(np.arange(9)*math.tau/9, SHAPE)]
            m = w.at(u, v, d)
            for p, q in zip(rim, rim[1:]+rim[:1]):
                w.m.face([m, p, q], c, (w.n[0], 0, w.n[1]))


def flue(m, w, u, v0, v1):
    """Tin stove pipe: out of the wall, up past the eaves, with a cap."""
    for a, b in ((w.at(u, v0, .0), w.at(u, v0, .75)), (w.at(u, v0-.1, .75), w.at(u, v1+1.1, .75))):
        m.pipe(a, b, .1, .1, TIN, n=8, mat=1)
    x, y, z = w.at(u, v1+1.1, .75)
    m.turned(x, z, [(.2, y+.12), (.03, y+.3)], shade(TIN, .8), n=8, mat=1, smooth=False)


def pediment(m, w, v, slope, wall, trim, tile):
    """A gable front above the eaves with its own ridge running back into the roof."""
    a, b, h = .1, w.L-.1, min(1.9, w.L*.27)
    c, back, o = (a+b)/2, h/slope+.3, .35
    m.face([w.at(a, v, .02), w.at(b, v, .02), w.at(c, v+h, .02)], wall, (w.n[0], 0, w.n[1]))
    for e, f in ((a, -1), (b, 1)):
        d0, d1 = w.at(e+f*o, v-o*h/(c-a), o), w.at(c, v+h, o)
        m.face([d0, d1, w.at(c, v+h, -back), w.at(e, v, -.05)], tile, (0, 1, 0))
        m.face([(x, y-.1, z) for x, y, z in (d0, d1, w.at(c, v+h, 0), w.at(e+f*o, v-o*h/(c-a), 0))], shade(trim, .8), (0, -1, 0))
        m.face([d0, d1, (d1[0], d1[1]-.16, d1[2]), (d0[0], d0[1]-.16, d0[2])], trim, (w.n[0], 0, w.n[1]))


def balcony(m, w, u, v, r):
    """Stone slab on two consoles with a railing of bellied iron bars."""
    w.bar(u-r, u+r, v-.08, v+.06, 0, .8, STONE)
    for e in (u-r+.15, u+r-.3):
        w.prism([(e, v-.45), (e+.15, v-.45), (e+.15, v-.08), (e, v-.08)], 0, .35, STONE)
    line = [(u-r+.03, .02), (u-r+.03, .76), (u+r-.03, .76), (u+r-.03, .02)]
    for (a, d0), (b, d1) in zip(line, line[1:]):
        k = max(1, round(math.hypot(b-a, d1-d0)/.15))
        for i in range(k+1):
            p, d = a+(b-a)*i/k, d0+(d1-d0)*i/k
            out = .1 if d0 == d1 else 0
            m.pipe(w.at(p, v+.06, d), w.at(p, v+.4, d+out), .009, .009, IRON, n=3, mat=1)
            m.pipe(w.at(p, v+.4, d+out), w.at(p, v+1., d), .009, .009, IRON, n=3, mat=1)
        m.pipe(w.at(a, v+1., d0), w.at(b, v+1., d1), .02, .02, IRON, n=4, mat=1)


def lantern(m, w, u, v):
    """Street lantern on a curled iron arm."""
    m.pipe(w.at(u, v, 0), w.at(u, v+.12, .7), .018, .018, IRON, n=4, mat=1)
    m.pipe(w.at(u, v-.35, 0), w.at(u, v+.06, .45), .012, .012, IRON, n=4, mat=1)
    x, y, z = w.at(u, v+.1, .7)
    m.light += 1
    m.turned(x, z, [(.05, y-.5), (.07, y-.48), (.13, y-.18)], (238, 226, 190), n=6, mat=2, light=m.light, smooth=False, cap_top=False)
    m.turned(x, z, [(.17, y-.18), (.09, y-.06), (.02, y+.02)], IRON, n=6, mat=1, smooth=False)


def chimney(m, x, z, y, rng):
    m.block(x, y-.6, z, .5, 1.7, .42, BRICK, yaw=rng.random())
    m.block(x, y+1.1, z, .62, .08, .54, STONE, yaw=0)
    m.block(x, y+1.18, z, .4, .2, .34, shade(BRICK, .7), yaw=0)


def units(q, rng, wide, shares=None, start=None):
    """A long outline is a row of houses: cut it across every five to nine metres, or by the shares that a photo shows."""
    p = sh.Polygon(q).simplify(.12)
    r = [np.array(c) for c in p.minimum_rotated_rectangle.exterior.coords[:3]]
    a, b, c = r if np.hypot(*(r[1]-r[0])) >= np.hypot(*(r[2]-r[1])) else (r[1], r[2], r[2]+r[0]-r[1])
    L = np.hypot(*(b-a))
    k = len(shares) if shares else max(1, round(L/wide))
    if k < 2:
        return [p]
    if start and np.hypot(*(b-start)) < np.hypot(*(a-start)):
        a, b, c = b, a, c+a-b
    t, n = (b-a)/L, (c-b)/np.hypot(*(c-b))
    cuts = [0, *[(i+rng.uniform(-.14, .14))*L/k for i in range(1, k)], L] if not shares else [*(np.cumsum([0, *shares])/sum(shares)*L)]
    out = []
    for i in range(k):
        u0, u1 = cuts[i]-(i == 0), cuts[i+1]+(i == k-1)
        box = sh.Polygon([a+t*u0-n*99, a+t*u1-n*99, a+t*u1+n*99, a+t*u0+n*99])
        out += [g for g in sh.get_parts(p.intersection(box)) if g.geom_type == "Polygon" and g.area > .5]
    whole = [g for g in out if g.area > 12]
    for g in out:                                            # slivers go to the neighbour with the longest common side
        if g.area <= 12 and whole:
            i = max(range(len(whole)), key=lambda i: whole[i].buffer(.02).intersection(g).area)
            j = sh.union_all([whole[i].buffer(.01, join_style="mitre"), g.buffer(.01, join_style="mitre")])
            if j.geom_type == "Polygon":
                whole[i] = sh.Polygon(j.exterior)
    return whole or [p]


def clear(q):
    """The game moves a few houses off its carriageways and with that into a lane. What would stand in the lane is cut away.
    -> outline, manifest keys"""
    import geo
    p = sh.Polygon(q).buffer(0)
    twin = [b for b in (sh.Polygon(b["ring"]).buffer(0) for b in river.W.buildings if abs(b["ring"][0][0]-q[0][0]) < 60 and abs(b["ring"][0][1]-q[0][1]) < 60)
            if abs(b.area/p.area-1) < .05 and b.centroid.distance(p.centroid) < 8]
    if not twin:
        return q, {}
    b = min(twin, key=lambda b: b.centroid.distance(p.centroid))
    dx, dz = b.centroid.x-p.centroid.x, b.centroid.y-p.centroid.y
    if math.hypot(dx, dz) < .4:
        return q, {}
    roads = json.loads((ROOT / "data/osm/roads.json").read_text(encoding="utf-8"))["elements"]
    ways = [sh.LineString([geo.project(c["lat"], c["lon"]) for c in e["geometry"]]) for e in roads if e.get("tags", {}).get("highway") == "pedestrian" and len(e["geometry"]) > 1]
    lane = sh.affinity.translate(sh.union_all([w.buffer(2.3, cap_style="flat") for w in ways if w.distance(b) < 2.3]), -dx, -dz)
    left = max(sh.get_parts(p.difference(lane)), key=lambda g: g.area).simplify(.15)
    if left.area > p.area*.995:
        return q, {}
    left = [tuple(c) for c in left.exterior.coords[:-1]]
    return left, {"walls": [[round(float(v), 3) for v in c] for c in left]}


def halve(p, cut):
    """-> what lies right of the cut line, what lies left of it"""
    a, b = (np.array(c, float) for c in cut)
    t = (b-a)/np.hypot(*(b-a))*99
    half = sh.Polygon([a-t, a+t, a+t+(-t[1], t[0]), a-t+(-t[1], t[0])])
    return tuple(max(sh.get_parts(g), key=lambda g: g.area) for g in (p.intersection(half), p.difference(half)))


def row(way, spec, near, lanes):
    """One outline of the map: a house, or a row of them that share their side walls."""
    q, rng = ring(way), random.Random(way)
    m = Building(q)
    q, extra = clear(q)
    base = float(np.mean(terrain(q)))
    wide, own = spec.get("unit", rng.uniform(6., 8.5)), spec.get("row")
    if "wings" in spec:
        parts, own, rest = [], [], sh.Polygon(q)
        for w in spec["wings"]:
            side = rest
            if "cut" in w:
                side, rest = halve(rest, w["cut"])
            parts += units(list(side.exterior.coords)[:-1], rng, wide, [u.get("w", 1) for u in w["row"]], w["from"])
            own += w["row"]
    else:
        parts = units(q, rng, wide, own and [u.get("w", 1) for u in own], spec.get("from"))
    if own and len(own) != len(parts):
        raise SystemExit(f"{way}: {len(own)} houses listed, the outline gives {len(parts)}")
    for k, p in enumerate(parts):
        floors = spec["floors"]
        if len(parts) > 1 and floors == 2 and rng.random() < .22:
            floors = 1
        others = sh.union_all([near, *(o for j, o in enumerate(parts) if j != k)])
        house(m, {**spec, "floors": floors, **(own[k] if own else {})}, Plot(list(p.exterior.coords)[:-1], others, lanes, base), others, rng)
    m.write(spec["name"], spec.get("title", "Стара чаршија"), noSkirt=True, **extra)


def house(m, spec, plot, near, rng):
    q, n, floors = plot.q, len(plot.q), spec["floors"]
    wall = tuple(spec.get("wall") or rng.choice(PLASTER))
    wood = tuple(spec.get("wood") or rng.choice(WOOD))
    style = rng.random()
    look = dict(wall=wall, wood=wood, front=spec.get("front"), board=spec.get("board"), bay=rng.uniform(2.9, 3.9), pitch=rng.choice((1.55, 1.8, 2.2)),
                width=rng.choice((.8, .9, 1.)), height=rng.choice((1.25, 1.4, 1.55)), arched=spec.get("arched", style > .93),
                trim=spec.get("trim", (240, 236, 226) if style > .55 else None), hood=style > .8,
                shutters=spec.get("shutters", shade(wood, 1.1) if .2 < style < .4 else None), balcony=spec.get("balcony", floors > 1 and rng.random() < .3))
    look.update({k: spec.get(k) and tuple(spec[k]) for k in ("base", "canvas")}, stripe=spec.get("stripe"), worn=spec.get("worn", 5 if style < .22 else 0))
    other = spec.get("behind", {})
    side = lambda w: {**look, **{k: tuple(v) if isinstance(v, list) else v for k, v in other.items() if k != "to"}} if other and w.n @ other["to"] > .3 else look
    room = []                                                # free depth in front of each side
    for a, b in zip(q, q[1:]+q[:1]):
        o = np.array([b[1]-a[1], a[0]-b[0]])/max(np.hypot(*(b-a)), .01)
        room.append(near.distance(sh.LineString([a+(b-a)*.15+o*.6, a+(b-a)*.85+o*.6]))+.6)
    high = max(max(g) for g, l in zip(plot.ground, plot.lane) if l)
    G = max(high, 0)+rng.uniform(2.95, 3.3)
    F = spec.get("storey") or rng.uniform(2.65, 3.05)
    jetty = spec.get("jetty", .45 if floors > 1 and not look["balcony"] and rng.random() < .55 else 0.)
    out = [min(jetty, max(0., (r-1.2)/2)) if l and r > 1.6 and np.hypot(*(q[(i+1) % n]-q[i])) > 2.4 else 0. for i, (r, l) in enumerate(zip(room, plot.lane))]
    q2 = grow(q, out) if floors > 1 else q
    for i in range(n):
        w = plot.wall(m, q, i)
        if w.L < .05:
            continue
        look["reach"] = min(1.35, room[i]*.4)
        if plot.lane[i]:
            front(m, w, plot, i, G, side(w), rng)
        elif plot.free[i]:
            back(m, w, plot, i, G, side(w), rng)
        else:
            w.quad(0, w.L, min(plot.ground[i])-.5, G, 0, shade(wall, .93))
        if out[i] > .1:                                      # beams that carry the storey above
            k = max(2, round(w.L/.6))
            for j in range(k):
                u = .12+(w.L-.24)*j/(k-1)
                w.bar(u-.06, u+.06, G-.16, G, 0, out[i]-.03, wood)
                if j % 3 == 0:
                    m.pipe(w.at(u, G-.75, .02), w.at(u, G-.14, out[i]-.08), .045, .045, wood, n=4)
    top = G
    if floors > 1:
        under(m, q, q2, G, shade(wood, 1.2))
        for f in range(1, floors):
            for i in range(n):
                w = plot.wall(m, q2, i)
                if w.L < .05:
                    continue
                if plot.free[i]:
                    storey(m, w, top, top+F, side(w), rng, plot.lane[i], f == 1)
                    if plot.lane[i]:
                        w.bar(0, w.L, top, top+.14, 0, .05, wood if out[i] > .1 or not look["trim"] else look["trim"])
                else:
                    w.quad(0, w.L, top, top+F, 0, BRICK if i % 2 and rng.random() < .5 else shade(wall, .93))
            top += F
        if look["trim"]:
            for i in range(n):
                if plot.lane[i]:
                    plot.wall(m, q2, i).cornice(top-.34, [(.1, .06), (.12, .14)], look["trim"])
    tile = shade(tuple(spec.get("tile") or rng.choice(TILE)), rng.uniform(.95, 1.05))
    if spec.get("roof") == "flat":
        from centar_blocks import flat_roof
        flat_roof(m, [tuple(c) for c in q2], top, rng, wall)
    else:
        up, P = roof(m, q2, plot.free, top, tile, rng, wood=wood, wall=shade(wall, .93), over=spec.get("eaves", .5))
        spots = P.buffer(-1.3)
        for _ in range(rng.randint(0, 2) if not spots.is_empty else 0):
            c = nearest_points(spots, sh.Point(np.array(q[0])+[rng.uniform(-9, 9), rng.uniform(-9, 9)]))[0]
            chimney(m, c.x, c.y, up(c.x, c.y), rng)
    fronts = [w for w in (plot.wall(m, q2, i) for i in range(n) if plot.lane[i]) if w.L > 2.6]
    if spec.get("pediment"):
        w = max(fronts, key=lambda w: w.n @ spec["pediment"])
        pediment(m, w, top, .44, wall, look["trim"] or (240, 236, 226), tile)
    if spec.get("flue", style > .84):
        for w in fronts:
            flue(m, w, w.L*.8, G+.5, top)
    for i in range(n):                                       # downpipe at the end of each front, a lantern on some
        if plot.lane[i] and (w := plot.wall(m, q2, i)).L > 3:
            x = w.L-.1
            a = w.at(x, top-.05, .08)
            m.pipe(a, (*w.at(x, G+.05, .08),), .045, .045, (112, 58, 46), n=6, cap0=False, cap1=False)
            v = plot.wall(m, q, i)
            m.pipe(w.at(x, G+.05, .08), v.at(v.L-.1, G-.2, .08), .045, .045, (112, 58, 46), n=6, cap0=False, cap1=False)
            m.pipe(v.at(v.L-.1, G-.2, .08), v.at(v.L-.1, min(plot.ground[i])+.05, .08), .045, .045, (112, 58, 46), n=6, cap0=False, cap1=False)
            if rng.random() < .3:
                lantern(m, w, .35, G+.35)


def surroundings():
    import geo
    osm = json.loads((ROOT / "data/osm/buildings.json").read_text(encoding="utf-8"))["elements"]
    P = {e["id"]: sh.Polygon([geo.project(p["lat"], p["lon"]) for p in e["geometry"]]).buffer(0) for e in osm if len(e.get("geometry", ())) > 3}
    roads = json.loads((ROOT / "data/osm/roads.json").read_text(encoding="utf-8"))["elements"]
    R = [sh.LineString([geo.project(p["lat"], p["lon"]) for p in e["geometry"]]) for e in roads if len(e.get("geometry", ())) > 1]
    box = sh.box(450, -1100, 1200, -100)
    return {k: p for k, p in P.items() if p.intersects(box)}, sh.union_all([r for r in R if r.intersects(box)])


def bazaar(only=()):
    specs = {int(k): v for k, v in json.loads((ROOT / "tools/centar_bazaar.json").read_text(encoding="utf-8")).items()}
    P, lanes = surroundings()
    keys = list(P)
    tree = sh.STRtree([P[k] for k in keys])
    for way, spec in specs.items():
        if only and way not in only:
            continue
        hit = tree.query(P[way].buffer(14))
        near = sh.union_all([P[keys[i]] for i in hit if keys[i] != way] or [sh.Point(1e6, 1e6)])
        row(way, spec, near, lanes)


if __name__ == "__main__":
    import sys
    ways = [int(a) for a in sys.argv[1:] if a.isdigit()]
    sys.argv = [a for a in sys.argv if not a.isdigit()]
    river.BUILD = {"bazaar": lambda: bazaar(ways)}
    river.main()
