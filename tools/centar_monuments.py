"""Monuments and fountains of Centar on the game's own ground: each stands on its own footing, level with the highest
ground under it, with colliders for its steps, basin and pedestal. The old built-in copies are removed.

    python tools/centar_monuments.py [name ...] [--world data/cache/world]
"""
import math
import random

import numpy as np
import shapely as sh

import centar_river as river
import square_figures as figures
import warrior_statue
from square_figures import add_equestrian_statue, add_lion, add_phalanx_warrior
from centar_river import BROWN, GOLD, GRANITE, GRANITE_D, MARBLE, MARBLE_D, PATINA, Part, lamp, statue

BRONZE, BRONZE_D = (112, 82, 50), (70, 54, 38)
TRAVERTINE, TRAVERTINE_D = (206, 172, 140), (182, 142, 112)
WATER, LED, FLOOD = (74, 168, 186), (150, 214, 255), (255, 226, 170)
UPLIGHT, STEEL = (255, 226, 170), (168, 172, 176)


def seat(x, z, r):
    """-> (footing bottom, standing level): below the lowest and at the highest ground within r."""
    hs = [river.W.th(x + d*math.cos(a), z + d*math.sin(a)) for d in (0, r*.5, r) for a in [math.tau*k/12 for k in range(12)]]
    return min(hs) - .5, max(hs) + .03


def spot(m, x, z, r, reach=20):
    """Nearest open paving to (x, z) for something of radius r: no path, water, building or tree. Loose furniture there goes."""
    W = river.W

    def clear(px, pz):
        if footprints().intersects(sh.Point(px, pz).buffer(r+1)):
            return False
        for a in range(16):
            for d in (r, r*.5):
                q = px+d*math.cos(math.tau*a/16), pz+d*math.sin(math.tau*a/16)
                if W.surface(*q) != 0 or W.deck_h(*q) is not None:
                    return False
        for ax, az, bx, bz in W.edges_near(px, pz, r+1):    # walls
            t = min(1., max(0., ((px-ax)*(bx-ax) + (pz-az)*(bz-az)) / ((bx-ax)**2 + (bz-az)**2 or 1.)))
            if math.hypot(px-ax-(bx-ax)*t, pz-az-(bz-az)*t) < r+.6:
                return False
        if any(math.hypot(p[0]-px, p[1]-pz) < r+p[2]+.6 for p in W.points_near(px, pz, r+3) if len(p) <= 5):
            return False
        return all(math.hypot(px-q[0], pz-q[1]) > r+1 for q in m.taken)
    for d in range(0, reach*2):
        for a in range(1 if d == 0 else 6+d):
            t = math.tau*a/(6+d)
            px, pz = x+d/2*math.cos(t), z+d/2*math.sin(t)
            if clear(px, pz):
                m.taken.append((px, pz))
                m.hide.append({"ring": circle(px, pz, r+.2), "above": .1})
                m.drop.append([round(px, 2), round(pz, 2), r+.4])
                print(f"  {(x, z)} -> {(round(px, 1), round(pz, 1))}")
                return px, pz
    raise SystemExit(f"no free ground near {(x, z)}")


class Set(Part):
    """Several monuments in one asset."""

    def __init__(self, cx, cz):
        super().__init__(cx, cz)
        self.taken, self.hide, self.drop = [], [], []

    def write(self, name, ring, address):
        super().write(name, ring, address, hide=self.hide, dropPosts=self.drop)

    def replaces(self, x, z, r):
        """Remove a built-in statue."""
        self.hide.append({"ring": circle(x, z, r), "above": .1})
        self.drop.append([x, z, r])


def footprints(cache=[]):
    """Outlines of the Ultra buildings as one shapely geometry in world coordinates."""
    if not cache:
        import json
        import geo
        import square_kit as kit
        rings = []
        for f in (river.ROOT / "assets" / "buildings").glob("*/manifest.json"):
            asset = json.loads(f.read_text(encoding="utf-8"))[0]
            if asset.get("freestanding"):
                continue
            rings.append(sh.Polygon([geo.project(kit.PROJ_LAT + math.degrees(n/kit.PROJ_RAD),
                                                 kit.PROJ_LON + math.degrees(e/(kit.PROJ_RAD*math.cos(math.radians(kit.PROJ_LAT)))))
                                     for e, n in asset["site"]["ring"]]).buffer(0))
        cache.append(sh.union_all(rings))
        sh.prepare(cache[0])
    return cache[0]


def ring_solids(m, x, z, r, lo, hi, size=.45):
    n = math.ceil(math.tau * r / (size * 1.7))
    for k in range(n):
        m.solid(x + r*math.cos(math.tau*k/n), z + r*math.sin(math.tau*k/n), size, lo, hi)


def circle(x, z, r, n=20):
    return [[round(x + r*math.cos(math.tau*k/n), 2), round(z + r*math.sin(math.tau*k/n), 2)] for k in range(n)]


def jet(m, a, b, rise, w=.035, kind=0):
    """Water thrown from a to b, rise metres above the nozzle (0: it only falls); src/fountains.py moves the drops."""
    up = math.sqrt(2*9.81*rise)
    t = (up + math.sqrt(up*up + 2*9.81*(a[1]-b[1]))) / 9.81
    m.jets.append([round(float(v), 3) for v in (*a, (b[0]-a[0])/t, up, (b[2]-a[2])/t, t, w)] + [kind])


def mist(m, x, y, z, w=.55):
    m.jets.append([round(float(v), 3) for v in (x, y, z, 0, .35, 0, 1.6, w)] + [2])


def uplights(m, x, z, r, y, n=4):
    for k in range(n):
        a = math.tau*k/n + .4
        px, pz = x + r*math.cos(a), z + r*math.sin(a)
        m.turned(px, pz, [(.16, river.W.th(px, pz)-.05), (.16, river.W.th(px, pz)+.05), (.11, river.W.th(px, pz)+.06)], UPLIGHT, n=8, mat=2, light=m.light, cap_bot=False)


def plate(m, x, y, z, yaw, r, w, h):
    """Dark bronze name plate with raised lines on the face of a pedestal."""
    c, s = math.cos(yaw), math.sin(yaw)
    m.block(x+c*r, y, z+s*r, .06, h, w, BRONZE_D, yaw=yaw, mat=1)
    for k, f in enumerate((.6, .8, .5)):
        m.block(x+c*(r+.035), y+h*(.72-.25*k), z+s*(r+.035), .03, h*.09, w*f, GOLD, yaw=yaw, mat=1)


# ---------------------------------------------------------------------------------------------- Warrior on a Horse
def warrior():
    x, z, yaw = 286.65, 152.3, -.72 + math.pi/4                # horse and rim lions stand at 45 degrees to the axis of the bridge
    m = Part(x, z)
    rng = random.Random(8)
    old = figures.BRONZE, figures.BRONZE_D, figures.GOLD_REL

    def cast(a, b):
        """Colour of the figures that follow."""
        figures.BRONZE, figures.BRONZE_D, figures.GOLD_REL = a, b, a
    lo, y = seat(x, z, 14.9)
    y -= .12                                                # the lowest step dips into the highest ground
    for k in range(-math.ceil((y-lo-.4)/.17), 5):           # the lower ones come out of the paving where the square falls away
        m.turned(x, z, [(14.8-.42*k, y+.17*k), (14.8-.42*k, y+.17*k+.17)], MARBLE if k % 2 else (222, 216, 204), n=64, cap_bot=False)
    r0 = y + .85
    m.turned(x, z, [(12.55, r0), (12.65, r0+.1), (12.5, r0+.45), (12.72, r0+.56), (12.72, r0+.66), (11.6, r0+.66), (11.5, r0+.55), (11.5, r0)], MARBLE,
             n=64, cap_bot=False, cap_top=False)
    m.light = 1
    m.turned(x, z, [(11.5, r0+.42), (3.8, r0+.42)], WATER, n=64, mat=2, cap_bot=False, cap_top=False)
    w = r0 + .42
    m.light = 2
    for k in range(48):                                     # umbrella of arcs over a ring of lamps, low jets in front of the drum
        a = math.tau*k/48
        c, s = math.cos(a), math.sin(a)
        m.turned(x+6.4*c, z+6.4*s, [(.11, w-.02), (.11, w+.05), (.03, w+.06)], LED, n=8, mat=2, light=2, cap_bot=False)
        jet(m, (x+6.4*c, w+.06, z+6.4*s), (x+(10.3+.5*(k % 2))*c, w, z+(10.3+.5*(k % 2))*s), 3.1 + .4*(k % 2), .04)
        if k % 2:
            jet(m, (x+5.*c, w, z+5.*s), (x+5.3*c, w, z+5.3*s), 1.3, .04)
            mist(m, x+10.4*c, w+.15, z+10.4*s)
        mist(m, x+4.9*c, w+.25, z+4.9*s, .8)
    for k in range(4):                                      # guarding lions on the rim, drinking lions in the water
        a = yaw + k*math.pi/2
        c, s = math.cos(a), math.sin(a)
        m.block(x+13.*c, y, z+13.*s, 2.7, 1.75, 1.75, MARBLE, yaw=a)
        m.block(x+13.*c, y+1.75, z+13.*s, 2.9, .16, 1.95, MARBLE_D, yaw=a)
        cast((74, 66, 54), (46, 42, 36))
        add_lion(m, 13.*c, y+1.91, 13.*s, a, scale=1.15, seated=True)
        m.solid(x+13.8*c, z+13.8*s, 1., lo, y+4)
        c, s = math.cos(a+math.pi/4), math.sin(a+math.pi/4)
        m.block(x+8.4*c, r0, z+8.4*s, 2.7, 1.0, 1.5, MARBLE, yaw=a+math.pi/4)
        for f, h, r in (7.05, .62, .62), (9.8, .4, .4):      # the scrolls at both ends of the pedestal
            m.pipe((x+f*c+.78*s, r0+h, z+f*s-.78*c), (x+f*c-.78*s, r0+h, z+f*s+.78*c), r, r, MARBLE, n=16)
            m.pipe((x+f*c+.84*s, r0+h, z+f*s-.84*c), (x+f*c-.84*s, r0+h, z+f*s+.84*c), r*.45, r*.45, MARBLE_D, n=12)
        cast((146, 156, 154), (112, 122, 120))
        add_lion(m, 8.4*c, r0+1., 8.4*s, a+math.pi*1.25, scale=1.18, seated=False)      # it spits towards the column
        jet(m, (x+7.*c, r0+2.1, z+7.*s), (x+4.4*c, w, z+4.4*s), .25, .06)
    BRONZE, BRONZE_D = (104, 112, 100), (66, 74, 68)        # weathered green-grey, only the horseman above is brown
    cast(BRONZE, BRONZE_D)
    # bronze drum with leaf reliefs, eight Macedonian soldiers with shields and sarissas around the column foot
    m.turned(x, z, [(3.9, r0), (3.95, r0+.3), (3.75, r0+1.6), (3.95, r0+1.75), (3.95, r0+1.9), (2.5, r0+1.9)], BRONZE_D, n=40, mat=1, cap_bot=False, cap_top=False)
    for k in range(32):
        a = math.tau*k/32
        m.ball((x+3.82*math.cos(a), r0+.95, z+3.82*math.sin(a)), (0, 1, 0), .55, .13, .26, BRONZE, st=5, sl=6, mat=1)
    base = r0 + 1.9
    m.turned(x, z, [(2.75, base), (2.7, base+.3), (2.45, base+.45), (2.42, base+2.7), (2.6, base+2.85)], BRONZE_D, n=40, mat=1, cap_bot=False, cap_top=False)
    for k in range(24):                                     # folds of the bronze cloth behind the soldiers
        a = math.tau*k/24
        m.pipe((x+2.5*math.cos(a), base+.4, z+2.5*math.sin(a)), (x+2.46*math.cos(a+.12), base+2.7, z+2.46*math.sin(a+.12)), .12, .05, BRONZE_D if k % 3 else BRONZE, n=5, mat=1)
    for k in range(8):
        a = yaw + math.tau*(k+.5)/8
        add_phalanx_warrior(m, 3.3*math.cos(a), base, 3.3*math.sin(a), a, pose=k, scale=1.08)
    # the column: three white relief drums divided by two bronze garlands
    top, h, band = base + 2.85, 2.15, .55
    m.light = 3
    for d in range(3):
        b = top + d*(h+band)
        r = 2.5 - .07*d
        m.turned(x, z, [(r+.12, b), (r+.12, b+.12), (r-.03, b+.18), (r-.06, b+h-.18), (r+.1, b+h-.12), (r+.1, b+h)], MARBLE, n=44, cap_bot=False, cap_top=False)
        for k in range(15):                                 # soldiers and horsemen carved into the drum
            a = math.tau*(k+.5*d)/15
            c, s = math.cos(a), math.sin(a)
            px, pz = x+(r-.06)*c, z+(r-.06)*s
            f = rng.uniform(.92, 1.06)

            def T(u, v, w=0.):
                return px - s*u + c*w, b+.2+v*f, pz + c*u + s*w
            if k % 3 == 0:                                  # horse and rider
                m.ball(T(0, .82, .02), (-s, 0, c), .42, .2, .15, MARBLE_D, st=5, sl=8)
                m.pipe(T(.3, .9, .04), T(.55, 1.32, .06), .13, .08, MARBLE_D, n=6)
                m.ball(T(.64, 1.33, .07), (-s, -.5, c), .16, .07, .07, MARBLE_D, st=4, sl=6)
                for u in (-.32, -.22, .24, .36):
                    m.pipe(T(u, .75, .04), T(u+rng.uniform(-.1, .1), .02, .04), .06, .04, MARBLE_D, n=5)
                m.pipe(T(-.05, .95, .06), T(0, 1.42, .06), .13, .11, MARBLE, n=6)
                m.ball(T(.02, 1.58, .06), (0, 1, 0), .12, .1, .1, MARBLE, st=5, sl=7)
            else:
                lean = rng.uniform(-.1, .1)
                for u in (-.1, .12):
                    m.pipe(T(u*1.6, .02, .04), T(u*.6, .8, .04), .06, .09, MARBLE_D, n=6)
                m.pipe(T(0, .75, .04), T(lean, 1.35, .05), .15, .17, MARBLE_D, n=7)
                m.ball(T(lean*1.2, 1.56, .06), (0, 1, 0), .13, .1, .1, MARBLE, st=5, sl=7)
                if k % 3 == 1:
                    m.ball(T(.12, 1.05, .15), (c, 0, s), .05, .27, .27, MARBLE, st=4, sl=10)
                m.pipe(T(.3, .0, .06), T(.24, 1.72, .06), .025, .02, MARBLE, n=4)
        if d < 2:
            b += h
            m.turned(x, z, [(r+.02, b), (r+.06, b+.08), (r+.06, b+band-.08), (r+.02, b+band)], BRONZE_D, n=44, mat=1, cap_bot=False, cap_top=False)
            for k in range(26):
                a = math.tau*k/26
                m.ball((x+(r+.06)*math.cos(a), b+band/2, z+(r+.06)*math.sin(a)), (0, 1, 0), .21, .07, .15, BRONZE, st=4, sl=6, mat=1)
    cap = top + 3*h + 2*band
    m.light = 5
    # the plate: ribbed dish underneath, a ring of lights, plain white rim
    m.turned(x, z, [(2.4, cap), (2.7, cap+.12), (3.9, cap+.5), (5.0, cap+.72)], (188, 190, 200), n=48, cap_bot=False, cap_top=False)
    m.turned(x, z, [(5.0, cap+.72), (5.08, cap+.76), (5.08, cap+1.62), (4.9, cap+1.66), (0., cap+1.68)], MARBLE, n=48, cap_bot=False, cap_top=False)
    for k in range(28):
        a = math.tau*k/28
        c, s = math.cos(a), math.sin(a)
        m.pipe((x+2.5*c, cap+.02, z+2.5*s), (x+4.1*c, cap+.52, z+4.1*s), .12, .1, BRONZE_D, n=5, mat=1)
        m.ball((x+4.6*c, cap+.62, z+4.6*s), (0, 1, 0), .06, .1, .1, LED, st=4, sl=6, mat=2, light=5)
    for k in range(84):                                     # threads of water from the edge of the plate
        a = math.tau*k/84
        jet(m, (x+4.85*math.cos(a), cap+.66, z+4.85*math.sin(a)), (x+4.95*math.cos(a), w, z+4.95*math.sin(a)), 0, .014)
    m.light = 6
    for k in range(4):                                      # floodlights: on the plate for the horseman, in the water for the column
        a = yaw + math.pi/4 + k*math.pi/2
        c, s = math.cos(a), math.sin(a)
        m.block(x+4.45*c, cap+1.66, z+4.45*s, .3, .24, .5, (52, 54, 56), yaw=a)
        m.block(x+4.29*c, cap+1.7, z+4.29*s, .03, .16, .4, FLOOD, yaw=a, mat=2, light=6)
        m.floods += [[round(float(v), 2) for v in q] for q in ((x+4.2*c, cap+2., z+4.2*s, 14), (x+5.6*c, w+.5, z+5.6*s, 15))]
    figures.BRONZE, figures.BRONZE_D, figures.GOLD_REL = old
    c, s = math.cos(yaw), math.sin(yaw)
    turn = np.array(((c, 0, s), (0, 1, 0), (-s, 0, c)))     # forward, up, right -> the axes of the model
    for v, f, n, col in warrior_statue.mesh():
        m.add_mesh(v@turn+(0, cap+1.67, 0), f, col, mat=1, normals=n@turn)
    for part in m._pos, m._nrm, m._col, m._lgt, m._idx:     # every metal of this monument is cast bronze
        part[3], part[1] = part[1], []
    m.wishes = [(x, z, 4., 11.4, w)]                        # the water in which coins lie: inner and outer radius, surface
    ring_solids(m, x, z, 12.4, lo, r0+.7)
    ring_solids(m, x, z, 3.4, lo, base+2.5, .7)
    m.write("osm_square_warrior_fountain", circle(x, z, 15), "Воин на коњ", hide=[{"ring": circle(x, z, 15.5), "above": .12}], dropPosts=[[287.3, 151.6, 17.5]])


# ---------------------------------------------------------------------------------------------- floor fountain
def floor_fountain():
    x, z = 322.22, 118.74
    yaw = math.atan2(13.7, -15.)
    c, s = math.cos(yaw), math.sin(yaw)
    m = Part(x, z)
    m.light = 2
    at = lambda u, v: (x + c*u - s*v, z + s*u + c*v)
    y = lambda p: river.W.th(*p)
    n, k = 20, 10                                           # wet dark granite following the ground
    for i in range(n):
        for j in range(k):
            q = [at(-10.2+20.4*(i+a)/n, -5+10*(j+b)/k) for a, b in ((0, 0), (1, 0), (1, 1), (0, 1))]
            m.face([(px, y((px, pz))+.05, pz) for px, pz in q], ((104, 108, 112), (94, 98, 103), (112, 115, 118))[(i*7+j*3) % 3], (0, 1, 0))
    for a, b in (((-10.3, -5.1), (10.3, -5.1)), ((10.3, -5.1), (10.3, 5.1)), ((10.3, 5.1), (-10.3, 5.1)), ((-10.3, 5.1), (-10.3, -5.1))):
        pts = river.resample([at(*a), at(*b)], 1.)
        m.sweep(river.stations(pts, lambda px, pz: y((px, pz))), [(-.2, -.3), (.2, -.3), (.2, .07), (-.2, .07)], GRANITE)
    for i in range(11):
        for j in range(5):
            p = at(-9+1.8*i, -4+2*j)
            g = y(p) + .05
            m.turned(*p, [(.2, g), (.2, g+.02), (.05, g+.025)], LED, n=10, mat=2, light=1, cap_bot=False)
            jet(m, (p[0], g+.03, p[1]), (p[0], g, p[1]), 2.1, .035, 1)
    for side in (-1, 1):
        for i in range(6):
            p = at(-9+18*i/5, side*5.8)
            g = y(p)
            m.turned(*p, [(.3, g-.2), (.3, g+.14), (.2, g+.2)], GRANITE_D, n=12, cap_bot=False)
            m.ball((p[0], g+.46, p[1]), (0, 1, 0), .3, .3, .3, GRANITE, st=8, sl=12)
            m.solid(*p, .32, g-.2, g+.8)
    m.write("osm_square_floor_fountain", [at(-11, -6.5), at(11, -6.5), at(11, 6.5), at(-11, 6.5)], "Подна фонтана")          # (walked on as paving: centar_ground.py)


# ---------------------------------------------------------------------------------------------- statues of the square
def rider(m, x, z, yaw):
    """Bronze horseman on the oval travertine pedestal with its dark relief band (Delčev, Gruev)."""
    lo, y = seat(x, z, 3.1)
    m.light += 1
    kw = dict(n=36, scale_x=1.3, scale_z=.92, yaw=yaw, cap_bot=False)
    m.turned(x, z, [(2.45, lo), (2.45, y+.35), (2.3, y+.45), (2.2, y+.8), (1.98, y+.98)], TRAVERTINE_D, cap_top=False, **kw)
    m.turned(x, z, [(1.98, y+.98), (1.98, y+1.25)], TRAVERTINE, cap_top=False, **kw)
    m.turned(x, z, [(1.9, y+1.25), (1.9, y+2.35)], BRONZE_D, mat=1, cap_top=False, **kw)
    m.turned(x, z, [(1.98, y+2.35), (1.98, y+2.62), (2.12, y+2.7), (2.12, y+2.84), (2., y+2.9), (2., y+3.3), (1.9, y+3.4)], TRAVERTINE, **kw)
    c, s = math.cos(yaw), math.sin(yaw)
    for k in range(26):                                     # figures of the relief
        a = math.tau*k/26
        f, v = 1.9*1.3*math.cos(a), 1.9*.92*math.sin(a)
        px, pz = x+c*f-s*v, z+s*f+c*v
        m.ball((px, y+1.72, pz), (0, 1, 0), .36, .09, .09, BRONZE, st=5, sl=6, mat=1)
        m.ball((px, y+2.14, pz), (0, 1, 0), .1, .09, .09, BRONZE, st=4, sl=6, mat=1)
    add_equestrian_statue(m, x-m.cx, y+3.4, z-m.cz, yaw, scale=1.18, rearing=False, col=PATINA, col2=(58, 82, 72))
    uplights(m, x, z, 3.8, y)
    for f in (-1.6, 0, 1.6):
        m.solid(x+c*f, z+s*f, 2.1 if f == 0 else 1.7, lo, y+7)


def loft(m, rings, col):
    """Skin over a row of closed rings with the same number of points."""
    mid = [np.mean(r, 0) for r in rings]
    for a, b, ca, cb in zip(rings, rings[1:], mid, mid[1:]):
        for i in range(len(a)):
            j = (i+1) % len(a)
            m.face([tuple(a[i]), tuple(a[j]), tuple(b[j]), tuple(b[i])], col, tuple(np.mean([a[i], a[j], b[j], b[i]], 0)-(ca+cb)/2))


def throned(m, x, y, z, yaw, k, col, dark, sceptre=False):
    """A crowned ruler on a throne: pleated robe over the knees, cloak, beard, hands on the lion arms."""
    c, s = math.cos(yaw), math.sin(yaw)
    T = lambda f, u, v=0.: (x+(c*f-s*v)*k, y+u*k, z+(s*f+c*v)*k)
    B = lambda f, u, v, l, h, w, q: m.block(*T(f, u, v), l*k, h*k, w*k, q, yaw=yaw)
    B(.06, 0, 0, 1.25, .1, 1.24, dark)
    B(-.1, .1, 0, .8, .38, 1.02, dark)
    B(-.42, .1, 0, .16, 1.62, 1.02, dark)                   # back with a stepped top and two knobs
    B(-.42, 1.72, 0, .16, .14, .62, dark)
    B(.62, .1, 0, .46, .1, .8, dark)
    for v in (-.46, .46):
        m.ball(T(-.42, 1.82, v*.96), (0, 1, 0), .1*k, .08*k, .08*k, col, st=6, sl=10)
        B(-.06, .48, v, .72, .4, .12, dark)
        B(-.04, .88, v, .8, .07, .16, col)
        m.ball(T(.38, .88, v), (c, 0, s), .1*k, .09*k, .09*k, col, st=6, sl=10)
        m.ball(T(.46, .85, v), (c, 0, s), .06*k, .05*k, .05*k, col, st=5, sl=8)
        B(.33, .1, v, .12, .7, .1, col)
    N = 40
    def ring(f, u, tilt, w, t, fold):                       # tilt 0: across a level body part; pi/2: across an upright one
        out = []
        for i in range(N):
            a = math.tau*i/N
            q = 1+fold*math.cos(10*a)
            d = math.sin(a)*t*q
            out.append(np.array(T(f+d*math.sin(tilt), u+d*math.cos(tilt), math.cos(a)*w*q)))
        return out
    H = math.pi/2
    loft(m, [ring(-.12, .62, 0, .3, .16, .0), ring(.15, .64, 0, .33, .17, .02), ring(.42, .64, .1, .35, .165, .03), ring(.57, .58, .6, .36, .16, .035),
             ring(.62, .44, 1.2, .35, .15, .05), ring(.64, .3, H, .35, .15, .06), ring(.67, .21, H, .4, .19, .075)], col)
    for v in (-.13, .15):
        m.ball(T(.84, .235, v), (c, 0, s), .12*k, .05*k, .06*k, col, st=5, sl=8)
    body = [(-.05, .56, .3, .2, .02), (-.05, .78, .25, .18, .02), (-.03, 1.02, .28, .19, .015), (-.02, 1.2, .33, .18, .01), (-.03, 1.32, .3, .13, 0), (-.02, 1.39, .13, .09, 0), (0, 1.48, .07, .075, 0)]
    loft(m, [ring(f, u, H, w, t, q) for f, u, w, t, q in body], col)
    cloak = [(-.1, 1.37, .2, .12), (-.12, 1.28, .39, .17), (-.15, 1.0, .43, .17), (-.17, .7, .45, .16), (-.17, .5, .46, .15)]
    loft(m, [ring(f, u, H, w, t, .02) for f, u, w, t in cloak], dark)
    m.pipe(T(.14, 1.24, -.1), T(.15, 1.24, .1), .035*k, .035*k, dark, n=8)                  # clasp
    m.pipe(T(.13, .8, 0), T(.17, 1.2, 0), .045*k, .05*k, dark, n=8)                          # band down the chest
    for v in (-1, 1):
        m.ball(T(-.02, 1.25, v*.31), (0, 1, 0), .11*k, .11*k, .1*k, col, st=6, sl=10)
        m.pipe(T(-.02, 1.25, v*.33), T(.06, .98, v*.43), .1*k, .095*k, col, n=12)
        m.pipe(T(.06, .98, v*.43), T(.36, 1.0, v*.44), .11*k, .075*k, col, n=12)            # wide sleeve
        m.ball(T(.42, 1.0, v*.44), (c, 0, s), .08*k, .04*k, .055*k, col, st=5, sl=8)
    m.ball(T(.03, 1.6), (0, 1, 0), .15*k, .115*k, .105*k, col, st=9, sl=14)
    m.ball(T(-.02, 1.58), (0, 1, 0), .16*k, .12*k, .13*k, col, st=8, sl=14)                 # hair
    m.ball(T(.1, 1.47), (.45*c, -1, .45*s), .13*k, .06*k, .08*k, col, st=7, sl=10)          # beard
    m.ball(T(.148, 1.6), (0, 1, 0), .035*k, .02*k, .018*k, col, st=4, sl=6)
    for v in (-.042, .042):
        m.ball(T(.128, 1.645, v), (-s, 0, c), .03*k, .012*k, .012*k, dark, st=4, sl=6)      # brows
    hx, hy, hz = T(.015, 1.68)
    m.turned(hx, hz, [(.128*k, hy), (.14*k, hy+.1*k), (.1*k, hy+.12*k), (.02*k, hy+.15*k)], col, n=20)
    for i in range(8):
        a = yaw+math.tau*i/8
        m.block(hx+.135*k*math.cos(a), hy+.07*k, hz+.135*k*math.sin(a), .03*k, .09*k, .055*k, col, yaw=a)
    if sceptre:
        m.pipe(T(.46, .12, .47), T(.42, 1.62, .47), .022*k, .018*k, GOLD, n=8, mat=1)
        m.ball(T(.42, 1.66, .47), (0, 1, 0), .05*k, .05*k, .05*k, GOLD, st=6, sl=10, mat=1)


def statues_north():
    m = Set(348., 96.)
    rng = random.Random(4)
    for ideal in ((342.8, 85.7), (359.2, 103.6)):
        rider(m, *spot(m, *ideal, 3.2), math.pi-.78)
    m.replaces(318, 208, 2.6)
    m.replaces(330, 228, 2.6)
    # flag pole
    x, z = spot(m, 343., 103., .8)
    lo, y = seat(x, z, .8)
    m.turned(x, z, [(.75, lo), (.75, y+.3), (.6, y+.4)], MARBLE_D, n=16, cap_bot=False)
    m.pipe((x, y+.3, z), (x, y+21, z), .16, .07, STEEL, n=10, mat=1)
    m.ball((x, y+21.1, z), (0, 1, 0), .17, .17, .17, GOLD, st=5, sl=8, mat=1)
    m.flag(x, y+20.8, z, 3.2)
    m.solid(x, z, .7, lo, y+1.2)
    # Justinian I on his throne
    x, z = spot(m, 352., 45.7, 2.4)
    lo, y = seat(x, z, 2.6)
    yaw = 2.2
    m.light += 1
    m.block(x, lo, z, 4., y+.35-lo, 4., MARBLE_D, yaw=yaw)
    m.block(x, y+.35, z, 3.4, .3, 3.4, MARBLE, yaw=yaw)
    m.block(x, y+.65, z, 2.6, 3.0, 2.6, MARBLE, yaw=yaw)
    m.block(x, y+3.65, z, 2.95, .28, 2.95, MARBLE_D, yaw=yaw)
    throned(m, x, y+3.93, z, yaw, 2.1, MARBLE, MARBLE_D)
    plate(m, x, y+1.6, z, yaw, 1.31, 1.3, 1.)
    uplights(m, x, z, 3.2, y)
    m.solid(x, z, 2.1, lo, y+6)
    # the Boatmen of Thessaloniki: six bronze men at three heights on a round stone
    x, z = spot(m, 400.4, 98.4, 3.)
    lo, y = seat(x, z, 3.)
    m.light += 1
    m.turned(x, z, [(3., lo), (3., y+.5), (3.12, y+.58), (3.12, y+.72), (2.9, y+.8)], TRAVERTINE, n=36, cap_bot=False)
    m.turned(x, z, [(1.45, y+.8), (1.4, y+1.75)], TRAVERTINE_D, n=24, cap_bot=False)
    for k, (f, v, up) in enumerate(((.55, .5, 1.75), (-.55, .55, 1.75), (2.1, .1, .8), (1.2, 1.9, .8), (.9, -1.8, .8), (-1.7, -1.2, .8))):
        c, s = math.cos(-.75), math.sin(-.75)
        statue(m, x+c*f-s*v, y+up, z+s*f+c*v, -.75+rng.uniform(-.7, .7), PATINA, rng, 2.75, suit=True)
    uplights(m, x, z, 3.8, y)
    m.solid(x, z, 3., lo, y+4)
    m.write("osm_square_statues_north", [(320, 40), (406, 40), (406, 118), (320, 118)], "Споменици кај Камен мост")


def pillar_statue(m, x, z, yaw, r, h, stone, trim, figure, height, rng):
    lo, y = seat(x, z, r+.6)
    m.light += 1
    m.turned(x, z, [(r+.55, lo), (r+.55, y+.25), (r+.2, y+.32)], trim, n=28, cap_bot=False)
    m.turned(x, z, [(r, y+.3), (r*.96, y+h-.35), (r*1.1, y+h-.25), (r*1.1, y+h)], stone, n=28, cap_bot=False)
    plate(m, x, y+h*.45, z, yaw, r-.02, r*.9, h*.32)
    statue(m, x, y+h, z, yaw, figure, rng, height, suit=True)
    uplights(m, x, z, r+1.3, y)
    m.solid(x, z, r+.5, lo, y+h+height)


def statues_south():
    m = Set(262., 172.)
    # Tsar Samuil: white marble, enthroned with sceptre, on a tall stepped pedestal
    x, z = spot(m, 268.2, 211.9, 2.6)
    yaw = math.atan2(152.3-z, 286.65-x)
    c, s = math.cos(yaw), math.sin(yaw)
    lo, y = seat(x, z, 2.9)
    m.light += 1
    m.block(x, lo, z, 4.6, y+.4-lo, 4.6, MARBLE_D, yaw=yaw)
    m.block(x, y+.4, z, 3.8, .35, 3.8, MARBLE, yaw=yaw)
    m.block(x, y+.75, z, 2.9, 3.1, 2.9, MARBLE, yaw=yaw)
    m.block(x, y+3.85, z, 3.3, .3, 3.3, MARBLE_D, yaw=yaw)
    for q in range(4):                                      # corner pilasters
        a = yaw + math.pi/4 + q*math.pi/2
        m.block(x+1.95*math.cos(a), y+.75, z+1.95*math.sin(a), .42, 3.1, .42, MARBLE_D, yaw=yaw)
    throned(m, x, y+4.15, z, yaw, 2.6, MARBLE, MARBLE_D, sceptre=True)
    plate(m, x, y+1.7, z, yaw, 1.46, 1.5, 1.2)
    uplights(m, x, z, 3.7, y)
    m.solid(x, z, 2.4, lo, y+8)
    rng = random.Random(11)                                 # Čento, white marble on red travertine; Čupovski, bronze
    x, z = spot(m, 215.7, 175., 1.5)
    pillar_statue(m, x, z, math.atan2(152.3-z, 286.65-x), 1.15, 3.3, TRAVERTINE, TRAVERTINE_D, MARBLE, 3.6, rng)
    x, z = spot(m, 247.2, 131.4, 1.5)
    pillar_statue(m, x, z, math.atan2(152.3-z, 286.65-x), .95, 2.7, MARBLE, MARBLE_D, BROWN, 3., rng)
    for x, z in (250., 222.), (216., 172.), (236., 198.):   # the game's own stand-ins, none of which is on the real square
        m.hide.append({"ring": circle(x, z, 2.), "above": .1})
        m.drop.append([x, z, .4])
    m.write("osm_square_statues_south", [(212, 124), (276, 124), (276, 218), (212, 218)], "Споменици на плоштадот")


# ---------------------------------------------------------------------------------------------- north square
def basin(m, x, z, r, y, lo):
    """Round travertine basin with rounded blocks, two steps and water. -> water level"""
    m.turned(x, z, [(r+.9, lo), (r+.9, y+.12), (r+.35, y+.14)], TRAVERTINE_D, n=48, cap_bot=False, cap_top=False)
    m.turned(x, z, [(r+.35, y+.1), (r+.42, y+.3), (r+.3, y+.72), (r+.42, y+.8), (r+.42, y+.95), (r-.25, y+.95), (r-.3, y+.85), (r-.3, y+.2)], (222, 196, 156),
             n=48, cap_bot=False, cap_top=False)
    n = round(r*4)
    for k in range(n):
        a = math.tau*k/n
        m.block(x+(r+.36)*math.cos(a), y+.24, z+(r+.36)*math.sin(a), .12, .44, .05, TRAVERTINE_D, yaw=a)
    m.turned(x, z, [(r-.28, y+.72), (.5, y+.72)], WATER, n=48, mat=2, light=m.light, cap_bot=False, cap_top=False)
    ring_solids(m, x, z, r+.05, lo, y+1.)
    return y + .72


def bowl(m, x, z, y, r, low, col=(214, 186, 146)):
    """Raised basin that spills over into the water at height low."""
    m.turned(x, z, [(r*.3, y), (r*.62, y+r*.13), (r*.92, y+r*.33), (r, y+r*.36), (r, y+r*.48), (r*.9, y+r*.48), (r*.8, y+r*.4)], col, n=40, cap_bot=False, cap_top=False)
    m.turned(x, z, [(r*.86, y+r*.43), (.1, y+r*.43)], WATER, n=32, mat=2, light=m.light, cap_bot=False, cap_top=False)
    for k in range(round(r*7)):                             # overflow
        a = math.tau*k/round(r*7)
        c, s = math.cos(a), math.sin(a)
        jet(m, (x+r*c, y+r*.48, z+r*s), (x+(r+.5)*c, low, z+(r+.5)*s), 0, .03)
    return y + r*.45


def seated_mother(m, x, y, z, yaw, k=1.55):
    """Olympias seated with the child: robe, bent knees, veil, baby on the lap."""
    c, s = math.cos(yaw), math.sin(yaw)
    T = lambda f, u, v=0.: (x+(c*f-s*v)*k, y+u*k, z+(s*f+c*v)*k)
    m.block(x, y, z, .7*k, .42*k, .8*k, TRAVERTINE_D, yaw=yaw)
    kw = dict(mat=1)
    for v in (-.13, .15):
        m.pipe(T(0, .52, v*.8), T(.45, .56, v), .13*k, .11*k, BRONZE_D, n=8, **kw)
        m.pipe(T(.45, .56, v), T(.5, .04, v*1.1), .115*k, .09*k, BRONZE_D, n=8, **kw)
        m.ball(T(.58, .04, v*1.1), (c, 0, s), .12*k, .04*k, .05*k, BRONZE_D, st=4, sl=6, **kw)
    m.ball(T(.25, .5), (c, 0, s), .34*k, .16*k, .25*k, BRONZE_D, st=6, sl=10, **kw)
    m.pipe(T(-.05, .5), T(.02, 1.02), .2*k, .19*k, BRONZE_D, n=10, **kw)
    m.ball(T(.02, 1.06), (-s, 0, c), .24*k, .1*k, .11*k, BRONZE_D, st=5, sl=8, **kw)
    m.ball(T(.1, 1.32), (0, 1, 0), .13*k, .1*k, .095*k, BRONZE_D, st=6, sl=9, **kw)
    m.ball(T(.02, 1.3), (0, 1, 0), .16*k, .11*k, .12*k, BRONZE, st=6, sl=9, **kw)
    for v in (-1, 1):
        m.pipe(T(.03, 1.04, v*.22), T(.12, .76, v*.27), .065*k, .055*k, BRONZE_D, n=6, **kw)
        m.pipe(T(.12, .76, v*.27), T(.34, .76, v*.05), .055*k, .04*k, BRONZE_D, n=6, **kw)
    m.ball(T(.28, .8, .02), (-s, .3, c), .19*k, .08*k, .08*k, BRONZE, st=5, sl=8, **kw)
    m.ball(T(.3, .9, .2), (0, 1, 0), .075*k, .065*k, .065*k, BRONZE, st=5, sl=7, **kw)


def philip():
    m = Set(530., -92.)
    rng = random.Random(21)
    m.replaces(382.4, 199, 2.8)
    # fountain of the mothers
    x, z = spot(m, 527.7, -68., 7.6)
    lo, y = seat(x, z, 7.6)
    m.light += 1
    w = basin(m, x, z, 6.4, y, lo)
    m.turned(x, z, [(4.6, w-.5), (4.6, y+1.25), (4.1, y+1.3), (4.1, y+1.6), (3.6, y+1.65)], (222, 196, 156), n=40, cap_bot=False)
    m.turned(x, z, [(1.7, y+1.6), (1.55, y+1.9), (1.45, y+2.1), (1.4, y+5.), (1.6, y+5.2)], (226, 204, 168), n=12, smooth=False, cap_bot=False)
    top = bowl(m, x, z, y+5.2, 3.6, w)
    for k in range(9):
        a = math.tau*k/9
        jet(m, (x+.2*math.cos(a), top, z+.2*math.sin(a)), (x+1.*math.cos(a), top, z+1.*math.sin(a)), 1.8)
    for k in range(4):
        a = math.tau*k/4 + .4
        seated_mother(m, x+2.7*math.cos(a), y+1.65, z+2.7*math.sin(a), a)
    # Philip II: basin, bowl, column with four figures, urn, the king with his raised fist
    x, z = spot(m, 577.1, -127.3, 6.6)
    lo, y = seat(x, z, 7.2)
    m.light += 1
    w = basin(m, x, z, 5.6, y, lo)
    m.turned(x, z, [(2.6, w-.5), (2.5, y+1.7), (1.5, y+2.), (1.2, y+3.), (1.35, y+3.3)], (222, 196, 156), n=28, cap_bot=False)
    for k in range(4):
        a = math.tau*k/4
        add_lion(m, x-m.cx+3.3*math.cos(a), w-.05, z-m.cz+3.3*math.sin(a), a, scale=.8, seated=True)
    top = bowl(m, x, z, y+3.3, 3.2, w)
    c1 = y + 4.4
    m.turned(x, z, [(1.7, c1), (1.65, c1+.5), (1.25, c1+.7), (1.15, c1+5.2), (1.5, c1+5.5)], (226, 204, 168), n=28, cap_bot=False)
    for k in range(4):
        a = math.tau*k/4 + math.pi/4
        statue(m, x+1.65*math.cos(a), c1+.6, z+1.65*math.sin(a), a, BRONZE_D, rng, 2.9)
    c2 = c1 + 5.5
    m.turned(x, z, [(1.5, c2), (1.5, c2+.25), (.9, c2+.5), (1.75, c2+1.2), (1.9, c2+1.9), (1.3, c2+2.4), (1.45, c2+2.6), (1.45, c2+2.8)], MARBLE, n=32, cap_bot=False)
    king(m, x, c2+2.8, z, math.atan2(52, -100), 7.2)
    # Saints Cyril and Methodius with the book, looking at the bridge
    x, z = spot(m, 494.4, -48.9, 2.6)
    yaw = math.atan2(-55-z, 513-x)
    c, s = math.cos(yaw), math.sin(yaw)
    lo, y = seat(x, z, 2.6)
    m.light += 1
    m.block(x, lo, z, 3.6, y+.4-lo, 5., TRAVERTINE_D, yaw=yaw)
    m.block(x, y+.4, z, 2.5, 2.7, 4., (222, 200, 164), yaw=yaw)
    m.block(x, y+3.1, z, 2.8, .25, 4.3, TRAVERTINE_D, yaw=yaw)
    plate(m, x, y+.95, z, yaw, 1.26, 3., 1.5)
    for v in (-1., 1.):
        saint(m, x-s*v, y+3.35, z+c*v, yaw-.18*v, 4.3, v)
    uplights(m, x, z, 3.6, y)
    m.solid(x+s*1.2, z-c*1.2, 1.7, lo, y+7)
    m.solid(x-s*1.2, z+c*1.2, 1.7, lo, y+7)
    for px, pz in ((500, -92), (513, -70), (526, -92), (541, -72), (549, -112), (528, -122), (562, -108), (530, -106), (486, -82), (488, -66)):
        p = river.nearest_free(px, pz, .6)
        if p:
            lamp(m, p[0], river.W.ground_y(*p), p[1], rng.random())
    m.write("osm_square_philip_ii_plaza", [(480, -138), (588, -138), (588, -40), (480, -40)], "Плоштад Филип Втори")


def saint(m, x, y, z, yaw, h, side):
    """Bearded monk in a long mantle; the outer hand carries the staff, the inner one the open book."""
    k = h / 1.8
    c, s = math.cos(yaw), math.sin(yaw)
    T = lambda f, u, v=0.: (x+(c*f-s*v)*k, y+u*k, z+(s*f+c*v)*k)
    kw = dict(mat=1)
    m.turned(x, z, [(.33*k, y), (.29*k, y+.4*k), (.23*k, y+.95*k), (.25*k, y+1.32*k), (.13*k, y+1.45*k), (.05*k, y+1.48*k)], BRONZE_D, n=14, scale_x=.8, yaw=yaw, cap_bot=False, cap_top=False, **kw)
    for v in (-.2, -.07, .07, .2):                          # folds
        m.pipe(T(.24, .02, v), T(.16, 1.0, v*.7), .045*k, .03*k, BRONZE, n=5, **kw)
    m.ball(T(.03, 1.64), (0, 1, 0), .14*k, .1*k, .09*k, BRONZE_D, st=6, sl=9, **kw)
    m.ball(T(.1, 1.48), (.2*c, 1, .2*s), .15*k, .05*k, .07*k, BRONZE_D, st=5, sl=7, **kw)
    m.turned(x, z, [(.105*k, y+1.68*k), (.11*k, y+1.84*k), (.02, y+1.88*k)], BRONZE_D, n=10, cap_bot=False, **kw)
    for v, hand in ((side, T(.26, 1.05, side*.34)), (-side, T(.32, 1.08, -side*.1))):
        elbow = T(.04, 1.02, v*.33)
        m.pipe(T(0, 1.34, v*.2), elbow, .085*k, .075*k, BRONZE_D, n=7, **kw)
        m.pipe(elbow, hand, .075*k, .045*k, BRONZE_D, n=7, **kw)
        m.ball(hand, (0, 1, 0), .05*k, .045*k, .045*k, BRONZE, st=4, sl=6, **kw)
    m.pipe(T(.28, .02, side*.35), T(.27, 1.95, side*.35), .02*k, .02*k, BRONZE, n=6, **kw)
    m.block(*T(.36, 1.02, -side*.12), .05*k, .3*k, .24*k, BRONZE, yaw=yaw+.2*side, **kw)


def king(m, x, y, z, yaw, h):
    """Philip II in cuirass and cloak, right fist raised, left hand on the sword."""
    k = h / 1.85
    c, s = math.cos(yaw), math.sin(yaw)
    T = lambda f, u, v=0.: (x+(c*f-s*v)*k, y+u*k, z+(s*f+c*v)*k)
    kw = dict(mat=1)
    m.turned(x, z, [(.32*k, y), (.3*k, y+.05*k)], BRONZE_D, n=16, cap_bot=False, **kw)
    for v, f in ((-.12, -.06), (.12, .1)):
        m.pipe(T(f, .06, v), T(f*.7+.02, .5, v), .05*k, .08*k, BRONZE, n=9, **kw)
        m.pipe(T(f*.7+.02, .5, v), T(0, .92, v*.75), .08*k, .105*k, BRONZE, n=9, **kw)
        m.ball(T(f+.05, .09, v), (c, 0, s), .13*k, .045*k, .055*k, BRONZE_D, st=5, sl=7, **kw)
    m.turned(x, z, [(.23*k, y+.68*k), (.185*k, y+.95*k), (.165*k, y+1.05*k), (.21*k, y+1.3*k), (.2*k, y+1.4*k), (.08*k, y+1.48*k)], BRONZE, n=14, scale_x=.72, yaw=yaw, cap_bot=False, cap_top=False, **kw)
    for q in range(12):                                     # leather strips of the kilt
        a = math.tau*q/12
        m.pipe(T(.13*math.cos(a), .92, .18*math.sin(a)), T(.18*math.cos(a), .66, .24*math.sin(a)), .035*k, .04*k, BRONZE_D, n=5, **kw)
    m.pipe(T(0, 1.42), T(.02, 1.56), .06*k, .055*k, BRONZE, n=8, **kw)
    m.ball(T(.03, 1.67), (0, 1, 0), .13*k, .105*k, .09*k, BRONZE, st=8, sl=12, **kw)
    m.ball(T(.07, 1.58), (0, 1, 0), .08*k, .07*k, .07*k, BRONZE_D, st=5, sl=8, **kw)
    m.ball(T(0, 1.7), (0, 1, 0), .11*k, .11*k, .1*k, BRONZE_D, st=6, sl=9, **kw)
    m.pipe(T(0, 1.38, .22), T(.05, 1.66, .4), .07*k, .06*k, BRONZE, n=8, **kw)      # raised arm
    m.pipe(T(.05, 1.66, .4), T(.1, 2.02, .34), .06*k, .045*k, BRONZE, n=8, **kw)
    m.ball(T(.1, 2.07, .34), (0, 1, 0), .065*k, .06*k, .06*k, BRONZE, st=5, sl=8, **kw)
    m.pipe(T(0, 1.38, -.22), T(-.04, 1.08, -.34), .07*k, .058*k, BRONZE, n=8, **kw)
    m.pipe(T(-.04, 1.08, -.34), T(.14, .92, -.24), .055*k, .04*k, BRONZE, n=8, **kw)
    m.pipe(T(.17, 1.0, -.24), T(-.2, .4, -.3), .03*k, .015*k, BRONZE_D, n=6, **kw)
    m.sweep([(*T(-.24, .2), -s, c), (*T(-.22, .8), -s, c), (*T(-.13, 1.42), -s, c)], [(-.3*k, 0), (.3*k, 0), (.22*k, .05*k), (-.22*k, .05*k)], BRONZE_D, **kw)


# ---------------------------------------------------------------------------------------------- park
def porta():
    """The second seated man at Porta Makedonija; the first belongs to the model of Pelagonija."""
    from centar_south import seated_statue
    x, z = 383.8, 307.
    m = Set(x, z)
    lo, y = seat(x, z, 2.6)
    m.light += 1
    seated_statue(m, x, z, .96, y)
    uplights(m, x, z, 3.4, y)
    m.write("osm_square_statue_porta", circle(x, z, 4), "Порта Македонија")


def park():
    """Fallen Heroes of Macedonia: open marble rotunda with a figure. The lawns, trees and paths are the game's own."""
    m = Part(475., 378.)
    x, z = 475., 378.
    lo, y = seat(x, z, 9.2)
    m.light += 1
    for k in range(4):
        m.turned(x, z, [(9.-.45*k, lo if k == 0 else y+.17*k-.02), (9.-.45*k, y+.17*(k+1))], MARBLE if k % 2 else MARBLE_D, n=48, cap_bot=False)
    f = y + .68
    for k in range(14):
        a = math.tau*k/14
        px, pz = 6.4*math.cos(a), 6.4*math.sin(a)
        m.block(x+px, f, z+pz, 1.05, .3, 1.05, MARBLE_D, yaw=a)
        m.fluted_column(px, f+.3, pz, .4, .34, 5.4, flutes=12, col=MARBLE)
        m.turned(x+px, z+pz, [(.36, f+5.65), (.55, f+5.95), (.6, f+6.1)], MARBLE, n=12, cap_bot=False)
        m.solid(x+px, z+pz, .5, lo, f+6)
    m.turned(x, z, [(5.85, f+6.1), (6.95, f+6.1), (6.95, f+6.7), (7.05, f+6.8), (7.05, f+7.35), (7.4, f+7.5), (7.4, f+7.75), (5.85, f+7.75), (5.85, f+6.1)], MARBLE, n=56, smooth=False, cap_bot=False, cap_top=False)
    m.turned(x, z, [(1.7, f), (1.7, f+.25), (1.25, f+.35), (1.15, f+1.7), (1.35, f+1.85)], (196, 182, 160), n=24, cap_bot=False)
    king(m, x, f+1.85, z, 2.6, 4.2)
    m.solid(x, z, 1.5, lo, f+4)
    uplights(m, x, z, 9.6, y, 8)
    rng = random.Random(5)
    for k in range(6):
        a = math.tau*k/6
        p = river.nearest_free(x+12.5*math.cos(a), z+12.5*math.sin(a), .6)
        if p:
            lamp(m, p[0], river.W.ground_y(*p), p[1], rng.random())
    m.write("osm_square_zena_borec_park", circle(x, z, 14), "Паднати херои за Македонија", dropPosts=[[x, z, 9.6]],
            hide=[{"ring": circle(x, z, 9.2), "above": .3}])


if __name__ == "__main__":
    river.BUILD = {"porta": porta, "warrior": warrior, "floor": floor_fountain, "north": statues_north, "south": statues_south, "philip": philip, "park": park}
    river.main()
