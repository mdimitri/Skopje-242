"""The Macedonian Philharmonic, a ribbed dark shell on glazed arches, modelled from photographs.

    python tools/centar_philharmonic.py [--world data/cache/world]
"""
import math

import numpy as np
import shapely as sh
from scipy.interpolate import PchipInterpolator

import centar_river as river
from centar_buildings import ring
from centar_civic import tiles
from centar_facade import Building, Wall
from centar_gtc import plate, upright

SHELL, SEAM, RIB, BAND = (84, 86, 91), (56, 58, 62), (186, 188, 190), (66, 68, 74)
GLASS, DUSK, FRAME = (72, 112, 130), (36, 45, 52), (40, 44, 50)
STONE, STONE_D, RAIL = (188, 186, 180), (150, 149, 145), (140, 146, 150)
BASE, STOREY, OUT = 4.9, 3.15, .6                           # top of the stone floor, height of a row of glass, overhang of the arches


class Side:
    """One side of the building: its wall and the height of the shell's edge along it."""

    def __init__(self, m, a, b, mid, marks):
        self.w = Wall(m, a, b, out=np.add(a, b)-mid)
        u, v = zip(*marks)
        self.f = PchipInterpolator(np.array(u)*self.w.L, v)

    def line(self, drop=0., n=72):
        """The edge as points, or a line that runs `drop` inside it."""
        s = (1-np.cos(np.linspace(0, math.pi, n+1)))/2*self.w.L
        p = np.column_stack((s, self.f(s)))
        if not drop:
            return p
        d = np.gradient(p, axis=0)
        return p+np.column_stack((d[:, 1], -d[:, 0]))/np.hypot(*d.T)[:, None]*drop


def band(s, thick=2.):
    """The clad arch in front of the glass, with a joint every two metres."""
    w, p = s.w, s.line()
    area = sh.Polygon([(0, -1), *p, (w.L, -1)]).buffer(0)
    inner = sh.Polygon([(-9, -9), *s.line(thick), (w.L+9, -9)]).buffer(0)
    arch = area-(inner & sh.box(thick*.5, -9, w.L-thick*.5, 99))
    for q in sh.get_parts(arch).tolist():
        if q.area > .5:
            upright(w, sh.segmentize(q, 4), -.5, OUT, BAND)
    k = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]
    for t in np.arange(2, k[-1]-1, 2.):
        a = np.array([np.interp(t, k, c) for c in p.T])
        e = np.array([np.interp(t+.1, k, c) for c in p.T])-a
        e /= np.hypot(*e)
        n = np.array([e[1], -e[0]])
        w.prism([a+n*.02-e*.02, a+n*.02+e*.02, a+n*(thick-.04)+e*.02, a+n*(thick-.04)-e*.02], OUT, OUT+.012, SEAM)
    return area-arch


def glazing(s, area, low, dusk=(0, 0), clear=()):
    """Curtain wall in the arch; the panes between the fractions `dusk` are dark panels except the `clear` ones (column, row)."""
    w, m = s.w, s.w.m
    n = round(w.L/1.45)
    k = w.L/n
    top = area.bounds[3]
    rows = np.arange(low, top, STOREY)
    for c in range(n):
        light = m.pane()
        for r, v in enumerate(rows):
            if c % 3 == 0:
                light = m.pane()
            pane = sh.box(c*k, v, (c+1)*k, v+STOREY) & area
            solid = dusk[0]*n <= c < dusk[1]*n and (c, r) not in clear
            for q in sh.get_parts(pane).tolist():
                if q.geom_type == "Polygon" and q.area > .02:
                    for t in sh.constrained_delaunay_triangles(q).geoms:
                        m.face([w.at(*x, 0) for x in t.exterior.coords[:3]], DUSK if solid else GLASS, (w.n[0], 0, w.n[1]),
                               **({} if solid else dict(mat=2, light=light)))
    grid = [(c*k-.035, low, c*k+.035, top) for c in range(1, n)]+[(0, v-.035, w.L, v+.035) for v in rows]
    grid += [(0, v+1.1-.02, w.L, v+1.1+.02) for v in rows]
    for a, b, c, d in grid:
        for q in sh.get_parts(sh.box(a, b, c, d) & area).tolist():
            if q.geom_type == "Polygon" and not q.is_empty:
                x0, y0, x1, y1 = q.bounds
                w.bar(x0, x1, y0, y1, 0, .09, FRAME, ends=False)


def base(m, w, u0, u1, out, holes):
    """Stone floor that stands out from the glass, with small square windows and a flat roof."""
    b = Wall(m, w.at(u0, 0, out)[::2], w.at(u1, 0, out)[::2], out=w.at((u0+u1)/2, 0, 99)[::2])
    b.wall(-1., BASE, holes, STONE_D, depth=.3)
    tiles(b, 0, b.L, 0., BASE-.25, STONE, holes=holes, tw=1.5, th=.92, seed=5)
    for h in holes:
        b.window(h, depth=.3, cols=1, rows=(), frame=FRAME)
    b.bar(-.1, b.L+.1, BASE-.22, BASE+.12, -out, .12, STONE)
    for u in 0, b.L:
        e = np.subtract(b.at(u, 0), b.at(b.L/2, 0))
        m.face([b.at(u, -1, 0), b.at(u, BASE, 0), b.at(u, BASE, -out), b.at(u, -1, -out)], STONE, e)
    return b


def handrail(m, pts):
    """Steel railing through [(x, y, z), ...] with five wires."""
    for p, q in zip(pts, pts[1:]):
        for v, r in ((1.02, .035), *((x, .012) for x in (.2, .4, .6, .8))):
            m.pipe((p[0], p[1]+v, p[2]), (q[0], q[1]+v, q[2]), r, r, RAIL, n=5, mat=1, cap0=False, cap1=False)
        n = max(1, round(math.dist(p, q)/1.5))
        for i in range(n+1):
            x, y, z = np.array(p)+(np.array(q)-p)*i/n
            m.pipe((x, y, z), (x, y+1.02, z), .025, .025, RAIL, n=5, mat=1, cap0=False)


def outside_stair(m, w):
    """Steel stair from the first floor down to the roof of the stone base."""
    u0, u1, y0, y1, d = 25.2, 28.6, BASE+STOREY*1.35, BASE+.12, 1.7
    w.bar(u0, u1, y0-.14, y0, 0, d, FRAME)
    w.bar(u0+.6, u0+1.9, y0, y0+2.3, 0, .06, DUSK)
    n = round((y0-y1)/.17)
    end = u1+n*.29
    for i in range(n):
        u, v = u1+i*.29, y0-(i+1)*(y0-y1)/n
        w.bar(u, u+.31, v-.05, v, .35, d, RAIL)
    for x in .3, d:
        w.prism([(u1, y0-.3), (u1, y0), (end, y1+.05), (end, y1-.12), (end-.5, y1-.12)], x, x+.07, FRAME)
    handrail(m, [w.at(u0, y0, .05), w.at(u0, y0, d), w.at(u1, y0, d), w.at(end, y1, d)])
    handrail(m, [w.at(u1, y0, .33), w.at(end, y1, .33)])


def roof(m, east, south, west, north):
    """The shell: a net of quads stretched between the four edges, seams along the front, a few pale ribs across."""
    N, M = 56, 44
    def edge(s, k):
        return np.array([(x, float(s.f(u)), z) for u in np.linspace(0, s.w.L, k+1) for x, _, z in [s.w.at(u, 0, OUT)]])
    E, S, W, T = edge(east, N), edge(south, M), edge(west, N), edge(north, M)[::-1]
    S[0], S[-1], T[0], T[-1] = W[0], E[0], W[-1], E[-1]     # the overhangs meet at the corners
    a, b = np.linspace(0, 1, N+1)[:, None, None], np.linspace(0, 1, M+1)[None, :, None]
    P = (1-b)*W[:, None]+b*E[:, None]+(1-a)*S[None]+a*T[None]-((1-a)*(1-b)*W[0]+(1-a)*b*E[0]+a*(1-b)*W[-1]+a*b*E[-1])
    P[..., 1] -= (P[N//2, M//2, 1]-30.4)*(16*a*(1-a)*b*(1-b))[..., 0]
    mid = np.array([P[..., 0].mean(), 0, P[..., 2].mean()])
    G = np.cross(np.gradient(P, axis=0), np.gradient(P, axis=1))
    G /= np.linalg.norm(G, axis=2)[..., None]
    G *= np.sign(((P-mid)*G).sum(2))[..., None]
    for i in range(N):
        for j in range(M):
            m.face([P[i, j], P[i+1, j], P[i+1, j+1]], SHELL, G[i, j], mat=1)
            m.face([P[i, j], P[i+1, j+1], P[i, j+1]], SHELL, G[i, j], mat=1)
    def strip(p, g, col, half, high):
        for k in range(len(p)-1):
            t = p[k+1]-p[k]
            s = np.cross(t, g[k])
            s *= half/np.linalg.norm(s)
            q = [(p[k]+g[k]*high), (p[k+1]+g[k+1]*high)]
            m.face([q[0]-s, q[1]-s, q[1]+s, q[0]+s], col, g[k], mat=1)
            for e in -1, 1:
                m.face([p[k]+s*e, p[k+1]+s*e, q[1]+s*e, q[0]+s*e], col, s*e, mat=1)
    for i in range(1, N):
        strip(P[i], G[i], SEAM, .05, .12)
    for j in (M//5, M*2//5):
        strip(P[:, j], G[:, j], RIB, .07, .17)
    x, y, z = P[N*3//4, M//2]
    m.pipe((x, y-.3, z), (x, y+4.2, z), .05, .02, RAIL, n=6, mat=1)


def hall():
    q = [np.array(p) for p in ring(230982226)]
    m, mid = Building(ring(230982226)), np.mean(q, 0)
    north = Side(m, q[4], q[0], mid, [(0, 2.), (.013, 9.4), (.072, 16.4), (.158, 21.4), (.258, 24.7), (.358, 26.8), (.487, 27.7), (.616, 26.9),
                                      (.716, 25.), (.788, 22.7), (.86, 19.7), (.93, 15.8), (1, 11.4)])
    legs = lambda h, end=2.: [(0, 2.), (.015, h*.34), (.08, h*.62), (.25, h*.89), (.5, h), (.75, h*.89), (.92, max(h*.62, end+3)), (1, end)]
    east, south = Side(m, q[2], q[4], mid, legs(24.5)[:-1]+[(.985, 24.5*.34), (1, 2.)]), Side(m, q[1], q[2], mid, legs(21.)[:-1]+[(.985, 21*.34), (1, 2.)])
    west = Side(m, q[1], q[0], mid, legs(24.5, 11.4))
    # the front over the park: glass, dark panels at one end, a stone floor that comes forward to a blunt corner
    clear = {(c, r) for c in range(18) for r in range(6) if c in (10, 11) or c in (5, 6) and r in (1, 2)}
    glazing(north, band(north) & sh.box(0, BASE, 99, 99), BASE, dusk=(0., .32), clear=clear)
    plate(m, sh.Polygon([q[4], q[5], q[0]]).buffer(1., join_style="bevel"), BASE-.05, BASE+.1, STONE)
    for a, b in (q[4], q[5]), (q[5], q[0]):
        w = Wall(m, a, b, out=a+b-mid)
        base(m, w, 0., w.L, .9, [(u, 1.5, 1.05, 1.5, False) for u in np.arange(3.5, w.L-2, 4.1)])
    outside_stair(m, north.w)
    for s, dusk in (east, (.7, 1.)), (west, (0., .3)):
        glazing(s, band(s) & sh.box(0, BASE, 99, 99), BASE, dusk=dusk)
        base(m, s.w, 1., s.w.L-1., .9, [(u, 1.5, 1.05, 1.5, False) for u in np.arange(6, s.w.L-6, 4.1)])
    glazing(south, band(south, 1.6) & sh.box(0, .5, 99, 99), .5)
    L = south.w.L                                           # entrance: broad steps up from the square, doors under a flat canopy
    at = lambda pts: river.W.th_v(*np.array(pts, float).T)
    ground = float(at([south.w.at(L/2, 0, 4.)[::2]])[0]-np.mean(at(q)))
    n = math.ceil((.5-ground)/.165)
    for i in range(n):
        south.w.bar(L/2-11+i*.4, L/2+11-i*.4, ground-.8, .5-(n-1-i)*(.5-ground)/n, 0, 2.6+(n-i)*.36, STONE)
    south.w.bar(L/2-7, L/2+7, 3.65, 3.95, 0, 3.4, BAND)
    for k in range(8):
        south.w.bar(L/2-6+k*1.5-.05, L/2-6+k*1.5+.05, .5, 3.65, 0, .16, RAIL, ends=False)
        if k % 2:
            for s in -.16, .16:
                south.w.bar(L/2-6+k*1.5+s-.02, L/2-6+k*1.5+s+.02, 1.2, 2.3, .16, .24, RAIL, mat=1)
    south.w.quad(0, L, -1., .5, .02, STONE_D)
    roof(m, east, south, west, north)
    m.write("osm_230982226_Philharmonic", "Македонска филхармонија", noSkirt=True)


if __name__ == "__main__":
    river.BUILD = {"hall": hall}
    river.main()
