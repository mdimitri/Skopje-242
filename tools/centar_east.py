"""Landmarks between the Stone Bridge district and Aerodrom, from photographs: the black tower of Macedonian Radio Television with
its white studios, the National Bank, the Academy of Sciences and Arts, Macedonian Radio. What no photograph shows (back
courts, the exact place of each volume on the map outline) is composed.

    python tools/centar_east.py [name ...] [--world data/cache/world]
"""
import math
import random

import numpy as np
import shapely as sh

import centar_river as river
from centar_buildings import ring
from centar_facade import Building, Wall
from centar_gtc import plate
from centar_stack import STEEL, Frame, cooler, dish, edges, lid, mast, panes, parapet, plant, rails, seams, stack

GRAVEL = (128, 126, 122)
# ------------------------------------------------------------------------------------ Macedonian Radio Television
BLACK, BLACK_L, WHITE, WHITE_D, BONE = (38, 36, 36), (56, 53, 52), (222, 220, 212), (186, 184, 177), (206, 198, 182)


def black(w, u0, u1, v, F, k, c):
    """Dark bronze storey: parapet of plates, ribbon of windows, light pilasters that run through all floors."""
    rng, L = c["rng"], u1-u0
    lo, hi = v+1.12, v+F-.42
    n = max(1, round(L/1.3))
    w.quad(u0, u1, v, lo, 0, BLACK, mat=1)
    w.quad(u0, u1, hi, v+F, 0, BLACK, mat=1)
    for y, s in (lo, 1), (hi, -1):
        w.m.face([w.at(u0, y, 0), w.at(u1, y, 0), w.at(u1, y, -.16), w.at(u0, y, -.16)], BLACK_L, (0, s, 0))
    w.bar(u0, u1, lo-.05, lo+.03, 0, .05, BLACK_L, ends=False, mat=1)
    panes(w, u0, u1, lo, hi, -.16, 1.3, BLACK_L, glass=(44, 58, 66), open_=rng)
    for i in range(1, n):
        u = u0+L*i/n
        w.quad(u-.02, u+.02, v, lo-.05, .008, (22, 21, 21))
        w.quad(u-.02, u+.02, hi, v+F, .008, (22, 21, 21))
    g = max(1, round(L/3.9))
    for u in (u0+.14, u1-.14) if L > 3 else ():           # light edge of every block
        w.bar(u-.14, u+.14, v, v+F, 0, .12, BONE)
    if L > 7:
        for i in range(1, g):
            u = u0+L*i/g
            w.bar(u-.17, u+.17, v, v+F, 0, .3, BONE)
    for i in range(g*2):
        if rng.random() < .2:
            cooler(w, u0+L*(i+.5)/g/2+rng.uniform(-.4, .4), lo-.72)


def white(w, u0, u1, v, F, k, c):
    """Blank shaft of white plates."""
    w.quad(u0, u1, v, v+F, 0, WHITE)
    seams(w, u0, u1, v, F, WHITE_D, 1.6, 2)


def studio(w, u0, u1, v, F, k, c):
    """White plates with a few small square windows, a vertical slot and ducts."""
    rng, holes = c["rng"], []
    n = max(1, round((u1-u0)/2.6))
    if (u1-u0) > 3 and not (c["side"]+k) % 3 == 2:
        holes = [(u0+(u1-u0)*(i+.5)/n, v+1.1, 1., 1.15, False) for i in range(n) if rng.random() < (.6 if k else .35)]
    w.wall(v, v+F, holes, WHITE, u0, u1, depth=.3, reveal=WHITE_D)
    for h in holes:
        w.window(h, .26, cols=2, rows=(), frame=(70, 70, 70))
        if rng.random() < .3:
            cooler(w, h[0], h[1]-.75)
    cut = [u0, *sorted(x for h in holes for x in (h[0]-.5, h[0]+.5)), u1]
    for y in (v+.02, v+F*.78):
        w.quad(u0, u1, y, y+.03, .012, WHITE_D)
    for a, b in zip(cut[::2], cut[1::2]):
        if b-a > 1.:
            w.quad((a+b)/2-.018, (a+b)/2+.018, v, v+F, .012, WHITE_D)


def dark_base(w, u0, u1, v, F, k, c):
    """Glazed lower storeys behind the columns."""
    w.quad(u0, u1, v, v+.5, 0, BLACK_L)
    w.quad(u0, u1, v+F-.5, v+F, 0, WHITE if k == 2 else BLACK_L)
    panes(w, u0, u1, v+.5, v+F-.5, -.05, 1.5, BLACK_L, rows=(.3,), open_=c["rng"])


def television():
    q, rng = ring(35867931), random.Random(21)
    m = Building(q)
    f = Frame(q[12], q[10])                                 # u east along the north side of the tower block, v south
    R = f.box
    H = [4.2, 3.6, 3.4]+[3.35]*20
    half = [((14, 8, 39, 28), 3, 19, black), ((17, 28, 33, 32.5), 4, 16, black), ((24, 30, 38, 36), 3, 11, black), ((36.8, 29, 38.8, 34.5), 3, 12, white),
            ((32, 27, 35, 31), 5, 14, white), ((.5, 11, 9, 27), 3, 13, black), ((6, 13, 15, 21), 2, 18, white), ((2, 6, 15, 12), 3, 10, black)]
    vols = []
    for (a, b, c, d), lo, hi, skin in half:                 # the tower is its own image when it is turned by half a circle
        vols.append((R(a, b, c, d), lo, hi, skin, GRAVEL))
        if (a, b) != (14, 8):
            vols.append((R(53-c, 36-d, 53-a, 36-b), lo, hi+(3 if skin is black and hi == 13 else 0), skin, GRAVEL))
    vols += [(R(40, 4, 50, 14), 14, 19, black, GRAVEL), (R(4, 4, 49, 32), 0, 3, dark_base, WHITE)]
    lv = stack(m, vols, rng, H[:19])
    for p, lo, hi, skin, _ in vols:
        over = sh.union_all([v[0] for v in vols if v[1] <= hi < v[2]] or [sh.Polygon()])
        for g in sh.get_parts(p.difference(over.buffer(.05))):
            if g.area > 4 and hi > 3:
                parapet(m, g, lv[hi], .55, BLACK if skin is black else WHITE)
    for u in (9, 17, 26.5, 36, 44):              # columns under the overhang, on both fronts
        for v in (1.2, 34.8):
            x, z = f(u, v)
            m.block(x, -1, z, .9, lv[3]+1, .9, WHITE, yaw=f.yaw)
    # two open decks with their dishes on the top, a lift tower between them
    t = lv[19]
    plate(m, R(18, 11, 35, 25), t, t+2.6, (52, 52, 54))
    for g, y in (R(15, 8.5, 38, 27.5), t+2.6), (R(17.5, 9.5, 37, 26.5), t+6.2):
        plate(m, g, y, y+.9, WHITE)
        seams_ = list(g.exterior.coords)
        rails(m, seams_, y+.9)
    for u, v in (20, 12), (33, 12), (20, 24), (33, 24), (26.5, 18):
        x, z = f(u, v)
        m.block(x, t+3.5, z, 1., 2.7, 1., (60, 60, 62), yaw=f.yaw)
    x, z = f(28, 25.6)
    m.block(x, t-3, z, 3., 13., 2.6, WHITE, yaw=f.yaw)
    for i in range(14):
        u, v = (19+i*2.5, 27) if i < 7 else (19+(i-7)*2.5, 9)
        x, z = f(u, v)
        dish(m, x, t+3.5, z, f.yaw+(math.pi/2 if i < 7 else -math.pi/2)+rng.uniform(-.4, .4), rng.choice((.55, .7, 1., 1.15)), .15)
    for u, v, r in (22, 14, 1.5), (31, 21, 1.8):
        x, z = f(u, v)
        dish(m, x, t+7.1, z, 1.9, r, .6)
    for u, v, h in (26, 15, 9.), (32, 14, 6.), (20, 22, 4.5):
        x, z = f(u, v)
        mast(m, x, t+7.1, z, h)
    x, z = f(24, 23)
    m.pipe((x, t+7.1, z), (x, t+12.6, z), .05, .04, STEEL, n=6, mat=1)
    m.flag(x, t+12.4, z, 1.3)
    # entrance on the boulevard side: stairs, canopy and the name
    n = Wall(m, f(53, 4), f(0, 4), out=f(20, -50))
    for a, b, d, v in (18, 35, 5.5, 4.6),:
        n.bar(a, b, v, v+.55, 0, d, WHITE)
        for u in (a+.6, b-.6):
            n.bar(u-.25, u+.25, -1, v, d-.9, d-.4, WHITE)
    for k in range(5):
        n.bar(19, 34, -1, .75-.15*k, 0 if k == 0 else 3.3+.36*(k-1), 3.3+.36*k, (168, 166, 160))
    n.text("МАКЕДОНСКА", 26.5, lv[3]-1.15, .95, .02, .14, BONE)
    n.text("РАДИО ТЕЛЕВИЗИЈА", 26.5, lv[3]-2.45, .95, .02, .14, BONE)
    # the white studios towards the east: stepped boxes of different height
    low = [(R(53.2, -41, 162, 48), 0, 2), (R(56, -37, 84, 8), 2, 4), (R(60, 2, 86, 33), 2, 3), (R(88, -34, 110, -14), 2, 3), (R(88, -12, 108, 26), 2, 3),
           (R(64, -30, 80, -8), 4, 5), (R(92, -4, 104, 12), 3, 4), (R(70, 10, 84, 30), 3, 4), (R(112, -12, 130, 18), 2, 5), (R(132, -8, 157, 10), 2, 3),
           (R(134, 13, 154, 35), 2, 4), (R(113, 21, 131, 37), 2, 3), (R(139, -4, 151, 6), 3, 4), (R(138, 18, 148, 30), 4, 5), (R(56, 36, 74, 46), 2, 3)]
    site = sh.Polygon(q).buffer(-.05).difference(R(-5, -3, 53.15, 48).difference(R(52, 36, 54, 48)))
    site = max(sh.get_parts(site), key=lambda g: g.area)
    V = [(g, a, b, studio, GRAVEL) for p, a, b in low for g in sh.get_parts(p.intersection(site)) if g.area > 20]
    ly = stack(m, V, rng, [4.3, 3.7, 3.6, 3.6, 3.2])
    for p, a, b, *_ in V:
        over = sh.union_all([v[0] for v in V if v[1] <= b < v[2]] or [sh.Polygon()])
        for g in sh.get_parts(p.difference(over.buffer(.05))):
            if g.area > 8:
                parapet(m, g, ly[b], .7, WHITE)
                plant(m, g, ly[b], rng, int(min(22, g.area/60)), WHITE)
    for u, v, r, y in (100, 22, 2.6, ly[3]), (62, 28, 2.2, ly[3]), (74, -20, 1.9, ly[5]), (96, 4, 1.7, ly[4]), (80, 20, 2., ly[4]), (121, 3, 2.4, ly[5]), (150, 24, 1.8, ly[4]), \
            (109.5, 30, 3., ly[2]), (135.5, -9.5, 1.5, ly[2]):
        x, z = f(u, v)
        dish(m, x, y, z, 1.8, r, .7)
    for u, v, L, y, turn in (110.5, 2, 22, ly[2], 1), (86.9, 15, 17, ly[2], 1), (146, 11.5, 18, ly[2], 0), (121, 19.5, 14, ly[2], 0), (70, 9., 24, ly[3], 0):   # air ducts between the studios
        x, z = f(u, v)
        m.block(x, y+.5, z, *((.9, .8, L) if turn else (L, .8, .9)), (168, 170, 170), yaw=f.yaw, mat=1)
        for k in np.arange(-L/2+.6, L/2, 1.5):
            x, z = f(u, v+k) if turn else f(u+k, v)
            m.block(x, y, z, *((1.02, 1.36, .09) if turn else (.09, 1.36, 1.02)), (140, 142, 142), yaw=f.yaw, mat=1)
    for (a, b), (c, d), y0, y1 in ((84, -20), (84, 0), 2, 4), ((130, 8), (130, -5), 2, 5), ((154, 20), (154, 30), 2, 4), ((86, 8), (86, 20), 2, 3):   # escape ladders in their cages
        w = Wall(m, f(a, b), f(c, d), out=f(a+20, b))
        u = w.L*.4
        for s in -.25, .25:
            w.bar(u+s-.02, u+s+.02, ly[y0], ly[y1]+1.1, .18, .22, STEEL, mat=1)
        for y in np.arange(ly[y0]+.3, ly[y1]+1., .32):
            w.bar(u-.25, u+.25, y, y+.025, .19, .22, STEEL, mat=1)
        for y in np.arange(ly[y0]+2.3, ly[y1]+1., .9):
            for s in -.4, .4:
                w.bar(u+s-.015, u+s+.015, y, y+.05, .2, .9, STEEL, mat=1)
            w.bar(u-.4, u+.4, y, y+.05, .87, .9, STEEL, mat=1)
    wings = sh.union_all([v[0] for v in V if v[1] == 2])
    for a, b, o in edges(site):                             # ribbon windows of the rehearsal wing, lamps and drain pipes on the long walls
        w = Wall(m, a, b, out=o)
        for u in np.arange(6, w.L-3, 12.):
            w.bar(u-.06, u+.06, 0, ly[2]+.3, .02, .14, WHITE_D)
            w.bar(u+5.8, u+6.2, 4.7, 4.9, 0, .5, (70, 72, 74))
            w.bar(u+5.75, u+6.25, 4.62, 4.7, .2, .5, (250, 236, 200), light=26)
    east = [e for e in edges(sh.geometry.polygon.orient(site if site.geom_type == "Polygon" else max(site.geoms, key=lambda g: g.area))) if math.dist(*e[:2]) > 25]
    for a, b, o in east:                                    # loading gates and service doors with their canopies
        w = Wall(m, a, b, out=o)
        for u, wd, h in (w.L*.3, 4.2, 3.6), (w.L*.72, 1.3, 2.3):
            w.bar(u-wd/2, u+wd/2, -.5, h, 0, .06, (96, 100, 104))
            for y in np.arange(.2, h-.1, .3):
                w.quad(u-wd/2+.05, u+wd/2-.05, y, y+.04, .07, (70, 74, 78))
            w.bar(u-wd/2-.5, u+wd/2+.5, h+.25, h+.42, 0, 1.5, WHITE_D)
    m.write("osm_35867931_Macedonian_Radio_Television", "Македонска радио телевизија")


# ---------------------------------------------------------------------------------------------------- National Bank
SANDY, SANDY_D, LINE, SILL = (182, 168, 141), (157, 144, 119), (146, 132, 108), (138, 116, 88)
RAW, RAW_D = (150, 141, 121), (122, 113, 96)     # weathered concrete of the mansards


def form(w, u0, u1, v0, v1, d, step=.28):
    """Board marks of the formwork."""
    for y in np.arange(v0+step, v1-.05, step):
        w.quad(u0, u1, y, y+.02, d+.006, LINE)


def belt(w, u0, u1, v, F, k, c):
    """Concrete parapet all the way round, a brown sill and a ribbon of aluminium windows with coolers under it."""
    rng, L = c["rng"], u1-u0
    lo, hi = v+1.28, v+F-.12
    w.bar(u0-.03, u1+.03, v-.12, v+1.08, -.2, .14, SANDY, ends=L < 4)
    form(w, u0, u1, v-.12, v+1.08, .14)
    w.quad(u0, u1, v+1.08, lo, -.02, SILL, mat=1)
    panes(w, u0, u1, lo, hi, -.1, 1.15, (176, 172, 160), glass=(70, 88, 98), open_=rng, rows=(.72,))
    for u in np.arange(u0+2.9, u1-1, 2.9):
        w.quad(u-.02, u+.02, v-.12, v+1.08, .15, LINE)
    if L > 9:
        u = u0+L*.42
        w.bar(u-.28, u+.28, v+1.08, v+F-.12, -.12, .1, SANDY, ends=True)
    for i in range(round(L/3.2)):
        if rng.random() < .55:
            cooler(w, u0+1.2+i*3.2+rng.uniform(0, .8), v+.62)


def shaft(windows):
    def skin(w, u0, u1, v, F, k, c):
        """Stair tower: bare concrete with a joint at every floor; `windows` names the sides with the stacked slits."""
        L = u1-u0
        w.quad(u0, u1, v, v+F, 0, SANDY)
        form(w, u0, u1, v, v+F, 0, .42)
        for _ in range(int(L*.6)):                             # rain streaks below the joint
            u, d = c["rng"].uniform(u0+.3, u1-.3), c["rng"].uniform(.6, 2.4)
            w.m.face([w.at(u-.07, v+F-.05, .009), w.at(u+.07, v+F-.05, .009), w.at(u+.04, v+F-d, .009), w.at(u-.04, v+F-d, .009)], SANDY_D, (*w.n, 0)[0:1]+(0, w.n[1]))
        w.bar(u0, u1, v-.05, v+.05, 0, .05, SANDY_D, ends=False)
        if c["side"] in windows and L > 3:
            for a, b in (u0+L*.2, u0+L*.46), (u0+L*.54, u0+L*.8):
                w.bar(a-.15, a, v, v+F, 0, .25, SANDY)
                w.bar(b, b+.15, v, v+F, 0, .25, SANDY)
                panes(w, a, b, v+.7, v+F-.15, .03, .9, (150, 140, 118), glass=(70, 88, 98), rows=(.5,))
        elif c["top"] and L > 3:
            a = u0+L*.3
            w.bar(a-.1, a+2.1, v+.8, v+2.1, 0, .06, SANDY_D)
            for y in np.arange(v+.95, v+2., .17):
                w.bar(a, a+2., y, y+.09, .06, .1, (70, 64, 56), ends=False)
    return skin


def hat(m, f, u0, v0, u1, v1, cut, y, h, rng):
    """The weathered concrete mansard over a tower.  To the front and the back it leans out over a shadow gap with ribs and carries a deep
    strip of windows; the two other sides are fluted slopes with dormers."""
    def ringed(du, dv, c):
        return list(f.box(u0-du, v0-dv, u1+du, v1+dv, c).exterior.coords)[:-1]
    mid = f((u0+u1)/2, (v0+v1)/2)
    levels = [(.0, 0., 0., cut, None), (.9, 0., 0., cut, (58, 52, 46)), (1., .5, 1.9, cut, RAW_D), (1.7, .5, 1.9, cut, RAW), (h, -1.1, -.9, cut*.8, RAW)]
    R = [(y+a, ringed(du, dv, max(.6, c)), col) for a, du, dv, c, col in levels]
    for (ya, A, _), (yb, B, col) in zip(R, R[1:]):
        for i in range(len(A)):
            j = (i+1) % len(A)
            e = np.subtract(np.add(A[i], A[j])/2, mid)
            m.face([(A[i][0], ya, A[i][1]), (A[j][0], ya, A[j][1]), (B[j][0], yb, B[j][1]), (B[i][0], yb, B[i][1])], col, (e[0], -9*(yb-ya < .2), e[1]))
    top, low, y0, y1 = R[-1][1], R[-2][1], R[-2][0], R[-1][0]
    lid(m, sh.Polygon(top), y1, GRAVEL, 1)
    for i in range(len(low)):
        j = (i+1) % len(low)
        A, B, C, D = [np.array(p) for p in (low[i], low[j], top[j], top[i])]
        w = Wall(m, A, B, out=np.add(A, B)/2+(np.add(A, B)/2-mid)*9)
        L, deep = w.L, float((D-A) @ w.n)
        a0, b0 = float((D-A) @ w.t), float((C-A) @ w.t)     # where the slope's upper corners stand along the eaves
        nrm = np.array([w.n[0], .5, w.n[1]])
        P = lambda u, t, off=0.: w.at(u, y0+(y1-y0)*t, deep*t+off)
        def slab(a, b, t0, t1, off, col):                   # raised strip on the slope
            m.face([P(a, t0, off), P(b, t0, off), P(b, t1, off), P(a, t1, off)], col, nrm)
            for p, q, s in ((a, t0), (b, t0), (0, -1, 0)), ((a, t1), (b, t1), (0, 1, 0)), ((a, t0), (a, t1), (-w.t[0], 0, -w.t[1])), ((b, t0), (b, t1), (w.t[0], 0, w.t[1])):
                m.face([P(*p), P(*q), P(*q, off), P(*p, off)], col, s)
        front = abs(float(w.n @ f.n)) > .9 and L > 8
        edge = lambda t: (a0*t+.12, L+(b0-L)*t-.12)
        if front:
            a, b, t0, t1 = 2.2, L-2.2, .2, .66
            slab(.35, L-.35, .0, t0-.03, .3, RAW)
            slab(*edge(.99), t1+.03, .99, .3, RAW)
            for s, x in (1, a), (-1, b):                    # cheeks beside the strip
                q = [x, x-s*1.5] if s > 0 else [x, x+1.5]
                slab(min(q), max(q), t0-.03, t1+.03, .3, RAW_D)
            n = round((b-a)/1.25)
            for k in range(n):
                p, r = a+(b-a)*k/n, a+(b-a)*(k+1)/n
                m.face([P(p, t0, .03), P(r, t0, .03), P(r, t1, .03), P(p, t1, .03)], (70, 88, 98), nrm, mat=2, light=m.pane())
                slab(p-.05, p+.05, t0, t1, .16, (186, 182, 170))
            slab(a, b, t0+.3*(t1-t0), t0+.3*(t1-t0)+.02, .12, (186, 182, 170))
            for u in np.arange(.7, L-.4, .62):              # ribs under the eaves
                w.bar(u-.09, u+.09, y+.35, y+.98, -1.9, -.12, RAW_D)
            for u in np.arange(a0+.5, b0-.3, .55):          # dark streaks that run down from the edge
                t = .99-rng.uniform(.05, .28)
                m.face([P(u-.03, t, .31), P(u+.03, t, .31), P(u+rng.uniform(.1, .3), .985, .31), P(u-rng.uniform(.1, .3), .985, .31)], (96, 88, 74), nrm)
        else:
            for u in np.arange(.3, L-.1, .5):
                t = min(.985, (u-.1)/max(a0, .01) if a0 > .1 else .985, (L-u-.1)/max(L-b0, .01) if L-b0 > .1 else .985)
                if t > .1:
                    slab(u-.11, u+.11, .02, t, .09, RAW_D)
            if L > 12:
                for u in L*.3, L*.55, L*.78:
                    c = np.array(w.at(u, 0, deep*.5))
                    m.block(c[0], y0+.9, c[2], 1.9, 1.9, 2.2, RAW, yaw=f.yaw)
                    v = Wall(m, w.at(u-.95, 0, deep*.5+1.11)[::2], w.at(u+.95, 0, deep*.5+1.11)[::2], out=w.at(u, 0, 50)[::2])
                    panes(v, .2, 1.7, y0+1.25, y0+2.5, .01, .75, (150, 146, 134), glass=(70, 88, 98))
    plant(m, sh.Polygon(top), y1, rng, 5, SANDY)
    return y1


def skylight(m, f, u, v, a, b, y):
    """Glass pyramid on a kerb."""
    c = [f(u-a/2, v-b/2), f(u+a/2, v-b/2), f(u+a/2, v+b/2), f(u-a/2, v+b/2)]
    o = np.array(f(u, v))
    m.block(*[(o[0], y, o[1])[i] for i in range(3)], a+.3, .4, b+.3, SANDY_D, yaw=f.yaw)
    for p, q in zip(c, c[1:]+c[:1]):
        e = np.add(p, q)/2-o
        m.face([(p[0], y+.4, p[1]), (q[0], y+.4, q[1]), (o[0], y+.4+a*.35, o[1])], (70, 88, 98), (e[0], a*.5, e[1]), mat=2, light=m.pane())
        m.pipe((p[0], y+.42, p[1]), (o[0], y+.42+a*.35, o[1]), .05, .05, (176, 172, 160), n=4)
        m.pipe((p[0], y+.42, p[1]), (q[0], y+.42, q[1]), .05, .05, (176, 172, 160), n=4)


def bank():
    q, rng = ring(174464032), random.Random(5)
    m = Building(q)
    f = Frame(q[2], q[3])
    flip = f.back(q[1])[1] < 0                              # v towards the back of the plot
    if flip:
        f.n = -f.n
    R, cut = f.box, 2.6
    site = sh.Polygon(q)
    H = [4.6, 3.6]+[3.45]*12
    towers = [((16, 13, 40, 36), 12), ((42, 9, 66, 32), 11), ((70, 32, 93, 54), 8)]
    shafts = [((59, 32.5, 68, 41.5), 14, (2,)), ((31, 37, 40, 46), 13, (5, 6)), ((84, 54.5, 92.5, 62.5), 10, (2,))]
    vols = [(R(*t, cut), 2, n, belt, GRAVEL) for t, n in towers]+[(R(*t, 1.4), 0, n, shaft(s), SANDY_D) for t, n, s in shafts]
    def colonnade(w, u0, u1, v, F, k, c):                   # recessed ground floor and the mezzanine between the columns
        L = u1-u0
        if L < 2.5:
            return w.quad(u0, u1, v, v+F, 0, SANDY)
        if k == 0:
            w.quad(u0, u1, v-1, v+.25, -.0, SANDY_D)
            panes(w, u0, u1, v+.25, v+F-.5, -.02, 1.6, (70, 62, 52), open_=rng, rows=(.7,))
            w.quad(u0, u1, v+F-.5, v+F, 0, SANDY)
        else:
            belt(w, u0, u1, v, F, k, c)
    body = site.buffer(-2.4, join_style="mitre")
    for g in sh.get_parts(body):
        vols.append((g, 0, 1, colonnade, GRAVEL))
    vols.append((R(12, 8, 72, 42).intersection(body), 0, 2, colonnade, GRAVEL))
    vols.append((R(64, 26, 97, 62).intersection(body), 0, 2, colonnade, GRAVEL))
    lv = stack(m, vols, rng, H)
    for p, n in towers:
        hat(m, f, *p, cut, lv[n], 6.4, rng)
    for p, n, s in shafts:
        parapet(m, R(*p, 1.4), lv[n], .5, SANDY)
    # flat roof of the base all the way round: it leans over the pavement on square columns
    eave = site.buffer(.9, join_style="mitre")
    edge = eave.difference(body.buffer(-.05))
    plate(m, edge, lv[1]-.45, lv[1]+.75, SANDY)
    for a, b, o in edges(eave):
        w = Wall(m, a, b, out=o)
        form(w, 0, w.L, lv[1]-.45, lv[1]+.75, .0, .3)
        for u in np.arange(3, w.L, 3.):
            w.quad(u-.02, u+.02, lv[1]-.45, lv[1]+.75, .01, LINE)
    for a, b, o in edges(site.buffer(-.1, join_style="mitre")):
        w = Wall(m, a, b, out=o)
        k = max(1, round(w.L/5.2))
        for i in range(k+1):
            u = .5+(w.L-1.)*i/k
            w.bar(u-.4, u+.4, -1.2, lv[1]-.45, -.8, 0, SANDY)
    for g in sh.get_parts(sh.union_all([body]).difference(sh.union_all([v[0] for v in vols if v[2] > 1]).buffer(1))):
        plant(m, g, lv[1], rng, int(g.area/130), SANDY)
    for u, v in (80, 12), (88, 12), (80, 20), (88, 20), (48, 46), (48, 52), (78, 66), (88, 67), (70, 66), (8, 20), (8, 28), (8, 36):
        if site.buffer(-4).contains(sh.Point(f(u, v))):
            skylight(m, f, u, v, 3.2, 3.2, lv[1])
    for g in sh.get_parts(site.buffer(-1.6, join_style="mitre").boundary):     # railing and planters of the roof terrace
        rails(m, list(g.coords), lv[1]+.02)
    for a, b, o in edges(site.buffer(-3, join_style="mitre")):
        w = Wall(m, a, b, out=o)
        for u in np.arange(3, w.L-3, 7.5):
            w.bar(u-1.3, u+1.3, lv[1], lv[1]+.5, -.5, .1, SANDY_D)
            for k in range(6):
                x, _, z = w.at(u-1.05+.42*k, 0, -.2)
                r = rng.uniform(.2, .34)
                m.block(x, lv[1]+.45, z, r*1.5, r*2, r*1.5, rng.choice(((58, 78, 42), (70, 88, 48), (48, 66, 40))), yaw=rng.uniform(0, 3))
    # entrance on the boulevard: the canopy comes further out and a flag stands beside it
    w = Wall(m, q[2], q[3], out=f(50, -60))
    w.bar(36, 62, lv[1]-.45, lv[1]+.75, .8, 5.2, SANDY)
    for u in np.arange(37, 62, 6.):
        w.bar(u-.45, u+.45, -1.2, lv[1]-.45, 3.9, 4.8, SANDY)
    w.text("НАРОДНА БАНКА НА РЕПУБЛИКА СЕВЕРНА МАКЕДОНИЈА", 49, lv[1]-.12, .52, 5.2, 5.28, (64, 54, 42))
    for u in 33., 65., 67.5:
        x, _, z = w.at(u, 0, 4.5)
        m.pipe((x, -1, z), (x, 8.5, z), .06, .04, STEEL, n=8, mat=1)
        m.solid(x, z, .2, -1, 8)
        m.flag(x, 8.3, z, 1.2)
    for (a, b, c, d), n in towers[:2]:
        x, z = f((a+c)/2, (b+d)/2)
        mast(m, x, lv[n]+6.4, z, 4.5, red=n == 11)
    x, z = f(28, 22)
    m.pipe((x, lv[12]+6.4, z), (x, lv[12]+12, z), .05, .03, STEEL, n=6, mat=1)
    m.flag(x, lv[12]+11.8, z, 1.3)
    m.write("osm_174464032_National_Bank", "Народна банка")


# ---------------------------------------------------------------------------- Academy of Sciences and Arts, Macedonian Radio, library
GREEN, GREEN_D, PALE, PALE_D, SHADOW, DARKGLASS = (62, 78, 68), (44, 56, 50), (196, 188, 172), (168, 160, 144), (74, 64, 54), (46, 54, 56)


def flutes(w, u0, u1, v0, v1, pitch, deep, col, d=0., share=.55):
    """Vertical ribs of a concrete panel."""
    n = max(1, round((u1-u0)/pitch))
    s, r = (u1-u0)/n, share*(u1-u0)/n/2
    for i in range(n):
        u = u0+s*(i+.5)
        w.quad(u-r, u+r, v0, v1, d+deep, col)
        for e, q in (u-r, -1), (u+r, 1):
            w.m.face([w.at(e, v0, d), w.at(e, v1, d), w.at(e, v1, d+deep), w.at(e, v0, d+deep)], tuple(int(x*.9) for x in col), (w.t[0]*q, 0, w.t[1]*q))


def eaves(m, p, y, h, out, back, col, dark, pitch=.75, drop=.5):
    """Ribbed metal mansard round an outline: soffit, upright edge, slope with standing seams, flat lid."""
    low, top = p.buffer(out, join_style="mitre"), p.buffer(-back, join_style="mitre")
    A, B = [list(sh.geometry.polygon.orient(x).exterior.coords)[:-1] for x in (low, top)]
    lid(m, low.difference(p.buffer(-2.6)), y, (206, 200, 186), -1)
    for a, b in zip(A, A[1:]+A[:1]):
        i = A.index(a)
        c, d = [min(B, key=lambda q: math.dist(q, p_)) for p_ in (a, b)] if len(A) != len(B) else (B[i], B[(i+1) % len(B)])
        o = np.add(a, b)/2+np.array([b[1]-a[1], a[0]-b[0]])
        w = Wall(m, a, b, out=o)
        L = w.L
        w.quad(0, L, y, y+drop, 0, dark)
        uc, ud = [float(np.subtract(q, a) @ w.t) for q in (c, d)]
        deep = float(np.subtract(c, a) @ w.n)
        nrm = (w.n[0], .5, w.n[1])
        m.face([w.at(0, y+drop, 0), w.at(L, y+drop, 0), w.at(ud, y+h, deep), w.at(uc, y+h, deep)], col, nrm, mat=1)
        for u in np.arange(pitch/2, L, pitch):              # a seam ends at the hip
            t = min(1., u/max(uc, 1e-6) if uc > .01 else 1., (L-u)/max(L-ud, 1e-6) if L-ud > .01 else 1.)
            P = lambda s, e, k: w.at(u+s, y+drop+(h-drop)*e, deep*e+k)
            for q in ([P(-.045, 0, .09), P(.045, 0, .09), P(.045, t, .09), P(-.045, t, .09)], [P(-.045, 0, 0), P(-.045, 0, .09), P(-.045, t, .09), P(-.045, t, 0)],
                      [P(.045, 0, 0), P(.045, 0, .09), P(.045, t, .09), P(.045, t, 0)]):
                m.face(q, dark, nrm, mat=1)
    lid(m, top, y+h, (112, 114, 110), 1)


def mushroom(m, x, z, yaw, y0, y1, r=.42, reach=1.9, arms=(0, 1, 2, 3)):
    """Green pillar with a white ring, its concrete head spreads in curved brackets under the slab."""
    m.block(x, y0, z, 2*r, y1-y0-1.5, 2*r, GREEN, yaw=yaw)
    m.block(x, y0+(y1-y0)*.52, z, 2*r+.05, .28, 2*r+.05, (228, 226, 218), yaw=yaw)
    m.block(x, y1-1.5, z, 2*r+.08, 1.5, 2*r+.08, PALE, yaw=yaw)
    for k in arms:
        a = yaw+k*math.pi/2
        t, n = np.array([math.cos(a), math.sin(a)]), np.array([-math.sin(a), math.cos(a)])
        arc = [(r+(reach-r)*(1-math.cos(s)), y1-1.5+1.15*math.sin(s)) for s in np.linspace(0, math.pi/2, 6)]
        for s in (-1, 1):
            e = n*s*.24
            for (p, y), (q, yy) in zip(arc, arc[1:]):
                m.face([(x+t[0]*p+e[0], y, z+t[1]*p+e[1]), (x+t[0]*q+e[0], yy, z+t[1]*q+e[1]), (x+t[0]*q+e[0], y1, z+t[1]*q+e[1]), (x+t[0]*p+e[0], y1, z+t[1]*p+e[1])], PALE, (n[0]*s, 0, n[1]*s))
        for (p, y), (q, yy) in zip(arc, arc[1:]):
            A, B = [(x+t[0]*g+n[0]*s*.24, h, z+t[1]*g+n[1]*s*.24) for g, h in ((p, y), (q, yy)) for s in (-1, 1)][:2], [(x+t[0]*q+n[0]*s*.24, yy, z+t[1]*q+n[1]*s*.24) for s in (1, -1)]
            m.face([*A, *B], PALE_D, (t[0], -1, t[1]))


def academy():
    q, rng = ring(175407567), random.Random(8)
    m = Building(q)
    f = Frame(q[8], q[9])
    f.n = -f.n                                              # v to the north
    R, site = f.box, sh.Polygon(q)
    G, H1, H2, E = 3.9, 11.4, 12.6, 15.6                    # floor of the hall, soffit, floor and eaves of the upper storey
    hall, east = R(0, 0, 40, 34), R(39.9, 10.5, 60.5, 34)
    def glazed(w, u0, u1, v, F, k, c):
        L = u1-u0
        w.quad(u0, u1, v, v+.35, 0, PALE_D)
        panes(w, u0, u1, v+.35, v+F-.3, -.05, 1.7, GREEN_D, glass=DARKGLASS, rows=(.33, .66) if F > 5 else (.68,), open_=rng)
        w.quad(u0, u1, v+F-.3, v+F, 0, PALE)
        for u in np.arange(u0+1.7, u1, 3.4) if F > 5 else ():
            w.bar(u-.09, u+.09, v, v+F, 0, .3, GREEN_D)
    def ribbed(w, u0, u1, v, F, k, c):
        w.quad(u0, u1, v, v+F, 0, PALE)
        for a, b in zip(s := np.linspace(u0, u1, max(1, round((u1-u0)/3.1))+1), s[1:]):
            flutes(w, a+.12, b-.12, v+.1, v+F-.1, .36, .07, PALE)
            w.quad(a-.04, a+.04, v, v+F, .02, PALE_D)
        if u1-u0 > 6 and k == 1:
            for i, a in enumerate(s[1:-1]):
                if i % 2 == 0:
                    w.bar(a-.28, a+.28, v+.6, v+F-.5, .0, .1, SHADOW)
                    cooler(w, a+1.3, v+.5)
    floors = [G, H1-G, E-H1]
    vols = [(hall.buffer(-3, join_style="mitre"), 0, 1, glazed, None), (R(4.5, 4.5, 40, 34), 1, 2, glazed, None), (R(3, 3, 40, 34), 2, 3, glazed, None),
            (east.buffer(-2, join_style="mitre").union(R(39, 13, 46, 30)), 0, 3, glazed, None)]
    lv = stack(m, vols, rng, floors)
    for p, top, drop in (hall, E, 0), (east, E-1.8, 1):      # decks: thick concrete belts with their joints, soffits, beams
        for y, h, o in ((G-.3, 1.3, .5), (H1, 1.5, 1.3)) if not drop else ((G-.3, 1.2, .3), (H1-2.9, 1.2, .8)):
            b = p.buffer(o, join_style="mitre").difference((east if p is hall else hall).buffer(.02, join_style="mitre"))
            b = max(sh.get_parts(b), key=lambda g: g.area)
            plate(m, b, y, y+.35, (208, 202, 188), edge=PALE)
            for a, c, out in edges(b):
                w = Wall(m, a, c, out=out)
                if (east if p is hall else hall).buffer(.3).contains(sh.Point(np.add(a, c)/2)):
                    continue
                n = max(1, round(w.L/6.5))
                for i in range(n):                           # stepped balcony boxes
                    u0, u1 = w.L*i/n, w.L*(i+1)/n
                    w.bar(u0+.35, u1-.35, y+.05, y+h, -.25, .25 if i % 2 else .55, PALE)
                    w.quad(u0+.35, u1-.35, y+.35, y+h, -.25, PALE_D)
                    w.bar(u1-.35, min(w.L, u1+.35), y-.25, y+h-.3, -.3, .7, PALE_D)
                rails(m, [(w.at(0, 0, -.1)[0], w.at(0, 0, -.1)[2]), (w.at(w.L, 0, -.1)[0], w.at(w.L, 0, -.1)[2])], y+h, .35, SHADOW, 2.2)
    for u in (.9, 7.4, 13.9, 20.4, 26.9, 33.4, 39.4):        # pillars of the south and west fronts
        x, z = f(u, .9)
        mushroom(m, x, z, f.yaw, -1, H1, arms=(0, 2, 3) if u > 1 else (0, 3))
    for v in (7.4, 13.9, 20.4, 26.9):
        x, z = f(.9, v)
        mushroom(m, x, z, f.yaw, -1, H1, arms=(0, 1, 3))
    for u in (45.5, 52., 58.5):
        x, z = f(u, 11.6)
        mushroom(m, x, z, f.yaw, -1, H1-2.9, arms=(0, 2, 3))
    for u, v in (12., 5.2), (22., 5.2), (5.2, 14.):          # mosaic walls behind the glass hall
        x, z = f(u, v)
        m.block(x, G, z, 2.6 if v < 6 else .4, H1-G, .4 if v < 6 else 2.6, (164, 146, 118), yaw=f.yaw)
    for u in np.arange(1.5, 40, 2.6):                        # carved beam ends under the eaves
        x, z = f(u, .2)
        m.block(x, E-.75, z, .5, .7, 1.8, SHADOW, yaw=f.yaw)
    for v in np.arange(1.5, 34, 2.6):
        x, z = f(.2, v)
        m.block(x, E-.75, z, 1.8, .7, .5, SHADOW, yaw=f.yaw)
    eaves(m, hall, E, 4.6, 1.9, 1.6, GREEN, GREEN_D)
    eaves(m, max(sh.get_parts(east.difference(hall.buffer(1.9))), key=lambda g: g.area), E-1.8, 3.6, 1.5, 1.2, GREEN, GREEN_D)
    # the west wing stands on a dark base, the north part has three glazed storeys, a stair tower and a block with blue strips
    wing, north = R(-5.3, 16.4, 0, 33.4), sh.union_all([R(0, 34, 59.5, 59), R(0, 50, 48, 67.4)]).intersection(site.buffer(.3))
    tower, strips = R(21, 57, 31, 68.5), R(31, 59, 46, 69.2)
    vols = [(wing, 1, 3, ribbed, None), (wing.buffer(-1.2), 0, 1, glazed, None), (north, 0, 3, glazed, None), (tower, 0, 6, ribbed, GRAVEL), (strips, 1, 5, ribbed, GRAVEL)]
    stack(m, vols, rng, [3.9, 3.9, 3.9, 3.9, 3.9, 3.4])
    eaves(m, wing, 11.7, 3.2, .9, 1.1, GREEN, GREEN_D)
    eaves(m, max(sh.get_parts(north.difference(sh.union_all([tower, strips]).buffer(.9))), key=lambda g: g.area), 11.7, 3.4, .8, 1.3, GREEN, GREEN_D)
    for p, a0, a1, n in (tower, 3.9, 21.5, 3), (strips, 5.4, 18.8, 5):
        for a, b, o in edges(p):
            w = Wall(m, a, b, out=o)
            if w.n @ f.n > .9:                               # the road side: stacked blue windows
                for i in range(n):
                    u = w.L*(i+1)/(n+1)
                    w.bar(u-.75, u+.75, a0, a1, .05, .22, SHADOW)
                    panes(w, u-.62, u+.62, a0+.1, a1-.1, .24, .62, GREEN_D, glass=(66, 108, 150), rows=[k/8 for k in range(1, 8)], group=2)
            elif p is tower and w.L > 8:
                u = w.L*.72
                w.bar(u-.5, u+.5, a0, a1, .05, .2, SHADOW)
                panes(w, u-.4, u+.4, a0+.1, a1-.1, .22, .8, GREEN_D, glass=(66, 108, 150), rows=[k/8 for k in range(1, 8)])
    parapet(m, tower, 23.4-.5, .6, PALE)
    parapet(m, strips, 19.5, .5, GREEN)
    n = Wall(m, q[0], q[18], out=f(20, 120))                 # porch on the north road
    n.bar(8, 15, 3., 3.3, 0, 3.2, GREEN)
    for u in (8.3, 14.7):
        n.bar(u-.15, u+.15, -1, 3., 2.8, 3.1, GREEN_D)
    m.write("osm_175407567_MANU", "Македонска академија на науките и уметностите")


BRONZE, BRONZE_L, CREAM, CREAM_D = (54, 47, 42), (80, 71, 63), (214, 202, 178), (176, 163, 138)


def diamonds(w, u0, u1, v0, v1, size=.5, holes=()):
    """Cladding of little stone pyramids."""
    n, r = max(1, round((u1-u0)/size)), max(1, round((v1-v0)/size))
    a, b = (u1-u0)/n, (v1-v0)/r
    out = (w.n[0], 0, w.n[1])
    if holes:
        w.wall(v0, v1, holes, CREAM_D, u0, u1, depth=.3)
    for i in range(n):
        for j in range(r):
            u, v = u0+a*(i+.5), v0+b*(j+.5)
            if any(abs(u-h[0]) < h[2]/2+a*.45 and h[1]-b*.45 < v < h[1]+h[3]+b*.45 for h in holes):
                continue
            t, P = w.at(u, v, .16), [w.at(u-a/2, v-b/2), w.at(u+a/2, v-b/2), w.at(u+a/2, v+b/2), w.at(u-a/2, v+b/2)]
            for k, c in enumerate((.82, .95, 1.04, .95)):
                m_ = np.mean([P[k], P[(k+1) % 4], t], 0)-np.array(w.at(u, v, .05))
                w.m.face([P[k], P[(k+1) % 4], t], tuple(min(255, int(x*c)) for x in CREAM), m_+np.array(out)*.1)


def radio():
    q, rng = ring(175407550), random.Random(3)
    m = Building(q)
    site = sh.Polygon(q)
    def base(w, u0, u1, v, F, k, c):
        n = max(1, round((u1-u0)/2.9))
        holes = [(u0+(u1-u0)*(i+.5)/n, v+1.15, 1.7, 1.55, False) for i in range(n)] if u1-u0 > 5 else []
        w.quad(u0, u1, v-1, v+.2, .05, (150, 142, 126))
        diamonds(w, u0, u1, v+.2, v+F, .48, holes)
        for h in holes:
            w.surround(h, CREAM_D, .1, .05, sill=False)
            w.window(h, .28, cols=2, rows=(), frame=BRONZE_L)
    def slab_(w, u0, u1, v, F, k, c):
        L, n = u1-u0, max(1, round((u1-u0)/1.55))
        s = L/n
        w.quad(u0, u1, v, v+1.35, 0, BRONZE, mat=1)
        w.quad(u0, u1, v+F-.2, v+F, 0, BRONZE, mat=1)
        for y, e in (v+1.35, 1), (v+F-.2, -1):
            w.m.face([w.at(u0, y, 0), w.at(u1, y, 0), w.at(u1, y, -.14), w.at(u0, y, -.14)], BRONZE_L, (0, e, 0))
        panes(w, u0, u1, v+1.35, v+F-.2, -.14, s, BRONZE_L, glass=(64, 92, 108), open_=rng, rows=(.3,))
        for i in range(n):
            u, y = u0+s*(i+.5), v+.67
            w.quad(u0+s*i-.03, u0+s*i+.03, v, v+1.35, .03, BRONZE_L)
            P = [[(u+r*math.cos(a), y+r*math.sin(a)) for a in np.linspace(0, math.tau, 12, endpoint=False)] for r in (.42, .3)]
            for j in range(12):                              # the embossed ring in every plate
                e = (j+1) % 12
                w.m.face([w.at(*P[0][j], 0), w.at(*P[0][e], 0), w.at(*P[1][e], .07), w.at(*P[1][j], .07)], BRONZE_L, (w.n[0], .3*math.sin(j*.52), w.n[1]), mat=1)
            w.prism([tuple(p) for p in P[1]], .0, .07, BRONZE, mat=1)
            if rng.random() < .2:
                cooler(w, u, v+.72)
    def tower(w, u0, u1, v, F, k, c):
        L = u1-u0
        holes = [(u0+L/2+e, v+1.2, .8, 1.5, False) for e in (-.6, .6)] if L > 4.5 and c["side"] in (1, 3) else []
        diamonds(w, u0, u1, v, v+F, .48, holes)
        for h in holes:
            w.window(h, .28, cols=1, rows=(), frame=BRONZE_L)
    f = Frame(q[0], q[5])
    stairs = [f.box(-.2, 2, 5.5, 8.5), f.box(34.6, 36, 40.2, 43), f.box(8, 40.5, 15, 45.6)]
    stairs = [s.intersection(site.buffer(.4)) for s in stairs]
    body = site.buffer(-.5, join_style="mitre")
    court = f.box(13, 13, 27, 33)
    vols = [(body.difference(court), 0, 1, base, None), (body.difference(court), 1, 6, slab_, GRAVEL), (court, 0, 1, base, GRAVEL)]+[(s, 0, 7, tower, GRAVEL) for s in stairs]
    lv = stack(m, vols, rng, [4.]+[3.5]*5+[2.8])
    parapet(m, body.difference(court), lv[6], .6, BRONZE)
    for s in stairs:
        parapet(m, s, lv[7], .3, CREAM)
    plant(m, f.box(2, 14, 12, 40), lv[6], rng, 10, CREAM)
    plant(m, f.box(28, 2, 39, 34), lv[6], rng, 10, CREAM)
    x, z = f(20, 6)
    mast(m, x, lv[6], z, 11)
    for u, v, r in (30, 7, 1.5), (34, 12, 1.2):
        x, z = f(u, v)
        dish(m, x, lv[6], z, 1.7, r, .7)
    w = Wall(m, q[0], q[1], out=f(-60, 20))                  # entrance: canopy, glass doors, steps and the name
    u = w.L*.5
    w.bar(u-4.5, u+4.5, 3.3, 3.75, 0, 3.4, BRONZE)
    for e in (-4, 4):
        w.bar(u+e-.15, u+e+.15, -1, 3.3, 3., 3.3, BRONZE_L)
    w.bar(u-2.4, u+2.4, .2, 3., 0, .2, BRONZE_L)
    panes(w, u-2.3, u+2.3, .25, 2.9, .24, 1.15, CREAM, glass=(50, 62, 68))
    w.text("МАКЕДОНСКО РАДИО", u, 3.35, .32, 3.4, 3.46, CREAM)
    m.write("osm_175407550_Macedonian_Radio", "Македонско радио")


CLAY, BONE_D = (150, 74, 64), (170, 160, 142)


def library():
    q, rng = ring(35867836), random.Random(12)
    m = Building(q)
    site = sh.Polygon(q).buffer(0)
    if site.geom_type != "Polygon":
        site = max(site.geoms, key=lambda g: g.area)
    K, K_D = (196, 186, 166), (162, 152, 134)
    site = sh.simplify(site, .6)
    long_ = [e for e in edges(site) if math.dist(*e[:2]) > 14.5]
    loggia = [sh.LineString(e[:2]).buffer(2.3, cap_style="flat") for e in long_]
    cut = sh.union_all(loggia)
    def frame(w, u0, u1, v, F, k, c):
        """Concrete frame with brick panels and a strip of windows; dark glass behind the galleries."""
        L = u1-u0
        inner = cut.buffer(.3).contains(sh.Point(w.at((u0+u1)/2, 0, .2)[::2]))
        if k == 0:
            w.quad(u0, u1, v-1, v+1.1, 0, K)
            flutes(w, u0, u1, v-.4, v+1.05, .4, .06, K)
            panes(w, u0, u1, v+1.1, v+F-.5, -.1, 1.5, SHADOW, glass=DARKGLASS, open_=rng)
            w.quad(u0, u1, v+F-.5, v+F, 0, K_D)
        elif inner:
            w.quad(u0, u1, v, v+.5, 0, (110, 84, 62))
            panes(w, u0, u1, v+.5, v+F-.55, 0, 1.9, (96, 70, 50), glass=DARKGLASS, rows=(.7,), open_=rng)
            w.quad(u0, u1, v+F-.55, v+F, 0, (110, 84, 62))
        else:
            n = max(1, round(L/4.6))
            w.quad(u0, u1, v, v+1.95, -.12, CLAY)
            for y in np.arange(v+.45, v+1.9, .2):
                w.quad(u0, u1, y, y+.02, -.11, (178, 150, 136))
            panes(w, u0, u1, v+1.95, v+F-.3, -.16, 1.5, K_D, glass=DARKGLASS, open_=rng)
            w.bar(u0, u1, v+F-.3, v+F+.3, -.15, .1, K, ends=False)
            for i in range(n+1):
                u = min(max(u0+L*i/n, u0+.25), u1-.25)
                w.bar(u-.25, u+.25, v, v+F, -.15, .22, K)
            if rng.random() < .5:
                cooler(w, u0+L*rng.uniform(.2, .8), v+1.2)
    body = site.difference(cut)
    parts = [g for g in sh.get_parts(body) if g.area > 20]
    tall = [(g, 0, 4, frame, None) for g in parts]
    F = [4., 3.9, 3.9, 3.9]
    lv = stack(m, tall, rng, F)
    for g in parts:
        for s in range(1, 4):
            lid(m, site.difference(body), lv[s]-.02, K, 1) if g is parts[0] else None
            lid(m, site.difference(body), lv[s]-.35, (134, 88, 56), -1) if g is parts[0] else None
    for a, b, o in long_:                                    # galleries: slim posts, beams, a parapet of cast diamonds
        w = Wall(m, a, b, out=o)
        n = max(1, round(w.L/3.9))
        s = w.L/n
        for k in range(1, 4):
            w.bar(0, w.L, lv[k]-.45, lv[k]+.08, -.25, .1, K)
            for i in range(n):
                u = s*(i+.5)
                w.bar(u-s/2+.16, u+s/2-.16, lv[k]+.12, lv[k]+1.1, -.12, 0, K)
                for e in (-1, 1) if s > 3 else ():
                    x, y = u+e*s*.22, lv[k]+.61
                    for r, d, c in (.36, .07, K_D), (.2, .11, K):
                        w.prism([(x-r, y), (x, y-r), (x+r, y), (x, y+r)], 0, d, c)
                for e in np.linspace(-s*.42, s*.42, 7):
                    w.prism([(u+e-.12, lv[k]+.12), (u+e+.12, lv[k]+.12), (u+e, lv[k]+.3)], 0, .05, K_D)
        for i in range(n+1):
            u = min(max(s*i, .16), w.L-.16)
            w.bar(u-.16, u+.16, lv[1]-.5, lv[4], -.1, .28, K)
            w.bar(u-.3, u+.3, -1, lv[1]-.45, -.55, -.05, K)
    eaves(m, site, lv[4], 1.5, .35, .9, (74, 84, 92), (56, 64, 72), pitch=.9, drop=.15)
    plant(m, site.buffer(-3), lv[4]+1.5, rng, 16, K)
    x = max(long_, key=lambda e: math.dist(*e[:2]))
    w = Wall(m, *x[:2], out=x[2])
    u = w.L*.5
    w.bar(u-5, u+5, 3.1, 3.5, -.2, 3.2, K)
    for e in (-4.6, 4.6):
        w.bar(u+e-.2, u+e+.2, -1, 3.1, 2.7, 3.1, K)
    w.text("НАЦИОНАЛНА И УНИВЕРЗИТЕТСКА БИБЛИОТЕКА", u, 3.18, .25, 3.2, 3.25, SHADOW)
    m.write("osm_35867836_National_Library", "Национална и универзитетска библиотека")


BUILD = {"television": television, "bank": bank, "academy": academy, "radio": radio, "library": library}

if __name__ == "__main__":
    river.BUILD = BUILD
    river.main()
