"""The counter hall of the Central Post Office, Janko Konstantinov's concrete lotus, modelled from photographs.

    python tools/centar_post.py [--world data/cache/world]
"""
import math

import numpy as np
import shapely as sh

import centar_river as river
from centar_buildings import ring
from centar_facade import Building, Wall
from centar_gtc import plate
from centar_ristic import Curve

RAW, RAW_D, RIB, FLOOR = (176, 166, 150), (150, 141, 127), (164, 154, 138), (178, 174, 166)
STEEL, GLASS, WINE, YELLOW, GRAVEL = (46, 44, 44), (40, 50, 56), (118, 66, 62), (236, 186, 32), (160, 156, 148)
SILL, EDGE = .45, 10.7                                      # floor of the hall, top of its roof


def blade(m, p, out, poly, half, col=RAW):
    """A slab of concrete that stands across the wall: outline in (metres outwards, height), `half` its half thickness."""
    out = np.array(out)/math.hypot(*out)
    t = np.array([-out[1], out[0]])
    at = lambda d, v, s: (p[0]+out[0]*d+t[0]*s, v, p[1]+out[1]*d+t[1]*s)
    for tri in sh.constrained_delaunay_triangles(poly).geoms:
        for s in -half, half:
            m.face([at(d, v, s) for d, v in tri.exterior.coords[:3]], col, (t[0]*s, 0, t[1]*s))
    c = list(poly.exterior.coords)
    for a, b in zip(c, c[1:]):
        n = np.array([b[1]-a[1], a[0]-b[0]])
        if poly.contains(sh.Point(np.add(a, b)/2+n/(np.hypot(*n)+1e-9)*.02)):
            n = -n
        m.face([at(*a, -half), at(*b, -half), at(*b, half), at(*a, half)], RAW_D if n[1] > abs(n[0]) else col, (out[0]*n[0], n[1], out[1]*n[0]))


def bend(points, thick):
    """A band of concrete along a curve that gets thinner or thicker: [(d, v), ...] and its half widths."""
    p = np.array(points, float)
    d = np.gradient(p, axis=0)
    n = np.column_stack((-d[:, 1], d[:, 0]))/np.hypot(*d.T)[:, None]
    k = np.asarray(thick)[:, None]
    return sh.Polygon([*(p+n*k), *(p-n*k)[::-1]]).buffer(0)


def flare(low=-1.):
    """Pillar that leans out under the roof and ends in a beak."""
    a = np.linspace(0, math.pi/2, 9)
    stem = [(.35, low), (.35, 3.), (.4, 6.)]+[(.4+2.7*(1-math.cos(q)), 6.+4.3*math.sin(q)) for q in a[1:]]
    body = bend(stem, [.75, .5, .42, *np.linspace(.42, .62, 8)])
    return body | sh.Polygon([(2.6, 9.1), (3.7, 8.7), (3.9, 9.6), (3.4, 10.95), (2.2, 10.95)]) | sh.Polygon([(-.6, 8.), (.6, 7.4), (2.8, 10.4), (-.6, 10.8)])


def petal():
    a = np.linspace(0, math.pi/2*.86, 11)
    stem = [(0, 10.2), (0, 12.6)]+[(5.6*(1-math.cos(q)), 12.6+5.4*math.sin(q)) for q in a[1:]]
    body = bend(stem, [.85, .6, *np.linspace(.58, .5, 10)])
    e = body.bounds
    return body | sh.Polygon([(e[2]-1.2, e[3]-1.15), (e[2]+.3, e[3]-1.5), (e[2]+.45, e[3]-.6), (e[2]+.1, e[3]+.05), (e[2]-1.1, e[3]+.05)])


def tube(w, u0, u1, v=9.1, r=1.35, n=14):
    """The ribbed half pipe under the roof edge."""
    sec = [(-.2, v+r)]+[(r*math.cos(q)*(1. if k % 2 else .93)+.1, v+r*math.sin(q)*(1. if k % 2 else .93)) for k, q in enumerate(np.linspace(math.pi/2, -math.pi/2, n))]+[(-.2, v-r)]
    c = w.cuts(u0, u1)
    for a, b in zip(c, c[1:]):
        o = w.normal((a+b)/2)
        for (d0, v0), (d1, v1) in zip(sec, sec[1:]):
            m0 = ((d0+d1)/2, (v0+v1)/2-v)
            w.m.face([w.at(a, v0, d0), w.at(b, v0, d0), w.at(b, v1, d1), w.at(a, v1, d1)], RIB, (o[0]*m0[0], m0[1]+1e-6, o[1]*m0[0]))


def ribs(w, u0, u1, v0, v1, holes=(), step=.42, d=.09):
    """Vertical board marks."""
    n = round((u1-u0)/step)
    for k in range(n):
        u = u0+(k+.5)*(u1-u0)/n
        gap = sorted((h[1]-.15, h[1]+h[3]+.15) for h in holes if abs(u-h[0]) < h[2]/2+.1)
        v = v0
        for a, b in [*gap, (v1, v1)]:
            if a-v > .1:
                w.bar(u-.1, u+.1, v, a, 0, d, RIB, ends=False)
            v = max(v, b)


def eye(w, u, v, r=.62):
    """Round window under a concrete brow."""
    a = np.linspace(0, math.tau, 21)[:-1]
    ring_ = lambda k: [(u+k*math.cos(q), v+k*math.sin(q)) for q in a]
    for (p, q), (s, t) in zip(zip(ring_(r), ring_(r)[1:]+ring_(r)[:1]), zip(ring_(r*1.45), ring_(r*1.45)[1:]+ring_(r*1.45)[:1])):
        w.prism([p, q, t, s], 0, .42, RAW_D)
    w.prism(ring_(r), 0, .06, GLASS, mat=2, light=w.m.pane())
    w.bar(u-r*2.1, u+r*2.1, v-.1, v+.1, 0, .34, RAW_D)
    w.prism(ring_(r*.45), .06, .1, STEEL)


def glazing(w, u0, u1, v0=SILL, v1=7.9):
    n = max(1, round((u1-u0)/1.3))
    for k in range(n):
        a, b = u0+(u1-u0)*k/n, u0+(u1-u0)*(k+1)/n
        w.quad(a, b, v0, v1, 0, GLASS, mat=2, light=w.m.pane())
        w.bar(a-.05, a+.05, v0, v1, 0, .14, STEEL, ends=False)
    for v in (v0, 2.75, 5.3, v1-.1):
        w.bar(u0, u1, v, v+.1, 0, .1, STEEL, ends=False)
    w.quad(u0, u1, -1.5, v0, 0, RAW_D)


def dome(m, x, z, y, r, high, n=12):
    prof = [(r*math.cos(a), y+high*math.sin(a)) for a in np.linspace(0, math.pi/2*.93, 8)]
    m.turned(x, z, [(r+.5, y-.7), (r+.5, y), (r, y+.05)], RAW, n=n*2, cap_bot=False, cap_top=False)
    m.turned(x, z, prof, WINE, n=n*2, cap_bot=False, mat=2, light=m.pane())
    for k in range(n):
        q = math.tau*k/n
        for (r0, v0), (r1, v1) in zip(prof, prof[1:]):
            m.pipe((x+r0*math.cos(q), v0, z+r0*math.sin(q)), (x+r1*math.cos(q), v1, z+r1*math.sin(q)), .14, .12, (214, 206, 192), n=5, cap0=False, cap1=False)


def post():
    q = [np.array(p) for p in ring(32490009)]
    m = Building(ring(32490009))
    own = sh.Polygon(q)
    rim = np.array([q[k] for k in (*range(26, 34), *range(41, 49), *range(60, 66), *range(12, 16))])
    A = np.column_stack((2*rim, np.ones(len(rim))))          # the circle of the hall
    s = np.linalg.lstsq(A, (rim**2).sum(1), rcond=None)[0]
    c = s[:2]
    far = c+0.
    curve = lambda *ks: Curve(m, [q[k % 75] for k in ks], q[ks[len(ks)//2] % 75]+(q[ks[len(ks)//2] % 75]-far)*2)

    def hall(w, piers, doors=False):
        glazing(w, 0, w.L)
        tube(w, 0, w.L)
        for f in piers:
            for e in (-.75, .75) if 1.5 < f*w.L < w.L-1.5 else (0,):
                u = min(max(f*w.L+e, .3), w.L-.3)
                p = w.at(u, 0)
                blade(m, (p[0], p[2]), w.normal(u), flare(), .3)

    east = curve(*range(41, 49))                             # the entrance side, left of the drum
    hall(east, (.02, .5))
    north = curve(*range(60, 67))
    hall(north, (.03, .5, .97))
    west = curve(74, 75, 76, 77)
    hall(west, (.05, .95))
    hall(curve(*range(11, 17)), (.08, .92))
    for ks in (range(34, 42), range(66, 75)):                # the two bays that curve inwards
        w = Curve(m, [q[k % 75] for k in ks], c)
        if np.dot(w.normal(w.L/2), np.array(w.at(w.L/2, 0)[::2])-c) < 0:
            w.n = -w.n
        glazing(w, 0, w.L)
        w.bar(0, w.L, 7.9, EDGE-.1, 0, .35, RAW)

    # the closed quarter: ribbed wall with eyes and a parapet that swoops down to the street
    w = curve(*range(25, 35))
    w.wall(-1.5, EDGE, (), RAW)
    holes = [(w.L*f, v-1., 2.7, 2., False) for f in (.16, .3, .44) for v in (2.6, 6.2)]
    ribs(w, 0, w.L, -1., EDGE-.2, holes)
    for h in holes:
        eye(w, h[0], h[1]+1.)
    for a, b in zip(np.linspace(.5, .98, 14), np.linspace(.5, .98, 14)[1:]):
        g = lambda f: 1.1+9.9*((1-(f-.5)/.48)**2.2)
        w.prism([(w.L*a, -1.5), (w.L*b, -1.5), (w.L*b, g(b)), (w.L*a, g(a))], 1.5, 1.9, RAW)
        w.prism([(w.L*a, g(a)-.12), (w.L*b, g(b)-.12), (w.L*b, g(b)+.08), (w.L*a, g(a)+.08)], 1.4, 2., RAW_D)
        w.prism([(w.L*a, -1.5), (w.L*b, -1.5), (w.L*b, g(b)-.12), (w.L*a, g(a)-.12)], 0, 1.5, RAW_D) if a > .9 or a < .54 else None

    # the drum with half-round windows and its own small dome
    w = curve(*range(48, 61))
    top = 11.6
    n = 7
    hs = [((k+.5)*w.L/n, 6.7, 2.7, 1.35, True) for k in range(n)]
    w.wall(-1.5, top, hs, RAW, depth=.5)
    for h in hs:
        w.window(h, .45, cols=3, rows=(), frame=STEEL, glass=GLASS)
    ribs(w, 0, w.L, 6.2, top-.1, hs)
    ribs(w, 0, w.L, -1., 5.1)
    for k in range(n*3):
        u = (k+.5)*w.L/n/3
        w.prism([(u+.26*math.cos(a), 5.65+.26*math.sin(a)) for a in np.linspace(0, math.tau, 13)[:-1]], 0, .02, RAW_D)
    for v in 5.1, 6.1, 2.4:
        w.bar(0, w.L, v, v+.08, 0, .12, RAW_D, ends=False)
    w.bar(0, w.L, top, top+.25, -.5, .06, RAW_D)
    drum = sh.Polygon([q[k] for k in range(48, 61)])
    e = np.array(drum.centroid.coords[0])
    plate(m, drum, top-.2, top-.1, GRAVEL)
    dome(m, *e, top+.4, 3.6, 2.3)

    # two slim stair towers with slots and round holes
    for ks in (range(2, 12), range(16, 26)):
        w = curve(*ks)
        high = 13.4
        slot = (w.L*.5, 2.2, .7, 9.4, False)
        w.wall(-1.5, high, [slot], RAW, depth=.5)
        w.window(slot, .4, cols=1, rows=(.2, .4, .6, .8), frame=STEEL, glass=GLASS)
        ribs(w, 0, w.L, -1., high-.1, [slot], step=.5)
        for f in .24, .76:
            eye(w, w.L*f, 4., .5)
        lid = sh.Polygon([*(q[k] for k in ks), *(q[k]+(c-q[k])*.16 for k in reversed(ks))]).convex_hull
        r = list(lid.exterior.coords)
        for a, b in zip(r, r[1:]):
            if own.buffer(-.4).contains(sh.Point(np.add(a, b)/2)):
                back = Wall(m, a, b, c)
                back.quad(0, back.L, EDGE-.4, high, 0, RAW)
        plate(m, lid, high-.1, high+.1, RAW_D)

    # the roof, its skylight and the lotus
    plate(m, own, EDGE-.3, EDGE-.2, GRAVEL)
    inner = own.buffer(-.1)
    ringed = list(inner.exterior.coords)
    for a, b in zip(ringed, ringed[1:]):
        for s in 1, -1:
            back = Wall(m, a, b, np.add(a, b)/2+(np.add(a, b)/2-c)*s)
            back.quad(0, back.L, EDGE-.3, EDGE+.25, .0, RAW_D)
    m.turned(*c, [(13., EDGE-.25), (12.6, EDGE+.35), (6.2, EDGE+2.1)], (196, 190, 178), n=20, cap_bot=False, cap_top=False, smooth=False)
    dome(m, *c, EDGE+2.7, 5.3, 4.2, n=16)
    shape = petal()
    for k in range(10):
        a = math.tau*(k+.5)/10
        o = np.array([math.cos(a), math.sin(a)])
        t = np.array([-o[1], o[0]])
        for e in -.62, .62:                                  # each petal is a pair of blades with a slab between them
            blade(m, c+o*7.2+t*e, o, shape, .2)
        blade(m, c+o*7.2, o, sh.Polygon([(-.5, 10.2), (.5, 10.2), (.55, 13.2), (1.3, 15.6), (.3, 15.4), (-.3, 13.)]), .45, RAW_D)

    # broad steps with yellow rails to the counters
    w = east
    g = -.35
    for k in range(4):
        w.bar(w.L*.08+k*.3, w.L*.92-k*.3, -1.4, SILL-.16*k, 0, 3.4+.36*k, FLOOR)
    for u in (w.L*.1, w.L*.52, w.L*.9):
        for v in .5, .95:
            m.pipe(w.at(u, SILL+v, .3), w.at(u, SILL+v, 3.2), .035, .035, YELLOW, n=6, mat=1)
            m.pipe(w.at(u, SILL+v, 3.2), w.at(u, g+v, 4.6), .035, .035, YELLOW, n=6, mat=1)
        for d, y in (.3, SILL), (1.7, SILL), (3.2, SILL), (4.6, g):
            m.pipe(w.at(u, y-.1, d), w.at(u, y+.95, d), .035, .035, YELLOW, n=6, mat=1)
    w.bar(w.L*.3-1.7, w.L*.3+1.7, 5.45, 6.15, .15, .3, YELLOW)
    w.text("ПОШТА", w.L*.3, 5.6, .42, .3, .34, (30, 30, 34))
    w.bar(w.L*.3-1.3, w.L*.3+1.3, SILL, 2.75, 0, .2, (28, 30, 34))
    m.write("osm_32490009_Central_Post_Office", "Главна пошта", noSkirt=True)


if __name__ == "__main__":
    river.BUILD = {"post": post}
    river.main()
