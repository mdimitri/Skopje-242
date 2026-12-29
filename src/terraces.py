"""Guests and waiters on the café terraces of the Ultra streets (tools/centar_makedonija.py): they come and go with the hours, sit on
the chairs of the model, and one waiter per terrace walks its tables."""
import math
import random

import vehicles
from gtchall import VISITORS

NEAR, FAR = 46., 60.                                        # people appear and vanish
GUESTS = 34
WAITERS = [vehicles.PED_IDS.index(n) for n in ("Student", "Studentka", "Hipster", "Devojka")]
TALK = ("Уште едно макијато и кисела вода, те молам.", "Седи, седи, јас плаќам. Ама другпат.", "Едно кафе, три часа муабет.", "Ова му е најубаво, сонце и корзо.",
        "Се гледаме на Македонија, кај што секогаш.", "Кој помина? Не гледај сега!", "Сметката нека почека, ние не брзаме.", "Порано вака целото корзо беше полно.")
SERVE = ("Повелете, слободна е масата.", "Веднаш доаѓа макијатото!", "Со шеќер или без?", "Ќе порачате или само гледате?")


def busy(hour):
    """Share of the chairs taken: coffee before noon, the evening stroll, empty by one."""
    if 1. <= hour < 7.5:
        return 0.
    return .2 + .3 * math.exp(-((hour - 11.5) / 2.2) ** 2) + .5 * math.exp(-(((hour if hour > 3 else hour + 24) - 20.) / 2.8) ** 2)


class Terraces:
    def __init__(self, world):
        self.all = [(sum(t["walk"][::2]) / 2, sum(t["walk"][1::2]) / 2, t) for t in getattr(world, "terraces", ())]
        self.world, self.rng = world, random.Random(1912)
        self.people, self.t, self.rest = {}, 0., 0.

    def update(self, sim, dt):
        if not self.all or sim.client:
            return
        self.t += dt
        self.rest -= dt
        if self.rest <= 0:
            self.rest = .5
            self._fill(sim)
        for key, p in self.people.items():
            if key[0] == "wait" and p.mode == "play":
                self._serve(sim, p, dt)

    def _ped(self, sim, arch, x, z, y, h):
        import actors
        p = actors.Ped()
        p.arch, p.shirt, p.skin = arch, self.rng.randrange(3), self.rng.randrange(4)
        p.x, p.y, p.gz, p.h, p.mode, p.v = x, z, y, h, "play", 0.
        p.say_at = self.t + self.rng.uniform(4, 40)
        sim.peds.list.append(p)
        return p

    def _fill(self, sim):
        fx, fz = sim.focus()[:2]
        if not self.people and not any(math.dist((x, z), (fx, fz)) < NEAR + 10 for x, z, _ in self.all):
            return
        hour = sim.clock.hour
        share = busy(hour)
        here = {id(p) for p in sim.peds.list}
        for key, p in list(self.people.items()):            # hit, far or gone home
            if id(p) not in here or p.mode != "play":
                p.pose = None
                del self.people[key]
            elif math.dist((p.x, p.y), (fx, fz)) > FAR or not share:
                del self.people[key]
                sim.peds.list.remove(p)
            elif key[0] == "sit" and p.say_at < self.t:
                p.say_at = self.t + self.rng.uniform(40, 110)
                if math.dist((p.x, p.y), (fx, fz)) < 12:
                    sim.ev("shout", text=self.rng.choice(TALK), x=p.x, y=p.y, who=vehicles.ped_who(p))
        if not share:
            return
        wanted = []
        for i, (x, z, t) in enumerate(self.all):
            if math.dist((x, z), (fx, fz)) > NEAR + 10:
                continue
            if ("wait", i) not in self.people and math.dist((x, z), (fx, fz)) < NEAR:
                p = self._ped(sim, WAITERS[i % len(WAITERS)], x, z, self.world.ground_y(x, z), 0.)
                p.walk, p.to, p.halt, p.face = t["walk"], self.rng.random(), 0., 0.
                self.people["wait", i] = p
            for j, seats in enumerate(t["tables"]):
                mood = random.Random(i * 997 + j * 31 + int(hour))      # the same company all hour
                if mood.random() < share * 1.25:
                    for k in mood.sample(range(len(seats)), mood.randint(min(2, len(seats)), len(seats))):
                        d = math.dist(seats[k][:2], (fx, fz))
                        if d < NEAR and ("sit", i, j, k) not in self.people:
                            wanted.append((d, i, j, k, seats[k]))
        room = GUESTS - sum(k[0] == "sit" for k in self.people)
        for _, i, j, k, (x, z, y, h) in sorted(wanted)[:max(0, room)]:
            p = self._ped(sim, VISITORS[(i * 5 + j * 11 + k * 7 + int(hour)) % len(VISITORS)], x, z, y, h)
            p.pose = "sit" if (i + j + k) % 3 else "sit_cross"
            self.people["sit", i, j, k] = p

    def _serve(self, sim, p, dt):
        """Up and down before the tables, with a stop at one of them."""
        x0, z0, x1, z1 = p.walk
        x, z = x0 + (x1 - x0) * p.to, z0 + (z1 - z0) * p.to
        d = math.dist((x, z), (p.x, p.y))
        wk = sim.walker if sim.mode == "foot" else None
        me = wk is not None and math.dist((wk.x, wk.y), (p.x, p.y))
        p.vx = p.vy = 0.
        if p.halt > 0:
            p.halt -= dt
            want = p.face
            if p.halt <= 0:
                p.to, p.pose = self.rng.random(), None
        elif d < .15:
            p.halt, p.pose, p.phase = self.rng.uniform(2, 7), "reach", .5
            return
        else:
            want = math.atan2(z - p.y, x - p.x)
            p.face = want
            if not (me and me < .9):
                p.vx, p.vy = (x - p.x) / d * 1.1, (z - p.y) / d * 1.1
                p.x, p.y = p.x + p.vx * dt, p.y + p.vy * dt
                p.gz = self.world.ground_y(p.x, p.y)
                p.anim += 1.1 * dt
        p.h += ((want - p.h + math.pi) % math.tau - math.pi) * min(1., 6 * dt)
        if me and me < 5 and p.say_at < self.t:
            p.say_at = self.t + self.rng.uniform(18, 40)
            sim.ev("shout", text=self.rng.choice(SERVE), x=p.x, y=p.y, who=vehicles.ped_who(p))
