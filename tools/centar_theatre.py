"""The Museum of the Macedonian Struggle and the National Theatre on the left bank, modelled from photographs.

    python tools/centar_theatre.py [struggle] [theatre] [--world data/cache/world]
"""
import math
import random

import numpy as np
import shapely as sh

import centar_river as river
from centar_buildings import ring
from centar_facade import Building, Wall
from centar_gtc import plate
from centar_ministries import dentils
from centar_ristic import Curve

CREAM, TAUPE, IVORY, BRONZE = (236, 228, 208), (176, 160, 138), (246, 240, 224), (66, 48, 38)
IRON, STEP, LEAD, GRAVEL = (42, 40, 42), (176, 176, 178), (96, 100, 98), (176, 170, 158)


def iron(w, u, v, half, d):
    """Little french balcony of wrought iron."""
    for y in v, v+.75:
        w.bar(u-half, u+half, y, y+.05, d, d+.06, IRON, mat=1)
    n = max(2, round(half*2/.2))
    for k in range(n+1):
        x = u-half+2*half*k/n
        w.bar(x-.018, x+.018, v, v+.75, d+.01, d+.045, IRON, ends=False, mat=1)


def lancets(w, us, v, base=0.):
    """A row of small arched windows with sills, keystones and iron fronts."""
    hs = [(u, v, 1.05, 2.1, True) for u in us]
    for h in hs:
        w.window(h, .35, d=base, cols=2, rows=(.62,), frame=BRONZE)
        w.archivolt(h, IVORY, .16, .1, base=base)
        w.bar(h[0]-.72, h[0]+.72, v-.2, v, base, base+.22, IVORY)
        iron(w, h[0], v, .6, base+.08)
    return hs


# ---------------------------------------------------------------------------------------------- Museum of the Macedonian Struggle
BELT, EAVES = 9.1, 13.7                                     # string course under the top windows, foot of the main cornice


def crown(w, base=0., u0=None, u1=None):
    w.cornice(EAVES, [(.35, .12), (.3, .32), (.2, .5), (.35, .95), (.3, 1.1)], IVORY, u0=u0, u1=u1, back=base)
    w.bar(u0 or 0, w.L if u1 is None else u1, EAVES+1.5, EAVES+2.05, -.3, .55, CREAM)


def belt(w, u0=None, u1=None):
    w.cornice(BELT-.35, [(.2, .1), (.22, .26), (.16, .42)], IVORY, u0=u0, u1=u1)


def bays(w, u0, u1, kinds, tops):
    """Wall of tall arches, blind with three strips or open with two windows; small windows in groups over the belt."""
    s = (u1-u0)/len(kinds)
    arches = [(u0+(k+.5)*s, .7, s-.85, 7.5, True) for k in range(len(kinds))]
    w.wall(-1.2, BELT, arches, CREAM, u0=u0, u1=u1, depth=.3)
    w.bar(u0, u1, -1.2, .62, 0, .16, IVORY)
    for h, kind in zip(arches, kinds):
        c, _, a, _, _ = h
        w.archivolt(h, IVORY, .24, .12, key=False)
        for e in -1, 1:                                      # flat piers with capitals carry the arches
            x = c+e*(a/2+.12)
            w.bar(x-.16, x+.16, .62, 6.1, 0, .12, IVORY)
            w.bar(x-.24, x+.24, 6., 6.32, 0, .22, IVORY)
        inner = [(c, .95, 1.5, 3., False), (c, 5., 1.3, 2.3, True)] if kind else []
        w.wall(.7, 8.35, inner, TAUPE, u0=c-a/2-.05, u1=c+a/2+.05, d=-.3, depth=.3)
        if kind:
            w.window(inner[0], .3, d=-.3, cols=2, rows=(.62,), frame=BRONZE)
            w.surround(inner[0], IVORY, .17, .09, base=-.3)
            w.window(inner[1], .3, d=-.3, cols=2, rows=(.62,), frame=BRONZE)
            w.archivolt(inner[1], IVORY, .15, .09, base=-.3)
            iron(w, c, 5., .72, -.2)
        else:
            for k, top in (-1, 6.9), (0, 7.5), (1, 6.9):     # three slim strips with round heads
                x, r = c+k*a*.27, .17
                w.bar(x-r, x+r, .72, top, -.3, -.12, CREAM)
                w.prism([(x+r*math.cos(b), top+r*math.sin(b)) for b in np.linspace(0, math.pi, 7)], -.3, -.12, CREAM)
    hs = [h for c in tops for h in lancets(w, [u0+(u1-u0)*c+e*1.75 for e in (-1, 0, 1)], 10.15)]
    w.wall(BELT, EAVES, hs, CREAM, u0=u0, u1=u1)
    belt(w, u0, u1)
    crown(w, u0=u0, u1=u1)


def bow(m, w, c, half, deep, lettering):
    """The middle: flat shoulders and a front that swells out in a shallow bow, on the street over an open porch."""
    out = w.n
    t = w.t
    base = w.a+t*c
    curve = Curve(m, [base+t*x+out*deep*(math.cos(math.pi*x/half)+1)/2 for x in np.linspace(-half, half, 25)], base+out*50)
    b = curve
    if (np.array(b.at(b.L, 0)[::2])-base) @ t < 0:
        raise ValueError("curve runs backwards")
    porch = 5.2 if lettering else 0.
    hs = []
    for v, k in ((5.95 if lettering else 5.2, 0), (10.15, 1)):
        for g in ((.17,), (.5-.105, .5, .5+.105), (.83,)):
            hs += lancets(b, [b.L*x for x in g], v)
    low = [] if lettering else [(b.L*x, .3, 1.5, 3.4, False) for x in (.17, .39, .5, .61, .83)]
    a0, a1 = b.L*.13, b.L*.87
    if lettering:
        b.wall(porch, EAVES, hs, CREAM)
        for u0, u1 in (0, a0), (a1, b.L):
            b.wall(-1.2, porch, [], CREAM, u0=u0, u1=u1)
        b.cornice(porch-.12, [(.18, .16), (.14, .28)], IVORY)
        b.text("МУЗЕЈ НА МАКЕДОНСКАТА БОРБА", b.L/2, 5.02+.55-.13, .34, .0, .16, BRONZE)
    else:
        b.wall(-1.2, EAVES, hs+low, CREAM)
        for h in low:
            b.window(h, .35, cols=2, rows=(.7,), frame=BRONZE)
            b.surround(h, IVORY, .2, .1, hood="flat")
    belt(b)
    crown(b)
    top = [b.at(u, 0)[::2] for u in np.linspace(0, b.L, 30)]
    plate(m, sh.Polygon(top), EAVES+1.4, EAVES+1.5, GRAVEL)
    if not lettering:
        return sh.Polygon(top), None
    # the porch: steps, two columns, a wall of bronze doors
    p = lambda x, d: tuple(w.a+t*(c+x)+out*d)
    x0 = half-(np.array(b.at(a0, 0)[::2])-base) @ -t
    x0 = abs((np.array(b.at(a0, 0)[::2])-base) @ t)
    front = [b.at(u, 0)[::2] for u in np.linspace(a0, a1, 20)]
    room = sh.Polygon([*front, p(x0, -3.6), p(-x0, -3.6)])
    plate(m, room, -.6, .62, STEP)
    for k in range(1, 4):                                    # steps follow the bow
        ledge = room.buffer(.34*k, join_style="mitre")-sh.Polygon(ring(172180530))-room
        for g in sh.get_parts(ledge).tolist():
            if g.area > .5:
                plate(m, g, -.9, .62-.155*k, STEP)
    plate(m, room, porch-.25, porch-.1, CREAM)
    back = Wall(m, p(-x0, -3.6), p(x0, -3.6), p(0, 0))
    doors = [((k+.5)*back.L/7, .62, back.L/7-.35, 3.7, False) for k in range(7)]
    back.wall(.62, porch, doors, CREAM, depth=.2)
    for h in doors:
        back.quad(h[0]-h[2]/2, h[0]+h[2]/2, .62, 4.32, -.2, (46, 40, 38), mat=2, light=m.pane())
        for x in np.linspace(h[0]-h[2]/2, h[0]+h[2]/2, 5):
            back.bar(x-.035, x+.035, .62, 4.32, -.2, -.1, BRONZE, ends=False, mat=1)
        for v in np.arange(.62, 4.4, .53):
            back.bar(h[0]-h[2]/2, h[0]+h[2]/2, v, v+.05, -.2, -.1, BRONZE, ends=False, mat=1)
    for e in -1, 1:
        side = Wall(m, p(e*x0, -3.6), p(e*x0, .2), p(0, -1))
        side.wall(.62, porch, [], CREAM)
        x, z = p(e*x0*.38, deep*.82-.5)
        m.block(x, .62, z, 1.05, .35, 1.05, IVORY, yaw=math.atan2(t[1], t[0]))
        m.turned(x, z, [(.46, .97), (.46, 1.1), (.38, 1.2), (.36, 1.3), (.32, porch-.75), (.4, porch-.7), (.4, porch-.6), (.52, porch-.35)], IVORY, n=20, cap_bot=False)
        m.block(x, porch-.38, z, 1.1, .26, 1.1, IVORY, yaw=math.atan2(t[1], t[0]))
        x, z = p(e*x0*.38, deep+1.9)                         # the little cherry-wood cannons before it
        m.block(x, -.7, z, .9, 1.1, .9, IVORY, yaw=math.atan2(t[1], t[0]))
        a, o = np.array(p(e*x0*.38, deep+1.5)), np.array(p(e*x0*.38, deep+2.5))
        m.pipe((a[0], .6, a[1]), (o[0], 1.05, o[1]), .17, .14, (84, 78, 74), n=10, mat=1)
    return sh.Polygon(top), room


def struggle():
    """Three storeys of cream stone with blind arches, bowed middles on both long sides and a low leaden dome."""
    r = [np.array(p) for p in ring(172180530)][:4]
    m = Building(ring(172180530))
    mid = np.mean(r, 0)
    half, deep, flat = 10., 2., 3.6
    shell, porch = sh.Polygon(r), None
    for a, b, street in ((r[1], r[2], False), (r[3], r[0], True)):
        w = Wall(m, a, b, (a+b)/2+((a+b)/2-mid))
        c = w.L/2
        s0, s1 = c-half-flat, c+half+flat
        bays(w, 0, s0, (1, 1, 0, 0, 0, 1, 1), (.17, .5, .83))
        bays(w, s1, w.L, (1, 1, 0, 0, 0, 1, 1), (.17, .5, .83))
        for u0, u1 in (s0, c-half), (c+half, s1):            # shoulders with round windows and one pair above
            u = (u0+u1)/2
            hs = lancets(w, [u-.75, u+.75], 10.15)
            w.wall(-1.2, EAVES, hs, CREAM, u0=u0, u1=u1)
            w.bar(u0, u1, -1.2, .62, 0, .16, IVORY)
            for v in 2.4, 7.:
                w.prism([(u+.42*math.cos(q), v+.42*math.sin(q)) for q in np.linspace(0, math.tau, 17)[:-1]], 0, .05, IVORY)
                w.prism([(u+.3*math.cos(q), v+.3*math.sin(q)) for q in np.linspace(0, math.tau, 17)[:-1]], 0, .08, (70, 34, 30), mat=2, light=m.pane())
            belt(w, u0, u1)
            crown(w, u0=u0, u1=u1)
            for x in (u0+.3, u1-.3):
                w.bar(x-.3, x+.3, .62, EAVES, 0, .14, IVORY)
        top, room = bow(m, w, c, half, deep, street)
        shell = shell | top.buffer(.05)
        porch = room if room is not None else porch
    for a, b in ((r[0], r[1]), (r[2], r[3])):
        w = Wall(m, a, b, (a+b)/2+((a+b)/2-mid))
        bays(w, 0, w.L, (0, 0, 1, 1, 0, 0), (.17, .5, .83))
    plate(m, sh.Polygon(r), EAVES+1.4, EAVES+1.5, GRAVEL)
    x, z = mid                                               # the dome over the rotunda
    y, R, high = EAVES+1.5, 9.4, 4.1
    m.turned(x, z, [(R+.7, y), (R+.7, y+.55), (R+.35, y+.6), (R+.35, y+1.5), (R+.8, y+1.6), (R+.8, y+1.85), (R, y+1.95)], CREAM, n=48, cap_top=False, cap_bot=False)
    prof = [(R*math.cos(a), y+1.95+high*math.sin(a)) for a in np.linspace(0, math.pi/2*.95, 9)]
    m.turned(x, z, prof, LEAD, n=48, cap_bot=False)
    for k in range(24):
        q = math.tau*k/24
        for (r0, v0), (r1, v1) in zip(prof, prof[1:]):
            m.pipe((x+r0*math.cos(q), v0, z+r0*math.sin(q)), (x+r1*math.cos(q), v1, z+r1*math.sin(q)), .07, .06, (78, 82, 80), n=4, cap0=False, cap1=False)
    m.turned(x, z, [(.8, y+1.9+high), (.75, y+2.5+high), (.3, y+2.8+high), (.08, y+3.1+high), (.04, y+5.6+high)], (78, 82, 80), n=12)
    walls = max(sh.get_parts((shell-porch).buffer(-.2).buffer(.2, join_style="mitre")).tolist(), key=lambda p: p.area)
    m.write("osm_172180530_Struggle_Museum", "Музеј на македонската борба", noSkirt=True,
            walls=[[round(float(v), 2) for v in p] for p in list(walls.exterior.simplify(.05).coords)[:-1]])


# ---------------------------------------------------------------------------------------------- National Theatre
STONE, BAND, GOLD, ROOF, PLINTH = (206, 194, 152), (244, 238, 222), (196, 154, 62), (88, 80, 76), (150, 104, 78)
SASH, DOOR = (84, 70, 56), (112, 34, 30)
LIFT, WIDE, LONG = .35, 30.1, 65.4                          # floor over the mean ground, front, depth


def strip(w, u, feet, top, width=1.3, tall=2.):
    """Windows over one another in a pale strip with gilt medallions; returns their holes."""
    hs = [(u, v, width, tall, False) for v in feet]
    x = width/2
    for e in -1, 1:
        w.bar(u+e*(x+.14)-.14, u+e*(x+.14)+.14, .9, top, 0, .13, BAND)
    ends = [*feet, top+.2]
    for h, up in zip(hs, ends[1:]):
        w.window(h, .28, cols=2, rows=(.6,), frame=SASH)
        w.bar(u-x-.4, u+x+.4, h[1]-.2, h[1], 0, .26, BAND)
        a, b = h[1]+tall, up-.2
        if b-a > .5:
            w.bar(u-x, u+x, a, b, 0, .05, BAND)
            if b-a > .85:
                c = (a+b)/2
                w.bar(u-.24, u+.24, c-.36, c+.36, .05, .1, GOLD)
                w.bar(u-.14, u+.14, c-.22, c+.22, .1, .15, BAND)
    w.prism([(u-x-.45, top), (u+x+.45, top), (u, top+.55)], 0, .22, BAND)
    return hs


def stone(w, v0, v1, us, feet, u0=0., u1=None, extra=(), **kw):
    """Coursed khaki stone with strips of windows."""
    u1 = w.L if u1 is None else u1
    hs = [h for u in us for h in strip(w, u, feet, min(v1-.35, feet[-1]+2.9), **kw)]
    w.wall(v0, v1, [*hs, *extra], STONE, u0=u0, u1=u1, depth=.3)
    clear = [(u, .9, kw.get("width", 1.3)+.56, v1, False) for u in us]+list(extra)
    w.rustic(max(v0, .9), v1, clear, STONE, course=.52, d=.06, u0=u0, u1=u1)
    if v0 < 0:
        w.bar(u0, u1, v0, .9, 0, .14, PLINTH)


def eaves(w, v, rail=False, big=1.):
    """White cornice over gilt brackets, with a balustrade on request; returns its top."""
    w.cornice(v, [(.45, .1), (.12, .3), (.3*big, .38), (.18, .75), (.2, .9)], BAND, back=-.1)
    n = max(1, round(w.L/.9))
    for k in range(n):
        u = (k+.5)*w.L/n
        w.bar(u-.1, u+.1, v+.6, v+.6+.27*big, .38, .7, GOLD)
    t = v+.95+.3*big
    if rail:
        w.balustrade(t, 1.05, BAND, d=.3, pitch=3.2)
    return t


class Box:
    """A block of the building between u0..u1 across the front and d0..d1 behind it."""

    def __init__(self, m, at, u0, u1, d0, d1):
        self.m, self.at, self.p = m, at, (u0, u1, d0, d1)

    def side(self, name):
        u0, u1, d0, d1 = self.p
        a, b, o = {"front": ((u0, d0), (u1, d0), (0, -1)), "back": ((u0, d1), (u1, d1), (0, 1)),
                   "river": ((u0, d0), (u0, d1), (-1, 0)), "street": ((u1, d0), (u1, d1), (1, 0))}[name]
        A, B = self.at(*a), self.at(*b)
        return Wall(self.m, A, B, self.at((a[0]+b[0])/2+o[0], (a[1]+b[1])/2+o[1]))

    def ring(self, inset=0.):
        u0, u1, d0, d1 = self.p
        return [self.at(*q) for q in ((u0+inset, d0+inset), (u1-inset, d0+inset), (u1-inset, d1-inset), (u0+inset, d1-inset))]

    def lid(self, v, col=GRAVEL):
        plate(self.m, sh.Polygon(self.ring()), v-.05, v+.02, col)

    def rings(self, prof, col, cap=True):
        """Roof by (inset, height) steps."""
        for (i, v), (j, w) in zip(prof, prof[1:]):
            P, Q = self.ring(i), self.ring(j)
            c = np.mean(P, 0)
            for k in range(4):
                a, b, c2, d = P[k], P[(k+1) % 4], Q[(k+1) % 4], Q[k]
                o = np.add(a, b)/2-c
                self.m.face([(a[0], v, a[1]), (b[0], v, b[1]), (c2[0], w, c2[1]), (d[0], w, d[1])], col, (o[0], abs(j-i)*12+.01, o[1]))
        if cap:
            plate(self.m, sh.Polygon(self.ring(prof[-1][0])), prof[-1][1]-.1, prof[-1][1], col)


def eye(w, u, v, r, d0, d1, wide=1.):
    """Round dormer in the roof."""
    a = np.linspace(0, math.tau, 21)[:-1]
    w.prism([(u+r*1.28*wide*math.cos(q), v+r*1.28*math.sin(q)) for q in a], d0, d1, BAND)
    w.prism([(u+r*wide*math.cos(q), v+r*math.sin(q)) for q in a], d1, d1+.04, (44, 56, 68), mat=2, light=w.m.pane())
    for x in (-r*wide*.33, r*wide*.33):
        w.bar(u+x-.04, u+x+.04, v-r*.92, v+r*.92, d1+.04, d1+.09, BAND, ends=False)


def cupola(b, v):
    """Curved leaden dome on a square corner tower with an oculus on each side and a lantern."""
    half = (b.p[1]-b.p[0])/2
    prof = [(.15, v), (.15, v+.35), (.35, v+.5)]+[(half-(half-.45)*math.cos(q)**.8, v+.5+4.3*math.sin(q)) for q in np.linspace(.12, 1.33, 9)]
    b.rings(prof, ROOF)
    x, z = np.mean(b.ring(), 0)
    top = prof[-1][1]
    b.m.turned(x, z, [(1.35, top-.1), (1.35, top+.25), (.95, top+.3), (.95, top+.95), (1.2, top+1.), (1.2, top+1.15)], BAND, n=8, smooth=False)
    b.m.turned(x, z, [(1.05, top+1.15), (.95, top+1.6), (.5, top+2.), (.12, top+2.3), (.2, top+2.5), (.05, top+2.7), (.03, top+3.7)], ROOF, n=12)
    for name in ("front", "back", "river", "street"):
        w = b.side(name)
        c = w.L/2
        w.bar(c-1.05, c+1.05, v+.3, v+1.75, -1.5, .1, BAND)
        w.prism([(c-1.3, v+1.75), (c+1.3, v+1.75), (c, v+2.55)], -1.8, .28, BAND)
        eye(w, c, v+1.05, .42, .1, .16)


def portico(m, w, c, half, deep, low, columns=4):
    """Columns before the doors, a balcony on top and steps in front."""
    v = 5.1
    x0, x1 = c-half, c+half
    w.bar(x0-.3, x1+.3, low-.6, 0, 0, deep+.55, (196, 186, 170))
    n = max(1, math.ceil(-low/.17))
    for k in range(1, n):
        w.bar(x0-.3-.32*k, x1+.3+.32*k, low-.6, low*k/n, 0, deep+.55+.32*k, (196, 186, 170))
    for k in range(columns):
        u = x0+.45+(2*half-.9)*k/(columns-1)
        w.column(u, 0, v-.5, .36, BAND, d=deep-.1, n=18)
    w.bar(x0-.1, x1+.1, v-.5, v+.05, 0, deep+.3, BAND)
    w.bar(x0-.3, x1+.3, v+.05, v+.3, 0, deep+.55, BAND)
    for k in range(int(2*half/.8)):
        w.bar(x0+.3+k*.8, x0+.5+k*.8, v-.12, v+.05, deep+.3, deep+.5, GOLD)
    w.balustrade(v+.3, 1., BAND, d=deep+.2, u0=x0-.1, u1=x1+.1, pitch=2.6)
    for x, o in (x0+.1, -1), (x1-.1, 1):
        s = Wall(m, w.at(x, 0, .3)[::2], w.at(x, 0, deep)[::2], w.at(x+o, 0, 1)[::2])
        s.balustrade(v+.3, 1., BAND, pitch=2.6)


def theatre():
    """The rebuilt theatre of 1927 with its two domed towers, porches with balconies, muses on the balustrades and a high stage house."""
    from centar_museum import Model
    r = [np.array(p) for p in ring(176159881)]
    m = Model(176159881, 0., LIFT)
    U, D = (r[2]-r[1])/np.hypot(*(r[2]-r[1])), (r[0]-r[1])/np.hypot(*(r[0]-r[1]))
    at = lambda u, d: tuple(r[1]+U*u+D*d)
    ground = lambda u, d: float(river.W.th_v(*[np.array([v]) for v in at(u, d)])[0])-float(np.mean(river.W.th_v(*np.array(r).T)))-LIFT
    LOW = -2.2
    F = (1.5, 5.6, 9.6)                                      # feet of the windows
    box = lambda *p: Box(m, at, *p)
    lucky = random.Random(1927)

    def muses(w, us, v, d):
        for u in us:
            x, _, z = w.at(u, 0, d)
            river.statue(m, x, v, z, math.atan2(w.n[1], w.n[0]), (150, 146, 138), lucky, h=2.)

    # ---- front: the hall with its porch between two towers
    mid = box(5., WIDE-5., 0, 9)
    w = mid.side("front")
    c = w.L/2
    doors = [(c+e*3.1, .02, 1.9, 3.5, False) for e in (-1, 0, 1)]+[(c+e*3.1, 5.55, 1.9, 2.3, False) for e in (-1, 0, 1)]
    stone(w, LOW, 9., (2.3, w.L-2.3), F[:2], extra=doors)
    for h in doors:
        w.window(h, .3, cols=2, rows=(.35, .75) if h[1] < 1 else (), frame=(150, 122, 70) if h[1] < 1 else SASH)
        w.surround(h, BAND, .2, .1, sill=False)
        if h[1] < 1:
            w.bar(h[0]-.8, h[0]+.8, .1, 1.1, -.24, -.14, DOOR)
    portico(m, w, c, 5.6, 3., ground(15, -3))
    w.text("МАКЕДОНСКИ НАРОДЕН ТЕАТАР", c, 9.05, .36, .1, .18, BRONZE)
    t = eaves(w, 9., rail=True)
    muses(w, [c+e*s for e in (-1, 1) for s in (1.6, 4.8)], t+1.1, .3)
    for n in "river", "street":
        s = mid.side(n)
        stone(s, LOW, 9., (), F[:2], u1=1.9)
        s.cornice(9., [(.45, .1), (.12, .3), (.3, .38), (.18, .75), (.2, .9)], BAND, u0=0, u1=2., back=-.1)
        s.balustrade(t, 1.05, BAND, d=.3, u1=2.)
    mid.lid(t)
    up = box(6.4, WIDE-6.4, 3., 9)
    w = up.side("front")
    stone(w, t-.1, 12.2, (), F)
    t2 = eaves(w, 12.2, rail=True)
    up.lid(t2)
    muses(w, [w.L/2+e*s for e in (-1, 1) for s in (2.6, 7.6)], t2+1.1, .3)
    for u0 in 0., WIDE-6.8:
        b = box(u0, u0+6.8, 1.7, 8.5)
        for n in ("front", "river" if u0 == 0 else "street", "back", "street" if u0 == 0 else "river"):
            hidden = n in ("back",) or (n == "street" and u0 == 0) or (n == "river" and u0 > 0)
            w = b.side(n)
            stone(w, 9. if hidden else LOW, 15.6, () if hidden else (w.L/2 if n != "front" else (2.4 if u0 == 0 else w.L-2.4),), F)
            if not hidden:
                u = w.L/2 if n != "front" else (2.4 if u0 == 0 else w.L-2.4)
                w.bar(u-.24, u+.24, 13.1, 13.9, .05, .12, GOLD)
            top = eaves(w, 15.6)
        b.lid(top)
        cupola(b, top)

    # ---- the wings beside the auditorium, with a second porch towards the river
    for n, u0, u1 in (("river", 0., 5.), ("street", WIDE-5., WIDE)):
        b = box(u0, u1, 8.5, 34.)
        w = b.side(n)
        c = 12.
        if n == "river":
            doors = [(c+e*2.7, .02, 1.7, 3.4, False) for e in (-1, 0, 1)]+[(c+e*2.7, 5.55, 1.7, 2.3, False) for e in (-1, 0, 1)]
            us = [2.6, 5.8, 18.2, 21.2, 24.]
        else:
            doors, us = [], [2.6+k*3.35 for k in range(7)]
        stone(w, LOW, 9., us, F[:2], extra=doors)
        for h in doors:
            w.window(h, .3, cols=2, rows=(.35, .75) if h[1] < 1 else (), frame=(150, 122, 70) if h[1] < 1 else SASH)
            w.surround(h, BAND, .2, .1, sill=False)
            if h[1] < 1:
                w.bar(h[0]-.7, h[0]+.7, .1, 1.1, -.24, -.14, DOOR)
        if doors:
            portico(m, w, c, 4.9, 2.6, ground(-2.6, 20))
        t = eaves(w, 9., rail=True)
        muses(w, [2.2+k*4.2 for k in range(6)], t+1.1, .3)
        b.lid(t)
        b = box(2.6 if n == "river" else WIDE-6., 6. if n == "river" else WIDE-2.6, 8.5, 34.)
        w = b.side(n)
        us = [2.+k*3.05 for k in range(8)]
        hs = [(u, 11.2, 1.2, 1.5, False) for u in us]
        w.wall(t-.1, 13.2, hs, STONE)
        for h in hs:
            w.window(h, .28, cols=2, rows=(), frame=SASH)
            w.surround(h, BAND, .16, .1)
        eaves(w, 13.2, rail=True)
        b.lid(14.4)
    hall = box(3.6, WIDE-3.6, 6., 34.)                       # the mansard over the auditorium
    hall.rings([(0, 14.4), (.5, 15.6), (1.5, 17.2), (3.4, 18.6), (6.5, 19.3)], ROOF)
    for n, us in ("river", (8, 13, 18, 23)), ("street", (8, 13, 18, 23)), ("front", (8.3, 14.6)):
        w = hall.side(n)
        for u in us:
            eye(w, u, 15.9, .95, -2.6, -.25, wide=1.25)
    x, z = at(WIDE/2, 19)
    m.turned(x, z, [(1.3, 19.2), (1.3, 19.6), (1., 19.7), (1., 21.2), (1.3, 21.3), (1.1, 21.6), (.2, 22.5), (.04, 23.6)], BAND, n=10)

    # ---- behind: four storeys of dressing rooms and workshops, the stage house and a lower block
    G = (1.4, 4.6, 7.8, 10.9)
    b = box(0, WIDE, 34., LONG)
    for n in "river", "back", "street":
        w = b.side(n)
        u0 = 14.5 if n == "street" else 0.
        k = max(1, round((w.L-u0)/3.45))
        stone(w, LOW, 13.6, [u0+(i+.5)*(w.L-u0)/k for i in range(k)], G, u0=u0, width=1.2, tall=1.8)
        t = eaves(w, 13.6)
    b.lid(t)
    b = box(6., WIDE+.3, 34.2, 48.5)                         # stage house, flush with the street
    w = b.side("street")
    gate = (w.L/2, ground(WIDE+1, 41)+.1, 2.6, 4.9, False)
    hs = [h for u in (2.7, w.L-2.7) for h in strip(w, u, G[:3], 12.4, width=1.25, tall=1.9)]+strip(w, w.L/2, G[2:3], 12.4, width=1.25, tall=1.9)
    w.wall(LOW, 14.6, [*hs, gate], STONE)
    w.rustic(.9, 14.6, [(2.7, .9, 1.85, 13.7, False), (w.L-2.7, .9, 1.85, 13.7, False), (w.L/2, .9, 2.9, 11.4, False)], STONE, course=.52, d=.06)
    w.quad(gate[0]-1.3, gate[0]+1.3, gate[1], gate[1]+4.9, -.2, DOOR)
    w.surround(gate, BAND, .3, .16, sill=False, hood="flat")
    for v in np.arange(gate[1]+.6, gate[1]+4.6, .8):
        w.bar(gate[0]-1.25, gate[0]+1.25, v, v+.08, -.2, -.12, (80, 22, 20))
    for n in "river", "front", "back", "street":
        w = b.side(n)
        w.cornice(14.5, [(.25, .15), (.2, .4)], BAND)
        us = [w.L*k for k in (.2, .5, .8)]
        hs = [(u, 21.3, 1.3, 1.9, False) for u in us]
        w.wall(14.6 if n == "street" else 13., 24.2, hs, STONE)
        w.rustic(15., 24.2, [(u, 15., 1.9, 9.2, False) for u in us], STONE, course=.52, d=.06)
        for h in hs:
            w.window(h, .28, cols=2, rows=(.6,), frame=SASH)
            w.bar(h[0]-.9, h[0]+.9, 15.6, 21.1, 0, .12, BAND)
            w.bar(h[0]-.45, h[0]+.45, 16.2, 19.6, .12, .16, (222, 214, 190))
            w.bar(h[0]-.26, h[0]+.26, 20.1, 20.8, .12, .2, GOLD)
        top = eaves(w, 24.2)
    b.rings([(.2, top), (.4, top+1.1), (1.3, top+2.2), (3., top+2.9)], ROOF)
    for n in "river", "front", "back", "street":
        w = b.side(n)
        k = round(w.L/2.5)
        for i in range(k):
            eye(w, (i+.5)*w.L/k, top+1., .42, -1.4, -.05)
    b.m.pipe((*np.insert(np.mean(b.ring(), 0), 1, top+2.8),), (*np.insert(np.mean(b.ring(), 0), 1, top+6.5),), .06, .03, (90, 90, 92), n=6, mat=1)
    b = box(8., WIDE-3., 48.5, 56.)
    for n in "river", "back", "street":
        w = b.side(n)
        k = round(w.L/3.2)
        hs = [((i+.5)*w.L/k, 15.6, 1.2, 1.6, False) for i in range(k)]
        w.wall(14.4, 18., hs, STONE)
        for h in hs:
            w.window(h, .28, cols=2, rows=(), frame=SASH)
            w.surround(h, BAND, .16, .1)
        top = eaves(w, 18.)
    b.rings([(.2, top), (.5, top+1.), (2., top+1.7)], ROOF)
    m.write("osm_176159881_MNT", "Македонски народен театар", noSkirt=True)


BUILD = {"struggle": struggle, "theatre": theatre}


if __name__ == "__main__":
    river.BUILD = BUILD
    river.main()
