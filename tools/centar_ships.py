"""The three ships on the Vardar in Centar, from photographs: restaurants built as galleons on concrete piers, bows upstream.

    python tools/centar_ships.py [--world data/cache/world]
"""
import math

import numpy as np

import centar_river as river
from centar_buildings import ring as building_ring
from centar_facade import Building
from centar_river import Part

GOLD, IRON, CONCRETE = (212, 170, 62), (30, 32, 36), (148, 146, 140)
GLASS, LIT = (30, 40, 50), (255, 214, 140)
OAK, DECK = (92, 50, 34), (122, 84, 56)


class Ship(Part):
    """Hull and fittings in ship coordinates: f metres towards the bow, h above the water, s towards the south bank."""

    def __init__(self, x, z, yaw, aft, fore, beam, blunt=2.0, bilge=.70):
        super().__init__(x, z)
        self.water = min(river.W.ground_y(x+d*math.sin(yaw), z-d*math.cos(yaw)) for d in range(8, 20, 3))
        self.fwd, self.side, self.yaw = (-math.cos(yaw), -math.sin(yaw)), (-math.sin(yaw), math.cos(yaw)), yaw
        self.decks = []
        self.aft, self.fore, self.beam, self.blunt, self.bilge = aft, fore, beam/2, blunt, bilge

    def P(self, f, h, s=0.):
        return self.cx+self.fwd[0]*f+self.side[0]*s, self.water+h, self.cz+self.fwd[1]*f+self.side[1]*s

    def V(self, f, h, s):
        return self.fwd[0]*f+self.side[0]*s, h, self.fwd[1]*f+self.side[1]*s

    def plate(self, pts, out, col, **kw):
        self.face([self.P(*p) for p in pts], col, self.V(*out), **kw)

    def bar(self, a, b, r, col, r1=None, **kw):
        self.pipe(self.P(*a), self.P(*b), r, r if r1 is None else r1, col, **{"n": 6, **kw})

    def brick(self, f0, f1, h0, h1, s0, s1, col, **kw):
        self.block(*self.P((f0+f1)/2, h0, (s0+s1)/2), abs(f1-f0), h1-h0, abs(s1-s0), col, yaw=self.yaw, **kw)

    # ---- the hull: a round barrel, full amidships, closed by a rounded stern and bow
    def half(self, f, h, lo, hi):
        """Half the breadth of the hull at f, h."""
        t = min(1., max(0., (h-lo)/(hi-lo)))
        round_ = self.bilge+(1-self.bilge)*math.sin(math.pi*min(1., .08+t*.80)) - .05*max(0., t-.75)/.25
        if f > self.mid:
            u = (f-self.mid)/(self.fore-self.mid)
        elif f < self.back:
            u = (self.back-f)/(self.back-self.aft)*.93
        else:
            u = 0.
        return self.beam*round_*max(0., 1-u**self.blunt)**(1/self.blunt)

    def stations(self, f0=None, f1=None):
        f0, f1 = self.aft if f0 is None else f0, self.fore if f1 is None else f1
        c = [self.aft+(self.back-self.aft)*(1-math.cos(math.pi/2*k/8)) for k in range(8)]
        c += list(np.linspace(self.back, self.mid, 9))
        c += [self.mid+(self.fore-self.mid)*math.sin(math.pi/2*k/14) for k in range(1, 15)]
        return [f0]+[f for f in c if f0+.05 < f < f1-.05]+[f1]

    def hull(self, strakes, lo, hi, f0=None, f1=None):
        """strakes: (h0, h1, colour, how far it stands out)."""
        F = self.stations(f0, f1)
        for h0, h1, col, d in strakes:
            n = max(1, round((h1-h0)/.45))
            H = np.linspace(h0, h1, n+1)
            for a, b in zip(F, F[1:]):
                for p, q in zip(H, H[1:]):
                    for k in (1, -1):
                        wide = [self.half(f, h, lo, hi)+d for f, h in ((a, p), (b, p), (b, q), (a, q))]
                        self.plate([(a, p, k*wide[0]), (b, p, k*wide[1]), (b, q, k*wide[2]), (a, q, k*wide[3])],
                                   (-(wide[1]-wide[0])/(b-a), -.05, k), col)
            for f, out in ((F[0], -1), (F[-1], 1)):
                a, b = self.half(f, h0, lo, hi)+d, self.half(f, h1, lo, hi)+d
                if a > .2:
                    self.plate([(f, h0, -a), (f, h0, a), (f, h1, b), (f, h1, -b)], (out, 0, 0), col)
            if d > .03:
                for a, b in zip(F, F[1:]):
                    for h, up in ((h1, 1), (h0, -1)):
                        for k in (1, -1):
                            wa, wb = self.half(a, h, lo, hi), self.half(b, h, lo, hi)
                            self.plate([(a, h, k*wa), (b, h, k*wb), (b, h, k*(wb+d)), (a, h, k*(wa+d))], (0, up, 0), col)

    def floor(self, h, lo, hi, f0, f1, col, inset=0., up=1):
        F = self.stations(f0, f1)
        for a, b in zip(F, F[1:]):
            wa, wb = (max(0., self.half(f, h, lo, hi)-inset) for f in (a, b))
            self.plate([(a, h, -wa), (b, h, -wb), (b, h, wb), (a, h, wa)], (0, up, 0), col)

    def rail(self, h, lo, hi, f0, f1, col, inset=.15, high=1.0, pitch=.42, turned=True, sides=(1, -1)):
        """Balustrade round the edge of a deck."""
        for k in sides:
            F = [f for f in self.stations(f0, f1)]
            line = [(f, k*max(0., self.half(f, h, lo, hi)-inset)) for f in F]
            for (a, s), (b, t) in zip(line, line[1:]):
                self.bar((a, h+high, s), (b, h+high, t), .07, col, n=5)
                self.bar((a, h+.12, s), (b, h+.12, t), .05, col, n=4)
                n = max(1, round(math.hypot(b-a, t-s)/pitch))
                for i in range(n):
                    u = (i+.5)/n
                    x, y, z = self.P(a+(b-a)*u, h, s+(t-s)*u)
                    if turned:
                        self.turned(x, z, [(.04, y+.12), (.085, y+.35), (.035, y+.65), (.055, y+high-.05)], col, n=6, cap_bot=False, cap_top=False)
                    else:
                        self.bar((a+(b-a)*u, h, s+(t-s)*u), (a+(b-a)*u, h+high, s+(t-s)*u), .02, col, n=4)

    def port(self, f, h, w, tall, lo, hi, frame, sides=(1, -1), fancy=False, flap=False):
        """A window in the hull: dark pane in a raised frame that follows the planking."""
        for k in sides:
            def q(df, dh, d):
                return f+df, h+dh, k*(self.half(f+df, h+dh, lo, hi)+d)
            slope = (self.half(f+.2, h, lo, hi)-self.half(f-.2, h, lo, hi))/.4
            out = (-slope, 0, k)
            self.light += 1
            a, b = w/2, tall/2
            self.plate([q(-a, -b, .05), q(a, -b, .05), q(a, b, .05), q(-a, b, .05)], out, GLASS, mat=2, light=self.light)
            e = .16 if fancy else .1
            for u0, u1, v0, v1 in (-a-e, a+e, b, b+e), (-a-e, a+e, -b-e, -b), (-a-e, -a, -b, b), (a, a+e, -b, b):
                self.plate([q(u0, v0, .1), q(u1, v0, .1), q(u1, v1, .1), q(u0, v1, .1)], out, frame)
            if fancy:                                            # gilt scrolls round the frame
                for u, v in (0, b+.3), (-a-.2, b+.1), (a+.2, b+.1), (-a-.2, -b-.1), (a+.2, -b-.1), (-a-.24, 0), (a+.24, 0):
                    self.ball(self.P(*q(u, v, .1)), (0, 1, 0), .13, .17 if u == 0 else .13, .13, GOLD, st=4, sl=6, mat=1)
            else:
                self.plate([q(-.03, -b, .08), q(.03, -b, .08), q(.03, b, .08), q(-.03, b, .08)], out, frame)
            if flap:                                             # top-hung sash held open
                c = q(0, b, 0)[2]
                self.plate([(f-a, h+b, c+k*.1), (f+a, h+b, c+k*.1), (f+a, h+b-.35, c+k*.55), (f-a, h+b-.35, c+k*.55)], (0, 1, k), IRON)
                self.plate([(f-a, h+b, c+k*.1), (f+a, h+b, c+k*.1), (f+a, h+b-.35, c+k*.55), (f-a, h+b-.35, c+k*.55)], (0, -1, -k), IRON)

    def beak(self, line, col, thick=.35):
        """The black knee under the bowsprit: outline [(f, h), ...] as a triangle fan round its first point."""
        for a, b in zip(line[1:], line[2:]):
            for k in (1, -1):
                self.plate([(*line[0], k*thick/2), (*a, k*thick/2), (*b, k*thick/2)], (0, 0, k), col)
        for a, b in zip(line, line[1:]+line[:1]):
            c = np.mean(line, 0)
            n = np.array([b[1]-a[1], a[0]-b[0]], float)
            n *= 1 if n @ ((np.add(a, b))/2-c) > 0 else -1
            self.plate([(*a, -thick/2), (*b, -thick/2), (*b, thick/2), (*a, thick/2)], (n[0], n[1], 0), col)

    def mast(self, f, h0, h1, yards, col, r=.2, nest=None, slant=0.):
        """yards: (height, half length)."""
        self.bar((f, h0, 0), (f, h1, 0), r, col, r1=r*.45, n=10)
        for h, half in yards:
            self.bar((f+.25, h+slant*half, -half), (f+.25, h-slant*half, half), .11, col, n=7)
            for s in (-half, half):
                self.bar((f, min(h1, h+2.2), 0), (f+.25, h-slant*s, s*.97), .018, IRON, n=3)
        if nest:
            x, y, z = self.P(f, nest)
            self.turned(x, z, [(.3, y-.5), (1.1, y-.05), (1.1, y+.05), (.2, y+.05)], IRON, n=14, mat=1)
            for k in range(12):
                a = [1.1*g(math.tau*k/12) for g in (math.cos, math.sin)]
                b = [1.1*g(math.tau*(k+1)/12) for g in (math.cos, math.sin)]
                self.pipe((x+a[0], y, z+a[1]), (x+a[0], y+.9, z+a[1]), .02, .02, IRON, n=4)
                for v in .5, .9:
                    self.pipe((x+a[0], y+v, z+a[1]), (x+b[0], y+v, z+b[1]), .025, .025, IRON, n=4)
            for h in np.arange(h0+.5, nest-.5, .45):             # ladder
                self.bar((f-.32, h, -.2), (f-.32, h, .2), .02, IRON, n=3)
            for s in (-.2, .2):
                self.bar((f-.32, h0, s), (f-.32, nest, s), .025, IRON, n=4)

    def rope(self, a, b, sag=0., r=.018, col=IRON, n=1, pennants=False):
        P = [np.add(a, np.multiply(np.subtract(b, a), t))-(0, sag*4*t*(1-t), 0) for t in np.linspace(0, 1, n+1)]
        for p, q in zip(P, P[1:]):
            self.bar(tuple(p), tuple(q), r, col, n=3)
            if pennants:
                c = (p+q)/2
                col_ = ((206, 36, 36), (240, 196, 44), (40, 90, 170), (236, 236, 230))[int(abs(c[0]*3)) % 4]
                for k in (1, -1):
                    self.plate([tuple(p), tuple(q), tuple(c-(0, .38, 0))], (0, 0, k), col_)

    def piers(self, F, col=CONCRETE):
        for f in F:
            for s in (-self.beam*.45, self.beam*.45):
                x, y, z = self.P(f, 0, s)
                self.turned(x, z, [(.55, y-3.), (.55, y+1.)], col, n=12)

    def fence(self, a, b, lo, hi):
        """Colliders of a rail between two points (f, h, s)."""
        n = max(1, math.ceil(math.dist(a, b)/.45))
        for i in range(n+1):
            x, y, z = self.P(*(np.array(a)+np.subtract(b, a)*i/n))
            self.solid(x, z, .16, y+lo, y+hi)

    def open_deck(self, h, lo, hi, f0, f1, gate, things=()):
        """People may walk between f0 and f1 at height h; the rail has a gate (f, width) for the gangway. things: (f, s, radius, height)."""
        F = list(np.arange(f0, f1, 1.))+[f1]
        half = [max(.5, self.half(f, h, lo, hi)-.2) for f in F]
        self.decks.append([(*self.P(f, h), w) for f, w in zip(F, half)])
        for k in (1, -1):
            for f, w, g, v in zip(F, half, F[1:], half[1:]):
                for i in range(3):
                    u = (i+.5)/3
                    a = f+(g-f)*u
                    if k < 0 or abs(a-gate[0]) > gate[1]/2+.1:
                        x, y, z = self.P(a, h, k*(w+(v-w)*u))
                        self.solid(x, z, .2, y-.2, y+1.)
        for f, w in (F[0], half[0]), (F[-1], half[-1]):
            self.fence((f, h, -w), (f, h, w), -.2, 1.)
        for f, s, r, top in things:
            x, y, z = self.P(f, h, s)
            self.solid(x, z, r, y-.2, y+top)

    def gangway(self, f, h, s, reach, wide, col, rail, walk=False):
        """From the ship's side at f, h to the quay; ends at the first ground as high as `reach` allows. -> (length, end height)."""
        end, eh = None, None
        for k in np.arange(self.beam+2, self.beam+34, .5):
            x, _, z = self.P(f, 0, k)
            g = river.W.ground_y(x, z)-self.water
            if g > reach:
                end, eh = k+.6, g+.06
                break
        if end is None:
            raise SystemExit(f"no quay for the gangway of {self.cx, self.cz}")
        n = max(2, round((end-s)/1.6))
        rows = [(s+(end-s)*i/n, h+(eh-h)*i/n) for i in range(n+1)]
        for (a, p), (b, q) in zip(rows, rows[1:]):
            for up, d in ((1, 0), (-1, -.22)):
                self.plate([(f-wide/2, p+d, a), (f+wide/2, p+d, a), (f+wide/2, q+d, b), (f-wide/2, q+d, b)], (0, up, 0), col)
            for k in (1, -1):
                e = f+k*wide/2
                self.plate([(e, p-.3, a), (e, q-.3, b), (e, q+.05, b), (e, p+.05, a)], (k, 0, 0), IRON)
                self.bar((e, p, a), (e, p+1.1, a), .05, IRON, n=6)
                self.bar((e, p+1.1, a), (e, q+1.1, b), .045, rail, n=5)
                self.bar((e, p+.15, a), (e, q+.15, b), .03, rail, n=4)
                for i in range(5):                               # wrought scrolls
                    u = (i+.5)/5
                    self.bar((e, p+(q-p)*u+.15, a+(b-a)*u), (e, p+(q-p)*u+1.1, a+(b-a)*u), .018, rail, n=3)
        if walk:                                                 # its slope is a deck, its rails stop people
            self.decks.append([(*self.P(f, p, a), wide/2-.1) for a, p in rows])
            for k in (1, -1):
                self.fence((f+k*wide/2, h, s), (f+k*wide/2, eh, end), -.2, 1.1)
        for i, (a, p) in enumerate(rows):
            x, _, z = self.P(f, 0, a)
            g = river.W.ground_y(x, z)
            if self.water+p-g < 2.1:                             # too low to walk under
                self.solid(x, z, wide/2, g-.5, self.water+p+(-.4 if walk else 1.1))
            elif i % 4 == 3:
                for k in (1, -1):
                    self.bar((f+k*wide*.4, p-.2, a), (f+k*wide*.4, -3., a), .12, IRON, n=8)
                    x, y, z = self.P(f+k*wide*.4, p, a)
                    self.solid(x, z, .15, y-p-3, y)
        return rows

    def lantern(self, f, h, s, size=.16):
        self.light += 1
        x, y, z = self.P(f, h, s)
        self.turned(x, z, [(size*.6, y-size*1.6), (size, y), (size*.3, y+size)], LIT, n=6, mat=2, light=self.light, smooth=False)
        self.turned(x, z, [(size*1.3, y), (.02, y+size*1.4)], IRON, n=6, mat=1, smooth=False)

    def colliders(self, top, low=-3., deck=None):
        """The hull as posts up to `top`; under an open deck (f0, f1, height) they end below the boards."""
        for f in np.arange(self.aft+1.6, self.fore-1., 1.9):
            w = max(self.half(f, 3., 0, 7), .6)
            r = min(w, 2.4)
            for s in {round(v, 1) for v in ((0.,) if w <= r else (-(w-r), 0., w-r))}:
                x, y, z = self.P(f, 0, s)
                self.solid(x, z, r, y+low, y+(deck[2]-.35 if deck and deck[0]-.3 < f < deck[1]+.3 else top))

    def finish(self, name, address, way=None, **extra):
        end = [self.P(f, 0, s) for f, s in ((self.aft-1, -self.beam-1), (self.fore+9, -self.beam-1), (self.fore+9, self.beam+1), (self.aft-1, self.beam+1))]
        self.write(name, [(p[0], p[2]) for p in end], address,
                   decks=[[[round(float(v), 2) for v in (x, z, y, w)] for x, y, z, w in d] for d in self.decks],
                   **extra, **({"afloat": building_ring(way)} if way else {}))


def royal():
    """Royal Macedonia, west of the Stone Bridge: brown and red with gilt lines, round bow castle and a golden mermaid."""
    m = Ship(352., 6., .80, -14.5, 14., 9.6, blunt=2.3)
    m.mid, m.back = 7., -9.
    brown, red, lo, hi = (70, 44, 34), (158, 34, 26), .7, 7.2
    m.piers((-11., -5.5, 0., 5.5, 10.))
    m.hull([(.7, 1.7, brown, 0), (1.7, 3.0, red, 0), (3.0, 4.5, brown, 0), (4.5, 5.9, red, 0), (5.9, 7.2, brown, 0),
            (1.0, 1.12, brown, .12)]+[(h-.08, h+.08, GOLD, .09) for h in (1.7, 3.0, 4.5, 5.9)], lo, hi)
    m.floor(.7, lo, hi, m.aft, m.fore, brown, up=-1)
    m.floor(7.2, lo, hi, m.aft, m.fore, DECK)
    for k in range(9):
        m.port(-11.2+k*2.45, 5.2, .72, .86, lo, hi, GOLD, fancy=True)
    for f in (-8.4, 5.4, 8.6):
        m.port(f, 2.35, .72, .8, lo, hi, GOLD, fancy=True)
    # bow castle: a drum of upright boards with two portholes, and the deck house aft
    m.hull([(7.2, 9.1, (62, 38, 32), -.05), (9.1, 9.3, IRON, .1)], lo, hi, f0=9.4)
    m.floor(9.3, lo, hi, 9.4, m.fore, (120, 120, 122))
    for f in np.arange(9.8, 13.8, .5):
        for k in (1, -1):
            w = m.half(f, 7.2, lo, hi)
            m.bar((f, 7.25, k*w), (f, 9.1, k*w), .03, IRON, n=3)
    for f in (10.6, 12.2):
        for k in (1, -1):
            slope = (m.half(f+.2, 8, lo, hi)-m.half(f-.2, 8, lo, hi))/.4
            c, n = np.array((f, 8.4, k*m.half(f, 8.4, lo, hi))), np.array((-slope, 0, k))/math.hypot(slope, 1)
            m.light += 1
            m.bar(tuple(c-n*.1), tuple(c+n*.12), .4, IRON, n=16, mat=1)
            m.bar(tuple(c), tuple(c+n*.15), .3, GLASS, n=16, mat=2, light=m.light)
    m.rail(7.2, lo, hi, -12.5, 9.4, brown, high=.95)
    m.hull([(7.2, 9.4, (62, 38, 32), -.05), (9.4, 9.6, IRON, .1)], lo, hi, f1=-12.5)
    m.floor(9.6, lo, hi, m.aft, -12.5, (120, 120, 122))
    # the terrace under its white canvas roofs on dark steel
    for f in np.arange(-12., 9.5, 3.05):
        w = m.half(f, 7.2, lo, hi)-.35
        for s in (-w, w):
            m.bar((f, 7.2, s), (f, 9.5, s), .06, IRON)
        m.bar((f, 9.5, -w), (f, 9.5, w), .06, IRON)
    for a, b in (-12.2, -5.2), (-4.9, 2.1), (2.4, 9.4):
        wa, wb = (m.half(f, 7.2, lo, hi)+.1 for f in (a, b))
        for s0, h0, s1, h1 in ((1, 9.5, .5, 10.15), (.5, 10.15, 0, 10.35), (0, 10.35, -.5, 10.15), (-.5, 10.15, -1, 9.5)):
            q = [(a, h0, s0*wa), (b, h0, s0*wb), (b, h1, s1*wb), (a, h1, s1*wa)]
            m.plate(q, (0, 1, 0), (232, 230, 224))
            m.plate([(f, h-.05, s) for f, h, s in q], (0, -1, 0), (214, 210, 200))
        for f, w, k in (a, wa, -1), (b, wb, 1):
            m.plate([(f, 9.5, -w), (f, 9.5, w), (f, 10.15, w*.5), (f, 10.15, -w*.5)], (k, 0, 0), (226, 224, 216))
        for f in np.arange(a+1.2, b, 2.2):
            m.lantern(f, 9.1, 0, .12)
    for f in np.arange(-11., 9., 2.6):                           # tables set along the rails
        for s in (-2.6, 0, 2.6):
            if s > 0 and abs(f+6.5) < 1.6:                       # the way in from the gangway
                continue
            x, y, z = m.P(f, 7.2, s)
            m.turned(x, z, [(.25, y+.02), (.05, y+.06), (.05, y+.72), (.48, y+.72), (.48, y+.77)], (236, 230, 220), n=10)
            for d in (-.8, .8):
                m.brick(f+d-.22, f+d+.22, 7.2, 7.66, s-.22, s+.22, (96, 30, 34))
                m.brick(f+d*1.25-.04, f+d*1.25+.04, 7.6, 8.1, s-.22, s+.22, (96, 30, 34))
    # three masts, one yard each, with strings of pennants
    for f, h, w in (-8.5, 12.6, 2.1), (.5, 16.2, 3.1), (8.3, 13.6, 2.):
        m.mast(f, 7.2, h, [(h-.9, w)], (54, 40, 36), r=.17)
    tips = [(-8.5, 12.2), (.5, 15.4), (8.3, 13.2)]
    for (a, p), (b, q) in zip(tips, tips[1:]):
        m.rope((a, p, 0), (b, q, 0), 1.2, n=22, pennants=True)
        m.rope((a, p, 1.6), (b, q, 2.4), .5, n=6)
    m.flag(*m.P(.5, 14.6), .9)
    # black knee with the mermaid
    m.beak([(13.6, 1.6), (13.6, 7.1), (20.6, 7.3), (20.4, 6.7), (17.6, 5.6), (15.6, 3.6), (14.6, 1.6)], (52, 40, 36), .5)
    body = [(15.6, 8.1, .30), (16.6, 8.0, .36), (17.6, 8.35, .30), (18.5, 8.75, .34), (19.3, 9.05, .22)]
    for (a, h, r), (b, k, t) in zip(body, body[1:]):
        m.bar((a, h, 0), (b, k, 0), r, GOLD, r1=t, n=10, mat=1)
    m.ball(m.P(19.6, 9.25), (0, 1, 0), .24, .28, .24, GOLD, st=6, sl=10, mat=1)
    m.bar((19.4, 9.35, 0), (18.6, 8.95, 0), .2, GOLD, r1=.1, n=8, mat=1)
    for s in (-.3, .3):
        m.bar((18.6, 8.8, s), (18.2, 8.15, s*1.5), .1, GOLD, r1=.07, n=6, mat=1)
    for a, b in ((15.6, 8.1), (14.9, 8.5)), ((14.9, 8.5), (14.7, 9.1)), ((14.7, 9.1), (15.1, 9.5)):
        m.bar((a[0], a[1], 0), (b[0], b[1], 0), .22, GOLD, r1=.14, n=8, mat=1)
    for s in (-1, 1):
        m.bar((15.05, 9.4, 0), (14.7, 9.95, s*.5), .13, GOLD, r1=.02, n=6, mat=1)
    # upper gangway with lamp arches, lower service door with its barrel hood
    rows = m.gangway(-6.5, 7.3, 4.4, 4.1, 2.2, (70, 60, 54), IRON, walk=True)
    for a, p in rows[1::3]:
        arch = [(-6.5+1.1*math.cos(t), p+2.5+.7*math.sin(t), a) for t in np.linspace(0, math.pi, 9)]
        for k in (1, -1):
            m.bar((-6.5+k*1.1, p+1.0, a), (-6.5+k*1.1, p+2.5, a), .04, IRON)
        for p0, p1 in zip(arch, arch[1:]):
            m.bar(p0, p1, .04, IRON)
        m.lantern(-6.5, p+2.8, a, .2)
    w = m.half(7., 2., lo, hi)
    m.gangway(7., 1.35, w-.2, .3, 2.0, (92, 88, 82), IRON)
    m.brick(6.45, 7.55, 1.35, 3.45, w-.3, w+.2, (40, 26, 22))
    for t in range(8):
        a, b = [math.pi*(t+i)/8 for i in (0, 1)]
        for up in (1, -1):
            m.plate([(7+1.1*math.cos(a), 3.2+.8*math.sin(a), w), (7+1.1*math.cos(b), 3.2+.8*math.sin(b), w),
                     (7+1.1*math.cos(b), 3.2+.8*math.sin(b), w+2.), (7+1.1*math.cos(a), 3.2+.8*math.sin(a), w+2.)],
                    (up*math.cos((a+b)/2), up*math.sin((a+b)/2), 0), IRON)
    for s in (5.9, 8.1):
        m.bar((s, 1.3, w+1.9), (s, 3.2, w+1.9), .05, IRON)
    deck = -12.3, 9.2, 7.2
    m.open_deck(7.2, lo, hi, *deck[:2], (-6.5, 2.2), [(f, s, .45, .8) for f in np.arange(-11., 9., 2.6) for s in (-2.6, 0, 2.6) if s <= 0 or abs(f+6.5) > 1.6]
                + [(f, 0, .3, 5.) for f in (-8.5, .5, 8.3)])
    m.colliders(9., deck=deck)
    m.finish("osm_square_galleon_royal", "Брод-ресторан Ројал Македонија, Вардар",
             dropPosts=[[335., 31.6, 1.2]])                     # a bench of the map in the way of the gangway


def senigallia():
    """Hotel and restaurant Senigallia: red and brown planks, black stem with a long bowsprit, glazed poop, two tall masts."""
    m = Ship(533.4, 147.6, .383, -13.5, 12.5, 7.6, blunt=1.75, bilge=.55)
    m.mid, m.back = 1.5, -9.5
    red, wood, dark, rail, trim, lo, hi = (140, 32, 28), (116, 56, 34), (74, 34, 26), (128, 54, 32), (34, 44, 42), -.6, 5.3
    m.hull([(-.6, .5, dark, 0), (.5, 1.5, red, 0), (1.5, 3.1, wood, 0), (3.1, 4.1, red, 0), (4.1, 5.3, wood, 0)]
           + [(h-.05, h+.05, dark, .06) for h in (.5, 1.5, 3.1, 4.1, 4.7)]+[(5.2, 5.36, trim, .14)], lo, hi)
    m.floor(5.3, lo, hi, m.aft, m.fore, DECK)
    for k in range(12):
        m.port(-9.6+k*1.55, 3.62, .72, .5, lo, hi, dark, flap=True)
    for k in range(9):
        m.port(-8.+k*2., 1.02, .8, .45, lo, hi, dark)
    # after house: red panels with windows, the glazed saloon over it, both following the stern
    a = (lo, hi)
    m.hull([(5.3, 8.0, red, -.35), (8.0, 8.35, dark, -.2)], *a, f1=-1.5)
    m.floor(8.35, *a, m.aft, 3.4, DECK, inset=.2)
    m.hull([(8.35, 9.0, red, -.55), (9.0, 10.5, red, -.62), (10.5, 10.75, trim, -.3)], *a, f1=-4.5)
    m.floor(10.75, *a, m.aft, -4.5, trim, inset=.3)
    m.floor(8.05, *a, -1.5, 3.4, dark, inset=.2, up=-1)
    for f in np.arange(-12.3, -4.9, 1.05):                       # saloon windows and the deck below
        for k in (1, -1):
            for h0, h1, d, w in (9.05, 10.4, -.56, .42), (6.0, 7.4, -.30, .3):
                if d == -.30 and k == 1 and -8.6 < f < -5.4:
                    continue
                q = lambda df: k*(m.half(f+df, 5.3, *a)+d)
                m.light += 1
                m.plate([(f-w, h0, q(-w)), (f+w, h0, q(w)), (f+w, h1, q(w)), (f-w, h1, q(-w))], (-(m.half(f+.2, 5.3, *a)-m.half(f-.2, 5.3, *a))/.4, 0, k), GLASS, mat=2, light=m.light)
                m.bar((f-.52, h0-.1, k*(m.half(f-.52, 5.3, *a)+d)), (f-.52, h1+.1, k*(m.half(f-.52, 5.3, *a)+d)), .06, dark, n=5)
    e, w = m.aft-.02, m.half(m.aft, 5.3, *a)-.75                 # stern gallery
    for s in (-w/2, w/2):
        m.light += 1
        for h0, h1 in (9.05, 10.4), (6.0, 7.4):
            m.plate([(e, h0, s-w*.4), (e, h0, s+w*.4), (e, h1, s+w*.4), (e, h1, s-w*.4)], (-1, 0, 0), GLASS, mat=2, light=m.light)
    w = m.half(-4.5, 5.3, *a)-.6
    m.light += 1
    m.plate([(-4.47, 8.5, -w*.75), (-4.47, 8.5, w*.75), (-4.47, 10.4, w*.75), (-4.47, 10.4, -w*.75)], (1, 0, 0), GLASS, mat=2, light=m.light)
    # rails, the pair of stairs from the fore deck, pergola of light steel
    m.rail(5.36, *a, 3.4, m.fore-.3, rail, inset=.2)
    m.rail(8.35, *a, -4.3, 3.4, rail, inset=.25)
    for s0, s1 in (-1.6, 1.6),:
        m.bar((3.35, 9.35, s0), (3.35, 9.35, s1), .07, rail)
        for s in np.arange(s0, s1+.1, .4):
            m.bar((3.35, 8.35, s), (3.35, 9.35, s), .05, rail, n=5)
    for k in (1, -1):
        s0, s1 = sorted((k*1.75, k*2.85))
        for i in range(14):
            f, h = 3.4+i*.27, 8.35-(i+1)*3.0/14
            m.brick(f, f+.29, h-.12, h, s0, s1, wood)
        for s in (s0, s1):
            m.bar((3.4, 9.3, s), (7.2, 6.3, s), .06, rail, n=5)
            m.bar((3.4, 8.2, s), (7.2, 5.3, s), .12, dark, n=4)
            for i in range(9):
                f = 3.6+i*.42
                m.bar((f, 8.2-(f-3.4)*.77, s), (f, 9.3-(f-3.4)*.77, s), .045, rail, n=5)
    for f in (-1.5, 3.2):                                        # wall under the terrace, open towards the bow
        for k in (1, -1):
            m.bar((f, 5.3, k*2.4), (f, 8.1, k*2.4), .1, dark)
    w = m.half(-1.5, 5.3, *a)-.35
    m.light += 1
    m.plate([(-1.47, 5.5, -w*.8), (-1.47, 5.5, w*.8), (-1.47, 7.9, w*.8), (-1.47, 7.9, -w*.8)], (1, 0, 0), GLASS, mat=2, light=m.light)
    for f in (-4., -1.6, .8, 3.):
        for k in (1, -1):
            m.bar((f, 8.35, k*2.3), (f, 10.9, k*2.3), .05, IRON)
        m.bar((f, 10.9, -2.5), (f, 10.9, 2.5), .05, IRON)
        m.bar((f, 11.2, -2.5), (f, 11.2, 2.5), .035, IRON)
        for i in range(8):
            m.bar((f, 10.9, -2.5+i*.625), (f, 11.2, -2.2+i*.625), .02, IRON, n=3)
    for k in (-2.3, 0, 2.3):
        m.bar((-4.2, 10.9, k), (3.2, 10.9, k), .045, IRON)
    for f in (-2.8, -.4, 2.):
        for s in (-1.2, 1.2):
            x, y, z = m.P(f, 8.35, s)
            m.turned(x, z, [(.05, y), (.05, y+.72), (.45, y+.72), (.45, y+.77)], (150, 96, 60), n=10)
            for d in (-.75, .75):
                m.brick(f+d-.2, f+d+.2, 8.35, 8.8, s-.2, s+.2, (70, 44, 34))
        m.lantern(f, 10.6, 0, .13)
    # stem and bowsprit
    m.beak([(11.9, 5.2), (8.6, 5.35), (13.6, 6.2), (20.5, 8.3), (20.6, 7.9), (15.6, 5.2), (13.6, 2.6), (12.9, -.8), (12.0, -.8)], (26, 24, 26), .42)
    m.brick(8.6, 13.6, 5.28, 5.5, -.5, .5, (26, 24, 26))
    # masts with crow's nests
    m.mast(6.6, 5.3, 22.5, [(11.6, 4.6), (15.9, 3.6), (20., 2.2)], (104, 44, 34), r=.24, nest=14.2, slant=.12)
    m.mast(-3.2, 8.35, 20., [(11.8, 4.2), (14.6, 3.1), (18.2, 1.9)], (104, 44, 34), r=.21, nest=16.2, slant=.12)
    for a_, b_ in (((6.6, 21., 0), (19.8, 8.1, 0)), ((6.6, 14., 0), (17., 7.3, 0)), ((-3.2, 19., 0), (6.6, 14., 0)), ((-3.2, 18., 0), (-13., 10.8, 0))):
        m.rope(a_, b_)
    for f, h, base in (6.6, 14., 5.4), (6.6, 20., 5.4), (-3.2, 16., 8.4):
        for k in (1, -1):
            for d in (-1.6, 0., 1.6):
                m.rope((f, h, 0), (f+d, base, k*(m.half(f+d, 5.3, *a)-.1)))
    m.flag(*m.P(-13.2, 13.4), .9)
    m.bar((-13.2, 10.7, 0), (-13.2, 13.5, 0), .05, IRON)
    m.lantern(-13.7, 11.2, 0, .3)
    # entrance under the burgundy awning, wide gangway with white wrought rails
    w = m.half(-7., 5.3, *a)
    m.brick(-8.4, -5.6, 5.25, 5.4, w-.6, w+1.2, wood)
    for f in (-8., -6.6):
        m.light += 1
        m.plate([(f, 5.45, w-.28), (f+1.1, 5.45, w-.28), (f+1.1, 7.6, w-.28), (f, 7.6, w-.28)], (0, 0, 1), (22, 20, 20), mat=2, light=m.light)
    for h, col in (0, (122, 24, 38)), (-.04, (96, 20, 30)):
        m.plate([(-8.8, 8.15+h, w-.3), (-5.2, 8.15+h, w-.3), (-5.2, 7.65+h, w+1.7), (-8.8, 7.65+h, w+1.7)], (0, 1 if h == 0 else -1, 0), col)
    m.plate([(-8.8, 7.65, w+1.7), (-5.2, 7.65, w+1.7), (-5.2, 7.35, w+1.7), (-8.8, 7.35, w+1.7)], (0, 0, 1), (122, 24, 38))
    m.gangway(-7., 5.35, w+1.1, 3., 2.8, (74, 62, 56), (214, 216, 218), walk=True)
    m.colliders(10.)
    m.finish("osm_square_galleon_senigallia", "Брод-хотел Сенигалија, Вардар", 1213928129)


def third():
    """The unfinished ship opposite the Foreign Ministry: dark red panels, tall square poop, terrace under a steel frame, three masts."""
    m = Ship(720.8, 223.9, .40, -14.5, 13.5, 9.4, blunt=2.2, bilge=.72)
    m.mid, m.back = 5.5, -10.
    red, line, frame, lo, hi = (128, 34, 32), (96, 26, 26), (54, 26, 26), .8, 7.4
    m.piers((-11.5, -6., -.5, 5., 9.5))
    m.hull([(.8, 1.5, (66, 62, 60), .05), (1.5, 7.4, red, 0)]+[(h-.03, h+.03, line, .03) for h in (2.6, 3.8, 5., 6.2)]+[(7.3, 7.5, line, .12)], lo, hi)
    m.floor(.8, lo, hi, m.aft, m.fore, CONCRETE, up=-1)
    m.floor(7.4, lo, hi, m.aft, m.fore, (120, 116, 110))
    for k in range(9):
        m.port(-9.+k*2.35, 2.5, .8, .8, lo, hi, frame)
        m.port(-9.+k*2.35, 5.5, .8, .8, lo, hi, frame)
    m.hull([(7.4, 12.8, red, -.05), (12.7, 13., line, .1)]+[(h-.03, h+.03, line, .0) for h in (8.6, 9.8, 11.)], lo, hi, f1=-4.2)
    m.floor(12.4, lo, hi, m.aft, -4.2, (110, 108, 104))
    for h in (8.7, 11.4):
        for f in (-11.8, -9.4, -7., -5.2):
            m.port(f, h, .8, .8, lo, hi, frame)
    for h in (3.5, 5.7, 8.7, 11.4):
        for s in (-1.5, 1.5):
            m.light += 1
            m.plate([(m.aft-.06, h-.4, s-.4), (m.aft-.06, h-.4, s+.4), (m.aft-.06, h+.4, s+.4), (m.aft-.06, h+.4, s-.4)], (-1, 0, 0), GLASS, mat=2, light=m.light)
    m.light += 1
    m.brick(-4.25, -4.12, 7.4, 9.7, -1.2, 1.2, GLASS, mat=2, light=m.light)
    for i in range(18):                                          # stair to the poop
        m.brick(-3.9+i*.26, -3.6+i*.26, 12.4-(i+1)*5./18-.1, 12.4-(i+1)*5./18, 2.3, 3.3, (90, 90, 92))
    for s in (2.3, 3.3):
        m.bar((-3.9, 12.3, s), (.8, 7.4, s), .09, IRON, n=4)
        m.bar((-3.9, 13.3, s), (.8, 8.4, s), .04, IRON, n=4)
    m.rail(7.4, lo, hi, -4., 13., IRON, turned=False, pitch=.5)
    for f in np.arange(-3.4, 8.7, 2.4):
        w = m.half(f, 7.4, lo, hi)-.5
        for s in (-w, w):
            m.bar((f, 7.4, s), (f, 10.2, s), .07, IRON)
        m.bar((f, 10.2, -w), (f, 10.2, w), .08, IRON)
    for u in np.linspace(-1, 1, 7):
        F = np.arange(-3.4, 8.7, 2.4)
        for a, b in zip(F, F[1:]):
            m.bar((a, 10.25, u*(m.half(a, 7.4, lo, hi)-.5)), (b, 10.25, u*(m.half(b, 7.4, lo, hi)-.5)), .05, IRON, n=4)
    m.beak([(13.1, 3.0), (12.6, 7.4), (14.5, 7.7), (22.5, 8.2), (22.5, 7.9), (17., 6.), (14.4, 3.)], (52, 40, 40), .5)
    for f, h, y in ((8.2, 16.4, [(12.6, 2.6), (15., 1.9)]), (1.2, 20.6, [(13.2, 3.4), (16.4, 2.7), (19.2, 1.7)]), (-6., 17.5, [(15., 2.4), (16.8, 1.5)])):
        m.mast(f, 7.4 if f > -5 else 12.4, h, y, (40, 40, 44), r=.2)
    for a, b in ((1.2, 20.), (22.3, 8.1)), ((1.2, 20.), (-6., 17.2)), ((8.2, 16.), (1.2, 16.)), ((-6., 17.2), (-14.2, 13.)):
        m.rope((*a, 0), (*b, 0))
    m.gangway(-2.6, 7.45, m.half(-2.6, 7.4, lo, hi)-.1, 2.9, 2., (96, 92, 88), IRON, walk=True)
    deck = -3.9, 12.4, 7.4
    m.open_deck(7.4, lo, hi, *deck[:2], (-2.6, 2.), [(8.2, 0, .3, 5.), (1.2, 0, .3, 5.)]+[(.6-i*.5, 2.8, .5, .2+i*.53) for i in range(5)])
    m.colliders(12., deck=deck)
    m.finish("osm_square_galleon_srekja", "Брод кај Министерството за надворешни работи, Вардар", 1213928128)


def ships():
    royal()
    senigallia()
    third()
    for way in 1213928129, 1213928128:                      # the map draws two of them as buildings: only a pontoon under the hull stays
        m = Building(building_ring(way))
        m.prism([((x-m.cx)*.7, (z-m.cz)*.7) for x, z in m.ring], -.5, .05, CONCRETE)
        m.write(f"osm_{way}_Centar", "Понтон на брод, Вардар")


if __name__ == "__main__":
    river.BUILD = {"ships": ships, "royal": royal, "senigallia": senigallia, "third": third}
    river.main()
