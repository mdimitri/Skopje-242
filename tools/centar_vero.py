"""The shopping centre by the roundabout and the insurance tower on 11 Oktomvri, from photographs.  One photograph shows the centre's wall
on the car park (silver plates, a band of dark glass, the corner stair tower), one its atrium; the curved front is composed.

    python tools/centar_vero.py [name ...] [--world data/cache/world]
"""
import math
import random

import numpy as np
import shapely as sh

import centar_river as river
from centar_buildings import ring
from centar_facade import Building, Wall
from centar_gtc import plate
from centar_stack import STEEL, Frame, cooler, edges, lid, mast, panes, parapet, plant, rails, stack

GRAVEL = (128, 126, 122)
# ------------------------------------------------------------------------------------ the shopping centre
SILVER, SILVER_D, JOINT, NAVY, RED = (178, 182, 186), (162, 166, 170), (92, 96, 100), (28, 36, 50), (176, 34, 34)
G, MID, TOP = 5.4, 12.4, 17.4                               # shop floor, foot of the glass band, roof


def plates(w, u0, u1, v0, v1, holes=(), wide=2.4, high=1.05, d=0.):
    """Cladding of silver plates with open joints; `holes` are (u0, u1, v0, v1)."""
    w.quad(u0, u1, v0, v1, d, JOINT) if not holes else None
    us = np.linspace(u0, u1, max(1, round((u1-u0)/wide))+1)
    vs = np.linspace(v0, v1, max(1, round((v1-v0)/high))+1)
    if holes:                                               # openings end at a joint
        us, vs = [np.unique(np.r_[g, [x for h in holes for x in h[i:i+2] if g[0] < x < g[-1]]]) for g, i in ((us, 0), (vs, 2))]
    for a, b in zip(us, us[1:]):
        for c, e in zip(vs, vs[1:]):
            g = sh.box(a, c, b, e).difference(sh.union_all([sh.box(h[0], h[2], h[1], h[3]) for h in holes])) if holes else sh.box(a, c, b, e)
            for p in sh.get_parts(g):
                if p.area > .05:
                    x0, y0, x1, y1 = p.bounds
                    if holes:
                        w.quad(x0, x1, y0, y1, d, JOINT)
                    w.bar(x0+.02, x1-.02, y0+.02, y1-.02, d, d+.05, SILVER if (round(a*7+c*13) % 9) else SILVER_D, mat=1)


def band(w, u0, u1, rng):
    """Dark glass below the roof edge: two rows of panes in a fine black grid."""
    panes(w, u0, u1, MID, TOP, .08, 1.5, (20, 24, 30), glass=NAVY, rows=(.34, .67), bar=.05, group=4)
    w.bar(u0, u1, MID-.12, MID+.02, 0, .16, SILVER_D, ends=False, mat=1)
    w.bar(u0-.1, u1+.1, TOP, TOP+.34, -.4, .22, SILVER, mat=1)
    for u in np.arange(u0+6, u1-2, 11.):                    # floodlights on the roof edge
        w.bar(u-.03, u+.03, TOP+.34, TOP+1.1, .05, .11, STEEL, mat=1)
        w.bar(u-.22, u+.22, TOP+1., TOP+1.25, .08, .5, (70, 74, 78))
        w.bar(u-.18, u+.18, TOP+.96, TOP+1., .12, .46, (250, 240, 214), light=w.m.pane())


def lamp(m, x, z, yaw, h=8.5):
    m.pipe((x, -1, z), (x, h, z), .09, .06, (150, 128, 104), n=8, mat=1)
    m.solid(x, z, .2, -1, 3)
    c, s = math.cos(yaw), math.sin(yaw)
    for q in 1, -1:
        m.pipe((x, h-.1, z), (x+c*q*1.1, h+.35, z+s*q*1.1), .035, .03, STEEL, n=5, mat=1)
        m.block(x+c*q*1.4, h+.28, z+s*q*1.4, .8, .16, .3, (196, 196, 190), yaw=yaw)
        m.block(x+c*q*1.4, h+.24, z+s*q*1.4, .6, .04, .22, (255, 236, 200), yaw=yaw, light=m.pane())


def trolleys(m, f, u, v, n):
    """Row of pushed-together shopping trolleys in their shelter."""
    yaw = f.yaw
    for k in range(n):
        x, z = f(u+k*.28, v)
        for du, dv, y, sx, sy, sz in (0, 0, .95, .03, .05, .5), (0, -.24, .4, .03, .58, .03), (0, .24, .4, .03, .58, .03), (.3, -.24, .5, .6, .03, .03), (.3, .24, .5, .6, .03, .03), (.3, 0, .18, .8, .03, .03):
            a, b = f(u+k*.28+du, v+dv)
            m.block(a, y, b, sx, sy, sz, RED if y > .9 else (190, 194, 198), yaw=yaw, mat=1)
    L = n*.28+1.6
    for a in 0, L:
        for b in -.8, .8:
            x, z = f(u+a-.5, v+b)
            m.pipe((x, -.5, z), (x, 2.3, z), .035, .035, STEEL, n=6, mat=1)
    x, z = f(u+L/2-.5, v)
    m.block(x, 2.3, z, L+.3, .06, 2., (150, 170, 182), yaw=yaw, mat=2, light=0)
    for b in -.8, .8:
        x, z = f(u+L/2-.5, v+b)
        m.block(x, .5, z, L, .05, .05, STEEL, yaw=yaw, mat=1)


def dome(m, f, u, v, a, b, y):
    """Shallow glass roof of the atrium over a kerb, carried by a white space frame."""
    n, k = 28, 5
    P = lambda i, j: (*(lambda q: (q[0], y+1.2+4.2*(1-(j/k)**2), q[1]))(f(u+a*j/k*math.cos(math.tau*i/n), v+b*j/k*math.sin(math.tau*i/n))),)
    edge = sh.Polygon([f(u+a*math.cos(math.tau*i/n), v+b*math.sin(math.tau*i/n)) for i in range(n)])
    for A, B, o in edges(edge):
        w = Wall(m, A, B, out=o)
        w.bar(0, w.L, y, y+1.2, -.3, .1, SILVER, ends=False, mat=1)
    for j in range(k):
        for i in range(n):
            q = [P(i, j), P(i+1, j), P(i+1, j+1), P(i, j+1)] if j else [P(0, 0), P(i, 1), P(i+1, 1)]
            c = np.subtract(f(u+a*math.cos(math.tau*(i+.5)/n), v+b*math.sin(math.tau*(i+.5)/n)), f(u, v))*.02*(j+.5)
            m.face(q, (96, 122, 138), (c[0], 1, c[1]), mat=2, light=m.pane() if i % 3 == 0 else 0)
            m.pipe(P(i, j+1), P(i+1, j+1), .07, .07, (226, 228, 228), n=4, cap0=False, cap1=False)
            m.pipe(P(i, j), P(i, j+1), .07, .07, (226, 228, 228), n=4, cap0=False, cap1=False)
            if j:
                m.pipe(P(i, j), P(i+1, j+1), .035, .035, (226, 228, 228), n=3, cap0=False, cap1=False)


def vero():
    q, rng = ring(75602006), random.Random(3)
    m = Building(q)
    site = sh.Polygon(q)
    f = Frame(q[10], q[3])                                  # u along the south-east, v towards the roundabout
    if f.back(q[16])[1] < 0:
        f.n = -f.n
    half = lambda i, j: math.dist(q[i], q[j])
    num = {}
    for a, b, o in edges(site):
        i = min(range(len(q)), key=lambda k: math.dist(q[k], a)); j = min(range(len(q)), key=lambda k: math.dist(q[k], b))
        num[frozenset((i, j))] = (a, b, o)
    curved, runs = {11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22}, 0
    for key, (a, b, o) in num.items():
        w, e = Wall(m, a, b, out=o), sorted(key)
        L = w.L
        w.quad(0, L, -1.5, .5, 0, (96, 98, 100))
        w.bar(0, L, -1.5, .32, 0, .1, (120, 120, 118), ends=False)
        if set(e) <= curved and e != [0, 22]:               # the front on the roundabout: shop windows, upper glazing with fins
            n = max(1, round(L/6.4))
            us = np.linspace(0, L, n+1)
            for k, (s, t) in enumerate(zip(us, us[1:])):
                door = e in ([15, 16], [16, 17]) or (e == [20, 21] and k == n//2)
                panes(w, s+.35, t-.35, .32, 3.9, -.35, 1.45, (54, 58, 62), glass=(52, 66, 74), rows=(.72,), open_=rng, group=2)
                for u, r in (s+.35, 1), (t-.35, -1):
                    w.m.face([w.at(u, .32, 0), w.at(u, 3.9, 0), w.at(u, 3.9, -.35), w.at(u, .32, -.35)], SILVER_D, (w.t[0]*r, 0, w.t[1]*r))
                w.bar(s+.35, t-.35, 3.9, 4., -.35, 0, SILVER_D, ends=False)
                w.bar(s+.35, t-.35, .2, .32, -.35, .04, (120, 120, 118), ends=False)
                col = ((38, 88, 128), (176, 34, 34), (46, 50, 54), (196, 150, 52), (70, 110, 80))[rng.randrange(5)]
                w.bar(s+.6, t-.6, 4.1, 4.9, .05, .22, col)   # light boxes without a name
                w.bar(s+.6, t-.6, 4.02, 4.1, .1, .2, (252, 240, 216), light=m.pane())
                if door:
                    c = (s+t)/2
                    w.bar(c-2.4, c+2.4, .0, 3.3, -.3, .5, (196, 202, 206), ends=True, mat=1)
                    panes(w, c-2.2, c+2.2, .1, 3.1, .52, 1.1, (70, 74, 78), glass=(70, 92, 104))
                    w.text("ВЛЕЗ", c, 3.16, .3, .5, .54, (250, 250, 246), light=m.pane())
            for u in us:                                    # round pillars in front of the glass
                w.column(min(max(u, .3), L-.3), -1.2, G+1.2, .3, (196, 198, 198), d=.75, n=12)
            w.bar(-.2, L+.2, G-.4, G+.05, -.1, 1.3, SILVER, mat=1)          # canopy all along
            w.bar(-.2, L+.2, G-.46, G-.4, .2, 1.2, (230, 230, 226))
            for u in np.arange(1.2, L-.6, 2.4):
                w.bar(u-.16, u+.16, G-.5, G-.46, .55, .87, (255, 240, 214), light=m.pane())
            plates(w, 0, L, G+.05, G+1.9)
            panes(w, 0, L, G+1.9, MID-1.9, .02, 1.6, (60, 66, 72), glass=(70, 92, 108), rows=(.5,), open_=rng)
            for u in np.arange(.8, L, 1.6):                 # aluminium sun fins
                w.bar(u-.05, u+.05, G+1.8, MID-1.8, .06, .55, SILVER, mat=1)
            for y in G+1.8, MID-1.85:
                w.bar(0, L, y, y+.08, .06, .6, SILVER_D, ends=False, mat=1)
            plates(w, 0, L, MID-1.9, MID)
        else:
            holes = []
            if e == [2, 3]:                                 # the wall on the car park
                holes = [(L*.42, L*.42+13, .32, 3.3)] if f.back(a)[0] < f.back(b)[0] else [(L*.58-13, L*.58, .32, 3.3)]
            elif L > 40:
                holes = [(L*.3+30*k, L*.3+30*k+7.5, -.4, 4.2) for k in range(3) if L*.3+30*k+8 < L]
            elif L > 14:
                holes = [(L*.4, L*.4+4.2, -.4, 3.9)]
            plates(w, 0, L, .32, MID, holes)
            for s, t, c, d in holes:
                w.quad(s, t, c, d, -3.2, (34, 36, 40))      # deep dark opening with its guard rail and reveals
                w.m.face([w.at(s, d, 0), w.at(t, d, 0), w.at(t, d, -3.2), w.at(s, d, -3.2)], (70, 72, 74), (0, -1, 0))
                w.m.face([w.at(s, c, 0), w.at(t, c, 0), w.at(t, c, -3.2), w.at(s, c, -3.2)], (104, 104, 102), (0, 1, 0))
                for u, r in (s, 1), (t, -1):
                    w.m.face([w.at(u, c, 0), w.at(u, d, 0), w.at(u, d, -3.2), w.at(u, c, -3.2)], (84, 86, 88), (w.t[0]*r, 0, w.t[1]*r))
                if c > 0:
                    w.bar(s, t, c, c+.95, -.3, -.12, (206, 206, 200))
                    for u in np.arange(s+3.2, t-1, 3.2):
                        w.bar(u-.2, u+.2, c, d, -.9, -.5, (150, 150, 146))
                else:                                       # goods gates: half-drawn shutter, buffers, lamps
                    k = d-(d-c)*rng.uniform(.2, .55)
                    for y in np.arange(k, d-.02, .16):
                        w.bar(s, t, y, y+.13, -.6, -.52, SILVER_D, ends=False, mat=1)
                    for u in s+.3, t-.3:
                        w.bar(u-.15, u+.15, c, c+1.1, 0, .25, (226, 190, 40))
                    w.bar(s-.6, t+.6, d+.25, d+.45, 0, 2.2, SILVER_D, mat=1)
                    w.bar((s+t)/2-.3, (s+t)/2+.3, d+.15, d+.25, .8, 1.1, (255, 238, 206), light=m.pane())
            for u in np.arange(4., L-1, 12.):               # rain pipes
                if not any(s-.3 < u < t+.3 for s, t, *_ in holes):
                    w.bar(u-.07, u+.07, .3, MID, .05, .2, SILVER_D, mat=1)
            if L > 25 and e != [2, 3]:                      # escape doors
                for u in np.arange(8, L-3, 24.):
                    if not any(s-1.5 < u < t+1.5 for s, t, *_ in holes):
                        w.bar(u-.9, u+.9, .0, 2.3, .05, .12, (104, 110, 116))
                        w.bar(u-.01, u+.01, .0, 2.3, .12, .13, (50, 52, 54))
                        w.bar(u-.3, u+.3, 2.45, 2.65, .05, .12, (40, 150, 80), light=m.pane())
        band(w, 0, L, rng)
        if e == [2, 3] or e == [10, 11]:                    # the name without the brand, with its swash
            c = L*.5 if e == [2, 3] else L*.35
            w.text("ТРГОВСКИ", c, MID-1.1, 2.1, .1, .4, RED)
            w.text("ЦЕНТАР", c+1.5, MID-3.6, 1.9, .1, .4, RED)
            for k in range(14):
                t = k/13
                w.bar(c-7+16*t, c-7+16*(t+1/13), MID-4.3-.7*math.sin(t*math.pi), MID-4.05-.7*math.sin(t*math.pi), .1, .3, RED)
    roof = site.buffer(-.4)
    lid(m, roof, TOP, GRAVEL, 1)
    c = f.back(sh.Point(site.centroid).coords[0])
    dome(m, f, c[0]+2, c[1]+12, 25, 17, TOP)
    hole = sh.Polygon([f(c[0]+2+28*math.cos(t), c[1]+12+20*math.sin(t)) for t in np.linspace(0, math.tau, 24)[:-1]])
    plant(m, roof.buffer(-2).difference(hole), TOP, rng, 46, SILVER)
    for u, v, L, turn in (c[0]-20, c[1]-28, 34, 0), (c[0]+18, c[1]-32, 26, 0), (c[0]-33, c[1]+2, 30, 1), (c[0]+33, c[1]-4, 22, 1):   # coolers and ducts
        if roof.buffer(-3).contains(sh.Point(f(u, v))):
            x, z = f(u, v)
            m.block(x, TOP+.5, z, *((1., .9, L) if turn else (L, .9, 1.)), (176, 178, 178), yaw=f.yaw, mat=1)
            for k in np.arange(-L/2+2, L/2-1, 5.5):
                x, z = f(u+3, v+k) if turn else f(u+k, v+3)
                m.block(x, TOP, z, 4., 2.1, 2.2, (206, 208, 206), yaw=f.yaw)
                for s in -1, 1:
                    a, b = f.back((x, z)); a, b = f(a+s, b)
                    m.turned(a, b, [(.72, TOP+2.1), (.72, TOP+2.35), (.1, TOP+2.36)], (64, 68, 72), n=12, cap_bot=False)
    # corner stair tower beside the car park: plates, glass lantern on top, flat roof on a canopy
    p1, p2, p0 = np.array(q[1]), np.array(q[2]), np.array(q[0])
    t, n = (p1-p0)/math.dist(p0, p1), None
    n = (p1-p2)/math.dist(p1, p2)
    R = lambda a, b, c, d: sh.Polygon([p2+n*a+t*b, p2+n*c+t*b, p2+n*c+t*d, p2+n*a+t*d])
    T = R(-.3, -1, 8.6, 7.2)
    out = T.difference(site.buffer(.02))
    for g in sh.get_parts(out):
        for a, b, o in edges(g):
            if site.buffer(.1).contains(sh.Point(np.add(a, b)/2)):
                continue
            w = Wall(m, a, b, out=o)
            if w.L < .4:
                continue
            w.quad(0, w.L, -1.5, .5, 0, (96, 98, 100))
            plates(w, 0, w.L, .3, 10.6)
            panes(w, 0, w.L, 10.6, 13.2, .05, 1.3, (52, 58, 64), glass=(74, 96, 110), rows=(.5,))
            w.bar(-.5, w.L+.5, 13.2, 13.7, -1., .9, SILVER, mat=1)
            w.bar(-.1, w.L+.1, 4., 4.35, 0, 2.6, SILVER_D, mat=1)
            if w.L > 5:
                panes(w, w.L/2-1.6, w.L/2+1.6, .2, 2.9, .08, 1.07, (70, 74, 78), glass=(70, 92, 104))
                w.text("ВЛЕЗ", w.L/2, 3.2, .5, .06, .1, (236, 236, 230), light=m.pane())
        lid(m, g, 13.68, GRAVEL, 1)
    # the totem at the roundabout, trolley shelters, bicycle stands, flag poles
    a, b, o = num[frozenset((15, 16))]
    w = Wall(m, a, b, out=o)
    x, y, z = w.at(w.L+4, 0, 7.5)
    yaw = math.atan2(w.t[1], w.t[0])
    for s in -2.1, 2.1:
        m.pipe((x+w.t[0]*s, -1.5, z+w.t[1]*s), (x+w.t[0]*s, 17, z+w.t[1]*s), .2, .16, (196, 200, 202), n=10, mat=1)
        m.solid(x+w.t[0]*s, z+w.t[1]*s, .3, -1, 4)
    m.block(x, 12.6, z, 5.6, 3.1, .5, RED, yaw=yaw)
    m.block(x, 10.2, z, 5., 2., .4, (236, 236, 232), yaw=yaw)
    for side in 1, -1:
        v = Wall(m, *[(x+w.t[0]*s*side+w.n[0]*.25*side, z+w.t[1]*s*side+w.n[1]*.25*side) for s in (-2.8, 2.8)], out=(x+w.n[0]*90*side, z+w.n[1]*90*side))
        v.text("СКОПЈЕ 242", 2.8, 13.8, .68, .01, .08, (250, 250, 246), light=m.pane())
        v.text("ПАРКИНГ", 2.8, 10.9, .58, -.04, .03, (40, 78, 140))
    for i, (e, fr) in enumerate((((20, 21), .3), ((20, 21), .7), ((13, 14), .5), ((15, 16), .2))):
        a, b, o = num[frozenset(e)]
        w = Wall(m, a, b, out=o)
        g = Frame(w.at(w.L*fr-2, 0, 3.4)[::2], w.at(w.L*fr+2, 0, 3.4)[::2])
        trolleys(m, g, 0, 0, 9)
    a, b, o = num[frozenset((2, 3))]
    w = Wall(m, a, b, out=o)
    for u in np.arange(6, w.L, 18.):                        # lamps and painted bollards of the car park
        x, _, z = w.at(u, 0, 13)
        lamp(m, x, z, math.atan2(w.n[1], w.n[0]))
    for u in np.arange(1, w.L, 3.1):
        x, _, z = w.at(u, 0, 27)
        m.pipe((x, -1, z), (x, .95, z), .07, .07, (62, 48, 42), n=8)
        m.pipe((x, .72, z), (x, .84, z), .074, .074, (216, 170, 40), n=8)
    m.write("osm_75602006_Vero_Center", "Трговски центар")


# ------------------------------------------------------------------------------------ insurance towers, 11 Oktomvri 25
STONE, STONE_D, STONE_L, EDGE = (174, 146, 106), (150, 122, 84), (194, 168, 128), (92, 74, 58)
TONES = (STONE, STONE, STONE, (182, 154, 114), (182, 154, 114), (168, 138, 98), (180, 150, 106), (184, 160, 122), (162, 134, 96))
COPPER, PITCH = (132, 86, 68), (40, 40, 44)


def tiles(w, u0, u1, v, F, rng, holes=(), d=0.):
    """Sandstone plates in running colours round the openings (u, v, width, height)."""
    w.wall(v, v+F, [(*h, False) for h in holes], STONE, u0, u1, depth=.34, d=d, reveal=STONE_D)
    vs = np.linspace(v, v+F, max(1, round(F/.56))+1)
    cut = sh.union_all([sh.box(h[0]-h[2]/2, h[1], h[0]+h[2]/2, h[1]+h[3]) for h in holes]) if holes else sh.Polygon()
    for j, (c, e) in enumerate(zip(vs, vs[1:])):
        n = max(1, round((u1-u0)/1.25))
        us = np.unique(np.clip(np.r_[u0, u0+(np.arange(n+2)-(j % 2)*.5)*(u1-u0)/n, u1], u0, u1))
        for a, b in zip(us, us[1:]):
            if b-a < .05:
                continue
            for g in sh.get_parts(sh.box(a+.01, c+.01, b-.01, e-.01).difference(cut)):
                x0, y0, x1, y1 = g.bounds
                if g.area > .02 and abs(g.area-(x1-x0)*(y1-y0)) < 1e-4:
                    w.quad(x0, x1, y0, y1, d+.012, rng.choice(TONES))


def stone_bay(w, u0, u1, v, F, rng, upper):
    """Front between two stone edges: square windows in threes above, a recessed wall of copper and smoke glass below."""
    a, b = u0+.9, u1-.9
    if upper:
        n = max(2, round((b-a)/2.1))
        H = [(a+(b-a)*(i+.5)/n, v+.95, 1.25, 1.55) for i in range(n)]
        tiles(w, u0, u1, v, F, rng, H)
        for h in H:
            w.window((*h, False), .3, cols=1, rows=(.5,), frame=EDGE, glass=(92, 62, 54))
            if rng.random() < .12:
                cooler(w, h[0], h[1]-.72)
        return
    tiles(w, u0, a, v, F, rng)
    tiles(w, b, u1, v, F, rng)
    for u, r in (a, 1), (b, -1):
        w.m.face([w.at(u, v, 0), w.at(u, v+F, 0), w.at(u, v+F, -.8), w.at(u, v, -.8)], STONE_D, (w.t[0]*r, 0, w.t[1]*r))
    n = max(2, round((b-a)/1.3))
    c = np.linspace(a, b, n+1)
    w.quad(a, b, v, v+F, -.8, PITCH)
    for i in range(n):
        for y0, y1 in (v, v+1.2), (v+1.2, v+F):
            col = rng.choice((COPPER, (150, 112, 104), (92, 62, 54), (70, 66, 66))) if y0 == v else rng.choice(((92, 62, 54), (74, 70, 72), (120, 92, 88)))
            w.quad(c[i]+.03, c[i+1]-.03, y0+.03, y1-.03, -.77, col, mat=2, light=w.m.pane() if y0 > v else 0)
        w.bar(c[i]-.04, c[i]+.04, v, v+F, -.8, -.62, EDGE, mat=1)
    for y in v, v+1.2:
        w.bar(a, b, y-.03, y+.03, -.8, -.68, EDGE, ends=False, mat=1)
    if rng.random() < .35:
        cooler(w, rng.uniform(a+.6, b-.6), v+.3)


def stone_wall(w, u0, u1, v, F, rng, slots):
    """Blank stone with narrow slots: every floor has a pane, a deep ledge and the cooler that stands on it."""
    H = [(u, v, .75, F) for u in slots]
    tiles(w, u0, u1, v, F, rng, H)
    for u in slots:
        w.quad(u-.38, u+.38, v, v+1., -.28, STONE_D)
        panes(w, u-.38, u+.38, v+1., v+F-.15, -.3, .76, EDGE, glass=(64, 54, 52))
        w.bar(u-.85, u+.5, v+.5, v+.88, -.3, .75, STONE_D)
        if rng.random() < .8:
            w.bar(u-.62, u+.2, v+.88, v+1.44, .15, .48, (222, 222, 216))
            w.prism([(u-.28+.2*math.cos(a*math.pi/5), v+1.17+.2*math.sin(a*math.pi/5)) for a in range(10)], .48, .495, (70, 74, 78))


def notched(w, u0, u1, v, F, rng, ends):
    """Stair shaft: its corners are bitten out once a floor, with a small dark window in the bite."""
    a, b = u0+(.9 if ends[0] else 0), u1-(.9 if ends[1] else 0)
    tiles(w, a, b, v, F, rng)
    for p, q, on in (u0, a, ends[0]), (b, u1, ends[1]):
        if on:
            tiles(w, p, q, v, 1.5, rng)
            tiles(w, p, q, v+2.35, F-2.35, rng)
            w.quad(p, q, v+1.5, v+2.35, -.75, (54, 50, 50), mat=2, light=0)
            w.m.face([w.at(p, v+1.5, 0), w.at(q, v+1.5, 0), w.at(q, v+1.5, -.8), w.at(p, v+1.5, -.8)], STONE_L, (0, 1, 0))
            w.m.face([w.at(p, v+2.35, 0), w.at(q, v+2.35, 0), w.at(q, v+2.35, -.8), w.at(p, v+2.35, -.8)], STONE_D, (0, -1, 0))


def shopfront(near, rng):
    def skin(w, u0, u1, v, F, k, c):
        L = u1-u0
        mid = w.at((u0+u1)/2, 0, .6)
        if near.contains(sh.Point(mid[0], mid[2])):
            return
        if L < 2.5:
            return tiles(w, u0, u1, v-1.2, F+1.2, rng)
        w.quad(u0, u1, v-1.2, v+.45, 0, EDGE)
        panes(w, u0+.5, u1-.5, v+.45, v+F-.9, -.05, 1.5, EDGE, glass=(64, 58, 56), rows=(.74,), open_=rng)
        for a, b in (u0, u0+.5), (u1-.5, u1):
            tiles(w, a, b, v, F-.9, rng)
        w.bar(u0, u1, v+F-.9, v+F, 0, .25, STONE_L)
        for u in np.arange(u0+4, u1-2, 4.2):
            w.bar(u-.3, u+.3, v-1.2, v+F-.9, -.05, .3, STONE)
    return skin


def stone_tower(way, other, name, address, parts, entrance):
    """parts(f, site, U) -> [(outline, storeys, kind)], kind: bays, shaft."""
    q, rng = ring(way), random.Random(way)
    m = Building(q)
    site = sh.Polygon(q)
    near = sh.Polygon(ring(other)).buffer(.3)
    f = Frame(*parts.axis(q))
    if f.back(site.centroid.coords[0])[1] < 0:
        f.n = -f.n
    P = [(g, n, kind) for p, n, kind in parts(f, site) for g in sh.get_parts(p) if g.area > 4]

    def skin(kind, n):
        def draw(w, u0, u1, v, F, k, c):
            L = u1-u0
            mid = w.at((u0+u1)/2, 0, .6)
            if near.contains(sh.Point(mid[0], mid[2])) and k < 11:      # the sister tower stands against this wall
                return w.quad(u0, u1, v, v+F, 0, STONE_D)
            if kind == "shaft":
                return notched(w, u0, u1, v, F, rng, (u0 < .1 and L > 2.5, u1 > w.L-.1 and L > 2.5))
            facing = abs(float(w.n @ f.t)) > .8
            if L < 2.6:
                return tiles(w, u0, u1, v, F, rng)
            if facing or L > 12:
                if L > 12:                                  # long wall: a blank stretch with its slot, then the glazed part
                    s = u0+L*.3
                    stone_wall(w, u0, s, v, F, rng, [u0+L*.15, u0+L*.15+1.5])
                    return stone_bay(w, s, u1, v, F, rng, k >= n-3)
                return stone_bay(w, u0, u1, v, F, rng, k >= n-3)
            stone_wall(w, u0, u1, v, F, rng, [u0+L/2-.75, u0+L/2+.75] if L > 7.5 else [u0+L/2])
        return draw
    H = [4.4]+[3.3]*13
    vols = [(p, 1, n, skin(kind, n), GRAVEL) for p, n, kind in P]+[(site, 0, 1, shopfront(near, rng), GRAVEL)]
    lv = stack(m, vols, rng, H)
    for p, n, _ in P:
        over = sh.union_all([v[0] for v in P if v[1] > n] or [sh.Polygon()])
        for g in sh.get_parts(p.difference(over.buffer(.05))):
            if g.area > 4:
                parapet(m, g, lv[n], .95, STONE, cope=EDGE)
                plant(m, g, lv[n], rng, int(g.area/26), STONE_D)
    top = max(P, key=lambda v: v[1])
    x, z = top[0].centroid.coords[0]
    mast(m, x, lv[top[1]], z, 5.5)
    if entrance:
        entrance(m, f, q, rng)
    m.write(name, address)


def porch(m, f, q, rng):
    """Entrance on the street: porch on two piers with stairs, letters, lamps, flower tubs."""
    w = Wall(m, q[6], q[7], out=f(-50, 5))
    c = w.L/2
    w.bar(c-3.6, c+3.6, 3.5, 4.2, 0, 3., STONE_L)
    w.bar(c-3.5, c+3.5, 3.44, 3.5, .1, 2.9, (210, 200, 184))
    for u in c-3.1, c+3.1:
        w.bar(u-.35, u+.35, -1.2, 3.5, 2.2, 2.9, STONE)
    for k in range(4):
        w.bar(c-3.2, c+3.2, -1.4, .45-.15*k, 0 if k == 0 else 2.+.34*(k-1), 2.+.34*k, (150, 142, 130))
    w.text("ОСИГУРУВАЊЕ", c, 3.62, .46, 3., 3.07, (72, 52, 40))
    for u in c-1.6, c+1.6:
        w.bar(u-.25, u+.25, 3.38, 3.44, 1.2, 1.7, (255, 238, 206), light=m.pane())
    for u in c-4.6, c+4.6:
        x, _, z = w.at(u, 0, 2.5)
        m.turned(x, z, [(.5, -.6), (.62, .6), (.55, .62), (.5, .5)], (150, 142, 130), n=12)
        for k in range(5):
            m.ball((x+rng.uniform(-.25, .25), .75+rng.uniform(0, .25), z+rng.uniform(-.25, .25)), (0, 1, 0), .24, .24, .24, rng.choice(((62, 84, 46), (74, 96, 52))), st=4, sl=6)
    for e in -3.15, 3.15:
        A, B = w.at(c+e, 1.35, 2.), w.at(c+e, .85, 3.1)
        m.pipe(A, B, .03, .03, STEEL, n=6, mat=1)
        for p in A, B:
            m.pipe((p[0], p[1]-.9, p[2]), p, .025, .025, STEEL, n=5, mat=1)


def qb():
    def parts(f, site):
        U = max(f.back(p)[0] for p in site.exterior.coords)
        q = ring(38081114)
        wing = sh.Polygon([q[5], q[2], q[3], q[4]])
        s = U*.42
        return [(f.box(-.5, -9, s, 50).intersection(site).difference(wing), 11, "bays"), (f.box(s-.02, -9, U+5, 50).intersection(site).difference(wing), 9, "bays"), (wing, 13, "shaft")]
    parts.axis = lambda q: (q[7], q[0])
    stone_tower(38081114, 445298160, "osm_38081114_QB_Insurance_Tower", "11 Октомври 25", parts, porch)


def sister():
    """The stepped tower that leans on it: every step of the outline is a bay of its own, the shaft stands in the middle."""
    def parts(f, site):
        U = max(f.back(p)[0] for p in site.exterior.coords)
        V = max(f.back(p)[1] for p in site.exterior.coords)
        shaft = f.box(U*.44, V*.36, U*.62, V*.62).intersection(site)
        out, e = [], [0, .3, .62, 1.01]
        for i, n in enumerate((10, 12, 9)):
            out.append((f.box(U*e[i]-(.5 if i == 0 else .02), -3, U*e[i+1], V+3).intersection(site), n, "bays"))
        return [*out, (shaft, 13, "shaft")]
    def axis(q):
        other = sh.Polygon(ring(38081114))
        near = sorted(range(len(q)), key=lambda i: other.distance(sh.Point(q[i])))[:4]
        a, b = max(((i, j) for i in near for j in near), key=lambda ij: math.dist(q[ij[0]], q[ij[1]]))
        a, b = (a, b) if q[a][0] < q[b][0] else (b, a)
        return q[a], q[b]
    parts.axis = axis
    stone_tower(445298160, 38081114, "osm_445298160_QB_Stepped_Tower", "11 Октомври 25а", parts, None)


BUILD = dict(vero=vero, qb=qb, sister=sister)

if __name__ == "__main__":
    river.BUILD = BUILD
    river.main()
