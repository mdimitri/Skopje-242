"""Building blocks of a reel: each returns a Shot whose length is given in beats of the reel's song."""
import math

import rig

R = math.radians


class Shot:
    def __init__(self, beats, setup=None, cam=None, drive=None, tick=None, hour=10.0, warm=3.0, hud=False):
        self.beats, self.setup, self.cam, self.drive, self.tick = beats, setup, cam, drive, tick
        self.hour, self.warm, self.hud = hour, warm, hud
        self.dur = 0.0                                   # seconds, filled in by the Reel
        self.paint = None                                # a map shot draws its own picture (mapfx.py)
        self.rate, self.freeze = None, None              # time effects, see timed()
        self.viz = None                                  # u -> (look, how, progress, reach) while the picture is part blueprint, see holo()


MODES = {"blue": 0, "heat": 1, "ghost": 2, "neon": 3}
HOWS = {"scan": 0, "sweep": 1, "dissolve": 2, "iris": 3}


def holo(shot, look="blue", how="scan", u0=0.0, u1=0.5, back=False, reach=None):
    """The same frame drawn as a see-through visualisation of the scene (grid, edges, contours from its depth), turning into the
    real game picture between fractions u0 and u1 of the shot (back=True: the game picture turns into the visualisation).
    look: blue (blueprint) / heat (depth colours, a thermal camera) / ghost / neon (outlines).  how: iris (a circle) / scan (a wave from the camera outwards) / sweep (a line up the
    picture) / dissolve (in 3D noise).  reach: metres the scan wave travels to cover the view (None: from how far the camera is from what it looks at)."""
    def at(u):
        p = min(1.0, max(0.0, (u - u0) / max(1e-6, u1 - u0)))
        p = 1.0 - p if back else p
        return (MODES[look], HOWS[how], p, reach) if p < 0.999 else None
    shot.viz = at
    return shot


def holo_pulse(shot, look="blue", how="scan", reach=None):
    """Reveal the game scene, then return to the depth visualization in the same take."""
    def at(u):
        p = min(1.0, max(0.0, u / 0.38,)) if u < 0.5 else min(1.0, max(0.0, (1.0 - u) / 0.38))
        return (MODES[look], HOWS[how], p, reach) if p < 0.999 else None
    shot.viz = at
    return shot


def timed(shot, rate=1.0, freeze=None):
    """Bend game time under a shot; its length on the beat and its camera move stay the same.  rate: a number or ramp()
    (0.5 = half speed, the slowest; 6 = timelapse).  freeze: (from, to) fractions of the shot where the world stops
    and only the camera moves."""
    shot.rate, shot.freeze = rate, freeze
    return shot


def ramp(*points):
    """Speed ramp: (fraction of the shot, rate) points, straight lines between them."""
    def at(u):
        for (a, ra), (b, rb) in zip(points, points[1:]):
            if u <= b:
                return ra + (rb - ra) * max(0.0, u - a) / max(1e-6, b - a)
        return points[-1][1]
    return at

def pair(v):
    return v if isinstance(v, tuple) else (v, v)


def span(v, u):
    a, b = pair(v)
    return a + (b - a) * u


def common(d, env=None, hero=None, cars=60, peds=90, extra=None):
    rig.env(d, **(env or {}))
    if hero is not None:
        rig.hero(d, hero)
    if cars or peds:
        rig.fill_traffic(d, cars, peds)
    if extra:
        extra(d)


def drone(beats, at, a=(0, 30), dist=40, height=15, look=3, fov=55, hour=10.0, ease=True, env=None, hero=None,
          stand=None, cars=60, peds=90, extra=None, warm=3.0, tick=None):
    """Camera circling / pushing round a spot.  at = (x, y); a = bearing of the camera from the spot in degrees
    (0 east, 90 south).  Any of a / dist / height / look / fov may be a (from, to) pair."""
    x, y = at

    def setup(d):
        sx, sy = stand or at
        rig.foot(d, sx, sy, snap=stand is None)
        common(d, env, hero, cars, peds, extra)

    def view(d, u, turn=0.0, scale=1.0):
        k = rig.ease(u) * 0.5 + u * 0.5 if ease else u
        return rig.around(d, x, y, rig.gy(d, x, y), R(span(a, k) + turn), span(dist, k) * scale, span(height, k) * (0.5 + 0.5 * scale),
                          span(look, k), span(fov, k))

    def cam(d, t, u):
        key = ("free", d.i)
        if key not in d.vars:
            d.vars[key] = rig.free_view(d, lambda u_, t_, s_: view(d, u_, t_, s_))
        return view(d, u, *d.vars[key])
    return Shot(beats, setup=setup, cam=cam, hour=hour, warm=warm, tick=tick)


def fly(beats, p0, p1, t0, t1, fov=60, hour=10.0, env=None, stand=None, cars=60, peds=90, extra=None, warm=3.0):
    """Free flight: camera from p0 to p1, looking from t0 to t1.  Points are (x, height above ground at t0, y)."""
    def setup(d):
        sx, sy = stand or (t0[0], t0[2])
        rig.foot(d, sx, sy, snap=stand is None)
        common(d, env, None, cars, peds, extra)

    def cam(d, t, u):
        k = rig.ease(u) * 0.6 + u * 0.4
        base = d.vars.setdefault(("base", t0), rig.gy(d, t0[0], t0[2]))
        p = tuple(rig.lerp(a_, b_, k) for a_, b_ in zip(p0, p1))
        q = tuple(rig.lerp(a_, b_, k) for a_, b_ in zip(t0, t1))
        return (p[0], p[1] + base, p[2]), (q[0], q[1] + base, q[2]), span(fov, k)
    return Shot(beats, setup=setup, cam=cam, hour=hour, warm=warm)


def hero_orbit(beats, lik, at, face=90, a=(-35, 35), dist=2.8, height=1.35, look=1.05, fov=45, hour=17.0, env=None,
               cars=40, peds=40, snap=False, extra=None, warm=2.0, weapon=None, z=None, walk=False, run=False):
    """Camera circling the hero.  face = the way the hero looks (deg); a = camera bearing relative to the face."""
    x, y = at

    def setup(d):
        rig.hero(d, lik)
        px, py = (x, y) if snap or z is not None else rig.open_spot(d, x, y)
        wk = rig.foot(d, px, py, R(face), snap=snap, z=z)
        common(d, env, None, cars, peds, extra)
        rig.clear_around(d, wk.x, wk.y, 3.5, cars=False)
        if weapon:
            wk.weapon, wk.ammo = weapon, 999

    def drive(d, t, inp):
        wk = d.sim.walker
        wk.h = R(face)
        wk.health = 100.0
        if walk:
            inp["move"], inp["run"] = (0.0, 1.0), run
        elif not walk:
            wk.x, wk.y = d.vars.setdefault(("hero_at", d.i), (wk.x, wk.y))

    def view(d, u, turn=0.0, scale=1.0):
        wk = d.sim.walker
        k = rig.ease(u) * 0.5 + u * 0.5
        h = R(face) + R(span(a, k) + turn)
        zz = rig.top(d, wk)
        return rig.around(d, wk.x, wk.y, zz, h, span(dist, k) * scale, span(height, k), span(look, k), span(fov, k))

    def cam(d, t, u):
        key = ("free", d.i)
        if key not in d.vars:
            d.vars[key] = rig.free_view(d, lambda u_, t_, s_: view(d, u_, t_, s_), scales=(1.0, 0.85, 1.15))
        return view(d, u, *d.vars[key])
    return Shot(beats, setup=setup, drive=drive, cam=cam, hour=hour, warm=warm)


def lineup(beats, liks, at, face=90, a=(-18, 18), dist=3.0, height=1.35, look=0.95, fov=45, hour=17.0, per=1.0, env=None):
    """The same spot, another hero every `per` beats (hard swap on the beat)."""
    x, y = at

    def setup(d):
        rig.hero(d, liks[0])
        d.vars["at"] = rig.open_spot(d, x, y)
        wk = rig.foot(d, *d.vars["at"], R(face))
        common(d, env, None, 20, 20)
        rig.clear_around(d, wk.x, wk.y, 6.0, cars=False)
        d.vars["n"] = -1

    def drive(d, t, inp):
        wk = d.sim.walker
        (wk.x, wk.y), wk.h = d.vars["at"], R(face)
        n = int(max(0.0, t) / d.shot.dur * d.shot.beats / per + 1e-6)
        if n != d.vars["n"]:
            d.vars["n"] = n
            rig.hero(d, liks[n % len(liks)])

    def view(d, u, turn=0.0, scale=1.0):
        wk = d.sim.walker
        k = (u * d.shot.beats / per) % 1.0
        return rig.around(d, wk.x, wk.y, rig.top(d, wk), R(face + span(a, u) + turn), dist * scale * (1.0 - 0.08 * rig.out(k)),
                          height, look, fov)

    def cam(d, t, u):
        key = ("free", d.i)
        if key not in d.vars:
            d.vars[key] = rig.free_view(d, lambda u_, t_, s_: view(d, u_, t_, s_), scales=(1.0, 0.85, 1.15))
        return view(d, u, *d.vars[key])
    return Shot(beats, setup=setup, drive=drive, cam=cam, hour=hour, warm=2.0)


def garage(beats, kinds, at, toward=0, a=(35, 70), dist=1.55, height=1.5, fov=45, hour=17.0, per=1.0, env=None):
    """The same spot, another vehicle every `per` beats."""
    def place(d, n):
        kind, color = kinds[n % len(kinds)]
        x, y, h = d.vars["spot"]
        rig.board(d, kind, x, y, h, color)

    def setup(d):
        path = rig.route(d, at[0], at[1], R(toward), 60.0, lane=False)
        d.vars["spot"] = path.at(20.0)
        d.vars["n"] = 0
        place(d, 0)
        common(d, env, None, 0, 25)
        x, y, _h = d.vars["spot"]
        rig.clear_around(d, x, y, 18.0, peds=False)

    def tick(d, t, dt):
        n = int(max(0.0, t) / d.shot.dur * d.shot.beats / per + 1e-6)
        if n != d.vars["n"]:
            d.vars["n"] = n
            place(d, n)
        x, y, h = d.vars["spot"]
        c = d.sim.car
        c.x, c.y, c.h, c.vx, c.vy = x, y, h, 0.0, 0.0
        d.sim.traffic.cars[:] = [o for o in d.sim.traffic.cars if (o.x - x) ** 2 + (o.y - y) ** 2 > 200]

    def view(d, u, k, turn=0.0, scale=1.0):
        x, y, h = d.vars["spot"]
        c = d.sim.car
        L = max(3.6, 2 * rig.vehicles.HALF_L[c.kind])
        return rig.around(d, x, y, rig.top(d, c), h + R(span(a, u) - 6 * rig.out(k) + turn), L * dist * scale, height + 0.12 * L, 0.75, fov)

    def cam(d, t, u):
        k = (u * d.shot.beats / per) % 1.0
        key = ("free", d.i, d.vars["n"])                   # a long vehicle needs more room: look for a clear side for each one
        if key not in d.vars:
            d.vars[key] = rig.free_view(d, lambda k_, t_, s_: view(d, u, k_, t_, s_), scales=(1.0, 0.88, 0.76, 0.64))
        return view(d, u, k, *d.vars[key])
    return Shot(beats, setup=setup, tick=tick, cam=cam, hour=hour, warm=2.5)


def action(beats, at, setup=None, drive=None, cam=None, hour=17.0, warm=3.0, env=None, hero=None, cars=20, peds=30,
           tick=None, hud=False, snap=False, face=0.0, z=None, clear=0.0):
    """A hand-made scene: the hero at `at`, then the callbacks do the rest."""
    def s(d):
        if hero is not None:
            rig.hero(d, hero)
        wk = rig.foot(d, at[0], at[1], R(face), snap=snap, z=z)
        common(d, env, None, cars, peds)
        if clear:
            rig.clear_around(d, wk.x, wk.y, clear)
        d.vars["origin"] = (wk.x, wk.y)
        if setup:
            setup(d)
    return Shot(beats, setup=s, drive=drive, cam=cam, hour=hour, warm=warm, tick=tick, hud=hud)


def rooftop(d, near, lo=18.0, hi=45.0):
    """(x, y, roof height) of a big flat roof near `near`."""
    best = None
    for b in d.world.buildings:
        x0, y0, x1, y1 = b["bb"]
        if not (lo <= b["h"] <= hi) or min(x1 - x0, y1 - y0) < 14:
            continue
        x, y = (x0 + x1) / 2, (y0 + y1) / 2
        if not d.world._in_ring(x, y, b["ring"]):
            continue
        dist = math.hypot(x - near[0], y - near[1])
        score = dist - 6.0 * b["h"]
        if best is None or score < best[0]:
            best = (score, x, y, rig.actors._bld_top(d.world, x, y))
    return best[1], best[2], best[3]


def car(beats, kind, at, toward, speed=14.0, view="chase", color=1, hour=17.0, env=None, cars=30, peds=60, hero=None,
        extra=None, warm=3.0, fov=None, tick=None, length=None, follow=(), lead=2.0, siren=False, horn=0.0):
    """The hero drives along the streets from near `at`, heading roughly `toward` (deg: 0 east, 90 south).
    follow: more vehicles kept on the same path, (kind, metres behind, colour, siren[, metres to the right]); the metres
    behind may be a function of the shot time.  horn: honk every N seconds."""
    def setup(d):
        if hero is not None:
            rig.hero(d, hero)
        secs = warm + d.shot.dur
        back = max([f[1](-warm) if callable(f[1]) else f[1] for f in follow] or [0.0])
        path = rig.route(d, at[0], at[1], R(toward), length or speed * secs + back + 120.0)
        d.vars["path"] = path
        start = lead + back
        d.vars["start"] = start
        x, y, h = path.at(start)
        c = rig.board(d, kind, x, y, h, color)
        common(d, env, None, cars, peds, extra)
        for b in d.vars.pop("followers", []):
            if b[0] in d.sim.bodies:
                d.sim.bodies.remove(b[0])
        d.vars["followers"] = []
        for k, gap, col, sir, *side in follow:
            x, y, h = path.at(start - (gap(-warm) if callable(gap) else gap))
            d.vars["followers"].append((rig.body(d, k, x, y, h, col, empty=False, siren=sir, service=sir, ctl=(0.0, 0.0, True)),
                                        gap, side[0] if side else 0.0))
        c.siren = siren
        for t in list(d.sim.traffic.cars):                  # keep our lane free
            if any((t.x - path.at(s)[0]) ** 2 + (t.y - path.at(s)[1]) ** 2 < 16 for s in range(0, int(start + speed * secs) + 20, 6)):
                d.sim.traffic.cars.remove(t)
        d.vars.pop("camh", None)

    def after(d, t, dt):
        path = d.vars["path"]
        s0 = d.vars["start"] + speed * (t + warm)
        rig.drive_along(d, path, s0, speed)
        for b, gap, side in d.vars["followers"]:
            rig.drive_along(d, path, s0 - (gap(t) if callable(gap) else gap), speed, b)
            if side:
                b.x = b.lx = b.x - math.sin(b.h) * side
                b.y = b.ly = b.y + math.cos(b.h) * side
        c = d.sim.car
        c.siren = siren
        d.sim.traffic.cars[:] = [o for o in d.sim.traffic.cars
                                 if (o.x - c.x) ** 2 + (o.y - c.y) ** 2 > 12.0 or abs(o.gz - (c.az or o.gz)) > 3]
        if tick:
            tick(d, t, dt)

    def cam(d, t, u):
        c = d.sim.car
        h = rig.smooth_angle(d, "camh", c.h, 3.5)
        L = max(4.0, 2 * rig.vehicles.HALF_L[c.kind])
        if view == "chase":
            return rig.rel(d, c, back=L * 1.55, up=2.1 + 0.12 * L, ahead=5.0, look=0.9, fov=fov or 55, h=h)
        if view == "low":
            return rig.rel(d, c, back=L * 1.05, side=span((-2.2, 2.2), u), up=0.55, ahead=3.0, look=0.9, fov=fov or 62, h=h)
        if view == "front":
            return rig.rel(d, c, back=-(L * 1.6 + span((3.0, 0.0), u)), side=span((2.4, 1.2), u), up=1.2, ahead=-1.0, look=0.8, fov=fov or 48, h=h)
        if view == "side":
            return rig.rel(d, c, back=span((3.0, -3.0), u), side=L * 1.5, up=1.1, ahead=0.0, look=0.8, fov=fov or 50, h=h)
        if view == "wheel":
            return rig.rel(d, c, back=L * 0.95, side=L * 0.42, up=0.75, ahead=4.0, look=0.7, fov=fov or 58, h=c.h, tside=0.4)
        if view == "high":
            return rig.rel(d, c, back=span((18, 24), u), up=span((9, 16), u), ahead=10.0, look=0.5, fov=fov or 58, h=h)
        if view == "orbit":
            return rig.around(d, c.x, c.y, rig.top(d, c), h + R(span((20, 200), u)), L * 1.6, 1.8, 0.8, fov or 50)
        if view == "top":
            p, q, f = rig.rel(d, c, back=3.0, up=span((26, 34), u), ahead=3.0, look=0.0, fov=fov or 52, h=h)
            return p, q, f
        if view == "pass":                                # a camera standing at the kerb as the car sweeps past
            spot = d.vars.get(("pass", d.i))
            if spot is None:
                x, y, hh = d.vars["path"].at(d.vars["start"] + speed * (warm + d.shot.dur * 0.62))
                spot = d.vars[("pass", d.i)] = (x - math.sin(hh) * 4.2, rig.gy(d, x, y) + 1.1, y + math.cos(hh) * 4.2)
            return spot, (c.x, rig.top(d, c) + 0.8, c.y), fov or 46
        raise ValueError(view)
    def pedals(d, t, inp):
        inp["throttle"] = 0.6
        if horn and int(t / horn) != int((t - 1 / 60) / horn):
            inp["horn"] = True
    return Shot(beats, setup=setup, tick=after, drive=pedals, cam=cam, hour=hour, warm=warm)
