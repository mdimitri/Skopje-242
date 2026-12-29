"""Skenderbeg Square as it stood after its rebuilding: the stone court with the horseman, the mosaic wall, the raised square over
Goce Delčev Boulevard with its stairs and lamps, and the glazed pavilion under a roof terrace beside it.

    python tools/centar_skenderbeg.py [podium] [terrace] [shops] [court] [--world data/cache/world]

The boulevard runs in a cutting here with a roof slab at street level (tools/underpass.py); the raised square stands on that slab.
Its paving is a model of its own ("pave" without outlines: laid stone at absolute heights), the court is paved by centar_lanes.py.
"""
import math
import random

import numpy as np
import shapely as sh

import centar_bazaar as bazaar
import centar_river as river
from centar_bazaar import level, shade
from centar_buildings import ring
from centar_carsija import feet, start
from centar_facade import Wall
from centar_ground import DARK, GREY, LIGHT, WARM, polygons, stripes, triangles
from centar_monuments import BRONZE, BRONZE_D, STEEL, TRAVERTINE, TRAVERTINE_D
from centar_mosques import sides
from centar_river import Part, bench, planter

TOP = 6.                                                    # the raised square and the terrace beside it
BACK, SOUTH, WEST = (757.4, -203.5), (754.1, -167.2), (653.5, -203.5)      # heads of the stairs (the first: foot of the mosaic wall)
SQUARE = [(639., -223.9), (661.9, -220.6), (668.8, -219.5), (743.3, -208.7), (742.8, -205.4), BACK, (769.7, -201.8), (786.6, -199.2), (786.3, -197.4),
          (785.3, -190.7), (783.5, -179.4), (782.8, -175.), (781.1, -164.), (769.5, -165.4), SOUTH, (676.8, -176.2), (633., -181.2),
          (634.1, -189.3), (635.7, -196.5), (636.8, -204.7), (637.8, -211.7), (638.7, -220.8)]
TERRACE = [(661.9, -220.6), (668., -254.8), (748.6, -238.5), (743.3, -208.7)]
SHOPS = (445837447, 445837427, 445837430, 445837425, 445837429, 445837440, 445837445)
STATUE = 775., -222.
TREAD = .32
UNDER = (150, 146, 138)                                     # what lies under the laid stone and carries the feet
BLUE, BLUE_D, CREAM, CREAM_D, RED, RED_D, UMBER, SKIN = (112, 126, 132), (84, 98, 106), (214, 200, 168), (190, 172, 136), (176, 42, 44), (128, 26, 34), (74, 58, 48), (206, 164, 130)
CONCRETE, WHITE, SLAT, GLASS, STEP = (166, 164, 156), (226, 224, 216), (122, 122, 116), (150, 176, 168), (112, 110, 106)


def unit(a, b):
    d = np.subtract(b, a)
    return d/np.hypot(*d)


class Stair:
    """Straight flight down from the middle of its head along `d`, `wide` to both sides."""

    def __init__(self, head, d, wide):
        self.head, self.d, self.wide = np.array(head), np.array(d)/np.hypot(*d), wide
        self.n = np.array([-self.d[1], self.d[0]])
        for _ in range(4):                                  # its length and the level of its foot depend on one another
            foot = self.at(getattr(self, "L", 9.), 0)
            self.foot = max(level(*self.at(getattr(self, "L", 9.), s)) for s in (-wide, 0, wide))
            self.k = math.ceil((TOP-self.foot)/.165)
            self.L = self.k*TREAD
        self.mouth = foot

    def at(self, u, s):
        return self.head+self.d*u+self.n*s

    def plan(self, more=0., side=0.):
        L, w = self.L+more, self.wide+side
        return sh.Polygon([self.at(u, s) for u, s in ((0, -w), (L, -w), (L, w), (0, w))])

    def height(self, u):
        return TOP-(TOP-self.foot)*u/self.L

    def build(self, m, cheeks=(-1, 1), base=None):
        r = (TOP-self.foot)/self.k
        w = self.wide
        for i in range(self.k):                             # from the top: a riser (going below the ground at the foot) and the tread before it
            y, u = TOP-i*r, i*TREAD
            lo = y-r if i < self.k-1 else min(level(*self.at(u, s)) for s in (-w, w))-.4
            a, b, c, e = (self.at(*p) for p in ((u, -w), (u, w), (u+TREAD, w), (u+TREAD, -w)))
            m.face([(a[0], lo, a[1]), (b[0], lo, b[1]), (b[0], y, b[1]), (a[0], y, a[1])], shade(STEP, .8), (self.d[0], 0, self.d[1]))
            if i < self.k-1:
                y -= r
                m.face([(a[0], y, a[1]), (b[0], y, b[1]), (c[0], y, c[1]), (e[0], y, e[1])], STEP, (0, 1, 0))
        for s in cheeks:                                    # solid flanks with a sloping coping
            wall = Wall(m, self.at(-.0, s*w), self.at(self.L, s*w), self.at(0, s*(w+1)))
            q = [(0, self.foot-1.), (self.L, self.foot-1.), (self.L, self.foot+.5), (self.L-.3, self.foot+.5), (0, TOP+.32), (0, TOP+.32)]
            wall.prism(q[:5], 0, .35, CONCRETE)
            m.face([wall.at(self.L, self.foot-1., 0), wall.at(0, self.foot-1., 0), wall.at(0, TOP+.32, 0), wall.at(self.L-.3, self.foot+.5, 0)], CONCRETE, (-s*self.n[0], 0, -s*self.n[1]))
            for u in np.arange(.6, self.L-.3, 1.5):         # handrail
                p = self.at(u, s*(w+.17))
                y = self.height(u)
                m.pipe((p[0], y+.2, p[1]), (p[0], y+1.05, p[1]), .022, .022, STEEL, n=5, mat=1)
            p, q = self.at(.3, s*(w+.17)), self.at(self.L-.4, s*(w+.17))
            m.pipe((p[0], self.height(.3)+1.05, p[1]), (q[0], self.height(self.L-.4)+1.05, q[1]), .03, .03, STEEL, n=6, mat=1)


def stairs():
    e = unit(BACK, (742.8, -205.4))
    into = np.array([e[1], -e[0]]) if e[1] < 0 else np.array([-e[1], e[0]])
    wide = math.dist(BACK, (742.8, -205.4))/2
    out = into if into[1] < 0 else -into
    head = np.array(BACK)+e*wide
    north = Stair(head, out, wide)
    north = Stair(head-out*north.L, out, wide)              # its foot in line with the mosaic wall
    south = Stair(SOUTH, unit(SOUTH, (769.5, -165.4)), 1.8)
    west = Stair((646., -204.), unit(WEST, (636.8, -204.7)), 6.)
    west = Stair(np.array((635.7, -204.8))-west.d*west.L, west.d, 6.)       # its foot at the edge of the square
    n = unit(TERRACE[2], TERRACE[3])                        # beside the pavilion, down to the lane of Kazandžiska
    o = np.array([-n[1], n[0]])
    o = o if o[0] > 0 else -o
    terrace = Stair(np.array(TERRACE[3])-n*13.+o*1.95, -n, 1.6)
    return north, south, west, terrace


# ---------------------------------------------------------------------------------------------- the mosaics
def blob(pts, rounds=2):
    """Smooth outline through a few points (corner cutting)."""
    p = np.array(pts, float)
    for _ in range(rounds):
        q = np.roll(p, -1, 0)
        p = np.stack((p*.75+q*.25, p*.25+q*.75), 1).reshape(-1, 2)
    return sh.make_valid(sh.Polygon(p))


def band(pts, width):
    """Ribbon along a smooth line that narrows to its end."""
    p = np.array(pts, float)
    for _ in range(3):
        p = np.r_[p[:1], np.stack((p[:-1]*.75+p[1:]*.25, p[:-1]*.25+p[1:]*.75), 1).reshape(-1, 2), p[-1:]]
    d = np.gradient(p, axis=0)
    n = np.column_stack((-d[:, 1], d[:, 0]))/np.maximum(np.hypot(*d.T), 1e-6)[:, None]
    w = width*np.linspace(1, .25, len(p))[:, None]/2
    return sh.make_valid(sh.Polygon(np.r_[p+n*w, (p-n*w)[::-1]]))


def person(u, v, h, coat, sash, turn=1, cape=None):
    """Standing figure of the mosaic: dark outline, robe, legs, sash, arm, head and cap."""
    P = lambda a, b: (u+turn*a*h, v+b*h)
    robe = blob([P(-.13, .02), P(-.02, .03), P(.0, .3), P(.05, .03), P(.15, .02), P(.13, .45), P(.14, .8), P(.0, .86), P(-.14, .8), P(-.12, .45)], 1)
    arm = blob([P(.1, .78), P(.2, .62), P(.31, .7), P(.3, .74), P(.19, .69), P(.08, .84)], 1)
    head = sh.Point(P(.01, .92)).buffer(.065*h, quad_segs=3)
    cap = sh.Polygon([P(-.065, .94), P(.075, .94), P(.05, 1.02), P(-.04, 1.02)])
    back = [(blob([P(-.1, .84), P(.02, .84), P(-.1, .3), P(-.26, .06), P(-.2, .5)], 1), cape)] if cape else []
    whole = sh.union_all([robe, arm, head, cap]+[b for b, _ in back]).buffer(.03)
    return [(whole, UMBER), *back, (robe, coat), (sh.box(u-.12*h, v+.47*h, u+.12*h, v+.54*h) & robe, sash), (arm, shade(coat, .85)), (head, SKIN), (cap, sash)]


def picture(m, w, area, shapes, ground, seed, tile=.34):
    """A mosaic on a wall: later shapes cover earlier ones, all in one plane, cut into tesserae of uneven shade."""
    rng = random.Random(seed)
    left, parts, tint = area, [], {}
    for p, c in reversed(shapes):
        p = p & left
        parts.append((p, c))
        left = left - p.buffer(1e-4)
    parts.append((left, ground))
    for p, c in parts:
        for q in polygons(p, 1e-3):
            for t in tiles(q, tile):
                k = tint.setdefault(tuple(np.floor(t.mean(0)/tile).astype(int)), rng.uniform(.92, 1.07))
                m.face([w.at(a, b, .02) for a, b in t], shade(c, k), (w.n[0], 0, w.n[1]))


def tiles(p, size):
    t = triangles(p.simplify(.012), size)
    a, b = (t[:, 1]-t[:, 0]).T, (t[:, 2]-t[:, 0]).T
    return t[abs(a[0]*b[1]-a[1]*b[0]) > 1e-5]


def battle_mosaic(m, w, lo, hi):
    """The long wall: a cream field in a blue frame, a red banner over a ring of men, groups to both sides, a meander at the foot."""
    L, H = w.L, hi-lo
    U = lambda a, b: (a*L, lo+.55+b*(H-.85))
    rng = random.Random(3)
    s = [(blob([U(.02, .75), U(.12, .98), U(.3, .9), U(.5, 1.), U(.75, .92), U(.93, 1.), U(.985, .6), U(.95, .1), U(.8, .0), U(.4, .02), U(.12, .0), U(.015, .3)]), CREAM)]
    for k in range(9):                                       # rays and folds of the paper it is drawn on
        s.append((band([U(.62+.02*k, .02), U(.66+.025*k, .2+.03*k), U(.72+.028*k, .5)], .1), CREAM_D))
        s.append((band([U(.03+.012*k, .3-.02*k), U(.1+.01*k, .1), U(.24, .03+.008*k)], .07), CREAM_D))
    flag = blob([U(.27, .55), U(.3, .85), U(.38, 1.), U(.5, .95), U(.58, 1.), U(.66, .93), U(.64, .6), U(.67, .25), U(.6, .05), U(.47, .12), U(.36, .03), U(.33, .3)])
    s += [(flag.buffer(.05), RED_D), (flag, RED)]
    for k in range(6):
        s.append((band([U(.3+.004*k, .5+.07*k), U(.4, .62+.06*k), U(.5, .5+.075*k), U(.6, .62+.055*k), U(.65, .55+.06*k)], .11) & flag, RED_D))
    s.append((band([U(.36, .08), U(.45, .2), U(.55, .1), U(.63, .18)], .16) & flag, (206, 74, 66)))
    coats = ((236, 230, 214), (122, 84, 128), (92, 74, 62), (196, 160, 74), (222, 210, 190), (84, 104, 122), (168, 120, 78), (198, 132, 142))
    for k in range(11):
        a = .345+.026*k
        s += person(*U(a, .08+.2*math.sin(math.pi*k/10)), .47*H, coats[k % 8], rng.choice((RED, UMBER, (196, 160, 74))), 1 if k < 5 else -1, coats[(k*3+1) % 8] if k % 2 else None)
    for a, side in ((.445, 1), (.53, -1)):                   # raised swords that cross
        s.append((sh.LineString([U(a, .66), U(.5-.012*side, .75)]).buffer(.03), (228, 232, 234)))
    brown = ((150, 126, 100), (178, 156, 124), (120, 98, 80), (196, 178, 146))
    for a, b, n, h in ((.07, .38, 4, .3), (.12, .16, 5, .32), (.2, .62, 5, .2), (.73, .52, 5, .24), (.76, .2, 6, .32), (.84, .5, 6, .32), (.24, .1, 2, .3)):
        for k in range(n):
            s += person(*U(a+.017*k, b+.03*math.sin(k*2.1)), h*H, brown[(k+n) % 4], brown[(k*3+2) % 4], 1 if a < .5 else -1)
    for (a, b), r, c in (((.265, .8), .3, (222, 90, 50)), ((.735, .22), .26, (232, 212, 150))):       # the sun and the candle
        x, y = U(a, b)
        for k in range(18):
            t = math.tau*k/18
            s.append((sh.LineString([(x+r*1.1*math.cos(t), y+r*1.1*math.sin(t)), (x+r*2.1*math.cos(t), y+r*2.1*math.sin(t))]).buffer(.03), c))
        s.append((sh.Point(x, y).buffer(r), c))
    s.append((band([U(.8, .94), U(.86, .8), U(.93, .95), U(.965, .8), U(.95, .6)], .3), (150, 176, 186)))
    s.append((sh.box(0, lo, L, lo+.42), (226, 222, 208)))
    for u in np.arange(.15, L-.5, .62):                      # meander
        for x0, y0, x1, y1 in ((0, .08, .08, .32), (0, .26, .42, .32), (.36, .08, .42, .32), (.36, .08, .62, .14)):
            s.append((sh.box(u+x0, lo+y0, min(L, u+x1), lo+y1), BLUE_D))
    picture(m, w, sh.box(0, lo, L, hi), s, BLUE, 5)


def eagle_mosaic(m, w, area):
    """Over the stairs: an eagle trailing a red ribbon above bare mountains."""
    x0, y0, x1, y1 = area.bounds
    U = lambda a, b: (x0+(x1-x0)*a, y0+(y1-y0)*b)
    s = [(sh.Polygon([U(0, 0), U(0, .62), U(.4, .5), U(1, .72), U(1, 0)]), CREAM), (sh.Polygon([U(0, .62), U(.4, .5), U(1, .72), U(1, .86), U(.45, .68), U(0, .8)]), (164, 170, 160))]
    peaks = [U(0, .0), U(0, .2), U(.06, .3), U(.1, .24), U(.17, .37), U(.24, .27), U(.31, .38), U(.4, .3), U(.47, .43), U(.55, .36), U(.63, .47), U(.72, .42), U(.8, .52), U(.9, .5), U(.92, 0)]
    s.append((sh.make_valid(sh.Polygon(peaks)), UMBER))
    for k in range(2, 13, 2):
        a = np.array(peaks[k])
        s.append((sh.Polygon([a, a+(.35, -.55), a+(.1, -.3), a+(-.02, -.6)]), (150, 118, 90)))
    c = np.array(U(.4, .72))
    F = lambda a, b: tuple(c+(a, b))
    s += [(band([F(.1, .02), F(.9, .2), F(1.5, .55), F(1.9, .2), F(2.4, .3), F(3.1, .75)], .22), RED), (band([F(.2, -.1), F(.9, -.4), F(1.4, -.35), F(2.2, -.7)], .16), (204, 84, 66))]
    for side, tip in ((1, F(.55, 1.45)), (-1, F(-.95, -.75))):
        root = np.array(F(0, .02))
        d = np.subtract(tip, root)
        n = np.array([d[1], -d[0]])/np.hypot(*d)*(1 if side > 0 else -1)
        for k in range(7):                                   # flight feathers
            t = .3+.7*k/6
            p = root+d*t*.86
            s.append((sh.Polygon([p-d*.12, p+d*.07, p+d*.14+n*(.5-.05*k), p+n*(.56-.05*k)]).buffer(.02), UMBER if k % 2 else (98, 78, 62)))
        s.append((sh.Polygon([root-d*.05, root+d, root+d*.6+n*.24, root+n*.22]).buffer(.05), (58, 46, 40)))
    s += [(blob([F(-.42, .2), F(-.2, .22), F(.3, -.12), F(.62, -.3), F(.5, -.42), F(.1, -.3), F(-.25, .02)]), UMBER), (sh.Point(F(-.4, .16)).buffer(.1), (196, 178, 150)),
          (sh.Polygon([F(-.48, .2), F(-.62, .1), F(-.46, .1)]), (206, 160, 60))]
    picture(m, w, area, s, BLUE_D, 8, .3)


# ---------------------------------------------------------------------------------------------- the raised square
def rail(m, a, b, out):
    """Glass balustrade in a steel shoe behind the coping."""
    w = Wall(m, a, b, np.add(a, out))
    if w.L < .3:
        return
    n = max(1, round(w.L/1.6))
    for k in range(n):
        w.bar(w.L*k/n+.03, w.L*(k+1)/n-.03, TOP+.3, TOP+1.22, -.2, -.18, GLASS, mat=2)
    w.bar(0, w.L, TOP+1.22, TOP+1.27, -.22, -.16, STEEL, mat=1)
    for k in range(n+1):
        u = min(max(w.L*k/n, .03), w.L-.03)
        w.bar(u-.025, u+.025, TOP+.28, TOP+1.22, -.22, -.16, STEEL, mat=1)


def street_lamp(m, x, z, y, yaw):
    """Slim grey mast with three flat heads, as they stand on the raised square."""
    m.light += 1
    m.turned(x, z, [(.2, y), (.2, y+.06), (.1, y+.1), (.075, y+3.), (.05, y+7.2)], STEEL, n=10, mat=1, cap_bot=False)
    for k in range(3):
        a = yaw+math.tau*k/3
        c, s = math.cos(a), math.sin(a)
        m.pipe((x, y+7.05, z), (x+c*.75, y+7.3, z+s*.75), .03, .025, STEEL, n=5, mat=1)
        m.block(x+c*1.1, y+7.27, z+s*1.1, .8, .09, .3, (58, 60, 62), yaw=a, mat=1)
        m.block(x+c*1.12, y+7.25, z+s*1.12, .62, .03, .22, (255, 240, 208), yaw=a, mat=2, light=m.light)
    m.solid(x, z, .2, y-.1, y+7)
    m.shine(x, y+7.2, z)


def podium():
    flights = north, south, west, _ = stairs()
    holes = sh.union_all([north.plan(), south.plan(5.2, .35), west.plan(4., .35)])
    square = sh.Polygon(SQUARE) | sh.Polygon([south.at(u, s) for u, s in ((-3.4, -2.15), (0, -2.15), (0, 2.15), (-3.4, 2.15))])      # with a landing
    top = max(polygons(square-holes), key=lambda p: p.area)
    m = Part(710., -196.)
    rng = random.Random(9)
    for t in triangles(top, 8.):                             # what feet stand on, just under the laid stone
        m.face([(x, TOP-.05, z) for x, z in t], UNDER, (0, 1, 0))
    for tris, y, colour in plaza_faces():
        for t, h in zip(tris, y):
            m.face([(x, v, z) for (x, z), v in zip(t, h)], colour, (0, 1, 0))
    line = sh.Polygon(TERRACE).exterior.buffer(.05)
    p = np.asarray(top.exterior.coords)
    for a, b in zip(p, p[1:]):
        mid = (a+b)/2
        if math.dist(a, b) < .05:
            continue
        o = np.array([(b-a)[1], -(b-a)[0]])/math.dist(a, b)
        o = -o if top.contains(sh.Point(mid+o*.05)) else o
        spot = sh.Point(mid)
        if spot.distance(line) < .1:                     # the terrace goes on at the same level
            continue
        if any(sh.Point(mid).distance(sh.LineString([f.at(0, -f.wide), f.at(0, f.wide)])) < .12 for f in flights[:3]):
            continue                                     # head of a stair
        if near := [f for f in flights[:3] if sh.Point(mid).distance(f.plan()) < .45]:
            if near[0] is not north:
                Wall(m, a, b, mid+o).quad(0, math.dist(a, b), near[0].foot-1., TOP, 0, CONCRETE)
            rail(m, a, b, o)                             # beside a stair, whose own flank is the wall
            continue
        w = Wall(m, a, b, mid+o)
        tiled = sh.LineString([BACK, SQUARE[6], SQUARE[7]]).distance(spot) < .1
        n = max(1, round(w.L/2.4))
        for k in range(n):                               # its foot follows the ground, down to the slab over the boulevard
            u0, u1 = w.L*k/n, w.L*(k+1)/n
            foot = min(max(-.1, level(*np.array(w.at(u, 0, d))[[0, 2]])) for u in (u0, u1) for d in (.4, -.4))-.35
            if not tiled:
                w.quad(u0, u1, foot, TOP, 0, shade(CONCRETE, rng.uniform(.95, 1.04)))
                w.bar(u0+.02, u1-.02, max(foot+.7, .9), TOP-.35, 0, .05, shade(WHITE, rng.uniform(.9, .97)))
        w.bar(0, w.L, TOP, TOP+.3, -.42, .14, TRAVERTINE)
        rail(m, a, b, o)
    # the mosaic wall, bent once like the edge of the square
    lo = min(level(x, z) for x, z in (BACK, SQUARE[6], SQUARE[7]))-.1
    w = Wall(m, SQUARE[7], BACK, (770., -230.))
    w.quad(0, w.L, lo-.5, lo, 0, CONCRETE)
    battle_mosaic(m, w, lo, TOP)
    # the wall beside the stairs rises over the square and carries the eagle
    flank = Wall(m, north.at(north.L, north.wide), north.at(-1.2, north.wide), north.at(0, 0)) if math.dist(north.at(north.L, north.wide), BACK) < 1 \
        else Wall(m, north.at(north.L, -north.wide), north.at(-1.2, -north.wide), north.at(0, 0))
    L, high = flank.L, TOP+2.5
    slope = lambda u: max(north.foot-.4, min(TOP-.02, north.foot+(TOP-north.foot)*u/north.L-.45))
    outline = sh.Polygon([(0, north.foot-.4), (1.4, north.foot-.4), (north.L, slope(north.L)), (L, TOP-.05), (L, TOP+1.6), (L-1.6, high), (0, high)])
    eagle_mosaic(m, flank, outline)
    for t in triangles(sh.Polygon([(0, north.foot-.4), (L, TOP-.05), (L, TOP+1.6), (L-1.6, high), (0, high)]) & sh.box(0, TOP-.1, L, high), 3.):
        m.face([flank.at(a, b, -.4) for a, b in t], CONCRETE, (-flank.n[0], 0, -flank.n[1]))
    rim = [(0, north.foot-1.), (0, high), (L-1.6, high), (L, TOP+1.6), (L, TOP-.1)]
    for a, b in zip(rim, rim[1:]):
        o = np.array([a[1]-b[1], b[0]-a[0]], float)
        o = flank.t*o[0]
        m.face([flank.at(*a, .02), flank.at(*b, .02), flank.at(*b, -.4), flank.at(*a, -.4)], TRAVERTINE, (o[0], b[0]-a[0], o[1]))
    north.build(m, cheeks=())
    # a low stone kerb before the first step, as wide as the stairs
    other = -north.wide if np.allclose(flank.at(0, 0)[::2], north.at(north.L, north.wide)) else north.wide
    cheek = Wall(m, north.at(0, other), north.at(north.L, other), north.at(0, 0))
    cheek.quad(0, north.L, lo-.5, TOP, 0, WHITE)
    south.build(m)
    west.build(m)
    # furniture
    hot = [s.plan().buffer(2.4) for s in flights]+[sh.LineString(p).buffer(3.) for p in PATHS]
    inner = top.buffer(-2.2)
    for x in np.arange(650, 784, 19.):
        for z in (-212., -196., -181.):
            z += (x-710)*.09
            if inner.contains(sh.Point(x, z)) and not any(h.contains(sh.Point(x, z)) for h in hot):
                street_lamp(m, x, z, TOP, .4)
    for x in np.arange(657, 780, 12.6):
        for z, turn in ((-207.5, 0), (-184.5, math.pi)):
            z += (x-710)*.12
            p = sh.Point(x, z)
            if inner.buffer(-1.).contains(p) and not any(h.contains(p.buffer(1.4)) or h.intersects(p.buffer(1.)) for h in hot) \
                    and all(math.dist((x, z), q[:2]) > 2.5 for q in m.lamps):
                furnish(m, x, z, .12+turn, rng)
    for x, z in trees(top):                                  # the trees that stood here grow through the square
        for dx, dz, sx, sz in ((0, -1.2, 2.7, .3), (0, 1.2, 2.7, .3), (-1.2, 0, .3, 2.1), (1.2, 0, .3, 2.1)):
            m.block(x+dx, TOP-.05, z+dz, sx, .55, sz, TRAVERTINE)
        m.block(x, TOP-.05, z, 2.1, .42, 2.1, (84, 70, 54))
    keep = [[round(float(v), 2) for v in p[:5]] for p in river.W.posts if square.contains(sh.Point(p[0], p[1])) and p[3] < -3.]      # walls of the tunnel
    path = [(609., -186.), (613., -197.), (619., -205.), (626., -213.), (631., -225.)]      # the built-in walkway over the slab, now paving
    walk = sh.LineString(path).buffer(5.)
    cells = []
    for x in np.arange(604, 640, 3.):
        for z in np.arange(-231, -180, 3.):
            if (box := sh.box(x, z, x+3, z+3)).intersects(walk):
                over = min(level(x+a, z+b)-river.W.th(x+a, z+b) for a in (.1, 1.5, 2.9) for b in (.1, 1.5, 2.9))
                cells.append({"ring": [list(p) for p in box.exterior.coords[:-1]], "above": round(over-.45 if over > 2 else .07, 2)})
    keep += [[round(float(v), 2) for v in p[:5]] for p in river.W.posts if walk.buffer(3).contains(sh.Point(p[0], p[1])) and p[3] < -3.
             and any(sh.Polygon(c["ring"]).contains(sh.Point(p[0], p[1])) for c in cells)]
    line = lambda s: [[*np.round(s.at(s.L+.3, 0), 2), round(s.foot, 2), s.wide], [*np.round(s.at(-.1, 0), 2), TOP, s.wide]]
    a, b, c = line(north), line(south)[::-1], line(west)[::-1]
    deck = [[float(v) for v in p] for p in (*a, [*PATHS[0][1], TOP, 2.6], *b)]
    m.solids += keep
    m.write("osm_square_skenderbeg_podium", SQUARE, "Плоштад Скендербег", deck=deck,
            decks=[[[float(v) for v in p] for p in ([*PATHS[0][1], TOP, 2.6], *c)]],
            inside=True, open=rings(west_plaza()), pave=rings(west_plaza()-over_road().buffer(1.)),
            hide=[{"ring": [[round(float(v), 2) for v in p] for p in square.buffer(-.1).exterior.coords[:-1]], "above": 5.75},
                  {"ring": [[748., -171.8], [758., -170.6], [759., -164.], [748., -164.]], "above": .12},
                  {"ring": [[602., -192.], [631., -190.6], [631., -184.6], [602., -184.6]], "above": .08}, *cells])       # (before them: a stray post and basketball hoop)
    laid(top)


PATHS = [[(752.9, -199.5), (751.7, -189.3), (754.1, -167.2)], [(751.7, -189.3), (653.5, -203.5)]]


def furnish(m, x, z, yaw, rng):
    """A bench or a planter on the raised square."""
    if rng.random() < .65:
        bench(m, x, z, yaw, TOP)
        return
    m.block(x, TOP-.02, z, 2.6, .6, 1., TRAVERTINE, yaw=yaw)
    m.block(x, TOP+.58, z, 2.4, .05, .8, (84, 70, 54), yaw=yaw)
    for k in range(9):
        u = -1.05+.26*k
        m.ball((x+u*math.cos(yaw), TOP+.75, z+u*math.sin(yaw)), (0, 1, 0), .24, .26, .3, shade((78, 104, 58), rng.uniform(.85, 1.15)), st=5, sl=7)


def trees(area):
    W = river.W
    return [(float(t[0]), float(t[1])) for t, k in zip(W.trees, W.tree_keep) if k and area.contains(sh.Point(t[0], t[1]).buffer(1.4))]


def laid(top):
    """The stone of the raised square and of the terrace: light slabs, dark lines along the boulevard, grey cross bands."""
    m = Part(710., -205.)
    bearing = 8.2
    for t, y, c in plaza_faces():
        v = np.column_stack((t[:, :, 0].ravel()-m.cx, y.ravel()+.05, t[:, :, 1].ravel()-m.cz))
        m.add_mesh(v, np.arange(len(v)).reshape(-1, 3), c, light=8)
    for area, y, colour, turn in ((top, TOP, (164, 160, 152), bearing), (sh.Polygon(TERRACE).buffer(-.02), TOP, (172, 162, 146), bearing)):
        for h, c in ((stripes(area, bearing, 9.3, .62, 4), DARK), (stripes(area, bearing+90, 12.4, .95, 5), GREY)):
            g = h & area
            area = area-g
            put(m, g, y, c, turn)
        put(m, area, y, colour, turn)
    m.max_light = 179
    m.write("osm_square_skenderbeg_paving", SQUARE, "Плоштад Скендербег", pave=[])


def rings(area):
    return [[[[round(float(v), 2) for v in p] for p in r.coords] for r in (g.exterior, *g.interiors)] for g in polygons(area)]


def over_road():
    return sh.union_all([sh.LineString(u["pts"]).buffer(u["hw"], cap_style="flat") for u in river.W.underpass])


def west_plaza():
    """The open ground over the boulevard west of the raised square, between the shops, from the lane of the bazaar to the hamam."""
    W = river.W
    slab = over_road()
    houses = sh.union_all([sh.make_valid(sh.Polygon(b["ring"])) for b in W.buildings if sh.box(*b["bb"]).intersects(sh.box(570, -240, 640, -165))])
    return sh.union_all(polygons(((slab & sh.box(575, -232, 600, -180)) | sh.box(600, -227.5, 640, -184.5))-sh.Polygon(SQUARE)-houses.buffer(-.2), 4))


def plaza_level():
    """-> height(x, z) of that ground: one even surface over the slabs of the two carriageways, the strip between them and the
    built-in walkway, which all lie at different heights. It falls away from the higher ones by 8 cm a metre."""
    x, z = (a.ravel() for a in np.meshgrid(np.arange(575, 641, 1.), np.arange(-232, -180, 1.)))
    keep = sh.contains_xy(west_plaza().buffer(.3), x, z)
    x, z = x[keep], z[keep]
    top = np.array([max(level(a, b), river.W.deck_h(a, b) or -9. if a > 600 else -9.) for a, b in zip(x, z)])
    return lambda a, b: float((top-.08*np.hypot(x-a, z-b)).max())+.05 if a > 600 else level(a, b)+.04


def plaza_faces():
    """Its slabs and dark lines -> [(triangles, their heights, colour)]. The stone and what carries the feet share these triangles:
    two different nets over a curved ground cut through each other."""
    plaza, height = west_plaza(), plaza_level()
    lines = stripes(plaza, 8.2, 9.3, .62, 4)
    for area, colour in ((lines & plaza, GREY), (plaza-lines, WARM)):
        for p in polygons(area, .003):
            t = triangles(p, 1.5)
            yield t, np.array([height(x, z) for x, z in t.reshape(-1, 2)]).reshape(-1, 3), colour


def put(m, area, y, colour, bearing):
    for p in polygons(area, .003):
        t = triangles(p, 6.)
        v = np.column_stack((t[:, :, 0].ravel()-m.cx, np.full(len(t)*3, y), t[:, :, 1].ravel()-m.cz))
        m.add_mesh(v, np.arange(len(v)).reshape(-1, 3), colour, light=int(round(bearing)) % 180)


# ---------------------------------------------------------------------------------------------- the pavilion
def terrace():
    """Roof slab with a coffered underside on square white columns, slats round its edge, and the stair at the lane."""
    *_, stair = stairs()
    m = Part(705., -231.)
    P = sh.Polygon(TERRACE)
    houses = sh.union_all([sh.Polygon(ring(i)) for i in SHOPS])
    for t in triangles(P, 8.):
        m.face([(x, TOP-.05, z) for x, z in t], UNDER, (0, 1, 0))
        m.face([(x, TOP-.3, z) for x, z in t], WHITE, (0, -1, 0))
    edges = list(zip(TERRACE, TERRACE[1:]+TERRACE[:1]))[:3]
    open_ = P-houses.buffer(.02)
    e = unit(TERRACE[0], TERRACE[3])
    for turn in (0, 1):                                      # ribs of the coffers over the open passages
        d = e if turn == 0 else np.array([-e[1], e[0]])
        n = np.array([-d[1], d[0]])
        c = np.array(P.centroid.coords[0])
        for k in range(-40, 41):
            strip = sh.LineString([c+n*k*2.4-d*70, c+n*k*2.4+d*70]) & open_.buffer(-.1)
            for g in sh.get_parts(strip):
                if g.geom_type == "LineString" and g.length > .5:
                    a, b = np.asarray(g.coords)[[0, -1]]
                    x, z = (a+b)/2
                    m.block(x, TOP-.62, z, g.length, .33 if turn else .32, .18, WHITE, yaw=math.atan2(d[1], d[0]))
    m.light += 1
    centre = P.centroid
    for a, b in edges:
        w = Wall(m, a, b, np.array(a)*2-np.array(centre.coords[0]))
        w.bar(0, w.L, TOP-.7, TOP+.12, -.3, .12, SLAT)       # fascia behind the slats
        gap = lambda u: sh.Point(np.array(w.at(u, 0))[[0, 2]]).distance(sh.LineString([stair.at(0, -stair.wide-1.), stair.at(0, stair.wide+1.)])) < 2.45 \
            and stair.at(0, 0) @ -stair.d+.0 >= -1e9 and (np.array(w.at(u, 0))[[0, 2]]-stair.at(0, 0)) @ stair.d < 0
        us = np.arange(.1, w.L-.05, .3)
        for u in us:
            if not gap(u):
                w.bar(u-.03, u+.03, TOP-.85, TOP+1.3, .13, .2, shade(SLAT, 1.12), mat=1)
        runs = [u for u in us if not gap(u)]
        cuts = [i for i in range(1, len(runs)) if runs[i]-runs[i-1] > .4]
        for r in np.split(np.array(runs), cuts):
            for v in (TOP+.35, TOP+.8, TOP+1.22):
                w.bar(r[0]-.05, r[-1]+.05, v, v+.05, .06, .13, SLAT, mat=1)
        n = round(w.L/5.4)
        for k in range(n+1):                                 # columns, where no shop front stands already
            u = .45+(w.L-.9)*k/n
            x, _, z = w.at(u, 0, -.5)
            if houses.distance(sh.Point(x, z)) > .5:
                lo = min(level(x+s, z+t) for s in (-.3, .3) for t in (-.3, .3))
                m.block(x, lo-.3, z, .56, TOP-.6-lo+.3, .56, WHITE, yaw=math.atan2(*w.t[::-1]))
                m.block(x, lo+.02, z, .62, .22, .62, SLAT, yaw=math.atan2(*w.t[::-1]))
                if k % 2:                                    # lamp under the slab
                    p = w.at(u, 0, -2.)
                    m.block(p[0], TOP-.34, p[2], .7, .05, .7, (255, 244, 220), yaw=math.atan2(*w.t[::-1]), mat=2, light=m.light)
    # landing beside the slab, then the stair with a wall under it
    inner = Wall(m, stair.at(-2.6, -stair.wide), stair.at(0, -stair.wide), stair.at(0, 0))
    q = [stair.at(u, s) for u, s in ((-2.6, -stair.wide-.35), (0, -stair.wide-.35), (0, stair.wide+.35), (-2.6, stair.wide+.35))]
    m.face([(x, TOP, z) for x, z in q], STEP, (0, 1, 0))
    m.face([(x, TOP-.3, z) for x, z in q], WHITE, (0, -1, 0))
    for w in sides(m, [tuple(p) for p in q]):
        mid = np.array(w.at(w.L/2, 0))[[0, 2]]
        w.bar(0, w.L, TOP-.3, TOP-.004, -.05, .0, CONCRETE, ends=False)
        if P.distance(sh.Point(mid)) > .6 and (mid-stair.at(-.1, 0)) @ stair.d < 0:
            w.bar(0, w.L, TOP-.3, TOP+1.2, -.06, 0, CONCRETE)
    for s in (-1, 1):
        x, z = stair.at(-2.3, s*stair.wide)
        lo = level(x, z)
        m.block(x, lo-.3, z, .4, TOP-.3-lo+.3, .4, WHITE)
    stair.build(m)
    m.write("osm_square_skenderbeg_terrace", TERRACE, "Плоштад Скендербег")


def shops():
    """The glazed shops and cafés under the terrace, one model per house of the map."""
    for k, way in enumerate(SHOPS):
        q = [tuple(p) for p in ring(way)]
        m = start(q)
        rng = random.Random(way)
        top = TOP-.3-m.base
        frame = rng.choice(((46, 48, 50), (196, 196, 190), (92, 70, 52)))
        for w in sides(m, q):
            lo, g = feet(m, [np.array(w.at(u, 0))[[0, 2]] for u in np.linspace(0, w.L, 5)])
            v1 = min(top-.75, g+2.95)
            n = max(1, round(w.L/3.6)) if w.L > 1.8 else 0
            holes = [((i+.5)*w.L/n, g+.12, w.L/n-.42, v1-g-.12, False) for i in range(n)]
            w.wall(lo-.6, top, holes, WHITE, depth=.22)
            for i, h in enumerate(holes):
                w.window(h, .2, cols=max(2, round(h[2]/1.1)), rows=(.78,), frame=frame)
                if i % 3 == 1:                               # a glass door with its handles
                    for s in (-.12, .06):
                        w.bar(h[0]+s, h[0]+s+.05, h[1]+.8, h[1]+1.5, -.18, -.1, STEEL, mat=1)
                w.bar(h[0]-h[2]/2, h[0]+h[2]/2, lo-.3, h[1], 0, .16, CONCRETE)
            if n and top-v1 > .5:
                w.bar(.2, w.L-.2, v1+.1, min(top-.08, v1+.62), 0, .07, rng.choice(((52, 54, 58), (96, 40, 36), (44, 70, 62), (188, 176, 150))))
        for t in triangles(sh.Polygon(q), 6.):
            m.face([(x, top, z) for x, z in t], WHITE, (0, 1, 0))
        c = sh.Polygon(q).representative_point()
        core = [[round(c.x+a, 2), round(c.y+b, 2)] for a, b in ((-.5, -.5), (.5, -.5), (.5, .5), (-.5, .5))]
        m.write(f"osm_{way}_Centar", "Плоштад Скендербег", noSkirt=True, walls=core)


# ---------------------------------------------------------------------------------------------- the court
def loft(m, at, line, col, n=14, fine=4):
    """Smooth limb through stations (forward, up, side, half width, half depth), bent in the plane of the horse."""
    p = np.array(line, float)
    e = np.r_[2*p[:1]-p[1:2], p, 2*p[-1:]-p[-2:-1]]
    t = np.linspace(0, 1, fine, endpoint=False)[:, None]
    q = np.concatenate([.5*(2*b+(c-a)*t+(2*a-5*b+4*c-d)*t**2+(3*b-a-3*c+d)*t**3) for a, b, c, d in zip(e, e[1:], e[2:], e[3:])]+[p[-1:]])
    q[:, 3:] = np.maximum(q[:, 3:], .004)
    d = np.gradient(q[:, :2], axis=0)
    d /= np.maximum(np.hypot(*d.T), 1e-6)[:, None]
    a = np.linspace(0, math.tau, n, endpoint=False)
    f = q[:, :1]-d[:, 1:]*q[:, 4:]*np.sin(a)
    u = q[:, 1:2]+d[:, :1]*q[:, 4:]*np.sin(a)
    v = q[:, 2:3]+q[:, 3:4]*np.cos(a)
    P = np.stack((f, u, v), -1)
    N = np.stack((-d[:, 1:]*np.sin(a)/q[:, 4:], d[:, :1]*np.sin(a)/q[:, 4:], np.cos(a)/q[:, 3:4]), -1)
    N /= np.linalg.norm(N, axis=-1, keepdims=True)
    k = len(q)
    i, j = np.meshgrid(np.arange(k-1), np.arange(n), indexing="ij")
    A, B, C, D = i*n+j, i*n+(j+1) % n, (i+1)*n+(j+1) % n, (i+1)*n+j
    tris = np.stack((A, B, C, A, C, D), -1).reshape(-1, 3)
    P, N = P.reshape(-1, 3), N.reshape(-1, 3)
    c = P[tris]
    flip = np.einsum("ij,ij->i", np.cross(c[:, 1]-c[:, 0], c[:, 2]-c[:, 0]), N[tris[:, 0]]) < 0
    tris[flip] = tris[flip][:, ::-1]
    m.add_mesh(np.array([at(*w) for w in P]), tris, col, mat=1, normals=N)


def horseman(m, x, y, z, k):
    """Bearded rider in a horned helmet and a long cloak on a walking horse; it looks east."""
    horse, dark, man = (72, 68, 60), (54, 50, 44), (84, 78, 68)
    at = lambda f, u, v: (x-m.cx+f*k, y+u*k, z-m.cz+v*k)
    W = lambda f, u, v: (x+f*k, y+u*k, z+v*k)
    part = lambda line, col, n=14: loft(m, at, line, col, n)
    part([(-1.12, 1.36, 0, .03, .05), (-1.02, 1.32, 0, .2, .2), (-.8, 1.3, 0, .29, .3), (-.5, 1.27, 0, .32, .33), (-.1, 1.2, 0, .33, .34), (.3, 1.22, 0, .32, .37), (.6, 1.3, 0, .27, .35), (.8, 1.38, 0, .16, .22), (.88, 1.4, 0, .03, .05)], horse, 20)
    part([(.42, 1.36, 0, .2, .3), (.68, 1.6, 0, .16, .29), (.88, 1.86, 0, .115, .21), (1., 2.08, 0, .095, .155), (1.06, 2.2, 0, .05, .08)], horse, 16)
    part([(.98, 2.22, 0, .05, .06), (1.08, 2.18, 0, .1, .13), (1.22, 2.04, 0, .088, .125), (1.36, 1.86, 0, .062, .082), (1.47, 1.72, 0, .06, .068), (1.5, 1.67, 0, .02, .03)], horse, 14)
    part([(.3, 1.72, 0, .035, .05), (.56, 1.88, .05, .06, .07), (.78, 2.12, .05, .055, .075), (.94, 2.3, 0, .04, .05)], dark, 10)
    for v in (-.06, .06):
        part([(1.02, 2.24, v, .03, .035), (1.03, 2.33, v*1.2, .026, .028), (1.05, 2.42, v*1.2, .005, .006)], horse, 8)
    part([(-1.04, 1.42, 0, .06, .06), (-1.24, 1.34, 0, .085, .09), (-1.36, 1.02, .02, .1, .11), (-1.33, .62, .04, .07, .08), (-1.38, .4, .05, .015, .02)], dark, 12)
    legs = {(.5, -.17): [(0, 1.16, .13, .18), (.02, .86, .08, .1), (.02, .66, .062, .072), (0, .34, .042, .048), (.01, .17, .052, .058), (.05, .06, .06, .07), (.06, 0, .072, .085)],
            (.5, .17): [(.02, 1.16, .13, .18), (.2, .92, .08, .1), (.34, .78, .062, .072), (.27, .46, .042, .048), (.19, .32, .05, .055), (.16, .22, .06, .065), (.13, .17, .06, .07)],
            (-.72, -.17): [(0, 1.18, .16, .26), (.12, .88, .11, .15), (-.03, .62, .062, .085), (.03, .32, .045, .05), (.08, .16, .052, .058), (.13, .06, .06, .07), (.14, 0, .072, .085)],
            (-.72, .17): [(0, 1.18, .16, .26), (-.04, .88, .11, .15), (-.26, .62, .062, .085), (-.3, .32, .045, .05), (-.31, .16, .052, .058), (-.27, .06, .06, .07), (-.26, 0, .072, .085)]}
    for (f, v), line in legs.items():
        part([(f+a, u, v, w, h) for a, u, w, h in line], horse, 12)
    for v in (-1, 1):                                        # saddle cloth, legs with boots, stirrups
        part([(-.42, 1.42, v*.29, .05, .1), (0, 1.3, v*.345, .03, .28), (.3, 1.42, v*.31, .04, .12)], dark, 10)
        part([(-.02, 1.64, v*.12, .11, .12), (.2, 1.5, v*.33, .1, .11), (.32, 1.32, v*.4, .08, .09), (.22, 1.05, v*.42, .07, .08), (.16, .86, v*.41, .05, .055), (.26, .8, v*.41, .05, .045), (.4, .8, v*.42, .03, .03)], man, 12)
        m.pipe(W(.12, 1.4, v*.4), W(.22, .78, v*.42), .012*k, .012*k, dark, n=5, mat=1)
    part([(0, 1.56, 0, .21, .17), (0, 1.76, 0, .18, .145), (.02, 1.96, 0, .2, .15), (.03, 2.14, 0, .235, .15), (.03, 2.27, 0, .19, .11), (.04, 2.36, 0, .07, .07), (.05, 2.44, 0, .06, .065)], man, 16)
    part([(-.05, 1.5, 0, .25, .2), (.0, 1.62, 0, .22, .17), (0, 1.74, 0, .185, .15)], dark, 16)          # skirt of the coat
    part([(.02, 2.22, .2, .075, .08), (.06, 2.02, .31, .062, .07), (.2, 1.86, .3, .05, .055), (.42, 1.84, .14, .045, .045)], man, 10)
    part([(.02, 2.22, -.2, .075, .08), (.2, 2.08, -.31, .062, .07), (.4, 2.12, -.32, .05, .05), (.6, 2.22, -.28, .045, .04), (.7, 2.26, -.27, .015, .02)], man, 10)
    for a, b in (((.42, 1.84, .1), (1.3, 1.92, .07)), ((.42, 1.84, .1), (1.3, 1.92, -.07))):
        m.pipe(W(*a), W(*b), .01*k, .01*k, dark, n=5, mat=1)
    part([(-.06, 2.3, 0, .2, .05), (-.16, 2.1, 0, .29, .08), (-.32, 1.8, 0, .34, .09), (-.5, 1.52, 0, .39, .06), (-.66, 1.3, 0, .42, .03)], dark, 20)          # cloak over the croup
    for v in (-.28, -.14, 0, .14, .28):
        part([(-.14, 2.18, v*.6, .02, .03), (-.4, 1.85, v, .035, .05), (-.62, 1.52, v*1.15, .035, .045), (-.72, 1.3, v*1.25, .01, .02)], man, 8)
    m.ball(W(.08, 2.54, 0), (0, 1, 0), .125*k, .1*k, .1*k, man, st=10, sl=14, mat=1)
    part([(.13, 2.52, 0, .07, .06), (.17, 2.42, 0, .06, .06), (.18, 2.3, 0, .02, .025)], dark, 10)      # beard
    part([(.08, 2.55, 0, .118, .118), (.08, 2.63, 0, .1, .105), (.08, 2.7, 0, .02, .02)], dark, 14)     # helmet with the head of a goat
    part([(.06, 2.69, 0, .03, .04), (.13, 2.76, 0, .032, .036), (.23, 2.72, 0, .015, .018)], dark, 8)
    for v in (-.025, .025):
        part([(.08, 2.76, v, .014, .014), (.0, 2.86, v*2, .012, .012), (-.09, 2.84, v*3, .004, .004)], dark, 6)
    m.pipe(W(.12, 1.66, .3), W(-.62, 1.06, .44), .03*k, .016*k, dark, n=8, mat=1)     # sabre
    m.pipe(W(.12, 1.66, .3), W(.26, 1.8, .27), .02*k, .02*k, man, n=8, mat=1)


def court():
    """The horseman on his travertine pedestal, floodlights, bollard blocks and planters towards the car park."""
    x, z = STATUE
    m = Part(x, z)
    rng = random.Random(4)
    lo = min(level(x+a, z+b) for a in (-3, 0, 3) for b in (-2, 0, 2))
    y = max(level(x+a, z+b) for a in (-3, 0, 3) for b in (-2, 0, 2))+.07
    m.light += 1
    for sx, sz, a, b in ((6., 4.6, -.6, .17), (4.9, 3.5, .17, .34)):
        m.block(x, y+a, z, sx, b-a, sz, TRAVERTINE_D)
    n = 9
    for k in range(n):                                       # courses of banded travertine
        m.block(x, y+.34+k*.6, z, 3.7, .6, 2.35, shade((214, 176, 138), rng.uniform(.93, 1.06)))
    T = y+.34+n*.6
    m.block(x, T, z, 3.9, .1, 2.55, BRONZE_D, mat=1)
    horseman(m, x, T+.1, z, 1.75)
    for side in (-1, 1):                                     # riders under pines, dark relief on both long faces
        w = Wall(m, (x-1.85, z+side*1.175), (x+1.85, z+side*1.175), (x, z+side*3))
        w.prism([(.3, y+1.), (3.4, y+1.), (3.35, y+1.35), (2., y+1.2), (.9, y+1.25), (.3, y+1.6)], 0, .1, BRONZE_D, mat=1)
        for u in (.55, 1., 1.45):
            w.prism([(u, y+1.3), (u+.42, y+1.3), (u+.36, y+2.3), (u+.06, y+2.3)], 0, .13, BRONZE, mat=1)
            m.ball(w.at(u+.21, y+2.47, .08), (0, 1, 0), .16, .13, .1, BRONZE, st=5, sl=7, mat=1)
            w.bar(u+.3, u+.34, y+2.2, y+3.25, .02, .07, BRONZE_D, mat=1)
        w.prism([(1.75, y+1.75), (2.7, y+1.9), (3.15, y+2.45), (2.95, y+2.6), (2.5, y+2.3), (1.7, y+2.25)], 0, .15, BRONZE, mat=1)
        for u in (2.05, 2.75):
            w.prism([(u, y+1.3), (u+.1, y+1.3), (u+.3, y+1.95), (u+.08, y+1.95)], 0, .12, BRONZE_D, mat=1)
        w.prism([(.35, y+3.), (1.9, y+2.9), (2.2, y+3.1), (1.5, y+3.32), (.6, y+3.28)], 0, .12, BRONZE_D, mat=1)
        w.bar(2.62, 2.67, y+2.3, y+3.8, .02, .07, BRONZE_D, mat=1)
        w.prism([(2.67, y+3.5), (3.05, y+3.5), (3.05, y+3.78), (2.67, y+3.78)], .02, .06, BRONZE_D, mat=1)
    for a in (-2.6, 0, 2.6):
        for s in (-1, 1):
            px, pz = x+a, z+s*2.05
            m.block(px, y+.17, pz, .34, .22, .2, (50, 52, 54), mat=1)
            m.block(px, y+.26, pz-s*.08, .28, .16, .08, (255, 240, 205), mat=2, light=m.light)
    line = [(797., -232.), (797.6, -205.)]
    for k in range(11):                                      # concrete blocks along the car park, every third one planted
        px, pz = np.array(line[0])+(np.subtract(line[1], line[0]))*k/10
        g = level(px, pz)
        if k % 3 == 1:
            planter(m, px, pz, math.pi/2, rng)
        else:
            m.block(px, g-.2, pz, .5, .68, 1.2, (206, 204, 196))
            m.block(px, g+.48, pz, .42, .04, 1.12, (190, 188, 180))
    for px, pz in ((762., -231.), (790., -212.)):
        street_lamp(m, px, pz, level(px, pz), .8)
    m.write("osm_square_skenderbeg_court", [(752., -238.), (799., -238.), (799., -204.), (752., -204.)], "Плоштад Скендербег")


if __name__ == "__main__":
    river.BUILD = {f.__name__: f for f in (podium, terrace, shops, court)}
    river.main()
