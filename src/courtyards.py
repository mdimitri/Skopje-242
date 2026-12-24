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

    def bench(self, x, z, rng):
        length = rng.uniform(1.55, 2.15)
        timber = rng.random() < .72
        for offset in (.16, length-.32):
            self.box(x+offset, z, .16, .48, 0, .39, 1)
        if timber:
            for j in range(3):
                self.box(x, z+.17*j, length, .15, .38, .46, 6)
            for offset in (.18, length-.26):
                self.box(x+offset, z-.04, .08, .08, .34, .94, 15, (62, 69, 66))
            for h in (.59, .79):
                self.box(x, z+.035, length, .07, h, h+.16, 6)
        else:
            self.box(x, z, length, .52, .35, .48, 0)

    def slope(self, x, z, width, run, start, end, tile, color):
        panel = [self.point(x, start, z), self.point(x+width, start, z),
                 self.point(x+width, end, z+run), self.point(x, end, z+run)]
        self.mesh.face(panel, tile, color)
        self.mesh.face(panel[::-1], tile, color)

    def playground(self, rng):
        red, blue, gold = (213, 68, 46), (39, 118, 163), (238, 178, 51)
        a, b, c = rng.sample((red, blue, gold, (76, 158, 95)), 3)
        for x in (2, 2.88):
            for z in (1.7, 2.58):
                self.box(x, z, .09, .09, 0, 2.3, 15, a)
            self.slope(x, 2.65, .09, 2.52, 1.53, .28, 15, b)
        self.box(2, 1.7, .97, .97, 1.26, 1.38, 6)
        for j in range(5):
            self.box(2.07, 1.66, .82, .09, .23+j*.22, .29+j*.22, 15, c)
        self.slope(2, 2.65, .97, 2.52, 1.38, .13, 15, c)
        self.box(2, 5.17, .97, .37, .08, .14, 15, c)
        for j in range(2):
            self.slope(1.86, 1.55+j*.62, 1.25, .62, 2.3+j*.44, 2.74-j*.44, 15, b)
        if rng.random() < .5:
            for x in (4.7, 7.7):
                self.box(x, 3, .11, .11, 0, 2.42, 15, b)
            self.box(4.65, 3, 3.2, .12, 2.4, 2.55, 15, a)
            for x in (5.16, 6.56):
                for u in (x, x+.56):
                    self.box(u, 3.04, .025, .025, .5, 2.4, 15, (66, 66, 60))
                self.box(x-.04, 2.91, .66, .29, .45, .54, 15, c)
        else:
            for j in range(5):
                self.box(4.6+.7*j, 3+rng.uniform(-.42, .42), .45, .45, 0,
                         rng.uniform(.25, .56), 15, rng.choice((a, b, c)))

    def basketball(self, rng):
        iron = (72, 81, 75)
        self.box(.4, .4, 9.2, 7.2, .07, .07, 13)
        self.box(4.91, .55, .18, .18, 0, 3.56, 15, iron)
        self.box(4.93, .66, .14, .75, 3.24, 3.39, 15, iron)
        self.box(4.1, 1.36, 1.8, .09, 2.88, 3.96, 15, rng.choice(((229, 222, 200), (185, 202, 205))))
        for x in (4.68, 5.28):
            self.box(x, 1.46, .04, .02, 3.04, 3.54, 15, iron)
        for h in (3.04, 3.5):
            self.box(4.68, 1.46, .64, .02, h, h+.04, 15, iron)
        self.box(4.94, 1.44, .12, .17, 3, 3.06, 15, (175, 55, 29))
        for j in range(12):
            u, v = math.cos(j*math.pi/6), math.sin(j*math.pi/6)
            rim = Bay(self.mesh, self.point(5+.23*u, 0, 1.82+.23*v)[::2],
                      (-self.u*v+self.v*u, -self.v*v-self.u*u))
            rim.box(-.07, -.02, .14, .04, 3, 3.05, 15, (209, 72, 32))

    def hut(self, pigeons, rng):
        if pigeons:
            for x in (.45, 2.4):
                self.box(x, .85, .12, .12, 0, 1.05, 6)
            self.box(.3, .34, 2.4, 1.14, 1, 2.14, 6)
            for h in (1.12, 1.63):
                self.box(.23, 1.47, 2.54, .28, h, h+.05, 6)
                for j in range(5):
                    self.box(.46+.44*j, 1.48, .22, .025, h+.06, h+.34, 15, (42, 39, 33))
            for j in range(2):
                self.slope(.12, .14+j*.76, 2.76, .76, 2.14+j*.44, 2.58-j*.44, 47, (255,)*3)
        else:
            self.box(.1, .1, 3.2, 2.2, -.08, 2.34, 1)
            self.box(0, 0, 3.4, 2.44, 2.32, 2.48, rng.choice((0, 63)))
            self.box(.39, 2.3, 2.62, .05, .09, 2.22, rng.choice((14, 46, 62)))

    def common(self, kind, rng):
        if kind in ('loft', 'transformer'):
            self.hut(kind == 'loft', rng)
            return
        if kind == 'bench':
            self.box(0, 0, 4, 2.5, .04, .04, 12)
            self.bench(.82, .7, rng)
            self.bush(3.43, .77, .44, rng.uniform(.6, 1.3), rng.choice((2, 4, 5)))
            return
        for x in range(5):
            for z in range(4):
                edge = x in (0, 4) or z in (0, 3)
                tile = 12 if edge else 3
                if kind == 'steps':
                    tile = 0
                elif kind == 'play' and not edge:
                    tile = rng.choice((29, 45, 61))
                self.box(2*x, 2*z, 2, 2, .045, .045, tile)
        if kind == 'hoop':
            self.basketball(rng)
        elif kind == 'play':
            self.playground(rng)
        elif kind == 'steps':
            for j in range(rng.randint(2, 4)):
                self.box(1+j*.35, 1+j*.84, 8-j*.7, .85, 0, 1.42-.37*j, 1, lid=0)
        elif kind == 'dogs':
            for x, z, u, v, length in ((1,1,1,0,8), (9,1,0,-1,6), (1,1,0,-1,6),
                                       (1,7,1,0,3.3), (5.7,7,1,0,3.3)):
                fence = Bay(self.mesh, self.point(x, 0, z)[::2],
                            (self.u*u+self.v*v, self.v*u-self.u*v))
                for j in range(5):
                    fence.box(j*length/4, 0, .08, .08, 0, 1.03, 6)
                for h in (.23, .56, .89):
                    fence.box(0, 0, length, .06, h, h+.09, 6)
            for j in range(2):
                self.slope(4.6, 2.25+j*1.6, .84, 1.6, .1+j, 1.1-j, 6, (255,)*3)
        else:
            for x in (2.65, 7.27):
                for j in range(5):
                    self.bush(x+rng.uniform(-.18, .18), 2.45+j*.76, rng.uniform(.31, .49),
                              rng.uniform(.36, 1.12), rng.choice((2, 2, 4, 5)))
            self.bench(3.85, 2.45, rng)
        if kind != 'hoop':
            self.bench(rng.choice((1.65, 6.1)), .24, rng)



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
            blocked.append(other.buffer(4.2 if i is None else 1.1))
    if not hasattr(w, '_yard_parked'):
        w._yard_parked = sh.STRtree(sh.points(np.asarray([car[:2] for car in w.parked]).reshape(-1, 2)))
    if not hasattr(w, '_yard_lamps'):
        w._yard_lamps = sh.STRtree(sh.points(np.asarray([lamp[:2] for lamp in getattr(w, 'lamps', [])]).reshape(-1, 2)))
    lamps = w._yard_lamps
    blocked.extend(sh.buffer(lamps.geometries[lamps.query(region)], .42, quad_segs=2))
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
    for j in sorted({j for c in chunks for j, _ in c.get('a', [])}):
        area = w.areas[j]
        if area['kind'] in ('water', 'parking', 'pitch', 'playground', 'cemetery', 'industrial'):
            if region.intersects(sh.box(*area['bb'])):
                blocked.append(sh.Polygon(area['outer']).buffer(0))
    for j in sorted({j for c in chunks for j, _ in c.get('rail', [])}):
        line = sh.LineString(w.rails[j]['pts'])
        if line.dwithin(region, 3):
            blocked.append(line.buffer(3))
    if i is None:
        return sh.STRtree(blocked)
    return sh.union_all(blocked)


def commons(w, key, mesh, homes):
    """Claim disjoint cells near blocks, fitting the largest viable use first."""
    if not homes:
        return
    x, z = (j*w.chunk for j in key)
    bounds = sh.box(x, z, x+w.chunk, z+w.chunk)
    free_test = obstacles(w, None, bounds, 1)
    rng = random.Random(key[0]*100003 + key[1]*541)
    sites = [(x+u, z+v) for u in np.arange(8, w.chunk-7, 16) for v in np.arange(8, w.chunk-7, 16)]
    rng.shuffle(sites)
    big = small = 0
    shapes = [shape for shape, _ in homes]
    for cx, cz in sites:
        distances = sh.distance(sh.Point(cx, cz), shapes)
        nearest = int(distances.argmin())
        tower = homes[nearest][1]
        if distances[nearest] > (31 if tower else 22) or distances[nearest] < 5:
            continue
        angle = rng.uniform(-.45, .45) + rng.randrange(4)*math.pi/2
        u, v = math.cos(angle), math.sin(angle)
        for width, depth in ((10, 8), (4, 2.5)):
            large = width == 10
            if (large and big >= 2) or (not large and small >= 4):
                continue
            if large and not tower and (distances < 36).sum() < 2:
                continue
            for _ in range(3):
                a, b = cx+rng.uniform(-1, 1), cz+rng.uniform(-1, 1)
                bay = Bay(mesh, (a-(width*u+depth*v)/2, b-(width*v-depth*u)/2), (u, v))
                corners = np.array([bay.point(i, 0, j)[::2] for i, j in
                                    ((0, 0), (width, 0), (width, depth), (0, depth))])
                parcel = sh.Polygon(corners)
                if len(free_test.query(parcel, predicate='intersects')):
                    continue
                levels = w.th_v(*corners.T)
                if np.ptp(levels) > .27:
                    continue
                if large:
                    kind = rng.choice(('green', 'green', 'green', 'play', 'play', 'hoop', 'steps', 'dogs'))
                    big += 1
                else:
                    kind = rng.choice(('bench',)*9 + ('loft', 'transformer'))
                    small += 1
                mesh.sample(rng, range(15))
                bay.common(kind, rng)
                break
            else:
                continue
            break
        if big >= 2 and small >= 4:
            break



def build(w, key):
    mesh = Mesh()
    homes = []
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
        if b['h'] >= 12 and b['area'] >= 220:
            homes.append((shape, tower))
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
    commons(w, key, mesh, homes)
    return mesh.arrays(w)


def cached(w, key):
    if not hasattr(w, '_yard_signature'):
        digest = hashlib.sha256(Path(__file__).read_bytes())
        digest.update(repr(getattr(w, 'ultra_roofs', {})).encode())
        if poi_path().exists():
            digest.update(poi_path().read_bytes())
        w._yard_signature = digest.digest()
    return startcache.cached(w, f'yards_{key[0]}_{key[1]}', (), lambda: build(w, key), w._yard_signature)
