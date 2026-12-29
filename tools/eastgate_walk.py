"""Pedestrian approach to East Gate from Belasica. Run after eastgate_mall.
Torax 20240109_120822 and 20240109_115740: steel portal, timber-colour
paving between graphite edges, vertical fins and charcoal waste bin.
Clear-span depth estimated from photos. Keep the centre open year round.
"""

import json
import pickle
import sys
from pathlib import Path
import numpy as np
import shapely as sh

sys.path[:0] = ["src", "tools"]
import world, paving
from centar_ground import triangles, polygons
from centar_river import Part
from square_kit import MeshBuilder, write_ultra_asset

ROOT = Path("assets/buildings")
LABEL = dict(address="Беласица", district="Гази Баба", status="East Gate pedestrian link")
IVORY = (225, 223, 213)
DARK = (43, 47, 51)
STEEL = (140, 150, 156)


def generate(out=ROOT):
    w = world.World.__new__(world.World)
    for k in ("meta", "terrain", "props", "surf", "roads"):
        with open("data/cache/world/" + k + ".pkl", "rb") as f:
            vars(w).update(pickle.load(f))
    w._load_terrain()
    w._road_surface_cache = {}
    w._rs_last = (None, None)
    (a,) = json.loads((ROOT / "osm_square_eastgate_plaza" / "manifest.json").read_text("utf8"))
    paved = sh.union_all([sh.Polygon(r[0], r[1:]) for r in a["pave"]])
    # Stop at the existing footpath and reuse the strips already laid by the mall.
    x, z = np.mgrid[1870:1899:0.5, -63:-43:0.5].reshape(2, -1)
    used = [bool(w._road_surface_height(u + 0.25, v + 0.25)) for u, v in zip(x, z)]
    streets = sh.union_all(sh.box(x[used], z[used], x[used] + 0.5, z[used] + 0.5))
    area = sh.Polygon([(1878, -62), (1887, -62), (1887, -44), (1870, -44)]) - streets - paved
    area = max(sh.get_parts(area), key=lambda p: p.area)
    assert area.intersection(streets | paved).area < 0.001
    print("New plaza link", area.bounds, area.area)
    mat = MeshBuilder()
    origin = (1886.0, -53.0)
    central = area & sh.box(1870, -59.24, 1887, -47.7)
    for slab, color in [(central, (191, 162, 129)), (area - central, (107, 107, 105))]:
        for poly in polygons(slab, 0.002):
            t = triangles(poly, 1.0).reshape(-1, 3, 2)
            v = t[np.abs(np.linalg.det(t[:, 1:] - t[:, :1])) > 1e-4].reshape(-1, 2) - origin
            if len(v):
                pos = np.column_stack([v[:, 0], np.full(len(v), paving.LIFT / 100), v[:, 1]])
                mat.add_mesh(pos, np.arange(len(v)).reshape(-1, 3), color, light=100)
    outline = [[list(r.coords) for r in (p.exterior, *p.interiors)] for p in polygons(area)]
    write_ultra_asset(
        mat,
        "osm_square_eastgate_walk",
        *origin,
        list(area.envelope.exterior.coords)[:-1],
        out_root=out,
        elevation_mode="conform",
        extra={"pave": outline},
        **LABEL,
    )
    m = Part(*origin)

    def ground(u, v):
        return w.th(u, v) + paving.LIFT / 100

    def support(u, v, r, h):
        assert paved.contains(sh.Point(u, v).buffer(r))
        assert not streets.intersects(sh.Point(u, v).buffer(r))
        assert all(np.hypot(u - x, v - z) > r + min(s, 0.65) for x, z, s, _ in w.trees)
        m.solid(u, v, r, ground(u, v) - 0.15, h)

    west, east = 1888.15, 1898.18
    north, south = -59.47, -47.47
    top = 11.46
    # Open steelwork and glass canopy. Uprights meet the sloped pavement.
    lamps = []
    for z in [north, south]:
        y = ground(west, z)
        support(west, z, 0.34, top)
        m.block(west, (top + y) / 2, z, 0.49, top - y + 0.14, 0.49, IVORY)
        m.block(west, y + 0.12, z, 0.54, 0.27, 0.54, STEEL)
        for h in (3.17, 7.27, top):
            m.block((west + east) / 2, h, z, east - west, 0.22, 0.21, IVORY)
        for i in range(2):
            x = west + i * 5
            m.block(x + 5, 7.31, z, 0.14, 8.35, 0.15, IVORY)
            for h in (3.17, 7.27):
                m.pipe((x, h, z), (x + 5, h + 4.12, z), 0.075, 0.075, IVORY, n=6)
        for x in (west + 1.4, east - 1.6):
            m.block(x, 3, z, 0.5, 0.21, 0.36, DARK)
            m.light += 1
            m.block(x, 2.88, z, 0.43, 0.045, 0.29, (254, 231, 191), light=m.light)
            lamps.append((x, z, 2.85 - 6.5))
    for h in (3.17, 7.27, top):
        m.block(west, h, (north + south) / 2, 0.28, 0.32, 12.41, IVORY)
    for i in range(4):
        z = north + i * 3
        m.block(west, 7.31, z + 3, 0.13, 8.33, 0.13, IVORY)
        for h in (3.17, 7.27):
            m.pipe((west, h, z + 3 * (i % 2)), (west, h + 4.12, z + 3 * (1 - i % 2)), 0.079, 0.079, IVORY, n=6)
    for x in np.linspace(west + 0.2, east - 0.1, 9):
        m.block(x, top - 0.24, north + 6, 0.095, 0.21, 12, DARK)
    for z in np.linspace(north, south, 8):
        m.block((west + east) / 2, top - 0.14, z, east - west, 0.12, 0.09, DARK)
    m.face(
        [(x, top, z) for x, z in [(west, north), (east, north), (east, south), (west, south)]],
        (98, 145, 151),
        (0, 1, 0),
        mat=2,
        double_sided=True,
    )
    colors = [(245, 174, 38), (195, 92, 44), (87, 153, 79), (19, 120, 105), (53, 149, 164), (58, 103, 143)]
    for i in range(20):
        x = west + 0.65 + 0.45 * i
        for y in (1.45, 7.16):
            m.block(x, y, south + 0.29, 0.146, 4.81, 0.42, colors[min(i, 19 - i) * 6 // 10])
    # Entrance litter bin with recessed opening.
    x, z = west - 1.32, north
    y = ground(x, z)
    support(x, z, 0.34, y + 1.06)
    m.block(x, y + 0.375, z, 0.48, 0.78, 0.49, DARK)
    for u in (-0.212, 0.212):
        m.block(x + u, y + 0.89, z, 0.056, 0.28, 0.49, DARK)
    m.block(x, y + 1.05, z, 0.5, 0.065, 0.51, DARK)
    # Check pedestrian clearance at the centre, from the path across the portal.
    path = sh.LineString([(1877, -54), (1886, -53.7), (1898, -53.55)])
    print("Link clearance", min(path.distance(sh.Point(x, z)) - r for x, z, r, lo, hi in m.solids))
    print("Path to existing footpath", path.difference(paved | area))
    write_ultra_asset(
        m,
        "osm_square_eastgate_portal",
        *origin,
        list(sh.box(1886, -60, 1899, -46).exterior.coords)[:-1],
        out_root=out,
        elevation_mode="absolute",
        lamps=lamps,
        extra=dict(solids=m.solids),
        **LABEL,
    )


if __name__ == "__main__":
    generate()
