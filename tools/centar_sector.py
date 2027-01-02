"""Public buildings between Centar and Aerodrom from photographs: the swimming pool hall, the Korchagin school, the Youth Cultural Centre.
What the photographs leave out is composed.

    python tools/centar_sector.py [name ...] [--world data/cache/world]
"""
import math
import random

import numpy as np
import shapely as sh

import centar_river as river
from centar_buildings import ring
from centar_facade import Building, Wall
from centar_gtc import plate
from centar_stack import STEEL, Frame, cooler, edges, lid, panes, parapet, plant, rails, seams, stack

GRAVEL = (128, 126, 122)


def sheet(m, a, b, c, d, out, col, seam, pitch=.5, **kw):
    """Corrugated metal between the lower edge a-b and the upper edge d-c (world points)."""
    a, b, c, d = [np.array(p, float) for p in (a, b, c, d)]
    o = np.array(out, float)
    o /= np.linalg.norm(o)
    m.face([a, b, c, d], col, o, mat=1, **kw)
    n = max(1, round(np.linalg.norm(b-a)/pitch))
    for i in range(n):
        t0, t1 = (i+.3)/n, (i+.7)/n
        m.face([a+(b-a)*t0+o*.05, a+(b-a)*t1+o*.05, d+(c-d)*t1+o*.05, d+(c-d)*t0+o*.05], seam, o, mat=1)


def steps(w, u0, u1, n, rise, tread, col, d=0.):
    """Flight that comes out of a wall; the lowest step stands on the ground."""
    for k in range(n):
        w.bar(u0, u1, -1.2, rise*(n-k), d+tread*k, d+tread*(k+1), col)


# ------------------------------------------------------------------------------------ swimming pool
SKY, SKY_D, INDIGO, SLATE, SLATE_D = (70, 132, 178), (52, 108, 152), (34, 92, 164), (74, 92, 116), (58, 74, 96)
BETON, BETON_D, PIPE = (186, 182, 172), (150, 146, 138), (196, 138, 44)


def pool():
    q, rng = ring(38001297), random.Random(38)
    m = Building(q)
    site = sh.Polygon(q)
    f = Frame(q[2], q[0])
    f.n = f.n if f.back(q[6])[1] > 0 else -f.n
    yaw = f.yaw
    at = lambda u, v, y: (f(u, v)[0], y, f(u, v)[1])
    U, V = f.back(q[0])[0], f.back(q[9])[1]
    T = 4.9                                                 # the terrace over the shops
    inner = site.buffer(-2.6, join_style="mitre")
    for a, b, o in edges(inner):                            # shops and offices behind the colonnade
        w = Wall(m, a, b, out=o)
        L = w.L
        w.bar(0, L, -1.2, .3, -.1, .06, (70, 74, 110), ends=False)
        n = max(1, round(L/5.6))
        for i in range(n):
            s, t = L*i/n, L*(i+1)/n
            k = rng.random()
            if L > 8 and k < .62:
                panes(w, s+.2, t-.2, .3, 3.1, -.05, 1.3, rng.choice(((60, 58, 62), (196, 192, 184), (52, 60, 110))), glass=(62, 80, 92), rows=(.74,), open_=rng)
                w.bar(s+.1, t-.1, 3.1, 3.75, 0, .16, rng.choice(((48, 52, 120), (236, 234, 228), (184, 44, 40), (222, 176, 40), (40, 110, 170))))
                w.text(rng.choice(("АВТО ДЕЛОВИ", "СПОРТ", "КАФЕ БАР", "ТЕРЕТАНА", "САУНА", "ГУМИ", "СЕРВИС", "МАСАЖА")), (s+t)/2, 3.25, .36, .16, .19, (40, 44, 60) if rng.random() < .4 else (250, 248, 240), light=m.pane())
                if rng.random() < .5:
                    w.bar((s+t)/2-.03, (s+t)/2+.03, .3, 2.4, .0, .05, (40, 40, 44))
                    w.bar((s+t)/2-1.1, (s+t)/2+1.1, 0, .3, 0, .9, BETON)
            else:
                w.quad(s, t, .3, 3.75, 0, BETON)
                seams(w, s, t, .3, 3.45, BETON_D, 1.4, 3)
                if L > 8:
                    w.bar(s+1, t-1, 2.2, 3., 0, .06, (70, 74, 80))
                    panes(w, s+1.05, t-1.05, 2.25, 2.95, .07, .9, (60, 58, 62))
                    cooler(w, (s+t)/2, 1.2)
        w.quad(0, L, 3.75, T-.5, 0, BETON_D)
    plate(m, site, T-.5, T, BETON, edge=BETON)
    for a, b, o in edges(site):                             # concrete belt, yellow pipe rail on brackets, columns
        w = Wall(m, a, b, out=o)
        L = w.L
        w.bar(-.1, L+.1, T-.9, T+.55, -.25, .15, BETON)
        seams(w, 0, L, T-.9, 1.45, BETON_D, 2.8, 1, d=.16)
        A, B = w.at(0, T+.95, 0), w.at(L, T+.95, 0)
        m.pipe(A, B, .13, .13, PIPE, n=10, mat=1)
        for u in np.arange(.4, L, 2.8):
            x = w.at(u, 0, 0)
            m.pipe((x[0], T+.5, x[2]), (x[0], T+.9, x[2]), .05, .05, BETON_D, n=6)
        for u in np.linspace(.5, L-.5, max(2, round(L/5.6)+1)):
            w.bar(u-.3, u+.3, -1.2, T-.9, -.65, -.05, BETON)
    # hall: a lower belt of leaning metal with windows, the glazed gallery with its trusses, the big mansard
    u0, u1, v0, v1 = 3.5, U-3.5, 3.8, V-3.8
    hall = f.box(u0, v0, u1, v1)
    A, E, R = T, 12.4, 17.6                                 # terrace, eaves of the mansard, ridge
    c = (v0+v1)/2
    for side, s in ((v0, -1), (v1, 1)):
        nrm = (f.n[0]*s, 0, f.n[1]*s)
        up = (nrm[0], .7, nrm[2])
        w = Wall(m, f(u0, side), f(u1, side), out=f((u0+u1)/2, side+60*s))
        L = w.L
        panes(w, 0, L, A, A+1.9, -.05, 1.25, (210, 208, 200), glass=(70, 92, 108), open_=rng)
        for u in np.arange(3, L-2, 5.5):
            if rng.random() < .6:
                cooler(w, u, A+.3)
        sheet(m, at(u0, side+1.1*s, A+1.9), at(u1, side+1.1*s, A+1.9), at(u1, side-1.6*s, A+3.9), at(u0, side-1.6*s, A+3.9), up, INDIGO, (26, 74, 140))
        m.face([at(u0, side+1.1*s, A+1.9), at(u1, side+1.1*s, A+1.9), at(u1, side, A+1.9), at(u0, side, A+1.9)], (150, 152, 150), (0, -1, 0))
        g = Wall(m, f(u0+.2, side-2.2*s), f(u1-.2, side-2.2*s), out=f((u0+u1)/2, side+60*s))
        panes(g, 0, g.L, A+3.9, E+.3, -.4, 1.4, (88, 60, 52), glass=(58, 74, 86), rows=(.5,), open_=rng)
        for u in np.linspace(0, g.L, round(g.L/5.4)+1):     # brown steel: posts and crossed diagonals in front of the glass
            g.bar(u-.16, u+.16, A+3.6, E, .5, .85, (92, 56, 46), mat=1)
        for k, u in enumerate(np.linspace(0, g.L, round(g.L/5.4)+1)[:-1]):
            d = g.L/round(g.L/5.4)
            for p, r in ((0, 1), (1, 0)):
                m.pipe(g.at(u+d*p, A+4., .68), g.at(u+d*r, E-.1, .68), .09, .09, (92, 56, 46), n=6, mat=1)
            if k % 3 == 1:                                  # canvas with a swimmer's wave instead of an advertisement
                g.bar(u+.3, u+d-.3, A+4.3, E-.5, .9, .96, (46, 110, 168))
                for j in range(8):
                    x = u+.5+j*(d-1)/8
                    g.bar(x, x+(d-1)/8, A+5.4+.35*math.sin(j*1.3), A+5.75+.35*math.sin(j*1.3), .96, .99, (236, 240, 240))
        over = side+2.1*s
        sheet(m, at(u0, over, E), at(u1+.4, over, E), at(u1+.4, c+7.5*s, R), at(u0, c+7.5*s, R), up, SLATE, SLATE_D, .62)
        m.face([at(u0, over, E), at(u1+.4, over, E), at(u1+.4, side-2.6*s, E), at(u0, side-2.6*s, E)], (120, 128, 134), (0, -1, 0))
        m.face([at(u0, over, E-.5), at(u1+.4, over, E-.5), at(u1+.4, over, E), at(u0, over, E)], SKY, nrm, mat=1)
    m.face([at(u0, c-7.5, R), at(u1+.4, c-7.5, R), at(u1+.4, c+7.5, R), at(u0, c+7.5, R)], SLATE_D, (0, 1, 0), mat=1)
    for k in range(7):                                      # rooflights over the basin
        x, z = f(u0+10+k*11, c)
        m.block(x, R, z, 6., .5, 7., BETON_D, yaw=yaw)
        for s in -1, 1:
            m.face([at(u0+7+k*11, c-3.5, R+.5) if s < 0 else at(u0+7+k*11, c+3.5, R+.5), at(u0+13+k*11, c+3.5*s, R+.5), at(u0+13+k*11, c, R+1.7), at(u0+7+k*11, c, R+1.7)], (96, 128, 146), (f.n[0]*s, 1, f.n[1]*s), mat=2, light=m.pane())
    for u, s in (u0, -1), (u1, 1):                          # gables in pale blue metal with narrow windows
        P = [(v0, A), (v1, A), (v1-1.2, A+3.8), (v1+2.1, E), (c+7.5, R), (c-7.5, R), (v0-2.1, E), (v0+1.2, A+3.8)]
        out = (f.t[0]*s, 0, f.t[1]*s)
        d = u+.4*s
        pol = sh.Polygon(P)
        for t in sh.constrained_delaunay_triangles(pol).geoms:
            m.face([at(d, v, y) for v, y in t.exterior.coords[:3]], SKY, out, mat=1)
        for v in np.arange(v0-1.5, v1+2, .55):
            g = sh.LineString([(v, A), (v, R)]).intersection(pol)
            for piece in sh.get_parts(g):
                if piece.length > .2:
                    (_, ya), (_, yb) = piece.coords[0], piece.coords[-1]
                    m.face([at(d+.05*s, v-.11, ya), at(d+.05*s, v+.11, ya), at(d+.05*s, v+.11, yb), at(d+.05*s, v-.11, yb)], SKY_D, out, mat=1)
        for v in c-9, c-5.5, c+1, c+4.5:
            m.face([at(d+.09*s, v, A+5), at(d+.09*s, v+.8, A+5), at(d+.09*s, v+.8, R-1.4), at(d+.09*s, v, R-1.4)], (64, 84, 98), out, mat=2, light=m.pane())
    plant(m, f.box(u0+4, c-6, u1-2, c+6), R, rng, 8, SLATE)
    south = [f(u, v) for u, v in ((18, V+4), (74, V+4), (74, V+15), (18, V+15))]
    low = sh.Polygon(south).intersection(inner)             # changing rooms on the terrace, with a pool garden in front
    if low.area > 20:
        def belt(w, a, b, v, F, k, c_):
            w.quad(a, b, v, v+F, 0, BETON)
            if b-a > 4:
                panes(w, a+.5, b-.5, v+.9, v+F-.6, .02, 1.3, (70, 74, 80), open_=rng)
        lv = stack(m, [(low, 0, 1, belt, GRAVEL)], rng, [3.4], base=T)
        parapet(m, low, lv[1], .4, SKY)
        plant(m, low, lv[1], rng, 6, BETON)
    # two stairs to the terrace with their curved concrete walls, railings
    for i, (u, side, s) in enumerate(((12, 0, -1), (U-20, 0, -1), (U*.5, None, 1))):
        v = 0 if side == 0 else max(f.back(p)[1] for p in q)
        w = Wall(m, f(u, v), f(u+9, v), out=f(u+4, v+60*s))
        low = .9 if side == 0 else 2.8                      # the ground behind lies deeper
        n = math.ceil((T+low+.1)/.17)
        x0 = 0. if w.t @ f.t > 0 else 9.
        for k in range(n):
            e = x0+(k*.3 if x0 == 0 else -k*.3)
            w.bar(min(e, e+(.3 if x0 == 0 else -.3)), max(e, e+(.3 if x0 == 0 else -.3)), -low-.3, T-(n-k-1)*(T+low)/n, .2, 2.8, BETON)
        for d in .25, 2.75:
            a, b = w.at(x0, .0, d), w.at(x0+(n*.3 if x0 == 0 else -n*.3), T+.9, d)
            m.pipe((a[0], 1.1-low, a[2]), (b[0], T+.95, b[2]), .1, .1, PIPE, n=8, mat=1)
    w = Wall(m, q[0], q[2], out=f(U/2, -60))
    w.text("ОЛИМПИСКИ БАЗЕН", w.L*.3, T-.72, .9, .16, .3, INDIGO, light=m.pane())
    m.write("osm_38001297_Olympic_Pool", "Олимписки базен - Центар")


# ------------------------------------------------------------------------------------ Korchagin school
RAW, RAW_D, RAW_L, BRICK, BRICK_D, FRAME, TIN, TIN_D = (190, 176, 150), (158, 144, 120), (206, 194, 170), (172, 88, 62), (128, 62, 46), (88, 74, 62), (168, 198, 212), (130, 162, 180)


def bricks(w, u0, u1, v0, v1, d=0.):
    w.quad(u0, u1, v0, v1, d, BRICK)
    rows = max(1, round((v1-v0)/.15))
    for j in range(rows):
        y = v0+(v1-v0)*j/rows
        w.quad(u0, u1, y, y+.022, d+.006, BRICK_D)


def school(way, name, floors, *, gym=False, entrance=None, label="СУГС ГИМНАЗИЈА", seed=1, beside=()):
    """Concrete frame, brick under wide brown windows, deep belts at every floor, a slope of pale tin along the roof edge."""
    q, rng = ring(way), random.Random(seed)
    m = Building(q)
    site = sh.Polygon(q)
    near = sh.union_all([sh.Polygon(ring(i)) for i in beside]).buffer(.35) if beside else sh.Polygon()
    F, top = 3.7, 3.7*floors

    def skin(w, u0, u1, v, F, k, c):
        L = u1-u0
        mid = w.at((u0+u1)/2, 0, .6)
        if near.contains(sh.Point(mid[0], mid[2])):
            return w.quad(u0, u1, v-(1.2 if not k else 0), v+F, 0, RAW_D)
        if L < 2.2:
            w.quad(u0, u1, v-(1.2 if not k else 0), v+F, 0, RAW)
            return seams(w, u0, u1, v, F, RAW_D, 1.2, 4)
        n = max(1, round(L/6.6))
        d = 0. if k else -.5                                # the ground floor stands back under the upper ones
        if k == 0:
            w.quad(u0, u1, -1.2, .9, d, (196, 190, 178))
            w.quad(u0, u1, .0, .3, d+.02, RAW_D)
        else:
            w.quad(u0, u1, v, v+.18, -.2, RAW_D)
            bricks(w, u0, u1, v+.12, v+1.05, -.2)
        for i in range(n):
            a, b = u0+L*i/n+.28, u0+L*(i+1)/n-.28
            lo, hi = v+1.05 if k else .9, v+F-.62
            e = d-.25 if k == 0 else -.38
            mid_ = (a+b)/2 if b-a > 4.5 else None
            for s, t in (((a, mid_-.14), (mid_+.14, b)) if mid_ else ((a, b),)):
                panes(w, s, t, lo, hi, e, (t-s)/max(2, round((t-s)/1.)), FRAME, glass=(74, 92, 102), rows=(.68,), open_=rng, bar=.09)
                w.bar(s, t, lo-.06, lo, e, e+.35, RAW_L, ends=False)
            if mid_:
                w.bar(mid_-.14, mid_+.14, lo-.9 if k else -1.2, hi+.1, e-.02, d+.04, RAW)
            if rng.random() < .22:
                cooler(w, rng.uniform(a+.7, b-.7), lo-.72 if k else 2.3)
        for i in range(n+1):
            u = min(max(u0+L*i/n, u0+.28), u1-.28)
            w.bar(u-.28, u+.28, v-(1.2 if not k else 0), v+F, -.5, .3, RAW)
        w.bar(u0-.02, u1+.02, v+F-.62, v+F+.1, -.5, .16, RAW, ends=True)        # board-marked belt
        for y in np.arange(v+F-.55, v+F+.05, .14):
            w.quad(u0, u1, y, y+.018, .166, RAW_D)
        if k == 0:
            w.m.face([w.at(u0, F-.62, d-.3), w.at(u1, F-.62, d-.3), w.at(u1, F-.62, .16), w.at(u0, F-.62, .16)], RAW_D, (0, -1, 0))

    def hall(w, u0, u1, v, F, k, c):                        # gymnasium: blank brick between concrete ribs, high windows
        L = u1-u0
        mid = w.at((u0+u1)/2, 0, .6)
        if near.contains(sh.Point(mid[0], mid[2])) and k < 1:
            return w.quad(u0, u1, v-1.2, v+F, 0, RAW_D)
        w.quad(u0, u1, v-1.2, v+.4, .05, RAW_D)
        bricks(w, u0, u1, v+.4, v+F-2.6)
        panes(w, u0+.3, u1-.3, v+F-2.6, v+F-.6, -.05, 1.1, FRAME, glass=(96, 116, 126), rows=(.5,), open_=rng)
        w.bar(u0, u1, v+F-.6, v+F, -.1, .18, RAW)
        for u in np.linspace(u0+.2, u1-.2, max(2, round(L/4.4)+1)):
            w.bar(u-.2, u+.2, v-1.2, v+F, -.1, .34, RAW)
    H = [F]*floors if not gym else [7.6]
    lv = stack(m, [(site, 0, len(H), hall if gym else skin, GRAVEL)], rng, H)
    y = lv[-1]
    out, back = site.buffer(.35, join_style="mitre"), site.buffer(-1.6, join_style="mitre")
    E = list(edges(out))
    tip = {}                                                # every corner moved inward along its mitre
    for (a, b, o), (_, c, o2) in zip(E, E[1:]+E[:1]):
        w1, w2 = Wall(m, a, b, out=o), Wall(m, b, c, out=o2)
        k = np.array(w1.n)+np.array(w2.n)
        k = k/max(.5, k @ np.array(w1.n))
        tip[tuple(np.round(b, 3))] = np.array(b)-k*1.5
    for a, b, o in E:                                       # tin slope, its gutter and the ribs
        w = Wall(m, a, b, out=o)
        if near.buffer(.3).contains(sh.Point(np.add(a, b)/2)) and not gym:
            w.bar(0, w.L, y, y+.4, -.5, 0, RAW_D)
            continue
        ends = sorted((a, b), key=lambda p: (np.array(p)-np.array(a)) @ w.t)
        c, d = (tip[tuple(np.round(p, 3))] for p in ends)
        hi = lambda p, h: np.array((p[0], y+h, p[1]))
        A, B = hi(ends[0], .1), hi(ends[1], .1)
        sheet(m, A, B, hi(d, 1.9), hi(c, 1.9), (w.n[0], .9, w.n[1]), TIN, TIN_D, .42)
        w.bar(0, w.L, y-.05, y+.12, -.1, .16, TIN_D, mat=1)
        m.face([hi(c, 1.9), hi(d, 1.9), hi(d, 0), hi(c, 0)], TIN_D, (-w.n[0], 0, -w.n[1]))
    for g in sh.get_parts(back):
        plant(m, g, y, rng, int(g.area/130), RAW_D)
    if entrance is not None:
        a, b, o = max(edges(site), key=lambda e: -sh.LineString(e[:2]).distance(sh.Point(entrance)))
        w = Wall(m, a, b, out=o)
        c = float(np.clip(np.subtract(entrance, a) @ w.t, 3.5, max(3.6, w.L-3.5)))
        w.bar(c-4.5, c+4.5, 3.2, 4.1, .16, 1.9, RAW)
        w.bar(c-4.4, c+4.4, 3.3, 4., 1.9, 1.96, (238, 236, 230))
        w.text(label, c, 3.48, .3, 1.96, 2., (54, 70, 110))
        for u in c-4.2, c+4.2:
            w.bar(u-.2, u+.2, -1.2, 3.2, 1.3, 1.7, RAW)
        w.bar(c-1.9, c+1.9, .0, 2.9, -.55, -.38, (74, 66, 60))
        panes(w, c-1.8, c+1.8, .1, 2.8, -.36, .9, (74, 66, 60), glass=(90, 110, 118))
        steps(w, c-3.5, c+3.5, 3, .15, .34, (168, 162, 150), d=-.2)
        x, _, z = w.at(c+6.5, 0, 4.)
        m.pipe((x, -1, z), (x, 9., z), .06, .04, (230, 230, 226), n=8, mat=1)
        m.solid(x, z, .2, -1, 8)
        m.flag(x, 8.8, z, 1.3)
    m.write(name, "СУГС Раде Јовчевски - Корчагин")


def korchagin():
    ids = (445236847, 445236850, 445236849, 445236851, 445236852, 445236848)
    school(ids[0], "osm_445236847_Korchagin_School", 3, entrance=(806, 755), label="ГИМНАЗИЈА РАДЕ ЈОВЧЕВСКИ - КОРЧАГИН", seed=3, beside=ids[1:])
    school(ids[1], "osm_445236850_Korchagin_Gymnasium", 1, gym=True, seed=4, beside=(ids[3], ids[4], ids[2]))
    for i, n in (2, 2), (3, 2), (4, 1), (5, 1):
        school(ids[i], f"osm_{ids[i]}_Korchagin_Wing_{i}", n, seed=5+i, beside=[j for j in ids if j != ids[i]])


# ------------------------------------------------------------------------------------ Youth Cultural Centre
PLASTER, PLASTER_D, TILE, TILE_D, TINW, CRIMSON, CRIMSON_D = (206, 204, 196), (176, 174, 166), (128, 130, 132), (96, 98, 100), (186, 190, 194), (196, 30, 30), (120, 18, 20)


def globe(m, x, y, z, r, yaw):
    """Patched steel planet with craters, a seam like a canyon, a small prince with his rifle and a yellow flower."""
    rng = random.Random(4)
    m.ball((x, y+r*.93, z), (0, 1, 0), r, r, r, (122, 124, 126), st=18, sl=28, mat=1)
    P = lambda a, e, k=1.: np.array((x+r*k*math.cos(e)*math.cos(a), y+r*.93+r*k*math.sin(e), z+r*k*math.cos(e)*math.sin(a)))
    for _ in range(46):                                     # weld seams
        a, e = rng.uniform(0, math.tau), rng.uniform(-.7, 1.1)
        p = P(a, e, 1.004)
        for _ in range(3):
            a, e = a+rng.uniform(-.3, .3), e+rng.uniform(-.25, .25)
            n = P(a, e, 1.004)
            m.pipe(tuple(p), tuple(n), .014*r, .014*r, (84, 84, 84), n=4)
            p = n
    a, e = yaw-.5, .9                                       # the canyon
    for k in range(9):
        p, q = P(a+.17*k, e-.12*math.sin(k), 1.0), P(a+.17*(k+1), e-.12*math.sin(k+1), 1.)
        m.pipe(tuple(p), tuple(q), .075*r, .075*r, (150, 152, 154), n=6)
        m.pipe(tuple(p+(0, .05*r, 0)), tuple(q+(0, .05*r, 0)), .04*r, .04*r, (58, 58, 60), n=5)
    for a, e, s in (yaw-.1, .35, .24), (yaw+.9, -.25, .2), (yaw-1.1, -.3, .22), (yaw+2.4, .2, .22), (yaw+3.6, -.1, .2):   # craters
        p = P(a, e, .97)
        o = (p-(x, y+r*.93, z))/r
        m.pipe(tuple(p), tuple(p+o*r*.2), s*r*1.25, s*r*.72, (112, 112, 112), n=12, mat=1)
        m.pipe(tuple(p+o*r*.19), tuple(p+o*r*.205), s*r*.5, s*r*.5, (40, 40, 42), n=12)
    t = y+r*1.9
    for s in -.09, .09:
        m.pipe((x+s, t, z), (x+s, t+.55, z), .07, .065, (48, 52, 56), n=7)
    m.pipe((x, t+.5, z), (x, t+1.02, z), .17, .12, (58, 62, 66), n=9)
    m.ball((x, t+1.2, z), (0, 1, 0), .11, .13, .11, (206, 196, 186), st=7, sl=9)
    m.ball((x, t+1.29, z), (0, 1, 0), .13, .09, .13, (44, 44, 46), st=5, sl=9)
    m.pipe((x-.16, t+.95, z), (x-.3, t+.6, z+.1), .045, .04, (58, 62, 66), n=6)
    m.pipe((x+.16, t+.95, z), (x+.25, t+.6, z), .045, .04, (58, 62, 66), n=6)
    m.pipe((x-.34, t+.05, z+.1), (x-.46, t+1.7, z+.02), .03, .012, (74, 50, 40), n=6)
    c = P(yaw+.5, 1.1, 1.)
    m.pipe(tuple(c), tuple(c+(0, .42, 0)), .018, .018, (60, 74, 56), n=5)
    for k in range(6):
        m.ball(tuple(c+(.1*math.cos(k*1.05), .46, .1*math.sin(k*1.05))), (0, 1, 0), .07, .03, .07, (226, 190, 60), st=4, sl=6)


def culture():
    q, rng = ring(34321470), random.Random(34)
    m = Building(q)
    site = sh.Polygon(q)
    near = sh.Polygon(ring(175407560)).buffer(.35)
    G, F = 4.1, 3.9

    def skin(w, u0, u1, v, F_, k, c):
        L = u1-u0
        mid = w.at((u0+u1)/2, 0, .6)
        if near.contains(sh.Point(mid[0], mid[2])):
            return w.quad(u0, u1, v-(1.2 if not k else 0), v+F_, 0, PLASTER_D)
        if k == 0:
            d = -.7 if L > 6 else 0
            w.quad(u0, u1, -1.2, .75, d, TILE)
            for s in np.arange(u0, u1, .6):
                w.quad(s-.012, s+.012, -.3, .75, d+.006, TILE_D)
            for y in .15, .45:
                w.quad(u0, u1, y-.012, y+.012, d+.006, TILE_D)
            if L < 3.4:
                w.quad(u0, u1, .75, v+F_, d, PLASTER)
                return
            n = max(1, round(L/4.8))
            for i in range(n):
                a, b = u0+L*i/n+.25, u0+L*(i+1)/n-.25
                if rng.random() < .75:
                    panes(w, a, b, .75, G-.9, d-.03, 1.45, (190, 192, 194), glass=(50, 62, 70), rows=(.72,), open_=rng)
                else:                                       # painted wall, as the young visitors left it
                    w.quad(a, b, .75, G-.9, d, (208, 206, 200))
                    for _ in range(9):
                        x, y, s = rng.uniform(a, b-1.3), rng.uniform(.9, 2.2), rng.uniform(.5, 1.2)
                        w.prism([(x, y), (x+s, y+.1), (x+s*.8, y+rng.uniform(.3, .8)), (x+.1, y+rng.uniform(.3, .7))], d, d+.008, rng.choice(((196, 40, 120), (38, 150, 160), (232, 180, 40), (70, 60, 130), (40, 44, 48), (60, 150, 80))))
                w.bar(a, b, G-.9, G-.2, d, d+.05, PLASTER_D, ends=False)
            for i in range(n+1):
                u = min(max(u0+L*i/n, u0+.25), u1-.25)
                w.bar(u-.25, u+.25, -1.2, G, -.95, 0, TILE if i % 2 else PLASTER)
            if d:
                w.m.face([w.at(u0, G-.2, d), w.at(u1, G-.2, d), w.at(u1, G-.2, 0), w.at(u0, G-.2, 0)], PLASTER_D, (0, -1, 0))
                w.bar(u0, u1, G-.25, G+.02, -.1, .12, PLASTER, ends=False)
            return
        w.quad(u0, u1, v, v+1.05, 0, PLASTER)
        w.bar(u0, u1, v+1.0, v+1.1, 0, .22, PLASTER_D, ends=False)
        if L > 2.6:
            panes(w, u0+.25, u1-.25, v+1.1, v+F_-.55, -.12, 1.2, (206, 208, 208), glass=(92, 110, 120), rows=(.66,), open_=rng)
            for s in (u0, u0+.25), (u1-.25, u1):
                w.quad(*s, v+1.1, v+F_-.55, 0, PLASTER)
            for u in np.arange(u0+2, u1-2, 4.8):            # paired boxes of louvres for the air conditioners
                if rng.random() < .7:
                    for s in 0, 1.05:
                        w.bar(u+s, u+s+1., v+.1, v+.95, .02, .55, (214, 216, 218))
                        for y in np.arange(v+.2, v+.9, .11):
                            w.bar(u+s+.05, u+s+.95, y, y+.05, .55, .59, (160, 164, 168), ends=False)
        else:
            w.quad(u0, u1, v+1.1, v+F_-.55, 0, PLASTER)
        w.quad(u0, u1, v+F_-.55, v+F_, 0, PLASTER)
    big = sh.Polygon([(1230, 69.5), (1261.8, 68.5), (1263, 90), (1231, 91)]).intersection(site)       # the auditorium stands higher

    def hall(w, u0, u1, v, F_, k, c):
        w.quad(u0, u1, v, v+F_, 0, (214, 212, 204))
        seams(w, u0, u1, v, F_, PLASTER_D, 2.4, 2)
    lv = stack(m, [(site, 0, 2, skin, GRAVEL), (big, 2, 3, hall, GRAVEL)], rng, [G, F, 3.4])
    for p, y in ((site, lv[2]), (big, lv[3])):
        for a, b, o in edges(p):                            # roof edge of pale trapezoid sheet
            w = Wall(m, a, b, out=o)
            if p is site and big.buffer(.2).contains(sh.Point(np.add(a, b)/2)) and False:
                continue
            w.bar(-.1, w.L+.1, y-.1, y+1.1, -.3, .28, TINW, mat=1)
            for u in np.arange(.2, w.L, .36):
                w.bar(u-.06, u+.06, y-.1, y+1.1, .28, .33, (160, 165, 170), ends=False, mat=1)
            w.bar(-.15, w.L+.15, y+1.1, y+1.18, -.35, .36, (150, 154, 158), mat=1)
    plant(m, site.difference(big.buffer(.5)), lv[2], rng, 22, PLASTER_D)
    plant(m, big, lv[3], rng, 5, PLASTER_D)
    # the red room over the entrance: rounded corners, tiles with black joints, two wide windows
    R = Frame((1234.5, 117.6), (1246., 117.1))              # u east, v south
    if R.n[1] < 0:
        R.n = -R.n
    y0, y1, r = G-.35, G+F+1.5, 1.1
    def red(wall, u0, u1, hole):
        P = lambda u, t: wall.at(u, y0+(y1-y0)*t, 0)
        L = u1-u0
        wall.wall(y0, y1, [((hole[0]+hole[1])/2, hole[2], hole[1]-hole[0], hole[3]-hole[2], False)] if hole else [], CRIMSON, u0, u1, depth=.35, reveal=CRIMSON_D)
        for x in np.linspace(u0, u1, max(1, round(L/1.1))+1):
            for a, b in ((y0, hole[2]), (hole[3], y1)) if hole and hole[0] < x < hole[1] else ((y0, y1),):
                wall.quad(x-.014, x+.014, a, b, .006, CRIMSON_D)
        for y in np.linspace(y0, y1, 7):
            for a, b in ((u0, hole[0]), (hole[1], u1)) if hole and hole[2] < y < hole[3] else ((u0, u1),):
                wall.quad(a, b, y-.014, y+.014, .006, CRIMSON_D)
        if hole:
            panes(wall, hole[0], hole[1], hole[2], hole[3], -.3, 1.5, (220, 222, 222), glass=(70, 92, 104))
    box = R.box(0, -7.5, 11.5, 3.2)
    for a, b, o in edges(box):
        w = Wall(m, a, b, out=o)
        front = R.back(np.add(a, b)/2)
        red(w, 0, w.L, (1.6, w.L-1.6, y0+1.8, y1-1.9) if front[1] > 3 or front[0] > 11 else None)
        for e in 0., w.L:                                   # round edges between two walls
            x, _, z = w.at(e, 0, 0)
            m.pipe((x, y0, z), (x, y1, z), .16, .16, CRIMSON, n=10)
    plate(m, box, y0-.05, y0, CRIMSON_D)
    plate(m, box, y1, y1+.12, TINW)
    A, B = (1246.3, 118.), (1270., 104.)
    w = Wall(m, (1233.5, 119.8), (1246., 119.3), out=(1240, 190))
    for u in .3, w.L/2, w.L-.3:
        w.bar(u-.12, u+.12, -1.2, y0, -.5, -.26, (200, 202, 204), mat=1)
    # steel canopy over the cafe terrace west of it, tables, chairs
    g = Frame((1209.5, 118.9), (1226., 118.2))
    if g.n[1] < 0:
        g.n = -g.n
    for u in np.linspace(.4, 15.8, 5):
        x, z = g(u, 2.4)
        m.pipe((x, -.9, z), (x, 2.9, z), .06, .06, (222, 224, 224), n=8, mat=1)
    x, z = g(8, -2.8)
    m.block(x, 2.9, z, 16.6, .12, 11., (206, 210, 212), yaw=g.yaw, mat=1)
    for u in np.arange(.5, 16.2, 1.3):
        x, z = g(u, -2.8)
        m.block(x, 2.78, z, .08, .12, 11., (150, 154, 158), yaw=g.yaw, mat=1)
    for u, v in (2, 0), (5.5, -1), (9, 0.2), (12.6, -.8), (3.5, -5), (7.5, -5.5), (11.5, -5):
        x, z = g(u, v)
        m.turned(x, z, [(.25, .4), (.04, .44), (.04, 1.1), (.42, 1.12), (.42, 1.15)], (70, 74, 78), n=12)
        for k in range(3):
            a = k*2.1+u
            cx, cz = x+.85*math.cos(a), z+.85*math.sin(a)
            m.block(cx, .82, cz, .42, .05, .42, (178, 40, 40), yaw=a)
            m.block(cx+.2*math.cos(a), .85, cz+.2*math.sin(a), .05, .45, .42, (178, 40, 40), yaw=a)
            for s, t in (-.17, -.17), (.17, -.17), (.17, .17), (-.17, .17):
                m.pipe((cx+s, .38, cz+t), (cx+s, .83, cz+t), .015, .015, STEEL, n=3)
    # forecourt: stone terrace with broad steps down to the street, which falls to the east, the basin with the planet, cypresses
    terrace = sh.Polygon([(1208.6, 106.6), (1271, 103.6), (1272.5, 121.), (1262, 126.), (1209, 127.6)]).difference(site.buffer(.02))
    N = 13
    terrace = terrace.difference(sh.LineString([(1303.3, 117.6), (1246.6, 136.9), (1139.6, 170.)]).buffer(4.3+.32*N))
    for k in range(N, -1, -1):
        t = terrace.buffer(.32*k, join_style="mitre").difference(site.buffer(.02))
        for p in sh.get_parts(t):
            if p.area > 1:
                plate(m, p, -2.6, .42-.15*k, (182, 176, 162) if k else (172, 168, 158), edge=(196, 190, 176))
    for a, b in ((1225, 121.3), (1268, 119.5)), ((1214, 125), (1262, 123)):
        for s in np.linspace(0, 1, 30):
            p = np.add(a, np.subtract(b, a)*s)
            m.block(p[0], .42, p[1], .03, .006, 2.6, (160, 155, 144))
    cx, cz = 1254.5, 112.5
    oct_ = sh.Polygon([(cx+3.3*math.cos(a), cz+3.3*math.sin(a)) for a in np.linspace(math.pi/8, math.tau+math.pi/8, 9)[:-1]])
    plate(m, oct_.difference(oct_.buffer(-.45)), .1, .95, (190, 184, 168))
    plate(m, oct_.buffer(-.4), .3, .55, (74, 84, 52))
    globe(m, cx, .45, cz, 1.75, 1.3)
    for x, z, h in (1228, 123.5, 2.6), (1230.4, 124.6, 3.1), (1219, 125.6, 2.4), (1264.5, 117.5, 2.8):
        m.turned(x, z, [(.1, -.8), (.55, .45), (.62, 1.1), (.42, h*.72), (.05, h)], (52, 86, 44), n=9)
        for k in range(26):
            a, y = rng.uniform(0, math.tau), rng.uniform(.4, h*.8)
            s = .6*(1-y/h*.8)
            m.ball((x+s*math.cos(a), y, z+s*math.sin(a)), (0, 1, 0), .16, .28, .16, rng.choice(((60, 98, 50), (48, 80, 42), (74, 112, 58))), st=4, sl=5)
    e = Wall(m, (1247, 105.2), (1262, 104.5), out=(1255, 160))
    e.text("МЛАДИНСКИ КУЛТУРЕН ЦЕНТАР", 8, G+F-.02, .74, .34, .42, CRIMSON, light=m.pane())
    m.write("osm_34321470_Youth_Cultural_Centre", "Младински културен центар")


BUILD = dict(pool=pool, korchagin=korchagin, culture=culture)

if __name__ == "__main__":
    river.BUILD = BUILD
    river.main()
