"""Small ambient creatures (birds and stray dogs) simulated in a traffic worker (trafficproc.py), not in the game loop.

The game keeps sim.birds / sim.dogs as the lists the renderer draws.  Each dispatch it sends worker 0 one shared
picture of what creatures react to ("cr"): the player (on foot, on a bike, in a car), the clock, moving cars and bodies
and the walkers near the player (as plain tuples), plus each kind's events from the game (birds: flushes by shots and
blasts; dogs: scares, a dog petted).  The worker runs the real birds.Birds / dogs.Dogs on its lean world, set up once
from the game's state ("crset": the biome map, the dog hubs, the creatures alive), and replies every creature's state
and its events (calls, barks).  Between replies the game coasts each one along its heading.  On a worker failure the
game runs its creatures again from the last states (they are whole Bird / Dog objects).

The protocol is per kind, so another creature kind is one more entry, and a kind can later be spread over the shards
by position, the way cars are.  SK242_CRITTER_PROC=0 keeps them all in the game loop."""
import math
import os
import pickle
import random
from types import SimpleNamespace

ON = (os.environ.get("SK242_CRITTER_PROC", "1") != "0"
      and not os.environ.get("SK242_TEST_BIRDS") and not os.environ.get("SK242_TEST_DOGS"))   # main.py's bird / dog shots place their own
BIRDF = ("x", "y", "z", "h", "sp", "art", "species", "state", "t", "anim", "tx", "ty", "call", "gy", "sw")
DOGF = ("x", "y", "h", "gz", "state", "pose", "t", "spd", "anim", "coat", "voice", "pitch", "hub", "bark_cd", "talk_cd", "cool",
        "chaser", "friend", "curious", "happy", "thr", "gx", "gy", "dx", "dy", "key", "did")
R_ENV = 135.0                    # m round the player: cars, bodies and walkers the creatures may react to


def _pack(o, fields):
    return tuple(getattr(o, k) for k in fields)


def _unpack(o, fields, st):
    for k, v in zip(fields, st):
        setattr(o, k, v)
    return o


# ------------------------------------------------------------------------------------------------ worker side
class WorkerCritters:
    def __init__(self, w):
        self.w = w
        self.birds = self.dogs = None
        self.peds = {}                                  # pid -> a stand-in walker the dogs can follow (same object each tick)
        s = self.shim = SimpleNamespace(w=w, fx=0.0, fy=0.0, vx=0.0, vy=0.0, events=[], mode="foot", walker=None, car=None,
                                        clock=SimpleNamespace(hour=12.0), traffic=SimpleNamespace(cars=()), bodies=(),
                                        peds=SimpleNamespace(list=()))
        s.focus = lambda: (s.fx, s.fy, s.vx, s.vy)
        s.ev = lambda kind, **kw: s.events.append((kind, kw))

    def setup(self, blob):
        """The game's creatures and what they need of the map: the worker takes over from there."""
        import birds
        import dogs
        import soundlib
        st = pickle.loads(blob)
        if "birds" in st:
            bio_f, live, rng_state, spawn_t = st["birds"]
            bd = birds.Birds.__new__(birds.Birds)
            bd.sim, bd.spawn_t, bd.hosted, bd.flush_hook = self.shim, spawn_t, False, None
            bd.rng = random.Random()
            bd.rng.setstate(rng_state)
            bd.bio = None
            if bio_f is not None:
                bd.bio = soundlib.Biomes.__new__(soundlib.Biomes)
                bd.bio.__dict__.update(bio_f)
            bd.live = [_unpack(birds.Bird.__new__(birds.Bird), BIRDF, b) for b in live]
            self.birds = bd
        if "dogs" in st:
            hubs, live, rng_state, n = st["dogs"]
            self.w.ensure_points()                      # street bins are hubs too (World.points_near)
            dg = dogs.Dogs.__new__(dogs.Dogs)
            dg.__dict__.update(dict(sim=self.shim, hubs=hubs, hub_live={}, road_segs={}, road_memo={}, snap={}, bin_cells={},
                                    spawn_t=0.0, watch_t=0.0, riders=[], walkers=[], fighters=[], cars=[], player=None,
                                    hosted=False, hook=None))
            dg.rng = random.Random()
            dg.rng.setstate(rng_state)
            dogs.Dog._n = max(dogs.Dog._n, n)
            dg.live = []
            for b in live:
                d = _unpack(dogs.Dog.__new__(dogs.Dog), DOGF, b)
                d.tgt = None
                dg.live.append(d)
                dg.hub_live.setdefault(d.key, []).append(d)
            self.dogs = dg

    def _env(self, env):
        s = self.shim
        (s.fx, s.fy, s.vx, s.vy, mode, wk, car, s.clock.hour, cars, bodies, peds) = env
        s.mode = mode
        s.walker = SimpleNamespace(x=wk[0], y=wk[1], vx=wk[2], vy=wk[3], health=wk[4]) if wk is not None else None
        s.car = SimpleNamespace(x=car[0], y=car[1], vx=car[2], vy=car[3], kind=car[4]) if car is not None else None
        s.traffic.cars = [SimpleNamespace(x=x, y=y, h=h, v=v) for x, y, h, v in cars]
        s.bodies = [SimpleNamespace(x=x, y=y, vx=vx, vy=vy, kind=k) for x, y, vx, vy, k in bodies]
        old, self.peds = self.peds, {}
        for pid, x, y, vx, vy, m, arch in peds:
            p = old.get(pid) or SimpleNamespace()
            p.x, p.y, p.vx, p.vy, p.mode, p.arch = x, y, vx, vy, m, arch
            self.peds[pid] = p
        s.peds.list = list(self.peds.values())

    def step(self, dt, cr):
        """cr: (env, birds' events from the game, dogs' events from the game). -> ({kind: states}, events)"""
        if cr is None or (self.birds is None and self.dogs is None):
            return None
        env, bev, dev = cr
        self._env(env)
        s = self.shim
        s.events = []
        out = {}
        if self.birds is not None:
            for x, y, r in bev:
                self.birds.flush(x, y, r)
            self.birds.update(dt)
            out["birds"] = [_pack(b, BIRDF) for b in self.birds.live]
        if self.dogs is not None:
            dg = self.dogs
            by = {d.did: d for d in dg.live}
            for e in dev:
                if e[0] == "scare":
                    dg.scare(*e[1:])
                elif e[0] == "pet" and e[1] in by:
                    dg.pet(by[e[1]], quiet=True)        # (the game made the sound already)
            dg.update(dt)
            out["dogs"] = [_pack(d, DOGF) for d in dg.live]
        return out, s.events


# ------------------------------------------------------------------------------------------------ game side
class GameCritters:
    def __init__(self):
        self.sent = False
        self.bev, self.dev = [], []

    def _bird_event(self, e):
        self.bev.append(e)

    def _dog_event(self, e):
        self.dev.append(e)

    def out(self, sim):
        """The message part for worker 0."""
        bd, dg = getattr(sim, "birds", None), getattr(sim, "dogs", None)
        if not ON or (bd is None and dg is None):
            return {}
        m = {}
        if not self.sent:
            st = {}
            if bd is not None:
                import birds
                bio = bd.bio.__dict__ if bd.bio is not None else None
                st["birds"] = (bio, [_pack(b, BIRDF) for b in birds.wild(bd.live)], bd.rng.getstate(), bd.spawn_t)
                bd.hosted, bd.flush_hook = True, self._bird_event
            if dg is not None:
                import dogs
                st["dogs"] = (dg.hubs, [_pack(d, DOGF) for d in dg.live], dg.rng.getstate(), dogs.Dog._n)
                dg.hosted, dg.hook = True, self._dog_event
            m["crset"] = pickle.dumps(st, 5)
            self.sent = True
        fx, fy, vx, vy = sim.focus()
        wk = sim.walker
        car = sim.car if sim.mode == "car" else None
        tr = getattr(sim, "traffic", None)
        near = lambda o: abs(o.x - fx) < R_ENV and abs(o.y - fy) < R_ENV  # noqa: E731
        cars = [(c.x, c.y, c.h, c.v) for c in getattr(tr, "cars", ()) if c.v > 0.8 and near(c)]
        bodies = [(b.x, b.y, b.vx, b.vy, b.kind) for b in getattr(sim, "bodies", ()) if b.vx * b.vx + b.vy * b.vy > 0.64 and near(b)]
        peds = [(p.pid, p.x, p.y, p.vx, p.vy, p.mode, p.arch) for p in sim.peds.list
                if p.mode in ("walk", "fight", "brawl", "rage") and near(p)] if dg is not None else []
        env = (fx, fy, vx, vy, "pigeon" if getattr(sim, "pigeon", None) else sim.mode, (wk.x, wk.y, wk.vx, wk.vy, wk.health) if wk is not None else None,
               (car.x, car.y, car.vx, car.vy, car.kind) if car is not None else None, sim.clock.hour, cars, bodies, peds)
        m["cr"] = (env, self.bev, self.dev)
        self.bev, self.dev = [], []
        return m

    def apply(self, sim, res):
        if res is None:
            return
        out, events = res
        bd, dg = getattr(sim, "birds", None), getattr(sim, "dogs", None)
        if bd is not None and bd.hosted and "birds" in out:
            import birds
            old = birds.wild(bd.live)
            bd.live = [_unpack(old[i] if i < len(old) else birds.Bird.__new__(birds.Bird), BIRDF, st) for i, st in enumerate(out["birds"])]
        if dg is not None and dg.hosted and "dogs" in out:
            import dogs
            old = {d.did: d for d in dg.live}
            live = []
            for st in out["dogs"]:
                d = old.get(st[-1])
                if d is None:
                    d = dogs.Dog.__new__(dogs.Dog)
                    d.tgt = None
                live.append(_unpack(d, DOGF, st))
            dg.live = live
            dogs.Dog._n = max(dogs.Dog._n, max((d.did for d in live), default=0))
        for kind, kw in events:
            sim.ev(kind, **kw)

    def coast(self, sim, dt):
        """Between replies: on along their heading (the worker corrects them at the next reply)."""
        bd, dg = getattr(sim, "birds", None), getattr(sim, "dogs", None)
        if bd is not None and bd.hosted:
            import birds
            for b in birds.wild(bd.live):
                if b.sp > 0.0:
                    b.x += math.cos(b.h) * b.sp * dt
                    b.y += math.sin(b.h) * b.sp * dt
                b.anim += dt * (16 if b.state in ("fly", "land") else 6 if b.sp > 0.3 else 0)
        if dg is not None and dg.hosted:
            for d in dg.live:
                if d.spd > 0.0:
                    d.x += math.cos(d.h) * d.spd * dt
                    d.y += math.sin(d.h) * d.spd * dt
                    d.anim += d.spd * dt

    def reset(self, sim):
        """Worker gone: the game runs its creatures again from where they are."""
        for o in (getattr(sim, "birds", None), getattr(sim, "dogs", None)):
            if o is not None:
                o.hosted = False
                if hasattr(o, "flush_hook"):
                    o.flush_hook = None
                if hasattr(o, "hook"):
                    o.hook = None
        dg = getattr(sim, "dogs", None)
        if dg is not None:                              # dogs the worker spawned: their hub packs, so they are not spawned twice
            dg.hub_live = {}
            for d in dg.live:
                d.tgt = None
                dg.hub_live.setdefault(d.key, []).append(d)
        self.sent = False
        self.bev, self.dev = [], []
