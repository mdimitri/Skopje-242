"""Facades with real openings for the Centar landmarks: a wall is a plane or a cylinder unrolled to (u, v) metres, and
everything on it (windows, arches, cornices, columns) is placed by u, v and the distance d in front of the wall."""
import math
from pathlib import Path

import numpy as np

from centar_river import Part

ROOT = Path(__file__).resolve().parents[1]
GLASS, FRAME = (36, 52, 66), (74, 50, 36)


class Building(Part):
    """A model that replaces the walls of one OSM building; y = 0 is its base, every pane is a night light."""

    def __init__(self, ring):
        super().__init__(*np.mean(ring, 0))
        self.ring = ring

    def pane(self):
        self.light += 1
        return self.light

    def write(self, name, address, emission=(1.0, .84, .52), **extra):
        from square_kit import write_ultra_asset
        return write_ultra_asset(self, name, self.cx, self.cz, self.ring, address=address, status="centar_facade",
                                 freestanding=False, night_attr="_WINDOW_ID", emission_linear=emission,
                                 extra={"noStairs": True, "solids": self.solids, **extra})


class Wall:
    """Flat from a to b with `out` on its outer side, or a cylinder round `centre` from angle a to angle b."""

    def __init__(self, m, a, b, out=None, centre=None, r=0.):
        self.m, self.centre, self.r = m, centre, r
        if centre is None:
            self.a, d = np.array(a, float), np.subtract(b, a)
            self.L = float(np.hypot(*d))
            self.t = d/self.L
            self.n = np.array([-self.t[1], self.t[0]])
            if self.n @ np.subtract(out, a) < 0:
                self.n = -self.n
            self.du = 1e9
        else:
            self.a0, self.s = a, math.copysign(1, b-a)
            self.L = abs(b-a)*r
            self.du = max(.5, r*.09)

    def normal(self, u):
        if self.centre is None:
            return self.n
        a = self.a0+self.s*u/self.r
        return np.array([math.cos(a), math.sin(a)])

    def at(self, u, v, d=0.):
        n = self.normal(u)
        x, z = self.a+self.t*u+n*d if self.centre is None else np.array(self.centre)+n*(self.r+d)
        return x, v, z

    def cuts(self, u0, u1):
        return np.linspace(u0, u1, max(1, math.ceil((u1-u0)/self.du-1e-6))+1)

    def quad(self, u0, u1, v0, v1, d, col, **kw):
        c = self.cuts(u0, u1)
        for p, q in zip(c, c[1:]):
            n = self.normal((p+q)/2)
            self.m.face([self.at(p, v0, d), self.at(q, v0, d), self.at(q, v1, d), self.at(p, v1, d)], col, (n[0], 0, n[1]), **kw)

    def prism(self, pts, d0, d1, col, **kw):
        """Convex outline [(u, v), ...] pulled out of the wall from d0 to d1."""
        u, v = np.mean(pts, 0)
        n = self.normal(u)
        for i in range(1, len(pts)-1):
            self.m.face([self.at(*p, d1) for p in (pts[0], pts[i], pts[i+1])], col, (n[0], 0, n[1]), **kw)
        for p, q in zip(pts, [*pts[1:], pts[0]]):
            a, b = np.array(self.at(*p, d1)), np.array(self.at(*q, d1))
            e = (a+b)/2-np.array(self.at(u, v, d1))
            self.m.face([self.at(*p, d0), self.at(*q, d0), b, a], col, e, **kw)

    def bar(self, u0, u1, v0, v1, d0, d1, col, ends=True, **kw):
        """A box on the wall; long ones follow the curve."""
        self.quad(u0, u1, v0, v1, d1, col, **kw)
        c = self.cuts(u0, u1)
        for p, q in zip(c, c[1:]):
            for v, up in (v0, -1), (v1, 1):
                self.m.face([self.at(p, v, d0), self.at(q, v, d0), self.at(q, v, d1), self.at(p, v, d1)], col, (0, up, 0), **kw)
        for u, w in ((u0, u0+.05), (u1, u1-.05)) if ends else ():
            e = np.subtract(self.at(u, 0), self.at(w, 0))
            self.m.face([self.at(u, v0, d0), self.at(u, v0, d1), self.at(u, v1, d1), self.at(u, v1, d0)], col, e, **kw)

    def cornice(self, v, steps, col, u0=None, u1=None, back=0., ends=True):
        """Stacked bands [(height, depth), ...] from v up; returns the top."""
        for h, d in steps:
            self.bar(0 if u0 is None else u0, self.L if u1 is None else u1, v, v+h, back, d, col, ends=ends)
            v += h
        return v

    def arch(self, u, v, w, n=10):
        """Points of a half circle of width w that springs at v."""
        return [(u-w/2*math.cos(math.pi*k/n), v+w/2*math.sin(math.pi*k/n)) for k in range(n+1)]

    def wall(self, v0, v1, holes, col, u0=0., u1=None, depth=.35, d=0., reveal=None):
        """The wall between v0 and v1 with holes (u centre, bottom, width, height, arched); arched ones end in a half circle
        and their height includes it. The reveals go `depth` inwards; what fills a hole is up to the caller."""
        u1 = self.L if u1 is None else u1
        reveal = reveal or tuple(int(c*.86) for c in col)
        for h in holes:
            self.reveal(h, d, depth, col, reveal)
        cuts = sorted({u0, u1, *(round(min(max(h[0]+s*h[2]/2, u0), u1), 4) for h in holes for s in (-1, 1))})
        for a, b in zip(cuts, cuts[1:]):                     # each strip is filled above, below and between its holes
            v = v0
            for lo, hi in [*sorted((h[1], h[1]+h[3]) for h in holes if abs(h[0]-(a+b)/2) < h[2]/2), (v1, v1)]:
                if lo-v > .001 and b-a > .001:
                    self.quad(a, b, v, lo, d, col)
                v = max(v, hi)

    def reveal(self, h, d, depth, col, tint):
        """The sides of a hole and, for an arched one, the wall left over its half circle."""
        c, lo, w, hh, arched = h
        a, b, top = c-w/2, c+w/2, lo+hh
        spring = top-w/2 if arched else top
        for s, q in (a, 1), (b, -1):
            t = np.subtract(self.at(s+q*.05, 0), self.at(s, 0))
            self.m.face([self.at(s, lo, d), self.at(s, spring, d), self.at(s, spring, d-depth), self.at(s, lo, d-depth)], tint, t)
        self.m.face([self.at(a, lo, d), self.at(b, lo, d), self.at(b, lo, d-depth), self.at(a, lo, d-depth)], tint, (0, 1, 0))
        line = self.arch(c, spring, w) if arched else [(a, top), (b, top)]
        for p, q in zip(line, line[1:]):
            if arched:
                n = self.normal((p[0]+q[0])/2)
                P, Q = [(p[0], top), *([p] if p[1] < top-1e-6 else [])], [*([q] if q[1] < top-1e-6 else []), (q[0], top)]
                self.m.face([self.at(*x, d) for x in P+Q], col, (n[0], 0, n[1]))
            e = np.subtract(self.at(c, spring-.01), self.at((p[0]+q[0])/2, (p[1]+q[1])/2))
            self.m.face([self.at(*p, d), self.at(*q, d), self.at(*q, d-depth), self.at(*p, d-depth)], tint, e)

    def window(self, h, depth=.3, d=0., cols=2, rows=(.6,), frame=FRAME, glass=GLASS, lit=True):
        """Glass, frame, mullions and transoms (fractions of the height) in a hole."""
        c, lo, w, hh, arched = h
        a, b, top = c-w/2, c+w/2, lo+hh
        spring = top-w/2 if arched else top
        g, f = d-depth, .09
        kw = dict(mat=2, light=self.m.pane() if lit else 0)
        self.quad(a, b, lo, spring, g, glass, **kw)
        n = self.normal(c)
        if arched:
            pts = self.arch(c, spring, w)
            for p, q in zip(pts, pts[1:]):
                self.m.face([self.at(c, spring, g), self.at(*p, g), self.at(*q, g)], glass, (n[0], 0, n[1]), **kw)
                s = 1-2*f/w
                P, Q = [(c+(x-c)*s, spring+(y-spring)*s) for x, y in (p, q)]
                self.m.face([self.at(*p, g+.06), self.at(*q, g+.06), self.at(*Q, g+.06), self.at(*P, g+.06)], frame, (n[0], 0, n[1]))
            self.bar(a, b, spring-f/2, spring+f/2, g, g+.07, frame, ends=False)
        for x in (a, b-f):
            self.bar(x, x+f, lo, spring, g, g+.07, frame, ends=False)
        for y in (lo, *(() if arched else (top-f,))):
            self.bar(a, b, y, y+f, g, g+.07, frame, ends=False)
        for k in range(1, cols):
            x = a+w*k/cols
            hi = spring+(math.sqrt(max(0, (w/2)**2-(x-c)**2)) if arched else 0)
            self.bar(x-f/2, x+f/2, lo, hi, g, g+.07, frame, ends=False)
        for r in rows:
            self.bar(a, b, lo+(spring-lo)*r-f/2, lo+(spring-lo)*r+f/2, g, g+.07, frame, ends=False)

    def archivolt(self, h, col, width=.3, d=.08, key=True, base=0.):
        """Moulding round an arched hole."""
        c, lo, w, hh, _ = h
        v = lo+hh-w/2
        p, q = self.arch(c, v, w, 12), self.arch(c, v, w+2*width, 12)
        for k in range(12):
            self.prism([p[k], p[k+1], q[k+1], q[k]], base, base+d, col)
        if key:
            self.prism([(c-width*.4, lo+hh-.05), (c+width*.4, lo+hh-.05), (c+width*.6, lo+hh+width*1.25), (c-width*.6, lo+hh+width*1.25)], base, base+d*1.8, col)

    def surround(self, h, col, width=.22, d=.08, sill=True, hood=None, base=0.):
        """Frame of a square-headed hole with a sill and, for `hood`, a cornice or a pediment."""
        c, lo, w, hh, _ = h
        a, b, top = c-w/2, c+w/2, lo+hh
        for x in (a-width, b):
            self.bar(x, x+width, lo, top, base, base+d, col)
        self.bar(a-width, b+width, top, top+width, base, base+d, col)
        if sill:
            self.bar(a-width-.08, b+width+.08, lo-.18, lo, base, base+d+.14, col)
        if hood:
            y, e = top+width+.12, width+.18
            self.bar(a-e, b+e, y, y+.16, base, base+d+.2, col)
            if hood == "pediment":
                r = (w/2+e)*.5
                self.prism([(a-e, y+.16), (b+e, y+.16), (c, y+.16+r)], base, base+d+.08, col)
                for s in (a-e, b+e):
                    self.prism([(s, y+.16), (c, y+.16+r), (c, y+.34+r), (s, y+.34)], base, base+d+.24, col)

    def column(self, u, v, h, r, col, d=0., n=16):
        """Round column with base and capital whose axis stands d in front of the wall."""
        x, _, z = self.at(u, 0, d)
        self.m.block(x, v, z, r*2.7, r*.4, r*2.7, col, yaw=math.atan2(*self.normal(u)[::-1]))
        self.m.turned(x, z, [(r*1.3, v+r*.4), (r*1.3, v+r*.7), (r*1.05, v+r), (r, v+r*1.2), (r*.86, v+h-r*2.2), (r*1.0, v+h-r*2.1), (r*.95, v+h-r*1.8),
                             (r*1.35, v+h-r*.5)], col, n=n, cap_bot=False)
        self.m.block(x, v+h-r*.5, z, r*2.8, r*.5, r*2.8, col, yaw=math.atan2(*self.normal(u)[::-1]))

    def balustrade(self, v, h, col, d=0., u0=0., u1=None, pitch=4.):
        """Plinth, balusters, handrail and pedestals along the wall."""
        u1 = self.L if u1 is None else u1
        self.bar(u0, u1, v, v+h*.18, d-.17, d+.17, col)
        self.bar(u0, u1, v+h*.84, v+h, d-.2, d+.2, col)
        self.quad(u0, u1, v+h*.84, v+h, d-.2, col)
        k = max(1, round((u1-u0)/pitch))
        for i in range(k+1):
            u = min(max(u0+(u1-u0)*i/k, u0+.25), u1-.25)
            x, _, z = self.at(u, 0, d)
            self.m.block(x, v, z, .52, h+.1, .52, col, yaw=math.atan2(*self.normal(u)[::-1]))
        c = max(1, round((u1-u0)/.42))
        for i in range(c):
            x, _, z = self.at(u0+(u1-u0)*(i+.5)/c, 0, d)
            self.m.turned(x, z, [(.07, v+h*.18), (.12, v+h*.36), (.055, v+h*.66), (.1, v+h*.84)], col, n=6, cap_bot=False, cap_top=False)

    def text(self, s, u, v, h, d0, d1, col, font="DejaVuSans-Bold.ttf", **kw):
        """Raised letters centred on u with their feet at v, cut into boxes from the game's own font."""
        from PIL import Image, ImageDraw, ImageFont
        f = ImageFont.truetype(str(ROOT / "assets/fonts" / font), 40)
        x0, y0, x1, y1 = f.getbbox(s)
        im = Image.new("L", (x1-x0, y1-y0))
        ImageDraw.Draw(im).text((-x0, -y0), s, fill=255, font=f)
        a = np.asarray(im) > 127
        n, t = self.normal(u), np.subtract(self.at(u+.1, 0), self.at(u, 0))
        if t[0]*n[1]-t[2]*n[0] < 0:                          # u runs to the left for someone who looks at the wall
            a = a[:, ::-1]
        k, runs = h/a.shape[0], {}
        for y in range(a.shape[0]+1):
            e = np.flatnonzero(np.diff(np.r_[0, a[y], 0])) if y < a.shape[0] else []
            now = {(int(p), int(q)): runs.get((int(p), int(q)), y) for p, q in zip(e[::2], e[1::2])}
            for (p, q), y0 in runs.items():
                if (p, q) not in now:
                    P, Q = u+(p-a.shape[1]/2)*k, u+(q-a.shape[1]/2)*k
                    self.bar(P, Q, v+h-y*k, v+h-y0*k, d0, d1, col, **kw)
            runs = now

    def rustic(self, v0, v1, holes, col, d=.07, course=.62, u0=0., u1=None, dark=None):
        """Coursed ashlar blocks that stand proud of the wall and leave the holes free."""
        u1 = self.L if u1 is None else u1
        n = max(1, round((v1-v0)/course))
        for k in range(n):
            a, b = v0+(v1-v0)*k/n+.035, v0+(v1-v0)*(k+1)/n-.035
            gaps = []
            for c, lo, w, hh, arched in holes:
                if a < lo+hh and b > lo:
                    s = lo+hh-w/2
                    q = math.sqrt(max(0., (w/2)**2-max(0., a-s)**2)) if arched else w/2
                    gaps.append((c-q-.02, c+q+.02))
            u = u0
            for g0, g1 in [*sorted(gaps), (u1, u1)]:
                if g0-u > .15:
                    self.bar(u, g0, a, b, 0, d, col if k % 2 or not dark else dark)
                u = max(u, g1)
