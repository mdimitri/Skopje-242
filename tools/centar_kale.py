"""Skopje Fortress (Kale) as it stood after its rebuilding: pale curtain walls with merlons and a wall walk, square towers with
arched windows and flags, round towers, the gate under the footbridge, the excavated ruins, and the museums inside.

    python tools/centar_kale.py [name ...] [--world data/cache/world]

Towers and ruins stand on their outlines of the map, the walls run between them along the edge of the plateau.
"""
import math
import random

import numpy as np
import shapely as sh

import centar_bazaar as bazaar
import centar_river as river
from centar_bazaar import WOOD, shade
from centar_buildings import ring
from centar_carsija import feet, leaf, start
from centar_facade import Building, Wall
from centar_mosques import lid, plain, sides, tiles
from centar_river import Part

STONE, LIGHT, DARK = (182, 172, 150), (222, 212, 188), (128, 118, 104)
# outer face of the walls, the plateau on the left of the direction of travel or on the right (side = -1)
UPPER = [(341, -479), (339, -452), (333, -410), (333, -401), (352, -358), (356, -350), (376, -345.5), (400, -344), (440, -342), (470, -340), (500, -340), (524, -347)]
NORTH = [(376, -513), (410, -482), (441, -440), (456, -421), (487, -394), (506, -372), (524, -352)]
LOWER = [(345, -306), (372, -299), (399, -297), (418, -293), (430, -291), (457, -283), (482, -281), (497, -290)]
EAST = [(518, -290), (540, -291), (565, -304), (583, -306)]

OLD = {1562208088, 1563560870, 177695168, 177695165, 411111578, 411111604, 411111605, 411111616}     # published before under a plain name


def folder(way, kind):
    return f"osm_{way}_{'Centar' if way in OLD else kind}"


def ground(x, z):
    return float(bazaar.terrain([(x, z)])[0])


def courses(w, u0, u1, lo, hi, seed, holes=(), light=.5, step=.42):
    """Rough courses of river stone and limestone, lighter towards the top where the wall was rebuilt."""
    rng = random.Random(seed)
    w.wall(lo, hi, list(holes), STONE, u0=u0, u1=u1, depth=.7)
    n = max(1, round((hi-lo)/step))
    h = (hi-lo)/n
    for r in range(n):
        y, x = lo+r*h, u0
        gaps = sorted((c-a/2-.02, c+a/2+.02) for c, v, a, b, _ in holes if y+h > v and y < v+b)
        for g0, g1 in [*gaps, (u1, u1)]:
            while x < g0-.1:
                e = min(g0-.02, x+rng.uniform(.5, 1.15))
                k = rng.random()
                col = LIGHT if k < light else (206, 192, 160) if k < light+.2 else DARK if k > .92 else (168, 158, 140)
                w.quad(x+.02, e, y+rng.uniform(.02, .06), y+h-.02, rng.uniform(.015, .07), shade(col, rng.uniform(.86, 1.07)))
                x = e+.02
            x = max(x, g1)


def run(path, step=3.2):
    """The path cut into pieces: [(point, point)]"""
    out = []
    for a, b in zip(path, path[1:]):
        a, b = np.array(a, float), np.array(b, float)
        n = max(1, round(math.dist(a, b)/step))
        out += [(a+(b-a)*k/n, a+(b-a)*(k+1)/n) for k in range(n)]
    return out


def crossings(path):
    """Where a footpath or a street of the map passes the wall."""
    import json
    import geo
    from centar_buildings import ROOT
    L, out = sh.LineString(path), []
    for e in json.loads((ROOT / "data/osm/roads.json").read_text(encoding="utf-8"))["elements"]:
        g = [geo.project(p["lat"], p["lon"]) for p in e.get("geometry", ())]
        if len(g) > 1:
            for c in sh.get_parts(L.intersection(sh.LineString(g))):
                if c.geom_type == "Point":
                    out.append((c.x, c.y))
    return out


def curtain(m, path, side, seed, rise=3., thick=2.3, merlons=True, ruin=0., towers=()):
    """Wall along a path: outer face down to the slope, a walk behind the parapet, gates where paths cross."""
    gates, rng = crossings(path), random.Random(seed)
    away = lambda p: min([math.dist(p, t[:2])-t[2] for t in towers] or [99.])
    tops = []
    pieces = run(path)
    for a, b in pieces:                                      # level of the walk: smooth, never far over the ground inside
        o = np.array([(b-a)[1], -(b-a)[0]])/np.hypot(*(b-a))*side
        tops.append(ground(*((a+b)/2-o*(thick+.5)))+rise)
    k = np.ones(7)/7
    tops = np.convolve(np.pad(tops, 3, mode="edge"), k, "valid")
    for i, (a, b) in enumerate(pieces):
        L = float(np.hypot(*(b-a)))
        o = np.array([(b-a)[1], -(b-a)[0]])/L*side
        mid = (a+b)/2
        gate = any(math.dist(mid-o*thick/2, g) < 1.9 for g in gates)
        lo = min(ground(*(p+o*.3)) for p in (a, b, mid))-.7
        lo2 = min(ground(*(p-o*thick)) for p in (a, b, mid))-.5
        top = float(tops[i])-m.base+(rng.uniform(-ruin, ruin*.4) if ruin else 0)
        lo, lo2 = lo-m.base, lo2-m.base
        top = max(top, lo+3.4) if not ruin else top
        out, inn = Wall(m, a, b, mid+o), Wall(m, b-o*thick, a-o*thick, mid-o*(thick+2))
        if gate:
            sill = max(ground(*mid), ground(*(mid-o*thick)))-m.base
            hole = [(L/2, lo, min(2.6, L-.5), sill+2.8-lo, True)]
            top = max(top, sill+3.6)
            for w, v in (out, lo), (inn, lo2):
                h = [(L/2, v, hole[0][2], sill+2.8-v, True)]
                w.wall(v, top, h, STONE, depth=thick/2)
                w.archivolt(h[0], LIGHT, .4, .1)
        else:
            courses(out, 0, L, lo, top, seed*100+i, light=.62 if not ruin else .25)
            courses(inn, 0, L, lo2, top, seed*100+i+50, light=.3, step=.5)
        A, B, C, D = a, b, b-o*thick, a-o*thick
        m.face([(p[0], top, p[1]) for p in (A, B, C, D)], (190, 182, 164), (0, 1, 0))
        for p, q, s in ((A, D, -1), (B, C, 1)):              # step to the neighbour of another height
            t = (b-a)*s
            m.face([(p[0], lo, p[1]), (q[0], lo2, q[1]), (q[0], top, q[1]), (p[0], top, p[1])], shade(STONE, .92), (t[0], 0, t[1]))
        if merlons:                                          # parapet with merlons, coping stones
            out.bar(0, L, top, top+.95, -.5, .0, (196, 186, 164))
            n = max(1, round(L/1.6))
            for j in range(n):
                u = (j+.5)*L/n
                out.bar(u-.45, u+.45, top+.95, top+1.75, -.5, .02, shade(LIGHT, rng.uniform(.9, 1.02)))
                out.bar(u-.5, u+.5, top+1.75, top+1.83, -.55, .07, (170, 160, 140))
        elif ruin:
            for j in range(3):
                u = rng.uniform(.3, L-.3)
                m.block(*[v for v in (out.at(u, 0, -thick*rng.random()))[:1]], top-.05, out.at(u, 0, -thick*.5)[2], rng.uniform(.5, .9), rng.uniform(.2, .55), .6, shade(STONE, rng.uniform(.85, 1.1)), yaw=rng.random()*3)
    return pieces, tops


def steps(m, pieces, tops, side, i, thick, count):
    """Stone stairs along the inner face of the wall, up to the walk."""
    a, b = pieces[i]
    t = (b-a)/np.hypot(*(b-a))
    o = np.array([t[1], -t[0]])*side
    y1 = float(tops[i])-m.base
    s0 = a-o*(thick+.65)
    s = 0.
    y = y1
    while s < 14:
        p = s0+t*(s+.17)
        g = ground(*p)-m.base
        if y < g+.12:
            break
        r = min(.19, y-g+.1)
        q = [p+t*u+o*v for u, v in ((-.17, .65), (.17, .65), (.17, -.65), (-.17, -.65))]
        col = shade((196, 188, 170), .95+.05*(int(s*3) % 2))
        m.face([(x, y, z) for x, z in q], col, (0, 1, 0))
        m.face([(q[1][0], y-r, q[1][1]), (q[2][0], y-r, q[2][1]), (q[2][0], y, q[2][1]), (q[1][0], y, q[1][1])], shade(col, .85), (t[0], 0, t[1]))     # only the riser that shows, or it stops the walker
        m.face([(q[3][0], g-.5, q[3][1]), (q[2][0], g-.5, q[2][1]), (q[2][0], y, q[2][1]), (q[3][0], y, q[3][1])], STONE, (-o[0], 0, -o[1]))
        s += .34
        y -= .19


STAIRS = (5, 28, 58, 71)                                     # pieces of the upper wall that run straight, with no gate or tower beside them


def walls():
    m = Part(430., -400.)
    m.base = 0.
    tw = [(332, -405.5, 4.2), (353, -353, 4.2), (524, -349, 5.)]
    p, tops = curtain(m, UPPER, 1 if turn(UPPER) else -1, 1, rise=4., towers=tw)
    for i in STAIRS:
        steps(m, p, tops, 1 if turn(UPPER) else -1, i, 2.3, 16)
    round_tower(m, 524.5, -349.5, 5., 8.6, arch=(430, -400))
    m.write("osm_square_kale_walls", hull(UPPER), "Скопско Кале", hide=[{"ring": strip(), "above": -1.}])
    m = Part(440., -440.)
    m.base = 0.
    curtain(m, NORTH, 1 if turn(NORTH) else -1, 2, rise=2.2, merlons=True)
    m.write("osm_square_kale_north", hull(NORTH), "Скопско Кале")
    m = Part(460., -300.)
    m.base = 0.
    curtain(m, LOWER, 1 if turn(LOWER) else -1, 3, rise=1.7, thick=1.6, merlons=False, ruin=.8)
    curtain(m, EAST, 1 if turn(EAST) else -1, 4, rise=1.9, thick=1.5, merlons=False, ruin=.5)
    m.write("osm_square_kale_lower", hull(LOWER+EAST), "Скопско Кале")


def turn(path):
    """True if the plateau lies to the right of the path's outer normal rule used in curtain()."""
    a, b = np.array(path[len(path)//2]), np.array(path[len(path)//2+1])
    o = np.array([(b-a)[1], -(b-a)[0]])
    return bool(o@((a+b)/2-np.array((430., -400.))) > 0)


def hull(path):
    return [tuple(c) for c in sh.LineString(path).buffer(4).minimum_rotated_rectangle.exterior.coords[:-1]]


def strip():
    """Band along the plain walls of the world builder: they go."""
    import json
    import geo
    from centar_buildings import ROOT
    e = next(e for e in json.loads((ROOT / "data/osm/areas.json").read_text(encoding="utf-8"))["elements"] if e["id"] == 1213902423)
    r = [geo.project(p["lat"], p["lon"]) for p in e["geometry"]]
    band = sh.LinearRing(r).buffer(6.5)
    cut = band.difference(sh.LineString([(285, -450), (315, -450)]).buffer(.05))      # one slit makes the ring a plain outline
    g = max(sh.get_parts(cut), key=lambda p: p.area).simplify(.3)
    return [[round(x, 1), round(z, 1)] for x, z in g.exterior.coords[:-1]]


def merlon_ring(m, pts, y, n=1.5):
    for w in sides(m, pts):
        w.bar(0, w.L, y, y+.7, -.55, .06, (196, 186, 164))
        k = max(2, round(w.L/n))
        for j in range(k):
            u = (j+.5)*w.L/k
            w.bar(u-.42, u+.42, y+.7, y+1.6, -.55, .06, shade(LIGHT, .93+.05*(j % 2)))
            w.bar(u-.47, u+.47, y+1.6, y+1.68, -.6, .11, (166, 156, 136))


def round_tower(m, x, z, r, high, arch, seed=5, broken=False, n=14):
    """Round tower, open to the sky, with an arched way in from the plateau and slits outwards."""
    gs = [ground(x+r*math.cos(a), z+r*math.sin(a)) for a in np.linspace(0, math.tau, 13)]
    lo, hi = min(gs)-.7-m.base, max(gs)-m.base
    at, rng = math.atan2(arch[1]-z, arch[0]-x), random.Random(seed)
    door = round((at % math.tau)/math.tau*n-.5) % n
    for k in range(n):
        a, b = math.tau*k/n, math.tau*(k+1)/n
        P = lambda q, t: (x+q*math.cos(t), z+q*math.sin(t))
        top = lo+.7+high+(rng.uniform(-1.4, .5) if broken else 0)
        for R, s in (r, 1), (r-1.3, -1):
            w = Wall(m, P(R, a), P(R, b), P(R+s*3, (a+b)/2))
            hs = [(w.L/2, hi+.05, min(1.7, w.L*.8), 2.7, True)] if k == door else [(w.L/2, hi+2.6, .28, 1.3, False)] if k % 3 == 0 else []
            courses(w, 0, w.L, lo, top, seed*50+k+(s < 0)*20, hs, light=.35, step=.45 if s > 0 else .6)
            if k == door:
                w.archivolt(hs[0], LIGHT, .35, .08)
        m.face([(*P(r, a)[:1], top, P(r, a)[1]), (P(r, b)[0], top, P(r, b)[1]), (P(r-1.3, b)[0], top, P(r-1.3, b)[1]), (P(r-1.3, a)[0], top, P(r-1.3, a)[1])], (190, 182, 164), (0, 1, 0))
        for t, s in (a, -1), (b, 1):
            d = np.array([-math.sin(t), math.cos(t)])*s
            m.face([(P(r, t)[0], lo, P(r, t)[1]), (P(r-1.3, t)[0], lo, P(r-1.3, t)[1]), (P(r-1.3, t)[0], top, P(r-1.3, t)[1]), (P(r, t)[0], top, P(r, t)[1])], STONE, (d[0], 0, d[1]))
        if not broken and k % 2 == 0:
            w = Wall(m, P(r, a), P(r, b), P(r+3, (a+b)/2))
            w.bar(.1, w.L-.1, top, top+.9, -.55, .05, LIGHT)
    m.turned(x, z, [(r-1.3, hi+.02), (.01, hi+.04)], (176, 168, 150), n=n, smooth=False, cap_bot=False, cap_top=False)


def tower(way, high, storeys, flag=False, twin=False):
    """Square tower: rough foot, a string course at every storey, arched windows in pale stone, merlons, on some the flag."""
    q = ring(way)
    m = Building(q)
    m.base = float(np.mean(bazaar.terrain(q)))
    if twin:                                                 # the map holds this tower twice: the second outline only gets a floor inside it
        c = np.mean(q, 0)
        m.block(c[0], .2, c[1], 1., .1, 1., STONE)
        return m.write(folder(way, "Kale_Tower"), "Скопско Кале", noSkirt=True)
    lo, hi = feet(m, q)
    p = [tuple(c) for c in sh.Polygon(q).minimum_rotated_rectangle.exterior.coords[:-1]]
    top = hi+high
    for i, w in enumerate(sides(m, p)):
        hs = []
        for s in range(storeys):
            v = hi+2.6+s*(high-3.)/storeys
            hs.append((w.L/2, v, .95 if s < storeys-1 else .8, 1.7 if s < storeys-1 else 1.3, True))
        if i == 0:
            hs[0] = (w.L/2, hi+.1, 1.2, 2.5, True)
        courses(w, 0, w.L, lo-.7, top, way % 1000+i, hs, light=.4 if storeys > 2 else .3)
        for h in hs:
            if h[1] < hi+.5:
                leaf(w, h[0], h[1], h[1]+h[3]-.02, h[2], -.45, WOOD[2], 3)
            else:
                plain(w, h, -.5)
                for e in (-.2, 0, .2):
                    w.bar(h[0]+e-.02, h[0]+e+.02, h[1], h[1]+h[3], -.3, -.26, (60, 54, 48), ends=False)
            w.archivolt(h, LIGHT, .32, .09)
            w.bar(h[0]-h[2]/2-.3, h[0]+h[2]/2+.3, h[1]-.2, h[1], 0, .14, LIGHT)
        for s in range(1, storeys):
            w.bar(-.05, w.L+.05, hi+1.7+s*(high-3.)/storeys, hi+1.88+s*(high-3.)/storeys, 0, .12, LIGHT)
        for e in (0, w.L-.45):
            for k in range(int((top-lo)/.55)):
                w.bar(e if k % 2 else e+.0, e+.45, lo+k*.55, lo+k*.55+.5, 0, .085, shade(LIGHT, .92+.08*(k % 3)/2))
        w.bar(-.12, w.L+.12, top-.1, top+.1, 0, .12, LIGHT)
    lid(m, p, top+.0, (178, 170, 152))
    merlon_ring(m, p, top)
    if flag:
        c = np.mean(p, 0)
        m.pipe((c[0], top, c[1]), (c[0], top+6.5, c[1]), .08, .05, (214, 214, 210), n=8, mat=1)
        m.flag(c[0], top+6.4, c[1], 1.9)
    m.write(folder(way, "Kale_Tower"), "Скопско Кале", noSkirt=True)


def towers():
    tower(1562208086, 13.5, 4, flag=True)
    tower(1562495233, 0, 0, twin=True)
    tower(1562495234, 14.5, 4, flag=True)
    for way, high, s in ((1562208088, 8.5, 2), (411111578, 9.5, 3), (411111604, 9., 2), (411111616, 7.5, 2), (411111605, 10., 3)):
        tower(way, high, s)
    for way, seed in ((177695168, 8), (177695165, 9)):       # the round pair above the bend of Samoilova
        q = ring(way)
        m = Building(q)
        m.base = float(np.mean(bazaar.terrain(q)))
        c = np.mean(q, 0)
        r = float(np.mean([math.dist(c, p) for p in q]))
        round_tower(m, c[0], c[1], r, 6.4, arch=(c[0]-5, c[1]-20), seed=seed, broken=True, n=12)
        P = lambda k: [round(float(v), 2) for v in (c[0]+(r-1.3)*math.cos(math.tau*k/12), c[1]+(r-1.3)*math.sin(math.tau*k/12))]
        m.write(folder(way, ""), "Скопско Кале", noSkirt=True,
                porch=[[round(float(v), 2) for v in p] for p in sh.Point(c).buffer(r+1).exterior.coords[:-1:4]])


def ruin(way, high, seed, name=None, rooms=0):
    """Excavated walls: broken courses of big blocks round an open middle, with cross walls between the rooms."""
    q = ring(way) if name is None else min(river.W.buildings, key=lambda b: math.dist(np.mean(b["ring"], 0), way))["ring"]
    m = Building(q)
    m.base = float(np.mean(bazaar.terrain(q)))
    lo, hi = feet(m, q)
    rng, P = random.Random(seed), sh.Polygon(q)
    inner = P.buffer(-1.1, join_style="mitre")
    for i, w in enumerate(sides(m, q)):
        n = max(1, round(w.L/1.5))
        for k in range(n):
            a, b, t = k*w.L/n, (k+1)*w.L/n, hi+high*rng.uniform(.35, 1.)
            courses(w, a, b, lo-.6, t, seed*40+i*9+k, light=.25, step=.55)
            w.quad(a, b, t, t, 0, STONE)
            w.bar(a, b, t-.3, t, -1.1, 0, shade(STONE, rng.uniform(.9, 1.1)))
            w.quad(a, b, lo-.6, t, -1.1, shade(STONE, .85))
    if not inner.is_empty:
        for g in sh.get_parts(inner):
            for t in sh.constrained_delaunay_triangles(g).geoms:
                m.face([(x, ground(x, z)-m.base+.06, z) for x, z in t.exterior.coords[:3]], (176, 162, 132), (0, 1, 0))
    x0, z0, x1, z1 = P.bounds
    for k in range(rooms):
        a = (x0+(x1-x0)*(k+1)/(rooms+1), z0-1)
        b = (a[0]+rng.uniform(-2, 2), z1+1)
        for g in sh.get_parts(inner.intersection(sh.LineString([a, b]))) if k % 2 == 0 else sh.get_parts(inner.intersection(sh.LineString([(x0-1, z0+(z1-z0)*(k+1)/(rooms+1)), (x1+1, z0+(z1-z0)*(k+1.3)/(rooms+1))]))):
            if g.geom_type != "LineString" or g.length < 1.5:
                continue
            for c, d in run([g.coords[0], g.interpolate(max(.5, g.length-1.4)).coords[0]], 1.1):
                y = ground(*((c+d)/2))-m.base
                m.block((c[0]+d[0])/2, y-.4, (c[1]+d[1])/2, math.dist(c, d)-.03, .4+rng.uniform(.35, .95), .7, shade(STONE, rng.uniform(.85, 1.1)), yaw=math.atan2(d[1]-c[1], d[0]-c[0]))
    m.write(folder(way, "Kale_Ruins") if name is None else name, "Скопско Кале", noSkirt=True, porch=[[round(x, 2), round(z, 2)] for x, z in P.buffer(.5, join_style="mitre").simplify(.2).exterior.coords[:-1]])


def museums():
    """The three museum houses on the plateau: field stone with pale quoins, timber eaves, tiles; the first one is round."""
    ruin(1563560870, 2.6, 6)
    ruin(1563788391, 1.9, 7)
    ruin((352., -439.), 1.1, 8, "osm_rel_Kale_Excavation", 5)
    ruin((436., -373.), 1.3, 9, "osm_rel_Kale_Church", 3)
    for way, name, title, floors in ((1360940256, "Museum_Prehistoric", "Музеј на праисторискиот период", 2),
                                     (1563505314, "Museum_Ottoman", "Музеј на отоманскиот период", 2),
                                     (1213902417, "Museum_Medieval", "Музеј на средновековниот период", 2)):
        q = ring(way)
        m = Building(q)
        m.base = float(np.mean(bazaar.terrain(q)))
        lo, hi = feet(m, q)
        F, rng = 3.3, random.Random(way)
        top, done = hi+floors*F, False
        for i, w in enumerate(sides(m, q)):
            n = max(1, int(w.L/2.6)) if w.L > 1.2 else 0
            us = [(k+.5)*w.L/n for k in range(n)]
            hs = [(u, hi+f*F+1., min(.95, w.L*.5), 1.55, True) for f in range(floors) for u in us if w.L > 2 or i % 3 == 0]
            if not done and w.L > (3 if way != 1360940256 else 1.2) and hs:
                hs[0], done = (us[0], hi+.1, min(1.4, w.L*.7), 2.5, True), True
            courses(w, 0, w.L, lo-.6, top, way % 900+i, hs, light=.4)
            for h in hs:
                if h[1] < hi+.5:
                    leaf(w, h[0], h[1], h[1]+h[3]-.02, h[2], -.45, WOOD[1], 3)
                else:
                    plain(w, h, -.4)
                    w.bar(h[0]-.03, h[0]+.03, h[1], h[1]+h[3], -.4, -.32, WOOD[1], ends=False)
                w.archivolt(h, LIGHT, .24, .08)
            w.bar(-.03, w.L+.03, hi+F-.1, hi+F+.08, 0, .1, LIGHT)
        tiles(m, q, top, rng, slope=.42, over=.7)
        m.write(f"osm_{way}_{name}", title, noSkirt=True)


def art():
    """Museum of Contemporary Art: long blind halls of pale slabs on concrete columns over a glazed ground floor, roof lights."""
    q = ring(32887087)
    m = Building(q)
    m.base = float(np.mean(bazaar.terrain(q)))
    lo, hi = feet(m, q)
    from centar_gtc import offset
    slabs, G = (214, 206, 188), hi+3.5
    inner = [tuple(p) for p in offset(q, -3.2)]
    blind = lambda w: w.L > 25 and w.n[0] > .3               # the long hall towards the park stands on the ground
    for w in sides(m, inner):
        n = max(1, round(w.L/1.6))
        w.quad(0, w.L, lo-.5, hi+.12, 0, (158, 154, 146))
        for k in range(n):
            w.quad(k*w.L/n, (k+1)*w.L/n, hi+.12, G, 0, (40, 52, 60), mat=2, light=m.pane())
            w.bar(k*w.L/n-.035, k*w.L/n+.035, hi+.12, G, 0, .07, (74, 76, 78), ends=False, mat=1)
    bazaar.under(m, inner, q, G, (168, 162, 150))
    top = hi+8.6
    for w in sides(m, q):
        v0 = lo-.6 if blind(w) else G
        w.quad(0, w.L, v0, top, 0, shade(slabs, .8))
        n, rows = max(1, round(w.L/1.5)), int((top-v0)/.85)
        for r in range(rows):
            for k in range(n):
                c = shade(slabs, .95+.07*((k*5+r*3) % 7)/6)
                w.quad(k*w.L/n+.012, (k+1)*w.L/n-.012, v0+r*(top-v0)/rows+.012, v0+(r+1)*(top-v0)/rows-.012, .015, c)
        w.bar(-.1, w.L+.1, top, top+.18, -.4, .12, (112, 108, 100))
        if not blind(w):
            for k in range(max(1, round(w.L/6))+1):
                u = min(max(k*w.L/max(1, round(w.L/6)), .5), w.L-.5)
                x, _, z = w.at(u, 0, -.6)
                g = ground(x, z)-m.base
                m.pipe((x, g-.4, z), (x, G+.05, z), .3, .3, (166, 160, 148), n=12)
    lid(m, q, top, (150, 148, 142), .0)
    c = sh.Polygon(q).buffer(-5)
    box = c.minimum_rotated_rectangle
    e = np.array(box.exterior.coords)
    a, b = e[0], e[1]
    if math.dist(e[1], e[2]) > math.dist(a, b):
        a, b = e[1], e[2]
    t = (b-a)/math.dist(a, b)
    o = np.array([-t[1], t[0]])
    if not box.contains(sh.Point((a+b)/2+o)):
        o = -o
    for s in np.arange(4, math.dist(a, b)-5, 7.):            # rows of saw-tooth roof lights
        for d in np.arange(3, 30, 9.):
            p = a+t*s+o*d
            if not c.contains(sh.Polygon([p, p+t*3.4, p+t*3.4+o*7, p+o*7])):
                continue
            P = [p, p+o*7]
            y = top+.02
            for (x0, z0), (x1, z1) in [(P[0], P[1])]:
                u0, u1 = np.array((x0, z0)), np.array((x1, z1))
                m.face([(u0[0], y, u0[1]), (u1[0], y, u1[1]), (u1[0]+t[0]*.7, y+2.2, u1[1]+t[1]*.7), (u0[0]+t[0]*.7, y+2.2, u0[1]+t[1]*.7)], (120, 146, 158), (-t[0], .3, -t[1]), mat=2, light=m.pane())
                m.face([(u0[0]+t[0]*.7, y+2.2, u0[1]+t[1]*.7), (u1[0]+t[0]*.7, y+2.2, u1[1]+t[1]*.7), (u1[0]+t[0]*3.4, y, u1[1]+t[1]*3.4), (u0[0]+t[0]*3.4, y, u0[1]+t[1]*3.4)], (186, 184, 176), (t[0], 1, t[1]))
                for u, s2 in (u0, -1), (u1, 1):
                    m.face([(u[0], y, u[1]), (u[0]+t[0]*3.4, y, u[1]+t[1]*3.4), (u[0]+t[0]*.7, y+2.2, u[1]+t[1]*.7)], (186, 184, 176), (o[0]*s2, 0, o[1]*s2))
    m.write("osm_32887087_Museum_of_Contemporary_Art", "Музеј на современата уметност", noSkirt=True, walls=[[round(float(v), 2) for v in p] for p in inner])


if __name__ == "__main__":
    river.BUILD = {f.__name__: f for f in (walls, towers, museums, art)}
    river.main()
