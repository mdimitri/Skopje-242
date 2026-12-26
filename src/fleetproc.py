"""Vehicles with a driver of their own (city buses, ambulances and fire engines on a call, police off a chase) driven in the traffic workers (trafficproc.py), not in the game loop.

The game hands a bus to the worker that owns its strip of the map (shards.py), the same way it hands over AI cars.
The worker then runs the bus's driver (transit.Transit.step_bus / _drive, the very code the game used) and its physics
(actors.body_physics) next to the cars it owns. So buses and cars see each other at the same instant, and the game
thread only places the bus from the replies and runs what is game logic: people at the stops, doors, riding.

  game -> worker   "fa" add (fid, line index, bus fields, body fields), "fk" kill, "fu" per bus each dispatch: the
                   game-owned state (health, flat tyres, ...) and a kinematic override after a collision in the game
  worker -> game   fleet states (fid, kinematic fields, bus fields) and events: a stop reached (the game opens the
                   doors), shouts, crashes against walls and kerbs

Between replies the game coasts the bus along its velocity and turn rate and blends each correction in over GLIDE_TAU
(like the cars), so a bus is drawn smoothly at any frame rate. A bus the player takes over, steals, or wrecks is taken
back: the game drives it again from where it is. SK242_FLEET_PROC=0 keeps every bus in the game loop.

The protocol is per vehicle and per shard, so more vehicle types (ambulances, fire engines, police off a chase) become
other drivers here, and more vehicles spread over more workers."""
import math
import os
import pickle
import random

import actors
import vehicles

ON = os.environ.get("SK242_FLEET_PROC", "1") != "0"
SVC_ON = os.environ.get("SK242_FLEET_SVC", "1") != "0"       # ambulances and fire engines too
POL_ON = os.environ.get("SK242_FLEET_POL", "1") != "0"       # police cars off a chase too
KIN = ("x", "y", "h", "vx", "vy", "w", "steer", "wheel", "indicator", "indicator_t", "trh", "tra", "az", "vz", "air",
       "pitch", "roll", "slip", "braking", "ctl", "lx", "ly")
BUSF = ("i", "s", "lat", "off", "lane_off", "dodge", "wait", "next_stop", "stop_k")
BODYF = ("kind", "color", "_hp", "flat_tires", "exploded", "empty", "bus_line", "service", "siren", "player_car", "name",
         "rest_n", "age")
GAMEF = ("_hp", "flat_tires", "exploded", "empty", "siren")
SVCF = ("pi", "lost", "arrived")                 # an ambulance / fire engine job: where it is on its route, done or not
SUB_DT = 0.02                    # s: physics substep in the worker (its ticks are ~33 ms, longer when the game stalls)
GLIDE_TAU = 0.16                 # s: a big vehicle's correction is blended in over this long (cars: 0.09)
ACC_MAX = 6.0                    # m/s²: the acceleration seen between two replies is carried on, at most this
SNAP_M = 3.0
HYST = 12.0                      # m: a bus crosses to the next worker only this far past the border


def _wrap(a):
    return (a + math.pi) % math.tau - math.pi


# ------------------------------------------------------------------------------------------------ worker side
class WorkerFleet:
    def __init__(self, sim):
        self.sim = sim
        self.tr = None                                  # a transit.Transit holding the lines (sent once by the game)
        self.svc = None                                 # a services.Services: its route planner and driver (_ctl)
        self.pol = None                                 # a bare wanted.Wanted: its route follower (_follow)
        self.by = {}                                    # fid -> Bus or service job

    def lines(self, blob):
        import transit
        lines, stops = pickle.loads(blob)
        t = transit.Transit.__new__(transit.Transit)
        t.sim, t.lines, t.stops, t.buses = self.sim, lines, stops, []
        t.rng = random.Random(22)
        t.queue, t.refill, t.served, t.movers = {}, {}, [0, 0], []
        t.t = 0.0
        t.kinds = [vehicles.BUS]
        t._events = []

        def at_stop(bus, k, _t=t):
            _t._events.append(("stop", bus.fid, k))     # the game opens the doors and moves the people
        t._at_stop = at_stop
        self.tr = t
        for bus in self.by.values():                   # (a restarted worker gets the lines with its first buses)
            if getattr(bus, "kind_", None) == "bus":
                bus.line = lines[bus.li]

    def broken(self, pts):
        """Props the game saw broken (by the player, a crash there...): they stop colliding here too."""
        w = self.sim.w
        if getattr(w, "pgrid", None) is None:
            return
        cg = w.cg
        for x, y in pts:
            cell = w.pgrid.get((int(x // cg), int(y // cg)))
            if cell:
                for e in [e for e in cell if e[0] == x and e[1] == y]:
                    cell.remove(e)

    def add(self, fid, kind, ref, rec, bod):
        b = actors.Body(0.0, 0.0, 0.0, bod["kind"], bod["color"])
        b.__dict__.update(bod)
        b.hosted = False                               # here it is driven
        if kind == "bus":
            import transit
            if self.tr is None:
                return
            r = transit.Bus.__new__(transit.Bus)
            r.line, r.li = self.tr.lines[ref], ref
            r.off = r.lat = r.lane_off = r.dodge = r.wait = 0.0
        elif kind == "svc":
            import types
            if self.svc is None:
                import services
                self.svc = services.Services(self.sim)
            r = types.SimpleNamespace(arrived=False, lost=0.0)
        else:                                          # a police car off a chase: wanted.Wanted._follow on its road route
            import types
            if self.pol is None:
                import wanted
                self.pol = wanted.Wanted.__new__(wanted.Wanted)
                self.pol.sim, self.pol.state, self.pol.level = self.sim, "search", 1
            r = types.SimpleNamespace(rev=0.0, rev_steer=1.0, stuck=0.0, thr=0.0, pass_side=1, state="drive", vcruise=13.0,
                                      wstate="search", level=1)
        r.body, r.fid, r.kind_ = b, fid, kind
        for k, v in rec.items():
            if v is not None or k == "stop_k":
                setattr(r, k, v)
        r.path_sent = getattr(r, "path", None)
        self.kill(fid)
        self.by[fid] = r
        if kind == "bus":
            self.tr.buses.append(r)

    def kill(self, fid):
        r = self.by.pop(fid, None)
        if r is not None and r.kind_ == "bus" and self.tr is not None:
            self.tr.buses = [o for o in self.tr.buses if o is not r]

    def update(self, fid, game, kin, live=None):
        r = self.by.get(fid)
        if r is None:
            return
        if live is not None:                           # a police car: speed, the hunt's state, a new route from the game
            r.vcruise, r.wstate, r.level, path, pi = live
            if path is not None:
                r.path, r.pi = path, pi
        b = r.body
        for k, v in zip(GAMEF, game):
            b.__dict__[k] = v
        if kin is not None:                            # the game pushed it (a collision there)
            b.x, b.y, b.h, b.vx, b.vy, b.w = kin
            b.rest_n = 0

    def step(self, dt, fx, fy, obstacles, peds, walker):
        """Drive and move every hosted bus. obstacles: [(Body, fid or None)] as the game sent them."""
        t, sim = self.tr, self.sim
        if not self.by:
            return [], []
        own = [r.body for r in self.by.values()]
        sim.bodies = [o for o, fid in obstacles if fid is None or fid not in self.by] + own
        sim.walker = walker
        sim.mode = "foot" if walker is not None else "car"
        saved = sim.peds.list
        sim.peds.list = peds
        events = []
        if t is not None:
            t._events = events

        def ev(name, **kw):
            if name == "shout":
                events.append(("shout", None, kw))
            elif name == "crash" and "body" in kw:
                b_ = kw.pop("body")
                events.append(("crash", getattr(b_, "_fid", None), kw))
        sim.ev = ev
        w = sim.w
        w.mp_out = []                                  # props knocked over here: the game breaks them too (as for multiplayer)
        try:
            if t is not None:
                t.grids(fx, fy)
            n = max(1, int(math.ceil(dt / SUB_DT - 1e-6)))
            sdt = dt / n
            ogrid = {}
            for pair in obstacles:
                o, fid = pair
                if fid not in self.by and not o.exploded:
                    ogrid.setdefault((int(o.x // 20.0), int(o.y // 20.0)), []).append(o)
            for r in list(self.by.values()):
                b = r.body
                b._fid = r.fid
                if b.exploded or b.health <= 0:
                    b.ctl = None
                elif r.kind_ == "bus":
                    t.step_bus(r, dt, fx, fy)
                elif r.kind_ == "svc":                 # the service's own driver, as in the game loop (services.Services._ctl)
                    r.arrived = bool(self.svc._ctl(r, dt, 13.0, r.state == "drive")) or r.arrived
                elif r.path:
                    self.pol.state, self.pol.level = r.wstate, r.level
                    self.pol._follow(r, dt, r.vcruise, None, direct=False)
                else:
                    b.ctl = (0.0, 0.0, True)
                for _ in range(n):
                    actors.body_physics(b, sdt, w, ev, t)
                    b.h += b.w * sdt
                    b.w *= math.exp(-2.0 * sdt)
                b.age += dt
                gx, gy = int(b.x // 20.0), int(b.y // 20.0)
                for ix in (gx - 1, gx, gx + 1):
                    for iy in (gy - 1, gy, gy + 1):
                        for o in ogrid.get((ix, iy), ()):      # parked cars, wrecks, other workers' buses: only this bus is moved
                            if (o.x - b.x) ** 2 + (o.y - b.y) ** 2 > 400.0 or actors._apart(b, b.az, o, o.az):
                                continue
                            actors.collide_bodies(b, o, vehicles.PERF[b.kind][4], vehicles.PERF[o.kind][4], gentle_ai=True)
        finally:
            sim.peds.list = saved
            events.extend(("break", None, m) for m in w.mp_out)
            w.mp_out = None
        out = []
        for r in self.by.values():
            if r.kind_ == "bus":
                rec = tuple(getattr(r, k, None) for k in BUSF)
            elif r.kind_ == "pol":
                rec = (r.pi, r.rev, r.rev_steer, r.stuck, not r.path)
            else:                                      # (a new route after it was pushed off its own: the game gets it too)
                rec = (r.pi, r.lost, r.arrived, r.path if getattr(r, "path_sent", None) is not r.path else None)
                r.path_sent = r.path
            out.append((r.fid, tuple(getattr(r.body, k, None) for k in KIN), rec))
        return out, events


# ------------------------------------------------------------------------------------------------ game side
class GameFleet:
    def __init__(self, n):
        self.n = n
        self.by = {}                     # fid -> Bus (the game's own record, its body is the proxy)
        self.owner = {}                  # fid -> worker
        self.fid_next = 1
        self.glide = {}                  # fid -> [x, y, h] error still to blend in
        self.seen = {}                   # fid -> (vx, vy, w) as the last reply left them: a change is the game's own push
        self.lines_blob = None
        self.line_idx = None
        self.lines_sent = [False] * n
        self.brk_sent = [0] * n
        self.active = [False] * n
        self.stats = dict(apply=0, err_cm=0.0, snap=0, new=0, handoff=0, pushed=0)
        self.pushed = {}                 # fid -> True: the player's car hit it in the game (Sim.update marks it)
        self.kind = {}                   # fid -> "bus" | "svc" | "pol"
        self.auth = {}                   # fid -> heading of the last reply (turn rate from two of them)
        self.sent_path = {}              # fid -> the police route last sent (a new one goes with the next dispatch)

    def reset(self, n=None):
        """Workers gone or new: the game drives every bus again (the next dispatch hands them over afresh)."""
        for bus in self.by.values():
            bus.body.hosted = False
        self.by.clear()
        self.kind.clear()
        self.owner.clear()
        self.glide.clear()
        self.auth.clear()
        self.seen.clear()
        self.n = n or self.n
        self.lines_sent = [False] * self.n
        self.brk_sent = [0] * self.n
        self.active = [False] * self.n

    def _wanted(self, sim):
        """What the workers should drive: buses on their line, ambulances and fire engines on their way to or from a call."""
        if not ON or getattr(sim, "client", False):
            return []
        ids = {id(b) for b in getattr(sim, "bodies", ())}
        riding = getattr(sim, "riding", None)              # the bus the player rides in: the game simulates it (the camera's car)

        def ok(b):
            return id(b) in ids and not b.player_car and not b.exploded and b.health > 0 and b is not riding
        out = []
        t = getattr(sim, "transit", None)
        if t is not None:
            out += [bus for bus in t.buses if ok(bus.body)]
        wn = getattr(sim, "wanted", None)
        if wn is not None and POL_ON:                      # police following a road route (not closing in, not on foot)
            out += [u for u in getattr(wn, "units", ()) if u.body is not None and u.state == "drive" and getattr(u, "hostable", False)
                    and u.path and ok(u.body)]
        sv = getattr(sim, "services", None)
        if sv is not None and SVC_ON:
            out += [j for j in sv.jobs if j.body is not None and j.state in ("drive", "leave") and len(j.path) > 1 and ok(j.body)]
        return out

    def coast(self, dt):
        """Every frame: move the proxies on along their arc (velocity turned at the turn rate) and blend in what is left of
        the last correction, height and tilt included."""
        k = 1.0 - math.exp(-dt / GLIDE_TAU)
        for fid, bus in self.by.items():
            b = bus.body
            if b.player_car or not b.hosted:
                continue                                 # taken over / boarded this frame: the game drives it (the next dispatch frees it)
            g = self.glide.get(fid)
            if g is None:
                g = self.glide[fid] = self._fresh(b, 0.0)
            wr = g[14]                                    # turn rate seen between the last two replies (steering turns the body too, not only b.w)
            a = wr * (g[6] + dt * 0.5)                    # the heading turned since the reply, at the middle of this frame
            c, s_ = math.cos(a), math.sin(a)
            tvx, tvy = b.vx + g[15] * g[6], b.vy + g[16] * g[6]      # the worker's velocity now: the reply's, accelerating on
            if tvx * b.vx + tvy * b.vy < 0.0:
                tvx = tvy = 0.0                           # (braking to a stop, never through it into reverse)
            g[12] += (tvx - g[12]) * k                    # the drawn speed follows it smoothly (no 30 Hz steps in
            g[13] += (tvy - g[13]) * k                    # acceleration); the position error blend keeps it on the worker's path
            b.x += (g[12] * c - g[13] * s_) * dt
            b.y += (g[12] * s_ + g[13] * c) * dt
            b.h += wr * dt
            g[6] += dt
            b.x += g[0] * k
            b.y += g[1] * k
            b.h += g[2] * k
            g[0] *= 1.0 - k
            g[1] *= 1.0 - k
            g[2] *= 1.0 - k
            if g[3] is not None and g[7] is not None:     # height, tilt and the bendy rear ease towards the worker's (no 30 Hz steps)
                g[3] += (g[7] - g[3]) * k
                b.az = g[3]
            g[4] += (g[8] - g[4]) * k
            g[5] += (g[9] - g[5]) * k
            b.pitch, b.roll = g[4], g[5]
            if g[10] is not None and g[11] is not None:
                g[10] += _wrap(g[11] + wr * g[6] - g[10]) * k
                b.trh = g[10]

    @staticmethod
    def _fresh(b, lag):
        """[x, y, h error; drawn az, pitch, roll; s since the reply; worker az, pitch, roll; drawn rear heading, worker's;
        drawn velocity; turn rate; acceleration]"""
        return [0.0, 0.0, 0.0, b.az, b.pitch, b.roll, lag, b.az, b.pitch, b.roll, b.trh, b.trh, b.vx, b.vy, b.w, 0.0, 0.0]

    @staticmethod
    def _ahead(b, t, wr, ax=0.0, ay=0.0):
        """Where the worker's pose will be t s on, along its arc (turn rate wr), accelerating (ax, ay)."""
        dx, dy = 0.5 * ax * t * t, 0.5 * ay * t * t
        if abs(wr) < 1e-4:
            return b.x + b.vx * t + dx, b.y + b.vy * t + dy, b.h
        a = wr * t
        c, s_ = math.sin(a) / wr, (1.0 - math.cos(a)) / wr
        return b.x + b.vx * c - b.vy * s_ + dx, b.y + b.vx * s_ + b.vy * c + dy, b.h + a

    def apply(self, sim, wi, states, events, lag, step_dt=0.033):
        """A worker's reply: place its buses (the drawn pose blends towards it), then replay its events."""
        for fid, kin, bst in states:
            bus = self.by.get(fid)
            if bus is None or self.owner.get(fid) != wi:
                continue
            b = bus.body
            if b.player_car or not b.hosted:
                continue
            g = self.glide.get(fid)
            ox, oy, oh, otr = b.x, b.y, b.h, b.trh
            for k_, v in zip(KIN, kin):
                setattr(b, k_, v)
            kd = self.kind.get(fid)
            if kd == "bus":
                for k_, v in zip(BUSF, bst):
                    setattr(bus, k_, v)
            elif kd == "pol":
                if bus.path is self.sent_path.get(fid):          # (a route the game planned since is the newer one)
                    bus.pi, bus.rev, bus.rev_steer, bus.stuck = bst[:4]
                    if bst[4]:
                        bus.path, bus.replan = [], 0.0       # the worker gave up on the route (pushed off / stuck): plan anew
            else:
                bus.pi, bus.lost = bst[0], bst[1]
                bus.arrived = bst[2]
                if bst[3] is not None:
                    bus.path = bst[3]                       # the worker planned a new route
            vx, vy = b.vx, b.vy                           # (the reply's velocity: the arc below starts from it)
            prev = self.auth.get(fid)
            self.auth[fid] = (b.h, vx, vy)
            if prev is not None and step_dt > 1e-3:
                wr = max(-1.6, min(1.6, _wrap(b.h - prev[0]) / step_dt))
                ax, ay = (vx - prev[1]) / step_dt, (vy - prev[2]) / step_dt
                am = math.hypot(ax, ay)
                if am > ACC_MAX:
                    ax, ay = ax * ACC_MAX / am, ay * ACC_MAX / am
            else:
                wr, ax, ay = b.w, 0.0, 0.0
            tx, ty, th = self._ahead(b, lag, wr, ax, ay)
            ex, ey, eh = tx - ox, ty - oy, _wrap(th - oh)
            self.stats["apply"] += 1
            self.stats["err_cm"] += math.hypot(ex, ey) * 100
            if g is None or ex * ex + ey * ey > SNAP_M * SNAP_M or abs(eh) > 0.9:
                self.stats["snap" if g is not None else "new"] += 1
                b.x, b.y, b.h = tx, ty, th
                g = self.glide[fid] = self._fresh(b, lag)
                g[14], g[15], g[16] = wr, ax, ay
            else:
                b.x, b.y, b.h = ox, oy, oh
                g[:3] = [ex, ey, eh]
                g[6] = lag
                g[14], g[15], g[16] = wr, ax, ay
                g[7], g[8], g[9], g[11] = b.az, b.pitch, b.roll, b.trh      # targets; coast() eases the drawn values to them
                if g[3] is None or b.az is None or abs(b.az - g[3]) > 1.5:
                    g[3] = b.az                                             # onto / off a deck: no slow climb through it
                b.az, b.pitch, b.roll = g[3], g[4], g[5]
                if otr is None or b.trh is None:
                    g[10] = b.trh
                b.trh = g[10]
            self.seen[fid] = (vx, vy, b.w)
        t = getattr(sim, "transit", None)
        for kind, fid, data in events:
            if kind == "stop":
                bus = self.by.get(fid)
                if bus is not None and t is not None:
                    t._at_stop(bus, data)
            elif kind == "shout":
                sim.ev("shout", **data)
            elif kind == "crash":
                bus = self.by.get(fid)
                if bus is not None:
                    sim.ev("crash", body=bus.body, **data)
            elif kind == "break":                          # a bus knocked a prop over in the worker
                x, y, dx, dy = data
                w = sim.w
                for e in w.points_near(x, y, 0.05):
                    if e[0] == x and e[1] == y:
                        keep, w.mp_out = getattr(w, "mp_out", None), None
                        try:
                            w.break_point(e, (dx, dy))
                        finally:
                            w.mp_out = keep
                        if keep is not None:
                            keep.append((x, y, dx, dy))        # (multiplayer: the others hear of it as of any break here)
                        sim.ev("prop_break", x=x, y=y, kind="mid", fly=False)
                        break

    def dispatch(self, sim, assign):
        """Before a dispatch: what each worker hears about the buses. assign(x) -> the worker owning that strip.
        -> per worker a dict of fleet fields for its message, and {id(body): fid} for the obstacle list."""
        out = [dict(fa=[], fk=[], fu=[]) for _ in range(self.n)]
        want = self._wanted(sim)
        live = {}
        for bus in want:
            fid = getattr(bus, "fid", None)
            if fid is None or fid not in self.by:
                fid = bus.fid = self.fid_next
                self.fid_next += 1
            live[fid] = bus
        for fid in [f for f in self.by if f not in live]:            # taken back: the game drives it from here
            wi = self.owner.pop(fid, None)
            if wi is not None:
                out[wi]["fk"].append(fid)
            self.kind.pop(fid, None)
            self.sent_path.pop(fid, None)
            self.auth.pop(fid, None)
            self.by.pop(fid).body.hosted = False
            self.glide.pop(fid, None)
            self.seen.pop(fid, None)
        t = getattr(sim, "transit", None)
        for fid, bus in live.items():
            b = bus.body
            wi = assign(b.x)
            old = self.owner.get(fid)
            if old is not None and old != wi and old in (assign(b.x - HYST), assign(b.x + HYST)):
                wi = old                                       # near a border: stay with its worker (no back and forth)
            if old is not None and old != wi:
                out[old]["fk"].append(fid)
                self.stats["handoff"] += 1
            if old != wi:
                if hasattr(bus, "line"):
                    kind = "bus"
                    if self.line_idx is None or self.line_idx[0] is not t.lines:
                        self.line_idx = (t.lines, {id(ln): i for i, ln in enumerate(t.lines)})
                        self.lines_blob = pickle.dumps((t.lines, t.stops), 5)
                        self.lines_sent = [False] * self.n
                    ref = self.line_idx[1].get(id(bus.line))
                    if ref is None:
                        continue
                    if not self.lines_sent[wi]:
                        out[wi]["flines"] = self.lines_blob
                        self.lines_sent[wi] = True
                    rec = {k: getattr(bus, k, None) for k in BUSF}
                elif hasattr(bus, "role"):                     # a police unit off a chase
                    kind, ref = "pol", None
                    rec = dict(path=list(bus.path), pi=bus.pi, rev=bus.rev, rev_steer=bus.rev_steer, stuck=bus.stuck)
                    self.sent_path[fid] = bus.path
                else:                                          # a service job: its route and where it is on it
                    kind, ref = "svc", None
                    bus.arrived = False
                    rec = dict(path=list(bus.path), pi=bus.pi, lost=getattr(bus, "lost", 0.0), state=bus.state)
                body = {k: b.__dict__.get(k) for k in BODYF}
                body.update({k: getattr(b, k, None) for k in KIN})
                out[wi]["fa"].append((fid, kind, ref, rec, body))
                self.active[wi] = True                         # (props broken in the game are sent to it from now on)
                self.kind[fid] = kind
                self.owner[fid] = wi
                self.by[fid] = bus
                b.hosted = fid                                 # (truthy: the game loop leaves its physics to the worker)
                self.seen[fid] = (b.vx, b.vy, b.w)
                continue
            seen = self.seen.get(fid)
            kin = None
            if seen is not None and self.pushed.pop(fid, False) and (abs(seen[0] - b.vx) + abs(seen[1] - b.vy) > 0.05 or abs(seen[2] - b.w) > 0.02):
                kin = (b.x, b.y, b.h, b.vx, b.vy, b.w)              # pushed in the game (a collision with the player, ...)
                self.seen[fid] = (b.vx, b.vy, b.w)
                self.glide.pop(fid, None)
            live = None
            if self.kind.get(fid) == "pol":
                wn = sim.wanted
                new = bus.path is not self.sent_path.get(fid)
                live = (getattr(bus, "vcruise", 13.0), wn.state, wn.level, list(bus.path) if new else None, bus.pi)
                self.sent_path[fid] = bus.path
            out[wi]["fu"].append((fid, tuple(b.__dict__.get(k) for k in GAMEF), kin, live))
        broken = getattr(getattr(sim, "w", None), "broken", None)
        if broken is not None:
            for wi in range(self.n):
                if self.active[wi] and self.brk_sent[wi] < len(broken):
                    out[wi]["fbrk"] = [(r[0], r[1]) for r in broken[self.brk_sent[wi]:]]
                    self.brk_sent[wi] = len(broken)
        return out

    def fid_of(self):
        return {id(bus.body): fid for fid, bus in self.by.items()}
