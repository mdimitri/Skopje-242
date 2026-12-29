"""What lies about in the lanes of the Old Bazaar: crates, boxes, sacks, rubbish bags and pallets by the blind walls, heaps of
stones waiting to be laid again, and small litter on the ground.  Never before a door or a shop window, never in the way.

    python tools/centar_clutter.py [--world data/cache/world]            (after centar_bazaar.py and centar_lanes.py)
"""
import json
import math
import random
import shutil
import sys
from collections import Counter

import numpy as np
import shapely as sh

import centar_river as river
import paving
from centar_buildings import ROOT
from centar_lanes import ZONE, SETT
from centar_river import Part, free

WOOD = ((150, 112, 72), (128, 96, 64), (166, 130, 88), (110, 84, 60))
CARD = ((168, 128, 84), (154, 116, 76), (182, 144, 98))
PLASTIC = ((178, 44, 40), (44, 92, 160), (52, 122, 70), (206, 160, 52))
BAG = ((30, 30, 33), (38, 44, 58), (196, 198, 200))
SACK = ((184, 162, 122), (170, 148, 108), (206, 200, 186))
STONE = (SETT, (150, 142, 126), (178, 168, 148))
PAPER = ((226, 222, 210), (208, 196, 170), (196, 60, 50), (236, 232, 224), (90, 130, 180), (150, 118, 80))


def ground(x, z):
    return float(river.W.th(x, z)) + paving.LIFT/100


def turned(x, z, yaw, u, v):
    return x+u*math.cos(yaw)-v*math.sin(yaw), z+u*math.sin(yaw)+v*math.cos(yaw)


# Every piece: draw(m, x, y, z, yaw, rng); yaw runs along the wall, +v points into the lane.
def crate(m, x, y, z, yaw, rng, col=None):
    """Open slatted crate .55 x .36 x .28; -> its height"""
    col = col or rng.choice(WOOD)
    m.block(x, y+.02, z, .53, .02, .34, col, yaw)
    for v in (-.17, .17):
        for h in (.03, .13, .22):
            m.block(*np.insert(turned(x, z, yaw, 0, v), 1, y+h), .55, .06, .018, col, yaw)
    for u in (-.265, .265):
        for h in (.03, .13, .22):
            m.block(*np.insert(turned(x, z, yaw, u, 0), 1, y+h), .018, .06, .34, col, yaw)
    return .28


def crates(m, x, y, z, yaw, rng):
    col = rng.choice(PLASTIC) if rng.random() < .5 else None
    for u in (-.3, .3)[:rng.choice((1, 2, 2))]:
        h = y
        for _ in range(rng.randint(1, 4)):
            h += crate(m, *np.insert(turned(x, z, yaw, u, rng.uniform(-.03, .03)), 1, h), yaw+rng.uniform(-.08, .08), rng, col)


def carton(m, x, y, z, yaw, rng, s=1.):
    a, h, b, c = .5*s*rng.uniform(.8, 1.15), .34*s*rng.uniform(.8, 1.2), .36*s, rng.choice(CARD)
    m.block(x, y, z, a, h, b, c, yaw)
    dark = tuple(int(v*.45) for v in c)
    m.block(x, y+h, z, a-.03, .003, b-.03, dark, yaw)                    # open: the dark inside with the flaps hanging out
    for sign in (-1, 1):
        p, q = turned(x, z, yaw, -a/2, sign*b/2), turned(x, z, yaw, a/2, sign*b/2)
        d = np.subtract(turned(x, z, yaw, 0, sign), (x, z))
        r, drop = .15*s, rng.uniform(-.10, .08)
        m.face([(p[0], y+h, p[1]), (q[0], y+h, q[1]), (q[0]+d[0]*r, y+h+drop, q[1]+d[1]*r), (p[0]+d[0]*r, y+h+drop, p[1]+d[1]*r)], c, (0, 1, 0), double_sided=True)
    return h


def cartons(m, x, y, z, yaw, rng):
    carton(m, *np.insert(turned(x, z, yaw, -.3, 0), 1, y), yaw+rng.uniform(-.2, .2), rng, 1.1)
    carton(m, *np.insert(turned(x, z, yaw, .32, .03), 1, y), yaw+rng.uniform(-.5, .5), rng, .8)
    for k in range(4):                                                   # flattened ones
        m.block(*np.insert(turned(x, z, yaw, .05, .30), 1, y+k*.012), .7, .012, .3, CARD[k % 3], yaw+rng.uniform(-.25, .25))


def bags(m, x, y, z, yaw, rng):
    for k in range(rng.randint(2, 4)):
        px, pz = turned(x, z, yaw, -.45+.38*k, rng.uniform(-.06, .12))
        r, h, c = rng.uniform(.22, .28), rng.uniform(.19, .25), rng.choice(BAG[:2] if rng.random() < .8 else BAG)
        m.ball((px, y+h*.85, pz), (0, 1, 0), r, h, r*.9, c, st=8, sl=13)
        m.pipe((px, y+h*1.75, pz), (px+rng.uniform(-.04, .04), y+h*1.75+.12, pz), .025, .06, c, n=5)


def sacks(m, x, y, z, yaw, rng):
    c = rng.choice(SACK)
    for k, (u, lift) in enumerate(((-.33, 0), (.33, 0), (0, .2))[:rng.choice((2, 3))]):
        px, pz = turned(x, z, yaw, u, 0)
        m.block(px, y+lift, pz, .56, .09, .36, c, yaw+rng.uniform(-.1, .1))
        m.ball((px, y+lift+.1, pz), (0, 1, 0), .29, .1, .2, c, st=5, sl=10)


def pallet(m, x, y, z, yaw, rng):
    """Two pallets leaning on the wall"""
    c = rng.choice(WOOD)
    for k in range(rng.choice((1, 2))):
        foot, top = .02+.16*k, -.24+.12*k
        for i in range(6):                                               # boards along the wall, one above the other
            t = i/5
            m.block(*np.insert(turned(x, z, yaw, .04*k, foot+(top-foot)*t), 1, y+.02+t*.92), 1.1, .09, .022, c, yaw)
        for u in (-.5, 0, .5):
            a, b = turned(x, z, yaw, u+.04*k, foot-.05), turned(x, z, yaw, u+.04*k, top-.05)
            m.pipe((a[0], y, a[1]), (b[0], y+1.04, b[1]), .04, .04, c, n=4)


def barrel(m, x, y, z, yaw, rng):
    c = rng.choice(((46, 84, 124), (112, 62, 42), (70, 86, 66)))
    m.turned(x, z, [(.27, y), (.27, y+.27), (.285, y+.29), (.27, y+.31), (.27, y+.58), (.285, y+.6), (.27, y+.62), (.27, y+.86)], c, n=14, mat=1, smooth=False)
    b = turned(x, z, yaw, .5, .05)
    m.turned(b[0], b[1], [(.11, y), (.15, y+.26)], rng.choice(PLASTIC), n=10, smooth=False)


def stones(m, x, y, z, yaw, rng):
    """Cobbles taken up and a heap of sand to lay them again"""
    m.ball((x, y-.02, z), (0, 1, 0), .62, .2, .36, (176, 156, 116), st=6, sl=14)
    for k in range(9):
        px, pz = turned(x, z, yaw, rng.uniform(-.75, .75), rng.uniform(-.1, .34))
        s = rng.uniform(.17, .27)
        m.block(px, y+.02+.07*(k % 3), pz, s, rng.uniform(.10, .14), s*.8, rng.choice(STONE), rng.uniform(0, 3))


def broom(m, x, y, z, yaw, rng):
    a, b = turned(x, z, yaw, 0, .12), turned(x, z, yaw, .1, -.26)
    m.pipe((a[0], y+.24, a[1]), (b[0], y+1.4, b[1]), .013, .013, WOOD[0], n=5)
    m.pipe((a[0], y, a[1]), (a[0], y+.27, a[1]), .13, .03, (176, 144, 74), n=7)
    c = turned(x, z, yaw, -.45, .02)
    m.turned(c[0], c[1], [(.12, y), (.16, y+.28)], rng.choice(PLASTIC), n=10, smooth=False)


PIECES = ((crates, .62, 4), (cartons, .6, 4), (bags, .62, 5), (sacks, .6, 3), (pallet, .6, 2), (barrel, .5, 2), (stones, .7, 3), (broom, .45, 2))


def litter(m, x, z, rng):
    """One small thing on the stones"""
    y, yaw, kind = ground(x, z)+.004, rng.uniform(0, math.tau), rng.random()
    c = rng.choice(PAPER)
    if kind < .5:                                                        # paper and torn card, a corner turned up
        a, b, lift = rng.uniform(.05, .13), rng.uniform(.04, .10), rng.uniform(.01, .045)
        q = [turned(x, z, yaw, u, v) for u, v in ((-a, -b), (a, -b*rng.uniform(.6, 1)), (a*rng.uniform(.6, 1), b), (-a, b))]
        h = [ground(*p)+.006 for p in q]
        m.face([(q[0][0], h[0], q[0][1]), (q[1][0], h[1], q[1][1]), (q[3][0], h[3], q[3][1])], c, (0, 1, 0))
        m.face([(q[1][0], h[1], q[1][1]), (q[2][0], h[2]+lift, q[2][1]), (q[3][0], h[3], q[3][1])], tuple(int(v*.9) for v in c), (0, 1, 0))
    elif kind < .68:                                                     # cup or can on its side
        r, half = .032, .055
        d = np.array([math.cos(yaw), math.sin(yaw)])*half
        m.pipe((x-d[0], y+r, z-d[1]), (x+d[0], y+r, z+d[1]), r*(.8 if kind < .6 else 1), r, c, n=7)
    elif kind < .8:                                                      # plastic bottle
        r, c = .033, rng.choice(((176, 204, 214), (112, 158, 112), (196, 208, 204)))
        d = np.array([math.cos(yaw), math.sin(yaw)])
        m.pipe((x-d[0]*.09, y+r, z-d[1]*.09), (x+d[0]*.07, y+r, z+d[1]*.07), r, r, c, n=7)
        m.pipe((x+d[0]*.07, y+r, z+d[1]*.07), (x+d[0]*.12, y+r, z+d[1]*.12), r, .013, c, n=7)
    elif kind < .9:                                                      # crushed bag
        m.ball((x, y+.02, z), (0, 1, 0), rng.uniform(.08, .14), .035, .08, (214, 216, 216), st=4, sl=7)
    else:                                                                # chips of stone
        for _ in range(3):
            s = rng.uniform(.03, .07)
            m.block(x+rng.uniform(-.2, .2), y-.005, z+rng.uniform(-.2, .2), s, s*.6, s*.8, rng.choice(STONE), rng.uniform(0, 3))


def busy():
    """Shop windows and doors of the houses, as seen from above."""
    import ultrabld
    out = []
    for path in sorted((ROOT / "assets/buildings").glob("osm_*/*.glb")):
        asset, = json.loads(path.with_name("manifest.json").read_text(encoding="utf-8"))
        if "square" in path.name or not ZONE.intersects(sh.box(*sh.LineString(np.reshape(ultrabld._place(asset, np.zeros((1, 3), "f"), np.zeros((1, 3), "f"))[1], (-1, 2))).bounds)):
            continue
        finish = []
        pos, n, rgb, idx, light, _ = ultrabld._geometry(path.read_bytes(), asset, finish)
        glass = np.concatenate([np.full(k//3, v < .3) for k, v in finish])
        P, *_ = ultrabld._place(asset, pos, n)
        tri = np.asarray(idx).reshape(-1, 3)
        mid = P[tri].mean(1)
        dark = rgb[tri[:, 0]].max(1) < .16                                 # linear: timber, iron and doors, no plaster
        out.append(mid[(glass | dark) & (mid[:, 1] < 2.8)][:, [0, 2]])
    return sh.STRtree(sh.points(np.concatenate(out)))


def scatter():
    W, rng, count = river.W, random.Random(1689), Counter()
    houses = sh.union_all([sh.make_valid(sh.Polygon(b["ring"])) for b in W.buildings if ZONE.intersects(sh.box(*b["bb"]))])
    lane = sh.union_all([sh.Polygon(p[0], p[1:]) for f in (ROOT / "assets/buildings").glob("osm_square_ground_lane_*/manifest.json")
                         for a in json.loads(f.read_text(encoding="utf-8")) for p in a["pave"]], grid_size=.01).intersection(ZONE)
    paths = sh.STRtree([sh.LineString(r["pts"]) for r in W.roads if not r["drive"]])
    shops, big, small, taken = busy(), {}, {}, []
    sh.prepare(lane)

    def part(parts, x, z):
        k = int(x // W.chunk), int(z // W.chunk)
        return parts.setdefault(k, Part((k[0]+.5)*W.chunk, (k[1]+.5)*W.chunk))
    spots = []
    for ring in (r for p in sh.get_parts(houses) for r in (p.exterior, *p.interiors)):
        q = np.array(ring.coords)
        for a, b in zip(q, q[1:]):
            L = math.dist(a, b)
            for t in np.arange(.8, L-.7, 1.1):
                d = (b-a)/L
                spots.append((a+d*t, d))
    rng.shuffle(spots)
    for p, d in spots:
        out = next((n for n in (np.array([-d[1], d[0]]), np.array([d[1], -d[0]])) if not houses.contains(sh.Point(p+n*.3))), None)
        draw, r, _ = rng.choices(PIECES, [k for *_, k in PIECES])[0]
        if out is None:
            continue
        x, z = p+out*(.46 if draw is not pallet else .42)
        here = sh.Point(x, z)
        if any(math.dist((x, z), o) < 7.5 for o in taken) or not lane.contains(here.buffer(.35)) or len(shops.query(here.buffer(r+.45), "intersects")):
            continue
        near = paths.query_nearest(here)
        if paths.geometries[near[0]].distance(here) < 1.9 or not free(*(np.array((x, z))+out*.55), .35, 1.2):
            continue                                                     # the walked line keeps its width
        if (sh.LineString([p+out*1.1, p+out*3.2]) & houses).length:
            continue                                                     # narrow passages stay clear
        y = min(ground(*turned(x, z, 0, u, v)) for u in (-.4, .4) for v in (-.2, .2))
        draw(part(big, x, z), x, y, z, math.atan2(-out[0], out[1]), rng)
        taken.append((x, z))
        if '-v' in sys.argv:
            print(draw.__name__, round(x, 1), round(z, 1), 'towards', round(x+out[0]*3.4, 1), round(z+out[1]*3.4, 1))
        count[draw.__name__] += 1
        for _ in range(rng.randint(3, 7)):
            q = np.array((x, z))+out*rng.uniform(.1, 1.6)+np.array([-out[1], out[0]])*rng.uniform(-1.6, 1.6)
            if lane.contains(sh.Point(q)):
                litter(part(small, *q), *q, rng)
                count["litter"] += 1
    edge = houses.buffer(.45).boundary                                       # the wind sweeps the rest along the walls
    for g in sh.get_parts(edge):
        for t in np.arange(0, g.length, 3.4):
            p = g.interpolate(t+rng.uniform(0, 3.))
            x, z = p.x+rng.gauss(0, .25), p.y+rng.gauss(0, .25)
            if rng.random() < .55 and lane.contains(sh.Point(x, z)):
                litter(part(small, x, z), x, z, rng)
                count["litter"] += 1
    for name, parts, extra in (("clutter", big, {}), ("litter", small, {"noShape": True})):
        for (kx, kz), m in sorted(parts.items()):
            m.write(f"osm_square_bazaar_{name}_{kx}_{kz}", list(sh.box(kx*W.chunk, kz*W.chunk, (kx+1)*W.chunk, (kz+1)*W.chunk).exterior.coords)[:-1], "Стара чаршија", **extra)
        print(name, len(parts), "parts", sum(m.triangle_count() for m in parts.values()), "triangles")
    print(dict(count), [tuple(round(float(v), 1) for v in t) for t in taken[:12]])


if __name__ == "__main__":
    for old in (ROOT / "assets/buildings").glob("osm_square_bazaar_[cl][li]*tter_*"):
        shutil.rmtree(old)
    path = sys.argv[sys.argv.index("--world")+1] if "--world" in sys.argv else ROOT / "data" / "cache" / "world"
    import world
    river.W = world.World(str(path))                        # with the other models: nothing stands in a stall or a lantern
    scatter()
