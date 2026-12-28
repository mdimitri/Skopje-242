"""Landmarks between the river, the bazaar and Bit Pazar that are no part of the old quarter, from photographs: Museum of Macedonia,
Albanian Theatre, the Mavrovka shopping centre, the Vilaet house, the old Turkish post office and the Church of St Demetrius.

    python tools/centar_sights.py [name ...] [--world data/cache/world]
"""
import math
import random

import numpy as np
import shapely as sh

import centar_bazaar as bazaar
import centar_river as river
from centar_bazaar import BRICK, shade
from centar_blocks import GRAVEL
from centar_buildings import ring
from centar_carsija import Frame, feet, leaf, start
from centar_facade import Building, Wall
from centar_gtc import METAL, offset, slab
from centar_mosques import plain, sides, tiles

TRAVERTINE, DARKGLASS, WHITE, BRONZE = (222, 212, 194), (34, 44, 52), (238, 237, 232), (74, 62, 50)


def lid(m, q, y, col):
    """Roof over an outline; y is a height or a function of (x, z)."""
    for t in sh.constrained_delaunay_triangles(sh.Polygon(q)).geoms:
        m.face([(x, y(x, z) if callable(y) else y, z) for x, z in t.exterior.coords[:3]], col, (0, 1, 0))


def museum():
    """Museum of Macedonia: blind volumes of ribbed travertine stand out over a dark glazed ground floor, their tops rise and
    fall from corner to corner."""
    q = ring(32812963)
    m = start(q)
    lo, hi = feet(m, q)
    q = [np.array(p) for p in sh.geometry.polygon.orient(sh.Polygon(q), 1).exterior.coords[:-1]]
    n, G = len(q), hi+3.3
    turn = []
    for i in range(n):
        a, b, c = q[i-1], q[i], q[(i+1) % n]
        turn.append((b[0]-a[0])*(c[1]-b[1])-(b[1]-a[1])*(c[0]-b[0]) > 0)
    high = [G+(8.4 if t else 5.2) for t in turn]             # outer corners up, inner corners down
    inner = [tuple(p) for p in offset([tuple(p) for p in q], -1.7)]
    for w in sides(m, inner):
        k = max(1, round(w.L/1.9))
        w.quad(0, w.L, lo-.5, hi+.25, 0, (150, 144, 132))
        for j in range(k):
            a, b = j*w.L/k, (j+1)*w.L/k
            w.quad(a, b, hi+.25, G, 0, DARKGLASS, mat=2, light=m.pane())
            w.bar(a-.05, a+.05, hi+.25, G, 0, .09, (58, 58, 60), ends=False, mat=1)
        w.bar(0, w.L, hi+2.3, hi+2.38, 0, .08, (58, 58, 60), ends=False, mat=1)
    bazaar.under(m, inner, q, G, (172, 164, 148))
    for i in range(n):
        a, b, h0, h1 = q[i], q[(i+1) % n], high[i], high[(i+1) % n]
        w = Wall(m, a, b, (a+b)/2+np.array([b[1]-a[1], a[0]-b[0]]))
        k = max(1, round(w.L/2.1))
        slit = k//2 if k > 5 else -1
        for j in range(k):
            u0, u1 = j*w.L/k, (j+1)*w.L/k
            t0, t1 = h0+(h1-h0)*j/k, h0+(h1-h0)*(j+1)/k
            if j == slit:                                    # tall window between two slabs, a concrete sill halfway
                w.quad(u0, u1, G, min(t0, t1)-.6, -.5, DARKGLASS, mat=2, light=m.pane())
                m.face([w.at(u0, min(t0, t1)-.6), w.at(u1, min(t0, t1)-.6), w.at(u1, t1), w.at(u0, t0)], TRAVERTINE, (w.n[0], 0, w.n[1]))
                w.bar(u0, u1, G+2.6, G+3.2, -.5, .55, (186, 178, 162))
                for e, s in ((u0, 1), (u1, -1)):
                    m.face([w.at(e, G, 0), w.at(e, min(t0, t1)-.6, 0), w.at(e, min(t0, t1)-.6, -.5), w.at(e, G, -.5)], shade(TRAVERTINE, .8), (w.t[0]*s, 0, w.t[1]*s))
                continue
            c = shade(TRAVERTINE, .96+.06*((i*7+j*3) % 5)/4)
            m.face([w.at(u0+.05, G), w.at(u1-.05, G), w.at(u1-.05, t1), w.at(u0+.05, t0)], c, (w.n[0], 0, w.n[1]))
            m.face([w.at(u0-.05, G, -.04), w.at(u0+.05, G, -.04), w.at(u0+.05, t0, -.04), w.at(u0-.05, t0, -.04)], (66, 60, 54), (w.n[0], 0, w.n[1]))
            for v in np.arange(G+.35, min(t0, t1)-.1, .52):  # split stone courses
                w.quad(u0+.09, u1-.09, v, v+.03, .012, shade(c, .9))
        m.face([w.at(w.L-.05, G, -.02), w.at(w.L, G, -.02), w.at(w.L, h1, -.02), w.at(w.L-.05, h1, -.02)], TRAVERTINE, (w.n[0], 0, w.n[1]))
        m.face([w.at(0, h0, .1), w.at(w.L, h1, .1), w.at(w.L, h1+.12, .1), w.at(0, h0+.12, .1)], (92, 84, 72), (w.n[0], 0, w.n[1]))
        m.face([w.at(0, h0+.12, .1), w.at(w.L, h1+.12, .1), w.at(w.L, h1+.12, -.5), w.at(0, h0+.12, -.5)], (92, 84, 72), (0, 1, 0))
    at = {tuple(np.round(p, 3)): h for p, h in zip(q, high)}
    lid(m, [tuple(p) for p in q], lambda x, z: at[tuple(np.round((x, z), 3))]+.05, (150, 146, 138))
    m.write("osm_32812963_Museum_of_Macedonia", "Музеј на Македонија", noSkirt=True, walls=[[round(c, 3) for c in p] for p in inner])


def theatre():
    """Albanian Theatre: smooth white walls with rounded ends, two boxes of concrete over the timber doors, a raised terrace."""
    q = ring(35996507)
    m = start(q)
    lo, hi = feet(m, q)
    P = sh.Polygon(q)
    body = P.buffer(-2.2, join_style="mitre").buffer(2.2, quad_segs=5).intersection(P)       # corners rounded off
    body = max(sh.get_parts(body), key=lambda g: g.area).simplify(.05)
    b = [tuple(c) for c in body.exterior.coords[:-1]]
    floor, top, rng = hi+.4, hi+8.2, random.Random(4)
    door = max(sides(m, b), key=lambda w: (w.n[0] > .9)*w.L)
    for w in sides(m, b):
        if w.L < .3:
            w.quad(0, w.L, lo-.6, top, 0, WHITE)
        elif w.L > 7 and w.n[0] < .9:
            n = int(w.L/1.7)
            hs = [((k+.5)*w.L/n, floor+1.6, .5, 1.5, False) for k in range(n)] if rng.random() < .6 else [((k+.5)*w.L/n, floor+4.6, 1.2, .8, False) for k in range(0, n, 2)]
            w.wall(lo-.6, top, hs, WHITE, depth=.45)
            for h in hs:
                plain(w, h, -.4)
        else:
            w.wall(lo-.6, top, [], WHITE)
        w.bar(0, w.L, top, top+.5, -.3, .0, WHITE)
        w.quad(0, w.L, top, top+.5, -.3, shade(WHITE, .9))
        w.bar(0, w.L, lo-.6, floor, 0, .04, (170, 168, 162))
    lid(m, b, top+.02, GRAVEL)
    L = door.L
    for s in (-1, 1):                                        # twin entrance: oak doors, boxes above
        u = L/2+s*2.5
        door.bar(u-1.9, u+1.9, floor, floor+3.4, .02, .1, (196, 134, 62))
        for k in range(7):
            door.bar(u-1.85+k*.6, u-1.82+k*.6, floor, floor+3.4, .1, .115, (150, 96, 44), ends=False)
        door.quad(u+s*2.4-.5, u+s*2.4+.5, floor, floor+2.6, .05, DARKGLASS, mat=2, light=m.pane())
        door.bar(u-2.3, u+2.3, floor+4.1, floor+6.2, 0, 2.7, WHITE)
        door.bar(u-2.1, u+2.1, floor+6.2, floor+6.3, .1, 2.6, (178, 178, 172))
        door.quad(u-2.1, u+2.1, floor+6.4, top-.1, .03, DARKGLASS, mat=2, light=m.pane())
    door.bar(L/2-.22, L/2+.22, floor, top+2.6, 0, .9, WHITE)
    core = body.buffer(-7)
    core = max(sh.get_parts(core), key=lambda g: g.area) if not core.is_empty else body.buffer(-3)
    x0, z0, x1, z1 = core.minimum_rotated_rectangle.bounds
    tall = [(x0+4, z0+1), (x1-14, z0+1), (x1-14, z1-1), (x0+4, z1-1)]      # stage tower
    for w in sides(m, tall):
        w.quad(0, w.L, top, top+6.4, 0, WHITE)
        for v in (top+3., top+6.1):
            w.bar(0, w.L, v, v+.12, 0, .05, (206, 204, 198), ends=False)
        w.bar(-.05, w.L+.05, top+6.4, top+6.6, -.3, .1, (176, 176, 172))
    slab(m, tall, top+6.3, top+6.42, GRAVEL)
    m.write("osm_35996507_Albanian_Theatre", "Албански театар", noSkirt=True)


def mavrovka():
    """Mavrovka: two storeys of shops behind white boards, on them a stepped block of glass that leans back, with a wide top."""
    q = ring(35541307)
    m = start(q)
    lo, hi = feet(m, q)
    rng, G = random.Random(6), hi+4.3
    blank = ((196, 48, 44), (54, 58, 62), (238, 238, 234), (238, 238, 234), (38, 92, 150))
    for w in sides(m, q):
        n = max(1, round(w.L/5.2))
        for f, v in enumerate((lo-.4, G)):
            t = G if f == 0 else G+3.9
            for k in range(n):
                a, b = k*w.L/n, (k+1)*w.L/n
                w.quad(a, b, v, t-1.3, -.25, DARKGLASS, mat=2, light=m.pane())
                for e in np.linspace(a, b, 5)[:-1]:
                    w.bar(e-.03, e+.03, v, t-1.3, -.25, -.15, (150, 154, 156), ends=False, mat=1)
                w.bar(a+.06, b-.06, t-1.25, t-.2, -.05, .16, rng.choice(blank))
                w.bar(a-.28, a+.28, v, t, -.3, .0, (214, 210, 200))
            w.bar(-.1, w.L+.1, t-.2, t+.12, -.3, .35, (226, 224, 216))
        w.bar(0, w.L, G+3.9, G+4.9, -.2, .1, (232, 231, 226))
        w.quad(0, w.L, G+3.9, G+4.9, -.2, (200, 198, 192))
    y = G+3.9
    slab(m, q, y-.1, y, GRAVEL)
    main = [tuple(c) for c in sh.Polygon([(908, -204), (971, -211), (981, -213), (977, -274), (957, -272), (957, -257), (911, -249)]).buffer(-3.2, join_style="mitre").exterior.coords[:-1]]
    d, h = 0., 4.1
    for f in range(4):                                       # each storey leans back and carries a strip of concrete
        a, b = offset(main, -d) if d else main, offset(main, -d-1.7)
        A = [np.array(p) for p in a]
        for p, p1 in zip(A, A[1:]+A[:1]):
            r, r1 = (np.array(min(b, key=lambda c: math.dist(c, k))) for k in (p, p1))
            L = np.hypot(*(p1-p))
            if L < .3:
                continue
            o = np.array([(p1-p)[1], -(p1-p)[0]])
            o = o if o@(p-np.mean(A, 0)) > 0 else -o
            n = max(1, round(L/3.))
            for k in range(n):
                c = [p+(p1-p)*k/n, p+(p1-p)*(k+1)/n, r+(r1-r)*(k+1)/n, r+(r1-r)*k/n]
                m.face([(c[0][0], y+.9, c[0][1]), (c[1][0], y+.9, c[1][1]), (c[2][0], y+h, c[2][1]), (c[3][0], y+h, c[3][1])], (46, 66, 78), (o[0], L*.5, o[1]), mat=2, light=m.pane())
                m.pipe((c[0][0], y+.9, c[0][1]), (c[3][0], y+h, c[3][1]), .05, .05, (120, 124, 126), n=4, cap0=False, cap1=False, mat=1)
        for w in sides(m, a):
            w.bar(-.1, w.L+.1, y-.1, y+.95, -.3, .25, (204, 198, 184))
        y, d = y+h, d+2.2
    for k, grow in enumerate((-d+1.8, -d+3.6)):              # wide head of the building
        c = offset(main, grow)
        for w in sides(m, c):
            w.bar(-.1, w.L+.1, y, y+1.1, -.3, .2, (204, 198, 184))
            n = max(1, round(w.L/2.6))
            for j in range(n):
                w.quad(j*w.L/n, (j+1)*w.L/n, y+1.1, y+3.3, 0, (46, 66, 78), mat=2, light=m.pane())
                w.bar(j*w.L/n-.04, j*w.L/n+.04, y+1.1, y+3.3, 0, .06, (120, 124, 126), ends=False, mat=1)
        lid(m, c, y+.0, (170, 166, 156))
        for t in sh.constrained_delaunay_triangles(sh.Polygon(c)).geoms:
            m.face([(x, y, z) for x, z in t.exterior.coords[:3]], (170, 166, 156), (0, -1, 0))
        y += 3.3
    for w in sides(m, c):
        w.bar(-.1, w.L+.1, y, y+.8, -.3, .25, (204, 198, 184))
    slab(m, c, y, y+.1, GRAVEL)
    m.write("osm_35541307_Mavrovka", "Трговски центар кај Скендербег", noSkirt=True)


def manor(way, name, title, wall, trim, tile, gate, brick):
    """Two-storey public house of the last Ottoman decades: low arched windows with a frame, string course, hipped roof."""
    q = ring(way)
    m = start(q)
    lo, hi = feet(m, q)
    G, top, rng = hi+4.1, hi+8.3, random.Random(way)
    ws = list(sides(m, q))
    main = max(ws, key=lambda w: (w.L > 15)*100-(w.at(w.L/2, 0)[0]))        # long side towards Samoilova
    for w in ws:
        n = max(3, round(w.L/2.75)) | 1
        us = [(k+.5)*w.L/n for k in range(n)]
        mid = us[n//2]
        low = [(u, hi+1.05, .95, 1.95, False) for u in us if w is not main or abs(u-mid) > (2.2 if gate else .5)]
        door = [(mid, hi+.1, 2.9 if gate else 1.5, 3.3 if gate else 2.75, gate)] if w is main else []
        up = [(u, G+.85, .95 if brick or u != mid else 1.3, 2., False) for u in us]
        w.wall(lo-.6, G, low+door, wall, depth=.35)
        w.wall(G, top, up, wall, depth=.35)
        w.bar(0, w.L, lo-.6, hi+.6, 0, .08, shade(wall, .8))
        for h in low+up:
            w.window(h, .3, cols=2, rows=(.66,), frame=(120, 82, 50) if brick else (236, 234, 226))
            a, b, v0, v1 = h[0]-h[2]/2, h[0]+h[2]/2, h[1], h[1]+h[3]
            for e0, e1 in ((a-.2, a), (b, b+.2)):
                w.bar(e0, e1, v0-.1, v1+.05, 0, .08, trim)
            w.prism([(a-.24, v1), (b+.24, v1), (b+.24, v1+.18), (h[0]+.25, v1+.36), (h[0]-.25, v1+.36), (a-.24, v1+.18)], 0, .1, trim)
            w.bar(a-.24, b+.24, v0-.16, v0-.02, 0, .14, trim)
        for h in low:                                        # iron bars
            for e in np.linspace(h[0]-.35, h[0]+.35, 4):
                w.bar(e-.012, e+.012, h[1], h[1]+h[3], -.06, -.03, (44, 44, 46), ends=False)
        for h in door:
            leaf(w, h[0], h[1], h[1]+h[3]-(1.45 if gate else 0), h[2], -.3, (112, 72, 42))
            if gate:
                w.window((h[0], h[1]+h[3]-1.45, h[2], 1.45, True), .3, cols=4, rows=(), frame=(112, 72, 42))
                w.archivolt(h, trim, .3, .12)
            else:
                w.surround(h, trim, .25, .1, hood="flat", sill=False)
        w.bar(-.05, w.L+.05, G-.12, G+.12, 0, .12, trim)
        w.cornice(top-.45, [(.15, .1), (.15, .2), (.15, .34)], trim)
        for u in (0, w.L-.45):
            w.bar(u, u+.45, lo-.6, top-.4, 0, .07, trim)
        if gate and w is main:                               # pediment over the gate
            w.prism([(mid-2.6, top-.1), (mid+2.6, top-.1), (mid, top+1.5)], -.4, .3, wall)
            for s in (-1, 1):
                w.prism([(mid, top+1.45), (mid, top+1.75), (mid+s*2.9, top+.05), (mid+s*2.9, top-.2)][::s], -.4, .42, trim)
            for u in (mid-2.6, mid+2.2):
                w.bar(u, u+.4, hi+.6, top-.1, 0, .16, trim)
    tiles(m, q, top+.0, rng, slope=.5, over=.55, col=tile)
    P = sh.Polygon(q).buffer(-3.2)
    x0, z0, x1, z1 = P.bounds
    for k in range(3):
        c = P.exterior.interpolate(k*P.exterior.length/3)
        m.block(c.x, top+.8, c.y, .75, 2.3, .55, BRICK, yaw=.2)
        m.block(c.x, top+3.1, c.y, .95, .14, .75, shade(BRICK, .7), yaw=.2)
    m.write(name, title, noSkirt=True)


def manors():
    manor(410924976, "osm_410924976_Vilaet_Konak", "Вилаетски конак", (226, 162, 52), (236, 230, 212), (168, 66, 44), True, False)
    manor(410924995, "osm_410924995_Ottoman_Post", "Стара турска пошта", (236, 194, 84), (158, 72, 48), (150, 92, 70), False, True)


def demetrius():
    """St Demetrius: peach walls with cream pilasters on a red foot, nave raised over the aisles, white bell tower with a small dome."""
    q = ring(32855069)
    m = start(q)
    lo, hi = feet(m, q)
    wall, cream, foot, rng = (232, 178, 138), (244, 236, 216), (150, 62, 48), random.Random(2)
    aisle, nave = hi+6.2, hi+9.2
    f = Frame(q[0], q[7], q[1])                              # along the west front, inwards
    S, T = f.S, f.T
    for i, w in enumerate(sides(m, q)):
        n = max(1, round(w.L/3.6))
        us = [(k+.5)*w.L/n for k in range(n)]
        west = abs(w.n@f.t+1) < .05 and w.L > 10
        low = [(u, hi+1.2, 1.15, 2.7, True) for u in us if w.L > 3 and not (west and abs(u-w.L/2) < 1.6)]
        door = [(w.L/2, hi+.15, 1.9, 3.4, True)] if west else []
        w.wall(lo-.6, aisle, low+door, wall, depth=.35)
        w.bar(0, w.L, lo-.6, hi+.75, 0, .1, foot)
        for h in low:
            w.window(h, .3, cols=2, rows=(.4, .75), frame=(70, 60, 54))
            w.archivolt(h, cream, .18, .09)
            w.bar(h[0]-.8, h[0]+.8, h[1]-.16, h[1], 0, .16, cream)
        for h in door:
            leaf(w, h[0], h[1], h[1]+h[3]-.95, h[2], -.3, (104, 62, 38))
            w.window((h[0], h[1]+h[3]-.95, h[2], .95, True), .3, cols=2, rows=(), frame=(104, 62, 38))
            w.archivolt(h, cream, .32, .14)
        for k in range(n+1):
            u = min(max(k*w.L/n, .22), w.L-.22)
            w.bar(u-.22, u+.22, hi+.75, aisle-.3, 0, .12, cream)
        w.cornice(aisle-.35, [(.14, .14), (.14, .26), (.12, .42)], cream)
    tiles(m, q, aisle+.05, rng, slope=.34, over=.55, col=(178, 84, 56))
    a, b, t0, t1 = S*.27, S*.73, .15, T-.4                   # nave with windows over the aisle roofs, gable to the west
    box = [f(a, t0), f(b, t0), f(b, t1), f(a, t1)]
    for w in sides(m, box):
        n = max(1, round(w.L/3.4))
        hs = [((k+.5)*w.L/n, aisle+1.55, .85, 1.1, True) for k in range(n)] if w.L > 10 else []
        w.wall(aisle-.2, nave, hs, wall, depth=.25)
        for h in hs:
            w.window(h, .2, cols=2, rows=(), frame=(70, 60, 54))
            w.archivolt(h, cream, .13, .07, key=False)
        w.cornice(nave-.3, [(.14, .12), (.14, .26)], cream)
        if w.L < 10:                                         # gable with a round window
            w.prism([(-.3, nave), (w.L+.3, nave), (w.L/2, nave+2.)], -.2, .02, wall)
            for s in (-1, 1):
                e = w.L/2+s*(w.L/2+.5)
                w.prism([(w.L/2, nave+2.), (w.L/2, nave+2.28), (e, nave+.1), (e, nave-.18)][::s], -.2, .4, cream)
            w.prism([(w.L/2+.5*math.cos(k*math.tau/16), nave+.75+.5*math.sin(k*math.tau/16)) for k in range(16)], .02, .06, cream)
            w.prism([(w.L/2+.36*math.cos(k*math.tau/16), nave+.75+.36*math.sin(k*math.tau/16)) for k in range(16)], .06, .08, DARKGLASS, mat=2)
    mid = S/2
    for s, e in ((a-.45, -1), (b+.45, 1)):                   # tiled roof of the nave
        A, B, C, D = f(s, t0-.45), f(s, t1+.45), f(mid, t1+.45), f(mid, t0-.45)
        o = f.s*e
        m.face([(A[0], nave-.1, A[1]), (B[0], nave-.1, B[1]), (C[0], nave+2.25, C[1]), (D[0], nave+2.25, D[1])], (178, 84, 56), (o[0], 2, o[1]))
        L = t1-t0+.9
        for k in range(int(L/.36)):
            t = t0-.4+k*.36
            p, r = f(s, t), f(mid, t)
            m.pipe((p[0], nave-.06, p[1]), (r[0], nave+2.29, r[1]), .08, .08, shade((178, 84, 56), rng.uniform(.88, 1.08)), n=5, cap0=False, cap1=False)
    x, z = f(mid, t0+.4)                                     # cross on the gable
    m.block(x, nave+2.2, z, .08, 1.2, .08, (190, 160, 80), mat=1)
    m.block(x, nave+2.95, z, .6, .08, .08, (190, 160, 80), mat=1, yaw=math.atan2(*f.s[::-1]))
    sx, st = S*.5, T-3.2                                     # belfry: square, then eight columns and a dome
    base = [f(sx-1.6, st-1.6), f(sx+1.6, st-1.6), f(sx+1.6, st+1.6), f(sx-1.6, st+1.6)]
    for w in sides(m, base):
        w.quad(0, w.L, nave-.5, nave+4.2, 0, WHITE)
        h = (w.L/2, nave+1.8, 1.2, 2., True)
        w.archivolt(h, cream, .16, .08)
        plain(w, h, .02)
        w.cornice(nave+4.1, [(.14, .16), (.14, .34)], cream)
    x, z = f(sx, st)
    m.block(x, nave+4.2, z, 3.2, .3, 3.2, cream, yaw=math.atan2(*f.s[::-1]))
    for k in range(8):
        t = k*math.tau/8
        m.pipe((x+1.15*math.cos(t), nave+4.4, z+1.15*math.sin(t)), (x+1.15*math.cos(t), nave+6.6, z+1.15*math.sin(t)), .15, .13, WHITE, n=8)
    m.turned(x, z, [(1.05, nave+6.5), (1.5, nave+6.6), (1.5, nave+6.9), (1.32, nave+6.95), (1.22, nave+7.5), (.9, nave+8.05), (.4, nave+8.35), (.08, nave+8.5), (.05, nave+9.4)], (112, 116, 112), n=16)
    m.block(x, nave+9., z, .45, .07, .07, (190, 160, 80), mat=1)
    m.turned(x, z, [(.05, nave+6.4), (.3, nave+6.2), (.36, nave+5.7), (.5, nave+5.45)], (150, 118, 60), n=12, mat=1)
    m.write("osm_32855069_Church_of_St_Demetrius", "Црква Свети Димитрија", noSkirt=True)


def canopy():
    """Open roof on four posts with a glass back over the entrance beside the bus stop."""
    mapped = sh.Polygon(ring(411030148))
    q = min((b["ring"] for b in river.W.buildings), key=lambda r: mapped.hausdorff_distance(sh.Polygon(r)))    # the world cuts it at the kerb
    m, g = Building(q), bazaar.terrain(q)
    m.base = float(g.mean())
    top = float(g.max())-m.base+3.1
    posts = [np.array(p) for p in sh.Polygon(q).buffer(-.4, join_style="mitre").minimum_rotated_rectangle.exterior.coords[:-1]]
    for p in posts:
        m.pipe((p[0], float(g.min())-m.base-.3, p[1]), (p[0], top, p[1]), .08, .08, METAL, n=8)
    ground = lambda p: float(bazaar.terrain([p])[0])-m.base
    a, b = max(zip(posts, posts[1:]+posts[:1]), key=lambda s: -math.dist(np.add(*s)/2, (690, 285)))
    for o in 1, -1:
        n = np.array([(b-a)[1], -(b-a)[0]])*o
        m.face([(a[0], ground(a)+.25, a[1]), (b[0], ground(b)+.25, b[1]), (b[0], top-.4, b[1]), (a[0], top-.4, a[1])], DARKGLASS, (n[0], 0, n[1]), mat=2)
    out = sh.Polygon(q).buffer(.25, join_style="mitre")
    slab(m, list(out.exterior.coords)[:-1], top, top+.28, (206, 204, 198))
    p = posts[0]
    m.write("osm_411030148_Canopy", "Настрешница", noSkirt=True, walls=[[round(float(p[0]+d), 2), round(float(p[1]+e), 2)] for d, e in ((-.1, -.1), (.1, -.1), (.1, .1), (-.1, .1))])


def kiosks():
    """Two round kiosks: a grill by the quay, papers and coffee at the edge of the city wall blocks."""
    for way, free, paint in (464318714, False, (178, 48, 44)), (1463472795, True, (44, 86, 78)):
        q = np.array(ring(way))
        if free:                                             # the map puts it on the edge of the carriageway: back onto the pavement
            road = sh.LineString(min((r["pts"] for r in river.W.roads if r["drive"]), key=lambda s: sh.LineString(s).distance(sh.Point(q.mean(0)))))
            near = np.array(road.interpolate(road.project(sh.Point(q.mean(0)))).coords[0])
            q = q+(q.mean(0)-near)/np.hypot(*(q.mean(0)-near))*2.4
        x, z = c = q.mean(0)
        r = float(np.hypot(*(q-c).T).max())
        m = river.Part(x, z) if free else Building(ring(way))
        g = bazaar.terrain(q)
        m.base = float(g.mean())
        lo, y = float(g.min())-m.base-.3, float(g.max())-m.base+.15
        m.turned(x, z, [(r, lo), (r, y)], (120, 118, 112), n=24)
        m.turned(x, z, [(r-.08, y), (r-.08, y+.95)], paint, n=24)
        m.turned(x, z, [(r+.12, y+.95), (r+.12, y+1.02), (r-.3, y+1.02)], (200, 198, 192), n=24)
        m.turned(x, z, [(r-.16, y+.95), (r-.16, y+2.35)], (52, 74, 84), n=24, mat=2)
        for k in range(8):
            a = k*math.tau/8
            p = x+(r-.12)*math.cos(a), z+(r-.12)*math.sin(a)
            m.pipe((p[0], y, p[1]), (p[0], y+2.4, p[1]), .05, .05, (236, 234, 228), n=6)
        m.turned(x, z, [(r-.2, y+2.3), (r+.55, y+2.3), (r+.55, y+2.62), (r+.4, y+2.66), (.35, y+3.5), (.2, y+3.75), (0, y+3.8)], paint, n=24)
        if free:
            m.write("osm_square_kiosk_wall_blocks", [tuple(map(float, p)) for p in q[:-1 if np.allclose(q[0], q[-1]) else None]], "Градски Ѕид")
        else:
            m.write("osm_464318714_Kiosk", "Скара", noSkirt=True)


if __name__ == "__main__":
    river.BUILD = {f.__name__: f for f in (museum, theatre, mavrovka, manors, demetrius, canopy, kiosks)}
    river.main()
