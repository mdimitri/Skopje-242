"""AI traffic on its own CPU core.

The game loop is one Python thread (the GIL), and the traffic AI (actors.Traffic.update) is the biggest single piece of
the simulation.  Here it runs in a worker process that owns the cars.  The game keeps a Car "proxy" for every one of them
in sim.traffic.cars, so every reader (renderer, night lights, sound, peds, collisions, HUD...) works unchanged.

Every frame, at the point where Traffic.update used to run:
  1. the game sees what it changed itself since the last frame (cars removed: crashed, blown up, jacked; cars added:
     spawned on the game side),
  2. takes the worker's answer to the previous frame and copies it into the proxies,
  3. sends this frame's inputs (dt, focus, bodies, people on foot, signals, level crossings, clock) and goes on.
The worker computes while the game does pedestrians, rendering and the rest of the frame, so the cars it shows are one
frame (about 16 ms) behind the inputs, which nobody can see.

Anything the worker cannot do (it fails to start, raises, or dies) puts the cars back into the game process: the proxies
are ordinary Car objects with the full state, so Traffic.update simply takes over.
SK242_TRAFFIC_PROC=0 turns it off.

With several fast cores the cars are sharded over n workers (SK242_WORKERS=n; default two on eight or more logical CPUs, otherwise one): vertical
strips of the map (shards.py), borders following the cars so each worker owns about N/n of them.  A car that crosses a border is
handed to the next worker (the game moves its full state: kill at the old one, add at the new one, in the same frame).  Cars within
shards.MARGIN of a border are also sent to the neighbour as read-only ghosts (Traffic.ghosts): they are seen by following, junction claims
and queues there but never stepped or counted.  A new car is only spawned by the worker whose strip it lies in (Traffic.owns), and
each worker's target is the share of the spawn ring its strip covers."""
import gc
import operator
import pickle
import os
import math
import random
import queue
import sys
import threading
import time
import traceback

import actors
from frame_native import install
import critterproc
import fleetproc
import garbage
import numpy as np
import shards

ON = os.environ.get("SK242_TRAFFIC_PROC", "1") != "0"
PEDS_ON = os.environ.get("SK242_PED_PROC", "1") != "0"      # walkers far from the player run in the workers too
PED_OUT2, PED_BACK2 = 30.0 ** 2, 22.0 ** 2                  # beyond 30 m of the player a walker moves out, within 22 m it comes back
SYNC = tuple(s for s in actors.Car.__slots__ if s not in ("blk", "uid"))      # blk points at another object: worker-side only
POSITION = (SYNC.index("x"), SYNC.index("y"))
VEL = SYNC.index("v")
MAX_CATCHUP = 0.1
REPLY_TIMEOUT = 5.0
DISPATCH_MIN_S = 0.033                                       # decoupled AI dispatch (~30 Hz max); cars & remote peds coast smoothly at 60-120+ Hz between ticks


GLIDE_TAU = 0.09                 # s: a worker correction is blended into the drawn pose over about this long, never snapped


def _arc(x, y, h, v, w, t):
    """Pose after t seconds at speed v and turn rate w (a constant-turn arc, exact for w = 0)."""
    if abs(w) < 1e-4:
        return x + math.cos(h) * v * t, y + math.sin(h) * v * t, h
    h2 = h + w * t
    r = v / w
    return x + r * (math.sin(h2) - math.sin(h)), y - r * (math.cos(h2) - math.cos(h)), h2


def _glide(cars, dr, t, frame_dt):
    """Between worker ticks: move each drawn car along its arc and blend in part of its remaining correction."""
    k = 1.0 - math.exp(-frame_dt / GLIDE_TAU)
    for c in cars:
        cv = -2.2 if c.rev > 0 else c.v
        st = dr.get(c.uid)
        w = st[0] if st is not None else 0.0
        if cv or w:
            c.x, c.y, c.h = _arc(c.x, c.y, c.h, cv, w if cv else 0.0, t)
        if st is not None and (st[1] or st[2] or st[3]):
            c.x += st[1] * k
            c.y += st[2] * k
            c.h += st[3] * k
            st[1] *= 1.0 - k
            st[2] *= 1.0 - k
            st[3] *= 1.0 - k
        if st is not None and len(st) > 4:
            _ease_z(c, st, k)


def _ease_z(c, st, k):
    """Height, pitch and roll ease towards the worker's latest values instead of stepping at the tick rate."""
    gz, pitch, roll = st[4], st[5], st[6]
    if gz is not None and c.gz is not None:
        c.gz += (gz - c.gz) * k
    else:
        c.gz = gz
    c.pitch += (pitch - c.pitch) * k
    c.roll += (roll - c.roll) * k


def _settle(st, c, old_z, frame_dt):
    gz0, p0, r0 = old_z
    st[4:] = [c.gz, c.pitch, c.roll]
    if gz0 is None or c.gz is None or abs(c.gz - gz0) > 1.5:
        return                                                          # onto a bridge deck or down from one: no slow slide through it
    c.gz, c.pitch, c.roll = gz0, p0, r0
    _ease_z(c, st, 1.0 - math.exp(-frame_dt / GLIDE_TAU))


def _reckon(dr, u, c, prev_auth, step_dt, lag, old_x, old_y, old_h, frame_dt):
    """A worker answer arrived: c holds the worker's pose for a moment `lag` ago.  Work out the turn rate, where the car
    should be drawn now, and keep the drawn car moving on from where it was drawn last frame with the difference
    as a correction blended in over GLIDE_TAU (dead reckoning with error smoothing, as networked games draw remote cars)."""
    w = 0.0
    if prev_auth is not None and step_dt > 1e-3:
        w = max(-1.6, min(1.6, math.remainder(c.h - prev_auth[2], math.tau) / step_dt))
    cv = -2.2 if c.rev > 0 else c.v
    tx, ty, th = _arc(c.x, c.y, c.h, cv, w if cv else 0.0, lag)              # the worker's pose brought up to now
    st = dr.get(u)
    w_old = st[0] if st is not None else w
    px, py, ph = _arc(old_x, old_y, old_h, cv, w_old if cv else 0.0, frame_dt)   # where the drawn car goes on its own
    ex, ey, eh = tx - px, ty - py, math.remainder(th - ph, math.tau)
    if ex * ex + ey * ey > 9.0 or abs(eh) > 0.9:
        dr[u] = [w, 0.0, 0.0, 0.0]                                     # a real jump (teleport, respawn, reversing start): snap
        c.x, c.y, c.h = tx, ty, th
        return
    k = 1.0 - math.exp(-frame_dt / GLIDE_TAU)
    c.x, c.y, c.h = px + ex * k, py + ey * k, ph + eh * k
    dr[u] = [w, ex * (1.0 - k), ey * (1.0 - k), eh * (1.0 - k)]


def worker_count():
    try:
        n = int(os.environ.get("SK242_WORKERS", ""))
    except ValueError:
        cpus = os.cpu_count() or 1
        n = 2 if cpus >= 8 else 1
    return max(1, min(8, n))


# ------------------------------------------------------------------------------------------------ worker side
class _Clock:
    SECONDS_PER_HOUR = 55.0

    def __init__(self):
        self.hour, self.speed = 12.0, 1.0


class _Trains:
    def __init__(self, by_edge):
        self.by_edge, self.closed = by_edge, set()

    def stop_at(self, ei, d, s, L):
        for es in self.by_edge.get(ei, ()):
            if (ei, es) in self.closed:
                ahead = (es if d == 1 else L - es) - s
                if -1.0 < ahead < 60.0:
                    return ahead - 5.0
        return None


class _Peds:
    def __init__(self):
        self.list = []


class _Sim:
    """The few things of actors.Sim that Traffic and Stations read."""

    def __init__(self, world, seed):
        import trains
        self.w = world
        self.rng = random.Random(seed)
        self.clock = _Clock()
        self.aggro = 1
        self.trains = _Trains(trains.Trains(world).by_edge)
        self.peds = _Peds()
        self.fx = self.fy = 0.0
        self.crowd_q = self.speech_freq = 1.0
        self.lang = 1
        self.lights = None
        self.view_rect = None              # the camera's ground rectangle (actors._lod_far: off-screen cars step less often)
        self.traffic = None

    def focus(self):
        return self.fx, self.fy, 0.0, 0.0


def _no_ev(*_a, **_k):
    pass


_state = operator.attrgetter(*SYNC)                           # c -> tuple of the synced fields, at C speed


_SETTERS = tuple(getattr(actors.Car, s).__set__ for s in SYNC)


def _set(c, vals):
    for fn, v in zip(_SETTERS, vals):
        fn(c, v)


def _assign1(edges, x):
    """Pure-Python scalar shard index (avoids NumPy array creation per car/ped)."""
    i = 0
    for e in edges:
        if x < e:
            return i
        i += 1
    return i


def _ser(v, depth=0):
    """JSON-friendly copy of anything the AI keeps (live debug inspector)."""
    if isinstance(v, float):
        return round(v, 3)
    if v is None or isinstance(v, (bool, int, str)):
        return v
    if isinstance(v, actors.Car):
        return f"car#{getattr(v, 'uid', None)}"
    if depth > 3:
        return repr(v)[:60]
    if isinstance(v, dict):
        return {str(k if not isinstance(k, actors.Car) else _ser(k)): _ser(x, depth + 1) for k, x in list(v.items())[:60]}
    if isinstance(v, (list, tuple, set, frozenset)):
        return [_ser(x, depth + 1) for x in list(v)[:60]]
    if hasattr(v, "x") and hasattr(v, "y"):
        return {"type": type(v).__name__, "x": round(v.x, 2), "y": round(v.y, 2), "kind": getattr(v, "kind", None)}
    return repr(v)[:60]


CAR_AI = ("e", "d", "s", "v", "lane", "lidx", "stuck", "braking", "rev", "cool", "man", "shift", "avoid", "yld", "turn", "arr", "nxt", "nx2",
          "lcd", "creep", "goal", "rerouted", "turnaround", "stn", "dwell", "ghost")


def _inspect(tr, by_uid, req):
    """What only the AI process knows about the cars round (cx, cy): who stands in front of each one and why it waits
    (the game side adds the signals, the people and the cones).  The live debug inspector asks for this while the game is paused."""
    cx, cy, r2 = req["cx"], req["cy"], req["radius"] ** 2
    near = [c for c in tr.cars if (c.x - cx) ** 2 + (c.y - cy) ** 2 <= r2]
    out = {"cars": {}, "tick": tr._tick, "t": round(tr.t, 2)}
    nodes, edges = set(), set()
    for c in near:
        d = {k: _ser(getattr(c, k, None)) for k in CAR_AI}
        d.update(x=round(c.x, 2), y=round(c.y, 2), kind=c.kind)
        if tr.audit_stops is not None:
            d["stop_reason"] = tr.audit_stops.get(c)
        d["blk"] = _ser(c.blk)
        d["narrow_wait"] = c in tr.narrow_wait
        d["exit_claims"] = _ser(tr.exit_claims.get(c))
        out["cars"][f"car#{c.uid}"] = d
        edges.add(c.e)
        e = tr.w.edges[c.e]
        nodes.update((e["a"], e["b"]))
    out["junctions"] = {str(n): {"jam_min": _ser(tr.jam.get(n)), "clogged": n in tr.clogged,
                                 "approach": _ser(list(tr.appr.get(n, ())))}
                        for n in nodes}
    out["queue"] = {str(k): _ser(v) for k, v in tr.queue.items() if k[0] in edges}
    out["passing"] = {str(k): _ser(v) for k, v in tr.passing.items() if k in edges}
    out["blocked_exits"] = _ser(list(tr._blocked_exits))
    return out


def _serve(conn, path, seed, gsites=None, wi=0, nw=1):
    try:
        # Traffic has a 33 ms reply deadline. Use the game's performance
        # cores and QoS. Only the window thread gets the extra priority boost.
        import cpusched
        cpusched.game()
        import world as world_mod
        import stations
        gc.disable()                                      # none while the world loads
        w = world_mod.World(path, lean=True)              # the road graph and ground heights only: less memory
        from pathlib import Path
        import yardground
        yardground.install(w, yardground.read(Path(path) / "start_yardtiles.pkl", {}))
        import traffic_tuning
        traffic_tuning.startup(w, lambda _s: None)         # the same traffic lab tuning as the game
        sim = _Sim(w, seed)
        tr = actors.Traffic(w, sim.rng, 0)
        if os.environ.get("SK242_TRAFFIC_DIAG") == "1":
            tr.audit_stops = {}
        tr.sim = sim
        sim.traffic = tr
        tr.signals = traffic_tuning.signals_for(w)
        tr.stn = stations.Stations(sim, extra=gsites)
        sim.lights = tr.signals
        import junctiongate
        junctiongate._index(sim)  # before the first bus or emergency vehicle needs it
        pd = actors.Peds(w, sim.rng, 0)                        # walkers handed over by the game (never spawns: target 0)
        pd.sim = sim
        pd_by, psent = {}, {}
        fl = fleetproc.WorkerFleet(sim)                        # buses handed over by the game (fleetproc.py)
        crit = critterproc.WorkerCritters(w)                   # birds handed over by the game (critterproc.py)
        # Build the static turn restrictions before the frame reply deadline starts.
        from driving import _slip_bypasses
        w._slip_bypasses = _slip_bypasses(w)
        if w.hgt is not None:
            w._hedge_mask()
        w._kerb_grid()
        w.warm_near(*w.spawn[:2], 320.0)
        if fleetproc.ON:                                  # trees, lamps and posts for the buses it may drive (fleetproc.py)
            w.ensure_points()
            w.drop_signs_on_asphalt()
        gc.enable()
        gc.collect()
        gc.freeze()                                       # as the game does (main.py): a full collection of the world's objects stalled a tick for 0.2-1 s
        gc.set_threshold(50000, 10, 10)
        conn.send(("ready", os.getpid()))
        if w._hedge is not None and not w.road_surface_tiles:
            threading.Thread(target=w._hgrid.warm, args=(*w.spawn[:2], threading.Event()), daemon=True).start()
    except Exception:  # noqa: BLE001
        conn.send(("err", traceback.format_exc()))
        return
    by_uid = {}
    sent = {}                                                     # uid -> the state last sent: only changes go over
    uid_next = 1 + 2 * wi                                         # worker uids are odd, the game's even; worker wi: 2k+1 with k = wi mod nw
    ghost_objs, gset = {}, set()                                  # neighbour shards' cars (read-only copies)
    bodies, static_bodies, peds = {}, {}, {}
    trace_steps = os.environ.get("SK242_BENCH_STEPS") == "1"
    while True:
        try:
            msg = conn.recv()
        except (EOFError, OSError):
            return
        if msg is None:
            return
        try:
            if "b" in msg:                                          # the part every worker gets, pickled once by the game
                msg.update(pickle.loads(msg.pop("b")))
            if "inspect" in msg:                                  # live debug inspector (liveinspect.py): a question, not a frame
                conn.send(("insp", _inspect(tr, by_uid, msg["inspect"])))
                continue
            t0 = time.perf_counter()
            if trace_steps:
                cpu0 = time.thread_time()
            kills, adds, pokes = msg["kill"], msg["add"], msg["poke"]
            if gset:
                tr.cars = [c for c in tr.cars if c not in gset]
                gset.clear()
            for u, vals in adds:
                c = actors.Car.__new__(actors.Car)
                _set(c, vals)
                c.uid, c.blk = u, None
                by_uid[u] = c
                tr.cars.append(c)
                if u & 1 and (u >> 1) % nw == wi and u >= uid_next:      # a restarted worker (F7) is handed cars that already carry its numbers
                    uid_next = u + 2 * nw
            if kills:  # (after the adds: a car handed on in the frame it was added is in both)
                tr.cars = [c for c in tr.cars if c.uid not in kills]
                for u in kills:
                    by_uid.pop(u, None)
                    sent.pop(u, None)
            pokes_u = {u for u, _k, _v in pokes}
            for u, k, v in pokes:
                c = by_uid.get(u)
                if c is not None:
                    setattr(c, k, v)
            if msg.get("pk"):
                gone_ = set(msg["pk"])
                for pid in gone_:
                    pd_by.pop(pid, None)
                    psent.pop(pid, None)
                pd.list = [q for q in pd.list if q.pid not in gone_]
            for pid, st in msg.get("pa", ()):
                q = actors.Ped.__new__(actors.Ped)
                q.__dict__.update(st)
                q.remote = False
                pd_by[pid] = q
                psent[pid] = None
                pd.list.append(q)
            if "flines" in msg:
                fl.lines(msg["flines"])
            if "fbrk" in msg:
                fl.broken(msg["fbrk"])
            if "crset" in msg:
                crit.setup(msg["crset"])
            for fid in msg.get("fk", ()):
                fl.kill(fid)
            for fid, kind, ref, rec, bod in msg.get("fa", ()):
                fl.add(fid, kind, ref, rec, bod)
            for fid, game, kin, live in msg.get("fu", ()):
                fl.update(fid, game, kin, live)
            tr.target = msg["target"]
            tr.travel = msg.get("travel")
            lo, hi = msg["own"]
            tr.owns = None if lo == -math.inf and hi == math.inf else (lambda x, lo=lo, hi=hi: lo <= x < hi)
            live_g = set()
            for u, vals in msg["ghosts"]:
                if u in by_uid:
                    continue
                g = ghost_objs.get(u)
                if g is None:
                    g = ghost_objs[u] = actors.Car.__new__(actors.Car)
                _set(g, vals)
                g.uid, g.blk = u, None
                tr.cars.append(g)
                gset.add(g)
                live_g.add(u)
            for u in [u for u in ghost_objs if u not in live_g]:
                del ghost_objs[u]
            tr.ghosts = gset
            for u, _ in (*adds, *msg["ghosts"]):
                obj = by_uid.get(u) or ghost_objs.get(u)
                if obj is None:
                    continue
                if obj.claim:
                    tr.exit_claims[obj] = (*obj.claim[:3], tr.t + obj.claim[3])
                else:
                    tr.exit_claims.pop(obj, None)
                obj.blk = by_uid.get(obj.blocker_uid) or ghost_objs.get(obj.blocker_uid)
            sim.aggro = msg["aggro"]
            sim.clock.hour, sim.clock.speed = msg["hour"], msg["cspeed"]
            sim.trains.closed = msg["closed"]
            sim.fx, sim.fy = msg["fx"], msg["fy"]
            sim.view_rect = msg.get("view")
            tr.signals.t, tr.signals.pre = msg["sig_t"], msg["sig_pre"]
            if "bs_del" in msg:
                for bid in msg["bs_del"]:
                    static_bodies.pop(bid, None)
            if "bs_add" in msg:
                for bid, (x, y, h, vx, vy, kind, trh, air, service, out, az, wheel, tra, exploded, player, driven, fid) in msg["bs_add"]:
                    sb = static_bodies.get(bid)
                    if sb is None:
                        sb = static_bodies[bid] = actors.Body(0.0, 0.0, 0.0)
                    sb.x, sb.y, sb.h, sb.vx, sb.vy, sb.kind, sb.trh, sb.air, sb.service, sb.out = x, y, h, vx, vy, kind, trh, air, service, out
                    sb.az = az
                    sb.wheel, sb.tra, sb.exploded, sb.player_car = wheel, tra, exploded, player
                    sb.ctl = True if driven else None
            bl, obst = [], []
            for k, (x, y, h, vx, vy, kind, trh, air, service, out, az, wheel, tra, exploded, player, driven, fid) in enumerate(msg["bodies"]):
                b = bodies.get(k)
                if b is None:
                    b = bodies[k] = actors.Body(0.0, 0.0, 0.0)             # a whole Body (the walkers read many of its fields)
                b.x, b.y, b.h, b.vx, b.vy, b.kind, b.trh, b.air, b.service, b.out = x, y, h, vx, vy, kind, trh, air, service, out
                b.az = az
                b.wheel, b.tra, b.exploded, b.player_car = wheel, tra, exploded, player
                b.ctl = True if driven else None
                own = fl.by.get(fid) if fid is not None else None
                bl.append(own.body if own is not None else b)      # a bus driven here: the cars see where it is now
                obst.append((b, fid))
            if static_bodies:
                for sb in static_bodies.values():
                    bl.append(sb)
                    obst.append((sb, None))
            pl = []
            for k, (pid, x, y, vx, vy, mode, gz, arch) in enumerate(msg["peds"]):
                if pid in pd_by:
                    continue
                p = peds.get(k)
                if p is None:
                    p = peds[k] = actors.Ped.__new__(actors.Ped)
                p.x, p.y, p.vx, p.vy, p.mode, p.gz, p.arch = x, y, vx, vy, mode, gz, arch
                p.pid, p.remote = pid, True
                pl.append(p)
            pd.neighbors = pl
            wk = None
            if msg["walker"] is not None:
                wk = actors.Walker.__new__(actors.Walker)
                wk.x, wk.y, wk.vx, wk.vy, wk.health, wk.az = msg["walker"]
            fst, fev = fl.step(msg["dt"], msg["fx"], msg["fy"], obst, pl + pd.list if pd.list else pl, wk)
            tr.update(msg["dt"], msg["fx"], msg["fy"], bl, pl + pd.list if pd.list else pl, wk)
            crr = crit.step(msg["dt"], msg.get("cr"))
            t_a = time.perf_counter()
            if pd.list:
                pd.update(msg["dt"], msg["fx"], msg["fy"], bl, _no_ev)
            t_b = time.perf_counter()
            live_p = {q.pid for q in pd.list}
            pgone = [pid for pid in pd_by if pid not in live_p]
            for pid in pgone:
                del pd_by[pid]
                psent.pop(pid, None)
            pst = []
            for q in pd.list:
                old = psent.get(q.pid)
                if old is None:
                    d = q.__dict__
                    snap = {k: (list(v) if type(v) is list else v) for k, v in d.items() if k != "remote"}
                    psent[q.pid] = snap
                    pst.append((q.pid, dict(snap)))
                elif (q.mode == old.get("mode") and q.hp == old.get("hp") and q.pose == old.get("pose") and q.vault_path is None and old.get("vault_path") is None
                      and q.walk_route == old.get("walk_route") and q.traffic_target == old.get("traffic_target")
                      and q.traffic_wait == old.get("traffic_wait") and getattr(q, "signal_wait", False) == old.get("signal_wait", False)):
                    # Fast tuple path for steady walking pedestrians (avoids dict allocation & string keys)
                    qx, qy, qh, qvx, qvy, qa, qgz = q.x, q.y, q.h, q.vx, q.vy, q.anim, q.gz
                    qe, qd, qs, qside, qtr = q.e, q.d, q.s, q.side, q.traffic_run
                    if (qx != old.get("x") or qy != old.get("y") or qa != old.get("anim") or qh != old.get("h")
                            or qvx != old.get("vx") or qvy != old.get("vy") or qtr != old.get("traffic_run")):
                        old["x"], old["y"], old["h"], old["vx"], old["vy"], old["anim"], old["gz"] = qx, qy, qh, qvx, qvy, qa, qgz
                        old["e"], old["d"], old["s"], old["side"], old["traffic_run"] = qe, qd, qs, qside, qtr
                        pst.append((q.pid, (qx, qy, qh, qvx, qvy, qa, qgz, qe, qd, qs, qside, qtr)))
                else:
                    d = q.__dict__
                    diff = {k: (list(v) if type(v) is list else v) for k, v in d.items() if k != "remote" and (k not in old or old[k] != v)}
                    if diff:
                        old.update(diff)
                        pst.append((q.pid, diff))
            for c in tr.cars:
                if c in gset:
                    continue
                if getattr(c, "uid", None) is None:
                    c.uid = uid_next
                    uid_next += 2 * nw
                    by_uid[c.uid] = c
            if len(by_uid) > len(tr.cars) + 64:                   # despawned cars: forget them
                live = {c.uid for c in tr.cars if c not in gset}
                for u in [u for u in by_uid if u not in live]:
                    del by_uid[u]
                    sent.pop(u, None)
            shop = []
            for j in tr.stn.shoppers:                             # drivers who got out at a petrol station (Stations._shop)
                shop.append((j["car"].uid, j["ped"], {k: v for k, v in j.items() if k not in ("car", "ped")}))
            tr.stn.shoppers = []
            sim.peds.list.clear()
            out = []
            owned_queue = {}
            for c in tr.cars:
                if c in gset:
                    continue
                if c.v < 0.5:
                    key = c.e, c.d
                    owned_queue[key] = owned_queue.get(key, 0) + 1
                claim = tr.exit_claims.get(c)
                c.claim = (*claim[:3], claim[3] - tr.t) if claim else None
                c.blocker_uid = c.blk.uid if isinstance(c.blk, actors.Car) else None
                st, old = _state(c), sent.get(c.uid)
                if old is None or c.uid in pokes_u:
                    out.append((c.uid, st))
                else:
                    changes = [(i, v) for i, (v, o) in enumerate(zip(st, old)) if v is not o and v != o]
                    # Resync a car that did not move this tick only when its velocity changed (the game extrapolated the old one).  A car the AI
                    # skipped (off screen: one step in three) keeps its speed: resyncing it dragged the game's coasting copy back every tick.
                    if st[VEL] != old[VEL]:
                        changes.extend((i, st[i]) for i in POSITION if st[i] == old[i])
                    out.append((c.uid, changes))
                sent[c.uid] = st
            if os.environ.get("SK242_WTIME"):
                print(f"[w{wi}] traffic {(t_a - t0) * 1000:.1f} peds {(t_b - t_a) * 1000:.1f} rest {(time.perf_counter() - t_b) * 1000:.1f} n={len(pd.list)} uniq={len({q.pid for q in pd.list})} by={len(pd_by)} pa={len(msg.get('pa', ()))} pk={len(msg.get('pk', ()))}", flush=True)
            reply = ("ok", out, tr.signals.pre, shop, tr.despawned, owned_queue,
                     (time.perf_counter() - t0) * 1000.0, pst, pgone, fst, fev, crr)
            if trace_steps:
                reply += ({"pid": os.getpid(), "elapsed_ms": reply[6],
                           "cpu_ms": (time.thread_time() - cpu0) * 1000, "started": t0},)
            conn.send(reply)
        except Exception:  # noqa: BLE001
            conn.send(("err", traceback.format_exc()))
            return


# ------------------------------------------------------------------------------------------------ game side
_STOP = object()


class _W:
    """The game's end of one worker process."""

    def __init__(self, conn, proc):
        self.conn, self.proc = conn, proc
        self.tx = queue.Queue()             # frame messages: written to the pipe by a thread, so a worker that is slow to wake never blocks the frame
        self.tx_err = None
        threading.Thread(target=self._pump, daemon=True, name="sk242-traffic-tx").start()
        self.stash = None                   # complete frame reply, decoded by the pipe thread
        self.pokes = []
        self.ms = 0.0


    def _pump(self):
        trace_steps = os.environ.get("SK242_BENCH_STEPS") == "1"
        if trace_steps:
            from collections import deque
            self.bench_times = deque(maxlen=2)
        while True:
            msg = self.tx.get()
            try:
                if self.tx_err is None:
                    self.conn.send(None if msg is _STOP else msg)
                    if msg is not _STOP:
                        # poll() can be true with only part of a large message
                        # available. Receive and decode it away from the frame.
                        reply = self.conn.recv()
                        if trace_steps and reply[0] == "ok":
                            sample = reply[-1]
                            sample["received"] = time.perf_counter()
                            self.bench_times.append(sample)
                            reply = reply[:-1]
                        self.stash = reply
            except Exception as e:  # noqa: BLE001
                self.tx_err = e
            finally:
                self.tx.task_done()
            if msg is _STOP:
                return


# Sample the spawn annulus uniformly in angle for each of the four radii.
# Sharding uses only X. Rotate the angular phase, never the radius.
_SPAWN_X = np.concatenate([r*np.cos(np.arange(48)*(math.tau/48)+.7*i)
                           for i,r in enumerate((190,240,290,340))])


class TrafficProc:
    def __init__(self, sim, world, report=print, n=None):
        import multiprocessing as mp
        self.sim, self.tr = sim, sim.traffic
        self.report = report
        self.n = n or worker_count()
        self.sh = shards.Shards(self.n)
        self.by_uid = {}
        self.owner = {}                     # uid -> index of the worker that owns the car
        self.uid_next = 2
        self.published = set()
        self.pokes = []
        self.pending = False
        self.ok = False
        self.ms = 0.0                       # the slowest worker's own time for the last frame (ms)
        self.wait_ms = 0.0                  # how long the game waited for them in the last frame
        self.dt_acc = 0.0                   # frame time the workers have not heard of yet (they were still busy)
        self.sent_at = 0.0
        self.reply_interval = self.wait_g = 0.0
        self.frame_i = 0
        self.report_t = 0.0
        self.handoffs = 0
        self.authoritative = {}
        self.dr = {}                 # uid -> [turn rate, x, y, heading error still to blend in]: dead reckoning between worker ticks
        self.sent_dt = 0.0
        self.pown, self.pproxy, self.psync = {}, {}, {}      # walkers in the workers: pid -> worker, pid -> the game's Ped, pid -> (mode, hp, x, y) last seen
        self.padds = [[] for _ in range(self.n)]
        self.pkills = [[] for _ in range(self.n)]
        self.shares = [1.0 / self.n] * self.n
        self.world_path = world.path
        self.sites = [garbage.site_for_worker(g) for g in (getattr(world, 'garbage_sites', None) or ())]
        self.fails = []                     # when the workers died (monotonic seconds): restarts are rationed
        self.respawn_at = None              # when to start new workers after a failure (None: not planned / given up)
        self.starting = False               # new workers are loading their world; traffic runs in this process meanwhile
        self.fleet = fleetproc.GameFleet(self.n)    # buses driven in the workers
        self.crit = critterproc.GameCritters()      # birds simulated in worker 0
        self._static_bodies = {}
        self.ws = []
        self._spawn()

    def _spawn(self):
        """Start the worker processes (the worlds load in them meanwhile; wait_ready / _recover collect the 'ready')."""
        import multiprocessing as mp
        ctx = mp.get_context("spawn")
        main = sys.modules.get("__main__")
        mf = getattr(main, "__file__", None)
        self.ws = []
        try:
            if mf is not None:
                del main.__file__                              # the spawned worker must not re-run main.py (it opens a window)
            for wi in range(self.n):
                conn, child = ctx.Pipe()
                proc = ctx.Process(target=_serve, args=(child, self.world_path, random.randrange(1 << 30), self.sites, wi, self.n), daemon=True,
                                   name=f"sk242-traffic-{wi}")
                proc.start()
                child.close()
                self.ws.append(_W(conn, proc))
        finally:
            if mf is not None:
                main.__file__ = mf

    @property
    def conn(self):
        return self.ws[0].conn

    def wait_ready(self, timeout=120.0, draw=None):
        """Wait for the workers' worlds while continuing to draw the loading screen."""
        deadline = time.perf_counter() + timeout
        pids = []
        try:
            for w in self.ws:
                while not w.conn.poll(min(0.01, max(0.0, deadline - time.perf_counter()))):
                    if time.perf_counter() >= deadline:
                        self._fail("startup timed out")
                        return False
                    if draw is not None:
                        draw()
                r = w.conn.recv()
                if r[0] != "ready":
                    self._fail(r[1])
                    return False
                pids.append(r[1])
        except (EOFError, OSError) as e:
            self._fail(f"worker exited during startup: {e!r}")
            return False
        self.ok = True
        self.report(f"[traffic] AI traffic runs in {self.n} worker process(es) (pid {', '.join(map(str, pids))})")
        return True

    def ready_later(self):
        """Do not wait for the workers: step() takes them over as soon as their worlds are loaded (as after a restart), and the traffic
        runs in this process until then."""
        self.starting, self.start_t = True, time.monotonic()

    def _recover(self):
        """After a failure: start new workers once their time has come, take their 'ready' without ever blocking a frame, then hand
        them every car again (step() sees the cars it does not know and adds them)."""
        now = time.monotonic()
        if not self.starting:
            if self.respawn_at is None or now < self.respawn_at:
                return
            try:
                self._spawn()
            except Exception as e:  # noqa: BLE001
                self._fail(f"restart failed: {e!r}")
                return
            self.starting, self.start_t = True, now
            return
        try:
            if not all(w.conn.poll() for w in self.ws):
                if now - self.start_t > 120.0:
                    self._fail("restart timed out")
                return
            for w in self.ws:
                r = w.conn.recv()
                if r[0] != "ready":
                    self._fail(f"restart: {r[1]}")
                    return
        except (EOFError, OSError) as e:
            self._fail(f"worker exited during restart: {e!r}")
            return
        self.by_uid.clear()
        self.owner.clear()
        self.published = set()
        self.pokes = []
        self.pending = False
        self.dt_acc = 0.0
        self.frame_i = 0
        self.sh = shards.Shards(self.n)
        self.padds = [[] for _ in range(self.n)]
        self.pkills = [[] for _ in range(self.n)]
        self.authoritative.clear()
        self.dr.clear()
        self.pown.clear()
        self.pproxy.clear()
        self.psync.clear()
        self.shares = [1.0 / self.n] * self.n
        self.fleet.reset()
        self.crit.reset(self.sim)
        self._static_bodies.clear()
        self.starting = False
        self.ok = True
        self.report(f"[traffic] new AI traffic worker(s) running again ({len(self.fails)} failure(s) in the last {self.RESTART_WINDOW:.0f} s)")

    def stop(self):
        self.respawn_at = None
        self.starting = False
        self.ok = False
        for w in self.ws:
            try:
                w.tx.put(_STOP)
            except Exception:  # noqa: BLE001
                pass
        for w in self.ws:
            try:
                w.proc.join(0.5)
                if w.proc.is_alive():
                    w.proc.kill()
            except Exception:  # noqa: BLE001
                pass
            w.conn.close()

    def inspect(self, req):
        """Ask the workers what they know about the cars round req["cx"], req["cy"] (live debug inspector, game paused).  -> dict or None."""
        if not self.ok:
            return None
        out = None
        try:
            for w in self.ws:
                w.tx.join()                                  # the pipe thread owns the pending frame reply
                if w.tx_err is not None:
                    raise OSError(str(w.tx_err))
                w.conn.send({"inspect": req})
                r = w.conn.recv()
                if r[0] != "insp":
                    return None
                if out is None:
                    out = r[1]
                else:
                    out["cars"].update(r[1]["cars"])
                    out["junctions"].update(r[1]["junctions"])
                    out["queue"].update(r[1]["queue"])
                    out["passing"].update(r[1]["passing"])
        except (EOFError, OSError) as e:
            self._fail(f"inspect failed: {e!r}")
            return None
        return out

    def poke(self, c, field, value):
        """The game changed one field of a traffic car (the worker owns the state): pass it on."""
        setattr(c, field, value)
        u = getattr(c, "uid", None)
        if self.ok and u is not None:
            self.pokes.append((u, field, value))

    RESTARTS, RESTART_WINDOW = 6, 600.0

    def _fail(self, why):
        was_ok = self.ok or self.starting
        self.ok = False
        self.starting = False
        now = time.monotonic()
        self.fails = [t for t in self.fails if now - t < self.RESTART_WINDOW] + [now]
        if len(self.fails) <= self.RESTARTS:
            self.respawn_at = now + min(8.0, 1.0 * 2 ** (len(self.fails) - 1))
            self.report(f"[traffic] worker lost ({why}); traffic runs in this process while a new worker starts in {self.respawn_at - now:.0f} s")
        else:
            self.respawn_at = None
            self.report(f"[traffic] falling back to in-process traffic for good: {why} ({len(self.fails)} failures in {self.RESTART_WINDOW:.0f} s)")
        for p in self.pproxy.values():
            p.remote = False
        self.fleet.reset()
        self.crit.reset(self.sim)
        self.authoritative.clear()
        self.dr.clear()
        self.pown.clear()
        self.pproxy.clear()
        for w in self.ws:
            w.tx.put(_STOP)
            try:
                w.conn.close()
            except OSError:
                pass
            try:
                w.proc.kill()
            except OSError:
                pass

    def _owner_of(self, xs):
        return self.sh.assign(xs)

    def _update_shares(self, fx, fy):
        """Each worker's share of the spawn ring (170..380 m round the focus): it spawns that part of the target."""
        if self.n == 1:
            return
        xs = fx + _SPAWN_X
        cnt = np.bincount(self.sh.assign(xs), minlength=self.n).astype(float)
        self.shares = list(cnt / cnt.sum())

    def _drop(self, pid):
        self.pown.pop(pid, None)
        self.pproxy.pop(pid, None)
        self.psync.pop(pid, None)

    def _home(self, p):
        """The game takes the walker back (it fights, boards a bus, is near the player...): the worker forgets it."""
        pid = p.pid
        p.remote = False
        wi = self.pown.get(pid)
        if wi is not None:
            self.pkills[wi].append(pid)
        self._drop(pid)

    def peds_post(self, fx, fy):
        """After Peds.update: walkers beyond PED_OUT2 of the player go to the workers (Ped.remote); they come home when anything on this
        side touches them (mode, hp or place changed), a fast vehicle comes near, or the player does."""
        if not self.ok or not PEDS_ON:
            return
        self._pp_tick = (getattr(self, "_pp_tick", 0) + 1) & 3
        if self._pp_tick != 0 and self.pending:
            return
        sim = self.sim
        peds = sim.peds
        bodies = getattr(sim, "bodies", ())
        fast = [(b.x, b.y) for b in bodies if b.speed > 2.2]
        hall = peds.hall
        mine, lst = [], peds.list
        present = set()
        edges = tuple(float(e) for e in self.sh.edges)
        psync = self.psync
        pown = self.pown
        pproxy = self.pproxy
        padds = self.padds
        has_gone = False
        for p in lst:
            if p.mode == "gone":
                has_gone = True
                continue
            px, py = p.x, p.y
            d2 = (px - fx) ** 2 + (py - fy) ** 2
            if p.remote:
                pid = p.pid
                present.add(pid)
                if (p.mode, p.hp, px, py) != psync.get(pid) or d2 < PED_BACK2 or (fast and any(
                        (px - bx) ** 2 + (py - by) ** 2 < 400.0 for bx, by in fast)):
                    self._home(p)
                else:
                    mine.append(p)
            elif (p.mode == "walk" and d2 > PED_OUT2 and p.foe is None and p.convo_tree is None and not p.encounter and p.pose is None
                  and p.vault_path is None and not p.work_role and not (hall is not None and hall(px, py))
                  and not (fast and any((px - bx) ** 2 + (py - by) ** 2 < 900.0 for bx, by in fast))):
                wi = _assign1(edges, px)
                p.remote = True
                pown[p.pid], pproxy[p.pid] = wi, p
                psync[p.pid] = (p.mode, p.hp, px, py)
                padds[wi].append((p.pid, dict(p.__dict__)))
                present.add(p.pid)
                mine.append(p)
        if has_gone:
            peds.list = [p for p in lst if p.mode != "gone"]
        for pid in [u for u in pown if u not in present]:       # the game removed it (hospital, hall, far cull): the worker forgets it
            wi = pown.pop(pid)
            self.pkills[wi].append(pid)
            self._drop(pid)
        if self.n > 1 and mine and self.frame_i % 10 == 0:             # across a border: on to the next worker
            xs = np.fromiter((p.x for p in mine), float, len(mine))
            own = np.fromiter((pown[p.pid] for p in mine), np.int32, len(mine))
            for i in np.nonzero(self.sh.assign(xs, own) != own)[0].tolist():
                p, new = mine[i], _assign1(edges, mine[i].x)
                self.pkills[int(own[i])].append(p.pid)
                padds[new].append((p.pid, dict(p.__dict__)))
                pown[p.pid] = new

    def _snapshot(self, c):
        pose = self.authoritative.get(c.uid)
        if pose is None:
            return _state(c)
        state = list(_state(c))
        state[POSITION[0]], state[POSITION[1]], state[SYNC.index("h")] = pose
        return tuple(state)

    def _partition(self, cars, borders, kills, adds, ghosts):
        """One ordered pass assigns junctions and emits handoffs and read-only copies together."""
        import bisect
        tr = self.tr
        edges = (-math.inf, *borders, math.inf)
        counts = [0] * self.n
        margin = shards.MARGIN + tr.APPR
        hysteresis = shards.HYST
        network = tr.w.edges
        for c in cars:
            u, x = c.uid, c.x
            old = self.owner.get(u, 0)
            wi = old
            if not (edges[old] - hysteresis <= x < edges[old+1] + hysteresis):
                wi = bisect.bisect_left(borders, x)
            # Competing approaches use one graph anchor, even across short links.
            edge = network[c.e]
            node = None
            if c.claim:
                node = c.claim[1]
            elif edge["len"] - c.s <= tr.APPR:
                end = edge["b"] if c.d == 1 else edge["a"]
                if end in tr.junctions:
                    node = end
            if node is not None:
                root = tr.junction_complex.get(node, node)
                anchor = network[tr._node_edges[root][0]]
                ax = anchor["pts"][0 if anchor["a"] == root else -1][0]
                if abs(x - ax) <= tr.APPR:
                    wi = bisect.bisect_right(borders, ax)
            counts[wi] += 1
            state = None
            if wi != old:
                state = (u, self._snapshot(c))
                kills[old].add(u)
                adds[wi].append(state)
                self.owner[u] = wi
                self.handoffs += 1
            for other in range(self.n):
                if other != wi and edges[other]-margin <= x <= edges[other+1]+margin:
                    if state is None:
                        state = (u, self._snapshot(c))
                    ghosts[other].append(state)
        return counts

    def step(self, dt, fx, fy, bodies, peds, walker):
        """In place of Traffic.update.  -> False when the workers are gone (the caller runs Traffic.update itself)."""
        if not self.ok:
            self._recover()
            return False                                           # this frame's cars are stepped in this process
        tr, sim, ws, n = self.tr, self.sim, self.ws, self.n
        cur = tr.cars
        if self.pending:
            now_ = time.perf_counter()
            if now_ - self.sent_at < DISPATCH_MIN_S and self.dt_acc + dt < MAX_CATCHUP:
                ready = False
            else:
                for w in ws:
                    if w.tx_err is not None:
                        self._fail(f"frame transfer failed: {w.tx_err!r}")
                        return False
                ready = all(w.stash is not None for w in ws)
            if not ready:
                self.wait_g += min(dt, 0.1)                      # game time that passed while waiting: a stall of the whole game (pause, loading, a sleeping PC) is not the worker's fault
                if now_ - self.sent_at >= REPLY_TIMEOUT and self.wait_g >= REPLY_TIMEOUT:
                    self._fail(f"no response for {REPLY_TIMEOUT:g} seconds")
                    return False
                # Coast smoothly at full display framerate while workers compute the next ~30 Hz step.
                # Spread the same prediction distance over slow replies. Keep the
                # normal cadence at full speed. For cars, spend part of the
                # reply's lag compensation here instead of on the reply frame.
                pace = max(0.6, min(1.0, MAX_CATCHUP / max(self.reply_interval, self.wait_g, 0.001)))
                glide = min(dt * pace, max(0.0, MAX_CATCHUP + self.reserve - self.predicted))
                coast = min(glide, max(0.0, MAX_CATCHUP - self.predicted))
                self.predicted += glide
                self.dt_acc = min(MAX_CATCHUP, self.dt_acc + dt)
                self.wait_ms = 0.0
                # Even at the cap, finish easing corrections already received.
                _glide(cur, self.dr, glide, dt)
                if coast > 0.0:
                    self.fleet.coast(coast)
                    self.crit.coast(sim, coast)
                    if PEDS_ON and self.pproxy:
                        psync = self.psync
                        for pid, p in self.pproxy.items():
                            if p.remote:
                                pvx, pvy = p.vx, p.vy
                                if pvx or pvy:
                                    p.x += pvx * coast
                                    p.y += pvy * coast
                                    p.anim += math.hypot(pvx, pvy) * coast
                                    psync[pid] = (p.mode, p.hp, p.x, p.y)
                return True
        # Include scheduling and IPC delays. React quickly to overload, then
        # return gradually to normal speed as replies get faster.
        self.reply_interval = min(0.3, max(self.wait_g + dt, self.reply_interval * 0.9))
        prev_acc = self.dt_acc
        # The total horizon remains <= 120 ms of lag + 100 ms of coasting.
        # Reserve only time already included in this reply, never borrow
        # against a future message. This buffer grows only under overload.
        self.reserve = min(prev_acc, max(0.0, self.reply_interval - MAX_CATCHUP) * 0.5)
        frame_dt = dt
        dt, self.dt_acc = dt + self.dt_acc, 0.0
        step_dt, self.sent_dt = self.sent_dt, dt                 # the reply below answers the step sent last time
        if n > 1 and self.frame_i == 0:
            self.sh.edges = fx + np.linspace(-300.0, 300.0, n + 1)[1:-1]        # start round the player, before any car is given an owner
        live = set()
        adds = [[] for _ in ws]
        edges_t = tuple(float(e) for e in self.sh.edges)
        by_uid = self.by_uid
        owner = self.owner
        for c in cur:                                             # what the game itself changed since the last frame
            try:
                u = c.uid
            except AttributeError:
                u = None
            if u is None or u not in by_uid:
                if u is None:
                    u = c.uid = self.uid_next
                    self.uid_next += 2
                c.blk = None
                by_uid[u] = c
                wi = _assign1(edges_t, c.x)
                owner[u] = wi
                adds[wi].append((u, _state(c)))
            live.add(u)
        kills_all = self.published - live
        kills = [set() for _ in ws]
        for u in kills_all:
            self.by_uid.pop(u, None)
            self.authoritative.pop(u, None)
            self.dr.pop(u, None)
            wi = self.owner.pop(u, None)
            if wi is not None:
                kills[wi].add(u)
        if self.pending:                                          # the workers' answers to the last frame
            t0 = time.perf_counter()
            replies = []
            for w in ws:
                replies.append(w.stash)
                w.stash = None
            self.wait_ms = (time.perf_counter() - t0) * 1000.0
            self.pending = False
            for r in replies:
                if r[0] != "ok":
                    self._fail(r[1])
                    return False
            keep, new_ids, queue, pre_all, shop_all, despawned = [], set(), {}, {}, [], 0
            self.fleet.coast(frame_dt)
            for wi, r in enumerate(replies):
                _ok, states, pre, shop, desp, q, w_ms, pst, pgone, fst, fev, crr = r
                self.fleet.apply(sim, wi, fst, fev, min(prev_acc + frame_dt, 0.12), step_dt)
                if wi == 0:
                    self.crit.apply(sim, crr)
                for pid, diff in pst:
                    p = self.pproxy.get(pid)
                    if p is not None and p.remote and self.pown.get(pid) == wi:
                        if type(diff) is tuple:
                            p.x, p.y, p.h, p.vx, p.vy, p.anim, p.gz, p.e, p.d, p.s, p.side, p.traffic_run = diff
                        else:
                            p.__dict__.update(diff)
                        self.psync[pid] = (p.mode, p.hp, p.x, p.y)
                for pid in pgone:
                    p = self.pproxy.get(pid)
                    if p is not None and p.remote and self.pown.get(pid) == wi:
                        p.remote = False
                        p.mode = "gone"                                      # the worker dropped it (far away / sealed in): out of the list below
                        self._drop(pid)
                ws[wi].ms = w_ms
                for key, count in q.items():
                    queue[key] = queue.get(key, 0) + count
                pre_all.update(pre)
                shop_all.extend(shop)
                despawned += desp
                for u, vals in states:
                    if u in kills_all:
                        continue                                  # removed by the game meanwhile
                    c = self.by_uid.get(u)
                    existed = c is not None
                    if not existed:
                        if type(vals) is not tuple:
                            continue                              # a change for a car this side does not have: never build half a car
                        c = actors.Car.__new__(actors.Car)
                        c.uid, c.blk = u, None
                        self.by_uid[u] = c
                    else:
                        old_x, old_y, old_h = c.x, c.y, c.h
                        old_z = (c.gz, c.pitch, c.roll)
                        if u in self.authoritative:
                            c.x, c.y, c.h = self.authoritative[u]
                    if type(vals) is tuple:
                        _set(c, vals)                             # new to the game (or poked): the whole state
                    else:
                        setters = _SETTERS
                        for i, v in vals:                         # direct C slot write for changed fields
                            setters[i](c, v)
                    prev_auth = self.authoritative.get(u)
                    self.authoritative[u] = c.x, c.y, c.h
                    if existed:
                        _reckon(self.dr, u, c, prev_auth, step_dt, min(prev_acc + frame_dt, 0.12) - self.reserve + c.pending_dt,
                                old_x, old_y, old_h, frame_dt)
                        _settle(self.dr[u], c, old_z, frame_dt)
                    else:
                        self.dr.pop(u, None)
                    self.owner[u] = wi
                    new_ids.add(u)
                    keep.append(c)
            self.ms = max(w.ms for w in ws)
            for wi, lst in enumerate(adds):
                for u, _vals in lst:
                    if u not in new_ids:
                        keep.append(self.by_uid[u])               # added this frame: the worker hears of it now
                        new_ids.add(u)
            for u in self.by_uid.keys() - new_ids:
                del self.by_uid[u]
                self.authoritative.pop(u, None)
                self.owner.pop(u, None)
            # A reply describes the previous step. Keep newer game-side damage and contact changes visible.
            for u, field, value in self.pokes:
                c = self.by_uid.get(u)
                if c is not None:
                    setattr(c, field, value)
                    if field in ("x", "y", "h"):
                        self.authoritative[u] = c.x, c.y, c.h
            tr.cars[:] = keep                                     # same list object: anyone holding it sees the new cars
            tr.queue = queue
            tr.despawned = despawned
            if getattr(sim, "lights", None) is not None:
                sim.lights.pre = pre_all
            stn = getattr(sim, "stations", None)
            for u, p, j in shop_all:                              # drivers walking to the petrol station shop
                c = self.by_uid.get(u)
                if c is not None and stn is not None:
                    sim.peds.list.append(p)
                    j.update(ped=p, car=c)
                    stn.shoppers.append(j)
        cars = tr.cars
        self.published = {c.uid for c in cars}
        if self.report_t <= time.perf_counter() - 20.0:                  # a line in the game log every 20 s: where the cars and walkers live
            self.report_t = time.perf_counter()
            per = np.bincount([self.owner.get(c.uid, 0) for c in cars], minlength=n).tolist()
            pp = np.bincount(list(self.pown.values()) or [0], minlength=n).tolist() if self.pown else [0] * n
            self.report(f"[traffic] {n} worker(s): cars per worker {per}, walkers in workers {pp} of {sum(1 for p in sim.peds.list if p.mode == 'walk')}, "
                        f"borders {[round(float(e)) for e in self.sh.edges]}, worker ms {[round(w.ms, 1) for w in ws]}, handoffs {self.handoffs}")
        ghosts = [[] for _ in ws]
        if n > 1:
            self.frame_i += 1
            if self.frame_i % 5 == 1:
                reb_xs = np.fromiter((c.x for c in cars), float, len(cars))
                if PEDS_ON and self.pproxy:
                    pxs = np.fromiter((p.x for p in self.pproxy.values() if p.remote), float)
                    if len(pxs):
                        reb_xs = np.concatenate((reb_xs, pxs))
                weights = (0.45, 0.55) if n == 2 else None
                self.sh.rebalance(reb_xs, weights=weights)
                self._update_shares(fx, fy)
            edges_t = tuple(float(e) for e in self.sh.edges)
            counts = self._partition(cars, edges_t, kills, adds, ghosts)
        lights, trn = getattr(sim, "lights", None), getattr(sim, "trains", None)
        edges_f = edges_t if n > 1 else ()
        fmsg = self.fleet.dispatch(sim, (lambda x: _assign1(edges_f, x)) if n > 1 else (lambda x: 0))
        fids = self.fleet.fid_of()
        bl = []
        bs_add = []
        seen_static = set()
        static_cache = self._static_bodies
        for b in bodies:
            bid = id(b)
            fid = fids.get(bid)
            if (fid is None and b.rest_n >= 60 and b.parked_idx is not None
                    and not b.player_car and b.ctl is None and not b.exploded):
                seen_static.add(bid)
                if bid not in static_cache:
                    rec = (b.x, b.y, b.h, b.vx, b.vy, b.kind, b.trh, b.air, b.service, b.out, b.az,
                           b.wheel, b.tra, b.exploded, b.player_car, False, None)
                    static_cache[bid] = rec
                    bs_add.append((bid, rec))
            else:
                bl.append((b.x, b.y, b.h, b.vx, b.vy, b.kind, b.trh, b.air, b.service, b.out, b.az,
                           b.wheel, b.tra, b.exploded, b.player_car, b.ctl is not None, fid))
        bs_del = [bid for bid in static_cache if bid not in seen_static]
        for bid in bs_del:
            del static_cache[bid]
        # Workers already hold their own remote peds in pd.list; only send local peds + remote peds near a shard border!
        if PEDS_ON and n > 1 and edges_t:
            # Cover the full prediction radius even at a moving ownership boundary.
            halo = tr.APPR + shards.HYST + 5.0 + (max((c.v for c in cars), default=0.0) + 5.0) * 2.4
            pl = [(p.pid, p.x, p.y, p.vx, p.vy, p.mode, p.gz, p.arch) for p in peds
                  if p.mode in actors.TRAFFIC_PED_MODES and (not p.remote or any(abs(p.x - e_) < halo for e_ in edges_t) or self.pown.get(p.pid) != _assign1(edges_t, p.x))]
        elif PEDS_ON:
            pl = [(p.pid, p.x, p.y, p.vx, p.vy, p.mode, p.gz, p.arch) for p in peds
                  if p.mode in actors.TRAFFIC_PED_MODES and not p.remote]
        else:
            pl = [(p.pid, p.x, p.y, p.vx, p.vy, p.mode, p.gz, p.arch) for p in peds if p.mode in actors.TRAFFIC_PED_MODES]
        wk = (walker.x, walker.y, walker.vx, walker.vy, walker.health, walker.az) if walker is not None else None
        for u, field, value in self.pokes:
            wi = self.owner.get(u)
            if wi is not None:
                ws[wi].pokes.append((u, field, value))
        self.pokes = []
        room = max(0, tr.target - len(cars)) if n > 1 else 0               # free places in the whole target, spawned by the ring's shares
        edges = (-math.inf, *edges_f, math.inf)
        base = {"travel": getattr(tr, "travel", None), "dt": dt, "fx": fx, "fy": fy, "aggro": getattr(sim, "aggro", 1),
                "hour": sim.clock.hour, "cspeed": sim.clock.speed,
                "closed": trn.closed if trn is not None else set(),
                "sig_t": lights.t if lights is not None else 0.0, "sig_pre": lights.pre if lights is not None else {},
                "bodies": bl, "peds": pl, "walker": wk, "view": getattr(sim, "view_rect", None)}
        if bs_add:
            base["bs_add"] = bs_add
        if bs_del:
            base["bs_del"] = bs_del
        blob = pickle.dumps(base, 5)
        try:
            for wi, w in enumerate(ws):
                msg = dict(b=blob, pk=self.pkills[wi], pa=self.padds[wi], kill=kills[wi], add=adds[wi], poke=w.pokes, ghosts=ghosts[wi], own=(edges[wi], edges[wi + 1]),
                           target=tr.target if n == 1 else counts[wi] + round(room * self.shares[wi]))
                msg.update(fmsg[wi])
                if wi == 0:
                    msg.update(self.crit.out(sim))
                w.pokes = []
                self.pkills[wi], self.padds[wi] = [], []
                w.tx.put(msg)
        except (EOFError, OSError) as e:
            self._fail(f"send failed: {e!r}")
            return True                                           # this frame's cars are already in place
        for w in ws:
            if w.tx_err is not None:
                self._fail(f"send failed: {w.tx_err!r}")
                return True
        self.pending = True
        self.sent_at = time.perf_counter()
        self.predicted = self.wait_g = 0.0
        return True


install(sys.modules[__name__], TrafficProc)


def start(sim, world, report=print):
    """Start the workers while loading (a process start must not land inside a frame).  -> TrafficProc or None."""
    if not ON or getattr(sim, "client", False) or (getattr(sys, "frozen", False) and not hasattr(sys, "_MEIPASS")):
        return None
    try:
        return TrafficProc(sim, world, report)
    except Exception as e:  # noqa: BLE001
        report(f"[traffic] no worker process: {e!r}")
        return None
