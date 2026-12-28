"""Buildings of the core modelled from street photographs: MEPSO in its white colonnade, the palace behind the Opera,
the ELEM headquarters in Makedonija Street and the Daut Pasha Hammam; and the old ELEM offices beside MEPSO.

    python tools/centar_core.py [mepso palace elem elem_old hammam] [--world data/cache/world]
"""
import math
import random
import sys

import numpy as np
import shapely as sh

from centar_buildings import ring
from centar_facade import ROOT, Wall
from centar_ministries import pilaster, walls
from centar_museum import Model, shaft
from centar_river import statue

WHITE, CREAM, PALE = (232, 230, 224), (214, 204, 184), (222, 214, 198)
YELLOW, TRIM, STONE, STONE_D = (232, 206, 152), (236, 226, 202), (212, 192, 152), (196, 172, 132)
LEAD, METAL, BROWN, GLASS = (92, 90, 80), (84, 82, 84), (72, 46, 36), (44, 56, 70)
RELIEF, BRONZE, GREY = (208, 204, 196), (92, 68, 42), (128, 126, 122)
W = None


def ground(x, z):
    return float(W.th_v(np.array([x]), np.array([z]))[0])


def model(way):
    q = np.array(ring(way))
    h = W.th_v(*q.T)
    return Model(way, float(h.mean()), float(h.max())), float(h.min()-h.max())-.4     # height 0 is the highest corner


def dentils(w, u0, u1, v, h, d, col, pitch=.6, width=.3):
    n = max(1, round((u1-u0)/pitch))
    for k in range(n):
        c = u0+(u1-u0)*(k+.5)/n
        w.bar(c-width/2, c+width/2, v, v+h, 0, d, col)


def roof(m, q, v, col):
    m.prism([(a-m.cx, b-m.cz) for a, b in q], v+m.y-.12, v+m.y, col, bottom=False)


def floor(m, poly, col, lift=.05):
    """Paving that lies on the terrain."""
    x0, z0, x1, z1 = poly.bounds
    for x in np.arange(math.floor(x0), x1, 1.5):
        for z in np.arange(math.floor(z0), z1, 1.5):
            for g in sh.get_parts(sh.box(x, z, x+1.5, z+1.5) & poly).tolist():
                if g.geom_type != "Polygon" or g.area < .01:
                    continue
                p = list(g.exterior.coords)[:-1]
                p = [(a, ground(a, b)-m.base-m.y+lift, b) for a, b in p]
                for i in range(1, len(p)-1):
                    m.face([p[0], p[i], p[i+1]], col, (0, 1, 0))


def disc(w, u, v, r, d0, d1, col, n=14, **kw):
    w.prism([(u+r*math.cos(k*math.tau/n), v+r*math.sin(k*math.tau/n)) for k in range(n)], d0, d1, col, **kw)


def plaque(w, u, v, a, b, seed):
    """Sculpted relief a wide and b high whose middle is at u, v."""
    rng = random.Random(seed)
    w.bar(u-a/2-.18, u+a/2+.18, v-b/2-.18, v+b/2+.18, 0, .12, TRIM)
    w.bar(u-a/2, u+a/2, v-b/2, v+b/2, 0, .15, RELIEF)
    for _ in range(int(5+a*b*2.2)):
        x, y, z = w.at(u+rng.uniform(-.42, .42)*a, v+rng.uniform(-.44, .44)*b, .15)
        s = rng.uniform(.1, .24)
        w.m.ball((x, y, z), (0, 1, 0), s*rng.uniform(.8, 1.9), s, .13, RELIEF, st=4, sl=7)


def wreath(w, u, v, r):
    """Round window in a wreath of scrolls."""
    disc(w, u, v, r*1.75, 0, .1, TRIM, 16)
    disc(w, u, v, r*1.1, .1, .16, BROWN, 14)
    disc(w, u, v, r*.98, .16, .18, GLASS, 14, mat=2, light=w.m.pane())
    w.bar(u-.04, u+.04, v-r, v+r, .18, .22, BROWN, ends=False)
    w.bar(u-r, u+r, v-.04, v+.04, .18, .22, BROWN, ends=False)
    for k in range(12):
        a = math.tau*k/12
        w.m.ball(w.at(u+1.5*r*math.cos(a), v+1.5*r*math.sin(a), .14), (0, 1, 0), .27*r+.08*(k % 3 == 0), .3*r, .14, TRIM, st=4, sl=7)


# ---------------------------------------------------------------- MEPSO

def mepso():
    m, low = model(175288375)
    q = [np.array(p) for p in m.ring]

    def unit(i, j):
        return (q[j]-q[i])/np.linalg.norm(q[j]-q[i])
    a, b, D = unit(5, 6), unit(6, 0), 4.7
    c = np.array([q[0]+unit(0, 1)*D, q[1], q[2], q[3], q[4], q[5]+b*D, q[6]-a*D+b*D])     # the walls behind the colonnade
    TOP = 14.9
    front, side = Wall(m, q[5], q[6], q[6]-b*30), Wall(m, q[6], q[0], q[6]+a*30)
    spots = [(front, u) for u in np.linspace(1.5, front.L-1.6, 6)]+[(side, u) for u in np.linspace(1.6, side.L-1.6, 14)[1:]]
    for w, u in spots:
        x, _, z = w.at(u, 0, -1.6)
        yaw, g = math.atan2(*w.normal(0)[::-1]), ground(x, z)-m.base-m.y
        m.block(x, g-.2, z, 2.9, 1.0-g, 2.9, WHITE, yaw=yaw)
        m.block(x, .8, z, 3.05, .18, 3.05, WHITE, yaw=yaw)
        m.turned(x, z, [(1.4, .98), (1.45, 1.15), (1.38, 1.32), (1.2, 1.4), (1.25, 1.52), (1.1, 1.62)], WHITE, n=26, cap_bot=False, cap_top=False)
        shaft(m, x, z, [(1.6, 1.07), (7, 1.04), (TOP-1.7, .93)], WHITE, 40)
        m.turned(x, z, [(.94, TOP-1.72), (1.06, TOP-1.64), (.98, TOP-1.55), (1.12, TOP-1.35), (1.2, TOP-1.3), (1.4, TOP-.85), (1.48, TOP-.78),
                        (1.68, TOP-.35), (1.72, TOP-.1), (1.72, TOP)], WHITE, n=30, cap_bot=False)
        m.solid(x, z, 1.55, g+m.y, TOP+m.y)
    door = (spots[3][1]+spots[4][1])/2                       # between the fourth and the fifth column, as in the photograph
    for w, us in (front, [u for v, u in spots if v is front]), (side, [1.6]+[u for v, u in spots if v is side]):
        for k, (u0, u1) in enumerate(zip(us, us[1:])):       # low walls from pedestal to pedestal, open at the entrances
            if (w is front and u0 < door < u1) or (w is side and k % 4 == 2):
                continue
            x, _, z = w.at((u0+u1)/2, 0, -1.6)
            g = ground(x, z)-m.base-m.y
            w.bar(u0+1.4, u1-1.4, g-.3, .5, -1.85, -1.35, WHITE)
            w.bar(u0+1.4, u1-1.4, .5, .62, -1.95, -1.25, WHITE)
            w.quad(u0+1.4, u1-1.4, g-.3, .62, -1.85, WHITE)
            for u in np.arange(u0+1.7, u1-1.3, .5):
                x, _, z = w.at(u, 0, -1.6)
                m.solid(x, z, .3, g+m.y, .62+m.y)
    floor(m, sh.Polygon(q)-sh.Polygon(c).buffer(-.3), (190, 187, 180))
    # ---- entablature with the wide cornice
    for w in front, side:
        w.cornice(TOP, [(.75, 0), (.75, .07), (.12, .2)], WHITE, back=-3.2)
        w.bar(0, w.L, TOP+1.62, TOP+3.0, -3.2, .02, WHITE)
        w.cornice(TOP+3.0, [(.14, .2), (.4, .3)], WHITE, back=-3.2)
        dentils(w, 0, w.L, TOP+3.14, .36, .62, WHITE, .75, .36)
        w.cornice(TOP+3.54, [(.2, .9), (.42, 1.35), (.16, 1.5)], WHITE, back=-3.2)
        w.bar(0, w.L, TOP+4.32, TOP+5.5, -1.2, -.8, PALE)
    inner = sh.Polygon(q)
    for g in sh.get_parts(sh.box(*inner.bounds) & inner).tolist():
        roof(m, list(g.exterior.coords)[:-1], TOP+4.4, (170, 168, 164))
    for w, d in (front, -1), (side, -1):                     # the ceiling
        p = [w.at(0, TOP+.02, -3.), w.at(w.L, TOP+.02, -3.), w.at(w.L, TOP+.02, -D-.1), w.at(0, TOP+.02, -D-.1)]
        m.face(p, WHITE, (0, -1, 0))
    # ---- walls: windows in pairs over arches and little balconies
    area = sh.Polygon(c)
    for i in range(len(c)):
        p0, p1 = c[i], c[(i+1) % len(c)]
        e = p1-p0
        out = np.array([e[1], -e[0]])/np.linalg.norm(e)
        if area.contains(sh.Point((p0+p1)/2+out*.2)):
            out = -out
        w = Wall(m, p0, p1, (p0+p1)/2+out)
        portico = i in (5, 6)
        n = max(1, round(w.L/(4.9 if portico else 4.2)))
        s = w.L/n
        holes, doors = [], []
        gate = round((door-0)/front.L*n-.5) if i == 5 else -1
        for j in range(n):
            u = (j+.5)*s
            if j == gate:
                doors.append((u, low, 1.75, 4.1-low, True))
            else:
                holes.append((u, 1.0, 1.9, 2.5, True) if portico else (u, .9, 1.7, 1.8, False))
            for f in range(4):
                holes += [(u+x, 4.75+2.7*f, .95, 1.55, False) for x in (-.6, .6)]
        w.wall(low, TOP+.1 if portico else TOP+4.3, holes+doors, CREAM, depth=.28)
        for h in holes:
            w.window(h, .28, cols=2, rows=(.45,) if h[4] else (), frame=WHITE, glass=GLASS)
            if h[4]:
                w.archivolt(h, WHITE, .2, .12)
        for h in doors:
            w.bar(h[0]-.88, h[0]+.88, low, 3.2, -.28, -.2, BROWN)
            disc(w, h[0], 3.2, .88, -.28, -.2, BROWN, 18)
            w.archivolt(h, WHITE, .22, .12)
            for x in -1.45, 1.45:
                w.bar(h[0]+x-.2, h[0]+x+.2, low, 4.4, 0, .3, WHITE)
            w.bar(h[0]-1.9, h[0]+1.9, 4.4, 4.7, 0, .45, WHITE)
            w.prism([(h[0]-2., 4.7), (h[0]+2., 4.7), (h[0], 5.6)], 0, .4, WHITE)
            w.bar(h[0]+2.1, h[0]+4.1, .2, 3.4, 0, .08, WHITE)
            w.text("МЕПСО", h[0]+3.1, 2.8, .32, .08, .12, (52, 54, 60))
            for y in 2.3, 2., 1.7, 1.4:
                w.bar(h[0]+2.4, h[0]+3.8, y, y+.08, .08, .1, (90, 92, 98), ends=False)
        for j in range(n):
            u = (j+.5)*s
            if j != gate:
                w.balustrade(3.95, .7, WHITE, d=.3, u0=u-1.35, u1=u+1.35, pitch=2.7)
                w.bar(u-1.5, u+1.5, 3.75, 3.95, 0, .55, WHITE)
            for f in range(1, 4):
                w.bar(u-1.35, u+1.35, 4.5+2.7*f, 4.65+2.7*f, 0, .2, WHITE)
            w.bar(u-1.3, u-1.18, 4.75, 14.4, 0, .1, WHITE)
            w.bar(u+1.18, u+1.3, 4.75, 14.4, 0, .1, WHITE)
        for j in range(n+1):                                 # quoined strips between the windows
            u = min(max(j*s, .4), w.L-.4)
            for y in np.arange(.2, TOP-.5, .62):
                w.bar(u-.4, u+.4, y, y+.54, 0, .1, PALE)
        w.cornice(3.45, [(.12, .15), (.18, .28)], WHITE)
        if not portico:
            w.cornice(TOP, [(.3, .15), (1.8, .06), (.3, .3), (.5, .6), (.3, .8), (1.1, .1)], WHITE)
    m.write("osm_175288375_MEPSO", "МЕПСО", noSkirt=True, walls=[tuple(p) for p in c])


# ---------------------------------------------------------------- the palace behind the Opera

def palace():
    m, low = model(553068961)
    q = m.ring
    B, C, E = 7.65, 17.6, 20.1                               # belt over the arches, capitals of the giant order, its entablature

    def bay(w, c, s, pav):
        half = min(1.65, s/2-1.05)
        arch = (c, max(low, -.4), 2*half, 6.3-max(low, -.4), True)
        wins = [(c, 8.3, 1.9, 1.95, False), (c, 11.1, 1.9, 2.9, False)]
        return arch, wins

    def dress(w, c, s, pav, arch, wins):
        half = arch[2]/2
        w.window(arch, .45, cols=4, rows=(.42, .66), frame=BROWN, glass=GLASS)
        w.archivolt(arch, TRIM, .3, .14)
        w.bar(c-half, c+half, 3.75, 4.35, -.45, .05, TRIM)
        for x in (-half-.2, half+.2):
            w.bar(c+x-.2, c+x+.2, 4.2, 4.6, 0, .2, TRIM)
        for x in -s/2+.1, s/2-.1:                            # cartouches between the arches
            if .6 < c+x < w.L-.6:
                x0, y0, z0 = w.at(c+x, 5.4, .1)
                m.ball((x0, y0, z0), (0, 1, 0), .42, .68, .14, TRIM, st=6, sl=12)
        for h in wins:
            w.window(h, .3, cols=2, rows=(.35,), frame=BROWN, glass=GLASS)
            w.surround(h, TRIM, .16, .08, sill=False)
        w.bar(c-1.05, c+1.05, 10.35, 10.95, 0, .12, TRIM)
        for x in np.linspace(-.8, .8, 7):
            m.ball(w.at(c+x, 10.65, .12), (0, 1, 0), .13, .16, .08, TRIM, st=4, sl=6)
        for x in -1.4, 1.4:                                  # the small order round the windows
            w.column(c+x, 8.75, 5.35, .2, TRIM, d=.32, n=10)
        w.cornice(14.1, [(.2, .55), (.14, .7)], TRIM, c-1.75, c+1.75)
        wreath(w, c, 15.95, .74)
        w.bar(c-1.9, c+1.9, B, 8.7, 0, .75, TRIM)            # balcony with its little rail
        w.bar(c-2., c+2., 8.7, 8.82, 0, .85, TRIM)
        for x in np.linspace(-.62, .62, 8):
            w.bar(c+x-.04, c+x+.04, 7.95, 8.5, .75, .79, STONE_D)
        for x in -1.35, 1.35:
            m.ball(w.at(c+x, 8.2, .78), (0, 1, 0), .14, .2, .1, TRIM, st=4, sl=6)
        for x in -1.2, 1.2:
            w.bar(c+x-.2, c+x+.2, 6.6, 7.2, 0, .5, TRIM)

    def pair(w, u):
        for x in -.5, .5:
            if .3 < u+x < w.L-.3:
                w.bar(u+x-.42, u+x+.42, B, B+.35, 0, .85, TRIM)
                w.column(u+x, B+.35, C-B-.35, .36, TRIM, d=.42, n=12)
                for k in range(6):
                    a = math.pi*(k+.5)/6
                    w.bar(u+x-.36*math.cos(a)-.02, u+x-.36*math.cos(a)+.02, B+1, C-1, .42+.36*math.sin(a)-.02, .42+.36*math.sin(a)+.012, STONE, ends=False)
    area = sh.Polygon(q)
    for i, w in enumerate(walls(m, q)):
        if w.L < 10:
            parts = [(0, w.L, True)]
        else:                                                # a pavilion at either end, bays between them
            n = max(1, round((w.L-13)/5.6))
            s = (w.L-13)/n
            parts = [(0, 6.5, True), *((6.5+k*s, 6.5+(k+1)*s, False) for k in range(n)), (w.L-6.5, w.L, True)]
        bays = [(*bay(w, (a+b)/2, b-a, p), (a+b)/2, b-a, p) for a, b, p in parts]
        holes = [b[0] for b in bays]
        w.wall(low, B, holes, STONE, depth=.45)
        w.rustic(.3, 6.4, holes, STONE, d=.08, course=.55)
        w.bar(0, w.L, low, .3, 0, .12, STONE_D) if low > 0 else None
        w.wall(B, C, [h for b in bays for h in b[1]], YELLOW, depth=.3)
        for arch, wins, c, s, p in bays:
            dress(w, c, s, p, arch, wins)
        w.cornice(6.5, [(.12, .14), (.1, .2)], TRIM)
        w.cornice(7.1, [(.14, .3), (.16, .55), (.12, .65), (.13, .5)], TRIM)
        dentils(w, 0, w.L, 6.85, .25, .3, TRIM, .55, .26)
        for a, b, p in parts:
            pair(w, a if a > 0 else .75)
        pair(w, w.L-.75)
        w.cornice(C, [(.55, .5), (.5, .56), (.12, .7), (.6, .5)], TRIM)
        dentils(w, 0, w.L, C+1.77, .3, .95, TRIM, .6, .28)
        w.cornice(C+2.05, [(.22, 1.05), (.23, 1.2)], TRIM)
        # ---- attic: two storeys of windows, blind arches with reliefs over the pavilions
        F = 24.6
        att = [(c, 21.4, 1.7, 2.2, False) for _, _, c, s, p in bays if not p]
        w.wall(E, F, att, YELLOW, depth=.3)
        for a, b, p in parts:
            c = (a+b)/2
            if p:
                r = min(1.9, w.L/2-.7)
                w.prism([(c+r*math.cos(t), 21.2+r*math.sin(t)) for t in np.linspace(0, math.pi, 12)], 0, .08, RELIEF)
                w.archivolt((c, 19, 2*r, 2.2+r, True), TRIM, .3, .18, key=False)
                w.bar(c-r-.3, c+r+.3, 21., 21.2, 0, .2, TRIM)
                rng = random.Random(i*31+int(a))
                for _ in range(9):
                    t, k = rng.uniform(.25, 2.9), rng.uniform(.15, .8)*r
                    m.ball(w.at(c+k*math.cos(t), 21.25+k*math.sin(t), .1), (0, 1, 0), .28, .2, .12, RELIEF, st=4, sl=7)
            else:
                w.bar(a-.3, a+.3, E, F, 0, .22, TRIM)
        for h in att:
            w.window(h, .3, cols=2, rows=(), frame=BROWN, glass=GLASS)
            w.surround(h, TRIM, .18, .09)
        w.cornice(F, [(.2, .2), (.3, .35), (.22, .9), (.2, 1.)], TRIM)
        dentils(w, 0, w.L, F+.25, .24, .75, TRIM, .7, .3)
    upper = area.buffer(-1.5, join_style="mitre")
    p = list(sh.orient_polygons(upper).exterior.coords)[:-1]
    roof(m, q, 25.5, GREY)
    for w in walls(m, p):
        n = max(1, round(w.L/5.4))
        holes = [((k+.5)*w.L/n, 26.1, 1.6, 1.9, False) for k in range(n)] if w.L > 4 else []
        w.wall(25.4, 29., holes, YELLOW, depth=.3)
        for h in holes:
            w.window(h, .3, cols=2, rows=(), frame=BROWN, glass=GLASS)
            w.surround(h, TRIM, .18, .09)
        w.cornice(29., [(.2, .2), (.25, .7), (.2, .8)], TRIM)
    last = None
    for inset, y in ((0, 29.6), (.25, 30.9), (.9, 32.), (2., 32.8), (3.4, 33.1)):       # the dark barrel of the roof
        g = upper.buffer(-inset, join_style="mitre")
        g = max(sh.get_parts(g).tolist(), key=lambda e: e.area)
        now = (g, y)
        if last:
            a = [np.array(e) for e in list(sh.orient_polygons(last[0]).exterior.coords)[:-1]]
            b = [np.array(e) for e in list(sh.orient_polygons(g).exterior.coords)[:-1]]
            if len(a) == len(b):
                for k in range(len(a)):
                    j = (k+1) % len(a)
                    e = a[j]-a[k]
                    m.face([(a[k][0], last[1], a[k][1]), (a[j][0], last[1], a[j][1]), (b[j][0], y, b[j][1]), (b[k][0], y, b[k][1])], METAL,
                           (e[1], 1., -e[0]))
        last = now
    roof(m, list(last[0].exterior.coords)[:-1], last[1], METAL)
    # ---- domed towers over the two narrow ends, the bronze group over the street corner
    rng = random.Random(9)
    centre = np.array(area.centroid.coords[0])
    for i, j in (5, 0), (1, 2):
        a, b = np.array(q[i]), np.array(q[j])
        c = (a+b)/2
        c = c+(centre-c)/np.linalg.norm(centre-c)*4.
        o = math.atan2(*(((a+b)/2-c)[::-1]))
        r = 3.1
        for k in range(8):
            t = Wall(m, c+r*np.array((math.cos(o+(k-.5)*math.tau/8), math.sin(o+(k-.5)*math.tau/8))), c+r*np.array((math.cos(o+(k+.5)*math.tau/8), math.sin(o+(k+.5)*math.tau/8))),
                     c+9*np.array((math.cos(o+k*math.tau/8), math.sin(o+k*math.tau/8))))
            h = (t.L/2, 26.6, 1.0, 2.2, False)
            t.wall(25.5, 30.2, [h], YELLOW, depth=.25)
            t.window(h, .25, cols=2, rows=(.6,), frame=TRIM, glass=GLASS)
            t.surround(h, TRIM, .14, .08)
            t.bar(-.14, .14, 25.5, 30.2, 0, .16, TRIM)
            t.cornice(30.2, [(.2, .2), (.2, .4), (.2, .55)], TRIM)
        dome = [(3.2*math.cos(e), 30.8+3.6*math.sin(e)) for e in np.linspace(0, 1.35, 9)]
        m.turned(*c, dome, METAL, n=32, cap_bot=False)
        for k in range(8):
            e = math.tau*k/8
            m.block(c[0]+.55*math.cos(e), 34.3, c[1]+.55*math.sin(e), .16, 1.3, .16, TRIM, yaw=e)
        m.turned(*c, [(.8, 34.2), (.8, 34.4)], TRIM, n=16)
        m.turned(*c, [(.85, 35.6), (.8, 35.75), (.6, 36.1), (.2, 36.35), (.03, 36.9)], METAL, n=16)
        for s in -1, 1:                                      # bronze figures beside the tower
            e = o+s*1.15
            x, z = c+4.1*np.array((math.cos(e), math.sin(e)))
            if area.buffer(-.4).contains(sh.Point(x, z)):
                statue(m, x, 25.5, z, e, BRONZE, rng, h=3.1)
    c = (np.array(q[3])+np.array(q[4]))/2
    e = (centre-c)/np.linalg.norm(centre-c)
    x, z = c+e*8
    yaw = math.atan2(-e[1], -e[0])
    m.block(x, 32.6, z, 3.2, 1.5, 6.2, TRIM, yaw=yaw)
    m.block(x, 34.1, z, 3.6, .3, 6.8, TRIM, yaw=yaw)
    for s, h in ((0, 5.2), (-1.8, 4.5), (1.8, 4.5)):
        statue(m, x-e[1]*s, 34.4, z+e[0]*s, yaw, BRONZE, rng, h=h)
    m.write("osm_553068961_Centar", "Министерство, Стив Наумов 11", noSkirt=True)


# ---------------------------------------------------------------- ELEM, Makedonija Street

def elem():
    m, low = model(901984930)
    q = m.ring
    H = 23.
    for i, w in enumerate(walls(m, q)):
        street = i in (4, 5, 6)
        n = {4: 3, 5: 5, 6: 9}.get(i) or max(1, round(w.L/4.6))
        s = w.L/n
        big, mezz, high = [], [], []
        for k in range(n):
            u = (k+.5)*s
            if i == 4 and k == 2:
                pass
            elif i == 6 and k < 6:
                big.append((u, low+.35, 1.5 if k % 3 else 3.6, 5.6-low-.35, False))
            else:
                big.append((u, low+.35, min(2.3, s-1.6), 5.5-low-.35, True))
            mezz.append((u, 6.95, min(2.4, s-1.4), 1.6, False))
            if i == 5:
                high += [(u, 11.3, 1.7, 4.9, True), (u, 17.7, 1.8, 3.9, False)]
            elif not (i == 4 and k == 2):
                high += [(u, 11.2, min(2.3, s-1.6), 4.8, False), (u, 17.6, min(2.3, s-1.6), 4., False)]
        if i == 4:
            mezz.pop()
        w.wall(low, 9., big+mezz, STONE, depth=.4)
        w.rustic(low+.35, 6.1, big, STONE, d=.05, course=.62, dark=(218, 198, 160))
        w.rustic(6.6, 8.9, mezz, STONE, d=.05, course=.62, dark=(218, 198, 160))
        w.bar(0, w.L, low, low+.35, 0, .1, GREY)
        for h in big:
            w.window(h, .4, cols=4 if h[2] > 3 else 2, rows=(.32, .7), frame=BROWN, glass=GLASS)
            if h[4]:
                for k in range(9):                           # voussoirs in steps, a lion's head on the keystone
                    t = math.pi*(k+.5)/9
                    r0, r1, y = h[2]/2, h[2]/2+(.62 if k % 2 else .42), h[1]+h[3]-h[2]/2
                    w.prism([(h[0]+r*math.cos(t+d), y+r*math.sin(t+d)) for r, d in ((r0, -.165), (r1, -.165), (r1, .165), (r0, .165))], 0, .13, TRIM)
                w.prism([(h[0]-.28, 5.45), (h[0]+.28, 5.45), (h[0]+.45, 6.45), (h[0]-.45, 6.45)], 0, .24, TRIM)
                m.ball(w.at(h[0], 5.98, .26), (0, 1, 0), .24, .3, .16, TRIM, st=5, sl=8)
                for y in np.arange(low+.5, h[1]+h[3]-h[2]/2, .62):
                    for x in -1, 1:
                        a = h[0]+x*h[2]/2
                        b = a+x*(.5 if int(y/.62) % 2 else .32)
                        w.bar(min(a, b), max(a, b), y, y+.56, 0, .12, TRIM)
            else:
                w.surround(h, TRIM, .2, .1, sill=False)
                w.prism([(h[0]-.4, 5.6), (h[0]+.4, 5.6), (h[0]+.75, 6.3), (h[0]-.75, 6.3)], 0, .16, TRIM)
        for h in mezz:
            w.window(h, .4, cols=3, rows=(), frame=BROWN, glass=GLASS)
            w.surround(h, YELLOW, .18, .08)
        for k in range(1, n):
            u = k*s
            w.bar(u-.55, u+.55, 7.15, 8.25, 0, .09, TRIM)
            for r, d in (.42, .12), (.32, .15), (.2, .18), (.1, .22):
                disc(w, u, 7.7, r, .09, d, TRIM if r not in (.32, .1) else STONE_D, 14)
        w.cornice(6.3, [(.12, .14), (.14, .24)], TRIM)
        w.cornice(9., [(.14, .2), (.3, .25)], TRIM)
        dentils(w, 0, w.L, 9.15, .26, .6, TRIM, .52, .26)
        w.cornice(9.44, [(.14, .7), (.26, .95), (.1, 1.)], TRIM)
        # ---- the yellow storeys
        w.wall(9.9, H, high, YELLOW, depth=.35)
        w.bar(0, w.L, 9.94, 10.1, 0, .3, TRIM)
        for h in high:
            w.window(h, .35, cols=3, rows=(.25, .72) if h[3] > 4.5 else (.3,), frame=BROWN, glass=GLASS)
            if h[4]:
                w.archivolt(h, TRIM, .26, .16)
            elif h[1] < 15:
                w.surround(h, TRIM, .14, .1, sill=False)
                for x in -h[2]/2-.34, h[2]/2+.34:
                    w.column(h[0]+x, 10.95, 5.3, .15, TRIM, d=.2, n=8)
                w.bar(h[0]-h[2]/2-.65, h[0]+h[2]/2+.65, 16.25, 16.5, 0, .42, TRIM)
                w.prism([(h[0]-h[2]/2-.7, 16.5), (h[0]+h[2]/2+.7, 16.5), (h[0], 17.3)], 0, .36, TRIM)
            else:
                w.surround(h, TRIM, .2, .1, hood="flat" if i != 5 else None)
            if h[1] < 15:
                w.balustrade(10.1, .8, TRIM, d=.32, u0=h[0]-h[2]/2-.4, u1=h[0]+h[2]/2+.4, pitch=9)
        if i == 4:                                           # the bay of the reliefs of Saint Elijah
            u = 2.5*s
            w.prism([(u-1.25, low+.6), (u+1.25, low+.6), *[(u+1.25*math.cos(t), 4.2+1.25*math.sin(t)) for t in np.linspace(0, math.pi, 12)]], 0, .12, TRIM)
            plaque(w, u, 2.6, 1.9, 3.6, 5)
            plaque(w, u, 7.7, 2.3, 1.3, 6)
            plaque(w, u, 13.7, 2.1, 4.4, 7)
            plaque(w, u, 19.6, 2., 3.4, 8)
        for k in range(n+1):
            u = min(max(k*s, .8), w.L-.8)
            if i == 5:                                       # giant order of the front
                w.bar(u-.62, u+.62, 9.94, 11.3, 0, 1.15, YELLOW)
                w.bar(u-.72, u+.72, 11.3, 11.55, 0, 1.25, TRIM)
                w.column(u, 11.55, H-11.55, .47, TRIM, d=.6, n=16)
                for a in range(8):
                    t = math.pi*(a+.5)/8
                    w.bar(u-.47*math.cos(t)-.025, u-.47*math.cos(t)+.025, 12.4, H-1.3, .6+.47*math.sin(t)-.02, .6+.47*math.sin(t)+.012, STONE, ends=False)
            elif k in (0, n) or not street or k % 3 == 0:
                pilaster(w, u, 9.94, H, .45, TRIM, flutes=False)
        out = 1.1 if i == 5 else 0
        w.cornice(H, [(.35, out+.3), (.35, out+.36), (.12, out+.5), (.5, out+.3)], TRIM)
        dentils(w, 0, w.L, H+1.32, .3, out+.8, TRIM, .62, .3)
        w.cornice(H+1.62, [(.16, out+.9), (.34, out+1.2), (.12, out+1.3)], TRIM)
    area = sh.Polygon(q)
    roof(m, q, H+2.1, GREY)
    top = area.buffer(-1.6, join_style="mitre")
    for w in walls(m, list(sh.orient_polygons(top).exterior.coords)[:-1]):
        n = max(1, round(w.L/4.6))
        holes = [((k+.5)*w.L/n, H+2.9, 1.7, 1.6, False) for k in range(n)]
        w.wall(H+2., H+5.4, holes, YELLOW, depth=.3)
        for h in holes:
            w.window(h, .3, cols=2, rows=(), frame=BROWN, glass=GLASS)
            w.surround(h, TRIM, .18, .08)
        w.cornice(H+5.4, [(.16, .2), (.3, .6), (.16, .7)], TRIM)
    roof(m, list(top.exterior.coords)[:-1], H+5.95, GREY)
    # ---- the arch of Saint Elijah over the front
    w = list(walls(m, q))[5]
    Y, d = H+2.2, -3.
    w = Wall(m, w.at(0, 0, .2)[::2], w.at(w.L, 0, .2)[::2], w.at(w.L/2, 0, 9)[::2])
    back = Wall(m, w.at(0, 0, d)[::2], w.at(w.L, 0, d)[::2], w.at(w.L/2, 0, -20)[::2])
    c = w.L/2
    w.bar(c-7.6, c+7.6, Y, Y+.5, d, 0, TRIM)
    for g in w, back:
        for a, b in (c-7.6, c-2.2), (c+2.2, c+7.6):
            g.bar(a, b, Y+4.9, Y+5.9, 0, .1, TRIM)
        for a, b in (c-4.6, c-2.2), (c+2.2, c+4.6):
            g.quad(a, b, Y+5., Y+9.4, 0, YELLOW)
    for s in -1, 1:
        for u in 3.4,:                                       # piers with sunk panels
            a, b = c+s*u-1.2, c+s*u+1.2
            w.bar(a, b, Y+.5, Y+5., d, 0, YELLOW)
            back.quad(a, b, Y+.5, Y+5., 0, YELLOW)
            for g in w, back:
                g.surround((c+s*u, Y+1.1, 1.3, 3.3, False), TRIM, .12, .06, sill=False)
                g.bar(c+s*u-.7, c+s*u+.7, Y+7.2, Y+8.6, 0, .08, TRIM)
                disc(g, c+s*u, Y+7.9, .55, .08, .14, RELIEF, 14)
                disc(g, c+s*u, Y+7.9, .3, .14, .2, TRIM, 12)
        for u in 5.6, 7.0:
            for t in -.5, d+.5:
                w.column(c+s*u, Y+.5, 4.4, .33, TRIM, d=t, n=14)
        w.column(c+s*1.95, Y+.5, 4.4, .24, TRIM, d=-.4, n=12)
        a = sorted((c+s*4.6, c+s*7.6))
        w.bar(*a, Y+4.9, Y+5.9, d, 0, TRIM)
        w.bar(a[0]-.15, a[1]+.15, Y+5.9, Y+6.2, d-.2, .3, TRIM)
        back.quad(*a, Y+4.9, Y+5.9, 0, TRIM)
        x, _, z = w.at(c+s*6.3, 0, d/2)
        statue(m, x, Y+6.2, z, math.atan2(*w.n[::-1]), RELIEF, random.Random(4+s), h=2.2)
    hole = [(c+2.2*math.cos(t), Y+5.4+2.2*math.sin(t)) for t in np.linspace(0, math.pi, 17)]
    for g in w, back:                                        # the arch itself: wall over a half circle, with its soffit
        for (a, y0), (b, y1) in zip(hole, hole[1:]):
            g.prism([(a, y0), (b, y1), (b, Y+9.4), (a, Y+9.4)], -.3, .02, YELLOW)
        g.archivolt((c, Y+1, 4.4, 6.6, True), TRIM, .35, .16)
    for (a, y0), (b, y1) in zip(hole, hole[1:]):
        mid = np.subtract(w.at(c, Y+5.4), w.at((a+b)/2, (y0+y1)/2))
        m.face([w.at(a, y0, 0), w.at(b, y1, 0), w.at(b, y1, d), w.at(a, y0, d)], TRIM, mid)
    for s in -1, 1:
        e = Wall(m, w.at(c+s*4.6, 0, 0)[::2], w.at(c+s*4.6, 0, d)[::2], w.at(c+s*20, 0, d/2)[::2])
        e.quad(0, e.L, Y+5.9, Y+9.4, 0, YELLOW)
    w.bar(c-5., c+5., Y+9.4, Y+9.7, d-.3, .3, TRIM)
    dentils(w, c-5.1, c+5.1, Y+9.7, .3, .75, TRIM, .5, .26)
    w.bar(c-5., c+5., Y+9.7, Y+10., d-.3, .35, TRIM)
    w.bar(c-5.7, c+5.7, Y+10., Y+10.5, d-.9, .95, TRIM)
    x, _, z = w.at(c, 0, d/2)
    m.block(x, Y+.5, z, 2., .7, 2., TRIM, yaw=math.atan2(*w.n[::-1]))
    statue(m, x, Y+1.2, z, math.atan2(*w.n[::-1]), RELIEF, random.Random(12), h=4.2)
    m.write("osm_901984930_ELEM_Makedonija", "ЕЛЕМ, Македонија 27", noSkirt=True)


def elem_old():
    """Beige concrete panels, strips of windows with brown panels between them, a dark recessed ground floor."""
    m, low = model(175288373)
    q = m.ring
    panel, brown = (196, 186, 166), (104, 78, 58)
    n = 6
    for w in walls(m, q):
        k = max(1, round(w.L/3.1))
        s = w.L/k
        shops = [((j+.5)*s, low+.4, s-.5, 3.1-low-.4, False) for j in range(k)]
        w.wall(low, 3.4, shops, (92, 86, 80), depth=.5)
        for h in shops:
            w.window(h, .5, cols=2, rows=(.75,), frame=(60, 58, 56), glass=(40, 50, 60))
        w.bar(0, w.L, 3.4, 3.75, 0, .35, panel)
        for f in range(n):
            y = 3.75+f*3.2
            w.bar(0, w.L, y, y+1.2, -.2, .12, panel)
            for j in range(k):
                a = j*s
                h = (a+s*.36, y+1.2, s*.6, 1.6, False)
                w.reveal(h, 0, .2, panel, (150, 142, 126))
                w.window(h, .2, cols=2, rows=(), frame=(206, 204, 198), glass=(58, 92, 128))
                w.quad(a+s*.66, a+s, y+1.2, y+2.8, -.06, brown)
                w.quad(a, a+s*.06, y+1.2, y+2.8, -.06, brown)
                w.bar(a+s*.8, a+s*.86, y+1.2, y+2.8, -.06, .06, (128, 98, 72))
            w.bar(0, w.L, y+2.8, y+3.2, -.2, .05, (182, 172, 152))
        for u in .3, w.L-.3:
            w.bar(u-.3, u+.3, 3.75, 3.75+n*3.2, 0, .14, panel)
        w.cornice(3.75+n*3.2, [(.9, .16), (.12, .24)], panel, back=-.3)
        w.quad(0, w.L, 3.75+n*3.2, 4.65+n*3.2, -.3, panel)
    y = 3.75+n*3.2
    roof(m, q, y+.05, (128, 126, 122))
    rng = random.Random(2)
    room = sh.Polygon(q).buffer(-3)
    for _ in range(14):
        x0, z0, x1, z1 = room.bounds
        p = rng.uniform(x0, x1), rng.uniform(z0, z1)
        if room.contains(sh.Point(p)):
            m.block(p[0], y, p[1], *rng.choice(((2.6, 2.2, 3.2, panel), (1.2, 1., .8, (190, 192, 192)), (1.2, 1., .8, (190, 192, 192)))), yaw=.68)
    m.write("osm_175288373_ELEM", "Орце Николов, стара зграда на ЕЛЕМ", noSkirt=True)


# ---------------------------------------------------------------- Daut Pasha Hammam

def masonry(w, u0, u1, v0, v1, seed, holes=()):
    """Ottoman work: courses of rough stone between double courses of brick."""
    rng = random.Random(seed)
    w.wall(v0, v1, list(holes), (172, 156, 134), u0=u0, u1=u1, depth=.6)
    n = max(1, round((v1-v0)/.62))
    h = (v1-v0)/n
    for r in range(n):
        y = v0+r*h
        gaps = sorted((c-a/2, c+a/2) for c, lo, a, b, _ in holes if y+h > lo and y < lo+b)
        x = u0
        for g0, g1 in [*gaps, (u1, u1)]:
            if g0-x > .05:
                for d in .04, .13:
                    w.quad(x, g0, y+d, y+d+.05, .015, (158, 98, 72))
                u = x+.03
                while u < g0-.12:
                    e = min(g0-.02, u+rng.uniform(.3, .85))
                    if rng.random() < .3:                    # upright bricks between the stones
                        w.quad(u, min(e, u+.07), y+.23, y+h-.03, .015, (150, 92, 68))
                        u += .1
                        continue
                    g = rng.uniform(.8, 1.16)
                    col = rng.choice(((186, 172, 148), (168, 158, 142), (196, 184, 162), (150, 138, 122), (178, 154, 122)))
                    w.quad(u, e, y+.22+rng.uniform(0, .05), y+h-rng.uniform(.02, .06), rng.uniform(.02, .06), tuple(min(255, int(k*g)) for k in col))
                    u = e+.04
            x = max(x, g1)


def lead_dome(m, x, z, y, r, rise, drum, ribs, knobs=0, seed=1):
    """Octagonal drum, dome in lead sheets, a lantern and the round glass eyes of a bath."""
    R = r*1.1
    for k in range(8):
        a, b = math.tau*(k-.5)/8, math.tau*(k+.5)/8
        w = Wall(m, (x+R*math.cos(a), z+R*math.sin(a)), (x+R*math.cos(b), z+R*math.sin(b)), (x+2*R*math.cos((a+b)/2), z+2*R*math.sin((a+b)/2)))
        masonry(w, 0, w.L, y-.3, y+drum, seed*10+k)
        w.cornice(y+drum, [(.1, .1), (.12, .25)], LEAD)
    v = y+drum+.2
    m.turned(x, z, [(R+.1, v), (r, v+.12)], LEAD, n=32, cap_bot=False, cap_top=False)
    line = [(r*math.cos(t), v+.1+rise*math.sin(t)) for t in np.linspace(0, math.pi/2-.06, 10)]
    m.turned(x, z, line, LEAD, n=40, cap_bot=False)
    for k in range(ribs):
        a = math.tau*k/ribs
        o, t = np.array((math.cos(a), math.sin(a))), np.array((-math.sin(a), math.cos(a)))*.045
        for (r0, y0), (r1, y1) in zip(line[:-1], line[1:]):
            if r1 < r*.15:
                break
            p, q = np.array((x, z))+o*(r0+.045), np.array((x, z))+o*(r1+.045)
            m.face([((p-t)[0], y0+.03, (p-t)[1]), ((p+t)[0], y0+.03, (p+t)[1]), ((q+t)[0], y1+.03, (q+t)[1]), ((q-t)[0], y1+.03, (q-t)[1])],
                   (112, 110, 98), (o[0], 1, o[1]))
    top = v+.1+rise
    s = max(.6, r/5)
    m.turned(x, z, [(1.1*s, top-.18*s), (.5*s, top+.15*s)], (150, 148, 138), n=8, smooth=False, cap_bot=False, cap_top=False)
    m.turned(x, z, [(.42*s, top+.1*s), (.42*s, top+.5*s)], (60, 62, 62), n=8, smooth=False, cap_bot=False)
    m.turned(x, z, [(.62*s, top+.5*s), (.1*s, top+.85*s), (.02, top+1.1*s)], LEAD, n=8, smooth=False)
    for row, n in ((.45, knobs), (.9, max(0, knobs-4))):
        for k in range(n):
            a = math.tau*(k+.5*(row > .5))/max(1, n)
            c = (x+r*math.cos(row)*math.cos(a), v+.1+rise*math.sin(row), z+r*math.cos(row)*math.sin(a))
            m.ball(c, (0, 1, 0), .24, .2, .24, (84, 98, 92), st=4, sl=8)


def hammam():
    m, low = model(172171547)
    q = [np.array(p) for p in m.ring]
    long, wide = (q[2]-q[1])/np.linalg.norm(q[2]-q[1]), (q[0]-q[1])/np.linalg.norm(q[0]-q[1])
    L, B = float(np.linalg.norm(q[2]-q[1])), float(np.linalg.norm(q[0]-q[1]))

    def at(s, t):
        return tuple(q[1]+long*s+wide*t)
    D, high, lower = 15.2, 7.3, 4.7                          # depth of the two undressing halls, the eaves

    def block(pts, top, holes, seed, skip=()):
        for k, (a, b) in enumerate(zip(pts, pts[1:]+pts[:1])):
            if k in skip:
                continue
            c = np.mean([at(*p) for p in pts], 0)
            A, E = np.array(at(*a)), np.array(at(*b))
            n = np.array([(E-A)[1], -(E-A)[0]])
            n = n if n @ ((A+E)/2-c) > 0 else -n
            w = Wall(m, A, E, (A+E)/2+n)
            hs = holes.get(k, [])
            masonry(w, 0, w.L, low, top, seed+k, hs)
            for h in hs:
                w.quad(h[0]-h[2]/2, h[0]+h[2]/2, h[1], h[1]+h[3], -.55, (40, 44, 46), mat=2, light=m.pane())
                for x in np.linspace(-h[2]/2, h[2]/2, 4)[1:-1]:
                    w.bar(h[0]+x-.02, h[0]+x+.02, h[1], h[1]+h[3], -.4, -.36, (50, 48, 46), ends=False)
            for j in range(int(w.L/.3)):                     # brick teeth under the eaves
                w.bar(j*.3+.03, j*.3+.18, top-.16, top, 0, .14, (158, 98, 72), ends=False)
            w.cornice(top, [(.08, .22), (.14, .4)], (96, 82, 70))
            yield w
    halls = list(block([(0, 0), (D, 0), (D, B), (0, B)], high,
                       {0: [(9.8, 4.4, .75, 1.5, False)], 2: [(5, 4.4, .75, 1.5, False)], 3: [(4., 4.6, .75, 1.4, False), (B-4, 4.6, .75, 1.4, False)]}, 11))
    list(block([(D, .9), (L, .9), (L, B-.9), (D, B-.9)], lower, {1: [(7, 1.6, .7, 1.1, False), (18, 1.6, .7, 1.1, False)]}, 40, skip=(3,)))

    def lid(s0, s1, t0, t1, y, up):
        c = (s0+s1)/2, (t0+t1)/2
        e = .38
        o = [(s0-e, t0-e), (s1+e, t0-e), (s1+e, t1+e), (s0-e, t1+e)]
        for a, b in zip(o, o[1:]+o[:1]):
            p = [(*at(*a), y), (*at(*b), y), (*at(c[0]+(b[0]-c[0])*.4, c[1]+(b[1]-c[1])*.4), y+up), (*at(c[0]+(a[0]-c[0])*.4, c[1]+(a[1]-c[1])*.4), y+up)]
            m.face([(x, v, z) for x, z, v in p], LEAD, (0, 1, 0))
        p = [(*at(c[0]+(a[0]-c[0])*.4, c[1]+(a[1]-c[1])*.4), y+up) for a in o]
        m.face([(x, v, z) for x, z, v in p], LEAD, (0, 1, 0))
    lid(0, D, 0, B, high+.22, .7)
    lid(D, L, .9, B-.9, lower+.22, .6)
    lead_dome(m, *at(D/2, 7.3), high+.45, 5.5, 4.4, 2.0, 40, seed=1)
    lead_dome(m, *at(D/2, B-6.6), high+.45, 5.0, 4.1, 1.7, 36, seed=2)
    for s, t, r, rise, drum, k in ((20.2, 6.6, 3.5, 2.5, 1.3, 9), (20.2, B-6.6, 3.5, 2.5, 1.3, 9), (28.6, B/2, 4.3, 3.1, 1.9, 12), (28.4, 4.6, 2.3, 1.6, .8, 7),
                                   (28.4, B-4.6, 2.3, 1.6, .8, 7), (36.6, 6.2, 2.9, 2., .9, 8), (36.6, B-6.2, 2.9, 2., .9, 8), (36.8, B/2, 2.2, 1.5, .8, 7)):
        lead_dome(m, *at(s, t), lower+.45, r, rise, drum, 24, knobs=k, seed=int(s*3+t))
    w = halls[3]                                             # west front: door in a pointed frame, banners of the National Gallery
    c = w.L/2
    w.bar(c-1.7, c+1.7, low, 4.3, 0, .3, (196, 184, 162))
    w.prism([(c-1.05, low), (c+1.05, low), (c+1.05, 2.3), (c+.6, 3.0), (c, 3.4), (c-.6, 3.0), (c-1.05, 2.3)], .3, .32, (58, 40, 28))
    for x in -.5, .5:
        for y in .5, 1.6:
            w.bar(c+x-.35, c+x+.35, y, y+.85, .32, .36, (78, 54, 36))
    for u, s in (1.6, 1), (w.L-1.6, 2):
        w.bar(u-.75, u+.75, 1.2, 5.6, .06, .09, (40, 62, 112))
        w.text("УМЕТНИЧКА", u, 2.5, .15, .09, .11, (232, 228, 220))
        w.text("ГАЛЕРИЈА", u, 2.15, .15, .09, .11, (232, 228, 220))
        disc(w, u, 4.2, .5, .09, .11, (196, 74, 48), 16)
    m.write("osm_172171547_Daut_Pasha_Hammam", "Даут-пашин амам, Национална галерија", noSkirt=True)


BUILD = {"mepso": mepso, "palace": palace, "elem": elem, "elem_old": elem_old, "hammam": hammam}


def main():
    global W
    import os
    os.environ["SK242_ULTRA_BLD"] = "0"
    args, path = sys.argv[1:], str(ROOT/"data"/"cache"/"world")
    if "--world" in args:
        k = args.index("--world")
        path = args[k+1]
        del args[k:k+2]
    import world
    W = world.World(path)
    for name in args or BUILD:
        BUILD[name]()


if __name__ == "__main__":
    main()
