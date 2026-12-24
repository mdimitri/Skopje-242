"""Near-field apartment grounds. Coordinates in this module are (east, south)."""
import math
import random
import zlib
from functools import lru_cache

import mapbox_earcut
import numpy as np
import shapely as sh
from shapely.geometry.polygon import orient


@lru_cache(256)
def section(asset):
    """Project the ground slab and close thin wall seams across a sill-height cut."""
    path, (offset, count), _, _, dx, dz = asset
    t = np.memmap(path, 'f', 'r', offset=offset, shape=(count // 3, 3, 3))
    y = t[:, :, 1]
    lo, hi = y.min(1), y.max(1)
    slab = t[hi < .32][:, :, [0, 2]]
    u, v = slab[:, 1]-slab[:, 0], slab[:, 2]-slab[:, 0]
    slab = slab[np.abs(u[:, 0]*v[:, 1] - u[:, 1]*v[:, 0]) > .12]
    shell = sh.union_all(sh.polygons(slab + (dx, dz)))
    if shell.area < .28 * np.prod(np.ptp(t[:, :, [0, 2]], axis=(0, 1))):
        walls = t[(lo < .65) & (hi >= .65)][:, :, [0, 2]]
        lines = sh.linestrings(walls + (dx, dz))
        shell = shell.union(sh.build_area(sh.union_all(lines)))
    return shell.buffer(.12, join_style=2).buffer(-.12, join_style=2).simplify(.12)


def footprint(w, i):
    b = w.buildings[i]
    asset = getattr(w, 'ultra_roofs', {}).get(i)
    if asset:
        shape = section((asset[0], tuple(asset[1]), *asset[2:]))
        if shape.area > .3 * b['area']:
            return shape
    return sh.Polygon(b['ring']).buffer(0)


def parts(shape):
    return [p for p in sh.get_parts(shape) if p.geom_type == 'Polygon' and p.area > .01]


class Mesh:
    def __init__(self):
        self.pos, self.uv, self.col = [], [], []

    def face(self, corners, tile, color=(255, 255, 255)):
        # Clockwise in plan gives an upward normal in the game's Y-up coordinates.
        for i in (0, 1, 2, 0, 2, 3):
            self.pos.append(corners[i])
            self.uv.append(((tile % 4 + (.96 if i in (1, 2) else .04)) / 4,
                            (tile // 4 + (.96 if i < 2 else .04)) / 4))
            self.col.append((*color, 255))

    def paving(self, shape):
        for p in parts(shape):
            rings = [np.asarray(r.coords)[:-1] for r in (p.exterior, *p.interiors)]
            xy = np.concatenate(rings)
            ends = np.cumsum(list(map(len, rings)), dtype=np.uint32)
            ix = mapbox_earcut.triangulate_float64(xy, ends).reshape(-1, 3)[:, ::-1]
            for x, z in xy[ix.ravel()]:
                self.pos.append((x, .037, z))
                self.uv.append((.015 + .22 * (x / 2 % 1), .015 + .22 * (z / 2 % 1)))
                self.col.append((242, 240, 233, 255))

    def arrays(self, w):
        if self.pos:
            p = np.asarray(self.pos, 'f')
            p[:, 1] += w.th_v(p[:, 0], p[:, 2])
            return p, np.asarray(self.uv, 'f'), np.asarray(self.col, 'B')


class Bay:
    """Local x along frontage, z out toward the street."""
    def __init__(self, mesh, a, direction):
        self.mesh = mesh
        self.x, self.z = a
        self.u, self.v = direction

    def point(self, x, h, z):
        return self.x + x*self.u + z*self.v, h, self.z + x*self.v - z*self.u

    def box(self, x, z, width, depth, bottom, top, tile, color=(255, 255, 255), lid=None):
        ring = [(x, z), (x+width, z), (x+width, z+depth), (x, z+depth)]
        a = [self.point(i, bottom, j) for i, j in ring]
        b = [self.point(i, top, j) for i, j in ring]
        self.mesh.face(b, tile if lid is None else lid, color)
        if top > bottom:
            for i, shade in enumerate((.76, .83, .92, .8)):
                j = (i+1) % 4
                self.mesh.face((a[i], a[j], b[j], b[i]), tile, tuple(int(c*shade) for c in color))

    def garden(self, length, depth, rng):
        self.box(0, 0, length, depth, .043, .043, 3)
        self.box(0, depth-.2, length, .2, -.08, .7, 1, lid=0)
        if rng.random() < .78:
            green = rng.randrange(184, 255)
            self.box(0, depth-.31, length, .42, .69, rng.uniform(1.09, 1.28), 2, (green, 232, green))
        if depth > 1 and rng.random() < .68:
            self.box(.15, .16, length-.3, .46, .04, rng.uniform(.26, .57), rng.choice((4, 5)))


@lru_cache(16)
def tile_data(data):
    return np.frombuffer(zlib.decompress(data), 'B').reshape(600, 600)


def street_cells(w, bounds):
    # Compress consecutive occupied half-metre cells into horizontal runs.
    x, z, X, Z = np.floor(np.array(bounds)*2).astype(int)
    for tx in range(x//600, X//600+1):
        for tz in range(z//600, Z//600+1):
            data = w.road_surface_tiles.get((tx, tz))
            if not data:
                continue
            a, b = max(x, tx*600), max(z, tz*600)
            mask = tile_data(data)[b-tz*600:Z-tz*600+1, a-tx*600:X-tx*600+1] != 0
            rows, edges = np.nonzero(np.diff(mask, axis=1, prepend=False, append=False))
            if len(rows):
                yield from sh.box((edges[::2]+a)/2, (rows[::2]+b)/2,
                                  (edges[1::2]+a)/2, (rows[::2]+b+1)/2)


def nearby(w, bounds):
    x, z, X, Z = (math.floor(v/w.chunk) for v in bounds)
    return [w.chunks.get((i, j), {}) for i in range(x, X+1) for j in range(z, Z+1)]


def obstacles(w, i, shape, margin):
    region = sh.box(*shape.bounds).buffer(margin)
    chunks = nearby(w, region.bounds)
    blocked = list(street_cells(w, region.bounds))
    for j in sorted({j for c in chunks for j in c.get('b', [])} - {i}):
        if region.intersects(sh.box(*w.buildings[j]['bb'])):
            other = footprint(w, j)
            blocked.append(other.buffer(1.1))
    if not hasattr(w, '_yard_parked'):
        w._yard_parked = sh.STRtree(sh.points(np.asarray([car[:2] for car in w.parked]).reshape(-1, 2)))
    cars = w._yard_parked
    blocked.extend(sh.buffer(cars.geometries[cars.query(region)], 2.6, quad_segs=3))
    roads = sorted({j for c in chunks for j, _ in c.get('r', [])})
    x, z, X, Z = region.bounds
    for j in roads:
        r = w.roads[j]
        if r.get('bridge') or r.get('tunnel'):
            continue
        pad = r['w']/2 + 1
        if not any(x-pad <= a <= X+pad and z-pad <= b <= Z+pad for a, b in r['pts']) and w.road_surface_tiles and not r.get('worn'):
            continue
        line = sh.LineString(r['pts'])
        width = r['w']/2 + (.95 if r.get('worn') == 'door' else .32)
        if line.dwithin(region, width):
            blocked.append(line.buffer(width, quad_segs=2))
    ids = sorted({j for c in chunks for j in c.get('t', [])})
    if ids:
        trees = sh.points(w.trees[ids, :2])
        blocked.extend(sh.buffer(trees[sh.intersects(region, trees)], .38, quad_segs=2))
    return sh.union_all(blocked)


def build(w, key):
    mesh = Mesh()
    for i in w.chunks[key]['b']:
        b = w.buildings[i]
        x, z, X, Z = b['bb']
        if (math.floor((x+X)/2/w.chunk), math.floor((z+Z)/2/w.chunk)) != key:
            continue
        if not (120 <= b['area'] <= 3200 and b['h'] >= 9):
            continue
        shape = footprint(w, i)
        if shape.is_empty:
            continue
        blocked = obstacles(w, i, shape, 6)
        walk = shape.buffer(1, join_style=2, mitre_limit=1.5)
        mesh.paving(walk.difference(shape).difference(blocked))
        rng = random.Random(i*242)
        tower = b['h'] > 35
        occupied = blocked.union(walk.buffer(-.02))
        sh.prepare(occupied)
        lots = []
        for p in parts(walk):
            ring = np.asarray(orient(p).exterior.coords)
            edges = np.diff(ring, axis=0)
            lengths = np.linalg.norm(edges, axis=1)
            for k, length in enumerate(lengths):
                if length < 2.2:
                    continue
                u, v = edges[k]/length
                n = math.ceil(length/3.6)
                step = length/n
                for j in range(n):
                    if (k == lengths.argmax() and j == n//2) or rng.random() < (.76 if tower else .13):
                        continue
                    a = ring[k] + j*step*np.array([u, v])
                    bay = Bay(mesh, a, (u, v))
                    for depth in (2.55, 1.65, .75):
                        lot = sh.Polygon([bay.point(s, 0, t)[::2] for s, t in
                                          ((.01, 0), (step-.01, 0), (step-.01, depth+.15), (.01, depth+.15))])
                        if not occupied.intersects(lot) and not sh.intersects(lot, lots).any():
                            bay.garden(step, depth, rng)
                            lots.append(lot)
                            break
    return mesh.arrays(w)
