"""Helpers for reel scripts: put the hero / vehicles somewhere, move them smoothly, aim the camera.
World coordinates are (x, y) metres on the ground; a camera point is (x, height, y)."""
import math
import random

import actors
import characters
import vehicles

TAU = math.tau


def gy(d, x, y):
    return d.world.ground_y(x, y)


def lerp(a, b, k):
    return a + (b - a) * k


def ease(u):
    u = max(0.0, min(1.0, u))
    return u * u * (3 - 2 * u)


def out(u, p=3.0):
    return 1.0 - (1.0 - max(0.0, min(1.0, u))) ** p


def me(d):
    return d.sim.car if d.sim.mode == "car" else d.sim.walker


def top(d, o):
    return o.az if o.az is not None else gy(d, o.x, o.y)


# ------------------------------------------------------------ world state
def env(d, traffic=1.0, peds=1.0, weather=0, wet=None, dof=0.0):            # dof at 2x render size draws stripes
    s = d.sim
    s.dens_traffic, s.dens_peds = traffic, peds
    d.cfg["weather"], d.cfg["dof_k"], d.cfg["dof"] = weather, dof, dof > 0
    d.wx.reset(weather)
    if weather == 0:
        d.wx.wetness = d.wx.rain = d.wx.cloud = 0.0 if wet is None else wet
    s.wanted.sync_cfg(d.cfg)
    d.cfg["wanted_on"] = False


def hero(d, lik):
    d.cfg["lik"] = lik
    characters.apply(d.sim, lik)


def foot(d, x, y, h=0.0, snap=False, z=None):
    """The hero stands at (x, y) facing h (snap: on the nearest pavement)."""
    s = d.sim
    if s.mode == "car":
        s.exit_car(force=True)
    wk = s.walker
    if snap:
        s.teleport(x, y)
        x, y = wk.x, wk.y
    wk.x, wk.y, wk.h, wk.lx, wk.ly = x, y, h, x, y
    wk.vx = wk.vy = 0.0
    wk.indoor, wk.az = None, d.world.level(x, y, 1e9) if z == "deck" else (z if z is not None else gy(d, x, y))
    wk.health = 100.0
    s.safe, s.safe_z = (x, y, h), wk.az
    return wk


def _body_class(kind):
    """The game builds an armoured carrier and a helicopter as their own classes: a plain Body makes the simulation raise every step."""
    if kind == vehicles.BTR:
        return actors.Apc
    return actors.Heli if kind in (vehicles.HELI, vehicles.POLHELI) else actors.Body


def board(d, kind, x, y, h, color=1):
    """The hero sits in a new vehicle of this kind at (x, y)."""
    s = d.sim
    old = s.car if s.mode == "car" else None
    car = _body_class(kind)(x, y, h, kind, color)
    car.az = d.world.level(x, y, 1e9)
    car.lx, car.ly = x, y
    if old is not None and old in s.bodies:
        s.bodies.remove(old)
    s.bodies.append(car)
    s._board(car)
    s.safe = (x, y, h)
    return car


def body(d, kind, x, y, h, color=1, **attrs):
    """A parked / posed vehicle."""
    b = _body_class(kind)(x, y, h, kind, color)
    b.az = d.world.level(x, y, 1e9)
    b.empty = True
    for k, v in attrs.items():
        setattr(b, k, v)
    d.sim.bodies.append(b)
    return b


def clear_around(d, x, y, r, cars=True, peds=True):
    s = d.sim
    if cars:
        s.traffic.cars[:] = [c for c in s.traffic.cars if (c.x - x) ** 2 + (c.y - y) ** 2 > r * r]
        s.bodies[:] = [b for b in s.bodies if b is s.car or (b.x - x) ** 2 + (b.y - y) ** 2 > r * r]
    if peds:
        s.peds.list = [p for p in s.peds.list if (p.x - x) ** 2 + (p.y - y) ** 2 > r * r]


def empty_road(d, x, y, r=60.0):
    """No vehicle of any kind near (x, y): traffic, buses and parked ones (call every step: they keep coming)."""
    s = d.sim
    near = lambda o: (o.x - x) ** 2 + (o.y - y) ** 2 < r * r
    s.traffic.cars[:] = [c for c in s.traffic.cars if not near(c)]
    s.transit.buses[:] = [b for b in s.transit.buses if not near(b.body)]
    s.bodies[:] = [b for b in s.bodies if b is s.car or not near(b)]


def fill_traffic(d, cars=60, peds=90, rmin=15, rmax=170):
    """Populate the streets round the hero at once (the game itself only spawns far away)."""
    x, y = me(d).x, me(d).y
    for _ in range(cars):
        d.sim.traffic.spawn(x, y, rmin, rmax)
    for _ in range(peds):
        d.sim.peds.spawn(x, y, rmin, rmax)


# ------------------------------------------------------------ routes along the streets
class Path:
    def __init__(self, pts):
        self.pts = pts
        self.cum = [0.0]
        for (ax, ay), (bx, by) in zip(pts, pts[1:]):
            self.cum.append(self.cum[-1] + math.hypot(bx - ax, by - ay))
        self.len = self.cum[-1]

    def raw(self, s):
        s = max(0.0, min(self.len - 1e-3, s))
        lo, hi = 0, len(self.cum) - 1
        while hi - lo > 1:
            mid = (lo + hi) // 2
            lo, hi = (mid, hi) if self.cum[mid] <= s else (lo, mid)
        (ax, ay), (bx, by) = self.pts[lo], self.pts[lo + 1]
        k = (s - self.cum[lo]) / max(1e-6, self.cum[lo + 1] - self.cum[lo])
        return ax + (bx - ax) * k, ay + (by - ay) * k

    def at(self, s, smooth=6.0):
        """-> (x, y, heading), the corners rounded over +- smooth metres."""
        xs = [self.raw(s + smooth * k / 3.0) for k in range(-3, 4)]
        x, y = sum(p[0] for p in xs) / 7, sum(p[1] for p in xs) / 7
        a, b = self.raw(s - 4.0), self.raw(s + 4.0)
        return x, y, math.atan2(b[1] - a[1], b[0] - a[0])


def route(d, x, y, toward, length=400.0, lane=True):
    """A drivable path from near (x, y), keeping as close to the compass heading `toward` (radians) as the streets allow."""
    w = d.world
    best = None
    for i, e in enumerate(w.edges):
        if not e["drive"] or e["len"] < 15 or e.get("tunnel") or e["cls"] in ("service", "living_street", "track"):
            continue
        px, py = e["pts"][0]
        if abs(px - x) > 250 or abs(py - y) > 250:
            continue
        for k in range(0, int(e["len"]), 8):
            px, py, dx, dy = w.edge_point(e, k)
            for sign in ((1,) if e["ow"] else (1, -1)):
                diff = abs((math.atan2(dy * sign, dx * sign) - toward + math.pi) % TAU - math.pi)
                score = math.hypot(px - x, py - y) + 40.0 * diff + (0 if e["cls"] in ("primary", "secondary", "trunk") else 15)
                if best is None or score < best[0]:
                    best = (score, i, sign, k)
    _, i, sign, s0 = best
    pts, total, seen = [], 0.0, set()
    while total < length:
        e = w.edges[i]
        seen.add(i)
        seg = list(e["pts"]) if sign == 1 else list(e["pts"])[::-1]
        off = (min(e["w"] / 4.0, 4.0) if not e["ow"] else 0.0) if lane else 0.0
        done = (s0 if sign == 1 else e["len"] - s0) if not pts else 0.0
        run = 0.0
        for (ax, ay), (bx, by) in zip(seg, seg[1:]):
            L = math.hypot(bx - ax, by - ay) or 1e-6
            nx, ny = -(by - ay) / L, (bx - ax) / L                 # to the driver's right (y points south)
            for px, py, at in ((ax, ay, run), (bx, by, run + L)):
                if at >= done:
                    p = (px + nx * off, py + ny * off)
                    if not pts or math.hypot(p[0] - pts[-1][0], p[1] - pts[-1][1]) > 1.0:
                        if pts:
                            total += math.hypot(p[0] - pts[-1][0], p[1] - pts[-1][1])
                        pts.append(p)
            run += L
        end = e["b"] if sign == 1 else e["a"]
        ex, ey, edx, edy = w.edge_point(e, e["len"] if sign == 1 else 0.0)
        h = math.atan2(edy * sign, edx * sign)
        options = []
        for j, sg in w.out.get(end, ()):
            if j == i:
                continue
            f = w.edges[j]
            _a, _b, dx, dy = w.edge_point(f, min(f["len"], 8.0) if sg == 1 else max(0.0, f["len"] - 8.0))
            hh = math.atan2(dy * sg, dx * sg)
            turn = abs((hh - h + math.pi) % TAU - math.pi)
            if turn > 2.2:
                continue
            pull = abs((hh - toward + math.pi) % TAU - math.pi)
            options.append((turn + 0.35 * pull + (2.0 if j in seen else 0.0) + (0.4 if f["cls"] in ("service", "living_street") else 0.0), j, sg))
        if not options:
            break
        _, i, sign = min(options)
        s0 = 0.0
    return Path(pts)


def drive_along(d, path, s, speed, body_=None):
    """Move a vehicle exactly along the path (call after the simulation step)."""
    c = body_ or d.sim.car
    x, y, h = path.at(s)
    turn = (path.at(s + 5.0)[2] - h + math.pi) % TAU - math.pi
    c.x, c.y, c.lx, c.ly = x, y, x, y
    c.h = h
    c.vx, c.vy = math.cos(h) * speed, math.sin(h) * speed
    c.w = 0.0
    c.az = d.world.level(x, y, c.az + 1.5 if c.az is not None else 1e9)
    c.steer = max(-1.0, min(1.0, turn * 3.0))
    c.health = 100.0
    c.fuel = 100.0


# ------------------------------------------------------------ is the view free?
def blocked(d, cam, tgt):
    """Is the camera inside or against something, or a building / post between it and what it looks at?"""
    w = d.world
    cx, ch, cy = cam
    tx, th_, ty = tgt
    for ox, oy in ((0, 0), (1.5, 0), (-1.5, 0), (0, 1.5), (0, -1.5)):
        top_ = actors._bld_top(w, cx + ox, cy + oy)
        if top_ is not None and ch < top_ + 1.0:
            return True
    dist = math.hypot(tx - cx, ty - cy)
    for i in range(1, 24):
        k = i / 32.0                                     # the nearer three quarters: the subject itself is at the end
        x, h, y = cx + (tx - cx) * k, ch + (th_ - ch) * k, cy + (ty - cy) * k
        top_ = actors._bld_top(w, x, y)
        if top_ is not None and h < top_:
            return True
        if k * dist < 14.0:
            for p in w.points_near(x, y, 1.2):
                if (p[0] - x) ** 2 + (p[1] - y) ** 2 < (p[2] + 0.45) ** 2 and (len(p) < 5 or p[3] - 0.5 < h < p[4] + 0.5):
                    return True
    for p in w.points_near(cx, cy, 2.5):
        if (p[0] - cx) ** 2 + (p[1] - cy) ** 2 < (p[2] + 1.0) ** 2 and (len(p) < 5 or p[3] - 0.5 < ch < p[4] + 0.5):
            return True
    # tree crowns (the collision points are only the trunks): the camera in one, or one close in front of the lens
    for k, grow in ((0.0, 1.0), (0.06, 0.0), (0.12, 0.0), (0.2, -0.5), (0.3, -1.0)):
        x, h, y = cx + (tx - cx) * k, ch + (th_ - ch) * k, cy + (ty - cy) * k
        for tx_, ty_, r in trees_near(w, x, y, 7.0):
            if (tx_ - x) ** 2 + (ty_ - y) ** 2 < max(0.0, r + grow) ** 2 and 1.5 < h - w.ground_y(tx_, ty_) < 11.0:
                return True
    return False


def trees_near(w, x, y, r):
    """[(x, y, crown radius)] of the standing trees round a spot."""
    grid = getattr(w, "_promo_trees", None)
    if grid is None:
        grid = w._promo_trees = {}
        for row in w.trees[w.tree_keep]:
            if int(row[3]) != 255:                                   # 255: shrubs
                grid.setdefault((int(row[0] // 16), int(row[1] // 16)), []).append((row[0], row[1], row[2]))
    out_ = []
    for gx in range(int((x - r) // 16), int((x + r) // 16) + 1):
        for gy_ in range(int((y - r) // 16), int((y + r) // 16) + 1):
            out_ += [t for t in grid.get((gx, gy_), ()) if (t[0] - x) ** 2 + (t[1] - y) ** 2 < r * r]
    return out_


def open_spot(d, x, y, clear=9.0):
    """The nearest point to (x, y) with nothing standing round it (for close-ups of the hero)."""
    w = d.world

    def free(px, py):
        for rad in (0.0, clear * 0.5, clear):
            for i in range(8):
                if actors._bld_top(w, px + rad * math.cos(i * TAU / 8), py + rad * math.sin(i * TAU / 8)) is not None:
                    return False
        if any((p[0] - px) ** 2 + (p[1] - py) ** 2 < 9.0 for p in w.points_near(px, py, 3.0)):
            return False
        return not trees_near(w, px, py, 6.0)

    for ring in range(0, 60, 3):
        for i in range(max(1, ring)):
            px, py = x + ring * math.cos(i * TAU / max(1, ring)), y + ring * math.sin(i * TAU / max(1, ring))
            if free(px, py):
                if ring:
                    print(f"[promo] shot {d.i}: open spot {px:.0f},{py:.0f} (asked {x:.0f},{y:.0f})", flush=True)
                return px, py
    return x, y


def free_view(d, view, turns=(0, 12, -12, 25, -25, 40, -40, 60, -60, 90, -90), scales=(1.0, 0.82, 1.2, 0.65)):
    """view(u, turn_deg, scale) -> (cam, target, fov).  Pick the turn / scale whose whole move is unobstructed."""
    best = None
    for s in scales:
        for t in turns:
            bad = sum(blocked(d, *view(i / 10.0, t, s)[:2]) for i in range(11))
            if best is None or bad < best[0]:
                best = (bad, t, s)
            if not bad:
                return t, s
    print(f"[promo] shot {d.i}: view blocked at {best[0]} of 11 points", flush=True)
    return best[1], best[2]


# ------------------------------------------------------------ cameras
def around(d, x, y, z, ang, dist, height, look=1.0, fov=55.0):
    return (x + math.cos(ang) * dist, z + height, y + math.sin(ang) * dist), (x, z + look, y), fov


def rel(d, o, back=0.0, side=0.0, up=2.0, ahead=0.0, look=1.0, fov=55.0, tside=0.0, h=None):
    """Camera placed relative to an object's heading (side > 0 = its right)."""
    h = o.h if h is None else h
    fx, fy = math.cos(h), math.sin(h)
    rx, ry = -fy, fx
    z = top(d, o)
    return ((o.x - fx * back + rx * side, z + up, o.y - fy * back + ry * side),
            (o.x + fx * ahead + rx * tside, z + look, o.y + fy * ahead + ry * tside), fov)


def smooth(d, key, value, rate, dt=1 / 60):
    """Exponentially smoothed value that remembers itself per key (a tuple of numbers or an angle-free number)."""
    old = d.vars.get(key)
    k = 1.0 - math.exp(-rate * dt)
    if old is None:
        new = value
    elif isinstance(value, tuple):
        new = tuple(o + (v - o) * k for o, v in zip(old, value))
    else:
        new = old + (value - old) * k
    d.vars[key] = new
    return new


def smooth_angle(d, key, value, rate, dt=1 / 60):
    old = d.vars.get(key, value)
    new = old + ((value - old + math.pi) % TAU - math.pi) * (1.0 - math.exp(-rate * dt))
    d.vars[key] = new
    return new
