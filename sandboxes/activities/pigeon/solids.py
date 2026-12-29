"""What else a pigeon can sit on or bump into: vehicles, trains, people, trees, lamps and posts. Metres, world x and z.
The shapes are height maps of the drawn meshes, made by tools/pigeon_tops.py."""
import math

import numpy as np

import trains
import treegen
import vehicles

from .bird import ASSETS

STEP = .01
REACH = 14.                                                      # how far around the bird things are looked up
_file = np.load(ASSETS / "tops.npz")
_have, _maps = set(_file.files), {}


def shape(key):
    """(heights, x0, z0, cell) of a mesh seen from above, or None."""
    if key not in _maps:
        _maps[key] = (_file[key]*np.float32(STEP), *_file[key+"@"].tolist()) if key in _have else None
    return _maps[key]


def height(m, x, z):
    """Height of a map at a point of its own space, 0 beside it; smooth between two cells that differ little."""
    h, x0, z0, cell = m
    x, z = (x-x0)/cell-.5, (z-z0)/cell-.5
    i, j = math.floor(x+.5), math.floor(z+.5)
    if not (0 <= i < h.shape[0] and 0 <= j < h.shape[1]):
        return 0.
    y = float(h[i, j])
    a, b = math.floor(x), math.floor(z)
    if y and 0 <= a < h.shape[0]-1 and 0 <= b < h.shape[1]-1:
        p, q, r, s = map(float, h[a:a+2, b:b+2].ravel())
        if max(p, q, r, s)-min(p, q, r, s) < .15:
            u, v = x-a, z-b
            return (p*(1-u)+r*u)*(1-v)+(q*(1-u)+s*u)*v
    return y


class Thing:
    """A solid with a place and a heading; `own` and `part` find it again in the next frame."""
    __slots__ = ("own", "part", "x", "y", "z", "h", "pitch", "roll", "map", "l", "w", "top", "far", "v")

    def __init__(self, own, part, x, y, z, h, pitch=0., roll=0., map_=None, l=0., w=0., top=0., v=0.):
        self.own, self.part, self.x, self.y, self.z, self.h, self.pitch, self.roll = own, part, float(x), float(y), float(z), float(h), float(pitch), float(roll)
        self.map, self.l, self.w, self.top, self.v = map_, l, w, top, float(v)
        if map_:
            a, x0, z0, cell = map_
            self.far = math.hypot(max(-x0, x0+a.shape[0]*cell), max(-z0, z0+a.shape[1]*cell))
        else:
            self.far = math.hypot(l, w)

    def local(self, x, z):
        c, s, x, z = math.cos(self.h), math.sin(self.h), x-self.x, z-self.z
        return x*c+z*s, z*c-x*s

    def world(self, x, z):
        c, s = math.cos(self.h), math.sin(self.h)
        return self.x+x*c-z*s, self.z+x*s+z*c

    def at(self, x, z):
        """Height of its top at a point of the world, or None beside it."""
        if abs(x-self.x) > self.far or abs(z-self.z) > self.far:
            return None
        x, z = self.local(x, z)
        if self.map:
            y = height(self.map, x, z)
            if not y:
                return None
        elif abs(x) > self.l or abs(z) > self.w:
            return None
        else:
            y = self.top
        return self.y+y+x*math.tan(self.pitch)-z*math.sin(self.roll)


class Solids:
    def __init__(self, world):
        self.w, self.things, self.people, self.posts, self.trees, self.spot = world, [], [], [], [], None

    def update(self, sim, x, z):
        """Look around the bird once in a frame, after the city has moved."""
        w, near, out = self.w, REACH, []
        for c in sim.traffic.cars:
            if abs(c.x-x) < near+9 and abs(c.y-z) < near+9:
                self._vehicle(out, c, c.gz if c.gz == c.gz else w.ground_y(c.x, c.y), c.v)
        for b in sim.bodies:
            if abs(b.x-x) < near+9 and abs(b.y-z) < near+9:
                self._vehicle(out, b, b.az if b.az is not None else w.ground_y(b.x, b.y), math.hypot(b.vx, b.vy))
        for t in sim.trains.trains:
            for k in range(trains.CARS):
                px, pz, y, h = t.line.at(t.s-t.d*(k*(trains.CAR_L+trains.GAP)+trains.CAR_L/2))
                if abs(px-x) < near+11 and abs(pz-z) < near+11:
                    rise = (t.line.at(t.s+7)[2]-t.line.at(t.s-7)[2])/14
                    length, wide, top = {"passenger": (9.8, 1.4, 3.65), "cargo": (8.5, 1.39, 3.48)}.get(t.kind, (8.1, .55, 3.18))
                    out.append(Thing(t, k, px, y, pz, h, math.atan(rise), 0., None, length, wide, top, 0. if t.wait > 0 else t.v))
        self.things = out
        self.people = [p for p in sim.peds.list if p.mode in ("walk", "flee", "rage") and abs(p.x-x) < near and abs(p.y-z) < near]
        spot = int(x//4), int(z//4), w.broken_ver
        if spot != self.spot:
            self.spot = spot
            self._standing(x, z)

    def _vehicle(self, out, c, y, v):
        k, name = c.kind, vehicles.IDS[c.kind]
        length, width, _, _, roof = vehicles.DIMS[k][:5]
        y, pitch, roll = float(y), c.pitch, c.roll
        if not (math.isfinite(y) and math.isfinite(pitch) and math.isfinite(roll)):
            y, pitch, roll = self.w.ground_y(c.x, c.y), 0., 0.
        out.append(Thing(c, 0, c.x, y, c.y, c.h, pitch, roll, shape("car"+name), length/2, width/2, roof, v))
        trailer = shape("trailer"+name)
        if trailer:
            back = c.h if c.trh is None else c.trh
            bus = k == vehicles.ARTIC_BUS
            hitch = vehicles.ARTIC_HINGE if bus else vehicles.RIGS[k].hitch
            x, z = c.x+math.cos(c.h)*hitch, c.y+math.sin(c.h)*hitch
            if bus:                                              # its rear is modelled around the middle of the whole bus
                x, z = x-math.cos(back)*hitch, z-math.sin(back)*hitch
            else:
                y, pitch, roll = (own if own is not None else a for own, a in
                                  ((getattr(c, "tgz", None), y), (getattr(c, "tpitch", None), pitch), (getattr(c, "troll", None), roll)))
            out.append(Thing(c, 1, x, y, z, back, pitch, roll, trailer, v=v))

    def _standing(self, x, z):
        """Trees and posts around the bird: the ones that still stand, from the city's own colliders."""
        w, self.trees, self.posts = self.w, [], []
        for px, pz, r, lo, hi, *_ in w.points_near(x, z, REACH+8):
            if abs(px-x) > REACH+8 or abs(pz-z) > REACH+8:
                continue
            if r >= .45 and w.has_tree(px, pz):
                species, variant, yaw, scale, _ = treegen.pick(px, pz, *w.tree_info(px, pz))
                y = float(w.th(px, pz))
                parts = [(shape(f"{part}{species}{variant}"), scale) for part in ("crown", "branch")]
                far = max((max(m[0].shape)*m[3] for m, _ in parts if m), default=0)*scale
                self.trees.append((float(px), y, float(pz), math.cos(yaw), math.sin(yaw), parts, far, 0. if species == "bush" else .18*scale))
            elif hi-lo < 25:
                self.posts.append((float(px), float(pz), float(r), float(lo), float(hi)))

    def _tree(self, t, x, z):
        """Surfaces of a tree at a point: the top of the leaves and the highest branch."""
        px, y, pz, c, s, parts, far, _ = t
        x, z = x-px, z-pz
        if abs(x) < far and abs(z) < far:
            for m, scale in parts:
                if m:
                    h = height(m, (x*c+z*s)/scale, (z*c-x*s)/scale)
                    if h > .3:
                        yield y+h*scale-.03

    def again(self, t):
        """Where a thing is now, one frame later. None when it is gone."""
        if t.own in self.people:
            p = t.own
            return Thing(p, 0, p.x, self._head(p), p.y, p.h, v=p.v)
        return next((q for q in self.things if q.own is t.own and q.part == t.part), None)

    def _head(self, p):
        import gl3d
        return (p.gz if p.gz is not None else self.w.ground_y(p.x, p.y))+p.hy+1.75*gl3d.ped_scale(p.arch)

    def floor(self, x, z, top, wide=False):
        """(height, what it belongs to) of the highest surface not above `top`. wide: posts and heads catch a landing bird easily."""
        best, own = -1e9, None
        for t in self.things:
            y = t.at(x, z)
            if y is not None and best < y <= top:
                best, own = y, t
        for t in self.trees:
            for y in self._tree(t, x, z):
                if best < y <= top:
                    best, own = y, None
        r = .4 if wide else .16
        for px, pz, pr, _, hi in self.posts:
            if best < hi <= top and math.hypot(px-x, pz-z) < max(pr, r):
                best, own = hi, None
        for p in self.people:
            if math.hypot(p.x-x, p.y-z) < r:
                y = self._head(p)
                if best < y <= top:
                    best, own = y, Thing(p, 0, p.x, y, p.y, p.h, v=p.v)
        return best, own

    def wall(self, x, z, y):
        """Is a point at height y inside a vehicle, a trunk, a post or a person?"""
        for t in self.things:
            h = t.at(x, z)
            if h is not None and t.y-.3 < y < h:
                return True
        for t in self.trees:
            if t[7] and math.hypot(t[0]-x, t[2]-z) < t[7] and y < t[1]+2.6:
                return True
        for px, pz, r, lo, hi in self.posts:
            if lo < y < hi and math.hypot(px-x, pz-z) < min(r, .3):
                return True
        for p in self.people:
            g = p.gz if p.gz is not None else self.w.ground_y(p.x, p.y)
            if g+.6 < y < self._head(p) and math.hypot(p.x-x, p.y-z) < .22:
                return True
        return False

    def magnet(self, x, z, y):
        """The middle of the post or head just under a landing bird, or None."""
        spots = [(px, pz, hi) for px, pz, r, _, hi in self.posts if r < .3]+[(p.x, p.y, self._head(p)) for p in self.people]
        near = [(math.hypot(px-x, pz-z), px, pz) for px, pz, h in spots if -.3 < y-h < 4.5]
        d, px, pz = min(near, default=(9, 0, 0))
        return (px, pz) if d < .45 else None

    def hit(self, x, z, y):
        """The vehicle that has run into the bird, or None."""
        for t in self.things:
            h = t.at(x, z)
            if h is not None and t.y-.3 < y < h-.25:
                return t
        return None
