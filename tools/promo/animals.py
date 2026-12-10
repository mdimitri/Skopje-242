"""Shots that follow an animal from behind.  The hero travels along under the ground, out of sight, so that the city
streams in round the animal."""
import math
import random

import birds
import dogs
import rig
from shots import Shot, common, span


def _hide_hero(d, x, y):
    wk = d.sim.walker
    wk.x, wk.y, wk.lx, wk.ly = x, y, x, y
    wk.az, wk.health = rig.gy(d, x, y) - 30.0, 100.0


def _spline(pts, u):
    """Catmull-Rom through pts; u 0..1 covers all of them, outside it carries straight on."""
    n = len(pts) - 1
    i = max(0, min(n - 1, int(math.floor(u * n))))
    k = u * n - i
    p0, p1, p2, p3 = pts[max(0, i - 1)], pts[i], pts[i + 1], pts[min(n, i + 2)]
    if k < 0.0 or k > 1.0:
        return tuple(a + (b - a) * k for a, b in zip(p1, p2))
    return tuple(0.5 * (2 * b + (c - a) * k + (2 * a - 5 * b + 4 * c - e) * k * k + (3 * b - a - 3 * c + e) * k * k * k)
                 for a, b, c, e in zip(p0, p1, p2, p3))


def _clearance(d, pts, base):
    """How much higher the flight must be at 41 points along it so that no roof is in the way (smoothed)."""
    need = []
    for i in range(41):
        x, h, y = _spline(pts, i / 40.0)
        top = max((rig.actors._bld_top(d.world, x + ox, y + oy) or -1e9) for ox in (-4, 0, 4) for oy in (-4, 0, 4))
        need.append(max(0.0, top + 4.0 - (base + h)))
    need = [max(need[max(0, i - 5): i + 6]) for i in range(41)]
    return [sum(need[max(0, i - 4): i + 5]) / len(need[max(0, i - 4): i + 5]) for i in range(41)]


def pigeon(beats, pts, hour=17.5, back=3.1, up=1.5, side=(1.1, 1.1), ahead=4.0, fov=62, flock=5, warm=3.0, env=None):
    """Fly with a pigeon through pts = [(x, metres above the ground at the first point, y), ...]."""
    def at(d, t):
        u = t / d.shot.dur
        x, h, y = _spline(pts, u)
        return x, h + d.vars["lift"][int(round(max(0.0, min(1.0, u)) * 40))], y

    def place(d, t, dt):
        base = d.vars["base"]
        for i, b in enumerate(d.vars["flock"]):
            lag = 0.0 if i == 0 else 0.05 + 0.045 * i
            x, h, y = at(d, t - lag)
            x2, h2, y2 = at(d, t - lag + 0.1)
            head = math.atan2(y2 - y, x2 - x)
            wide = 0.0 if i == 0 else (1 if i % 2 else -1) * (0.7 + 0.45 * (i // 2))
            b.x, b.y = x - math.sin(head) * wide, y + math.cos(head) * wide
            b.z = base + h + (0.0 if i == 0 else 0.25 * math.sin(3.0 * t + i * 2.1))
            b.h, b.state, b.t, b.sp, b.sw = head, "fly", 99.0, 7.0, False
            b.tx, b.ty = b.x + math.cos(head) * 30, b.y + math.sin(head) * 30
            if b not in d.sim.birds.live:
                d.sim.birds.live.append(b)
        lead = d.vars["flock"][0]
        _hide_hero(d, lead.x, lead.y)

    def setup(d):
        x, _h, y = pts[0]
        d.vars["base"] = rig.gy(d, x, y)
        d.vars["lift"] = _clearance(d, pts, d.vars["base"])
        rig.foot(d, x, y)
        common(d, env, None, 50, 70)
        rng = random.Random(31)
        d.sim.birds.live.clear()
        d.vars["flock"] = [birds.Bird(x, y, "pigeon", rng) for _ in range(flock)]
        d.vars.pop("camh", None)

    def cam(d, t, u):
        b = d.vars["flock"][0]
        h = rig.smooth_angle(d, "camh", b.h, 4.0)
        fx, fy = math.cos(h), math.sin(h)
        s = span(side, u)
        k = ahead / back                                       # aim past the bird along the line of sight: it stays mid-frame
        return ((b.x - fx * back - fy * s, b.z + up, b.y - fy * back + fx * s),
                (b.x + fx * ahead + fy * s * k, b.z - up * k * 0.55, b.y + fy * ahead - fx * s * k), fov)
    s = Shot(beats, setup=setup, tick=place, cam=cam, hour=hour, warm=warm)
    s.small = True                                           # keep the flock drawn however high it flies
    return s


def clear_run(d, near, toward, length):
    """A straight stretch of open ground near `near`, heading roughly `toward` (radians): no walls, posts, trees or kerbside
    furniture on it or just behind it (where the camera is)."""
    w = d.world

    def free(x, y):
        if rig.actors._bld_top(w, x, y) is not None or w.surface(x, y) in (1, 2, 3):
            return False
        return not any((p[0] - x) ** 2 + (p[1] - y) ** 2 < (p[2] + 1.0) ** 2 for p in w.points_near(x, y, 2.0))

    for ring in range(0, 200, 4):
        for i in range(max(1, ring // 2)):
            a = i * math.tau / max(1, ring // 2)
            x, y = near[0] + ring * math.cos(a), near[1] + ring * math.sin(a)
            for turn in (0.0, 0.5, -0.5, 1.1, -1.1, 1.7, -1.7, math.pi):
                c, s = math.cos(toward + turn), math.sin(toward + turn)
                if all(free(x + c * k - s * o, y + s * k + c * o) for k in range(-4, int(length) + 4) for o in (-1.0, 0.0, 1.0)):
                    return rig.Path([(x - c * 10, y - s * 10), (x + c * (length + 20), y + s * (length + 20))]), 10.0
    raise ValueError(f"no open ground near {near}")


def dog(beats, near, toward, speed=2.2, hour=17.5, back=2.2, up=1.0, side=(0.8, 0.8), ahead=2.0, fov=55, pose="stand",
        coat=0, flock_at=None, warm=2.5, env=None, orbit=None):
    """Follow a stray over open ground found by clear_run(near, toward).  flock_at: metres ahead where
    pigeons peck until the dog runs in.  orbit: (from, to) degrees round the dog instead of following behind it."""
    def put(d, t, dt):
        dg, path = d.vars["dog"], d.vars["path"]
        s = d.vars["s0"] + speed * max(t, 0.0)
        x, y, h = path.at(s, 3.0)
        dg.x, dg.y, dg.h = x, y, h
        dg.gz = d.world.level(x, y, 1e9)
        dg.spd, dg.pose, dg.state, dg.t = speed, pose, "promo", 99.0
        dg.anim += speed * dt
        dg.happy = 1.0 if speed == 0 and pose != "sleep" else 0.0
        if dg not in d.sim.dogs.live:
            d.sim.dogs.live.append(dg)
        _hide_hero(d, x, y)
        for b in d.vars["birds"]:
            if b.state != "fly" and (b.x - x) ** 2 + (b.y - y) ** 2 < 9.0:
                d.sim.birds.flush(x, y, 6.0)
                break

    def setup(d):
        path, s0 = clear_run(d, near, math.radians(toward), max(6.0, speed * d.shot.dur))
        d.vars["path"], d.vars["s0"] = path, s0
        x, y, h = path.at(s0, 3.0)
        rig.foot(d, x, y)
        common(d, env, None, 40, 40)
        rng = random.Random(17 + coat)
        d.sim.dogs.live.clear()
        dg = d.vars["dog"] = dogs.Dog(x, y, rng, (x, y), ("promo", x, y))
        dg.coat, dg.chaser, dg.friend, dg.curious = coat, False, False, False
        d.sim.birds.live.clear()
        d.vars["birds"] = []
        if flock_at:
            for i in range(9):
                fx, fy, _h = path.at(s0 + flock_at + rng.uniform(-1.5, 1.5), 3.0)
                b = birds.Bird(fx + rng.uniform(-1.2, 1.2), fy + rng.uniform(-1.2, 1.2), "pigeon", rng)
                b.gy = b.z = d.world.ground_y(b.x, b.y)
                b.state, b.t = ("peck" if i % 2 else "idle"), 60.0
                d.sim.birds.live.append(b)
                d.vars["birds"].append(b)
        rig.clear_around(d, x, y, 3.0, cars=False)
        d.vars.pop("camh", None)

    def cam(d, t, u):
        dg = d.vars["dog"]
        h = rig.smooth_angle(d, "camh", dg.h, 3.0)
        z = dg.gz
        if orbit:
            return rig.around(d, dg.x, dg.y, z, h + math.radians(span(orbit, u)), back, up, 0.4, fov)
        fx, fy = math.cos(h), math.sin(h)
        s = span(side, u)
        return ((dg.x - fx * back - fy * s, z + up, dg.y - fy * back + fx * s),
                (dg.x + fx * ahead, z + 0.35, dg.y + fy * ahead), fov)
    return Shot(beats, setup=setup, tick=put, cam=cam, hour=hour, warm=warm)
