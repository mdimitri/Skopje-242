"""The cafés of Kej 13 Noemvri between GTC and the river: timber pergolas with glass screens, parasols, tables, bars, planters.

    python tools/centar_kej.py [--world data/cache/world]

Everything stands on the game's own paving, off the paths, and moves aside for the trees that already grow there.
"""
import json
import math
import random

import numpy as np

import centar_river as river
from centar_river import GRANITE, IRON, Part, free

A, B = np.array([444., 150.]), np.array([737., 273.])        # the promenade in front of GTC (OpenStreetMap way 1038862566)
T = (B-A)/np.hypot(*(B-A))
N = np.array([T[1], -T[0]])                                 # towards the river
YAW = math.atan2(T[1], T[0])
TIMBER, TIMBER_D, STEEL, GLASS = (150, 98, 56), (108, 66, 38), (58, 62, 64), (120, 150, 156)
CANVAS = ((240, 238, 230), (240, 238, 230), (150, 34, 36), (30, 72, 58), (226, 204, 160))
CUSHION = ((176, 40, 38), (226, 212, 184), (44, 84, 110), (70, 104, 58))
BULB = (255, 232, 180)


def at(u, v):
    return A+T*u+N*v


class Terrace:
    """One café: its own colours, chairs and furniture, u along the quay and v towards the river."""

    def __init__(self, m, rng):
        self.m, self.rng = m, rng
        self.canvas, self.cushion, self.wicker = rng.choice(CANVAS), rng.choice(CUSHION), rng.random() < .55

    def y(self, u, v):
        return river.W.ground_y(*at(u, v))

    def box(self, u, v, h, su, sv, sh, col, turn=0., **kw):
        x, z = at(u, v)
        self.m.block(x, self.y(u, v)+h, z, su, sh, sv, col, yaw=YAW+turn, **kw)

    def solid(self, u, v, r, top):
        y = self.y(u, v)
        self.m.solid(*at(u, v), r, y-.2, y+top)

    def chair(self, u, v, turn):
        """Turned so that its back is on the far side from the table."""
        frame = (112, 76, 48) if self.wicker else STEEL
        x, z = at(u, v)
        y, a = self.y(u, v), YAW-turn
        ca, sa = math.cos(a), math.sin(a)

        def put(f, w, h, sf, sw, sh, col):
            self.m.block(x+ca*f-sa*w, y+h, z+sa*f+ca*w, sf, sh, sw, col, yaw=a)
        if self.wicker:
            put(0, 0, 0, .44, .46, .42, frame)
            put(.22, 0, .4, .07, .5, .44, frame)
            for w in (-.25, .25):
                put(.02, w, .4, .42, .06, .22, frame)
        else:
            for f in (-.19, .19):
                for w in (-.19, .19):
                    put(f, w, 0, .035, .035, .44, frame)
            put(.21, 0, .44, .04, .42, .44, TIMBER)
        put(0, 0, .42, .42, .42, .06, self.cushion if self.wicker else TIMBER)

    def table(self, u, v, seats=4):
        x, z = at(u, v)
        if not free(x, z, .95, 1.5):
            return False
        y, rng = self.y(u, v), self.rng
        self.m.turned(x, z, [(.24, y), (.24, y+.03), (.04, y+.06), (.04, y+.7)], IRON, n=8, mat=1, cap_top=False)
        self.m.turned(x, z, [(.4, y+.7), (.42, y+.72), (.42, y+.75)], TIMBER if not self.wicker else (222, 220, 212), n=14)
        for _ in range(rng.randint(1, 3)):                  # cups, glasses, an ashtray
            a, r = rng.uniform(0, math.tau), rng.uniform(.1, .28)
            self.m.turned(x+r*math.cos(a), z+r*math.sin(a), [(.035, y+.75), (.045, y+rng.uniform(.82, .9))], rng.choice(((240, 240, 236), (206, 160, 60), (150, 190, 170))), n=6)
        first = rng.uniform(-.25, .25)
        for k in range(seats):
            a = first+k*math.tau/seats
            self.chair(u+.78*math.cos(a), v+.78*math.sin(a), a)
        self.solid(u, v, .8, .8)
        return True

    def tub(self, u, v, w=1.7):
        x, z = at(u, v)
        if not free(x, z, .5, .9):
            return
        self.box(u, v, 0, w, .46, .5, TIMBER_D)
        self.box(u, v, .46, w+.08, .54, .06, TIMBER)
        for k in range(int(w/.3)):
            g, r = self.rng.uniform(.8, 1.25), self.rng.uniform(.2, .3)
            p = at(u-w/2+.18+k*.3, v)
            col = (206, 60, 70) if self.rng.random() < .15 else (int(62*g), int(98*g), int(48*g))
            self.m.ball((p[0], self.y(u, v)+.6+r*.4, p[1]), (0, 1, 0), r, r, r, col, st=4, sl=6, smooth=False)
        for d in (-w/3, 0, w/3):
            self.solid(u+d, v, .35, 1.)

    def parasol(self, u, v, s=1.55):
        """Square market parasol with a valance and a stone foot."""
        x, z = at(u, v)
        if not free(x, z, .4, 1.3):
            return False
        y = self.y(u, v)
        self.box(u, v, 0, .6, .6, .1, GRANITE)
        self.m.pipe((x, y, z), (x, y+3.05, z), .03, .03, TIMBER, n=6)
        C = [at(u+a*s, v+b*s) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        for p, q in zip(C, C[1:]+C[:1]):
            o = (p+q)/2-(x, z)
            for up in (1, -1):
                self.m.face([(p[0], y+2.45, p[1]), (q[0], y+2.45, q[1]), (x, y+3.05, z)], self.canvas, (o[0]*up, up*3, o[1]*up))
                self.m.face([(p[0], y+2.45, p[1]), (q[0], y+2.45, q[1]), (q[0], y+2.2, q[1]), (p[0], y+2.2, p[1])], self.canvas, (o[0]*up, 0, o[1]*up))
            self.m.pipe((p[0], y+2.45, p[1]), (x, y+3., z), .012, .012, TIMBER_D, n=4)
        self.solid(u, v, .3, 2.2)
        return True

    def screen(self, u0, v0, u1, v1):
        """Glass windbreak in steel posts."""
        L = math.hypot(u1-u0, v1-v0)
        n = max(1, round(L/1.5))
        for k in range(n):
            a, b = [(u0+(u1-u0)*(k+i)/n, v0+(v1-v0)*(k+i)/n) for i in (0, 1)]
            if not all(free(*at(*p), .15, .5) for p in (a, b)):
                continue
            p, q, y = at(*a), at(*b), self.y(*a)
            for r in (p, q):
                self.m.pipe((r[0], y, r[1]), (r[0], y+1.25, r[1]), .03, .03, STEEL, n=5, mat=1)
            for o in (1, -1):
                d = np.array([q[1]-p[1], p[0]-q[0]])*o
                self.m.face([(p[0], y+.12, p[1]), (q[0], y+.12, q[1]), (q[0], y+1.2, q[1]), (p[0], y+1.2, p[1])], GLASS, (d[0], 0, d[1]), mat=2)
            self.m.pipe((p[0], y+1.22, p[1]), (q[0], y+1.22, q[1]), .025, .025, STEEL, n=5, mat=1)
            for f in (0, .33, .67):
                self.solid(a[0]+(b[0]-a[0])*f, a[1]+(b[1]-a[1])*f, .25, 1.2)

    def pergola(self, u, v, w, d):
        """Timber posts and beams with rafters, a canvas between them, bulbs on strings, a bar at one end."""
        ends = [(u-w/2, v-d/2), (u+w/2, v-d/2), (u+w/2, v+d/2), (u-w/2, v+d/2)]
        n = max(1, round(w/3.6))
        y = max(self.y(*p) for p in ends)
        for k in range(n+1):
            a = u-w/2+w*k/n
            for b in (v-d/2, v+d/2):
                x, z = at(a, b)
                g = self.y(a, b)
                self.m.block(x, g, z, .17, y+2.75-g, .17, TIMBER_D, yaw=YAW)
                self.m.block(x, g, z, .26, .18, .26, STEEL, yaw=YAW, mat=1)
                self.solid(a, b, .3, 2.7)
        x, z = at(u, v)
        for b in (-d/2, d/2):
            p = at(u, v+b)
            self.m.block(p[0], y+2.72, p[1], w+.8, .22, .13, TIMBER, yaw=YAW)
        r = round(w/.62)
        for k in range(r+1):
            p = at(u-w/2+w*k/r, v)
            self.m.block(p[0], y+2.94, p[1], .07, .16, d+.9, TIMBER, yaw=YAW)
        for k in range(n):                                   # canvas bays, sagging a little
            c0, c1 = u-w/2+w*k/n+.12, u-w/2+w*(k+1)/n-.12
            for j in range(4):
                b0, b1 = v-d/2+d*j/4, v-d/2+d*(j+1)/4
                h = [y+2.9-.3*math.sin(math.pi*i/4) for i in (j, j+1)]
                P = [(*at(c0, b0), h[0]), (*at(c1, b0), h[0]), (*at(c1, b1), h[1]), (*at(c0, b1), h[1])]
                for up in (1, -1):
                    self.m.face([(a, q, b) for a, b, q in P], self.canvas, (0, up, 0))
        for b in (-d/2+.15, d/2-.15):
            for k in range(round(w/.9)):
                p = at(u-w/2+.45+k*.9, v+b)
                self.m.light += 1
                self.m.ball((p[0], y+2.5+.08*math.sin(k*1.7), p[1]), (0, 1, 0), .07, .07, .07, BULB, st=4, sl=6, mat=2, light=self.m.light)
        self.m.lamps.append([round(float(x), 2), round(float(z), 2), round(y, 2)])
        # the bar with its bottles
        s = self.rng.choice((-1, 1))
        a = u+s*(w/2-1.)
        self.box(a, v, 0, .7, d-1.9, 1.08, TIMBER_D)
        self.box(a, v, 1.08, .86, d-1.7, .06, (206, 200, 188))
        self.box(a+s*.72, v, 0, .3, d-2., 2.1, TIMBER)
        for k in range(int((d-2.4)/.17)):
            p = at(a+s*.5, v-(d-2.4)/2+k*.17)
            for h in (1.25, 1.65):
                self.m.turned(*p, [(.035, y+h), (.035, y+h+.16), (.013, y+h+.22), (.013, y+h+.28)], self.rng.choice(((40, 90, 50), (120, 70, 30), (200, 170, 80), (170, 40, 40), (210, 220, 220))), n=5)
        for k in np.arange(-(d-2.2)/2, (d-2.1)/2, .5):
            self.solid(a, v+k, .5, 1.2)
        return s


def clear(u, v, w, d):
    """No tree, post, path or slope in the whole rectangle."""
    pts = [(u+a, v+b) for a in np.linspace(-w/2, w/2, 7) for b in np.linspace(-d/2, d/2, 5)]
    if not all(free(*at(*p), .3, .75) for p in pts):
        return False
    y = [river.W.ground_y(*at(*p)) for p in pts]
    return max(y)-min(y) < .65


def sweep_clean(rings):
    """The crates, bins and planks of the built-in street go (the asset hides them); trees and the other models stay."""
    import shapely as sh
    W, area = river.W, sh.union_all([sh.Polygon(r) for r in rings])
    near, kept = W.points_near, []
    for name in "promenades_ext", "vardar_quays":
        asset, = json.loads((river.ROOT / f"assets/buildings/osm_square_{name}/manifest.json").read_text(encoding="utf-8"))
        kept += [p[:3] for p in asset["solids"]]
    W.points_near = lambda x, z, r: [p for p in near(x, z, r) if p[2] >= .5 or not area.contains(sh.Point(p[0], p[1]))] + [
        p for p in kept if abs(p[0]-x) < r+1 and abs(p[1]-z) < r+1]


def cafes():
    strips = [[tuple(round(float(c), 2) for c in at(*p)) for p in ((3, a), (328, a), (328, b), (3, b))] for a, b in ((4.4, 12.), (-7.4, -2.8), (-19.6, -13.6))]
    sweep_clean(strips)
    m = Part(*at(150, 0))
    rng = random.Random(1311)
    done, tables, u = [], 0, 6.
    rows = ((7.9, 5.2), (-16.4, 3.8), (-5., 2.4))
    for v, d in rows:
        u = 6.
        while u < 322:
            t = Terrace(m, rng)
            w = rng.choice((7.6, 10.8, 14., 17.)) if d > 3 else 6.
            made = 0
            if d > 5 and w < 17 and (len(done) % 3 != 2):
                fit = next(((a, b) for a in np.arange(u+w/2, u+w/2+9, .5) for b in (v, v-.4, v+.4, v-.8, v+.8) if clear(a, b, w, 4.4)), None)
                if fit:
                    c, b = fit
                    s = t.pergola(c, b, w, 4.4)
                    for a in np.arange(-w/2+1.3, w/2-1., 2.35):
                        for e in (-1.05, 1.05):
                            if (a > w/2-2.6 if s > 0 else a < -w/2+2.6):
                                continue
                            made += t.table(c+a, b+e, rng.choice((2, 3, 4)))
                    t.screen(c-w/2, b+2.45, c+w/2, b+2.45)
                    for a in (-w/2-.9, w/2+.9):
                        t.tub(c+a, b)
                    u = c+w/2
            if not made:
                grid = 3.3
                for i in range(int(w/grid)):
                    for e in ((-d/4, d/4) if d > 5 else (0,)):
                        a = u+grid*(i+.5)
                        if d > 3 and t.table(a, v+e, rng.choice((3, 4, 4))):
                            made += 1
                            t.parasol(a+1.02, v+e+.0)
                for i in range(int(w/3.4)):
                    t.tub(u+1.7+i*3.4, v+d/2 if d > 3 else v)
                u += w
            done.append(made)
            tables += made
            u += rng.choice((3.5, 5., 7.))
    print("cafes", len([x for x in done if x]), "tables", tables, "tris", m.triangle_count() if hasattr(m, "triangle_count") else "")
    ring = [tuple(at(*p)) for p in ((0, -22), (330, -22), (330, 14), (0, 14))]
    m.write("osm_square_kej_cafes", ring, "Кафулиња, Кеј 13 Ноември", hide=[{"ring": r, "above": .1} for r in strips])


if __name__ == "__main__":
    river.BUILD = {"cafes": cafes}
    river.main()
