"""The Ristić Palace on Macedonia Square, modelled from photographs: the curved front with its oriels, the crests and statues of
the attic, and the roof sign, which says SKOPJE 242 on both sides.

    python tools/centar_ristic.py [--world data/cache/world]
"""
import math
import random

import numpy as np

import centar_core as core
import centar_river as river
from centar_core import dentils, model, roof
from centar_facade import Wall
from centar_gtc import Signs
from centar_south import rail, wall

PLASTER, LIGHT, SHADE = (204, 190, 162), (220, 208, 182), (186, 170, 140)
STONE, STONE_D, OCHRE = (178, 160, 130), (160, 142, 114), (190, 144, 74)
SASH, GLASS, STATUE = (232, 226, 210), (40, 52, 64), (168, 156, 134)
IRON, LEAD, SHOP = (44, 42, 44), (112, 108, 104), (58, 48, 42)
PLUM, MAGENTA, PINK = (44, 16, 38), (211, 38, 156), (255, 112, 212)      # the game's own colours (src/hud.py)
F1, F2, FH, TOP = 4.7, 8.1, 3.55, 19.2                      # feet of the mezzanine and of the three storeys above, the cornice


class Curve(Wall):
    """A wall along an even curve through points, by distance from the first."""

    def __init__(self, m, pts, out):
        self.m, self.centre, self.du = m, True, .9
        p = np.asarray(pts, float)
        s = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]
        from scipy.interpolate import CubicSpline
        c = CubicSpline(s, p)
        q = c(np.linspace(0, s[-1], 800))
        self.s = np.r_[0, np.cumsum(np.hypot(*np.diff(q, axis=0).T))]
        self.q, self.L = q, float(self.s[-1])
        t = np.gradient(q, axis=0)
        n = np.column_stack((-t[:, 1], t[:, 0]))/np.hypot(*t.T)[:, None]
        self.n = n if (n*(np.asarray(out)-q)).sum() > 0 else -n

    def normal(self, u):
        n = np.array([np.interp(u, self.s, c) for c in self.n.T])
        return n/math.hypot(*n)

    def at(self, u, v, d=0.):
        x, z = np.array([np.interp(u, self.s, c) for c in self.q.T])+self.normal(u)*d
        return x, v, z


def oriel(w, c, half, v0, v1, d=.95):
    """Three-sided bay window over three storeys, standing on a moulded foot."""
    side = .62
    P = [(c-half, 0.), (c-half+side, d), (c+half-side, d), (c+half, 0.)]
    at = [np.array(w.at(u, 0, e))[[0, 2]] for u, e in P]
    far = np.array(w.at(c, 0, 9))[[0, 2]]
    for k in range(3):
        f = Wall(w.m, at[k], at[k+1], far if k == 1 else np.array(w.at((P[0][0]-4) if k == 0 else P[3][0]+4, 0, 3))[[0, 2]])
        for s in range(3):
            y = v0+s*(v1-v0)/3
            hh = (v1-v0)/3
            h = (f.L/2, y+1.0, f.L-(.5 if k == 1 else .42), 1.85, False)
            f.wall(y, y+hh, [h], PLASTER, depth=.16)
            f.window(h, .16, cols=3 if k == 1 else 1, rows=(.68,), frame=SASH, glass=GLASS)
            f.bar(0, f.L, y+.78, y+.9, 0, .1, LIGHT, ends=False)
            if s:
                f.bar(.22, f.L-.22, y+.12, y+.66, 0, .05, SHADE)
        f.cornice(v1, [(.14, .1), (.12, .2), (.1, .06)], LIGHT, ends=False)
    m = w.m
    for v, up in (v0, -1), (v1+.34, 1):
        m.face([(a, v, b) for a, b in at], LIGHT, (0, up, 0))
    for i in range(3):                                      # the foot tapers back to the wall
        q = [np.array(w.at(u, 0, e*.35))[[0, 2]] for u, e in P]
        a, b = at[i], at[i+1]
        o = (a+b)/2-np.array(w.at(c, 0, -1))[[0, 2]]
        m.face([(a[0], v0, a[1]), (b[0], v0, b[1]), (q[i+1][0], v0-.7, q[i+1][1]), (q[i][0], v0-.7, q[i][1])], SHADE, (o[0], -.5, o[1]))


def crest(w, c, v, rng):
    """Curved shoulders, a coat of arms between scrolls, and a statue at each side, over the wide bays."""
    k = 1.9
    w.bar(c-k, c+k, v, v+1.75, -.35, .1, LIGHT)
    w.cornice(v+1.75, [(.14, .2), (.12, .3)], LIGHT, u0=c-k-.05, u1=c+k+.05, back=-.4)
    for s in -1, 1:
        for i in range(5):                                  # shoulders sweep down to the parapet
            a, b = i/5, (i+1)/5
            h = lambda t: 1.75*(1-math.sin(t*math.pi/2))+.02
            u = sorted((c+s*(k+a*1.8), c+s*(k+b*1.8)))
            pts = [(u[0], v), (u[1], v), (u[1], v+(h(b) if s > 0 else h(a))), (u[0], v+(h(a) if s > 0 else h(b)))]
            w.prism(pts, -.3, .06, LIGHT)
        w.bar(c+s*.95-.3, c+s*.95+.3, v+.25, v+1.6, .1, .16, OCHRE)
        for j in range(4):
            core.disc(w, c+s*(.95+(.08 if j % 2 else -.08)), v+.42+j*.32, .15, .16, .24, LIGHT, 10)
        u = c+s*(k-.12)
        w.bar(u-.32, u+.32, v+.2, v+.95, .1, .62, LIGHT)
        x, _, z = w.at(u, 0, .36)
        n = w.normal(u)
        river.statue(w.m, x, v+.95, z, math.atan2(n[1], n[0]), STATUE, rng, h=2.0)
    w.prism([(c-.42, v+1.45), (c+.42, v+1.45), (c+.42, v+.85), (c, v+.4), (c-.42, v+.85)], .1, .26, STATUE)
    for j in range(9):
        a = math.pi*j/8
        x, y, z = w.at(c+.62*math.cos(a), v+2.0+.34*math.sin(a), -.05)
        w.m.ball((x, y, z), (0, 1, 0), .16, .15, .16, STATUE, st=4, sl=7)


def palace():
    m, low = model(1363071273)
    q = np.array(m.ring)                                    # the curved front first, from Marshal Tito Street round to the yard
    q = q if core.sh.Polygon(q).exterior.is_ccw else q[::-1]
    q = np.roll(q, -int(np.hypot(*(q-(234.7, 183.2)).T).argmin()), 0)
    rng = random.Random(1926)
    w = Curve(m, q[:16], q[8]+(q[8]-np.array([246., 192.]))*2)
    n = 4                                                   # wide bays, an oriel between every two
    M = w.L/n
    wide = [M*(k+.5) for k in range(n)]
    bays = [M*k for k in range(1, n)]
    H = 1.45                                                # half an oriel
    small = [c+s*(M/2-H-.8) for c in wide for s in (-1, 1)]
    # ---- street level and mezzanine in rusticated stone
    shops = [(c, low+.02, 3.1, 3.55-low, False) for c in wide]
    doors = [(b, low+.02, 1.7, 3.3-low, False) for b in bays]
    slots = [(u, .9, 1.0, 2.6, False) for u in small]
    w.wall(low, F1, shops+doors+slots, STONE, depth=.4)
    w.rustic(max(low, -.6), F1-.35, shops+doors+slots, STONE_D, d=.06, course=.5)
    for h in shops:
        w.window(h, .4, cols=3, rows=(.76,), frame=SHOP, glass=GLASS)
        w.bar(h[0]-1.6, h[0]+1.6, 3.6, 4.1, .05, .2, SHOP)
    for h in doors:
        w.window(h, .4, cols=2, rows=(.74,), frame=SHOP, glass=GLASS)
        w.archivolt((h[0], 2.6, 1.7, 1.75, True), LIGHT, .22, .14)
    for h in slots:
        w.window(h, .4, cols=1, rows=(.7,), frame=SHOP, glass=GLASS)
    w.bar(0, w.L, F1-.3, F1, 0, .22, STONE)
    holes = [(c, F1+.8, 2.5, 1.9, False) for c in wide]+[(b, F1+.8, 1.9, 1.7, False) for b in bays]+[(u, F1+.8, .9, 1.9, False) for u in small]
    w.wall(F1, F2, holes, STONE, depth=.3)
    w.rustic(F1+.05, F2-.4, holes, STONE_D, d=.05, course=.55)
    for h in holes:
        w.window(h, .3, cols=3 if h[2] > 2 else 1 if h[2] < 1 else 2, rows=(.66,), frame=SASH, glass=GLASS)
        w.bar(h[0]-h[2]/2-.12, h[0]+h[2]/2+.12, h[1]-.16, h[1], 0, .2, LIGHT)
    w.cornice(F2-.4, [(.16, .14), (.14, .34), (.1, .2)], LIGHT)
    for c in wide:
        w.bar(c-1.75, c+1.75, F2-.16, F2+.04, 0, .85, LIGHT)
        rail(w, c, 1.7, F2+.04, .78, .95)
        for s in -1, 1:
            w.bar(c+s*1.4-.16, c+s*1.4+.16, F2-.62, F2-.16, .1, .7, LIGHT)
    # ---- three storeys between giant pilasters
    holes = []
    for f in range(3):
        y = F2+f*FH
        holes += [(c, y+(.12 if f == 0 else .95), 2.5, 2.75 if f == 0 else 1.95, False) for c in wide]
        holes += [(u, y+.95, .95, 1.95, False) for u in small]
    w.wall(F2, TOP, holes, PLASTER, depth=.3)
    for h in holes:
        big = h[2] > 2
        w.window(h, .3, cols=3 if big else 1, rows=(.68,), frame=SASH, glass=GLASS)
        w.bar(h[0]-h[2]/2-.1, h[0]+h[2]/2+.1, h[1]-.14, h[1], 0, .14, LIGHT)
    for f in 1, 2:                                          # ochre panels between the storeys
        y = F2+f*FH-.5
        for c, a in [(c, 1.25) for c in wide]+[(u, .47) for u in small]:
            w.bar(c-a, c+a, y, y+1.2, 0, .04, OCHRE)
            w.bar(c-a+.1, c+a-.1, y+.12, y+1.08, .04, .08, SHADE if a < 1 else OCHRE)
            if a > 1:
                for s in -1, 1:
                    core.disc(w, c+s*.8, y+.62, .24, .08, .16, LIGHT, 12)
                    w.bar(c+s*.8-.1, c+s*.8+.1, y+.16, y+.4, .08, .14, LIGHT)
    for c in wide:
        for s in -1, 1:
            u = c+s*1.72
            w.bar(u-.3, u+.3, F2+.1, F2+.75, 0, .34, LIGHT)
            w.bar(u-.25, u+.25, F2+.75, TOP-.55, 0, .24, LIGHT)
            w.bar(u-.33, u+.33, TOP-.55, TOP-.1, 0, .36, LIGHT)
    for b in bays:
        oriel(w, b, H, F2+.2, F2+2*FH+2.6)
    # ---- cornice, attic, crests and statues
    v = w.cornice(TOP-.1, [(.3, .16), (.12, .3)], LIGHT)
    dentils(w, 0, w.L, v, .22, .62, LIGHT, .62, .24)
    v = w.cornice(v+.02, [(.22, .3), (.16, .85), (.16, .98), (.1, .7)], LIGHT)
    w.bar(0, w.L, v, v+.95, -.3, .02, PLASTER)
    w.bar(0, w.L, v+.95, v+1.1, -.36, .1, LIGHT)
    for b in bays:
        w.bar(b-1.2, b+1.2, v+.2, v+.8, .02, .05, OCHRE)
        for k in range(9):
            x, _, z = w.at(b-1.08+k*.27, 0, .1)
            m.turned(x, z, [(.05, v+.2), (.1, v+.42), (.05, v+.68), (.08, v+.8)], LIGHT, n=6, cap_bot=False, cap_top=False)
    for c in wide:
        crest(w, c, v+.02, rng)
    # ---- the two plain sides and the yard
    for i in range(15, len(q)):
        s = wall(m, q[i], q[(i+1) % len(q)])
        k = max(1, round(s.L/3.2))
        holes = [((j+.5)*s.L/k, y, 1.3, 1.8, False) for j in range(k) for y in (F1+.8, *(F2+f*FH+.95 for f in range(3)))] if s.L > 3 else []
        s.wall(low, v+1.1, holes, SHADE, depth=.2)
        for h in holes:
            s.window(h, .2, cols=2, rows=(.7,), frame=SASH, glass=GLASS)
    roof(m, q, v+.1, LEAD)
    for x, z, a, b, h in (247.6, 189.4, 3.4, 2.6, 2.3), (252.4, 193.6, 1., 1., 1.8), (240.6, 185.6, 1.2, .9, 1.7):
        m.block(x, v+.1, z, a, h, b, SHADE, yaw=.6)
        m.block(x, v+.1+h, z, a+.3, .14, b+.3, LEAD, yaw=.6)
    m.write("osm_1363071273_Ristic_Palace", "Ристиќева палата", noSkirt=True)
    sign(m, w, v+.1)


def sign(m, w, deck):
    """The billboard over the middle of the front: a lens-shaped board on an open steel frame, high enough to be read from the
    streets behind as well. The letters and the rim glow, so it is a model of its own (centar_gtc.Signs)."""
    g = Signs(m.cx, m.cz)
    g.dy = m.base+m.y
    c = w.L/2
    a, b = np.array(w.at(c, 0, -2.6))[[0, 2]], w.normal(c)
    t = np.array([-b[1], b[0]])
    half, foot = 6.1, deck+3.1
    s = Wall(g, a-t*half, a+t*half, a+b*5)
    mid = foot+2.35
    edge = lambda u, k: (mid+k*(1.45+.75*math.cos((u/half-1)*math.pi/2)**2))
    us = np.linspace(0, 2*half, 25)

    def lens(shrink):
        f = lambda u: half+(u-half)*(1-shrink/half)
        return [(f(u), edge(u, -1)+shrink) for u in us]+[(f(2*half)+(.22), mid)]+[(f(u), edge(u, 1)-shrink) for u in us[::-1]]+[(f(0)-.22, mid)]
    s.prism(lens(0), -.22, .22, IRON)
    lit, glow = g.pane(), g.pane()
    pipe = lambda p, q, r: g.pipe((p[0], p[1]+g.dy, p[2]), (q[0], q[1]+g.dy, q[2]), r, r, IRON, n=6, mat=1)
    for d in 1, -1:                                         # front and back
        f = Wall(g, a-t*half+b*d*.22, a+t*half+b*d*.22, a+b*d*9)
        f.prism(lens(.08), 0, .04, PLUM)
        rim, inner = lens(.2), lens(.34)
        for k in range(len(rim)):
            j = (k+1) % len(rim)
            f.prism([rim[k], rim[j], inner[j], inner[k]], .04, .1, MAGENTA, light=lit)
        f.text("SKOPJE 242", half, mid-.78, 1.56, .04, .2, PINK, light=glow)
    for u in np.linspace(.9, 2*half-.9, 6):                 # masts, struts and the catwalk under the board
        x, _, z = s.at(u, 0)
        y = edge(u, -1)
        pipe((x, deck-.1, z), (x, y+.1, z), .07)
        for d in 1.5, -1.5:
            X, _, Z = s.at(u, 0, d)
            pipe((X, deck-.1, Z), (x, y+.2, z), .045)
    for h in .9, 2.:
        pipe(s.at(.9, deck+h), s.at(2*half-.9, deck+h), .04)
    g.write("osm_square_ristic_sign", [tuple(p) for p in m.ring], "Кровен натпис SKOPJE 242")


if __name__ == "__main__":
    core.BUILD = {"ristic": palace}
    core.main()
