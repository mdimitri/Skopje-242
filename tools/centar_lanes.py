"""Stone lanes of the Old Bazaar on the terrain, between the houses of tools/centar_bazaar.py.

Setts follow the bearing of their lane, a line of larger slabs marks the gutter in the middle. Same assets as the squares
(tools/centar_ground.py); the order of red and blue is swapped in the mesh, which tells gl3d.SOLID_FS to draw old setts.

    python tools/centar_lanes.py [--world data/cache/world]
"""
import json
import math
import os
import sys

import numpy as np
import shapely as sh

import centar_ground as ground
from centar_buildings import ROOT
from centar_ground import polygons, triangles
from square_kit import MeshBuilder, write_ultra_asset
import paving

ZONE = sh.Polygon([(600, -204), (838, -204), (838, -262), (846, -330), (800, -352), (822, -425), (875, -520), (900, -545), (938, -570), (938, -655),
                   (775, -655), (775, -545), (735, -535), (690, -548), (660, -530), (690, -470), (640, -440), (596, -330), (590, -240)])
SETT, GUTTER = (186, 176, 156), (150, 143, 130)              # warm limestone, worn in the middle


def lanes(W):
    """[(outline, colour, bearing)] of the walked ground of the bazaar."""
    houses = sh.union_all([sh.make_valid(sh.Polygon(b["ring"])) for b in W.buildings if ZONE.intersects(sh.box(*b["bb"]))]).buffer(-.35)
    drive = sh.union_all([sh.LineString(r["pts"]).buffer(r["w"]/2+3.4, cap_style="flat") for r in W.roads if r["drive"] and not r["tunnel"]
                          and ZONE.intersects(sh.LineString(r["pts"]))])
    green = sh.union_all([sh.make_valid(sh.Polygon(a["outer"])) for a in W.areas if a["kind"] in ("park", "grass", "parking") and ZONE.intersects(sh.box(*a["bb"]))])
    pits = sh.union_all([sh.Point(t[0], t[1]).buffer(.7, quad_segs=3) for t, k in zip(W.trees, W.tree_keep) if k and t[3] != 255 and ZONE.contains(sh.Point(t[0], t[1]))])
    paths = [np.array(r["pts"], float) for r in W.roads if not r["drive"] and sh.LineString(r["pts"]).intersects(ZONE)]
    walk = sh.union_all([sh.LineString(p) for p in paths])
    area = (walk.buffer(11) & ZONE) - drive
    area = (area - houses).buffer(-.3).buffer(.3) - green - pits
    old = sh.union_all([sh.Polygon(p[0], p[1:]) for f in (ROOT / "assets/buildings").glob("osm_square_ground_*/manifest.json") if "lane" not in f.parent.name
                          for a in json.loads(f.read_text(encoding="utf-8")) for p in a.get("pave", ())])
    area = sh.union_all([p for p in polygons(area - old.buffer(.02)) if p.area > 6], grid_size=.002)
    segs, ways = [], []
    for p in paths:
        for a, b in zip(p, p[1:]):
            n = max(1, math.ceil(np.hypot(*(b-a))/12))
            for k in range(n):
                segs.append(sh.LineString([a+(b-a)*k/n, a+(b-a)*(k+1)/n]))
                ways.append(math.degrees(math.atan2(*(b-a)[::-1])) % 180)
    # every place takes the bearing of the nearest lane: cells of a Voronoi diagram of points along them
    pts, kind = {}, {}
    for s, way in zip(segs, ways):
        for t in np.arange(.4, s.length, 1.5) if s.length > 1 else (s.length/2,):
            p = s.interpolate(t)
            pts[round(p.x*4), round(p.y*4)] = p, round(way/7.5)*7.5 % 180
    pts = list(pts.values())
    tree = sh.STRtree([p for p, _ in pts])
    for c in sh.get_parts(sh.voronoi_polygons(sh.MultiPoint([p for p, _ in pts]), extend_to=ZONE)):
        kind.setdefault(pts[tree.query(c, predicate="contains")[0]][1], []).append(c.buffer(0))
    gutter = walk.buffer(.24, cap_style="flat") & area
    out = []
    for bearing, group in kind.items():
        part = sh.union_all(group, grid_size=.002) & area
        out += [(part & gutter, GUTTER, bearing), (part - gutter, SETT, (bearing+90) % 180)]
    return area, out


def build(W):
    area, flat = lanes(W)
    S, made = W.chunk, []
    x0, z0, x1, z1 = area.bounds
    for kx in range(math.floor(x0/S), math.floor(x1/S)+1):
        for kz in range(math.floor(z0/S), math.floor(z1/S)+1):
            box = sh.box(kx*S, kz*S, kx*S+S, kz*S+S)
            cx, cz = kx*S+S/2, kz*S+S/2
            m, pave = MeshBuilder(), [[[[round(a, 2) for a in q] for q in r.coords] for r in (p.exterior, *p.interiors)] for p in polygons(area & box)]
            if not pave:
                continue
            for part, colour, bearing in flat:
                for p in polygons(part & box, .003):
                    t = triangles(p, 2.5)
                    v = np.column_stack((t[:, :, 0].ravel()-cx, np.full(t.shape[0]*3, paving.LIFT/100), t[:, :, 1].ravel()-cz))
                    m.add_mesh(v, np.arange(len(v)).reshape(-1, 3), colour[::-1], light=int(round(bearing)) % 180)
            m.max_light = 179
            name = f"osm_square_ground_lane_{kx}_{kz}"
            write_ultra_asset(m, name, cx, cz, list(box.exterior.coords)[:-1], address="Стара чаршија", status="centar_ground",
                              elevation_mode="conform", extra={"pave": pave})
            made.append(name)
    print(f"{len(made)} parts, {area.area:.0f} m2")


if __name__ == "__main__":
    os.environ["SK242_ULTRA_BLD"] = "0"
    path = sys.argv[sys.argv.index("--world")+1] if "--world" in sys.argv else ROOT / "data" / "cache" / "world"
    import world
    ground.W = world.World(str(path))
    build(ground.W)
