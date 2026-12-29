"""Stone lanes of the Old Bazaar on the terrain, between the houses of tools/centar_bazaar.py.

Streets that the map calls paving_stones have flagstones in courses across them, the others cobbles of uneven shape; a line of
slabs marks the gutter in the middle, another one the shop fronts. Same assets as the squares
(tools/centar_ground.py); the order of red and blue is swapped in the mesh, which tells gl3d.SOLID_FS to draw cobbles.

    python tools/centar_lanes.py [--world data/cache/world]
"""
import json
import math
import os
import sys

import numpy as np
import shapely as sh

import centar_ground as ground
import centar_river as river
import centar_skenderbeg as skenderbeg
from centar_buildings import ROOT
from centar_ground import polygons, triangles
from square_kit import MeshBuilder, write_ultra_asset
import paving

ZONE = sh.Polygon([(600, -204), (838, -204), (838, -262), (846, -330), (800, -352), (822, -425), (875, -520), (900, -545), (938, -570), (938, -655),
                   (775, -655), (775, -545), (735, -535), (690, -548), (660, -530), (690, -470), (640, -440), (596, -330), (590, -240)])
SETT, GUTTER = (166, 157, 140), (140, 133, 121)              # warm limestone, worn in the middle
FLAG, PAVER, KERB = (204, 184, 160), (128, 126, 121), (176, 173, 167)
STEP, IRON = (190, 182, 166), (74, 73, 71)


def lanes(W):
    """[(outline, colour, bearing)] of the walked ground of the bazaar."""
    houses = sh.union_all([sh.make_valid(sh.Polygon(b["ring"])) for b in W.buildings if ZONE.intersects(sh.box(*b["bb"]))]).buffer(-.35)
    drive = sh.union_all([sh.LineString(r["pts"]).buffer(r["w"]/2+3.4, cap_style="flat") for r in W.roads if r["drive"] and not r["tunnel"]
                          and ZONE.intersects(sh.LineString(r["pts"]))])
    green = sh.union_all([sh.make_valid(sh.Polygon(a["outer"])) for a in W.areas if a["kind"] in ("park", "grass", "parking") and ZONE.intersects(sh.box(*a["bb"]))])
    pits = sh.union_all([sh.Point(t[0], t[1]).buffer(.7, quad_segs=3) for t, k in zip(W.trees, W.tree_keep) if k and t[3] != 255 and ZONE.contains(sh.Point(t[0], t[1]))])
    paths = [(np.array(r["pts"], float), r.get("id")) for r in W.roads if not r["drive"] and sh.LineString(r["pts"]).intersects(ZONE)]
    walk = sh.union_all([sh.LineString(p) for p, _ in paths])
    area = (walk.buffer(11) & ZONE) - drive
    over = sh.union_all([sh.Polygon(skenderbeg.SQUARE), skenderbeg.west_plaza(), *(sh.LineString(u["pts"]).buffer(u["hw"]+1.7) for u in W.underpass)])
    area = (area - houses - over).buffer(-.3).buffer(.3) - green - pits
    old = sh.union_all([sh.Polygon(p[0], p[1:]) for f in (ROOT / "assets/buildings").glob("osm_square_ground_*/manifest.json") if "lane" not in f.parent.name
                          for a in json.loads(f.read_text(encoding="utf-8")) for p in a.get("pave", ())])
    area = sh.union_all([p for p in polygons(area - old.buffer(.02)) if p.area > 6], grid_size=.002)
    court, stones = squares(W, houses, pits)
    area = sh.union_all([p for p in polygons(area - court.buffer(.02)) if p.area > 6], grid_size=.002)
    surface = {e["id"]: e["tags"].get("surface") for e in json.loads((ROOT / "data/osm/roads.json").read_text(encoding="utf-8"))["elements"] if "tags" in e}
    segs, ways = [], []
    for p, way in paths:
        tiled = surface.get(way) == "paving_stones"
        for a, b in zip(p, p[1:]):
            n = max(1, math.ceil(np.hypot(*(b-a))/12))
            for k in range(n):
                segs.append(sh.LineString([a+(b-a)*k/n, a+(b-a)*(k+1)/n]))
                ways.append((math.degrees(math.atan2(*(b-a)[::-1])) % 180, tiled))
    # every place takes the bearing of the nearest lane: cells of a Voronoi diagram of points along them
    pts, kind = {}, {}
    for s, way in zip(segs, ways):
        for t in np.arange(.4, s.length, 1.5) if s.length > 1 else (s.length/2,):
            p = s.interpolate(t)
            pts[round(p.x*4), round(p.y*4)] = p, (round(way[0]/7.5)*7.5 % 180, way[1])
    pts = list(pts.values())
    tree = sh.STRtree([p for p, _ in pts])
    for c in sh.get_parts(sh.voronoi_polygons(sh.MultiPoint([p for p, _ in pts]), extend_to=ZONE)):
        kind.setdefault(pts[tree.query(c, predicate="contains")[0]][1], []).append(c.buffer(0))
    front = houses.buffer(.95, join_style="mitre") & area                # a course of long slabs before the shops
    gutter = walk.buffer(.24, cap_style="flat") & area
    out = []
    flags = sh.union_all([g for (_, tiled), group in kind.items() if tiled for g in group], grid_size=.002)
    flags = flags.buffer(1.5).buffer(-3.2).buffer(1.7).simplify(.3)                      # an even border between the two, with a course of slabs
    seam = (flags.boundary.buffer(.2) & area) - front
    cells = {}
    for (bearing, _), group in kind.items():
        cells.setdefault(bearing, []).extend(group)
    for bearing, group in cells.items():
        part = (sh.union_all(group, grid_size=.002) & area) - seam
        out.append((part & front, STEP, bearing))
        for g, line, stone in (((part - front) & flags, GUTTER, FLAG), ((part - front) - flags, GUTTER[::-1], SETT[::-1])):
            out += [(g & gutter, line, bearing), (g - gutter, stone, (bearing+90) % 180)]
    out.append((seam, STEP, 0))
    # covers of the drains in the gutter and of the shafts beside it
    iron, k = [], 0
    for line in sh.get_parts(sh.line_merge(walk)):
        for t in np.arange(7., line.length-3., 17.):
            p, q = line.interpolate(t), line.interpolate(t+.5)
            d = np.array([q.x-p.x, q.y-p.y])/max(math.dist((p.x, p.y), (q.x, q.y)), .01)
            k += 1
            c = np.array([p.x, p.y])+np.array([-d[1], d[0]])*(1.3 if k % 3 == 0 else 0)
            iron.append(sh.Point(*c).buffer(.33, quad_segs=4) if k % 3 == 0 else sh.Polygon([c-d*.3-d[::-1]*(-.2, .2), c+d*.3-d[::-1]*(-.2, .2), c+d*.3+d[::-1]*(-.2, .2), c-d*.3+d[::-1]*(-.2, .2)]))
    iron = sh.union_all(iron) & area - front
    out = [(g - iron, c, b) for g, c, b in out] + [(iron, IRON, 0)]
    return area | court, out + stones


def squares(W, houses, pits):
    """Skenderbeg Square at street level (centar_skenderbeg.py): large flags in the court and under the pavilion, small dark
    pavers before the mosaic and towards the car park, setts on the west side -> (outline, [(outline, colour, bearing)])."""
    raised = sh.Polygon(skenderbeg.SQUARE)
    slab = sh.union_all([sh.LineString(u["pts"]).buffer(u["hw"]-.05, cap_style="flat") for u in W.underpass])
    outer = next(sh.make_valid(sh.Polygon(a["outer"])) for a in W.areas if a.get("id") == 585158922)
    court = (outer | sh.Polygon(skenderbeg.TERRACE) | sh.Polygon([(742, -210), (802, -210), (802, -197), (742, -203)])).buffer(1.2, join_style="mitre")
    west = next(sh.make_valid(sh.Polygon(a["outer"])) for a in W.areas if a.get("id") == 1559869022).buffer(.5) | sh.box(626, -232, 662, -219)
    south = sh.LineString([(633., -181.2), (676.8, -176.2), (781.1, -164.)]).buffer(3.2, cap_style="flat") | sh.box(752, -167, 773, -161)
    taken, out = sh.union_all([raised, slab, skenderbeg.west_plaza(), houses, pits]), []
    dark = sh.Polygon([(758.5, -204.5), (787, -198), (804, -198), (804, -242), (793, -242), (792, -212), (758.5, -214.5)])
    for part, colour, bearing in ((court & dark, PAVER[::-1], 8), (court - dark, FLAG, 82), (west, SETT[::-1], 98), (south, KERB, 8)):
        part = (part - taken).buffer(-.05).buffer(.05)
        taken = taken | part
        out.append((sh.union_all(polygons(part, .5), grid_size=.002), colour, bearing))
    return sh.union_all([p for p, _, _ in out], grid_size=.002), out


def build(W):
    area, flat = lanes(W)
    S, made = W.chunk, []
    x0, z0, x1, z1 = area.bounds
    for kx in range(math.floor(x0/S), math.floor(x1/S)+1):
        for kz in range(math.floor(z0/S), math.floor(z1/S)+1):
            box = sh.box(kx*S, kz*S, kx*S+S, kz*S+S)
            cx, cz = kx*S+S/2, kz*S+S/2
            m, pave = MeshBuilder(), [[[[round(a, 2) for a in q] for q in r.coords] for r in (p.exterior, *p.interiors)] for p in polygons(sh.set_precision(area & box, .01))]
            if not pave:
                continue
            for part, colour, bearing in flat:
                for p in polygons(part & box, .003):
                    t = triangles(p, 2.5)
                    v = np.column_stack((t[:, :, 0].ravel()-cx, np.full(t.shape[0]*3, paving.LIFT/100), t[:, :, 1].ravel()-cz))
                    m.add_mesh(v, np.arange(len(v)).reshape(-1, 3), colour, light=int(round(bearing)) % 180)
            m.max_light = 179
            name = f"osm_square_ground_lane_{kx}_{kz}"
            write_ultra_asset(m, name, cx, cz, list(box.exterior.coords)[:-1], address="Стара чаршија", status="centar_ground",
                              elevation_mode="conform", extra={"pave": pave})
            made.append(name)
    print(f"{len(made)} parts, {area.area:.0f} m2")


def lanterns(W):
    """Lanterns on cables from house to house, as they hang over the lanes, and iron posts with three of them on the open places."""
    near = [b for b in W.buildings if ZONE.intersects(sh.box(*b["bb"]))]
    rings = [sh.make_valid(sh.Polygon(b["ring"])) for b in near]
    tree, houses = sh.STRtree(rings), sh.union_all(rings)
    raised = sh.Polygon(skenderbeg.SQUARE) | sh.Polygon(skenderbeg.TERRACE)
    parts, done = {}, []
    walk = sh.line_merge(sh.union_all([sh.LineString(r["pts"]) for r in W.roads if r["cls"] == "pedestrian" and not r["bridge"] and ZONE.contains(sh.LineString(r["pts"]))]))
    for line in sh.get_parts(walk):
        for t in np.arange(9., line.length-4., 23.):
            p, q = line.interpolate(t), line.interpolate(t+.5)
            p, d = np.array([p.x, p.y]), np.array([q.x-p.x, q.y-p.y])*2
            if raised.distance(sh.Point(p)) < 6 or any(math.dist(p, o) < 13 for o in done):
                continue
            done.append(tuple(p))
            m = parts.setdefault((int(p[0]//W.chunk), int(p[1]//W.chunk)), river.Part(*p))
            y, ends = W.th(*p), []
            for n in (np.array([-d[1], d[0]]), np.array([d[1], -d[0]])):
                hit = sh.LineString([p, p+n*10]) & houses
                if not hit.is_empty:
                    a = np.array(min((c for g in sh.get_parts(hit) for c in g.coords), key=lambda c: math.dist(c, p)))
                    i = tree.query(sh.Point(a+n*.1), predicate="intersects")
                    ends.append((a, min(5.4, near[i[0]]["h"]-.7 if len(i) else 0.)))
            m.light += 1
            if len(ends) == 2 and min(h for _, h in ends) > 3.7:
                (a, ha), (b, hb) = ends
                x, z = (a+b)/2
                low = min(ha, hb)-.3+y
                m.pipe((a[0], y+ha, a[1]), (x, low, z), .012, .012, river.IRON, n=4, mat=1)
                m.pipe((x, low, z), (b[0], y+hb, b[1]), .012, .012, river.IRON, n=4, mat=1)
                m.turned(x, z, [(.02, low), (.03, low-.1), (.24, low-.24), (.2, low-.28)], river.IRON, n=6, smooth=False, mat=1)
                m.turned(x, z, [(.09, low-.72), (.18, low-.28)], river.LANTERN, n=6, smooth=False, mat=2, light=m.light, cap_top=False)
                m.turned(x, z, [(.02, low-.8), (.1, low-.74), (.1, low-.7)], river.IRON, n=6, smooth=False, mat=1)
                m.shine(x, low-.5, z)
            elif spot := river.nearest_free(*(p+np.array([-d[1], d[0]])*2.6), .6):
                river.lamp(m, spot[0], W.th(*spot)+paving.LIFT/100, spot[1], .4, h=4., arms=3)
    for (kx, kz), m in parts.items():
        if m.lamps:
            m.write(f"osm_square_bazaar_lanterns_{kx}_{kz}", list(sh.box(kx*W.chunk, kz*W.chunk, (kx+1)*W.chunk, (kz+1)*W.chunk).exterior.coords)[:-1], "Стара чаршија")
    print(len(done), "lanterns")


if __name__ == "__main__":
    os.environ["SK242_ULTRA_BLD"] = "0"
    path = sys.argv[sys.argv.index("--world")+1] if "--world" in sys.argv else ROOT / "data" / "cache" / "world"
    import world
    ground.W = world.World(str(path))
    river.W = ground.W
    build(ground.W)
    lanterns(ground.W)
