"""Near-field apartment grounds. Coordinates in this module are (east, south)."""
import hashlib
import time
import startcache
from collections import defaultdict
import json
import pickle
import yardart
import yardground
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


@lru_cache(64)
def awning_wall(asset):
    """Index what a model really has at awning height: its walls, and the hoods that reach out of them."""
    path, (offset, count), _, _, dx, dz = asset
    t = np.memmap(path, 'f', 'r', offset=offset, shape=(count//3, 3, 3))
    y = t[:, :, 1]
    lo, hi = y.min(1), y.max(1)
    walls = t[(lo < 2.3) & (hi > 2.9)][:, :, [0, 2]]
    hoods = t[(lo > 1.9) & (hi < 5.2) & (np.ptp(y, axis=1) < 1.2)][:, :, [0, 2]]
    u, v = hoods[:, 1]-hoods[:, 0], hoods[:, 2]-hoods[:, 0]
    hoods = hoods[np.abs(u[:, 0]*v[:, 1]-u[:, 1]*v[:, 0]) > .1]
    return (sh.STRtree(sh.linestrings(walls+(dx, dz))), sh.STRtree(sh.polygons(hoods+(dx, dz))))


def canopy_entries(asset, shape):
    """Project isolated door hoods, rejecting balcony stacks and narrow sills."""
    path, (offset, count), _, _, dx, dz = asset
    t = np.memmap(path, 'f', 'r', offset=offset, shape=(count//3, 3, 3))
    y = t[:, :, 1]
    ids = (y[:, 0] > 2.12) & (y[:, 0] < 8) & (np.ptp(y, axis=1) < .16)
    xy = t[ids][:, :, [0, 2]]
    u, v = xy[:, 1]-xy[:, 0], xy[:, 2]-xy[:, 0]
    wide = np.abs(u[:, 0]*v[:, 1]-u[:, 1]*v[:, 0]) > 1.35
    panels = sh.polygons(xy[wide]+(dx,dz))
    levels = y[ids, 0][wide]
    upper = sh.union_all(panels[levels > 4.1])
    for hood in parts(sh.union_all(panels[levels < 3.18])):
        if not 1.7 < hood.area < 15 or not hood.dwithin(shape.boundary, .25):
            continue
        if hood.intersection(upper).area > hood.area*.45:
            continue
        edges = np.asarray(hood.minimum_rotated_rectangle.exterior.coords)
        axes = np.diff(edges, axis=0)[:2]
        lengths = np.linalg.norm(axes, axis=1)
        if lengths.min() < .72 or not 1.55 <= lengths.max() <= 5.4:
            continue
        normal = axes[lengths.argmin()]/lengths.min()
        centre = np.asarray(hood.centroid.coords[0])
        probe = normal*(lengths.min()/2+.36)
        if shape.contains(sh.Point(centre+probe)):
            normal = -normal
        if shape.contains(sh.Point(centre+normal*(lengths.min()/2+.36))):
            continue
        yield centre, normal, min(2.6, lengths.max()-.12)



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


# The sheet chooses the species/material. A second draw chooses its exposure,
# sample window and pigmentation. Keep every face of a prop on the same finish.
FINISHES = (
    (1., 0., 0., (255, 255, 255)), (.95, .04, .01, (231, 220, 199)),
    (.90, .02, .08, (205, 222, 232)), (.85, .13, .02, (248, 226, 218)),
    (.80, .04, .11, (214, 209, 195)), (.97, .01, .02, (198, 208, 187)),
    (.92, .08, .04, (252, 240, 190)), (.87, .04, .12, (229, 235, 244)),
    (.82, .13, .14, (196, 184, 178)), (.77, .12, .02, (223, 236, 208)),
)


# Page zero preserves the four original 4x4 sheets. Each following pair
# contributes eight new images for each material family.
SHEETS = (('garden0', 'street0'), ('garden1', 'street1'), ('garden2', 'street2'), ('garden3', 'street3'),
          ('garden4', 'street4'))
COLS, ROWS = 4, 4
AMENITIES = 64+128*len(SHEETS)
AMENITY_PAGES = 5
SOURCES = AMENITIES+64*AMENITY_PAGES


def atlas(folder):
    from PIL import Image
    page = 1024
    rgb = np.zeros((page*ROWS, page*COLS, 3), 'B')
    files = [f'courtyard{s}' for s in ('', '1', '2', '3')]
    files.extend('yard_'+name for pair in SHEETS for name in pair)
    files.extend('yard_amenities'+str(i or '') for i in range(AMENITY_PAGES))
    for i, name in enumerate(files):
        if i < 4:
            size = page//2
            y, x = divmod(i, 2)
        else:
            size = page
            y, x = divmod(i-3, COLS)
        with Image.open(Path(folder)/(name+'.png')) as im:
            rgb[y*size:(y+1)*size, x*size:(x+1)*size] = im.convert('RGB').resize((size, size))
    return rgb


# Width in metres of what each picture shows, by slot and page. One number
# covers the whole slot. Slots left out hold whole objects (doors, crates,
# signs), and one picture fills the face.
SIZES = {
    0: (.5, 1.2, .9, 2.2, 1.2, .6, .9, .45, 1.5, 2., .35, .7, 1.2, .8, 1.2, .4, 1., 1., 1.2, .5, 1.2, .4,
        .8, .6, 1., .45, .8, .8, .6, .5, .6, .8, .6, .8, .6, .6, 1., .8, .8, .8, .8, 1., .8, .8),
    1: (.6, .5, .6, .6, .6, .75, .4, .75, .9, .45, .3, 1.2, .6, .6, .8, .8, .7, .9, .6, .9, .8, .9,
        .5, .55, .9, .8, .9, 1., .9, 1., 1., .8, 1., 1., 1., .9, .7, .9, .9, .8, 1., .8, .9, .9),
    2: .55,
    3: (1.2, .6, .6, 1., .35, .7, 1., .6, .8, 1., .7, .8, .5, .5, .8, .4, .35, .6, .4, 1.2, 1.2, .35,
        1., .9, .6, .6, .6, .6, .8, .6, .7, .8, 1., .7, .7, .6, .35, .35, .4, .35, .4, .4, .4, .5),
    4: .5, 5: .5, 6: .55, 11: .9,
    12: (.7, .6, .5, .6, .5, .5, .5, .4, .9, .6, .6, .7, .35, .6, .4, .6, .6, .8, .4, .3, .8, .8,
         .8, 1., .6, .9, 1.2, .8, .8, 1.2, .9, .8, 1., .8, .6, 1., 1., .5, 1.1, .9, 1.2, .9, 1., .9),
    13: (2., 1., .4, 1.5, .5, .6, 1., .5, 2., 2., .6, .3, 2., 2., 2., 2., 2., 2., 2., 2., 2., 2.,
         2., 2., 2., 2., 2., 2., 1., .3, .3, .3, .4, .4, .4, .4, 2., 1.2, 2., 1., .6, 1., 1., .5),
    15: (1., 1., 1.2, .7, 1.2, 1., .7, 1., 1., .8, 1., .8, 1., 1., 1., .9, 1., 1.2, 1.2, 1.2, 1.5, 1.5,
         1.5, 1.5, 1.2, 1.2, 1.2, 1.2, .9, .9, 1., .9, .9, 1.1, .9, .9, .7, .7, 1., .7, 1., .7, 1., .7),
}
UPRIGHT = {3, 7, 9, 20, 24, 36, 37, 38, 40, 43}  # Pages of slot 6 with vertical boards.


@lru_cache(SOURCES*10)
def cell(material):
    """(column, row, metres or None to fill the face, grain) of a picture in the atlas."""
    tile = material % SOURCES
    if tile < 64:
        u = tile % 4 + 4*((tile//16) % 2)
        v = (tile//4) % 4 + 4*(tile//32)
    elif tile >= AMENITIES:
        row, col = divmod(tile//64, COLS)
        u, v = col*8+tile%8, row*8+tile%64//8
        slats, court = tile%64//8 == 2, AMENITIES+8 <= tile < AMENITIES+16
        return u, v, .5 if slats else 2. if court else None, 'along' if slats else None
    else:
        pair, column = divmod(tile//16-4, 8)
        row, col = divmod(1+2*pair+(tile%16)//8, COLS)
        u, v = col*8+column, row*8+tile%8
    page, slot = divmod(tile, 16)
    size = SIZES.get(slot)
    grain = None if slot != 6 else 'up' if page in UPRIGHT else 'along'
    return u, v, size[page] if isinstance(size, tuple) else size, grain


# UVs hold 64 x the atlas cell plus a mirrored repeat count (gl3d.OBJECT_FS).
def face_uv(corners, material):
    """Repeat the picture at its real size. Anchor it to the world so neighbouring faces join."""
    u, v, size, grain = cell(material)
    U, V = 64*u, 64*v
    if size is None:
        return (U+1, V+2), (U+2, V+2), (U+2, V+1), (U+1, V+1)
    a, b, c, d = corners
    x, y, z = b[0]-a[0], b[1]-a[1], b[2]-a[2]
    n = math.sqrt(x*x+y*y+z*z)
    X, Y, Z = c[0]-d[0], c[1]-d[1], c[2]-d[2]
    N = math.sqrt(X*X+Y*Y+Z*Z)
    if N > n:
        x, y, z, n = X, Y, Z, N
    n = n or 1.
    x, y, z = x/n, y/n, z/n
    X, Y, Z = d[0]-a[0], d[1]-a[1], d[2]-a[2]
    k = X*x+Y*y+Z*z
    X, Y, Z = X-k*x, Y-k*y, Z-k*z
    N = math.sqrt(X*X+Y*Y+Z*Z) or 1.
    X, Y, Z = X/N, Y/N, Z/N
    _, dx, dy, _ = FINISHES[material//SOURCES]
    s = [(p[0]*x+p[1]*y+p[2]*z)/size+8*dx for p in corners]
    t = [(p[0]*X+p[1]*Y+p[2]*Z)/size+8*dy for p in corners]
    if grain and (max(t)-min(t) > 1.3*(max(s)-min(s))) == (grain == 'along'):
        s, t = t, s                             # Boards run along the length of the part.
    if material % 16 == 11 and material % SOURCES < AMENITIES:
        t = 2., 2., 1., 1.                      # The scalloped hem of an awning stays at its lower edge.
    i, j = 2*math.floor(min(s)/2)-2, 2*math.floor(min(t)/2)-2
    return [(U+min(p-i, 63), V+min(q-j, 63)) for p, q in zip(s, t)]


@lru_cache(4096)
def pigment(material, color):
    tint = FINISHES[material//SOURCES][3]
    return (*(a*b//255 for a, b in zip(color, tint)), 255)


# Pages with the plain grey slabs, raw concrete, green hedges and lawns of the
# apartment districts. Most draws come from these.
LOCAL = {0: (0, 0, 2, 4, 9, 28, 36), 1: (0, 1, 1, 11, 28, 36, 36, 37, 43), 2: (0, 1, 3, 4, 7, 8, 20),
         3: (0, 1, 3, 5, 6, 8, 9, 19, 20, 23, 29, 30, 31, 32, 33, 34), 6: (0, 1, 2, 5, 9, 28, 29, 30, 31),
         12: (1, 2, 3, 6, 10, 20, 20, 25)}


class Mesh:
    def __init__(self):
        self.pos, self.uv, self.col = [], [], []
        self.fenced = .13                           # share of the front gardens with a railing instead of a hedge
        self.palette = list(range(16))
        self.exits, self.parcels = [], []
        self.gates, self.aprons = {}, {}
        self.edges = []

    def sample(self, rng, slots):
        for slot in slots:
            page = rng.choice(LOCAL[slot]) if slot in LOCAL and rng.random() < .85 else rng.randrange(AMENITIES//16)
            self.palette[slot] = slot + 16*page + SOURCES*rng.randrange(10)

    def amenity(self, row):
        page, column = divmod((self.palette[row]%SOURCES//16) % (8*AMENITY_PAGES), 8)
        return AMENITIES+64*page+8*row+column

    def face(self, corners, tile, color=(255, 255, 255)):
        a, b, c, d = corners
        self.pos.extend((a, b, c, a, c, d))
        material = self.palette[tile] if tile < 16 else tile
        a, b, c, d = face_uv(corners, material)
        self.uv.extend((a, b, c, a, c, d))
        self.col.extend([pigment(material, color)]*6)

    def border(self, line, rng, fence):
        """Share the same mitred cross section on both sides of each bend."""
        xy = np.asarray(line.coords)
        closed = line.is_closed
        edges = np.diff(xy, axis=0)
        lengths = np.linalg.norm(edges, axis=1)
        if not len(lengths) or lengths.min() < 1e-6:
            return
        directions = edges / lengths[:, None]
        normals = directions[:, ::-1] * (1, -1)
        before = np.vstack((normals[-1 if closed else 0], normals))
        after = np.vstack((normals, normals[0 if closed else -1]))
        joints = before + after
        joints /= np.maximum(.5, (joints*after).sum(axis=1))[:, None]
        height = rng.uniform(1.09, 1.25)
        paint = rng.choice(((68, 80, 72), (67, 68, 71), (113, 74, 54)))
        style = rng.randrange(10)
        wall = yardart.WALLS[self.palette[1]//SOURCES]
        hedge = [(r, .69+h*(height-.69)) for r,h in yardart.HEDGES[self.palette[2]//SOURCES]]
        for k, length in enumerate(lengths):
            start = xy[k]
            direction = directions[k]
            if length >= 3:
                self.edges.append((start, xy[k+1], normals[k], len(self.parcels)))
            gate = length > 7 and rng.random() < .32
            rail = fence or (length > 5 and rng.random() < .14)
            centre = rng.uniform(.32, .68)*length
            cuts = [0, centre-.49, centre+.49, length] if gate else [0, length]
            for j, (left, right) in enumerate(zip(cuts, cuts[1:])):
                if gate and j == 1:
                    bay = Bay(self, start+left*direction, direction)
                    # Hold the gap until both sides have a walkable connection.
                    self.gates[len(self.exits)] = (bay, rng.getrandbits(32), paint, self.palette.copy(),
                                                   wall, hedge, rail, style)
                    self.exits.append((start+centre*direction, normals[k], .98))
                    continue
                count = max(1, math.ceil((right-left)/2.4))
                step = (right-left)/count
                for m in range(count):
                    s = left+m*step
                    a, b = start+s*direction, start+(s+step)*direction
                    na = joints[k] if m == 0 and j == 0 else normals[k]
                    nb = joints[k+1] if m == count-1 and j == len(cuts)-2 else normals[k]
                    caps = (m == 0, m == count-1)
                    self.sweep(a, b, na, nb, wall, 1, caps)
                    if rail:
                        yardart.railing(Bay(self, a, direction), style, step, paint)
                    else:
                        self.sweep(a, b, na, nb, hedge, 2, caps)

    def finish_gates(self, linked):
        original = self.palette
        for i, (bay, seed, paint, palette, wall, hedge, rail, style) in self.gates.items():
            self.palette = palette
            origin, normal, width = self.exits[i]
            if i in linked and i in self.aprons:
                bay.gate(random.Random(seed), paint)
                self.paving(self.aprons[i], 0, .052)
                continue
            tangent = np.array([-normal[1], normal[0]]) * (width/2)
            a, b = origin-tangent, origin+tangent
            self.sweep(a, b, normal, normal, wall, 1, (False, False))
            if rail:
                yardart.railing(bay, style, width, paint)
            else:
                self.sweep(a, b, normal, normal, hedge, 2, (False, False))
        self.palette = original

    def sweep(self, a, b, na, nb, profile, tile, caps):
        # Trace up one side, across the coping, then down the other side.
        section = [(-r,h) for r,h in profile] + list(reversed(profile))
        left = [(a[0]+na[0]*r, h, a[1]+na[1]*r) for r,h in section]
        right = [(b[0]+nb[0]*r, h, b[1]+nb[1]*r) for r,h in section]
        for j in range(len(section)-1):
            cap = j == len(profile)-1
            color = (243,)*3 if cap else ((215,)*3 if tile == 1 else (187, 211, 176))
            self.face((left[j], right[j], right[j+1], left[j+1]), 0 if cap and tile == 1 else tile, color)
        for end, close in zip((left, right[::-1]), caps):
            if not close:
                continue
            for j in range(len(profile)-1):
                self.face((end[j], end[j+1], end[-j-2], end[-j-1]), tile, (174,)*3)

    def paving(self, shape, tile=0, height=.037, bearing=None, worn=None):
        """`worn`(xy) -> (metres to a crumbling edge, how far the surface sank) of the corners."""
        u, v, size, _ = cell(self.palette[tile])
        for p in parts(shape):
            rings = [np.asarray(r.coords)[:-1] for r in (p.exterior, *p.interiors)]
            xy = np.concatenate(rings)
            ends = np.cumsum(list(map(len, rings)), dtype=np.uint32)
            ix = mapbox_earcut.triangulate_float64(xy, ends).reshape(-1, 3)[:, ::-1]
            if worn:                                      # compact triangles: long ones would cut through the slope
                xy = np.concatenate([sh.get_coordinates(sh.orient_polygons(t))[2::-1]
                                     for t in sh.get_parts(sh.constrained_delaunay_triangles(p))])
                ix = np.arange(len(xy))
            # Alpha below 255: the shader repeats the picture from the position. Pack its size and bearing.
            angle = bearing
            if angle is None:
                a, b, c = np.asarray(p.minimum_rotated_rectangle.exterior.coords)[:3]
                x, z = max(b-a, c-b, key=lambda e: e @ e)
                angle = math.atan2(z, x)
            uv = 64*u+1+round(20*size), 64*v+1+round(128*(angle % math.pi))/16
            color = (*pigment(self.palette[tile], (242, 240, 233))[:3], 254)
            edge, low = worn(xy) if worn else (np.ones(len(xy)), np.zeros(len(xy)))
            for i in ix.ravel():
                self.pos.append((xy[i, 0], height-low[i], xy[i, 1]))
                self.uv.append(uv)
                # Alpha 194..254 is the distance to the edge, 0 to 60 cm.
                self.col.append((*color[:3], 194+round(100*min(.6, edge[i]))))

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
        style = self.mesh.palette[tile]//SOURCES
        if tile in (4, 5) or style < 7:
            yardart.plant(self, x, z, radius, height, tile, style)
            return
        # Tapered crown with a darker skirt.
        crown = self.mesh.palette[tile]//SOURCES
        rings = []
        for h, r in ((.04, .54+.09*(crown%5)), (height*(.45+.06*(crown%4)), 1), (height, .23+.065*crown)):
            rings.append([self.point(x+radius*r*math.cos(a), h, z+radius*r*math.sin(a))
                          for a in (0, 1.05, 2.1, 3.14, 4.19, 5.24)])
        for a, b, tone in ((rings[0], rings[1], 166), (rings[1], rings[2], 227)):
            for i in range(6):
                self.mesh.face((a[i-1], a[i], b[i], b[i-1]), tile, (tone,)*3)
        cap = rings[-1]
        self.mesh.face(cap[:4], tile)
        self.mesh.face([cap[3], cap[4], cap[5], cap[0]], tile)

    def gate(self, rng, paint):
        style = rng.randrange(20)
        if style < 10:
            yardart.gate(self, style, paint)
            return
        style -= 10
        height = rng.uniform(.98, 1.22)
        panel = 6 if style % 2 else 7
        for x in (0, .9):
            self.box(x, -.065, .08, .13, 0, height+.07, 15, paint)
        if style < 4:
            self.box(.08, -.04, .82, .08, .06, height, panel)
            if style >= 2:
                for h in (.18, height-.16):
                    self.box(.08, -.06, .82, .12, h, h+.06, 15, paint)
        else:
            count = 5+style%3
            width = .82/count
            for j in range(count):
                crown = .13*math.sin(math.pi*(j+.5)/count) if style >= 7 else 0
                self.box(.09+width*j, -.034, width*.72, .068, .08, height+crown, panel)
            for h in (.2, .79):
                self.box(.08, -.05, .82, .1, h, h+.07, 15, paint)
        self.box(.12, -.09, .16, .18, .72, .77, 15, paint)

    def canopy(self, length, reach, color):
        style = self.mesh.palette[11]//SOURCES
        yardart.awning(self, style, length, reach, color)

    def stall(self, length, depth, kind, rng):
        self.box(0, 0, length, depth, .046, .046, 12)
        self.canopy(length, min(1.35, depth-.1), rng.choice(((255,255,255), (188,222,204))))
        yardart.display(self, rng.randrange(10), length, kind)
        if depth > 1.6:
            for j in range(rng.randint(1, 3)):
                self.box(.15, .81, .61, .48, .04+j*.3, .34+j*.3, 6, lid=10 if kind == 'market' else 6)

    def bench(self, x, z, rng):
        if rng.random() < .77:
            wood = self.mesh.palette[6]
            self.mesh.palette[6] = self.mesh.amenity(2)
            style = rng.randrange(10)
            if yardart.keep_bench(self, x, z):
                yardart.seat(self, x, z, style)
            self.mesh.palette[6] = wood
            return
        length = rng.uniform(1.55, 2.15)
        style = rng.randrange(10)
        if not yardart.keep_bench(self, x, z):
            return
        timber = style < 8
        for offset in (.16, length-.32):
            self.box(x+offset, z, .16, .48, 0, .39, 1)
        if timber:
            boards = 2+style%4
            for j in range(boards):
                self.box(x, z+.51*j/boards, length, .51/boards-.02, .38, .46, 6)
            if style < 2:
                return
            for offset in (.18, length-.26):
                self.box(x+offset, z-.04, .08, .08, .34, .94, 15, (62, 69, 66))
            for j in range(1+style%3):
                h = .55+j*.4/(1+style%3)
                self.box(x, z+.035, length, .07, h, h+.34/(1+style%3), 6)
            if style >= 5:
                for offset in (.16, length-.23):
                    self.box(x+offset, z, .07, .44, .68, .75, 6)
        else:
            self.box(x, z, length, .52, .35, .48, 0)
            if style == 9:
                self.box(x, z, length, .12, .48, .85, 1)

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
        self.box(2.89, 1.77, .065, .8, 1.38, 2.19, self.mesh.amenity(3))
        toy = rng.randrange(12)
        if toy < 10:
            yardart.activity(self, toy, False, (a, b, c))
        elif toy == 10:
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
        board = self.mesh.amenity(1)
        self.box(.4, .4, 9.2, 7.2, .07, .07, AMENITIES+8+board%8)
        for x in (3.18, 6.76):
            self.box(x,.45,.06,4.6,.083,.083,15,(230,224,193))
        self.box(3.18,5,3.64,.06,.083,.083,15,(230,224,193))
        yardart.hoop_frame(self, rng.randrange(10))
        self.box(4.1, 1.36, 1.8, .09, 2.88, 3.96, board if board >= AMENITIES+64 else 15)
        if board < AMENITIES+64:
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
        roof = 15+16*rng.randrange(2, AMENITIES//16)
        model = yardart.loft if pigeons else yardart.transformer
        model(self, rng.randrange(10), roof)

    def pocket(self, kind, rng):
        # A six-metre pad with a clear strip across the front.
        for j in range(3):
            self.box(j*2, 0, 2, 3.2, .043, .043, 3 if kind == 'laundry' else 12)
            self.box(j*2, 3.2, 2, 1.3, .043, .043, 0)
        iron = rng.choice(((48, 71, 61), (101, 57, 48), (62, 94, 117)))
        if kind == 'laundry':
            yardart.laundry(self, rng.randrange(10), iron)
        elif kind == 'pergola':
            yardart.pergola(self, rng.randrange(10))
            self.bench(1.95, .6, rng)
            self.box(2.21, 1.64, 1.45, .76, .71, .8, 6)
            self.box(2.81, 1.9, .26, .26, 0, .73, 1)
        elif kind == 'sand':
            yardart.sandbox(self, rng.randrange(10))
        else:
            self.bench(1.96, 1.38, rng)
            style = rng.randrange(10)
            yardart.planters(self, style)
            centres = (.66, 1.52, 2.38) if style < 4 else (.62, 1.23, 1.84, 2.45)
            for x in (.9, 4.96):
                for z in centres:
                    self.bush(x, z, rng.uniform(.27, .39), rng.uniform(.88, 1.35), rng.choice((2, 4, 5)))
        if kind in ('pergola', 'sand', 'laundry'):
            for x in (.42, 5.56):
                self.bush(x, 2.68, .39, rng.uniform(.65, 1.4), rng.choice((2, 4, 5)))


    def common(self, kind, rng):
        if kind in ('pergola', 'laundry', 'sand', 'planters'):
            self.pocket(kind, rng)
            return
        if kind in ('seating', 'garden'):
            getattr(yardart, kind)(self, rng)
            return
        if kind in ('loft', 'transformer'):
            self.hut(kind == 'loft', rng)
            return
        if kind == 'bench':
            self.box(0, 0, 4, 2.5, .04, .04, 0)
            yardart.park_bench(self, .82, .7)
            self.bush(3.43, .77, .44, rng.uniform(.6, 1.3), rng.choice((2, 4, 5)))
            return
        for x in range(5):
            for z in range(4):
                edge = x in (0, 4) or z in (0, 3)
                tile = 12 if edge else 3
                if kind == 'steps':
                    tile = 0
                elif kind == 'play' and not edge:
                    tile = 13
                self.box(2*x, 2*z, 2, 2, .045, .045, tile)
        if kind == 'hoop':
            self.basketball(rng)
        elif kind == 'play':
            self.playground(rng)
        elif kind == 'steps':
            yardart.landscape(self, rng.randrange(10), False)
        elif kind == 'dogs':
            for x, z, u, v, length in ((1,1,1,0,8), (9,1,0,-1,6), (1,1,0,-1,6),
                                       (1,7,1,0,3.3), (5.7,7,1,0,3.3)):
                fence = Bay(self.mesh, self.point(x, 0, z)[::2],
                            (self.u*u+self.v*v, self.v*u-self.u*v))
                for j in range(5):
                    fence.box(j*length/4, 0, .08, .08, 0, 1.03, 6)
                for h in (.23, .56, .89):
                    fence.box(0, 0, length, .06, h, h+.09, 6)
            self.box(3.42, 6.94, .64, .12, .32, .91, self.mesh.amenity(4))
            yardart.activity(self, rng.randrange(10), True, ((219,106,43), (46,119,128), (185,191,91)))
            for j in range(2):
                self.slope(4.6, 2.25+j*1.6, .84, 1.6, .1+j, 1.1-j, 6, (255,)*3)
        else:
            yardart.landscape(self, rng.randrange(10), True)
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


def street_cells(w, bounds, pavement=None):
    # Compress consecutive occupied half-metre cells into horizontal runs.
    x, z, X, Z = np.floor(np.array(bounds)*2).astype(int)
    for tx in range(x//600, X//600+1):
        for tz in range(z//600, Z//600+1):
            data = w.road_surface_tiles.get((tx, tz))
            if not data:
                continue
            a, b = max(x, tx*600), max(z, tz*600)
            cells = tile_data(data)[b-tz*600:Z-tz*600+1, a-tx*600:X-tx*600+1]
            mask = cells != 0
            if pavement is not None:
                mask &= ((cells > 10) & (cells < 30)) == pavement
            rows, edges = np.nonzero(np.diff(mask, axis=1, prepend=False, append=False))
            if len(rows):
                yield from sh.box((edges[::2]+a)/2, (rows[::2]+b)/2,
                                  (edges[1::2]+a)/2, (rows[::2]+b+1)/2)


def nearby(w, bounds):
    x, z, X, Z = (math.floor(v/w.chunk) for v in bounds)
    return [w.chunks.get((i, j), {}) for i in range(x, X+1) for j in range(z, Z+1)]


def obstacles(w, i, shape, margin, paths=False):
    region = sh.box(*shape.bounds).buffer(margin)
    chunks = nearby(w, region.bounds)
    blocked = list(street_cells(w, region.bounds, False if paths else None))
    if not hasattr(w, '_yard_stairs'):
        flights = [sh.LineString([p[:2] for p in stair['path'][:6]])
                   for stair in getattr(w, 'esc', {}).get('stairs', ())]
        w._yard_stairs = sh.STRtree(flights)
    stairs = w._yard_stairs
    blocked.extend(sh.buffer(stairs.geometries[stairs.query(region)], 1.35, quad_segs=3))
    for j in sorted({j for c in chunks for j in c.get('b', [])} - {i}):
        if region.intersects(sh.box(*w.buildings[j]['bb'])):
            other = footprint(w, j)
            blocked.append(other.buffer(.1 if paths else (4.2 if i is None else 1.1)))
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
            # Structural roads can be absent from the ground raster.
            # Keep yard trees and slabs out of both lanes and sidewalks,
            # even if neither end of a long span is in this chunk.
            line = sh.LineString(r['pts'])
            width = r['w']/2 + (2.4 if r.get('drive') else .32)
            if line.dwithin(region, width):
                blocked.append(line.buffer(width, quad_segs=2))
            continue
        if paths and not r.get('drive'):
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
    blocked.extend(p for p in getattr(w, 'open_ground', ()) if region.intersects(p))
    if i is None:
        return sh.STRtree(blocked)
    return sh.union_all(blocked)


def commons(w, key, mesh, homes):
    """Claim disjoint cells near blocks, fitting the largest viable use first."""
    if not homes:
        return
    x, z = (j*w.chunk for j in key)
    bounds = sh.box(x, z, x+w.chunk, z+w.chunk)
    beds = [bed for bed, _ in getattr(w, '_yard_beds', {}).get(key, ())]
    free_test = sh.STRtree([*obstacles(w, None, bounds, 1).geometries, *beds])
    rng = random.Random(key[0]*100003 + key[1]*541)
    sites = [(x+u, z+v) for u in np.arange(8, w.chunk-7, 16) for v in np.arange(8, w.chunk-7, 16)]
    rng.shuffle(sites)
    big = medium = small = 0
    shapes = [shape for shape, _ in homes]
    walks = sh.STRtree([*street_cells(w, bounds.buffer(9).bounds, pavement=True),
                        *(sh.LineString(r['pts']).buffer(r['w']/2) for _, r in yardground.footpaths(w, key, bounds.bounds))])
    for cx, cz in sites:
        distances = sh.distance(sh.Point(cx, cz), shapes)
        nearest = int(distances.argmin())
        tower = homes[nearest][1]
        if distances[nearest] > (31 if tower else 22) or distances[nearest] < 5:
            continue
        axis = np.diff(np.asarray(shapes[nearest].minimum_rotated_rectangle.exterior.coords), axis=0)[0]
        angle = math.atan2(axis[1], axis[0]) + rng.randrange(4)*math.pi/2
        near = walks.query_nearest(sh.Point(cx, cz), all_matches=False)
        for width, depth in ((10, 8), (6, 4.5), (4, 2.5)):
            large = width == 10
            if width == 6 and len(near):                   # seats look at the nearest path
                x1, z1 = sh.ops.nearest_points(walks.geometries[near[0]], sh.Point(cx, cz))[0].coords[0]
                angle = max((angle+k*math.pi/2 for k in range(4)), key=lambda t: math.sin(t)*(x1-cx)-math.cos(t)*(z1-cz))
            u, v = math.cos(angle), math.sin(angle)
            if (large and big >= 2) or (width == 6 and medium >= 5) or (width == 4 and small >= 5):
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
                elif width == 6:
                    kind = rng.choice(('seating',)*5 + ('garden',)*3 + ('pergola', 'sand', 'planters', 'laundry'))
                    medium += 1
                else:
                    kind = rng.choice(('bench',)*9 + ('loft', 'transformer'))
                    small += 1
                mesh.sample(rng, range(15))
                mesh.parcels.append(parcel.buffer(-.04))
                if kind not in ('loft', 'transformer'):
                    mesh.exits.append((np.array(bay.point(width/2, 0, depth)[::2]), np.array([v, -u]), 1.35))
                bay.common(kind, rng)
                break
            else:
                continue
            break
        if big >= 2 and medium >= 5 and small >= 5:
            break


def perimeter(mesh, walk, blocked, depth, rng):
    """Grow one offset around the complete shell. Clip incursions before tracing the boundary."""
    outside = walk.buffer(depth, join_style=2, mitre_limit=1.35)
    soil = outside.difference(blocked).difference(walk)
    # Reserve room for the clipped hedge. Keep the inner walk open at each access spur.
    core = outside.buffer(-.26, join_style=2).difference(blocked.buffer(.28, quad_segs=2))
    core = core.buffer(-.18, join_style=2).buffer(.18, join_style=2)
    inner = walk.buffer(.27, join_style=2)
    first = len(mesh.exits)
    fence = rng.random() < mesh.fenced
    for p in parts(core):
        if not p.intersects(walk):
            continue
        line = sh.line_merge(orient(p).exterior.difference(inner))
        for run in sh.get_parts(line):
            if run.length > .45:
                mesh.border(run.simplify(.042), rng, fence)
    for p in parts(soil):
        if p.intersects(walk):
            mesh.paving(p, 3, .043)
    aprons = []
    for i, (origin, normal, width) in enumerate(mesh.exits[first:], first):
        inward = sh.LineString([origin+normal*.38, origin-normal*(depth+1)])
        for strip in parts(inward.buffer(width/2, cap_style=2).intersection(soil)):
            if strip.covers(sh.Point(origin)) and strip.dwithin(walk, .001):
                mesh.aprons[i] = strip
                aprons.append(strip)
    if aprons:
        steps = sh.union_all(aprons)
        soil = soil.difference(steps)
    mesh.parcels.append(soil.buffer(-.08))
    return soil.buffer(-.49)


def frontage_details(mesh, shape, walk, blocked, storefront, kind, tower, rng, finishes, entries, asset=None):
    depth = rng.uniform(.98, 1.65) if tower else rng.uniform(2.15, 2.85)
    reserved = []
    for centre, normal, width in entries:
        end = centre+normal*(depth+2.35)
        strip = sh.LineString([centre, end]).buffer(width/2, cap_style=2)
        reserved.append(strip)
        for part in parts(strip.difference(walk).difference(blocked)):
            if part.dwithin(walk, .01):
                mesh.paving(part, 0, .049)
                if part.dwithin(sh.Point(end), .01):
                    mesh.exits.append((end, normal, width))
    beds = []
    for p in parts(walk):
        ring = np.asarray(orient(p).exterior.coords)
        edges = np.diff(ring, axis=0)
        lengths = np.linalg.norm(edges, axis=1)
        for k, length in enumerate(lengths):
            if length < 1:
                continue
            direction = edges[k]/length
            n = math.ceil(length/3.6)
            step = length/n
            for j in range(n):
                bay = Bay(mesh, ring[k]+j*step*direction, direction)
                middle = sh.Point(bay.point(step/2, 0, -1)[::2])
                if any(middle.distance(sh.Point(centre)) < width/2+step/2 for centre, _, width in entries):
                    continue
                shop = kind and storefront.distance(middle) < 7 and step >= 1.8
                if not entries and k == lengths.argmax() and j == n//2:
                    # Fallback for blocks with no mapped entrance on their main frontage.
                    entry = sh.LineString([bay.point(step/2, 0, t)[::2] for t in (-.4, depth+1)])
                    if not blocked.intersects(entry):
                        path = entry.buffer(1.05, cap_style=2)
                        mesh.paving(path.difference(walk).difference(blocked))
                        reserved.append(path)
                        mesh.exits.append((np.array(entry.coords[-1]), direction[::-1]*(1, -1), 2.1))
                    continue
                awning = (shop or (not tower and step > 2 and rng.random() < .12))
                if awning:
                    awning = all(shape.contains(sh.Point(bay.point(s, 0, -1.08)[::2]))
                                 for s in (.14, step-.14))
                if awning and asset:
                    walls, hoods = awning_wall((asset[0], tuple(asset[1]), *asset[2:]))
                    awning = all(len(walls.query(sh.Point(bay.point(s, 0, -1)[::2]), 'dwithin', .2))
                                 and not len(hoods.query(sh.Point(bay.point(s, 0, -.4)[::2]), 'intersects'))
                                 for s in (.14, step/2, step-.14))
                if shop and awning:
                    for size in (2.55, 1.65, .75):
                        lot = sh.Polygon([bay.point(s, 0, t)[::2] for s, t in
                                          ((0, .01), (step, .01), (step, size+.12), (0, size+.12))])
                        if not blocked.intersects(lot) and not walk.intersects(lot):
                            mesh.sample(finishes, (6, 7, 8, 9, 10))
                            bay.stall(step, size, kind, rng)
                            mesh.exits.append((np.array(bay.point(step/2, 0, size)[::2]), direction[::-1]*(1, -1), 1.65))
                            reserved.append(sh.Polygon([bay.point(s, 0, t)[::2] for s, t in
                                                        ((0, -.2), (step, -.2), (step, 4), (0, 4))]))
                            break
                else:
                    if awning:
                        bay.canopy(step, .24, (255, 246, 222))
                    beds.append((bay, step))
    if reserved:
        blocked = blocked.union(sh.union_all(reserved))
    soil = perimeter(mesh, walk, blocked, depth, rng)
    sh.prepare(soil)
    for bay, width in beds:
        if rng.random() < (.75 if tower else .19):
            continue
        mesh.sample(finishes, (2, 4, 5))
        tile = rng.choice((2, 4, 4, 5))
        count = max(1, round(width/rng.uniform(.64, 1.03)))
        for j in range(count):
            x = (j+rng.uniform(.41, .59))*width/count
            z = rng.uniform(.53, max(.54, depth-.94))
            if sh.contains_xy(soil, *bay.point(x, 0, z)[::2]):
                bay.bush(x, z, min(.43, width/(2*count)), rng.uniform(.39, .92), tile)


def route(start, normal, end, width, blockers, target=None):
    """Leave square to the facade and turn once, or take a short diagonal after the apron."""
    delta = end-start
    forward = delta @ normal
    if forward < .15:
        return
    across = delta-forward*normal
    corners = [start+forward*normal]
    if across @ across < .36:
        corners = []
    else:
        inset = min(1.6, forward*.5)
        corners.extend((start+inset*normal, start+inset*normal+across))
    for corner in [*corners, None]:
        if corner is None and corners and forward < .65*np.linalg.norm(delta):
            continue
        coords = [start, end] if corner is None else [start, corner, end]
        line = sh.LineString(coords)
        strip = line.buffer(width/2, cap_style=2, join_style=3)
        if target is not None and strip.intersection(target).length < .35:
            # At an oblique kerb the nearest point may be just a corner.
            strip = strip.union(sh.Point(end).buffer(width/2, quad_segs=3))
            if strip.intersection(target).length < .35:
                continue
        if not len(blockers.query(strip, predicate='intersects')):
            return strip


# Outlines in facade-aligned coordinates. Each keeps its central crossing open.
PLAZAS = (
    ((-1,-.72),(1,-.72),(1,.72),(-1,.72)),
    ((-.66,-.8),(.66,-.8),(1,-.46),(1,.46),(.66,.8),(-.66,.8),(-1,.46),(-1,-.46)),
    ((-.48,-.83),(.48,-.83),(.48,-.39),(1,-.39),(1,.39),(.48,.39),(.48,.83),
     (-.48,.83),(-.48,.39),(-1,.39),(-1,-.39),(-.48,-.39)),
    ((-.48,-.68),(.48,-.68),(1,.76),(-1,.76)),
    ((-.5,-.87),(.5,-.87),(1,0),(.5,.87),(-.5,.87),(-1,0)),
    ((-1,-.58),(.4,-.58),(.4,-.85),(1,-.85),(1,.58),(-.4,.58),(-.4,.85),(-1,.85)),
    ((-.48,-.8),(.48,-.8),(.48,-.12),(1,-.12),(1,.78),(-1,.78),(-1,-.12),(-.48,-.12)),
    ((-1,-.8),(.55,-.8),(1,-.35),(1,.35),(.55,.8),(-1,.8)),
    ((-.96,-.57),(-.47,-.57),(-.47,-.81),(.47,-.81),(.47,-.57),(.96,-.57),
     (.96,.57),(.47,.57),(.47,.81),(-.47,.81),(-.47,.57),(-.96,.57)),
    tuple((math.cos(a),.76*math.sin(a)) for a in np.arange(16)*math.pi/8),
)


def landing(start, normal, end, shapes, barriers):
    delta = end-start
    forward = delta @ normal
    if forward < 4 or len(shapes) < 2:
        return
    tangent = np.array([normal[1], -normal[0]])
    centre = start+normal*min(6., forward*.5)
    if (sh.distance(sh.Point(centre), shapes) < 20).sum() < 2:
        return
    # Prefer broad undivided squares in long gaps and flare only where a
    # narrow building exit reaches the sidewalk.
    seed = int(centre[0]//12)*31+int(centre[1]//12)
    types = (seed%10, 4, 3) if forward >= 6 else (3, 6, 4)
    for half in (5.6, 4.2, 3.1, 2.1):
        if .87*half+.12 > forward*.5:
            continue
        for style in types:
            outline = np.asarray(PLAZAS[style]) @ np.array([tangent, normal])
            square = sh.Polygon(centre+half*outline)
            if not len(barriers.query(square, predicate='intersects')):
                return square


def forecourts(edges, network, barriers, parcel_offset):
    """Fill facade-aligned bays where a public walk follows the garden edge."""
    for a, b, normal, owner in edges:
        length = math.dist(a, b)
        count = max(1, int(length/3))
        points = np.linspace(a, b, count+1)
        # Probe both ends and the centre so a crossing path doesn't pave a whole lawn.
        probes = np.linspace(a, b, 2*count+1)
        rays = sh.linestrings(np.stack((probes, probes+normal*5.5), axis=1))
        samples, ids = network.query(rays, predicate='intersects')
        if not len(ids):
            continue
        depths = np.full(len(probes), np.inf)
        hits = sh.intersection(rays[samples], network.geometries[ids])
        np.minimum.at(depths, samples, sh.distance(sh.points(probes[samples]), hits))
        for k in range(count):
            d = depths[2*k:2*k+3]
            if not np.isfinite(d).all() or min(d) < .24 or np.ptp(d) > 1.65:
                continue
            left, right = points[k:k+2]
            # Extend just into the walk. The final union is trimmed to the actual kerb.
            reach = normal*(max(d)+.36)
            bay = sh.Polygon([left, right, right+reach, left+reach])
            blocked = barriers.query(bay, predicate='intersects')
            own = parcel_offset+owner
            if np.any(blocked != own):
                continue
            # Only overlap the narrow soil lip outside this parapet.
            if len(blocked):
                outer = sh.Polygon([left+normal*.32, right+normal*.32, right+reach, left+reach])
                soil = barriers.geometries[own]
                if outer.intersects(soil):
                    # A returning hedge can nick the end of the bay. Trim the
                    # corner but keep one continuous walk along the frontage.
                    trimmed = bay.difference(outer.intersection(soil))
                    if trimmed.geom_type != 'Polygon' or trimmed.area < .88*bay.area:
                        continue
                    bay = trimmed
            yield bay


def approaches(w, mesh, shapes):
    """Route to the finished pavement edge or a nearby path. Keep asphalt and median tops intact."""
    if not mesh.exits and not mesh.edges:
        return
    starts = np.array([a for a, _, _ in mesh.exits])
    extent = [*starts, *(p for edge in mesh.edges for p in edge[:2])]
    bounds = sh.box(*sh.MultiPoint(extent).bounds).buffer(22)
    targets = list(street_cells(w, bounds.bounds, pavement=True))
    sidewalk_count = len(targets)
    chunks = nearby(w, bounds.bounds)
    for j in sorted({i for c in chunks for i, _ in c.get('r', [])}):
        road = w.roads[j]
        if road.get('walk') and not road.get('drive') and not road.get('bridge') and not road.get('tunnel'):
            targets.append(sh.LineString(road['pts']).buffer(road['w']/2, quad_segs=2))
    network = sh.STRtree(targets)
    hard = obstacles(w, None, bounds, 0, paths=True)
    barriers = sh.STRtree([*hard.geometries, *shapes, *mesh.parcels])
    parcel_offset = len(hard.geometries)+len(shapes)
    widening = list(forecourts(mesh.edges, network, barriers, parcel_offset))
    paths = widening.copy()
    squares = []
    linked = set()
    invalid = mesh.gates.keys() - mesh.aprons.keys()
    for i, (start, normal, width) in enumerate(mesh.exits):
        if i in invalid:
            continue
        origin = sh.Point(start)
        ids = network.query(origin, predicate='dwithin', distance=20)
        if not len(ids):
            continue
        if sh.covers(network.geometries[ids], origin).any() or any(p.covers(origin) for p in paths):
            linked.add(i)
            continue
        nearest = sh.shortest_line(origin, network.geometries[ids])
        ends = sh.get_coordinates(nearest)[1::2]
        delta = ends-start
        side = np.abs(delta @ np.array([normal[1], -normal[0]]))
        score = np.linalg.norm(delta, axis=1)+side*.45
        score[delta @ normal < .15] = np.inf
        for ix in np.argsort(score, kind='stable')[:12]:
            if not np.isfinite(score[ix]):
                break
            strip = route(start, normal, ends[ix], width, barriers, targets[ids[ix]])
            if strip is None:
                continue
            paths.append(strip)
            linked.add(i)
            square = landing(start, normal, ends[ix], shapes, barriers)
            if square is not None and square.intersects(strip):
                squares.append(square)
            break

    # Tie unserved gates into a neighbour's route. Opposing gates take a
    # right-angle dogleg so both thresholds meet their path squarely.
    for i, (start, normal, width) in enumerate(mesh.exits):
        if i in linked or i in invalid:
            continue
        candidates = sorted(linked, key=lambda j: (math.dist(start, starts[j]), j))
        for j in candidates:
            end, facing, other_width = mesh.exits[j]
            delta = end-start
            forward = delta @ normal
            if forward < 2 or delta @ facing > -1 or math.dist(start,end) > 24 or normal @ facing > -.68:
                continue
            mid = forward*.5*normal
            line = sh.LineString([start, start+mid, end-mid, end])
            strip = line.buffer(min(width, other_width)/2, cap_style=2, join_style=3)
            if len(barriers.query(strip, predicate='intersects')):
                continue
            linked.add(i)
            paths.append(strip)
            square = landing(start, normal, end, shapes, barriers)
            if square is not None:
                squares.append(square)
            break
    if not paths:
        mesh.finish_gates(linked)
        return
    # Previously connected walks can accept a perpendicular spur even when
    # the nearest public sidewalk is beyond the search radius.
    for i, (start, normal, width) in enumerate(mesh.exits):
        if i in linked or i in invalid:
            continue
        origin = sh.Point(start)
        for j in np.argsort(sh.distance(origin, paths))[:3]:
            end = np.array(sh.ops.nearest_points(origin, paths[j])[1].coords[0])
            if math.dist(start,end) > 12:
                break
            strip = route(start, normal, end, width, barriers, paths[j])
            if strip is not None:
                linked.add(i)
                paths.append(strip)
                break
    mesh.finish_gates(linked)
    paving = sh.union_all(paths+squares)
    # Trim the joints exactly, including where a buffered bend grazes another walk.
    hits = network.query(paving, predicate='intersects')
    # Overlap raised sidewalks by up to one half-cell diagonal to hide raster seams.
    # At-grade paths still need exact joints.
    cuts = []
    if widening:
        pavement = sh.union_all(network.geometries[hits[hits < sidewalk_count]])
        cuts.append(pavement.buffer(-.36, quad_segs=1))
        hits = hits[hits >= sidewalk_count]
    if len(hits):
        cuts.append(sh.union_all(network.geometries[hits]))
    # Apply the same cuts to insets independently to avoid coincident-edge overlays.
    for shapes_to_pave, tile, height in ((paths+squares, 0, .051), (squares, 12, .06)):
        if not shapes_to_pave:
            continue
        surface = paving if tile == 0 else sh.union_all(squares)
        for cut in cuts:
            surface = surface.difference(cut)
        if tile:
            surface = surface.buffer(-.32, join_style=2)
        mesh.paving(surface, tile, height)


def build(w, key):
    mesh = Mesh()
    homes, shapes = [], []
    for i in w.chunks[key]['b']:
        b = w.buildings[i]
        x, z, X, Z = b['bb']
        if (math.floor((x+X)/2/w.chunk), math.floor((z+Z)/2/w.chunk)) != key:
            continue
        if not (85 <= b['area'] <= 3200 and b['h'] >= 4):
            continue
        if any(sh.Polygon(w.buildings[j]['ring']).contains(sh.box(x, z, X, Z).centroid) for j in getattr(w, 'gates', ()) if j != i):
            continue                                         # a tower on the roof of an open hall (gtchall.py)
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
        shapes.append(shape)
        asset = getattr(w, 'ultra_roofs', {}).get(i)
        entries = list(canopy_entries(asset, shape)) if asset else []
        mesh.fenced = .7 if any(bed.dwithin(shape, 9) for bed, _ in getattr(w, '_yard_beds', {}).get(key, ())) else .13
        frontage_details(mesh, shape, walk, blocked, storefront, kind, tower, rng, finishes, entries, asset)
    commons(w, key, mesh, homes)
    approaches(w, mesh, shapes)
    yardground.furnish(w, key, mesh)
    return mesh.arrays(w)


def _path(w, key):
    return yardground.folder(w)/f'start_yards_{key[0]}_{key[1]}.bin'


def _read(w, key, check=False):
    """Validate the header without paging in distant meshes during startup."""
    try:
        with _path(w, key).open('rb') as f:
            header = f.read(32)
            expected = w._yard_keys.get(key)
            if header != expected and (expected is None or w._yard_imports.get(key) != (expected, header)):
                return None
            count = f.read(4)
            n = int.from_bytes(count, 'little')
            if len(count) != 4 or os.fstat(f.fileno()).st_size != 36+24*n:
                return None
            if check:
                return True
            if n:
                data = f.read()
                if len(data) == 24*n:
                    return (np.frombuffer(data, 'f', 3*n).reshape(n, 3),
                            np.frombuffer(data, 'f', 2*n, 12*n).reshape(n, 2),
                            np.frombuffer(data, 'B', 4*n, 20*n).reshape(n, 4))
    except OSError:
        return None


def _stamps(folder):
    with os.scandir(folder) as entries:
        return {e.name: (e.stat().st_size, e.stat().st_mtime_ns) for e in entries}


def _stale(w, pages, known, report=lambda i, n: None):
    """Pages to build again.  `known`: file name -> (header, size, time) of the last start.  A file that has not changed since is
    not opened: on Windows every open waits for the virus scanner (42 s for the city)."""
    from concurrent.futures import ThreadPoolExecutor
    disk = _stamps(yardground.folder(w))
    missing, unknown = [], []
    for key in pages:
        name = _path(w, key).name
        header, *stamp = known.get(name, (None,))
        if name not in disk:
            missing.append(key)
        elif tuple(stamp) != disk[name] or header != w._yard_keys[key] and key in w._yard_imports:
            unknown.append(key)
        elif header != w._yard_keys[key]:
            missing.append(key)
    with ThreadPoolExecutor(16) as readers:
        for i, (key, good) in enumerate(zip(unknown, readers.map(lambda k: _read(w, k, check=True), unknown)), 1):
            if not good:
                missing.append(key)
            if i % 16 == 0:
                report(i, len(unknown))
    return sorted(missing)


def _remember(w, pages):
    """Record the validated pages for _stale()."""
    folder = yardground.folder(w)
    disk = _stamps(folder)
    names = {_path(w, key).name: w._yard_keys[key] for key in pages}
    yardground.save(folder / 'pages.pkl', {name: (header, *disk[name]) for name, header in names.items() if name in disk})


def cached(w, key):
    """Streaming is read-only. Missing pages wait for repair at next launch."""
    if key in getattr(w, '_yard_pages', ()):
        return _read(w, key)


def _save(w, key):
    arrays = build(w, key)
    n = len(arrays[0]) if arrays else 0
    path = _path(w, key)
    tmp = path.with_suffix(f'.{os.getpid()}.tmp')
    try:
        with tmp.open('wb') as f:
            f.write(w._yard_keys[key])
            f.write(n.to_bytes(4, 'little'))
            for array in arrays or ():
                f.write(np.ascontiguousarray(array))
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)
    return key


@lru_cache(1)
def _inputs(snapshot):
    with snapshot.open('rb') as f:
        return pickle.load(f)


def _worker(snapshot, key, layouts):
    view = _inputs(snapshot)
    return key, yardground.layout(view, key) if layouts else _save(view, key)


def _generate(w, pending, layouts=False, pool=None):
    import cityjobs
    import tempfile

    if pool is None or len(pending) <= 1:
        for key in pending:
            yield key, yardground.layout(w, key) if layouts else _save(w, key)
        return

    # Workers need terrain and placement inputs, not the live world's mesh
    # mapping, routing graph, collision indices or other runtime services.
    fields = ('path _yard_keys chunk chunks buildings roads rails areas trees parked lamps esc '
              'road_surface_tiles tree_keep _yard_slabs _yard_beds open_ground ultra_roofs hx hy tstep tnx tny tgrid qidx qstep qtile qntx qnty qidx_a qd')
    view = object.__new__(type(w))
    vars(view).update({k: vars(w)[k] for k in fields.split() if k in vars(w)})
    # Start dense pages first. Workers take the next free page as they finish.
    keys = sorted(pending, key=lambda k: -len(w.chunks[k]['b']))
    with tempfile.TemporaryDirectory(dir=w.path) as folder:
        snapshot = Path(folder)/'inputs.pkl'
        with snapshot.open('wb') as f:
            pickle.dump(view, f, pickle.HIGHEST_PROTOCOL)
        # Small repairs cannot amortize loading the whole world in every process.
        limit = min(8, max(2, len(keys) // 40)) if len(keys) <= 640 else max(8, len(keys) // 64)
        try:
            yield from cityjobs.completed(pool, _worker, ((snapshot, key, layouts) for key in keys), limit)
        finally:
            _inputs.cache_clear()  # release a local fallback snapshot


def _digest(*values):
    return hashlib.sha256(pickle.dumps(values, 5)).digest()


def _terrain(w, x, z):
    if not hasattr(w, 'tgrid'):
        return None
    x, z = x+w.hx, z+w.hy
    a, b = max(0, int(x/w.tstep)), max(0, int(z/w.tstep))
    n = math.ceil(w.chunk/w.tstep) + 2
    cuts = []
    if w.qidx is not None:
        size = w.qstep*w.qtile
        for j in range(max(0, int(z/size)), min(w.qnty, int((z+w.chunk)/size)+1)):
            for i in range(max(0, int(x/size)), min(w.qntx, int((x+w.chunk)/size)+1)):
                t = w.qidx_a[j, i]
                if t >= 0:
                    cuts.append((i, j, w.qstep, w.qd[t]))
    return _digest(x, z, w.tstep, w.tgrid[b:b+n, a:a+n], cuts)


@lru_cache(64)
def _mask(raw):
    cells = tile_data(raw)
    return (cells != 0).astype('B') + ((cells > 10) & (cells < 30))


def _surface(w, x, z):
    """Only the occupied and walkable masks enter street_cells, never exact kerb heights."""
    pieces = []
    for i in range(math.floor(x/300), math.floor((x+w.chunk)/300)+1):
        for j in range(math.floor(z/300), math.floor((z+w.chunk)/300)+1):
            raw = (w.road_surface_tiles or {}).get((i, j))
            if not raw:
                continue
            a, b = int(x*2)-600*i, int(z*2)-600*j
            n = int(w.chunk*2)
            part = _mask(raw)[max(0, b):b+n, max(0, a):a+n]
            if part.any():
                pieces.append((i, j, part.tobytes()))
    return pieces


def _inputs_by_chunk(w, pages):
    """Fingerprint source geometry before adding generated trees and slabs."""
    y = yardground
    layout = startcache.code_key(y.blocks, y.near_blocks, y._hash, y.noise, y.footpaths, y._near,
        y.gardened.__wrapped__, y.gardens, y._garden, y._species, y.layout, y._trees, y.stops,
        y.REACH, y.TREE_CELL, y.QUARTER, y.COURT, y.FRONT, y.WALK, y.GARDEN, y.PROMENADE, y.WEIGHTS,
        repr((y.CORNERS, y.SIZES, sorted(y.BROAD), sorted(y.CONIFERS))), y.treegen.pick, y.treegen.BUSH_KIND,
        obstacles, nearby, street_cells, tile_data.__wrapped__, footprint, section.__wrapped__, parts)
    mesh = _digest(Path(__file__).read_bytes(), Path(yardart.__file__).read_bytes(),
        startcache.code_key(y.furnish, y.barriers, y.plant, y._turned, y._ahead, y.stops, y.wear, y.sink,
                            y.noise, y._hash, y.SLAB, y.footpaths, y._near, getattr(type(w), 'th_v', None),
                            getattr(type(w), 'quay_cut_v', None)))
    extra, pois = defaultdict(list), defaultdict(list)

    def cell(x, z):
        return math.floor(x/w.chunk), math.floor(z/w.chunk)

    def region(a, b, X, Z):
        return tuple((i, j) for i in range(a, X+1) for j in range(b, Z+1))

    for rows in (w.parked, getattr(w, 'lamps', ())):
        for row in rows:
            extra[cell(*row[:2])].append(tuple(row))
    for stair in getattr(w, 'esc', {}).get('stairs', ()):
        line = [p[:2] for p in stair['path'][:6]]
        xs, zs = zip(*line)
        for k in region(*cell(min(xs), min(zs)), *cell(max(xs), max(zs))):
            extra[k].append(line)
    for area in getattr(w, 'open_ground', ()):
        xs, zs, X, Z = area.bounds
        for k in region(*cell(xs, zs), *cell(X, Z)):
            extra[k].append(area.wkb)
    businesses.cache_clear()
    points, kinds = businesses()
    for (x, z), kind in zip(sh.get_coordinates(points.geometries), kinds):
        pois[cell(x, z)].append((float(x), float(z), kind))

    gardens, regions, needed = {}, {}, set()
    for x, z in pages:
        q = y.QUARTER
        i, j = x//q, z//q
        # A garden is solved for a whole neighbourhood, including bordering obstacles.
        gardens[x, z] = (region(i*q-1, j*q-1, i*q+q, j*q+q) if y.gardened(i, j)
                         else region(x-1, z-1, x+1, z+1))
        a, b, X, Z = x-1, z-1, x+1, z+1
        for idx in w.chunks[x, z]['b']:
            l, t, r, u = w.buildings[idx]['bb']
            if cell((l+r)/2, (t+u)/2) == (x, z):
                # Include approaches extending beyond long building footprints.
                lo, top = cell(l-40, t-40)
                hi, bottom = cell(r+40, u+40)
                a, b, X, Z = min(a, lo), min(b, top), max(X, hi), max(Z, bottom)
        regions[x, z] = region(a, b, X, Z)
        needed.update(regions[x, z])
        needed.update(gardens[x, z])

    local, visual = {}, {}
    roofs = getattr(w, 'ultra_roofs', {})
    for k in sorted(needed):
        ch = w.chunks.get(k, {})
        ids = ch.get('t', [])
        x, z = (i*w.chunk for i in k)
        local[k] = _digest(k, w.chunk, extra.get(k), _surface(w, x, z),
            [(i, w.buildings[i], roofs.get(i)) for i in ch.get('b', ())],
            [(i, w.roads[i]) for i, _ in ch.get('r', ())],
            [w.areas[i] for i, _ in ch.get('a', ())], [w.rails[i] for i, _ in ch.get('rail', ())],
            w.trees[ids, :2], w.tree_keep[ids])
        visual[k] = _digest(local[k], pois.get(k), _terrain(w, x, z))
    _mask.cache_clear()
    keys = {k: _digest(layout, k, [local[t] for t in gardens[k]]) for k in pages}
    return keys, visual, regions, mesh


def prepare(w, progress, pool=None, point=None, stage=None, log=print):
    """Build missing and stale pages while the loading screen is active."""
    start = time.perf_counter()
    pages = sorted(k for k, ch in w.chunks.items() if ch.get('b'))
    w._yard_pages = set(pages)
    w._yard_keys = {}
    reuse = os.environ.get('SK242_STARTCACHE') != '0'
    done = 0

    def report(name, i, total):
        if stage:
            stage(name, i, total)

    try:
        folder = yardground.folder(w)
        folder.mkdir(exist_ok=True)
        # Already verified city-wide pages can be hard-linked without changing a running game's headers.
        w._yard_imports = yardground.read(folder / 'imported.pkl', {})
        path = folder / 'layouts.pkl'
        report('read', 0, 1)
        old, ground = yardground.read(path, ({}, {})) if reuse else ({}, {})
        report('read', 1, 1)
        read = time.perf_counter()
        report('validate', 0, len(pages))
        keys, visual, regions, code = _inputs_by_chunk(w, pages)
        checked = time.perf_counter()
        pending = [k for k in pages if keys[k] != old.get(k) or k not in ground] if w.road_surface_tiles else []
        ground = {k: ground[k] for k in pages if k in ground and w.road_surface_tiles}
        report('layout', 0, len(pending))
        for i, (key, result) in enumerate(_generate(w, pending, True, pool), 1):
            ground[key] = result
            report('layout', i, len(pending))
            if point:
                point(key)
        if pending or keys != old:
            yardground.save(path, (keys, ground))
        laid = time.perf_counter()
        tiles, rasters, changed = yardground.paving(w, ground, reuse, lambda i, n: report('pave', i, n))
        traffic = Path(w.path)/'start_yardtiles.pkl'
        if changed or pending or not traffic.exists():
            yardground.save(traffic, tiles)
        paved = time.perf_counter()
        if ground:
            yardground.apply(w, ground, tiles)
        applied = time.perf_counter()
        content = {k: _digest(row) for k, row in ground.items()}
        w._yard_signature = _digest(keys, content)
        for key in pages:
            w._yard_keys[key] = _digest(code, key, [(visual[k], content.get(k)) for k in regions[key]])
        known = yardground.read(folder / 'pages.pkl', {})
        missing = _stale(w, pages, known, lambda i, n: report('validate', i, n)) if reuse else pages
        report('validate', len(pages), len(pages))
        validated = time.perf_counter()
        progress(0, len(missing))
        for done, (key, _) in enumerate(_generate(w, missing, pool=pool), 1):
            progress(done, len(missing))
            if point:
                point(key)
        _remember(w, pages)
        log(f'[load] yards read={read-start:.3f}s inputs={checked-read:.3f}s '
            f'layouts={len(pending)} in {laid-checked:.3f}s rasters={rasters} tiles={changed} in {paved-laid:.3f}s '
            f'apply={applied-paved:.3f}s validate={validated-applied:.3f}s '
            f'cached={len(pages)-done}/{len(pages)} rebuilt={done} total={time.perf_counter()-start:.3f}s')
    except OSError as exc:
        log(f'[yards] unable to finish the courtyard cache: {exc}')
    return done
