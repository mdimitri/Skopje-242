"""What drifts down the rivers and lives in them: the things of riverart.py with their crews, small rubbish that piers catch for a
while, jumping fish, morning mist.  Everything floats on the running water of river.py, which says how fast it goes where, and
whatever moves in the water here (swimmers, cars, splashes, the things themselves) pushes that water in return."""
import math
import random
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pyray as rl

import riverart
import vehicles
from river import SPEED

UP, DOWN = 190., 150.                                       # metres of river before and behind the player that things live on
JUNK, ODD, SHOWS = 13, 5, 2                                 # how many at most in that stretch
CAUGHT = 7                                                  # small rubbish that hangs on the piers when we come
ODD_EVERY, SHOW_EVERY = (40., 85.), (110., 190.)            # seconds
SEEN = 210.                                                 # metres things are drawn to; small ones less far
CREW_NEAR, CREW_FAR = 75., 90.
VOICES = {"horse_on_raft": "horse_neigh", "white_horse_on_raft": "horse_neigh", "cow_on_raft": "cow_bell", "goat_on_door": "sheep_bleat",
          "sheep_on_raft": "sheep_bleat", "donkey_on_raft": "donkey", "chicken_on_fridge": "bird_rooster", "rooster_on_tv": "bird_rooster",
          "cat_in_basin": "cat_meow", "dog_on_mattress": "dog_small", "dog_house": "dog_small", "stork_nest": "bird_stork_clatter",
          "duck_family": "bird_duck_flock", "mallards": "bird_duck", "swan": "bird_swan", "frog_on_watermelon": "frog_croak",
          "wedding_raft": "crowd_cheer", "fan_raft": "whistle_ref", "accordion": "street_musician_accordion"}
RING = np.array([(math.cos(a), math.sin(a)) for a in np.arange(8) * math.tau / 8])


class Float:
    __slots__ = ("key", "kind", "size", "sit", "x", "z", "h", "y", "vx", "vz", "spin", "wave", "held", "crew", "say_at", "call_at", "still", "slope", "level")

    def __init__(self, key, x, z, h, rng):
        t = riverart.THINGS[key]
        self.key, self.kind, self.size, self.sit = key, t.kind, t.size, t.sit
        self.x, self.z, self.h = x, z, h
        self.level = 0.
        self.vx = self.vz = self.spin = self.y = self.held = self.still = 0.
        self.wave, self.crew, self.say_at, self.call_at = rng.uniform(0, 99), None, 0., rng.uniform(2, 14)
        self.slope = 0., 0.                                    # nose up, over to the side


class RiverLife:
    def __init__(self, world, river):
        self.w, self.river = world, river
        self.rng = random.Random()
        self.thread = ThreadPoolExecutor(1, thread_name_prefix="riverlife")
        self.jobs, self.models = {}, {}
        self.all, self.fish, self.drops = [], [], []
        self.bags = {}
        self.odd_at, self.show_at, self.fish_at, self.talk_at = 5., 20., 4., 0.
        self.t, self.rest, self.level = 0., 0., 0.
        self.seeded = None
        self.crews = True                                      # not in a shared game: guests would see the people without their raft
        self.probes = ()
        self.mist = None
        self.tick, self.ground = 0, (None,)
        self.at = None                                         # nearest point of the course

    # ------------------------------------------------------------ once a frame
    def update(self, sim, dt):
        river, course = self.river, self.river.course
        river.pushers.clear()
        if not course or course.tree is None:
            return
        self.t += dt
        fx, fz = sim.focus()[:2]
        self.at, far = course.near(fx, fz)
        if far > 130.:
            for f in self.all:
                self._ashore(sim, f)
            self.all, self.fish, self.probes, self.seeded = [], [], (), None
            return
        self.level = self.w.th(*course.p[self.at, :2])
        self.rest -= dt
        if self.rest <= 0:
            self.rest = .5
            self._stock(sim, fx, fz)
        self._drift(sim, dt)
        for f in self.all:
            if f.crew:
                self._seat(f)
        self._talk(sim, fx, fz)
        self._fish(sim, dt, fx, fz)
        self._disturb(sim, dt, fx, fz)

    # ------------------------------------------------------------ coming and going
    def _pick(self, kind):
        """Everything once before anything comes again."""
        bag = self.bags.get(kind)
        if not bag:
            keys = {"junk": riverart.JUNK, "odd": riverart.ODD, "show": riverart.SHOW, "small": riverart.SMALL}[kind]
            bag = self.bags[kind] = [k for k in keys if self.crews or not riverart.THINGS[k].crew]
            self.rng.shuffle(bag)
        return bag.pop()

    def _put(self, kind, i, key=None):
        p, course = self.river.course.p, self.river.course
        key = key or self._pick(kind)
        size = riverart.THINGS[key].size
        left, right = course.left[i] - size - .8, course.right[i] - size - .8
        if left + right < 2 * size + 2:
            return None
        s = self.rng.uniform(-max(left, 0.) * .75, max(right, 0.) * .75)
        x, z, dx, dz = p[i, :4]
        f = Float(key, x - dz * s, z + dx * s, self.rng.uniform(-math.pi, math.pi) if kind != "show" else math.atan2(dz, dx) + self.rng.gauss(0, .5), self.rng)
        if any(math.hypot(f.x - o.x, f.z - o.z) < f.size + o.size + .5 for o in self.all) or not course.wet(f.x, f.z):
            return None
        v = SPEED * .8
        f.vx, f.vz = dx * v, dz * v
        self.all.append(f)
        return f

    def _reach(self, up, down):
        """Course points of this river from `up` metres above the player to `down` metres below."""
        p, i = self.river.course.p, self.at
        a, b = max(0, i - int(up / 3)), min(len(p), i + int(down / 3))
        k = np.arange(a, b)
        return k[p[a:b, 5] == p[i, 5]]

    def _stock(self, sim, fx, fz):
        rng, course = self.rng, self.river.course
        here = self._reach(UP, DOWN)
        river = int(course.p[self.at, 5])
        if self.seeded != river:                               # new on this river: it has been flowing before we came
            self.seeded = river
            for kind, many in (("show", 1), ("odd", 3), ("junk", 9)):
                for _ in range(many):
                    self._put(kind, int(rng.choice(here)))
            caught = []
            for x, z, r in self._piers(fx, fz):
                if len(caught) == CAUGHT:
                    break
                if any(math.hypot(x - a, z - b) < 5. for a, b in caught):       # a pier is made of many posts
                    continue
                f = self._put("small", self.at)
                if f:
                    caught.append((x, z))
                    i, _ = course.near(x, z)
                    dx, dz = course.p[i, 2:4]
                    f.x, f.z, f.held = x - dx * (r + f.size), z - dz * (r + f.size), rng.uniform(15, 80)
        x, z = course.p[here[[0, -1]], :2].T
        for f in list(self.all):
            i, d = course.near(f.x, f.z)
            if not here[0] - 8 <= i <= here[-1] + 3 or f.still > 25.:
                self._ashore(sim, f)
                self.all.remove(f)
        many = {k: sum(f.kind == k for f in self.all) for k in ("junk", "odd", "show")}
        top = here[:max(4, len(here) // 12)]
        if math.dist((x[0], z[0]), (fx, fz)) < 45.:            # the river begins here: nothing may pop up before the eyes
            return
        if many["junk"] < JUNK and rng.random() < .10:
            self._put("junk", int(rng.choice(top)))
        if self.t > self.odd_at and many["odd"] < ODD:
            self.odd_at = self.t + rng.uniform(*ODD_EVERY)
            self._put("odd", int(rng.choice(top)))
        if self.t > self.show_at and many["show"] < SHOWS:
            self.show_at = self.t + rng.uniform(*SHOW_EVERY)
            self._put("show", int(rng.choice(top)))
        for f in self.all:
            if f.key not in self.models and f.key not in self.jobs:
                self.jobs[f.key] = self.thread.submit(riverart.arrays, f.key)
            d = math.hypot(f.x - fx, f.z - fz)
            crew = riverart.THINGS[f.key].crew
            if crew and f.crew is None and d < CREW_NEAR and not sim.client:
                self._board(sim, f, crew)
            elif f.crew and d > CREW_FAR:
                self._ashore(sim, f)
                f.crew = None

    def _piers(self, x, z, reach=90.):
        c = self.river.course
        near = c.post_tree.query_ball_point((x, z), reach) if c.post_tree is not None else []
        self.rng.shuffle(near)
        return [c.posts[i] for i in near]

    # ------------------------------------------------------------ people on board
    def _board(self, sim, f, crew):
        import actors
        f.crew = []
        for name, x, y, z, h, pose in crew:
            p = actors.Ped()
            p.arch, p.shirt, p.skin = vehicles.PED_IDS.index(name), self.rng.randrange(3), self.rng.randrange(4)
            p.mode, p.v, p.pose = "crew", 0., pose
            sim.peds.list.append(p)
            f.crew.append((p, x, y, z, math.radians(h), pose))      # y = what they sit or stand on
        self._seat(f)

    def _seat(self, f):
        c, s = math.cos(f.h), math.sin(f.h)
        for p, x, y, z, h, pose in f.crew:
            if p.mode == "crew":                               # hit or fallen: they are on their own
                p.x, p.y, p.h = f.x + c * x - s * z, f.z + s * x + c * z, f.h + h
                p.gz = f.level + f.y + y + x * f.slope[0] - z * f.slope[1]
                p.vx, p.vy, p.pose = f.vx, f.vz, pose         # npclife.py makes everybody stand up

    def _ashore(self, sim, f):
        for p, *_ in f.crew or ():
            if p.mode == "crew" and p in sim.peds.list:
                sim.peds.list.remove(p)

    def _talk(self, sim, fx, fz):
        """People on board shout across; what floats by without a soul is remarked upon by whoever stands nearest."""
        for f in self.all:
            d = math.hypot(f.x - fx, f.z - fz)
            voice = VOICES.get(f.key)
            if voice and d < 45 and self.t > f.call_at:
                f.call_at = self.t + self.rng.uniform(14, 34)
                sim.ev("gsfx", name=voice, x=f.x, y=f.z, vol=.5)
            says = riverart.THINGS[f.key].says
            if not says or d > 24 or self.t < max(f.say_at, self.talk_at):
                continue
            if f.crew:
                p = next((c[0] for c in self.rng.sample(f.crew, len(f.crew)) if c[0].mode == "crew"), None)
                f.say_at = self.t + self.rng.uniform(9, 17)
            else:
                near = [p for p in sim.peds.list if p.mode == "walk" and math.hypot(p.x - f.x, p.y - f.z) < 26]
                p = min(near, key=lambda p: math.hypot(p.x - fx, p.y - fz)) if near else None
                f.say_at = self.t + 600.
            if p is not None:
                sim.ev("shout", text=self.rng.choice(says), x=p.x, y=p.y, who=vehicles.ped_who(p))
            elif not f.crew and sim.mode == "foot" and d < 18 and sim.walker.health > 0 and not getattr(sim.walker, "hidden", False):
                sim.ev("shout", text=self.rng.choice(says), x=fx, y=fz, me=True)
            self.talk_at = self.t + 6.

    # ------------------------------------------------------------ motion
    def _drift(self, sim, dt):
        fs = self.all
        if not fs:
            self.probes = ()
            return
        course, rng = self.river.course, self.rng
        at = np.array([(f.x, f.z) for f in fs])
        size = np.array([f.size for f in fs])
        told = {}
        if self.river.probed is not None:
            told = {k: r for k, r in zip(*self.river.probed) if r[3] > .5}
        fx, fz = sim.focus()[:2]
        self.probes = [(f.x, f.z, id(f)) for f in sorted(fs, key=lambda f: math.hypot(f.x - fx, f.z - fz))]
        who = [id(f) for f in fs]
        self.tick += 1
        if self.tick % 4 == 0 or self.ground[0] != who:        # banks and flow: things move a few centimetres between looks
            rim = at[:, None] + RING * (size[:, None, None] * .8 + .25)
            self.ground = who, *course.flow(at[:, 0], at[:, 1]), self.w.th_v(at[:, 0], at[:, 1]), ~course.wet(rim[..., 0], rim[..., 1])
        _, vx, vz, level, dry = self.ground
        movers = self._movers(sim, 40.)
        for i, f in enumerate(fs):
            f.wave += dt
            f.level += (float(level[i]) - f.level) * min(1., 3 * dt) if f.level else float(level[i])
            row = told.get(id(f))
            gx, gz, lift = (float(row[0]), float(row[1]), float(row[2]) * .8) if row is not None else (float(vx[i]) * .8, float(vz[i]) * .8, 0.)
            stir = math.hypot(gx - f.vx, gz - f.vz)
            if f.held > 0.:                                    # a pier has caught it
                f.held -= dt
                f.vx = f.vz = 0.
                f.spin = .12 * math.sin(f.wave * 1.3)
            else:
                k = min(1., dt * 1.6 / (.4 + f.size))
                f.vx += (gx - f.vx) * k
                f.vz += (gz - f.vz) * k
                f.spin += ((.10 * math.sin(f.wave * .23) + .05 * math.sin(f.wave * .61)) / (.5 + f.size * .5) - f.spin) * min(1., dt * .8)
            if dry[i].any():                                   # the bank: along it, slowly turning
                n = -RING[dry[i]].sum(0)
                long = math.hypot(*n)
                if long < .1:
                    j, _ = course.near(f.x, f.z)
                    n, long = course.p[j, :2] - at[i], max(math.dist(course.p[j, :2], at[i]), .1)
                n = n / long
                into = f.vx * n[0] + f.vz * n[1]
                if into < .25:
                    f.vx, f.vz = f.vx + n[0] * (.25 - into), f.vz + n[1] * (.25 - into)
                    f.spin += dt * .5 * (1 if n[0] * f.vz - n[1] * f.vx > 0 else -1)
            for px, pz, r in (course.posts[j] for j in course.post_tree.query_ball_point((f.x, f.z), f.size + 2.5)) if course.post_tree is not None else ():
                self._bump(sim, f, px, pz, r + f.size * .7, gx, gz)
            for mx, mz, r, ux, uz in movers:                   # shoved by a swimmer or a car
                dx, dz = f.x - mx, f.z - mz
                d = math.hypot(dx, dz) or .01
                if d < r + f.size * .8:
                    f.held = 0.
                    push = max(0., (ux - f.vx) * dx / d + (uz - f.vz) * dz / d) + .4
                    k = min(1., .5 / f.size)
                    f.vx, f.vz = f.vx + dx / d * push * k, f.vz + dz / d * push * k
                    f.x, f.z = f.x + dx / d * (r + f.size * .8 - d) * .3, f.z + dz / d * (r + f.size * .8 - d) * .3
                    f.spin += rng.uniform(-.4, .4) * k
            f.x += f.vx * dt
            f.z += f.vz * dt
            f.h += max(-1.2, min(1.2, f.spin)) * dt
            f.still = f.still + dt if math.hypot(f.vx, f.vz) < .06 and f.held <= 0. else 0.
            f.y += (lift + .02 * math.sin(f.wave * 1.9) - f.y) * min(1., 5 * dt)
            tip = f.sit * (.022 + min(.05, .05 * stir)) / (.6 + f.size)
            f.slope = tip * math.sin(f.wave * 1.55), tip * 1.3 * math.sin(f.wave * 1.21 + 2.)
        near = np.hypot(*(at[:, None] - at[None]).transpose(2, 0, 1)) < (size[:, None] + size[None]) * .85
        for i, j in zip(*np.nonzero(np.triu(near, 1))):       # they nudge each other apart
            a, b = fs[i], fs[j]
            dx, dz = b.x - a.x, b.z - a.z
            d = math.hypot(dx, dz) or .01
            share = b.size / (a.size + b.size)
            for f, s in ((a, -share), (b, 1. - share)):
                f.vx, f.vz = f.vx + dx / d * s * 1.2 * dt, f.vz + dz / d * s * 1.2 * dt
                f.x, f.z = f.x + dx / d * s * .5 * dt, f.z + dz / d * s * .5 * dt

    def _bump(self, sim, f, px, pz, room, gx, gz):
        """Against a pier: bounce, slide round it, or stay hanging there for a while."""
        dx, dz = f.x - px, f.z - pz
        d = math.hypot(dx, dz) or .01
        if d >= room:
            return
        nx, nz = dx / d, dz / d
        f.x, f.z = px + nx * room, pz + nz * room
        into = f.vx * nx + f.vz * nz
        if into >= 0. or f.held > 0.:
            return
        if into < -.35:
            sim.ev("gsfx", name="body_fall", x=f.x, y=f.z, vol=min(.4, .15 - into * .15))
            if f.kind == "junk" and f.size < .9 and self.rng.random() < .25:
                f.held = self.rng.uniform(12, 60)
        f.vx, f.vz = f.vx - nx * into * 1.25, f.vz - nz * into * 1.25
        side = 1. if nx * gz - nz * gx > 0 else -1.           # round the pier on the side it hangs over to
        f.vx, f.vz = f.vx - nz * side * .25, f.vz + nx * side * .25
        f.spin += side * min(.8, -into) / (.5 + f.size)

    # ------------------------------------------------------------ what moves the water
    def _movers(self, sim, reach):
        """x, z, radius, velocity of the swimmer and of the cars that are in the water."""
        out, w = [], self.w
        fx, fz = sim.focus()[:2]
        wk = sim.walker
        if sim.mode == "foot" and wk is not None and wk.wade > .05 and wk.health > 0:
            out.append((wk.x, wk.y, .42, wk.vx, wk.vy))
        for b in sim.bodies:
            if abs(b.x - fx) < reach and abs(b.y - fz) < reach and w.wet(b.x, b.y, b.az):
                long = vehicles.DIMS[b.kind][0] * .27
                for s in (-long, long):
                    out.append((b.x + math.cos(b.h) * s, b.y + math.sin(b.h) * s, vehicles.DIMS[b.kind][1] * .55, b.vx, b.vy))
        return out

    def _disturb(self, sim, dt, fx, fz):
        push = self.river.push
        for k, (x, z, r, vx, vz) in enumerate(self._movers(sim, 90.)):
            fast = math.hypot(vx, vz)
            push(x, z, r, vx, vz, 1., (.05 + min(1.2, fast * .10)) * math.sin(self.t * 7. + k))
        for kind, d in sim.events:
            if kind == "splash":
                self.drops.append([d["x"], d["y"], 1.5 if d.get("big") else .7, 2.4 if d.get("big") else 1.3, 0.])
            elif kind == "explode" and self.w.wet(d["body"].x, d["body"].y, d["body"].az):
                self.drops.append([d["body"].x, d["body"].y, 3., 4., 0.])
        for p in self.drops:                                   # down first, then the water closes over it
            p[4] += dt
            push(p[0], p[1], p[2], 0., 0., 0., p[3] * (-1. if p[4] < .12 else .8 if p[4] < .26 else 0.))
        self.drops = [p for p in self.drops if p[4] < .26]
        for f in self.all:
            if f.size > .35 and (abs(f.x - fx) < 60 and abs(f.z - fz) < 60):
                push(f.x, f.z, f.size * .6, f.vx, f.vz, 0.4 if f.held > 0 else .2, .05 * math.sin(f.wave * 1.55))

    def _fish(self, sim, dt, fx, fz):
        """A fish leaps now and then, more of them at dawn and dusk."""
        if self.t > self.fish_at:
            hour = sim.clock.hour
            eager = 1. + 1.8 * (math.exp(-((hour - 6.) / 1.3) ** 2) + math.exp(-((hour - 19.) / 1.5) ** 2))
            self.fish_at = self.t + self.rng.uniform(5., 15.) / eager
            a, d = self.rng.uniform(0, math.tau), self.rng.uniform(6, 34)
            x, z = fx + math.cos(a) * d, fz + math.sin(a) * d
            if self.river.course.wet(x + RING[:, 0] * 2.5, z + RING[:, 1] * 2.5).all():
                self.fish.append([x, z, self.rng.uniform(0, math.tau), 0., self.rng.uniform(2.2, 3.4), self.rng.uniform(.7, 1.5)])
                self._ring(sim, x, z, .5)
        for q in self.fish:
            q[0] += math.cos(q[2]) * .9 * dt
            q[1] += math.sin(q[2]) * .9 * dt
            q[3] += dt
            if q[3] > q[4] / 4.905:
                self._ring(sim, q[0], q[1], 1.)
        self.fish = [q for q in self.fish if q[3] <= q[4] / 4.905]
        if self.fish and "fish" not in self.models and "fish" not in self.jobs:
            self.jobs["fish"] = self.thread.submit(riverart.arrays, "fish")

    def _ring(self, sim, x, z, k):
        self.drops.append([x, z, .35, 1.1 * k, 0.])
        sim.ev("gsfx", name="splash", x=x, y=z, vol=.16 * k)

    # ------------------------------------------------------------ pictures
    def _model(self, key):
        m = self.models.get(key)
        job = self.jobs.get(key) if m is None else None
        if job is not None and job.done():
            import gl3d
            del self.jobs[key]
            pos, nor, col = job.result()
            role = riverart.THINGS[key].role if key in riverart.THINGS else "skin"
            m = self.models[key] = gl3d.object_detail(gl3d.make_model(pos, np.zeros((len(pos), 2), np.float32), col, nor), role, sum(map(ord, key)))
        return m

    def bodies(self, x, z, reach):
        """-> model, position, heading, pitch, roll of everything afloat (render.py: the colours and the shadows)."""
        for f in self.all:
            if (f.x - x) ** 2 + (f.z - z) ** 2 < min(reach, 60. + 150. * f.size) ** 2:
                m = self._model(f.key)
                if m is not None:
                    yield m, f.x, f.level + f.y, f.z, f.h, f.slope[0], f.slope[1], f.size
        for q in self.fish:
            m = self._model("fish")
            if m is not None:
                yield m, q[0], self.w.th(q[0], q[1]) + q[4] * q[3] - 4.905 * q[3] ** 2 - .08, q[1], q[2], math.atan2(q[4] - 9.81 * q[3], 1.6), 0., .3 * q[5]

    def haze(self, sim, cam, dark, day):
        """Mist lies on the river in the early morning and thinly at night."""
        hour = sim.clock.hour
        much = max(math.exp(-((hour - 6.2) / 1.5) ** 2), .35 * dark)
        if much < .04 or self.at is None or self.river.course is None:
            return
        if self.mist is None:
            self.mist = Mist()
        c = self.river.course
        i, far = c.near(cam.position.x, cam.position.z)
        if far > 140.:
            return
        k = np.clip(i + (np.arange(32) - 16) * 3, 0, len(c.p) - 1)
        room = np.minimum(c.left[k], c.right[k]) * (c.p[k, 5] == c.p[i, 5])
        level = self.w.th_v(c.p[k, 0], c.p[k, 1])
        self.mist.draw(cam, np.column_stack([c.p[k, 0], level, c.p[k, 1], room]).astype(np.float32), c.p[k, 2:4].astype(np.float32), much, self.t, day)


MIST_VS = """#version 330
in vec3 vertexPosition; in vec2 vertexTexCoord;             // which place, across, a random number; the corner
uniform mat4 mvp; uniform vec3 eye; uniform float time;
uniform vec4 at[32]; uniform vec2 way[32];
out vec2 p; out float a; out float r;
void main(){
  p = vertexTexCoord; r = vertexPosition.z;
  int i = int(vertexPosition.x + 0.5);
  float life = fract(time * 0.03 + r * 7.0);
  vec3 c = at[i].xyz + vec3(way[i].x, 0.0, way[i].y) * (life - 0.5) * 24.0 + vec3(-way[i].y, 0.0, way[i].x) * vertexPosition.y * max(at[i].w - 3.0, 0.0);
  float w = 5.0 + 5.0 * fract(r * 13.0), h = 0.9 + 0.9 * fract(r * 29.0);
  c.y += h * 0.7;
  vec3 to = eye - c; to.y = 0.0; to = normalize(to + vec3(1e-4, 0.0, 0.0));
  float far = distance(eye, c);
  a = sin(life * 3.14159) * smoothstep(5.0, 16.0, far) * (1.0 - smoothstep(70.0, 130.0, far)) * step(4.0, at[i].w);
  gl_Position = mvp * vec4(c + vec3(to.z, 0.0, -to.x) * p.x * w + vec3(0.0, p.y * h, 0.0), 1.0);
}"""
MIST_FS = """#version 330
in vec2 p; in float a; in float r;
uniform float much, day, time;
uniform sampler2D W;
out vec4 finalColor;
void main(){
  float n = texture(W, p * vec2(0.16, 0.05) + vec2(r * 3.1 + time * 0.004, r * 5.7)).b * 0.6 + texture(W, p * vec2(0.4, 0.11) - vec2(time * 0.007, r)).b * 0.4;
  float k = (1.0 - smoothstep(0.15, 1.0, length(p))) * smoothstep(0.2, 0.75, n);
  finalColor = vec4(mix(vec3(0.10, 0.12, 0.16), vec3(0.86, 0.87, 0.88), day), k * a * much * 0.30);
}"""


class Mist:
    def __init__(self):
        import gl3d
        import river
        self.shader = s = rl.load_shader_from_memory(MIST_VS, MIST_FS)
        if not s.id or s.id == rl.rl_get_shader_id_default():
            raise RuntimeError("the shader of the river mist did not compile")
        self.loc = {k: rl.get_shader_location(s, k) for k in ("at", "way", "eye", "time", "much", "day", "W")}
        rl.set_shader_value(s, self.loc["W"], rl.ffi.new("int *", river.WAVES), rl.SHADER_UNIFORM_INT)
        rng = np.random.default_rng(6)
        who = np.column_stack([np.arange(96) % 32, rng.uniform(-1, 1, 96), rng.random(96)]).astype(np.float32)
        corner = np.array([(-1, -1), (-1, 1), (1, -1), (-1, 1), (1, 1), (1, -1)], np.float32)
        self.model = gl3d.make_model(who.repeat(6, 0), np.tile(corner, (96, 1)), np.full((576, 4), 255, np.uint8))
        self.model.materials[0].shader = s

    def draw(self, cam, at, way, much, t, day):
        import runoff
        s, e = self.shader, cam.position
        rl.set_shader_value_v(s, self.loc["at"], rl.ffi.cast("void *", rl.ffi.from_buffer(at)), rl.SHADER_UNIFORM_VEC4, 32)
        rl.set_shader_value_v(s, self.loc["way"], rl.ffi.cast("void *", rl.ffi.from_buffer(way)), rl.SHADER_UNIFORM_VEC2, 32)
        rl.set_shader_value(s, self.loc["eye"], rl.ffi.new("float[3]", [e.x, e.y, e.z]), rl.SHADER_UNIFORM_VEC3)
        for name, v in (("time", t % 3600.), ("much", much), ("day", day)):
            rl.set_shader_value(s, self.loc[name], rl.ffi.new("float *", float(v)), rl.SHADER_UNIFORM_FLOAT)
        runoff._transparent(cam, [self.model])
