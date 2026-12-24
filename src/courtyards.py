"""Near-field apartment grounds. Coordinates in this module are (east, south)."""
import hashlib
import json
import startcache
import math
import os
from pathlib import Path
import random
import zlib
from functools import lru_cache

import mapbox_earcut
import numpy as np
import shapely as sh
import shapely.ops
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


@lru_cache(64)
def quad_uv(tile):
    # Four coordinated 4x4 sheets, packed into one draw call.
    u = tile % 4 + 4*((tile//16) % 2)
    v = (tile//4) % 4 + 4*(tile//32)
    return [((u+x)/8, (v+y)/8) for x, y in
            ((.04,.96), (.96,.96), (.96,.04), (.04,.96), (.96,.04), (.04,.04))]


class Mesh:
    def __init__(self):
        self.pos, self.uv, self.col = [], [], []
        self.palette = list(range(16))

    def sample(self, rng, slots):
        for slot in slots:
            self.palette[slot] = slot + 16*rng.randrange(4)

    def face(self, corners, tile, color=(255, 255, 255)):
        a, b, c, d = corners
        self.pos.extend((a, b, c, a, c, d))
        self.uv.extend(quad_uv(self.palette[tile] if tile < 16 else tile))
        self.col.extend([(*color, 255)]*6)

    def paving(self, shape):
        for p in parts(shape):
            rings = [np.asarray(r.coords)[:-1] for r in (p.exterior, *p.interiors)]
            xy = np.concatenate(rings)
            ends = np.cumsum(list(map(len, rings)), dtype=np.uint32)
            ix = mapbox_earcut.triangulate_float64(xy, ends).reshape(-1, 3)[:, ::-1]
            u, v = quad_uv(self.palette[0])[4]
            for x, z in xy[ix.ravel()]:
                self.pos.append((x, .037, z))
                self.uv.append((u - .11 * (x / 2 % 1), v + .11 * (z / 2 % 1)))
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

    def bush(self, x, z, radius, height, tile):
        # Tapered crown with a darker skirt.
        rings = []
        for h, r in ((.04, .68), (height*.58, 1), (height, .53)):
            rings.append([self.point(x+radius*r*math.cos(a), h, z+radius*r*math.sin(a))
                          for a in (0, 1.05, 2.1, 3.14, 4.19, 5.24)])
        for a, b, tone in ((rings[0], rings[1], 166), (rings[1], rings[2], 227)):
            for i in range(6):
                self.mesh.face((a[i-1], a[i], b[i], b[i-1]), tile, (tone,)*3)
        cap = rings[-1]
        self.mesh.face(cap[:4], tile)
        self.mesh.face([cap[3], cap[4], cap[5], cap[0]], tile)

    def canopy(self, length, reach, color):
        a, b = .14, length-.14
        panel = [self.point(a, 2.86, -1.08), self.point(b, 2.86, -1.08),
                 self.point(b, 2.35, reach), self.point(a, 2.35, reach)]
        self.mesh.face(panel, 11, color)
        self.mesh.face(panel[::-1], 11, tuple(int(c*.65) for c in color))
        self.box(a, reach, b-a, .04, 2.17, 2.36, 11, color)

    def stall(self, length, depth, kind, rng):
        self.box(0, 0, length, depth, .046, .046, 12)
        self.canopy(length, min(1.35, depth-.1), rng.choice(((255,255,255), (188,222,204))))
        width = (length-.28)/3
        self.box(.1, .08, length-.2, .54, .04, .65, 6)
        for j in range(3):
            x = .12+j*width
            self.box(x, .07, width-.02, .57, .65, .88, 6, lid=8+j if kind == 'market' else 6)
            if kind == 'shop':
                self.box(x+.04, .11, width-.1, .46, .88, rng.uniform(1, 1.41), rng.choice((6, 7)))
            if kind == 'cafe':
                self.box(x+.08, .14, width-.18, .4, .88, 1.18, 5)
        if depth > 1.6:
            for j in range(rng.randint(1, 3)):
                self.box(.15, .81, .61, .48, .04+j*.3, .34+j*.3, 6, lid=10 if kind == 'market' else 6)

    def garden(self, length, depth, rng):
        self.box(0, 0, length, depth, .043, .043, 3)
        gate = length > 2.6 and rng.random() < .18
        width = length-1 if gate else length
        style = rng.random()
        metal = rng.choice(((58, 76, 63), (61, 69, 73), (108, 70, 53)))
        if gate:
            self.box(width, 0, 1, depth, .055, .055, 0)
            self.box(width+.04, depth-.13, .92, .07, .08, 1.04, rng.choice((6, 7)))
            self.box(width+.12, depth-.07, .15, .06, .82, .86, 15, metal)
        self.box(0, depth-.2, width, .2, -.08, .7, 1, lid=0)
        if style < .64:
            green = rng.randrange(184, 255)
            self.box(0, depth-.31, width, .42, .69, rng.uniform(1.09, 1.28), 2, (green, 232, green))
        elif style < .91:
            for x in (.02, width-.09):
                self.box(x, depth-.14, .07, .08, .69, 1.27, 15, metal)
            for h in (.79, .98, 1.17):
                self.box(0, depth-.12, width, .046, h, h+.062, 6 if style < .78 else 15,
                         (255,)*3 if style < .78 else metal)
        if depth > 1 and rng.random() < .73:
            tile = rng.choice((2, 4, 4, 5))
            count = rng.randint(2, 4)
            for j in range(count):
                self.bush((j+rng.uniform(.42, .58))*width/count, rng.uniform(.48, depth-.76),
                          min(rng.uniform(.28, .46), width/(2*count)), rng.uniform(.38, .93), tile)


def poi_path():
    folder = Path(os.environ.get('SK242_OSM_DIR') or Path(__file__).resolve().parents[1]/'data'/'osm')
    return folder/'map_pois.json'


@lru_cache(1)
def businesses():
    try:
        pois = json.loads(poi_path().read_text('utf8'))
    except (OSError, ValueError):
        pois = []
    points, kinds = [], []
    for x, z, kind, name in pois:
        if kind in ('shop', 'market', 'cafe', 'food', 'school', 'worship', 'public', 'health', 'culture'):
            points.append(sh.Point(x, z))
            if kind == 'shop' and any(s in name.lower() for s in ('маркет', 'кам ', 'веро', 'market', 'тинекс', 'стокомак')):
                kind = 'market'
            kinds.append('cafe' if kind == 'food' else kind)
    return sh.STRtree(points), kinds


def frontage(shape):
    points, kinds = businesses()
    nearby = points.query(shape, predicate='dwithin', distance=4)
    if len(nearby):
        j = min(nearby, key=lambda ix: (shape.distance(points.geometries[ix]), ix))
        return points.geometries[j], kinds[j]
    return None, None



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
        if not (85 <= b['area'] <= 3200 and b['h'] >= 4):
            continue
        shape = footprint(w, i)
        if shape.is_empty:
            continue
        point, kind = frontage(shape)
        if kind in ('school', 'worship', 'public', 'health', 'culture'):
            continue
        if not kind and (b['h'] < 9 or b['area'] < 120):
            continue
        storefront = sh.ops.nearest_points(shape.boundary, point)[0] if kind else None
        blocked = obstacles(w, i, shape, 6)
        walk = shape.buffer(1, join_style=2, mitre_limit=1.5)
        finishes = random.Random(179*i+13)
        mesh.sample(finishes, range(15))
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
                    if k == lengths.argmax() and j == n//2:
                        continue
                    a = ring[k] + j*step*np.array([u, v])
                    bay = Bay(mesh, a, (u, v))
                    shop = kind and storefront.distance(sh.Point(bay.point(step/2, 0, -1)[::2])) < 7
                    if not shop and rng.random() < (.76 if tower else .13):
                        continue
                    for depth in (2.55, 1.65, .75):
                        lot = sh.Polygon([bay.point(s, 0, t)[::2] for s, t in
                                          ((.01, 0), (step-.01, 0), (step-.01, depth+.15), (.01, depth+.15))])
                        if not occupied.intersects(lot) and not sh.intersects(lot, lots).any():
                            mesh.sample(finishes, (2, 4, 5, 6, 7, 8, 9, 10, 11))
                            awning = shop or (not tower and rng.random() < .12)
                            if awning:
                                # Both brackets must meet a real wall, including on inset facades.
                                awning = all(shape.contains(sh.Point(bay.point(s, 0, -1.08)[::2]))
                                             for s in (.14, step-.14))
                            if shop and awning:
                                bay.stall(step, depth, kind, rng)
                            elif not shop:
                                bay.garden(step, depth, rng)
                                if awning:
                                    bay.canopy(step, .24, (255, 246, 222))
                            lots.append(lot)
                            break
    return mesh.arrays(w)


def cached(w, key):
    if not hasattr(w, '_yard_signature'):
        digest = hashlib.sha256(Path(__file__).read_bytes())
        digest.update(repr(getattr(w, 'ultra_roofs', {})).encode())
        if poi_path().exists():
            digest.update(poi_path().read_bytes())
        w._yard_signature = digest.digest()
    return startcache.cached(w, f'yards_{key[0]}_{key[1]}', (), lambda: build(w, key), w._yard_signature)
