"""The ordinary buildings between the landmarks of Centar, each on its own outline and height in one of the street's styles.

    python tools/centar_blocks.py [osm id ...] [--world data/cache/world]

The list of buildings is tools/centar_blocks.json: {"osm id": "asset folder"}.
"""
import json
import math
import random
import re

import numpy as np
import shapely as sh

import centar_river as river
from centar_buildings import LIME, ROOT, classic, ring
from centar_facade import Building
from centar_gtc import AWNING, METAL, awning, flats, offset, slab
from centar_ministries import walls

PLASTER = ((236, 232, 220), (232, 214, 176), (214, 224, 214), (226, 196, 164), (208, 214, 222), (240, 226, 200), (222, 186, 150), (198, 206, 190))
CLASSIC = ((232, 222, 198), (214, 196, 168), (226, 214, 190), (236, 230, 216), (220, 200, 160), (206, 196, 180))
TILE, WHITE, GRAVEL = ((172, 84, 56), (156, 74, 50), (182, 98, 66)), (238, 236, 230), (150, 148, 142)
SHUTTER = ((92, 64, 42), (52, 84, 66), (64, 80, 104), (120, 44, 38))


def shops(w, rng, height, wall, chance=.85):
    """Shop windows with name boards and blinds; short walls stay closed."""
    if w.L < 2.6:
        return w.wall(0, height, [], wall)
    n = max(1, round(w.L/4.4))
    s = w.L/n
    hs = [((k+.5)*s, .25 if rng.random() < .6 else .7, min(s-.7, 3.6), height-1.5, False) for k in range(n) if rng.random() < chance]
    w.wall(0, height, hs, wall, depth=.35)
    for h in hs:
        w.window(h, .35, cols=3 if h[2] > 2.4 else 2, rows=(.78,), frame=METAL)
        if rng.random() < .55:
            w.bar(h[0]-h[2]/2, h[0]+h[2]/2, height-1., height-.45, 0, .12, rng.choice(((196, 40, 40), (30, 80, 150), (36, 40, 44), (236, 234, 226), (34, 124, 84), (232, 172, 40))))
        if rng.random() < .3:
            awning(w, h[0]-h[2]/2, h[0]+h[2]/2, height-1.05, rng.choice(AWNING), 1.2, stripe=(236, 234, 226) if rng.random() < .3 else None)


def flat_roof(m, q, top, rng, wall):
    for w in walls(m, q):
        w.bar(0, w.L, top, top+.7, -.22, .06, wall)
        w.quad(0, w.L, top, top+.7, -.22, wall)
        w.bar(-.05, w.L+.05, top+.7, top+.78, -.28, .12, (150, 152, 152))
    slab(m, q, top-.05, top+.03, GRAVEL)
    room = sh.Polygon(q).buffer(-2.4)
    if room.is_empty:
        return
    x0, z0, x1, z1 = room.bounds
    for _ in range(int(min(9, room.area/40))):               # plant: lift house, coolers, water heaters, aerials
        p = rng.uniform(x0, x1), rng.uniform(z0, z1)
        if not room.contains(sh.Point(p)):
            continue
        kind = rng.random()
        if kind < .3:
            m.block(p[0], top, p[1], 2.4, 2.1, 2., wall, yaw=.4)
        elif kind < .7:
            m.block(p[0], top+.15, p[1], 1.1, .9, .8, (196, 198, 198), yaw=rng.random())
        else:
            m.pipe((p[0], top, p[1]), (p[0], top+rng.uniform(1.5, 3.4), p[1]), .035, .025, METAL, n=4, mat=1)


def infill(way, name, address, floors, seed):
    """Newer infill: smooth plaster in two tints, wide windows, balconies with glass or steel rails, top floor set back."""
    q, rng = ring(way), random.Random(seed)
    m = Building(q)
    wall = rng.choice(PLASTER)
    second = tuple(int(c*.8) for c in wall) if rng.random() < .5 else rng.choice(((150, 96, 66), (112, 118, 122), WHITE))
    frame = rng.choice((WHITE, (70, 74, 78), (112, 76, 48)))
    G, F, glassy = 4.3, 3., rng.random() < .55
    attic = floors > 3 and sh.Polygon(q).buffer(-3).area > 60 and rng.random() < .6
    top = G+(floors-attic)*F
    for w in walls(m, q):
        shops(w, rng, G, (206, 200, 190))
        w.bar(0, w.L, G-.25, G+.05, 0, .16, second)
        if w.L < 2.2:
            w.wall(G, top, [], wall)
            continue
        n = max(1, round(w.L/3.7))
        s = w.L/n
        band = {k for k in range(n) if n > 2 and k % 4 == seed % 4}
        hs, doors = [], []
        for f in range(floors-attic):
            for k in range(n):
                u, v = (k+.5)*s, G+f*F
                if k in band or (n < 3 and f % 2 and w.L > 5):
                    doors.append((u, v+.12, min(2.6, s-.9), 2.35, False))
                else:
                    hs.append((u, v+.95, min(1.9, s-1.1), 1.5, False))
        w.wall(G, top, hs+doors, wall, depth=.2)
        for h in hs+doors:
            w.window(h, .18, cols=2 if h[2] < 2.2 else 3, rows=(), frame=frame)
            if h in hs:
                w.bar(h[0]-h[2]/2-.08, h[0]+h[2]/2+.08, h[1]-.1, h[1], 0, .12, (176, 176, 172))
                if rng.random() < .22:
                    w.bar(h[0]+h[2]/2+.15, h[0]+h[2]/2+.9, h[1]+.1, h[1]+.62, 0, .32, (228, 228, 224))
        for k in band:
            w.bar(k*s+.12, k*s+.3, G+.05, top, 0, .1, second)
            w.bar((k+1)*s-.3, (k+1)*s-.12, G+.05, top, 0, .1, second)
        for u, v, wd, *_ in doors:                           # balconies
            a, b, d = u-wd/2-.35, u+wd/2+.35, 1.25
            w.bar(a, b, v-.22, v-.04, 0, d, (206, 204, 198))
            if glassy:
                w.bar(a, b, v, v+.92, d-.05, d-.02, (120, 152, 160), mat=2)
                for e in (a, b-.03):
                    w.bar(e, e+.03, v, v+.92, 0, d, (120, 152, 160), mat=2)
            else:
                for e in np.arange(a+.05, b, .16):
                    w.bar(e-.012, e+.012, v-.04, v+.95, d-.05, d-.025, METAL, ends=False)
                for e in (a, b-.03):
                    w.bar(e, e+.03, v+.4, v+.44, 0, d, METAL)
            for e0, e1, d0, d1 in (a, b, d-.07, d), (a, a+.05, 0, d), (b-.05, b, 0, d):
                w.bar(e0, e1, v+.92, v+.98, d0, d1, METAL, mat=1)
    if attic:
        flat_roof(m, q, top, rng, wall)
        q2 = offset(q, -2.6)
        for w in walls(m, q2):
            n = max(1, round(w.L/3.2))
            hs = [((k+.5)*w.L/n, top+.15, w.L/n-.7, 2.3, False) for k in range(n)] if w.L > 2 else []
            w.wall(top, top+F, hs, second)
            for h in hs:
                w.window(h, .15, cols=3, rows=(), frame=frame)
            w.bar(-.5, w.L+.5, top+F, top+F+.22, -.3, .7, (190, 190, 186))
        slab(m, q2, top+F, top+F+.2, GRAVEL)
    else:
        flat_roof(m, q, top, rng, wall)
    m.write(name, address)


def house(way, name, address, floors, seed):
    """Town house of old Skopje: pastel stucco, moulded windows with shutters, an iron balcony, eaves and tiles."""
    q, rng = ring(way), random.Random(seed)
    m = Building(q)
    wall, trim, shut = rng.choice(PLASTER), rng.choice((WHITE, LIME)), rng.choice(SHUTTER)
    G, F = 3.8, 3.4
    top = G+floors*F
    sides = list(walls(m, q))
    front = max(sides, key=lambda w: w.L)
    for w in sides:
        shops(w, rng, G, wall, .7)
        w.bar(0, w.L, 0, .55, 0, .07, (150, 146, 138))
        w.cornice(G, [(.12, .08), (.16, .18)], trim)
        n = round(w.L/2.9) if w.L > 2 else 0
        hs = [((k+.5)*w.L/n, G+f*F+.95, 1.05, 1.85, f == floors-1 and seed % 3 == 0) for k in range(n) for f in range(floors)]
        w.wall(G+.28, top, hs, wall, depth=.24)
        for h in hs:
            w.window(h, .22, rows=(.68,), frame=WHITE)
            (w.archivolt(h, trim, .14, .07) if h[4] else w.surround(h, trim, .13, .07, hood="flat" if h[1] < G+F and seed % 2 else None))
            if not h[4] and seed % 3 == 1:
                for e in (-1, 1):
                    a = h[0]+e*(h[2]/2+.42)
                    w.bar(a-.26, a+.26, h[1], h[1]+h[3], .07, .13, shut)
                    for v in np.arange(h[1]+.15, h[1]+h[3], .22):
                        w.bar(a-.21, a+.21, v, v+.06, .13, .15, tuple(int(c*.8) for c in shut), ends=False)
        if w is front and n:                                 # the balcony over the door
            u, v = (n//2+.5)*w.L/n, G+.28
            w.bar(u-1.3, u+1.3, v+.2, v+.36, 0, 1., trim)
            for e in np.arange(u-1.25, u+1.26, .18):
                w.bar(e-.013, e+.013, v+.36, v+1.3, .92, .95, METAL, ends=False)
            w.bar(u-1.3, u+1.3, v+1.28, v+1.34, .9, .97, METAL, mat=1)
            for e in (u-1., u+.85):
                w.prism([(e, v-.35), (e+.15, v-.35), (e+.15, v+.2), (e, v+.2)], 0, .7, trim)
        for u in (0, w.L-.36):
            w.bar(u, u+.36, G+.28, top, 0, .06, trim)
        w.cornice(top, [(.2, .12), (.16, .4), (.12, .6)], trim, u0=-.4, u1=w.L+.4)
    tiles(m, q, top+.4, rng.choice(TILE), rng)
    m.write(name, address)


def tiles(m, q, y, col, rng):
    """Hipped tile roof: the outline shrinks in steps while it climbs, whatever its shape."""
    p = sh.Polygon(q).buffer(.65, join_style="mitre")
    r = min(p.minimum_rotated_rectangle.exterior.length/4, 30)
    step, slope, d = max(.5, r/14), .52, 0.
    for _ in range(40):
        inner = p.buffer(-d-step, join_style="mitre")
        outer = p.buffer(-d, join_style="mitre")
        if outer.is_empty or outer.area < .5 or d > 6.:
            break
        c = tuple(int(k*rng.uniform(.92, 1.06)) for k in col)
        # one course: the ring between the two outlines, tilted
        area = outer.difference(inner) if not inner.is_empty else outer
        for part in getattr(area, "geoms", [area]):
            if part.area < .02:
                continue
            for t in sh.constrained_delaunay_triangles(part).geoms:
                pts = [(x, y+slope*min(outer.exterior.distance(sh.Point(x, z)) if outer.geom_type == "Polygon" else 0, step)+slope*d, z) for x, z in list(t.exterior.coords)[:3]]
                m.face(pts, c, (0, 1, 0))
        d += step
    if d > 6.:
        flat = p.buffer(-d, join_style="mitre")
        for part in getattr(flat, "geoms", [flat]):
            if not part.is_empty:
                for t in sh.constrained_delaunay_triangles(part).geoms:
                    m.face([(x, y+slope*d, z) for x, z in list(t.exterior.coords)[:3]], GRAVEL, (0, 1, 0))
    for _ in range(rng.randint(1, 3)):                       # chimneys
        c = sh.Polygon(q).buffer(-1.2)
        if c.is_empty:
            break
        x0, z0, x1, z1 = c.bounds
        s = rng.uniform(x0, x1), rng.uniform(z0, z1)
        if c.contains(sh.Point(s)):
            m.block(s[0], y+.3, s[1], .6, 2.6, .5, (168, 110, 86), yaw=.3)
            m.block(s[0], y+2.9, s[1], .75, .12, .65, (120, 116, 110), yaw=.3)


def office(way, name, address, floors, seed):
    """Office block: glass bands between stone piers, a darker glazed corner bay and a steel canopy over the entrance."""
    q, rng = ring(way), random.Random(seed)
    m = Building(q)
    stone = rng.choice(((214, 208, 196), (176, 172, 166), (118, 112, 108), (224, 220, 212), (170, 132, 102)))
    glass = rng.choice(((40, 58, 74), (46, 72, 74), (58, 60, 66)))
    G, F = 4.6, 3.5
    top = G+floors*F
    sides = list(walls(m, q))
    front = max(sides, key=lambda w: w.L)
    for w in sides:
        shops(w, rng, G, stone)
        if w.L < 1.5:
            w.wall(G, top, [], stone)
            continue
        n = max(1, round(w.L/(5.2 if seed % 2 else 3.4)))
        s, pier = w.L/n, .55 if seed % 2 else .32
        for k in range(n):
            a, b = k*s+pier/2, (k+1)*s-pier/2
            j = max(1, round((b-a)/1.25))
            for f in range(floors):
                v = G+f*F
                w.quad(a, b, v, v+.85, -.12, tuple(int(c*.72) for c in glass), mat=1)
                w.quad(a, b, v+.85, v+F, -.12, glass, mat=2, light=m.pane())
                for i in range(1, j):
                    x = a+(b-a)*i/j
                    w.bar(x-.025, x+.025, v, v+F, -.12, -.03, (150, 156, 160), ends=False, mat=1)
                w.bar(a, b, v+.8, v+.88, -.12, -.02, (150, 156, 160), ends=False, mat=1)
        for k in range(n+1):
            u = min(max(k*s, pier/2), w.L-pier/2)
            w.bar(u-pier/2, u+pier/2, G, top, -.15, .1, stone)
        for f in range(floors+1):
            w.bar(0, w.L, G+f*F-.18, G+f*F+.1, -.15, .16 if f % 2 == 0 else .08, stone)
        if w is front:
            u = w.L/2
            w.bar(u-2.2, u+2.2, 3.3, 3.5, 0, 1.7, (72, 78, 84), mat=1)
            for e in (-1.9, 1.9):
                m.pipe(w.at(u+e, 4.6, .1), w.at(u+e, 3.45, 1.6), .03, .03, METAL, n=5, mat=1)
    flat_roof(m, q, top, rng, stone)
    m.write(name, address)


KEEP = {28214683, 32855069}                                  # Assembly and St Demetrius have models of their own


def style(way, tags, x, z, area, height, rng):
    """Which kind of house stands here, and with how many floors over the ground floor."""
    kind = tags.get("building")
    levels = int(tags["building:levels"]) if tags.get("building:levels", "").isdigit() else max(1, round((height-1)/3.15))
    if z < -170 or area < 95 or kind == "house" or "Амбасада" in tags.get("name", "") and area < 420:
        return house, min(max(levels-1, 1), 2)
    if area < 230 and levels < 5:
        return (house, infill)[rng.random() < .4], min(max(levels-1, 1), 3)
    square = math.hypot(x-286, z-152) < 150 or (480 < x < 830 and -80 < z < 150) or kind in ("hotel", "government")
    if square and rng.random() < .75:
        return classic, min(max(levels-1, 2), 6)
    if kind in ("office", "commercial", "retail", "public") or (area > 1100 and rng.random() < .5):
        return office, min(max(levels-1, 2), 9)
    if levels > 6 or rng.random() < .4:
        return flats, min(max(levels-1, 3), 13)
    return infill, min(max(levels-1, 2), 6)


def blocks(only=()):
    osm = {e["id"]: e for e in json.loads((ROOT / "data/osm/buildings.json").read_text(encoding="utf-8"))["elements"]}
    names = {int(k): v for k, v in json.loads((ROOT / "tools/centar_blocks.json").read_text(encoding="utf-8")).items()}
    heights = {}
    tree = sh.STRtree([sh.Polygon(b["ring"]) for b in river.W.buildings])
    for way in names:
        c = sh.Polygon(ring(way)).representative_point()
        hit = tree.query(c, predicate="within")
        heights[way] = river.W.buildings[int(hit[0])]["h"] if len(hit) else 14.
    for way, name in names.items():
        if way in KEEP or (only and way not in only):
            continue
        q, tags, rng = np.array(ring(way)), osm[way].get("tags", {}), random.Random(way)
        build, floors = style(way, tags, *q.mean(0), sh.Polygon(q).area, heights[way], rng)
        address = tags.get("name") or " ".join(filter(None, (tags.get("addr:street"), tags.get("addr:housenumber")))) or "Центар"
        address = re.sub(r"\s+", " ", address)
        if build is classic:
            classic(way, name, address, floors, rng.choice(CLASSIC), bay=rng.choice((3., 3.3, 3.7)))
        elif build is flats:
            flats(way, name, address, floors, way, crown=False)
        else:
            build(way, name, address, floors, way)


if __name__ == "__main__":
    import sys
    ways = [int(a) for a in sys.argv[1:] if a.isdigit()]
    sys.argv = [a for a in sys.argv if not a.isdigit()]
    river.BUILD = {"blocks": lambda: blocks(ways)}
    river.main()
