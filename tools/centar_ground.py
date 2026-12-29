"""The ground of central Skopje: slabs, bands and rings of the squares, the quay walks and the steps down to the Vardar.

Everything lies on the game's own terrain. Heights are written over it (`elevationMode: conform`) and the manifest's `pave`
outlines tell src/paving.py where people walk on the stone, so the picture and the collision ground are one shape.
A stair is an outline with a riser height: its treads are the terrain in steps, each half-metre cell as high as its tread.

    python tools/centar_ground.py [--world data/cache/world]
"""
import json
import math
from pathlib import Path
import sys

import mapbox_earcut
import numpy as np
import shapely as sh
from shapely.affinity import rotate

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from square_kit import MeshBuilder, write_ultra_asset  # noqa: E402
import paving  # noqa: E402  (src, on the path since square_kit)
import centar_museum  # noqa: E402
import centar_buildings  # noqa: E402
import centar_church  # noqa: E402
import centar_gtc  # noqa: E402
import centar_porta  # noqa: E402

REGION = sh.box(200, -130, 760, 345)
WARRIOR = (286.65, 152.3)
AXIS = math.degrees(math.atan2(94 - 152.3, 352 - 286.65)) % 180      # from the Warrior to the Stone Bridge
LIGHT, WARM, GREY, DARK = (198, 195, 188), (208, 201, 187), (176, 173, 167), (120, 117, 114)
WHITE, BLACK = (214, 211, 204), (82, 81, 79)
PLUM, CONCRETE, RISER = (134, 104, 100), (188, 184, 175), (168, 163, 153)
RISE = .15
STREETS = {                                                 # the parts of the big square that have their own pattern
    "makedonija": sh.Polygon([(252, 182), (276, 180), (288, 194), (270, 206), (244, 298), (222, 298), (257, 190)]),
    "pela": sh.Polygon([(283, 181), (318, 172), (425, 235), (425, 335), (325, 335), (286, 196)]),
    "river": sh.Polygon([(327, 77), (366, 120), (366, 124), (425, 124), (425, 90), (352, 25), (322, 20), (325, 60)]),
}
OLD_RIVER = sh.Polygon()
FOUNTAIN = rotate(sh.box(322.22 - 10.2, 118.74 - 5, 322.22 + 10.2, 118.74 + 5), math.degrees(math.atan2(13.7, -15.)), origin=(322.22, 118.74))
W = BANK = None


def cells(mask_of):
    """Outline of the quay posts of some classes (1 water, 2 its wall, 3 lower walk, 4 bank, 5 ramp)."""
    boxes = []
    for j, i in zip(*np.nonzero(W.qidx_a >= 0)):
        k = W.qidx_a[j, i]
        x0, z0 = i * W.qtile * W.qstep - W.hx, j * W.qtile * W.qstep - W.hy
        if not REGION.intersects(sh.box(x0, z0, x0 + 33, z0 + 33)):
            continue
        r, c = np.nonzero(np.isin(W.qcls[k], mask_of))
        boxes.append(sh.box(x0 + c - .5, z0 + r - .5, x0 + c + .5, z0 + r + .5))
    area = sh.union_all(np.concatenate(boxes))
    return area.buffer(.9, join_style="mitre").buffer(-1.8, join_style="mitre").buffer(.9, join_style="mitre").simplify(.75) & REGION


def roads():
    """Real streets with their pavements; the paths over a square are not streets."""
    out = []
    for r in W.roads:
        line = sh.LineString(r["pts"])
        if r["drive"] and not r["tunnel"] and not r["bridge"] and line.intersects(REGION):
            out.append(line.buffer(r["w"] / 2 + 3.4, cap_style="flat"))
    x, z = np.meshgrid(np.arange(200, 760, .5) + .25, np.arange(-130, 345, .5) + .25)
    on = [(a, b) for a, b in zip(x.ravel(), z.ravel()) if W._road_surface_height(a, b) == 6]
    a = np.array(on)
    out.append(sh.union_all(sh.box(a[:, 0] - .3, a[:, 1] - .3, a[:, 0] + .3, a[:, 1] + .3)).buffer(3.2))
    return sh.union_all(out)


def polygons(g, least=.05):
    return [p for p in sh.get_parts(sh.make_valid(g)).tolist() if p.geom_type == "Polygon" and p.area > least] if not g.is_empty else []


def outlines():
    """(level paving, lower walks, stairs), all inside REGION and off everything that already has a floor."""
    kinds = {}
    for a in W.areas:
        if REGION.intersects(sh.box(*a["bb"])):
            kinds.setdefault(a["kind"], []).append(sh.make_valid(sh.Polygon(a["outer"])))
    plaza = sh.union_all(kinds["plaza"]) & REGION
    green = sh.union_all([g for k in ("park", "grass", "wood", "parking", "playground") for g in kinds.get(k, ())])
    walk, bank, ramp = cells([3]), cells([4]), cells([5])
    river = sh.union_all([walk, bank, ramp, cells([1, 2])])
    wide = river | OLD_RIVER                                # (the promenade reaches as far as before the quay wall)
    edge = wide.buffer(8.5) - green
    street = roads()
    museum = sh.union_all([sh.Polygon(q) for q in (centar_museum.shell(-1), centar_museum.museum_shell(), centar_museum.shell(1))])
    colonnade = sh.LineString([centar_museum.P(s, 0) for s in (-40, 40)]).buffer(30)       # the floor between and round its columns
    houses = sh.union_all([sh.make_valid(sh.Polygon(b["ring"])) for b in W.buildings if REGION.intersects(sh.box(*b["bb"]))
                           and not colonnade.contains(sh.Polygon(b["ring"]).centroid)]) | museum
    pits = sh.union_all([sh.Point(t[0], t[1]).buffer(.8, quad_segs=4) for t, k in zip(W.trees, W.tree_keep)
                         if k and t[3] != 255 and REGION.contains(sh.Point(t[0], t[1]))])
    floors = sh.union_all([sh.Point(*WARRIOR).buffer(12.2), sh.Point(527.7, -68).buffer(6.6), sh.Point(571.4, -123.2).buffer(6.), FOUNTAIN])
    off = sh.union_all([houses.buffer(-.4), street, pits, floors])
    top = (plaza | edge | colonnade).buffer(1.5, join_style="mitre").buffer(-1.5, join_style="mitre") - river.buffer(.2) - off
    gate = sh.Polygon([centar_porta.at(u, v) for u, v in ((-14, -9), (14, -9), (14, 17), (-14, 17))])      # through and round the arch
    asphalt = [sh.LineString(r["pts"]).buffer(r["w"] / 2, cap_style="flat") for r in W.roads if r["drive"]]
    top |= (gate & REGION) - sh.union_all([*asphalt, *kinds.get("grass", ()), *(sh.Polygon(p) for p in centar_porta.PIERS)])
    arcade = centar_gtc.arcade() - sh.union_all([sh.LineString(r["pts"]).buffer(r["w"] / 2 + .3, cap_style="flat") for r in W.roads if r["drive"] and not r["tunnel"]])
    # the terrace round the theatre and the Museum of the Struggle, down to the promenade
    pair = sh.union_all([sh.Polygon(centar_buildings.ring(k)) for k in (176159881, 172180530)])
    terrace = pair.convex_hull.buffer(8, join_style="mitre") - street - pits - pair.buffer(-.4) - river.buffer(.2)
    top = sh.union_all([p for p in polygons(top | arcade - pits | terrace | centar_church.yard(W)) if p.area > 25])
    # the square by the Stone Bridge steps down to the river along its whole width; the other flights are part of the wall (centar_quay.py)
    stairs = (bank & plaza & sh.box(320, 20, 430, 125)) - off
    stairs = sh.union_all([p for p in polygons(stairs.buffer(-.4).buffer(.4)) if p.area > 6])
    foot = sh.box(320, 20, 430, 125) & river.buffer(1) - cells([1, 2]).buffer(.6)      # no strip of bank left round the wide stairs
    low = (walk | ramp | foot & stairs.buffer(4)) - off - stairs - top
    low = sh.union_all([p for p in polygons(low) if p.area > 25])
    if W.bank is not None:                                  # the coping of the quay wall lies between them
        land = [sh.Polygon(p[0], p[1:]) for p in BANK["upper"]]
        for line in W.bank_walls:
            top, low = top - line.buffer(1.6), (low - line.buffer(1.)) - sh.union_all(land)
        top = top - sh.union_all([sh.Polygon(p[0], p[1:]) for p in BANK["low"]])
    return top, low, stairs


def longest(area, at):
    """The outline of the part of a bank nearest to a place."""
    return min((p.exterior for p in polygons(area, 20)), key=lambda r: r.distance(sh.Point(*at)))


def stripes(area, bearing, every, width, shift=0.):
    """Bands across an area, at right angles to `bearing`."""
    if area.is_empty:
        return area
    c = area.centroid
    r = rotate(area, -bearing, origin=c)
    x0, z0, x1, z1 = r.bounds
    bands = [sh.box(x, z0, x + width, z1) for x in np.arange(x0 + shift, x1, every)]
    return sh.make_valid(rotate(sh.union_all(bands), bearing, origin=c)) & area


def ring(r0, r1):
    return sh.Point(WARRIOR).buffer(r1, quad_segs=48) - sh.Point(WARRIOR).buffer(r0, quad_segs=48)


def scrolls():
    """The black ornament of the white mosaic: two spirals that grow out of a palmette, in a field u -1..1, v 0..1; and one spiral for a corner."""
    def stroke(p, w):
        d = [sh.Point(q).buffer(k, quad_segs=5) for q, k in zip(p, w)]
        return sh.union_all([sh.convex_hull(a | b) for a, b in zip(d, d[1:])])
    a = np.radians(np.linspace(-150, 470, 44))
    k = np.linspace(0, 1, 44)
    r = .4 - .27 * k
    half = [stroke(np.column_stack((.56 + r * np.cos(a), .52 + r * np.sin(a))), .06 - .02 * k), sh.Point(.62, .52).buffer(.085),
            stroke([(0, .44), (.1, .42), (.214, .32)], [.075, .07, .06])]
    for q, turn in ((-60, -.5), (30, .7), (110, .7)):                   # leaves on the back of the spiral
        q = math.radians(q)
        c = .56 + .42 * math.cos(q), .52 + .42 * math.sin(q)
        half.append(stroke([c, (c[0] + .1 * math.cos(q + turn), c[1] + .1 * math.sin(q + turn))], [.05, .012]))
    half = sh.union_all(half)
    both = sh.union_all([half, sh.transform(half, lambda p: p * (-1, 1)), sh.Polygon([(0, .4), (-.07, .24), (-.24, .1), (0, .17), (.24, .1), (.07, .24)]),
                         sh.Polygon([(0, .4), (.07, .66), (.17, .88), (0, .8), (-.17, .88), (-.07, .66)])])
    corner = stroke(np.column_stack((.5 + 1.05 * r * np.cos(a), .5 + 1.05 * r * np.sin(a))), .07 - .02 * k) | sh.Point(.55, .5).buffer(.1)
    return [sh.segmentize(g & sh.box(-.99, .035, .99, .965), .06) for g in (both, corner)]


def mosaic():
    """(white field, black ornament) round the Warrior and round the floor fountain."""
    unit, corner = scrolls()
    r0, r1, n = 15.6, 27.4, 8
    x, z = WARRIOR
    black = [ring(14.6, 15.1), ring(r1 + .2, r1 + .9)]
    for i in range(n):
        def bend(p):
            a, r = math.radians(AXIS) + (p[:, 0] + 2 * i) * math.pi / n, r1 + (r0 - r1) * p[:, 1]
            return np.column_stack((x + r * np.cos(a), z + r * np.sin(a)))
        black.append(sh.transform(unit, bend))
    field = [ring(14, r1 + .9)]
    c, yaw, (a, b), w = np.array((322.22, 118.74)), math.atan2(13.7, -15.), (11.1, 6.7), 8.3
    e, f = np.array((math.cos(yaw), math.sin(yaw))), np.array((-math.sin(yaw), math.cos(yaw)))
    put = lambda g, at: sh.make_valid(sh.transform(g, lambda p: (lambda q: c + q[:, :1] * e + q[:, 1:] * f)(at(p))))
    for k in 1, -1:
        black.append(put(unit, lambda p: np.column_stack((p[:, 0] * a, k * (b + w * (1 - p[:, 1]))))))
        black.append(put(unit, lambda p: np.column_stack((k * (a + w * (1 - p[:, 1])), p[:, 0] * b))))
        for j in 1, -1:
            black.append(put(corner, lambda p: np.column_stack((j * (a + w * p[:, 0]), k * (b + w * p[:, 1])))))
    frame = lambda d: put(sh.box(-a - d, -b - d, a + d, b + d), lambda p: p)
    field.append(frame(w + .9))
    black += [frame(.25) - frame(0), frame(w + .8) - frame(w + .2)]
    return sh.union_all(field), sh.union_all([sh.make_valid(g) for g in black], grid_size=.002)


def pattern(top, low):
    """[(outline, colour, bearing of the slabs)], no overlaps."""
    out = []

    def lay(area, colour, bearing, bands=()):
        for g, c in bands:
            g = g & area
            out.append((g, c, bearing))
            area = area - g
        out.append((area, colour, bearing))

    big = next(sh.make_valid(sh.Polygon(a["outer"])) for a in W.areas if a.get("id") == 22063733)
    left = top
    square = top & big
    for name, bearing in (("pela", 67.), ("river", AXIS)):
        part = square & STREETS[name]
        square, left = square - part, left - part
        if name == "river":
            lay(part, LIGHT, bearing, [(stripes(part, bearing, 12.4, 2.48, 4), PLUM), (stripes(part, bearing + 90, 14, .62, 3), DARK)])
        else:
            lay(part, LIGHT, bearing, [(stripes(part, bearing, 9.5, .95, 2), DARK), (stripes(part, bearing, 9.5, .95, 6.75), WARM)])
    left = left - square
    # the main square: black scrolls in white mosaic about the Warrior and the floor fountain, pairs of dark lines along the axes, panels of small dark setts between them
    x, z = WARRIOR
    field, black = mosaic()
    lines, panels = [], []
    for k in range(-6, 7):
        for turn in (0, 90):
            for d in (-.95, .6):
                lines.append(rotate(sh.box(x - 150, z + k * 24.8 + d, x + 150, z + k * 24.8 + d + .36), AXIS + turn, origin=(x, z)))
        for j in range(-6, 7):
            panels.append(rotate(sh.box(x + (k + .5) * 24.8 - 3.8, z + (j + .5) * 24.8 - 1.9, x + (k + .5) * 24.8 + 3.8, z + (j + .5) * 24.8 + 1.9), AXIS, origin=(x, z)))
    lay(square & field, WHITE, AXIS, [(black, BLACK)])
    lay(square - field, LIGHT, AXIS, [(sh.union_all(lines), DARK), (sh.union_all(panels), GREY)])
    for p in polygons(left, 1):
        q = np.asarray(sh.minimum_rotated_rectangle(p).exterior.coords)
        d = max(np.diff(q, axis=0), key=lambda v: np.hypot(*v))
        bearing = math.degrees(math.atan2(d[1], d[0])) % 180
        lay(p, WARM, bearing, [(stripes(p, bearing, 11.4, .95, 5), GREY)])
    for p in polygons(low, 1):
        rim = p - p.buffer(-.75)
        for tile in sh.get_parts(sh.box(*p.bounds)).tolist():
            for x0 in np.arange(tile.bounds[0], tile.bounds[2], 40):                  # the walk bends with the river
                q = p & sh.box(x0, tile.bounds[1], x0 + 40, tile.bounds[3])
                for part in polygons(q, .5):
                    c = np.asarray(sh.minimum_rotated_rectangle(part).exterior.coords)
                    d = max(np.diff(c, axis=0), key=lambda v: np.hypot(*v))
                    bearing = math.degrees(math.atan2(d[1], d[0])) % 180
                    lay(part, CONCRETE, bearing, [(rim & part, GREY), (stripes(part, bearing, 9.5, .62, 4), GREY)])
    return out


def treads(stairs):
    """[(outline, level)]: the terrain in steps of RISE."""
    import contourpy
    out = []
    for p in polygons(stairs):
        x0, z0, x1, z1 = p.bounds
        xs, zs = np.arange(x0 - 1, x1 + 1.25, .25), np.arange(z0 - 1, z1 + 1.25, .25)
        X, Z = np.meshgrid(xs, zs)
        Y = W.th_v(X.ravel(), Z.ravel()).reshape(X.shape)
        fill = contourpy.contour_generator(xs, zs, Y, fill_type="OuterOffset")
        inside = sh.contains_xy(p, X, Z)
        for k in range(math.floor(Y[inside].min() / RISE) - 1, math.floor(Y[inside].max() / RISE) + 2):
            pts, offs = fill.filled(k * RISE, (k + 1) * RISE)
            g = sh.union_all([sh.make_valid(sh.Polygon(q[o[0]:o[1]], [q[a:b] for a, b in zip(o[1:-1], o[2:])])) for q, o in zip(pts, offs)])
            for part in polygons(g & p, .02):
                out.append((part, k))
    return out


def triangles(p, size):
    """A polygon cut by a lattice, as triangles (n, 3, 2) facing up."""
    x0, z0, x1, z1 = p.bounds
    sh.prepare(p)
    grid = sh.box(*np.array([(x * size, z * size, (x + 1) * size, (z + 1) * size) for x in range(math.floor(x0 / size), math.floor(x1 / size) + 1)
                             for z in range(math.floor(z0 / size), math.floor(z1 / size) + 1)]).T)
    out = []
    for g in sh.get_parts(sh.intersection(grid[sh.intersects(p, grid)], p)).tolist():
        if g.geom_type != "Polygon" or g.area < 1e-4:
            continue
        g = sh.orient_polygons(g)
        rings = [np.asarray(r.coords)[:-1] for r in (g.exterior, *g.interiors)]
        xy = np.concatenate(rings)
        out.append(xy[mapbox_earcut.triangulate_float64(xy, np.cumsum([len(r) for r in rings], dtype=np.uint32))].reshape(-1, 3, 2))
    t = np.concatenate(out) if out else np.empty((0, 3, 2))
    a, b = (t[:, 1] - t[:, 0]).T, (t[:, 2] - t[:, 0]).T
    turn = a[0] * b[1] - a[1] * b[0] > 0
    t[turn] = t[turn][:, ::-1]
    return t


def build():
    top, low, stairs = outlines()
    big = next(sh.make_valid(sh.Polygon(a["outer"])) for a in W.areas if a.get("id") == 22063733)
    top = top - (big & STREETS["makedonija"])               # laid by centar_makedonija.py
    flat = pattern(top, low)
    steps = treads(stairs)
    S, made = W.chunk, []
    quay = cells([1, 2, 3, 4, 5]).buffer(2)
    for kx in range(math.floor(200 / S), math.floor(760 / S) + 1):
        for kz in range(math.floor(-130 / S), math.floor(470 / S) + 1):
            box = sh.box(kx * S, kz * S, kx * S + S, kz * S + S)
            cx, cz = kx * S + S / 2, kz * S + S / 2
            m, pave = MeshBuilder(), []

            def tris(t, y, colour, bearing):
                v = np.column_stack((t[:, :, 0].ravel() - cx, y, t[:, :, 1].ravel() - cz))
                m.add_mesh(v, np.arange(len(v)).reshape(-1, 3), colour, light=int(round(bearing)) % 180)

            for area, colour, bearing in flat:
                g = area & box
                for size, part in ((1., g & quay), (2.5, g - quay)):
                    for p in polygons(g if size == 1. and g.within(quay) else part, .003):
                        t = triangles(p, size)
                        tris(t, np.full(t.shape[0] * 3, paving.LIFT / 100), colour, bearing)
            for p in polygons((top | low | FOUNTAIN) & box):
                pave.append([[[round(a, 2) for a in q] for q in r.coords] for r in (p.exterior, *p.interiors)])
            for area, k in steps:
                for p in polygons(area & box, .003):
                    t = triangles(p, 1.)
                    ground = W.th_v(t[:, :, 0].ravel(), t[:, :, 1].ravel())
                    y = paving.tread(k, RISE)
                    tris(t, y - ground, WARM, AXIS)
                    c = np.asarray(p.exterior.coords)                       # risers: a skirt round every tread
                    a, b = c[:-1], c[1:]
                    q = np.stack((a, b, b, a, b, a), 1).reshape(-1, 2)
                    g = W.th_v(*q.T)
                    h = np.tile([y, y, y - RISE - .06, y, y - RISE - .06, y - RISE - .06], len(a))
                    if p.exterior.is_ccw:
                        q, g, h = (np.asarray(e).reshape(-1, 3, *np.shape(e)[1:])[:, ::-1].reshape(np.shape(e)) for e in (q, g, h))
                    v = np.column_stack((q[:, 0] - cx, h - g, q[:, 1] - cz))
                    m.add_mesh(v, np.arange(len(v)).reshape(-1, 3), RISER)
            flights = [[[[round(a, 2) for a in q] for q in r.coords] for r in (p.exterior, *p.interiors)] for p in polygons(stairs & box)]
            if not pave and not flights:
                continue
            m.max_light = 179
            name = f"osm_square_ground_{kx}_{kz}"
            write_ultra_asset(m, name, cx, cz, list(box.exterior.coords)[:-1], address="Плоштад Македонија и кејот", status="centar_ground",
                              elevation_mode="conform", extra={"pave": pave, "stairs": {"rise": RISE, "rings": flights},
                                     "hide": [{"ring": [[round(a, 1) for a in q] for q in p.buffer(.8).simplify(.3).exterior.coords], "above": -.5}
                                              for p in polygons(stairs & box)]})
            made.append(name)
    print(f"{len(made)} parts, paving {top.area + low.area:.0f} m2, stairs {stairs.area:.0f} m2, {len(steps)} treads")
    return top, low, stairs


def main():
    global W, OLD_RIVER, BANK
    import os
    os.environ["SK242_ULTRA_BLD"] = "0"
    path = sys.argv[sys.argv.index("--world") + 1] if "--world" in sys.argv else ROOT / "data" / "cache" / "world"
    import world
    W = world.World(str(path))
    OLD_RIVER = cells([1, 2, 3, 4, 5])
    quay, = json.loads((ROOT / "assets/buildings/osm_square_0_quay/manifest.json").read_text(encoding="utf-8"))
    BANK = quay["bank"]
    paving.embank(W, [quay])
    centar_gtc.river.W = W
    build()


if __name__ == "__main__":
    main()
