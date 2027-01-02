"""What stands between the buildings from Centar to Aerodrom: squares, yards with playgrounds, carpet frames and clothes lines, stalls and
kiosks, the pump track, the park by the Academy. Every piece looks for free ground (no road, tree, door path or post), so nothing blocks a way.

    python tools/centar_grounds.py [name ...] [--world data/cache/world]
"""
import json
import math
import random

import numpy as np
import shapely as sh

import centar_river as river
from centar_buildings import ROOT
from centar_facade import Wall
from centar_gtc import Signs, plate
from centar_makedonija import bin_

STEEL, IRON, WOOD, CONC, CONC_D, STONE = (170, 174, 178), (58, 62, 66), (126, 84, 50), (176, 170, 158), (142, 136, 126), (204, 194, 172)
PAINT = ((196, 60, 48), (236, 176, 52), (48, 104, 160), (74, 132, 78), (222, 120, 46))
LEAF = ((66, 98, 48), (82, 116, 58), (54, 84, 42))


class Yard(Signs):
    """Pieces set down one after another, each on ground that is still free."""

    def __init__(self, x0, z0, x1, z1, seed):
        super().__init__((x0+x1)/2, (z0+z1)/2)
        self.box_, self.rng, self.taken, self.count = (x0, z0, x1, z1), random.Random(seed), [], 0

    def ok(self, x, z, r):
        ring = [(x+r*.7*math.cos(a), z+r*.7*math.sin(a)) for a in np.arange(0, math.tau, math.pi/3)] if r > 1.6 else []
        return WAYS.distance(sh.Point(x, z)) > r+.9 and HOUSES.distance(sh.Point(x, z)) > r+1.2 and all(math.dist((x, z), t[:2]) > r+t[2]+.5 for t in self.taken) \
            and all(river.free(a, b, min(r, 1.4), 1.2) for a, b in [(x, z), *ring])

    def put(self, draw, r, x, z, yaw=None, near=14., **kw):
        """Draw a piece at the free spot nearest to x, z."""
        for d in np.arange(0, near, .9):
            for a in np.arange(0, math.tau, max(.3, .9/max(d, .9))) if d else (0.,):
                p = x+d*math.cos(a), z+d*math.sin(a)
                if self.ok(*p, r):
                    self.taken.append((*p, r))
                    self.count += 1
                    draw(self, *p, self.rng.uniform(0, math.pi) if yaw is None else yaw, **kw)
                    return p

    def done(self, name, title, **kw):
        x0, z0, x1, z1 = self.box_
        print(name, self.count, "pieces")
        self.write(name, [(x0, z0), (x1, z0), (x1, z1), (x0, z1)], title, **kw)


def G(x, z):
    return float(river.W.ground_y(x, z))


def local(x, z, yaw):
    c, s = math.cos(yaw), math.sin(yaw)
    return lambda u, v=0.: (x+c*u-s*v, z+s*u+c*v)


def bar(m, f, a, b, r, col, y):
    """Pipe between (u, v, height) points."""
    p, q = f(a[0], a[1]), f(b[0], b[1])
    m.pipe((p[0], y+a[2], p[1]), (q[0], y+b[2], q[1]), r, r, col, n=7, mat=1)


# ------------------------------------------------------------------------------------ pieces
def bench(m, x, z, yaw):
    river.bench(m, x, z, yaw, G(x, z))


def bins(m, x, z, yaw):
    bin_(m, x, z, yaw)


def swing(m, x, z, yaw):
    f, y, rng, c = local(x, z, yaw), G(x, z), m.rng, m.rng.choice(PAINT)
    for u in -2., 2.:
        for v in -1., 1.:
            bar(m, f, (u*1.08, v, -.4), (u, 0, 2.5), .045, c, y)
        bar(m, f, (u*1.05, -.55, 1.1), (u*1.05, .55, 1.1), .03, c, y)
        m.solid(*f(u, 0), .25, y-.3, y+2.4)
    bar(m, f, (-2.1, 0, 2.5), (2.1, 0, 2.5), .05, c, y)
    for u in -.95, .95:
        t = rng.uniform(-.25, .25)
        for e in -.24, .24:
            bar(m, f, (u+e, 0, 2.47), (u+e, t, .52), .012, STEEL, y)
        p = f(u, t)
        m.block(p[0], y+.48, p[1], .56, .05, .22, (62, 48, 40), yaw=yaw)
    mat(m, f, 2.6, 1.7, y)


def mat(m, f, u, v, y, col=(150, 96, 74)):
    """Rubber or sand floor under a play thing, 3 cm over the ground, following it at the corners."""
    P = [f(a, b) for a, b in ((-u, -v), (u, -v), (u, v), (-u, v))]
    m.face([(p[0], max(G(*p), y-.25)+.035, p[1]) for p in P], col, (0, 1, 0))


def slide(m, x, z, yaw):
    f, y = local(x, z, yaw), G(x, z)
    c, d = m.rng.sample(PAINT, 2)
    mat(m, f, 2.9, 1.4, y, (198, 178, 132))
    for u in -1.9, -.9:
        for v in -.45, .45:
            bar(m, f, (u, v, -.4), (u, v, 2.5), .045, c, y)
    p = f(-1.4)
    m.block(p[0], y+1.5, p[1], 1.15, .07, 1., WOOD, yaw=yaw)
    for s in -1, 1:                                         # little roof
        m.face([(*np.insert(f(-2.1, s*.62), 1, y+2.35),), (*np.insert(f(-.7, s*.62), 1, y+2.35),), (*np.insert(f(-.7, 0), 1, y+2.9),), (*np.insert(f(-2.1, 0), 1, y+2.9),)], d, (-math.sin(yaw)*s, 1, math.cos(yaw)*s))
        m.face([(*np.insert(f(-2.1, s*.62), 1, y+2.34),), (*np.insert(f(-.7, s*.62), 1, y+2.34),), (*np.insert(f(-.7, 0), 1, y+2.89),), (*np.insert(f(-2.1, 0), 1, y+2.89),)], d, (0, -1, 0))
    for k in range(6):
        bar(m, f, (-2.5+k*.1, -.3, .15+k*.25), (-2.5+k*.1, .3, .15+k*.25), .025, STEEL, y)
    for v in -.32, .32:
        bar(m, f, (-2.6, v, -.3), (-1.9, v, 1.9), .03, c, y)
        bar(m, f, (-.85, v, 1.72), (1.6, v, .42), .035, d, y)
    A = [np.insert(f(u, v), 1, y+h) for u, v, h in ((-.85, -.3, 1.55), (-.85, .3, 1.55), (1.6, .3, .28), (1.6, -.3, .28))]
    m.face([tuple(a) for a in A], STEEL, (math.cos(yaw), 2, math.sin(yaw)), mat=1)
    m.face([tuple(a-(0, .03, 0)) for a in A], STEEL, (-math.cos(yaw), -2, -math.sin(yaw)), mat=1)
    m.solid(*f(-1.4), .6, y-.3, y+2.6)


def seesaw(m, x, z, yaw):
    f, y, c = local(x, z, yaw), G(x, z), m.rng.choice(PAINT)
    for v in -.25, .25:
        bar(m, f, (0, v, -.3), (0, v, .55), .05, IRON, y)
    bar(m, f, (-1.7, 0, .28), (1.7, 0, .84), .055, c, y)
    for s, h in (-1, .28), (1, .84):
        p = f(s*1.6)
        m.block(p[0], y+h+.05, p[1], .4, .05, .3, WOOD, yaw=yaw)
        bar(m, f, (s*1.25, 0, h), (s*1.25, 0, h+.38), .02, IRON, y)
        bar(m, f, (s*1.25, -.2, h+.38), (s*1.25, .2, h+.38), .02, IRON, y)
    m.solid(x, z, .3, y-.2, y+.8)


def dome(m, x, z, yaw):
    """Climbing globe of bent pipes."""
    f, y, R, c = local(x, z, yaw), G(x, z), 1.5, m.rng.choice(PAINT)
    P = lambda a, e: (R*math.cos(e)*math.cos(a), R*math.cos(e)*math.sin(a), R*math.sin(e))
    E = np.linspace(0, math.pi/2, 5)
    for a in np.arange(0, math.tau, math.pi/4):
        for e0, e1 in zip(E, E[1:]):
            bar(m, f, P(a, e0), P(a, e1), .028, c, y)
        for e in E[1:-1]:
            bar(m, f, P(a, e), P(a+math.pi/4, e), .024, c, y)
    mat(m, f, 2., 2., y, (198, 178, 132))
    for a in np.arange(0, math.tau, math.pi/4):
        m.solid(*f(*P(a, 0)[:2]), .12, y-.2, y+1.)


def spring(m, x, z, yaw):
    f, y, c = local(x, z, yaw), G(x, z), m.rng.choice(PAINT)
    for k in range(5):
        m.turned(x, z, [(.12, y+.06*k), (.14, y+.06*k+.02), (.12, y+.06*k+.04)], IRON, n=9)
    m.ball((x, y+.55, z), (math.cos(yaw), 0, math.sin(yaw)), .2, .45, .2, c, st=6, sl=9)
    p = f(.42)
    m.ball((p[0], y+.88, p[1]), (0, 1, 0), .15, .17, .13, c, st=5, sl=8)
    bar(m, f, (.28, -.25, .9), (.28, .25, .9), .02, IRON, y)
    m.solid(x, z, .25, y, y+.8)


def sandpit(m, x, z, yaw):
    f, y = local(x, z, yaw), G(x, z)
    for u, v, a, b in (0, -1.3, 2.8, .2), (0, 1.3, 2.8, .2), (-1.3, 0, .2, 2.4), (1.3, 0, .2, 2.4):
        p = f(u, v)
        m.block(p[0], y-.2, p[1], a, .46, b, WOOD, yaw=yaw)
    m.block(x, y-.2, z, 2.4, .33, 2.4, (212, 194, 146), yaw=yaw)
    for _ in range(3):
        p = f(m.rng.uniform(-.8, .8), m.rng.uniform(-.8, .8))
        m.turned(*p, [(.28, y+.12), (.12, y+.25), (.01, y+.3)], (218, 200, 154), n=9)
    p = f(.5, .5)
    m.turned(*p, [(.08, y+.13), (.11, y+.33)], m.rng.choice(PAINT), n=9)


def carpet(m, x, z, yaw):
    """Frame for beating carpets, mostly with one on it."""
    f, y = local(x, z, yaw), G(x, z)
    for u in -1.3, 1.3:
        bar(m, f, (u, 0, -.4), (u, 0, 1.95), .04, IRON, y)
        m.solid(*f(u), .1, y-.2, y+1.9)
    for h in 1.3, 1.95:
        bar(m, f, (-1.3, 0, h), (1.3, 0, h), .035, IRON, y)
    if m.rng.random() < .7:
        c, d = m.rng.choice((((150, 40, 44), (222, 196, 140)), ((48, 72, 110), (206, 120, 70)), ((104, 44, 60), (190, 170, 130)), ((170, 96, 50), (60, 70, 50))))
        n = (-math.sin(yaw), 0, math.cos(yaw))
        for s, low in (1, .35), (-1, .8):
            at = lambda u, h, e=0.: np.insert(f(u, s*(.05+e)), 1, y+h)
            m.face([tuple(at(*q)) for q in ((-.9, low), (.75, low), (.75, 2.), (-.9, 2.))], c, (n[0]*s, 0, n[2]*s))
            for k in range(3):
                h = low+.18+k*.42
                if h+.25 < 2:
                    for i in range(5):
                        u = -.78+i*.3
                        m.face([tuple(at(u+a, h+b, .008)) for a, b in ((0, .1), (.11, 0), (.22, .1), (.11, .22))], d, (n[0]*s, 0, n[2]*s))
        m.face([tuple(np.insert(f(u, v), 1, y+2.)) for u, v in ((-.9, -.05), (.75, -.05), (.75, .05), (-.9, .05))], c, (0, 1, 0))


def washing(m, x, z, yaw):
    """Clothes line between two T posts."""
    f, y, rng = local(x, z, yaw), G(x, z), m.rng
    for u in -2.4, 2.4:
        bar(m, f, (u, 0, -.4), (u, 0, 1.9), .04, STEEL, y)
        bar(m, f, (u, -.6, 1.9), (u, .6, 1.9), .03, STEEL, y)
        m.solid(*f(u), .1, y-.2, y+1.9)
    n = (-math.sin(yaw), 0, math.cos(yaw))
    for v in -.5, 0, .5:
        bar(m, f, (-2.4, v, 1.9), (2.4, v, 1.9), .007, (226, 226, 220), y)
        u = -2.1
        while u < 1.5 and rng.random() < .85:
            w, h, c = rng.uniform(.35, 1.1), rng.uniform(.4, .95), rng.choice(((232, 232, 228), (150, 178, 206), (214, 150, 150), (70, 84, 120), (226, 206, 130), (120, 150, 110)))
            A = [tuple(np.insert(f(a, v), 1, y+b)) for a, b in ((u, 1.9-h), (u+w, 1.9-h), (u+w, 1.9), (u, 1.9))]
            m.face(A, c, n)
            m.face([(a[0]-n[0]*.01, a[1], a[2]-n[2]*.01) for a in A], c, (-n[0], 0, -n[2]))
            u += w+rng.uniform(.06, .5)


def pingpong(m, x, z, yaw):
    f, y = local(x, z, yaw), G(x, z)
    for u in -.85, .85:
        p = f(u)
        m.block(p[0], y-.3, p[1], .18, .98, 1., CONC, yaw=yaw)
    m.block(x, y+.68, z, 2.74, .09, 1.52, (64, 104, 92), yaw=yaw)
    m.block(x, y+.77, z, 2.7, .004, .03, (232, 232, 226), yaw=yaw)
    m.block(x, y+.77, z, .04, .15, 1.6, STEEL, yaw=yaw, mat=1)


def chess(m, x, z, yaw):
    f, y = local(x, z, yaw), G(x, z)
    m.turned(x, z, [(.3, y-.2), (.16, y+.1), (.14, y+.66), (.46, y+.7), (.46, y+.76)], CONC, n=14)
    for i in range(8):
        for j in range(8):
            p = f(-.28+i*.08, -.28+j*.08)
            if (i+j) % 2:
                m.block(p[0], y+.76, p[1], .08, .004, .08, (48, 46, 44), yaw=yaw)
    m.solid(x, z, .42, y-.1, y+.76)
    for a in 0, 1, 2, 3:
        p = f(.85*math.cos(a*math.pi/2), .85*math.sin(a*math.pi/2))
        m.turned(*p, [(.2, y-.2), (.15, y+.2), (.2, y+.44)], CONC, n=10)
        m.solid(*p, .2, y-.1, y+.44)


def containers(m, x, z, yaw, n=3):
    """Rubbish containers in a low concrete pen."""
    f, y, rng = local(x, z, yaw), G(x, z), m.rng
    L = 1.55*n+.3
    for u, v, a, b in (0, .85, L+.3, .14), (-L/2-.08, .1, .14, 1.5), (L/2+.08, .1, .14, 1.5):
        p = f(u, v)
        m.block(p[0], y-.3, p[1], a, 1.5, b, CONC_D, yaw=yaw)
    for k in range(n):
        u, c = (k-(n-1)/2)*1.55, ((58, 104, 70), (58, 104, 70), (52, 92, 140), (214, 172, 50))[k % 4]
        p = f(u)
        m.block(p[0], y+.14, p[1], 1.3, .95, .9, c, yaw=yaw)
        m.block(p[0], y+1.09, p[1], 1.36, .1, .96, tuple(int(a*.75) for a in c), yaw=yaw)
        for a in -.5, 0, .5:
            q = f(u+a, -.47)
            m.block(q[0], y+.2, q[1], .05, .8, .05, tuple(int(a_*.85) for a_ in c), yaw=yaw)
        for a in -.5, .5:
            for b in -.3, .3:
                q = f(u+a, b)
                m.ball((q[0], y+.08, q[1]), (0, 1, 0), .08, .08, .08, (34, 34, 36), st=4, sl=6)
    for _ in range(3):                                      # bags beside them
        p = f(rng.uniform(-L/2, L/2), -.9)
        m.ball((p[0], y+.18, p[1]), (0, 1, 0), .24, .22, .2, rng.choice(((40, 42, 46), (60, 80, 120), (200, 200, 196))), st=5, sl=7)


def kiosk(m, x, z, yaw, text="ВЕСНИЦИ", col=None):
    f, y, rng = local(x, z, yaw), G(x, z), m.rng
    col = col or rng.choice(PAINT)
    m.block(x, y-.4, z, 3.2, .55, 2.4, CONC_D, yaw=yaw)
    m.block(x, y+.15, z, 3., 2.45, 2.2, (222, 220, 212), yaw=yaw)
    m.block(x, y+2.6, z, 3.7, .2, 2.9, col, yaw=yaw)
    for v, s in (-1.1, -1), (1.1, 1):
        a, b = f(-1.5, v), f(1.5, v)
        w = Wall(m, a, b, out=f(0, v*30))
        if s < 0:
            w.bar(.15, 2.85, y+1., y+2.1, 0, .03, IRON)
            w.quad(.22, 2.78, y+1.06, y+2.04, .035, (110, 138, 148), mat=2, light=m.pane())
            w.bar(.1, 2.9, y+.94, y+1., 0, .4, (206, 204, 196))
            for k in range(7):
                w.bar(.2+.38*k, .5+.38*k, y+1.0, y+1.0+rng.uniform(.12, .3), .1, .28, rng.choice(PAINT))
            for k in range(8):
                w.bar(.12+.345*k, .42+.345*k, y+.35, y+.8, .02, .05, rng.choice(((214, 160, 40), (178, 40, 40), (60, 110, 150), (236, 232, 220))))
            w.bar(0, 3, y+2.18, y+2.58, 0, .08, col)
            w.text(text, 1.5, y+2.24, .26, .08, .11, (250, 248, 240), light=m.pane())
        else:
            w.bar(1., 1.9, y+.2, y+2.2, 0, .04, (150, 154, 156))
    p = f(1.0, -1.95)
    m.block(p[0], y-.1, p[1], .7, .85, .6, (206, 40, 40), yaw=yaw)
    m.block(p[0], y+.75, p[1], .7, .04, .6, (150, 190, 200), yaw=yaw, light=m.pane(), mat=2)


def stall(m, x, z, yaw, goods="veg"):
    """Market table under a striped canvas."""
    f, y, rng = local(x, z, yaw), G(x, z), m.rng
    c = rng.choice(PAINT)
    for u in -1.3, 1.3:
        for v, h in (-.75, 2.25), (.75, 2.55):
            bar(m, f, (u, v, -.3), (u, v, h), .025, STEEL, y)
            m.solid(*f(u, v), .08, y-.2, y+2)
    p = f(0, 0)
    m.block(p[0], y+.72, p[1], 2.7, .05, 1.3, WOOD, yaw=yaw)
    m.solid(*f(-.65), .6, y-.2, y+.78)
    m.solid(*f(.65), .6, y-.2, y+.78)
    for k in range(10):
        u0, u1 = -1.5+.3*k, -1.2+.3*k
        q = [tuple(np.insert(f(u, v), 1, y+h)) for u, v, h in ((u0, -1.15, 2.1), (u1, -1.15, 2.1), (u1, .95, 2.6), (u0, .95, 2.6))]
        k_ = c if k % 2 else (238, 234, 222)
        m.face(q, k_, (0, 1, 0))
        m.face([(a[0], a[1]-.01, a[2]) for a in q], k_, (0, -1, 0))
        m.face([q[0], q[1], (q[1][0], q[1][1]-.22, q[1][2]), (q[0][0], q[0][1]-.22, q[0][2])], k_, (math.sin(yaw), 0, -math.cos(yaw)))
    veg = ((196, 48, 40), (222, 130, 40), (92, 140, 60), (226, 200, 80), (110, 50, 90), (160, 190, 90))
    for i in range(4):
        for j in range(2):
            u, v = -.98+i*.65, -.3+j*.6
            q = f(u, v)
            if goods == "veg":
                m.block(q[0], y+.77, q[1], .58, .16, .5, (176, 140, 92), yaw=yaw)
                t = rng.choice(veg)
                for a in range(4):
                    for b in range(3):
                        r = f(u-.2+a*.135, v-.15+b*.15)
                        m.ball((r[0], y+.95+rng.uniform(0, .05), r[1]), (0, 1, 0), .075, .07, .075, t, st=4, sl=6)
            elif goods == "flowers":
                m.turned(*q, [(.14, y+.77), (.18, y+1.05)], (110, 116, 120), n=9)
                for a in range(8):
                    t = rng.uniform(0, math.tau)
                    r = (q[0]+.13*math.cos(t), q[1]+.13*math.sin(t))
                    h = rng.uniform(1.3, 1.5)
                    m.pipe((q[0], y+1., q[1]), (r[0], y+h, r[1]), .012, .012, LEAF[0], n=4)
                    m.ball((r[0], y+h, r[1]), (0, 1, 0), .06, .05, .06, rng.choice(((206, 50, 70), (238, 200, 60), (236, 232, 226), (190, 90, 170))), st=4, sl=6)
            else:
                for a in range(5):
                    m.block(q[0]+rng.uniform(-.2, .2), y+.77+.03*a, q[1]+rng.uniform(-.12, .12), .34, .03, .26, rng.choice(PAINT), yaw=yaw+rng.uniform(-.3, .3))
    p = f(1.9, .2)
    m.turned(*p, [(.17, y-.05), (.17, y+.45)], (196, 190, 176), n=8)


def popcorn(m, x, z, yaw):
    f, y = local(x, z, yaw), G(x, z)
    m.block(x, y+.5, z, 1.2, .5, .7, (196, 40, 40), yaw=yaw)
    m.block(x, y+1., z, 1.1, .75, .62, (214, 224, 224), yaw=yaw, mat=2, light=m.pane())
    m.block(x, y+1.04, z, 1., .3, .52, (238, 226, 180), yaw=yaw)
    m.block(x, y+1.75, z, 1.3, .1, .8, (196, 40, 40), yaw=yaw)
    for v in -.4, .4:
        a, b = f(.3, v-.03), f(.3, v+.03)
        m.pipe((a[0], y+.36, a[1]), (b[0], y+.36, b[1]), .36, .36, (236, 232, 220), n=14)
    bar(m, f, (-.55, 0, 0), (-.55, 0, .55), .03, IRON, y)
    for s in -.25, .25:
        bar(m, f, (-.6, s, .95), (-1., s, 1.), .02, STEEL, y)
    m.solid(x, z, .65, y-.1, y+1.8)


def tap(m, x, z, yaw):
    """Drinking fountain of stone with a basin."""
    f, y = local(x, z, yaw), G(x, z)
    m.block(x, y-.3, z, 1.1, 1.7, .5, STONE, yaw=yaw)
    m.block(x, y+1.4, z, 1.3, .14, .7, CONC, yaw=yaw)
    p = f(0, -.55)
    m.block(p[0], y-.3, p[1], 1., .62, .6, STONE, yaw=yaw)
    m.block(p[0], y+.32, p[1], .8, .012, .42, (104, 138, 146), yaw=yaw, mat=2)
    bar(m, f, (0, -.24, .9), (0, -.46, .86), .025, (176, 140, 60), y)


def racks(m, x, z, yaw, n=5):
    for k in range(n):
        f = local(*local(x, z, yaw)((k-(n-1)/2)*.8), yaw+math.pi/2)
        y = G(x, z)
        for a, b in ((-.35, 0, -.2), (-.35, 0, .8)), ((-.35, 0, .8), (.35, 0, .8)), ((.35, 0, .8), (.35, 0, -.2)):
            bar(m, f, a, b, .025, STEEL, y)
    m.solid(x, z, .3, y-.1, y+.8)


def board(m, x, z, yaw):
    """Notice board with papers."""
    f, y, rng = local(x, z, yaw), G(x, z), m.rng
    for u in -.85, .85:
        bar(m, f, (u, 0, -.4), (u, 0, 2.1), .035, IRON, y)
        m.solid(*f(u), .1, y-.2, y+2)
    for v in -.05, .05:
        w = Wall(m, f(-.8, v*.6), f(.8, v*.6), out=f(0, v*600))
        w.quad(0, 1.6, y+.9, y+2., 0, (96, 74, 52))
        for _ in range(9):
            u, h = rng.uniform(.05, 1.3), rng.uniform(.95, 1.65)
            w.bar(u, u+.22, y+h, y+h+.3, 0, .012, rng.choice(((240, 238, 228), (236, 226, 150), (190, 214, 226), (240, 200, 190))))
    m.block(x, y+2.08, z, 2., .06, .5, WOOD, yaw=yaw)


def bush(m, x, z, yaw, r=.9):
    y, rng = G(x, z), m.rng
    for _ in range(16):
        a, d = rng.uniform(0, math.tau), rng.uniform(0, r*.65)
        s = rng.uniform(.3, .46)*r
        m.ball((x+d*math.cos(a), y+rng.uniform(.25, .95)*r, z+d*math.sin(a)), (0, 1, 0), s, s, s, rng.choice(LEAF), st=4, sl=6, smooth=False)
    m.solid(x, z, r*.6, y-.2, y+r*1.2)


def bed(m, x, z, yaw, lx=4.2, lz=2.2):
    river.flower_bed(m, x, z, yaw, m.rng, lx, lz)


def lantern(m, x, z, yaw, globes=1):
    """Park lamp with milk-glass globes, as on the photographs of the pool and the Academy."""
    f, y = local(x, z, yaw), G(x, z)
    m.light += 1
    m.turned(x, z, [(.14, y-.3), (.14, y+.25), (.065, y+.35), (.05, y+3.5)], IRON, n=10, mat=1)
    for k in range(globes):
        u = 0. if globes == 1 else (k*2-1)*.5
        if u:
            bar(m, f, (0, 0, 3.3), (u, 0, 3.45), .025, IRON, y)
        p = f(u)
        m.ball((p[0], y+3.72, p[1]), (0, 1, 0), .22, .22, .22, (238, 234, 216), st=8, sl=12, mat=2, light=m.light)
    m.solid(x, z, .15, y-.2, y+3.5)
    m.shine(x, y+3.7, z)


def pergola(m, x, z, yaw):
    f, y, rng = local(x, z, yaw), G(x, z), m.rng
    for u in -2.2, 0, 2.2:
        for v in -1.2, 1.2:
            p = f(u, v)
            m.block(p[0], y-.3, p[1], .16, 2.8, .16, WOOD, yaw=yaw)
    for v in -1.2, 1.2:
        p = f(0, v)
        m.block(p[0], y+2.5, p[1], 5.2, .16, .12, WOOD, yaw=yaw)
        river.bench(m, *f(0, v*.62), yaw+(0 if v > 0 else math.pi), y)
    for u in np.arange(-2.5, 2.6, .5):
        p = f(u)
        m.block(p[0], y+2.66, p[1], .07, .12, 3., WOOD, yaw=yaw)
    for _ in range(60):
        p = f(rng.uniform(-2.5, 2.5), rng.choice((-1, 1))*rng.uniform(.7, 1.5))
        m.ball((p[0], y+2.8+rng.uniform(-.25, .15), p[1]), (0, 1, 0), .24, .15, .24, rng.choice(LEAF), st=4, sl=5, smooth=False)


def figure(m, x, z, yaw, plinth=(84, 110, 92), h=2.5, high=1.7, inscription=None):
    """Bronze figure on a plinth of green stone."""
    f, y = local(x, z, yaw), G(x, z)
    for k, (w, t) in enumerate(((2.6, .3), (1.9, .3))):
        m.block(x, y-.3+k*.45, z, w, t+.15, w, CONC, yaw=yaw)
    m.block(x, y+.5, z, 1.15, high, 1.15, plinth, yaw=yaw)
    m.block(x, y+.5+high, z, 1.3, .12, 1.3, plinth, yaw=yaw)
    river.statue(m, x, y+.62+high, z, yaw, (96, 78, 52), random.Random(m.rng.random()), h=h, suit=True)
    m.solid(x, z, .8, y, y+high+h)


def hoop(m, x, z, yaw):
    f, y = local(x, z, yaw), G(x, z)
    bar(m, f, (0, 0, -.4), (0, 0, 3.), .07, (196, 60, 48), y)
    bar(m, f, (0, 0, 3.), (.9, 0, 3.3), .05, (196, 60, 48), y)
    p = f(.95)
    m.block(p[0], y+2.9, p[1], .05, 1.05, 1.8, (236, 234, 226), yaw=yaw)
    m.block(p[0]+.03*math.cos(yaw), y+3.05, p[1]+.03*math.sin(yaw), .05, .05, .6, (196, 60, 48), yaw=yaw)
    for a in range(12):
        t0, t1 = a*math.pi/6, (a+1)*math.pi/6
        p0, p1 = (1.24+.23*math.cos(t0), .23*math.sin(t0)), (1.24+.23*math.cos(t1), .23*math.sin(t1))
        bar(m, f, (*p0, 3.05), (*p1, 3.05), .014, (222, 110, 40), y)
        bar(m, f, (*p0, 3.05), (1.24+(p0[0]-1.24)*.55, p0[1]*.55, 2.65), .006, (236, 236, 232), y)
    m.solid(x, z, .12, y-.2, y+3)


def mural(m, a, b, h=2.5):
    """Free wall with a painting: hills, sun, river, birds and a flock of letters."""
    rng = m.rng
    y = min(G(*a), G(*b))-.1
    o = np.array((-(b[1]-a[1]), b[0]-a[0]))
    for s in -1, 1:
        mid = np.add(a, b)/2
        off = o/np.hypot(*o)*.12*s
        w = Wall(m, np.add(a, off), np.add(b, off), out=mid+o*s*5)
        L = w.L
        w.quad(0, L, y-.3, y+h, 0, (70, 130, 170) if s < 0 else (196, 190, 178))
        sky = ((70, 130, 170), (110, 160, 186), (236, 190, 110))
        for k in range(3):
            w.quad(0, L, y+h*(.45+.18*k), y+h*(.63+.18*k), .004, sky[2-k] if s > 0 else sky[k])
        w.prism([(L*.72+.55*math.cos(t), y+h*.66+.55*math.sin(t)) for t in np.linspace(0, math.tau, 17)[:-1]], .004, .012, (240, 140, 60))
        for c, top, k in ((96, 60, 110), .62, 0), ((60, 110, 90), .48, 1), ((40, 84, 70), .34, 2):
            n = max(2, round(L/3.2))
            for i in range(n):
                c0 = L*(i+.5)/n+rng.uniform(-.6, .6)
                wd = L/n*rng.uniform(.75, 1.1)
                w.prism([(max(0, c0-wd), y), (min(L, c0+wd), y), (min(L, max(0, c0+rng.uniform(-.3, .3))), y+h*top*rng.uniform(.8, 1.1))], .012+.004*k, .016+.004*k, c)
        for _ in range(7):
            u, v = rng.uniform(.3, L-.6), y+h*rng.uniform(.7, .92)
            w.prism([(u, v), (u+.16, v+.1), (u+.2, v+.03)], .02, .026, (30, 32, 36))
            w.prism([(u+.2, v+.03), (u+.24, v+.1), (u+.4, v)], .02, .026, (30, 32, 36))
    m.face([(a[0]+o[0]/np.hypot(*o)*d, y+h, a[1]+o[1]/np.hypot(*o)*d) for d in (-.12, .12)]+[(b[0]+o[0]/np.hypot(*o)*d, y+h, b[1]+o[1]/np.hypot(*o)*d) for d in (.12, -.12)], CONC, (0, 1, 0))
    for p, q in ((a, b), (b, a)):
        d = np.subtract(p, q)/math.dist(p, q)
        n = o/np.hypot(*o)*.12
        m.face([(p[0]-n[0], y-.3, p[1]-n[1]), (p[0]+n[0], y-.3, p[1]+n[1]), (p[0]+n[0], y+h, p[1]+n[1]), (p[0]-n[0], y+h, p[1]-n[1])], CONC, (d[0], 0, d[1]))


# ------------------------------------------------------------------------------------ places
def rows(y, spots, sets, near=9.):
    """Cycle of pieces over a list of spots."""
    for i, (x, z) in enumerate(spots):
        draw, r, kw = sets[i % len(sets)]
        y.put(draw, r, x, z, near=near, **kw)


PLAY = [(swing, 2.6, {}), (bench, 1., {}), (slide, 2.9, {}), (sandpit, 1.9, {}), (bench, 1., {}), (dome, 2., {}), (seesaw, 1.9, {}), (spring, .7, {}), (spring, .7, {})]
HOUSE = [(carpet, 1.4, {}), (washing, 2.5, {}), (bench, 1., {}), (chess, 1.2, {}), (bins, .5, {}), (pingpong, 1.7, {}), (board, 1., {}), (bush, .9, {})]


def prolet():
    """Yards between the five-storey slabs."""
    import centar_buildings
    ids = [285071286, 285071284, 285071281, 285071278, 285071276, 285071274, 285071262, 285071263, 285071267, 285071265, 285071270, 285071268, 285071272]
    C = {i: np.mean(centar_buildings.ring(i), 0) for i in ids}
    yards = [np.add(C[a], C[b])/2 for a, b in ((285071286, 285071284), (285071284, 285071281), (285071281, 285071278), (285071278, 285071276), (285071276, 285071274), (285071262, 285071263),
                                                (285071263, 285071267), (285071265, 285071267), (285071267, 285071270), (285071268, 285071270), (285071268, 285071272), (285071265, 285071268))]
    t = np.array((math.cos(-.88), math.sin(-.88)))          # along the slabs
    for part, name in ((range(0, 5), "north"), (range(5, 12), "south")):
        P = np.array([yards[i] for i in part])
        m = Yard(*(P.min(0)-30), *(P.max(0)+30), 41+part[0])
        for i in part:
            c = yards[i]
            if i % 2:
                rows(m, [c+t*d for d in (-6, -3, 1, 5, 8, 10, 12, -9, -12)], PLAY)
                rows(m, [c+t*d for d in (-16, 15, 17, -18)], HOUSE[i % 4:]+HOUSE[:i % 4])
            else:
                rows(m, [c+t*d for d in (-14, -8, -4, 0, 4, 8, 12, 15)], HOUSE[i % 5:]+HOUSE[:i % 5])
            m.put(containers, 2.9, *(c+t*21), yaw=-.88+math.pi/2)
            m.put(bush, .9, *(c-t*19))
            m.put(lantern, .5, *(c+t*2))
        m.done(f"osm_square_prolet_yards_{name}", "Пролет")


def mother():
    """Square of the Mother of God: benches and lamps along the paths, flower beds, pergolas, drinking fountain, candle house, notice board."""
    m = Yard(845, 105, 1045, 205, 51)
    for x, z in (925, 166), (936, 163), (947, 160), (958, 157), (969, 153), (914, 160), (912, 152), (880, 160), (868, 175), (884, 185), (900, 178), (990, 150), (1002, 141), (1018, 135), (1034, 130), (984, 170), (988, 185):
        m.put(lantern, .5, x, z, globes=2)
        m.put(bench, 1., x+3.5, z+1)
    for x, z in (985, 146), (978, 142), (990, 141), (983, 152):
        m.put(bed, 2.6, x, z, yaw=-.28)
    for x, z in (946, 172), (1010, 155), (890, 168):
        m.put(pergola, 3., x, z, yaw=-.3)
    m.put(tap, 1.1, 972, 139, yaw=-.28)
    m.put(board, 1., 918, 152)
    m.put(figure, 1.6, 984, 146, yaw=math.pi*.9)

    def candles(m, x, z, yaw):                              # iron house for candles beside the church
        f, y = local(x, z, yaw), G(x, z)
        m.block(x, y-.2, z, 2., 1., .8, IRON, yaw=yaw)
        m.block(x, y+.8, z, 1.8, .05, .6, (206, 186, 140), yaw=yaw)
        for k in range(26):
            p = f(m.rng.uniform(-.8, .8), m.rng.uniform(-.24, .24))
            h = m.rng.uniform(.1, .28)
            m.pipe((p[0], y+.84, p[1]), (p[0], y+.84+h, p[1]), .008, .008, (226, 196, 120), n=4)
            m.ball((p[0], y+.87+h, p[1]), (0, 1, 0), .012, .03, .012, (255, 200, 90), st=3, sl=4, light=m.pane())
        for u in -.95, .95:
            for v in -.35, .35:
                bar(m, f, (u, v, .8), (u, v, 1.9), .025, IRON, y)
        m.block(x, y+1.9, z, 2.3, .06, 1.1, (120, 60, 44), yaw=yaw)
    m.put(candles, 1.2, 966, 141, yaw=-.28)
    for x, z in (1000, 160), (1008, 166), (940, 180), (900, 190), (872, 150), (1020, 150), (1030, 145), (955, 168), (965, 175):
        m.put(bush, .9, x, z)
    m.done("osm_square_mother_of_god", "Плоштад Пресвета Богородица")


def academy():
    """Park by the Academy, the radio and the Youth Cultural Centre: figure on a green plinth, round bushes, globe lamps, steel sculptures."""
    m = Yard(1100, -60, 1330, 160, 61)
    m.put(figure, 1.6, 1215, 20, yaw=math.pi/2, near=25)

    def sail(m, x, z, yaw):                                 # bent steel sheets of the eighties
        f, y = local(x, z, yaw), G(x, z)
        m.block(x, y-.3, z, 2.2, .55, 1.4, CONC, yaw=yaw)
        for s, c in (-.4, (196, 60, 48)), (.4, (48, 104, 160)):
            P = [(s+.8*math.sin(t*1.9)*(1 if s > 0 else -1), .25+3.6*t) for t in np.linspace(0, 1, 9)]
            for (u0, h0), (u1, h1) in zip(P, P[1:]):
                q = [tuple(np.insert(f(u, v), 1, y+h)) for u, h, v in ((u0, h0, -.35), (u0, h0, .35), (u1, h1, .35), (u1, h1, -.35))]
                n = (math.cos(yaw), .2, math.sin(yaw))
                m.face(q, c, n, mat=1)
                m.face([(a[0]-n[0]*.03, a[1], a[2]-n[2]*.03) for a in q], c, (-n[0], -.2, -n[2]), mat=1)
        m.solid(x, z, .9, y, y+3)
    for x, z in (1180, 40), (1196, 62), (1160, 20), (1262, 118):
        m.put(sail, 1.5, x, z, near=20)
    for x in range(1150, 1320, 17):
        for z in -12, 30, 52, 122:
            m.put(lantern if (x//17+z) % 2 else bench, .6 if (x//17+z) % 2 else 1., x, z, near=7)
    for x in range(1120, 1320, 13):
        m.put(bush, 1., x, 44+(x % 7)*3, near=8)
    for x, z in (1235, 128), (1206, 128), (1270, 128):
        m.put(racks, 2.2, x, z, yaw=0.)
    m.put(chess, 1.2, 1195, 130)
    m.put(chess, 1.2, 1199, 134)
    m.put(board, 1., 1215, 130, yaw=0.)
    m.done("osm_square_academy_park", "МАНУ")


def korchagin():
    """School yard with fence, painted wall and hoops, and the lawn of the pool."""
    m = Yard(830, 690, 960, 800, 71)
    fence = [(841, 701), (857, 729), (874, 758), (888, 782)]
    for a, b in zip(fence, fence[1:]):                      # red bars between blue posts, broken by gaps to walk through
        L = math.dist(a, b)
        n = round(L/2.4)
        for k in range(n):
            p, q = np.add(a, np.subtract(b, a)*k/n), np.add(a, np.subtract(b, a)*(k+1)/n)
            mid = (p+q)/2
            if not (river.free(*p, .3, .5) and river.free(*q, .3, .5)) or WAYS.distance(sh.Point(mid)) < 2.4 or HOUSES.distance(sh.Point(mid)) < 1.5:
                continue
            for e in p, q:
                m.pipe((e[0], G(*e)-.3, e[1]), (e[0], G(*e)+1.5, e[1]), .045, .045, (48, 84, 150), n=7, mat=1)
            for s in np.linspace(.08, .92, 14):
                e = p+(q-p)*s
                m.pipe((e[0], G(*e)+.12, e[1]), (e[0], G(*e)+1.38, e[1]), .012, .012, (190, 52, 44), n=4, mat=1)
            for h in .15, 1.35:
                m.pipe((p[0], G(*p)+h, p[1]), (q[0], G(*q)+h, q[1]), .02, .02, (190, 52, 44), n=5, mat=1)
            for s in .1, .5, .9:
                e = p+(q-p)*s
                m.solid(*e, .3, G(*e)-.2, G(*e)+1.45)
    for x, z in (872, 722), (880, 735):
        if m.ok(x, z, 4):
            mural(m, (x-3, z-5), (x+3, z+5))
            m.taken.append((x, z, 6))
            break
    for x, z in (866, 712), (872, 764), (884, 748), (892, 742), (880, 716):
        m.put(bench, 1., x, z)
    for x, z in (904, 725), (910, 738), (916, 750), (898, 760), (906, 772):
        m.put(lantern, .5, x, z)
    for x, z in (900, 735), (915, 760), (892, 775), (925, 745):
        m.put(bush, 1., x, z)
    m.put(racks, 2.2, 865, 742)
    m.put(bins, .5, 868, 730)
    m.put(hoop, .8, 856, 726, yaw=1.04)
    m.put(pingpong, 1.7, 876, 752)
    m.done("osm_square_korchagin_yard", "Гимназија Корчагин")


def pump():
    """The pump track: a ring of asphalt waves and banked turns beside the pool."""
    cx, cz = 896., 587.
    m = Yard(cx-34, cz-38, cx+34, cz+38, 81)
    line = next(e for e in json.loads((ROOT / "data/osm/areas.json").read_text(encoding="utf-8"))["elements"] if e["id"] == 844386823)
    import geo
    area = sh.Polygon([geo.project(p["lat"], p["lon"]) for p in line["geometry"]]).buffer(-3.2)
    yaw = math.atan2(*np.subtract(*[area.minimum_rotated_rectangle.exterior.coords[i] for i in (1, 0)])[::-1])
    c0 = np.array(area.centroid.coords[0])
    u, v = np.array((math.cos(yaw), math.sin(yaw))), np.array((-math.sin(yaw), math.cos(yaw)))
    R = [sh.LineString([c0, c0+40*(u*math.cos(t)+v*math.sin(t))]).intersection(area).length for t in np.linspace(0, math.tau, 91)[:-1]]
    for scale in .42, 1.:                                   # two loops, one inside the other
        S = []
        for i, t in enumerate(np.linspace(0, math.tau, 181)[:-1]):      # kidney: the ring is drawn in between its corners
            r = min(R[i//2], 22.)*(.78+.2*math.sin(3*t+.6))
            S.append(c0+scale*r*(u*math.cos(t)+v*math.sin(t)))
        L = sh.LinearRing(S)
        n = round(L.length/.7)
        P = [np.array(L.interpolate(L.length*k/n).coords[0]) for k in range(n)]
        N = []
        for k in range(n):
            d = P[(k+2) % n]-P[k-2]
            N.append(np.array((-d[1], d[0]))/np.hypot(*d))
        Y = [max(G(*p), *(G(*(p+q*s)) for s in (-1.4, 1.4))) for p, q in zip(P, N)]
        for k in range(n):                                      # cross-sections: shoulder, lane, shoulder; waves 45 cm high
            j = (k+1) % n
            def sec(i):
                a, b = P[(i+3) % n]-P[i], P[i]-P[i-3]
                turn = float(a[0]*b[1]-a[1]*b[0])/6.
                h = .1+.24*(1+math.sin(i*.7*math.tau/5.6))*(1 if abs(turn) < .5 else .3)
                b = float(np.clip(-turn, -1, 1))*.45
                y = Y[i]
                return [(*(P[i]+N[i]*s), g) for s, g in ((-2., y-.35), (-1.25, y+h+max(0, -b)), (-.45, y+h), (.45, y+h), (1.25, y+h+max(0, b)), (2., y-.35))]
            A, B = sec(k), sec(j)
            for e in range(5):
                q = [(a[0], a[2], a[1]) for a in (A[e], A[e+1], B[e+1], B[e])]
                m.face(q, (92, 132, 74) if e in (0, 4) else (74, 76, 80), (0, 1, 0))
            if k % 24 == 0:
                m.face([(p[0], p[2]+.012, p[1]) for p in (A[2], A[3], B[3], B[2])], (236, 150, 46), (0, 1, 0))
        for x, z in P[::30]:
            m.taken.append((x, z, 2.4))
    o = sh.Polygon(S).buffer(4.5).exterior
    for k in range(12):
        p = o.interpolate(k/12, normalized=True).coords[0]
        m.put((bench, lantern, board, bins)[k % 4], 1., *p, near=6)
    m.put(racks, 2.2, *o.interpolate(.1, normalized=True).coords[0])
    m.done("osm_square_pump_track", "Памп трак")


def stalls():
    """Traders on the pavements by Vero, the station and in Madzhir Maalo."""
    m = Yard(1100, 430, 1400, 800, 91)
    for x, z, g in (1216, 470, "veg"), (1221, 475, "veg"), (1226, 480, "flowers"), (1246, 506, "veg"), (1252, 512, "cloth"), (1352, 742, "veg"), (1346, 750, "cloth"), (1340, 758, "flowers"), (1332, 768, "veg"), (1392, 676, "veg"), (1386, 684, "cloth"):
        m.put(stall, 1.9, x, z, goods=g)
    for x, z, t in (1236, 492, "ВЕСНИЦИ"), (1356, 730, "БУРЕК"), (1282, 536, "ЦВЕЌЕ"), (1180, 640, "ТУТУН"), (1142, 655, "ВЕСНИЦИ"):
        m.put(kiosk, 2.5, x, z, text=t)
    for x, z in (1240, 486), (1378, 694), (1160, 630):
        m.put(popcorn, 1., x, z)
    for x, z in (1262, 524), (1290, 560), (1320, 590), (1350, 620), (1206, 462), (1196, 454), (1300, 690), (1270, 680):
        m.put(bench, 1., x, z)
        m.put(bins, .5, x+2, z+2)
    for x, z in (1210, 640), (1160, 610), (1330, 650), (1230, 565):
        m.put(containers, 2.9, x, z)
    m.done("osm_square_vero_station_stalls", "Тезги")


def riverside():
    """Madzhir Maalo and the quay: benches towards the river, fishermen's boxes, small playgrounds, kiosk, chess."""
    m = Yard(1100, 190, 1640, 480, 101)
    for k, x in enumerate(range(1120, 1620, 19)):
        z = np.interp(x, (1120, 1215, 1290, 1385, 1520, 1620), (292, 258, 228, 200, 194, 215))
        m.put((bench, lantern, bench, bush)[k % 4], (1., .5, 1., .9)[k % 4], x, z, near=9)
    rows(m, [(1255, 330), (1262, 322), (1270, 335), (1276, 345), (1350, 352), (1343, 358), (1336, 366), (1348, 364)], PLAY)
    rows(m, [(1400, 330), (1412, 320), (1424, 335), (1500, 260), (1510, 250), (1530, 230), (1580, 220), (1590, 226), (1420, 245), (1380, 300)], HOUSE)
    m.put(kiosk, 2.5, 1290, 250, text="КАФЕ", col=(74, 132, 78))
    for x, z in (1300, 300), (1450, 290), (1560, 330), (1380, 440):
        m.put(containers, 2.9, x, z)
    m.done("osm_square_madzhir_maalo_quay", "Маџир Маало")


def towers():
    """Yards of the towers by the hospital and behind Gradski Zid."""
    m = Yard(560, 430, 820, 690, 111)
    rows(m, [(690, 585), (700, 578), (684, 592), (706, 588), (678, 580), (712, 570), (698, 596)], PLAY)
    rows(m, [(640, 600), (650, 640), (664, 640), (690, 640), (720, 620), (735, 612), (700, 625), (610, 540), (630, 560), (680, 560), (660, 575), (760, 590)], HOUSE, near=12)
    for x, z in (655, 590), (690, 605), (725, 585), (680, 645), (620, 575), (745, 610):
        m.put(lantern, .5, x, z)
        m.put(bench, 1., x+3, z+2)
    for x, z in (600, 505), (652, 655), (745, 575):
        m.put(containers, 2.9, x, z)
    for x, z in (670, 600), (705, 640), (630, 650), (735, 630), (765, 610):
        m.put(bush, 1., x, z)
    m.put(kiosk, 2.5, 790, 585, text="ВЕСНИЦИ")
    m.done("osm_square_hospital_towers_yard", "Лондон Маало")


def bunjakovec():
    """Blocks west of the school and round the police station."""
    m = Yard(690, 620, 1050, 960, 121)
    rows(m, [(725, 665), (740, 660), (790, 730), (850, 820), (870, 840), (905, 845), (960, 850), (980, 830), (990, 740), (970, 690), (1000, 660)], HOUSE, near=12)
    rows(m, [(880, 870), (888, 862), (896, 876), (874, 880), (890, 885)], PLAY)
    for x, z in (800, 830), (890, 800), (720, 870), (985, 860), (760, 700):
        m.put(containers, 2.9, x, z)
    for x, z in (770, 650), (860, 800), (930, 800), (1000, 820), (720, 770), (960, 740):
        m.put(lantern, .5, x, z)
        m.put(bench, 1., x+2, z+2)
    m.done("osm_square_bunjakovec_yards", "Буњаковец")


def setup():
    """Houses and the ways people walk, for the search for free ground."""
    global WAYS, HOUSES
    import geo
    q = lambda e: [geo.project(p["lat"], p["lon"]) for p in e["geometry"]]
    box = sh.box(500, -250, 1750, 1100)
    R = [sh.LineString(q(e)) for e in json.loads((ROOT / "data/osm/roads.json").read_text(encoding="utf-8"))["elements"] if len(e.get("geometry", ())) > 1]
    WAYS = sh.union_all([r for r in R if r.intersects(box)])
    H = [sh.Polygon(q(e)).buffer(0) for e in json.loads((ROOT / "data/osm/buildings.json").read_text(encoding="utf-8"))["elements"] if len(e.get("geometry", ())) > 3]
    HOUSES = sh.union_all([h for h in H if h.intersects(box)])
    sh.prepare(WAYS)
    sh.prepare(HOUSES)


def ready(f):
    return lambda: (setup(), f())


BUILD = {k: ready(v) for k, v in dict(prolet=prolet, mother=mother, academy=academy, korchagin=korchagin, pump=pump, stalls=stalls, riverside=riverside, towers=towers, bunjakovec=bunjakovec).items()}

if __name__ == "__main__":
    river.BUILD = BUILD
    river.main()
