"""Road-marking crews: a convoy that repaints the lane lines of a real street.

A convoy (the paint truck in front, the cone truck, the arrow-board truck at the back; a cone-placing worker ahead of it, a
cone-collecting worker behind it) works along one marked street at walking pace.  Workers put traffic cones out in front along
the lane line and pick them up behind.  The truck first blacks out the old line (so it is really covered), then lays the new
one, which starts out wet and glossy and dries over about a minute and a half.

Traffic: the three trucks are ordinary `Body` vehicles (moved here, not by the physics loop) and every cone is a small `Body` that
only the traffic AI sees (`obstacles()`, passed on to the AI process next to `sim.bodies`), so the cars and the people on foot treat the
work zone like any other obstacle: they queue behind the arrow truck or go round it.  The crew simulation exists only near the
player; a convoy that falls behind or is turned off just disappears (the paint stays).

Settings: `road_crews` (menu, on by default).  Debug: F9 with the debug setting on, or `--crew` on the command line, starts one
next to the player.  Drawing: Renderer._crews -> Crews.draw3d (immediate mode, like the skid marks)."""
import math
import os
import random

import actors
import vehicles
from roadwidth import lane_bounds, lane_count

HOURS = (6.5, 17.5)               # the working day (game clock)
MAX_ACTIVE = 5                    # convoys at once
RING = (70.0, 380.0)             # a convoy starts this far from the player (not in view, not out of reach)
LOSE = 460.0                      # ... and goes away when the player is farther than this
PAINT_SPEED = 1.3                 # m/s the paint truck advances
CONE_GAP = 7.0                    # m between cones along the lane line
AHEAD = 21.0                      # cones and the placing worker stay closer to the paint truck
SPACING = (0.0, -17.0)            # paint truck, cone truck (arrow board on its tail), behind the leader (m)
PICKUP_AT = -32.0                 # cones behind this (relative to the paint truck) are collected
SPEED_UP = float(os.environ.get("SK242_CREW_SPEED") or 1.0)          # test harness: run the crew faster than real time
DEBUG_COLOURS = bool(os.environ.get("SK242_CREW_DEBUG"))      # test harness: blue black-out bands, red lines
LIFT = float(os.environ.get("SK242_CREW_LIFT") or 0.008)  # cover the 4 mm baked markings
STRIPE = 0.004                    # white over the blackout pass
GUN = 3.6                         # the spray gun hangs this far behind the paint truck's centre
BAKE_T = 3.0                      # s of the crews' clock before paint is baked into the cell mesh
DRY_T = 100.0                     # s the paint stays wet
PARK_T = 20.0                     # s the finished crew stands parked, its spinner turning ("done")
FADE_T = 8.0                      # s it then takes to fade away
OFF_VIEW = 6.0                    # out of the player's view the whole park-and-fade runs this much faster
MARKED = {"primary", "secondary", "tertiary", "trunk", "unclassified", "residential"}
BLACK_WET, BLACK_DRY = (40, 40, 43, 255), (74, 73, 71, 255)       # a black-out band dries to dark grey and hides the worn line
WHITE_WET, WHITE_DRY = (225, 238, 255), (255, 255, 255)


def spray_on(now):
    """The gun fires in bursts: on 0.6 s of every 1.1 s."""
    return (now % 1.1) < 0.6


def _base(cls):
    return cls.replace("_link", "")


class _Cone:
    __slots__ = ("s", "x", "y", "body")

    def __init__(self, s, x, y, body):
        self.s, self.x, self.y, self.body = s, x, y, body


class Convoy:
    """One working crew on one directed street, see the module doc."""

    def __init__(self, crews, ei, d, s0, s1):
        self.cr = crews
        sim = crews.sim
        self.w = sim.w
        self.ei, self.d = ei, d
        e = self.e = self.w.edges[ei]
        self.route = [(ei, d)]
        self.s0, self.s1 = s0, s1
        lanes = actors.Traffic.lanes_of(e, d)
        self.lane = lanes[-1]                                     # the kerb-side lane
        n = len(lanes)
        lo, hi = lane_bounds(e, d)
        lw = (hi - lo) / n
        self.half_lane = lw/2
        self.cone_lat = self.lane - lw / 2 + 0.34                  # cones stand just inside the lane, on its centre-side line
        self.sp = s0                                              # paint truck's distance along the street (in the direction of travel)
        self.state = "work"                                       # work -> pack (collect the cones) -> park (stand, spinner, fade away)
        self.done_t = 0.0                                         # park: seconds the crew has been done (the clock runs faster out of view)
        self.lat = self.lane                                      # the trucks' lateral offset: eases towards the kerb when parking
        self.park_lat = self.lane
        self.t = 0.0
        self.cones = []
        self.last_cone = s0
        self.painted = s0 - GUN                                   # how far the truck has laid paint (s along the travel direction)
        self.done = False
        self.stripes = self._stripes()
        self.veh = []                                             # [body, gap behind the leader, route index, own s]
        rng = crews.rng
        for kind, gap in zip(vehicles.CREW_TRUCKS, SPACING):
            x, y, h = self.pose(0, s0 + gap, self.lane)
            b = actors.Body(x, y, h, kind, 0)
            b.locked, b.empty, b.crew, b.ctl = True, False, self, (0.0, 0.0, True)
            b.health = 100.0
            sim.bodies.append(b)
            self.veh.append([b, gap, 0, s0 + gap])
        self.workers = []                                         # [ped, role, recovering from bend, own s, lateral, state timer]
        for role, gap, lat in (("place", AHEAD + 2.0, self.cone_lat + .24), ("pick", PICKUP_AT - 2.0, self.cone_lat + .24),
                               ("spot", PICKUP_AT - 6., self.lane)):
            self.workers.append(self._worker(role, s0 + gap, lat))
        for k in range(int((AHEAD - PICKUP_AT) / CONE_GAP) + 1):  # the cones are already out when the crew comes into view
            self._put(s0 + PICKUP_AT + 3.0 + k * CONE_GAP)
        self.last_cone = max((c.s for c in self.cones), default=s0)
        self.pace = 0.0
        self.beep = 0.0

    # ------------------------------------------------------------------ geometry
    def pose(self, ridx, s, lat):
        """(x, y, heading) at distance s along route piece ridx (distance in the direction of travel), lateral offset to the right."""
        ei, d = self.route[min(ridx, len(self.route) - 1)]
        e = self.w.edges[ei]
        L = e["len"]
        along = min(max(s if d == 1 else L - s, 0.0), L)
        x, y, dx, dy = self.w.edge_point(e, along)
        if d == -1:
            dx, dy = -dx, -dy
        return x - dy * lat, y + dx * lat, math.atan2(dy, dx)

    def _stripes(self):
        """The lines this crew paints, as (lateral offset in the stored direction of the edge, width, dashed): the centre line, the lane
        lines of its own side and its own edge line, right over the worn ones (tools/roadvault/road_candidate.approach_paint)."""
        e, w = self.e, self.e["w"]
        hw = w / 2
        out = []
        sg = 1 if self.d == 1 else -1                             # which side of the stored edge this crew's lane is on
        if e["ow"]:
            n = lane_count(e)
            out += [(hw * (2 * k / n - 1), 0.16, True) for k in range(1, n)]
        else:
            lo = lane_bounds(e, 1)[0]
            out.append((lo, 0.15, False))
            n = lane_count(e, sg)
            out += [(lo + (sg * hw - lo) * k / n, 0.15, True) for k in range(1, n)]
        if w >= 7.0:
            out.append((sg * (hw - 0.24), 0.14, False))
        return [stripe for stripe in out if abs(stripe[0]*self.d-self.lane) <= self.half_lane+.015]

    def nozzles(self):
        # The physical nozzle, mist, fresh overlay and fade use the same stored-edge coordinates.
        length = self.e["len"]
        s = self.sp-GUN
        at = s if self.d == 1 else length-s
        first = self.s0 if self.d == 1 else length-self.s0
        for lat, width, dashed in self.stripes:
            gx, gz = self._lat_xy(at, lat)
            inset = math.copysign(min(abs(lat*self.d-self.lane), self.half_lane-.13), lat*self.d-self.lane)
            px, pz, _ = self.pose(0, s, self.lane+inset)
            yield px, pz, gx, gz, width, not dashed or (at-first-1.2) % 9 < 3

    def _lat_xy(self, s, lat):
        """Point on the stored line of the edge at distance s (along the stored direction) and lateral offset lat."""
        e = self.e
        x, y, dx, dy = self.w.edge_point(e, min(max(s, 0.0), e["len"]))
        return x - dy * lat, y + dx * lat

    def _paint(self, a, b):
        """Lay down paint between a and b (distances along the travel direction)."""
        L = self.e["len"]
        if self.d == -1:
            a, b = L - b, L - a
        if b <= a:
            return
        cr = self.cr
        for lat, width, dashed in self.stripes:
            if dashed:
                spans = []
                k = int((a - self.s0 - 1.2) // 9.0) if self.d == 1 else int((a - (L - self.s0) - 1.2) // 9.0)
                while True:
                    base = (self.s0 if self.d == 1 else L - self.s0) + 1.2 + k * 9.0
                    if base > b:
                        break
                    lo_, hi_ = max(a, base), min(b, base + 3.0)
                    if hi_ > lo_:
                        spans.append((lo_, hi_))
                    k += 1
                cr.add_paint(*self._lat_xy(a, lat), *self._lat_xy(b, lat), width + 0.16, 0)         # the old dashes disappear under a black band
            else:
                spans = [(a, b)]
            for lo_, hi_ in spans:
                cr.add_paint(*self._lat_xy(lo_, lat), *self._lat_xy(hi_, lat), width + 0.04, 1)

    def fade_segments(self):
        """Current road marks three seconds ahead of the spray gun, before the fresh white paint follows."""
        L = self.e["len"]
        a = self.sp - GUN
        b = min(self.s1, a + PAINT_SPEED * 3.0)
        if b - a < 0.05:
            return
        if self.d == -1:
            a, b = L - b, L - a
        for lat, width, dashed in self.stripes:
            if dashed:
                k = int((a - self.s0 - 1.2) // 9.0) if self.d == 1 else int((a - (L - self.s0) - 1.2) // 9.0)
                while True:
                    base = (self.s0 if self.d == 1 else L - self.s0) + 1.2 + k * 9.0
                    if base > b:
                        break
                    lo_, hi_ = max(a, base), min(b, base + 3.0)
                    if hi_ - lo_ > 0.02:
                        yield self._lat_xy(lo_, lat), self._lat_xy(hi_, lat), (width + 0.04) / 2
                    k += 1
            else:
                yield self._lat_xy(a, lat), self._lat_xy(b, lat), (width + 0.04) / 2

    # ------------------------------------------------------------------ people and cones
    def _worker(self, role, s, lat):
        p = actors.Ped()
        p.arch = vehicles.PATAR
        p.shirt, p.skin = self.cr.rng.randrange(3), self.cr.rng.randrange(4)
        p.hp, p.work_role = 150.0, "road"
        p.mode, p.v, p.pose = "crew", 0.0, None
        x, y, h = self.pose(0, s, lat)
        p.x, p.y, p.h = x, y, h
        p.tx, p.ty = x, y
        self.cr.sim.peds.list.append(p)
        return [p, role, 0, s, lat, 0.0]

    def _put(self, s):
        x, y, _h = self.pose(0, s, self.cone_lat)
        b = actors.Body(x, y, 0.0, vehicles.CONE, 0)
        b.az = None
        self.cones.append(_Cone(s, x, y, b))
        self.cr.events.append((x, y, "put"))
        self.cr.cone_bodies.append(b)

    def _take(self, c):
        self.cr.events.append((c.x, c.y, "take"))
        self.cones.remove(c)
        if c.body in self.cr.cone_bodies:
            self.cr.cone_bodies.remove(c.body)

    # ------------------------------------------------------------------ update
    def update(self, dt):
        cr = self.cr
        self.t += dt
        w = self.w
        if self.state == "work":
            speed = PAINT_SPEED
            if self.sp >= self.s1:
                self.state, speed = "pack", 0.0
            self.sp = min(self.s1, self.sp + speed * dt)
            self.pace = speed
            self._paint(self.painted, self.sp - GUN)
            self.painted = max(self.painted, self.sp - GUN)
        elif self.state == "pack":
            self.pace = 0.0
            if self.painted < self.s1 - GUN:
                self._paint(self.painted, self.s1 - GUN)
                self.painted = self.s1 - GUN
            if not self.cones or self.t > 600.0:
                for c in list(self.cones):
                    self._take(c)
                self._begin_park()
        if self.state == "park":
            self.pace = 0.0
            self._park(dt)
        for v in self.veh:
            self._drive(v, dt)
        for wk in self.workers:
            self._walk(wk, dt)
        if self.state == "park" and not self.veh:
            self.done = True

    def _begin_park(self):
        """The work is done: the trucks stay where they are (no driving off into traffic), the crew gets in and a spinner shows 'done'."""
        self.state = "park"
        for wk in self.workers:
            self._drop_worker(wk)
        self.workers = []

    def off_view(self):
        """True when the leading truck is off screen (the camera's ground rectangle) and not right beside the player."""
        b = self.veh[0][0] if self.veh else None
        if b is None:
            return True
        sim = self.cr.sim
        fx, fy = sim.focus()[:2]
        if (b.x - fx) ** 2 + (b.y - fy) ** 2 < actors.LOD_NEAR2:
            return False
        vr = getattr(sim, "view_rect", None)
        if vr is None:
            return (b.x - fx) ** 2 + (b.y - fy) ** 2 > actors.LOD_FAR2
        return not (vr[0] < b.x < vr[2] and vr[1] < b.y < vr[3])

    def _park(self, dt):
        """Stand parked for PARK_T, then fade the trucks out over FADE_T; both run OFF_VIEW times faster when the player cannot see them."""
        self.done_t += dt * (OFF_VIEW if self.off_view() else 1.0)
        self.lat += max(-1.0 * dt, min(1.0 * dt, self.park_lat - self.lat))
        f = 1.0 - max(0.0, self.done_t - PARK_T) / FADE_T
        for v in list(self.veh):
            v[0].fade = max(0.0, f)
            if f <= 0.0:
                self._remove_vehicle(v)

    def _drop_worker(self, wk):
        p = wk[0]
        if p in self.cr.sim.peds.list:
            self.cr.sim.peds.list.remove(p)

    def _drive(self, v, dt):
        b, gap, ridx, s = v
        s = self.sp + gap
        v[2], v[3] = ridx, s
        ei, d = self.route[ridx]
        x, y, h = self.pose(ridx, s, self.lat)
        k = 1.0 - math.exp(-8.0 * dt)
        if b.age < 0.05 or math.hypot(x - b.x, y - b.y) > 12.0:
            k = 1.0
        nx, ny = b.x + (x - b.x) * k, b.y + (y - b.y) * k
        nh = b.h + ((h - b.h + math.pi) % (2 * math.pi) - math.pi) * k
        speed = self.pace
        b.vx, b.vy = math.cos(nh) * speed, math.sin(nh) * speed
        b.x, b.y, b.h = nx, ny, nh
        b.age += dt
        actors.settle(b, self.w, dt, self.cr.sim.ev)
        b.vx, b.vy = math.cos(nh) * speed, math.sin(nh) * speed
        b.braking = speed < 0.1
        b.health = 100.0

    def _remove_vehicle(self, v):
        b = v[0]
        sim = self.cr.sim
        if b in sim.bodies:
            sim.bodies.remove(b)
            if b.model is not None:
                sim.ev("free_model", model=b.model)
        self.veh.remove(v)

    def _walk(self, wk, dt):
        p, role = wk[0], wk[1]
        if p.mode != "crew":                                       # hit, knocked out, scared: not ours any more
            p.pose = None
            self.workers.remove(wk)
            return
        wk[5] -= dt
        if wk[2]:
            # Recover from the bend after the handoff, keeping only one cone visible.
            p.phase = max(0., wk[5]/.52)
            if wk[5] <= 0:
                wk[2], p.pose, p.carry_cone = 0, None, False
            return
        working = self.state == "work"
        if role == "place":                                        # puts a cone out every CONE_GAP, just ahead of the paint truck
            nxt = self.last_cone + CONE_GAP
            if working and nxt <= min(self.s1, self.sp + AHEAD):
                goal = nxt - .44
                if abs(wk[3]-goal) > .065:
                    wk[3] += max(-3*dt, min(3*dt, goal-wk[3]))
                    p.pose, p.v = None, 3.0
                elif p.pose not in ("work", "reach"):
                    p.pose, p.v, wk[5], p.carry_cone = "work", 0.0, .9, True
                elif wk[5] <= 0.0:
                    self._put(nxt)
                    self.last_cone = nxt
                    wk[2], wk[5], p.carry_cone, p.phase = 1, .52, False, 1.
                    return
            elif self.state == "pack":
                self._collect(wk, dt, p)
            else:
                goal = min(nxt-.44, self.sp + AHEAD, self.s1+4)
                wk[3] += max(-3.0 * dt, min(3.0 * dt, goal - wk[3]))
                p.pose, p.v = None, PAINT_SPEED
        elif role == "pick":                                       # collects the cones the convoy has left behind
            behind = [c for c in self.cones if c.s < self.sp + PICKUP_AT + 6.0 or self.state == "pack"]
            if behind:
                self._collect(wk, dt, p)
            else:
                goal = self.sp + PICKUP_AT - 2.0
                wk[3] += max(-3.0 * dt, min(3.0 * dt, goal - wk[3]))
                p.pose, p.v = None, PAINT_SPEED
        else:                                                      # face approaching traffic
            goal = self.sp + PICKUP_AT - 6.
            wk[3] += max(-1.5 * dt, min(1.5 * dt, goal - wk[3]))
            p.pose, p.v = None, self.pace
        x, y, h = self.pose(0, wk[3], wk[4])
        if p.pose == "work" or p.v < 0.1:
            p.vx = p.vy = 0.0
        else:
            p.vx, p.vy = (x - p.x) / max(dt, 1e-3), (y - p.y) / max(dt, 1e-3)
            sp_ = math.hypot(p.vx, p.vy)
            if sp_ > 4.0:
                p.vx, p.vy = p.vx * 4.0 / sp_, p.vy * 4.0 / sp_
            p.anim += dt * 3.0
        if role == "spot" and working:
            h += math.pi
            p.pose, p.phase = "flag", (self.t*.83) % 1
        elif p.pose in ("work", "reach"):
            p.pose, p.phase = "reach", 1. if wk[2] else min(1., max(0., 1-wk[5]/.9))
        p.x, p.y, p.h = x, y, h
        p.t = 5.0
        p.gz = self.w.level(x, y, p.gz if p.gz is not None else -1e9)

    def _collect(self, wk, dt, p):
        """Walk to the nearest cone (the rearmost while the convoy works), bend over it, take it away, repeat."""
        if not self.cones:
            p.pose, p.v = None, 0.0
            return
        c = min(self.cones, key=(lambda c_: abs(c_.s - wk[3])) if self.state == "pack" else (lambda c_: c_.s))
        goal = c.s - .44
        if abs(wk[3] - goal) > .065:
            wk[3] += max(-3.2 * dt, min(3.2 * dt, goal - wk[3]))
            p.pose, p.v, wk[5] = None, 3.2, 0.9
        else:
            p.pose, p.v = "work", 0.0
            if wk[5] <= 0.0:
                self._take(c)
                wk[2], wk[5], p.carry_cone = 1, .52, True

    def remove_all(self):
        sim = self.cr.sim
        for v in list(self.veh):
            self._remove_vehicle(v)
        for c in list(self.cones):
            self._take(c)
        for wk in self.workers:
            self._drop_worker(wk)
        self.workers = []
        self.done = True

    def near(self, x, y):
        b = self.veh[0][0] if self.veh else None
        if b is None:
            return 1e9
        return math.hypot(b.x - x, b.y - y)


class Crews:
    def __init__(self, sim):
        self.sim = sim
        self.rng = random.Random(4242)
        self.convoys = []
        self.cone_bodies = []                  # what the traffic AI is told about besides sim.bodies
        self.paint = {}                        # (cx, cy) -> [(x1, y1, x2, y2, half width, kind, t0)]
        self.n_paint = 0
        self.transfers = []
        self.check_t = 0.
        self.baked = {}                        # (cx, cy) -> [segments baked, black mesh, white mesh]
        self.now = 0.0
        self.drawn = 0
        self.cool = 1.0
        self.events = []                       # (x, y, 'put' | 'take') cone sounds for sound()
        self.stats = {"queue_max": 0, "slow_cars": 0, "jam_s": 0.0}
        self._mon = 0.0
        self.enabled = lambda: True
        self._cands = None

    # ------------------------------------------------------------------ queries
    def open(self):
        return True                                                # crews work round the clock (at night under their own lights)

    def obstacles(self):
        """The cones as bodies for Traffic.update / the traffic process."""
        return self.cone_bodies

    def night_items(self, rect):
        """Lights of the work zones inside rect: ground pools (x, y, radius m, colour, strength) from the trucks' floodlights and
        glows (x, y, height m, radius m, colour, alpha) of the amber beacons, the flashing arrow board, the cones and the hi-vis vests."""
        pools, glows = [], []
        t = self.now
        for cv in self.convoys:
            for b, _g, _r, _s in cv.veh:
                if cv.state == "park":                                                            # done: the lights are off
                    continue
                if not (rect[0] - 30 < b.x < rect[2] + 30 and rect[1] - 30 < b.y < rect[3] + 30):
                    continue
                ca, sa = math.cos(b.h), math.sin(b.h)
                k = b.kind
                pools.append((b.x - ca * 2.0, b.y - sa * 2.0, 11.0, (255, 245, 220), 0.8))        # work lights on a mast over the bed
                glows.append((b.x - ca * 1.5, b.y - sa * 1.5, 4.6, 1.8, (255, 250, 230), 150))
                if (int(t * 2.5) & 1) == (id(b) & 1):                                             # rotating beacon on the cab, two phases
                    glows.append((b.x + ca * 2.0, b.y + sa * 2.0, vehicles.DIMS[k][4] + 0.2, 2.4, (255, 170, 20), 235))
                if k == vehicles.CREW_TRUCKS[1] and int(t * 1.5) % 3:                             # arrow board: the arrow flashes
                    rx, ry = -sa, ca
                    for i in range(-3, 4):
                        glows.append((b.x - ca * 3.4 + rx * i * 0.28, b.y - sa * 3.4 + ry * i * 0.28, 3.0, 0.55, (255, 176, 30), 255))
        for cv in self.convoys:
            for c in cv.cones:
                if rect[0] < c.x < rect[2] and rect[1] < c.y < rect[3]:
                    glows.append((c.x, c.y, 0.5, 0.9, (255, 120, 40), 130))
            for wk in cv.workers:
                p = wk[0]
                if rect[0] < p.x < rect[2] and rect[1] < p.y < rect[3]:
                    glows.append((p.x, p.y, 1.2, 1.1, (220, 255, 80), 110))
        return pools, glows

    def nearest(self, x, y):
        return min((cv.near(x, y) for cv in self.convoys), default=1e9)

    # ------------------------------------------------------------------ candidates
    def _candidates(self):
        """Streets a crew may work on: marked, two or more lanes' width, long and straight enough, no bridge, tunnel or junction link."""
        if self._cands is None:
            w = self.sim.w
            tr = self.sim.traffic
            out = []
            for ei, e in enumerate(w.edges):
                if (not e["drive"] or e.get("bridge") or e.get("tunnel") or e.get("taper") or ei in tr.internal_links
                        or _base(e["cls"]) not in MARKED or e["w"] < 6.0 or e["len"] < 85.0):
                    continue
                out.append(ei)
            self._cands = out
        return self._cands

    def _stretch(self, ei, d):
        """(s0, s1): where along the street (travel direction d) the paint truck starts and stops; None when it is not straight enough."""
        e = self.sim.w.edges[ei]
        lanes = actors.Traffic.lanes_of(e, d)
        lo, hi = lane_bounds(e, d)
        if e["ow"] and len(lanes) == 1 and e["w"] < 7:
            return None
        if not lanes or (hi-lo)/len(lanes) < max(vehicles.DIMS[k][1] for k in vehicles.CREW_TRUCKS)+.12:
            return None
        L = e["len"]
        s0 = 38.0
        s1 = min(L - 14.0, s0 + 150.0)
        if s1 - s0 < 30.0:
            return None
        pts = [self.sim.w.edge_point(e, (s if d == 1 else L - s))[:2] for s in (s0 - 40.0, s0, (s0 + s1) / 2, s1)]
        ax, ay, bx, by = pts[0][0], pts[0][1], pts[-1][0], pts[-1][1]
        ln = math.hypot(bx - ax, by - ay) or 1.0
        for x, y in pts[1:-1]:
            if abs((x - ax) * (by - ay) - (y - ay) * (bx - ax)) / ln > 1.2:
                return None
        stops = getattr(self.sim.w, "bus_stops", None) or ()         # never on top of a bus stop: the buses keep stopping where they always did
        if stops:
            n = int((s1 - (s0 - 50.0)) // 10) + 1
            for k in range(n):
                s = s0 - 50.0 + 10.0 * k
                x, y = self.sim.w.edge_point(e, (s if d == 1 else L - s))[:2]
                if any(abs(st[0] - x) < 40.0 and abs(st[1] - y) < 40.0 for st in stops):
                    return None
        return s0, s1

    def start(self, ei, d, stretch=None):
        st = stretch or self._stretch(ei, d)
        if st is None:
            return None
        cv = Convoy(self, ei, d, *st)
        self.convoys.append(cv)
        return cv

    def _try_spawn(self, fx, fy, ring=RING, nearest=False):
        w = self.sim.w
        busy = {cv.ei for cv in self.convoys}
        best = []
        for ei in self._candidates():
            if ei in busy:
                continue
            e = w.edges[ei]
            x, y = w.edge_point(e, e["len"] / 2)[:2]
            dist = math.hypot(x - fx, y - fy)
            if ring[0] <= dist <= ring[1]:
                best.append((dist, ei))
        if not best:
            return None
        if nearest:
            best.sort()
        else:
            self.rng.shuffle(best)
        for _dist, ei in best[:12]:
            d = self.rng.choice((1, -1)) if not w.edges[ei]["ow"] else 1
            cv = self.start(ei, d)
            if cv is not None:
                return cv
        return None

    def spawn_near(self, fx, fy):
        """Debug (F9 / --crew): a crew on the nearest suitable street, as close to the player as the ring allows."""
        return self._try_spawn(fx, fy, ring=(25.0, 600.0), nearest=True)

    # ------------------------------------------------------------------ update
    def update(self, dt):
        sim = self.sim
        if getattr(sim, "client", False):
            return
        if not self.enabled():
            for cv in self.convoys:
                cv.remove_all()
            self.convoys = []
            return
        dt *= SPEED_UP
        self.now += dt
        fx, fy = sim.focus()[:2]
        self.cool -= dt
        if self.cool <= 0.0 and len(self.convoys) < MAX_ACTIVE and self.open() and sim.mode is not None:
            self.cool = self.rng.uniform(6.0, 16.0)
            self._try_spawn(fx, fy)
        self._monitor(dt)
        self.check_t -= dt
        if self.check_t <= 0 and self.paint:
            self.check_t = .085
            self._tyres(fx, fy)
        for cv in list(self.convoys):
            cv.update(dt)
            if cv.done or cv.near(fx, fy) > LOSE or not self.open() and cv.state == "work":
                cv.remove_all()
                self.convoys.remove(cv)
        if self.n_paint > 14000:                                   # keep the long-ago paint of faraway streets out of memory
            far = [(k, v) for k, v in self.paint.items() if abs(k[0] * 48 - fx) > 900 or abs(k[1] * 48 - fy) > 900]
            for k, v in far:
                self.n_paint -= len(v)
                del self.paint[k]
                bk = self.baked.pop(k, None)
                if bk is not None:
                    import gl3d
                    for m_ in bk[1:3]:
                        gl3d.free_model(m_)

    def _tyres(self, fx, fy):
        self.transfers[:] = [q for q in self.transfers if self.now-q[0] < 21][-180:]
        for b in (*self.sim.bodies,*self.sim.traffic.cars):
            if getattr(b,"crew",None) or abs(b.x-fx)+abs(b.y-fy)>75:
                continue
            co, si = math.cos(b.h), math.sin(b.h)
            v = b.v if hasattr(b,"v") else b.vx*co+b.vy*si
            if abs(v) < .5:
                continue
            l, width = vehicles.DIMS[b.kind][:2]
            for z in (-width*.41,width*.41):
                x,y = b.x+co*l*.29-si*z, b.y+si*l*.29+co*z
                pieces = self.paint.get((int(x//48),int(y//48)),())
                for ax,ay,bx,by,hw,kind,at in reversed(pieces):
                    if self.now-at > 18:
                        break
                    if not kind or abs(x-ax)+abs(y-ay)>1.2:
                        continue
                    if math.hypot(x-ax,y-ay)<hw+.105:
                        self.transfers.append((self.now,x,y,b.h))
                        break

    def sound(self, aud, fx, fy, rng):
        """Compressor and spray hiss at the paint truck, the cone truck's reversing beeper, now and then a clank of cones."""
        cv = min(self.convoys, key=lambda c: c.near(fx, fy), default=None)
        d = cv.near(fx, fy) if cv else 1e9
        spraying = cv is not None and cv.state == "work" and d < 90.0 and spray_on(self.now)
        spray_gain = 0.55 * (1.0 - d / 90.0) if spraying else 0.0
        for x, y, kind in self.events:
            if abs(x - fx) < 100 and abs(y - fy) < 100:
                aud.at("metal_clank", x, y, 0.8, 1.0 if kind == "put" else 1.25, "ambient", 100.0, 8.0)
        self.events.clear()
        if cv is not None and d < 90.0 and rng.random() < 0.012:
            b = cv.veh[1][0] if len(cv.veh) > 1 else cv.veh[0][0]
            aud.at(rng.choice(("truck_reverse_beep", "metal_clank", "metal_clank")), b.x, b.y, 0.6, 1.0, "ambient", 90.0, 10.0)
        return spray_gain

    def _monitor(self, dt):
        """Once a second: how many cars stand (< 0.5 m/s) on a street with a working convoy, and for how long the worst queue lasted."""
        self._mon -= dt
        if self._mon > 0.0 or not self.convoys:
            return
        self._mon = 1.0
        for cv in self.convoys:                                    # a loaded save drops the AI-driven bodies: put the trucks back
            for v in cv.veh:
                if v[0] not in self.sim.bodies:
                    self.sim.bodies.append(v[0])
        ours = {(cv.ei, cv.d) for cv in self.convoys}
        n = sum(1 for c in self.sim.traffic.cars if (c.e, c.d) in ours and c.v < 0.5)
        self.stats["queue_max"] = max(self.stats["queue_max"], n)
        if n >= 3:
            self.stats["jam_s"] += 1.0

    # ------------------------------------------------------------------ paint
    def add_paint(self, x1, y1, x2, y2, width, kind):
        k = (int(((x1 + x2) / 2) // 48), int(((y1 + y2) / 2) // 48))
        self.paint.setdefault(k, []).append((x1, y1, x2, y2, width / 2, kind, self.now))
        self.n_paint += 1

    def _bake_cell(self, bk, segs, n, ground_y):
        """Segments bk[0]..n of one cell added to its two meshes (black-out bands, white lines). Heights are looked up once,
        per segment; the meshes are rebuilt from per-batch arrays, so the cost follows the new segments only."""
        import numpy as np
        import gl3d
        for kind in (0, 1):
            pos = []
            for sx, sy, ex, ey, hw, k, t0 in segs[bk[0]:n]:
                if k != kind:
                    continue
                dx, dy = ex - sx, ey - sy
                ln = math.hypot(dx, dy) or 1.0
                nx, ny = -dy / ln * hw, dx / ln * hw
                y_a = ground_y(sx, sy) + LIFT + STRIPE * kind
                y_b = ground_y(ex, ey) + LIFT + STRIPE * kind
                p0, p1 = (sx + nx, y_a, sy + ny), (ex + nx, y_b, ey + ny)
                p2, p3 = (ex - nx, y_b, ey - ny), (sx - nx, y_a, sy - ny)
                pos.extend((p0, p1, p2, p0, p2, p3))
            if not pos:
                continue
            bk[3 + kind].append(np.array(pos, np.float32))
            allp = np.concatenate(bk[3 + kind]) if len(bk[3 + kind]) > 1 else bk[3 + kind][0]
            if len(bk[3 + kind]) > 1:
                bk[3 + kind] = [allp]
            c = BLACK_DRY if kind == 0 else WHITE_DRY + (255,)
            col = np.tile(np.array(c, np.uint8), (len(allp), 1))
            if bk[1 + kind] is not None:
                gl3d.free_model(bk[1 + kind])
            bk[1 + kind] = gl3d.make_model(allp, np.zeros((len(allp), 2), np.float32), col)
        bk[0] = n

    def draw3d(self, rect, ground_y, rl):
        """Fresh paint (black-out bands and wet-to-dry lines) and the cones, as flat quads / small cones just above the road."""
        parked = [cv for cv in self.convoys if cv.state == "park" and cv.veh]
        svc = self._services(self.sim)
        if not self.paint and not self.cone_bodies and not parked and not svc:
            return
        now = self.now
        for born,x,y,h in self.transfers:
            if not (rect[0]<x<rect[2] and rect[1]<y<rect[3]):
                continue
            for i in range(7):
                px,py = x+i*.15*math.cos(h),y+i*.15*math.sin(h)
                rl.draw_cube(rl.Vector3(px,ground_y(px,py)+LIFT+.017,py),.088,.007,.084,
                             rl.Color(247,248,255,max(0,int((19-i*2)*(1-(now-born)/21)*11))))
        rl.rl_disable_depth_mask()
        x0, x1 = int(rect[0] // 48) - 1, int(rect[2] // 48) + 1
        y0, y1 = int(rect[1] // 48) - 1, int(rect[3] // 48) + 1
        cells = []
        rebaked = 0
        for cx in range(x0, x1 + 1):
            for cy in range(y0, y1 + 1):
                segs = self.paint.get((cx, cy))
                if not segs:
                    continue
                bk = self.baked.get((cx, cy))
                if bk is None:
                    bk = self.baked[(cx, cy)] = [0, None, None, [], []]
                n = bk[0]
                while n < len(segs) and now - segs[n][6] >= BAKE_T:     # paint a few seconds old goes into one mesh per cell (it is white, or the dark band, whatever its wetness)
                    n += 1
                if n - bk[0] >= 24 or (n > bk[0] and n == len(segs)):
                    if rebaked < 2:                                    # at most two rebuilds a frame
                        rebaked += 1
                        self._bake_cell(bk, segs, n, ground_y)
                cells.append((segs, bk[0], bk))
        rl.rl_begin(rl.RL_TRIANGLES)
        for cv in self.convoys:
            if cv.state != "work":
                continue
            for (sx, sy), (ex, ey), hw in cv.fade_segments():
                dx, dy = ex - sx, ey - sy
                ln = math.hypot(dx, dy) or 1.0
                nx, ny = -dy / ln * hw, dx / ln * hw
                for i in range(8):
                    u0, u1 = i / 8, (i + 1) / 8
                    x0, y0 = sx + dx * u0, sy + dy * u0
                    x1, y1 = sx + dx * u1, sy + dy * u1
                    a0 = int(150 * (1.0 - u0) ** 2)
                    a1 = int(150 * (1.0 - u1) ** 2)
                    h0, h1 = ground_y(x0, y0) + LIFT + STRIPE, ground_y(x1, y1) + LIFT + STRIPE
                    p0, p1 = (x0 + nx, h0, y0 + ny), (x1 + nx, h1, y1 + ny)
                    p2, p3 = (x1 - nx, h1, y1 - ny), (x0 - nx, h0, y0 - ny)
                    for color, tri in (((145, 145, 150, a0), (p0, p1, p3)),
                                       ((145, 145, 150, a1), (p1, p2, p3))):
                        rl.rl_color4ub(*color)
                        for point in tri:
                            rl.rl_vertex3f(*point)
        rl.rl_end()
        for black in (0, 1):                                       # the black-out bands first, then the lines on top of them
            rl.rl_begin(rl.RL_TRIANGLES)
            for segs, n0, bk in cells:
                self.drawn += n0
                for sx, sy, ex, ey, hw, kind, t0 in segs[n0:]:
                    if kind != black:
                        continue
                    self.drawn += 1
                    dry = min(1.0, (now - t0) / DRY_T)
                    if kind == 0:
                        c = tuple(int(a + (b - a) * dry) for a, b in zip(BLACK_WET, BLACK_DRY))
                    else:
                        c = tuple(int(a + (b - a) * dry) for a, b in zip(WHITE_WET, WHITE_DRY)) + (255,)
                    dx, dy = ex - sx, ey - sy
                    ln = math.hypot(dx, dy) or 1.0
                    nx, ny = -dy / ln * hw, dx / ln * hw
                    y_a = ground_y(sx, sy) + LIFT + STRIPE * kind
                    y_b = ground_y(ex, ey) + LIFT + STRIPE * kind
                    if DEBUG_COLOURS:
                        c = (60, 90, 255, 255) if kind == 0 else (255, 40, 40, 255)
                    rl.rl_color4ub(c[0], c[1], c[2], c[3])
                    p0, p1 = (sx + nx, y_a, sy + ny), (ex + nx, y_b, ey + ny)
                    p2, p3 = (ex - nx, y_b, ey - ny), (sx - nx, y_a, sy - ny)
                    for q in (p0, p1, p2, p0, p2, p3):
                        rl.rl_vertex3f(*q)
            rl.rl_end()
            rl.rl_draw_render_batch_active()
            for segs, n0, bk in cells:
                if bk[1 + black] is not None:
                    rl.draw_model(bk[1 + black], rl.Vector3(0, 0, 0), 1.0, rl.WHITE)
        rl.rl_enable_depth_mask()
        if self.convoys:
            rl.rl_disable_depth_mask()
            rl.rl_begin(rl.RL_TRIANGLES)
            for cv in self.convoys:
                if cv.state != "work" or not cv.veh:
                    continue
                b = cv.veh[0][0]
                if not (rect[0] - 6 < b.x < rect[2] + 6 and rect[1] - 6 < b.y < rect[3] + 6):
                    continue
                for px, pz, gx, gz, width, spraying in cv.nozzles():
                    if not spraying:
                        continue
                    py, gy = ground_y(px, pz)+.39, ground_y(gx, gz)+LIFT+STRIPE
                    for k in range(10):
                        a = math.tau*k/10+now*4
                        rl.rl_color4ub(255,255,255,205)
                        rl.rl_vertex3f(px, py, pz)
                        for angle in (a, a+math.tau/10):
                            r = width*.47+.009*math.sin(57*now+k)
                            rl.rl_color4ub(255,255,255,85)
                            rl.rl_vertex3f(gx+r*math.cos(angle), gy, gz+r*math.sin(angle))
            rl.rl_end()
            rl.rl_enable_depth_mask()
        for cv in self.convoys:
            if cv.state != "work" or not cv.veh:
                continue
            b = cv.veh[0][0]
            if not (rect[0]-6 < b.x < rect[2]+6 and rect[1]-6 < b.y < rect[3]+6):
                continue
            mount = rl.Vector3(b.x-math.cos(b.h)*(GUN-.55), ground_y(b.x,b.y)+.78,
                               b.y-math.sin(b.h)*(GUN-.55))
            for px, pz, gx, gz, width, spraying in cv.nozzles():
                gy = ground_y(px,pz)
                joint = rl.Vector3(px,gy+.78,pz)
                rl.draw_cylinder_ex(mount,joint,.049,.043,8,rl.Color(86,92,98,255))
                rl.draw_cylinder_ex(joint,rl.Vector3(px,gy+.39,pz),.073,.028,8,rl.Color(36,39,43,255))
        if self.cone_bodies:
            vis_cones = []
            rx0, ry0, rx1, ry1 = rect[0] - 4.0, rect[1] - 4.0, rect[2] + 4.0, rect[3] + 4.0
            for b in self.cone_bodies:
                bx, by = b.x, b.y
                if rx0 < bx < rx1 and ry0 < by < ry1:
                    gy = getattr(b, "_cgy", None)
                    if gy is None:
                        gy = b._cgy = ground_y(bx, by)
                    vis_cones.append((bx, gy, by))
            if vis_cones:
                self._draw_cones_instanced(rl, vis_cones)
        if parked or svc:
            rl.rl_disable_depth_mask()
            rl.rl_begin(rl.RL_TRIANGLES)
            for cv in parked:
                for v in cv.veh:
                    b = v[0]
                    if rect[0] - 6 < b.x < rect[2] + 6 and rect[1] - 6 < b.y < rect[3] + 6:
                        self._spinner(rl, b.x, b.y, ground_y(b.x, b.y), vehicles.DIMS[b.kind][4], now,
                                      getattr(b, "fade", 1.0), progress=1.0)
            for x, y, top, glyph, progress in svc:
                if rect[0] - 6 < x < rect[2] + 6 and rect[1] - 6 < y < rect[3] + 6:
                    self._spinner(rl, x, y, ground_y(x, y), top, now, 1.0, glyph, progress)
            rl.rl_end()
            rl.rl_enable_depth_mask()

    _CONE_MODEL = None
    _CONE_MATS = None
    _CONE_CAP = 0

    @classmethod
    def _draw_cones_instanced(cls, rl, cones):
        """Draw all visible traffic cones in a single instanced GPU call instead of 114 Python vertices per cone."""
        import raylib as RL
        import render
        mp = render._inst_material()
        if mp is None:
            rl.rl_begin(rl.RL_TRIANGLES)
            for x, gy, z in cones:
                cls._cone(rl, x, gy, z)
            rl.rl_end()
            return
        m = cls._CONE_MODEL
        if m is None:
            import numpy as np
            import gl3d
            pos, col = [], []
            n = 6
            r0, r1, r2 = 0.16, 0.115, 0.04
            y1, y2, y3 = 0.30, 0.42, 0.70
            for i in range(n):
                a0, a1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
                ca0, sa0, ca1, sa1 = math.cos(a0), math.sin(a0), math.cos(a1), math.sin(a1)
                lit = 0.72 + 0.28 * math.cos((a0 + a1) / 2 - 0.9)
                c_o = (int(244 * lit), int(104 * lit), int(26 * lit), 255)
                c_w = (int(238 * lit), int(238 * lit), int(232 * lit), 255)
                for ra, rb, ya, yb, c_ in ((r0, r1, 0.03, y1, c_o), (r1, 0.098, y1, y2, c_w), (0.098, r2, y2, y3, c_o)):
                    p = ((ra * ca0, ya, ra * sa0), (ra * ca1, ya, ra * sa1),
                         (rb * ca1, yb, rb * sa1), (rb * ca0, yb, rb * sa0))
                    for k in (0, 1, 2, 0, 2, 3):
                        pos.append(p[k])
                        col.append(c_)
            f = 0.2
            fp = ((-f, 0.035, -f), (f, 0.035, -f), (f, 0.035, f), (-f, 0.035, f))
            for k in (0, 1, 2, 0, 2, 3):
                pos.append(fp[k])
                col.append((30, 30, 34, 255))
            p_arr = np.asarray(pos, np.float32)
            uv_arr = np.zeros((len(pos), 2), np.float32)
            c_arr = np.asarray(col, np.uint8)
            m = cls._CONE_MODEL = gl3d.make_model(p_arr, uv_arr, c_arr)
        n = len(cones)
        if n > cls._CONE_CAP:
            cls._CONE_CAP = max(64, n * 2)
            cls._CONE_MATS = RL.ffi.new("Matrix[]", cls._CONE_CAP)
        arr = cls._CONE_MATS
        for i, (x, gy, z) in enumerate(cones):
            arr[i] = (1.0, 0.0, 0.0, x, 0.0, 1.0, 0.0, gy, 0.0, 0.0, 1.0, z, 0.0, 0.0, 0.0, 1.0)
        mp.maps[0].color = (255, 255, 255, 255)
        RL.DrawMeshInstanced(m.meshes[0], mp[0], arr, n)

    @staticmethod
    def _cone(rl, x, gy, z):
        """One traffic cone: a black square foot, an orange cone with a white reflective band, 6 sides."""
        n = 6
        r0, r1, r2 = 0.16, 0.115, 0.04
        y1, y2, y3 = 0.30, 0.42, 0.70
        for i in range(n):
            a0, a1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
            lit = 0.72 + 0.28 * math.cos((a0 + a1) / 2 - 0.9)
            c_o = (int(244 * lit), int(104 * lit), int(26 * lit), 255)
            c_w = (int(238 * lit), int(238 * lit), int(232 * lit), 255)
            for ra, rb, ya, yb, col in ((r0, r1, 0.03, y1, c_o), (r1, 0.098, y1, y2, c_w), (0.098, r2, y2, y3, c_o)):
                rl.rl_color4ub(*col)
                p = ((x + ra * math.cos(a0), gy + ya, z + ra * math.sin(a0)), (x + ra * math.cos(a1), gy + ya, z + ra * math.sin(a1)),
                     (x + rb * math.cos(a1), gy + yb, z + rb * math.sin(a1)), (x + rb * math.cos(a0), gy + yb, z + rb * math.sin(a0)))
                for k in (0, 1, 2, 0, 2, 3):
                    rl.rl_vertex3f(*p[k])
        f = 0.2                                                    # the foot
        rl.rl_color4ub(30, 30, 34, 255)
        for k in (0, 1, 2, 0, 2, 3):
            px, pz = ((-f, -f), (f, -f), (f, f), (-f, f))[k]
            rl.rl_vertex3f(x + px, gy + 0.035, z + pz)

    @staticmethod
    def _services(sim):
        """(x, y, top height, glyph, progress) for active emergency work and downed guards."""
        out = []
        sv = getattr(sim, "services", None)
        for j in (sv.jobs if sv is not None else ()):
            t = j.target
            if t is None:
                continue
            if j.kind == "amb" and j.state == "treat":
                out.append((t.x, t.y, 1.0, "plus", min(1.0, j.work_t / 9.0)))
            elif j.kind == "fire" and j.state == "work" and hasattr(t, "kind"):
                out.append((t.x, t.y, vehicles.DIMS[t.kind][4], "fire", 1.0 - min(1.0, max(0.0, t.fire_lvl))))
        for q in sim.peds.list:                                           # a shot-down officer / soldier lying 10 s: the ring turns over them
            if q.down_t > 0.0:
                out.append((q.x, q.y, 0.3, "plus", min(1.0, max(0.0, (10.0 - q.down_t) / 10.0))))
        return out

    @staticmethod
    def _spinner(rl, x, z, gy, top, now, fade, glyph="done", progress=1.0):
        """A filled progress ring above a service target or completed road crew, with a flat sign inside."""
        y = gy + top + 1.4 + 0.08 * math.sin(now * 2.0)
        n, r0, r1 = 28, 0.55, 0.85
        progress = max(0.0, min(1.0, progress))
        both = (0, 1, 2, 0, 2, 3, 0, 2, 1, 0, 3, 2)                      # both faces: seen from above or below
        col = (90, 235, 120) if glyph == "done" else (255, 90, 80) if glyph == "plus" else (255, 150, 40)
        for i in range(n):
            t0, t1 = i / n, (i + 1) / n
            u0, u1 = math.tau * (t0 - 0.25), math.tau * (t1 - 0.25)
            q = ((x + r0 * math.cos(u0), y, z + r0 * math.sin(u0)), (x + r1 * math.cos(u0), y, z + r1 * math.sin(u0)),
                 (x + r1 * math.cos(u1), y, z + r1 * math.sin(u1)), (x + r0 * math.cos(u1), y, z + r0 * math.sin(u1)))
            rl.rl_color4ub(85, 90, 96, int(90 * fade))
            for k in both:
                rl.rl_vertex3f(*q[k])
            if t0 < progress:
                filled_end = min(t1, progress)
                u1 = math.tau * (filled_end - 0.25)
                q = ((x + r0 * math.cos(u0), y + 0.005, z + r0 * math.sin(u0)),
                     (x + r1 * math.cos(u0), y + 0.005, z + r1 * math.sin(u0)),
                     (x + r1 * math.cos(u1), y + 0.005, z + r1 * math.sin(u1)),
                     (x + r0 * math.cos(u1), y + 0.005, z + r0 * math.sin(u1)))
                rl.rl_color4ub(*col, int(235 * fade))
                for k in both:
                    rl.rl_vertex3f(*q[k])
        shapes = []                                                       # (colour, polygon in ring units: x, z) of the sign
        if glyph == "plus":
            shapes = [((255, 255, 255), [(-.34, -.1), (.34, -.1), (.34, .1), (-.34, .1)]), ((255, 255, 255), [(-.1, -.34), (.1, -.34), (.1, .34), (-.1, .34)])]
        elif glyph == "fire":
            shapes = [((255, 110, 20), [(-.3, .3), (.3, .3), (.36, -.02), (0, -.42), (-.36, -.02)]), ((255, 220, 70), [(-.14, .28), (.14, .28), (.17, .08), (0, -.16), (-.17, .08)])]
        for c, poly in shapes:
            rl.rl_color4ub(*c, int(240 * fade))
            for m in range(1, len(poly) - 1):                             # fan, both faces
                for k in (0, m, m + 1, 0, m + 1, m):
                    rl.rl_vertex3f(x + poly[k][0], y + 0.01, z + poly[k][1])
