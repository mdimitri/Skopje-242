"""Vehicles with a driver of their own (city buses first) driven in the traffic workers (trafficproc.py), not in the game loop.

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
KIN = ("x", "y", "h", "vx", "vy", "w", "steer", "wheel", "indicator", "indicator_t", "trh", "tra", "az", "vz", "air",
       "pitch", "roll", "slip", "braking", "ctl", "lx", "ly")
BUSF = ("i", "s", "lat", "off", "lane_off", "dodge", "wait", "next_stop", "stop_k")
BODYF = ("kind", "color", "_hp", "flat_tires", "exploded", "empty", "bus_line", "service", "siren", "player_car", "name",
         "rest_n", "age")
GAMEF = ("_hp", "flat_tires", "exploded", "empty", "siren")
SUB_DT = 0.02                    # s: physics substep in the worker (its ticks are ~33 ms, longer when the game stalls)
GLIDE_TAU = 0.09
SNAP_M = 3.0
HYST = 12.0                      # m: a bus crosses to the next worker only this far past the border


def _wrap(a):
    return (a + math.pi) % math.tau - math.pi


# ------------------------------------------------------------------------------------------------ worker side
class WorkerFleet:
    def __init__(self, sim):
        self.sim = sim
        self.tr = None                                  # a transit.Transit holding the lines (sent once by the game)
        self.by = {}                                    # fid -> Bus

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

    def add(self, fid, li, bst, bod):
        import transit
        if self.tr is None:
            return
        b = actors.Body(0.0, 0.0, 0.0, bod["kind"], bod["color"])
        b.__dict__.update(bod)
        b.hosted = False                               # here it is driven
        bus = transit.Bus.__new__(transit.Bus)
        bus.line, bus.li, bus.body, bus.fid = self.tr.lines[li], li, b, fid
        bus.off = bus.lat = bus.lane_off = bus.dodge = bus.wait = 0.0
        for k, v in bst.items():
            if v is not None or k == "stop_k":
                setattr(bus, k, v)
        self.kill(fid)
        self.by[fid] = bus
        self.tr.buses.append(bus)

    def kill(self, fid):
        bus = self.by.pop(fid, None)
        if bus is not None and self.tr is not None:
            self.tr.buses = [o for o in self.tr.buses if o is not bus]

    def update(self, fid, game, kin):
        bus = self.by.get(fid)
        if bus is None:
            return
        b = bus.body
        for k, v in zip(GAMEF, game):
            b.__dict__[k] = v
        if kin is not None:                            # the game pushed it (a collision there)
            b.x, b.y, b.h, b.vx, b.vy, b.w = kin
            b.rest_n = 0

    def step(self, dt, fx, fy, obstacles, peds, walker):
        """Drive and move every hosted bus. obstacles: [(Body, fid or None)] as the game sent them."""
        t, sim = self.tr, self.sim
        if t is None or not self.by:
            return [], []
        own = [bus.body for bus in t.buses]
        sim.bodies = [o for o, fid in obstacles if fid is None or fid not in self.by] + own
        sim.walker = walker
        sim.mode = "foot" if walker is not None else "car"
        saved = sim.peds.list
        sim.peds.list = peds
        events = t._events = []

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
            t.grids(fx, fy)
            w = sim.w
            n = max(1, int(math.ceil(dt / SUB_DT - 1e-6)))
            sdt = dt / n
            for bus in list(t.buses):
                b = bus.body
                b._fid = bus.fid
                if b.exploded or b.health <= 0:
                    b.ctl = None
                else:
                    t.step_bus(bus, dt, fx, fy)
                for _ in range(n):
                    actors.body_physics(b, sdt, w, ev, t)
                    b.h += b.w * sdt
                    b.w *= math.exp(-2.0 * sdt)
                b.age += dt
                for o, fid in obstacles:                    # parked cars, wrecks, other workers' buses: only this bus is moved
                    if fid in self.by or o.exploded or (o.x - b.x) ** 2 + (o.y - b.y) ** 2 > 400.0 or actors._apart(b, b.az, o, o.az):
                        continue
                    actors.collide_bodies(b, o, vehicles.PERF[b.kind][4], vehicles.PERF[o.kind][4], gentle_ai=True)
        finally:
            sim.peds.list = saved
            events.extend(("break", None, m) for m in w.mp_out)
            w.mp_out = None
        out = [(bus.fid, tuple(getattr(bus.body, k, None) for k in KIN), tuple(getattr(bus, k, None) for k in BUSF))
               for bus in t.buses]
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
        self.stats = dict(apply=0, err_cm=0.0, snap=0, new=0, handoff=0, pushed=0)
        self.pushed = {}                 # fid -> True: the player's car hit it in the game (Sim.update marks it)

    def reset(self, n=None):
        """Workers gone or new: the game drives every bus again (the next dispatch hands them over afresh)."""
        for bus in self.by.values():
            bus.body.hosted = False
        self.by.clear()
        self.owner.clear()
        self.glide.clear()
        self.seen.clear()
        self.n = n or self.n
        self.lines_sent = [False] * self.n
        self.brk_sent = [0] * self.n

    def _wanted(self, sim):
        t = getattr(sim, "transit", None)
        if t is None or not ON or getattr(sim, "client", False):
            return []
        ids = {id(b) for b in sim.bodies}
        riding = getattr(sim, "riding", None)              # the bus the player rides in: the game simulates it (the camera's car)
        return [bus for bus in t.buses if id(bus.body) in ids and not bus.body.player_car and not bus.body.exploded
                and bus.body.health > 0 and bus.body is not riding]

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
            a = b.w * (g[6] + dt * 0.5)                   # the heading turned since the reply, at the middle of this frame
            c, s_ = math.cos(a), math.sin(a)
            g[12] += (b.vx - g[12]) * k                   # the drawn speed follows the worker's smoothly (no 30 Hz steps in
            g[13] += (b.vy - g[13]) * k                   # acceleration); the position error blend keeps it on the worker's path
            b.x += (g[12] * c - g[13] * s_) * dt
            b.y += (g[12] * s_ + g[13] * c) * dt
            b.h += b.w * dt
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
                g[10] += _wrap(g[11] + b.w * g[6] - g[10]) * k
                b.trh = g[10]

    @staticmethod
    def _fresh(b, lag):
        """[x, y, h error; drawn az, pitch, roll; s since the reply; worker az, pitch, roll; drawn rear heading, worker's;
        drawn velocity]"""
        return [0.0, 0.0, 0.0, b.az, b.pitch, b.roll, lag, b.az, b.pitch, b.roll, b.trh, b.trh, b.vx, b.vy]

    @staticmethod
    def _ahead(b, t):
        """Where the worker's pose will be t s on, along its arc."""
        if abs(b.w) < 1e-4:
            return b.x + b.vx * t, b.y + b.vy * t, b.h
        a = b.w * t
        c, s_ = math.sin(a) / b.w, (1.0 - math.cos(a)) / b.w
        return b.x + b.vx * c - b.vy * s_, b.y + b.vx * s_ + b.vy * c, b.h + a

    def apply(self, sim, wi, states, events, lag):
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
            for k_, v in zip(BUSF, bst):
                setattr(bus, k_, v)
            vx, vy = b.vx, b.vy                           # (the reply's velocity: the arc below starts from it)
            tx, ty, th = self._ahead(b, lag)
            ex, ey, eh = tx - ox, ty - oy, _wrap(th - oh)
            self.stats["apply"] += 1
            self.stats["err_cm"] += math.hypot(ex, ey) * 100
            if g is None or ex * ex + ey * ey > SNAP_M * SNAP_M or abs(eh) > 0.9:
                self.stats["snap" if g is not None else "new"] += 1
                b.x, b.y, b.h = tx, ty, th
                self.glide[fid] = self._fresh(b, lag)
            else:
                b.x, b.y, b.h = ox, oy, oh
                g[:3] = [ex, ey, eh]
                g[6] = lag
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
                if self.line_idx is None or self.line_idx[0] is not t.lines:
                    self.line_idx = (t.lines, {id(ln): i for i, ln in enumerate(t.lines)})
                    self.lines_blob = pickle.dumps((t.lines, t.stops), 5)
                    self.lines_sent = [False] * self.n
                li = self.line_idx[1].get(id(bus.line))
                if li is None:
                    continue
                if not self.lines_sent[wi]:
                    out[wi]["flines"] = self.lines_blob
                    self.lines_sent[wi] = True
                body = {k: b.__dict__.get(k) for k in BODYF}
                body.update({k: getattr(b, k, None) for k in KIN})
                out[wi]["fa"].append((fid, li, {k: getattr(bus, k, None) for k in BUSF}, body))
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
            out[wi]["fu"].append((fid, tuple(b.__dict__.get(k) for k in GAMEF), kin))
        broken = getattr(sim.w, "broken", None)
        if broken is not None:
            for wi in range(self.n):
                if self.lines_sent[wi] and self.brk_sent[wi] < len(broken):
                    out[wi]["fbrk"] = [(r[0], r[1]) for r in broken[self.brk_sent[wi]:]]
                    self.brk_sent[wi] = len(broken)
        return out

    def fid_of(self):
        return {id(bus.body): fid for fid, bus in self.by.items()}
