"""The open inside of the City Trade Centre (tools/centar_gtc_inside.py): one walks in from the street, on three floors.

The walls, floors and goods are an ordinary Ultra model with ordinary collision. This module is what lives in it: escalators that
carry people, sellers behind the counters whose goods can be bought (poi.Pois), visitors on their rounds, guests of the cafés,
pigeons, and the limits of the camera under the ceilings. Without the model src/mall.py keeps the hall behind its F doors."""
import json
import math
import os
import random
import sys

from frame_native import install

import birds
import poi
import ultrabld
import vehicles

SPEED = .65                                                 # of the steps, m/s
LEVEL = .5, 1.                                              # an escalator runs flat at its foot and at its head
STEP, PHASES = .4, 12                                       # depth of a step, pictures of its travel
NEAR, FAR = 48., 62.                                        # people appear and vanish
GUESTS = 26
LIT = ((-97.8, -41.2, 54, 57), (54, -19, 128.8, 10.3), (54.3, -77, 68, 45), (-136.5, 14.6, -85.6, 47.4), (-126.2, -9.1, -97.5, 14.7))   # plan: no daylight
VISITORS = [vehicles.PED_IDS.index(n) for n in ("Chichko", "Baba", "Biznismen", "Student", "Devojka", "Hipster", "Influenser", "Telefonash", "Penzioner",
                                               "Turist", "Gastarbajter", "Advokat", "Influenserka", "Studentka", "Fotografka", "Novinarka", "Arhitektka",
                                               "Penzionerka", "Programerka", "Ogovaracka", "Direktorka", "Sosedka", "Blogerka", "Trendseterka")]
SHOP_ALIASES = {
    "ЕЛЕКТРОЕЛЕМЕНТ": "ЕЛЕКТРОТАЛЕНТ", "Тинекс": "Тинакс", "Кит Го": "Кит Оди",
    "Дрогерија ДМ": "Дрогерија Да Мијам", "Жито маркет": "Жито и сито",
    "Прима мебел": "Прима гости", "Солопром": "Соло попуст", "Промо": "Промашо",
    "Везилка": "Мезилка", "Дениција": "Јадениција", "Ресторан Наис": "Ресторан Најс",
}

VENDOR = {"books": "knigi", "pharmacy": "apteka", "phones": "tech", "jewels": "nakit", "flowers": "cvekjarnica", "cafe": "kafe", "bakery": "pekara",
          "sport": "sports_shop", "gifts": "gift"}
CALLS = ("Повелете, само разгледајте!", "Денес има попуст, ама само за Вас.", "Тоа Ви стои како сошиено!", "Последно парче, утре го нема.",
         "Може и на рати, соседе.", "Кесичка ќе сакате?", "Парагон задолжително, да не ме казнат.", "Ново пристигнато, уште мириса на картон.",
         "Кај нас цените се како во ’89-та.", "Пробајте, пробањето е бесплатно.")


class Pigeon(birds.Bird):
    __slots__ = ("start", "goal", "dur")


def load(world):
    """The hall, or None where its model is not installed or switched off."""
    path = os.path.join(ultrabld.DIR, "osm_square_gtc_inside", "manifest.json")
    if not world.gates or not os.path.isfile(path):
        return None
    with open(path, encoding="utf-8") as f:
        plan = json.load(f)[0]["hall"]
    add_dining(world, "osm_square_gtc_inside", plan)
    return Hall(world, plan)


def add_dining(world, interior, plan):
    """Offer orders only when the matching counter mesh and collisions are installed."""
    key = interior.removesuffix("inside") + "dining"
    for b, shape, _ in getattr(world, "ultra_shapes", ()):
        source = world._ultra.sources.get(b)
        if shape.get("all") and source and source.stem == key:
            with source.with_name("manifest.json").open(encoding="utf-8") as file:
                plan["shops"].extend(json.load(file)[0]["dining"])
            return


def climb(s, L, y0, y1):
    """Height of an escalator of length L from y0 to y1, s metres from its start."""
    foot, head = LEVEL if y1 > y0 else LEVEL[::-1]
    return y0 + (y1 - y0) * min(1., max(0., (s - foot) / (L - foot - head)))


def _in(x, z, poly):
    """Inside an outline with holes."""
    hit = False
    for ring in poly:
        if not ring:
            continue
        bx, bz = ring[0]
        for j in range(1,len(ring)+1):
            ax, az = bx, bz
            bx, bz = ring[j if j < len(ring) else 0]
            if (az > z) != (bz > z) and x < ax + (z - az) / (bz - az) * (bx - ax):
                hit = not hit
    return hit


class Lane:
    """A closed walk: [(x, z, height), ...]; where the height changes one rides."""

    def __init__(self, pts):
        self.pts, self.s = pts, [0.]
        for a, b in zip(pts, pts[1:] + pts[:1]):
            self.s.append(self.s[-1] + math.dist(a[:2], b[:2]))
        self.box = [f(p[k] for p in pts) for k in (0, 1) for f in (min, max)]

    def at(self, s):
        """-> (x, z, height, heading, riding)"""
        s %= self.s[-1]
        k = next(i for i in range(len(self.pts)) if s <= self.s[i + 1])
        a, b = self.pts[k], self.pts[(k + 1) % len(self.pts)]
        t = (s - self.s[k]) / max(1e-6, self.s[k + 1] - self.s[k])
        L, x, z = math.dist(a[:2], b[:2]), a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
        return x, z, climb(t * L, L, a[2], b[2]), math.atan2(b[1] - a[1], b[0] - a[0]), abs(a[2] - b[2]) > 1.


class Hall:
    """Takes the place of mall.Mall in main.py."""
    enabled = walk_in = True
    guest_limit, spawn_distance, spread = GUESTS, 12., .75

    def __init__(self, world, plan):
        self.w, self.rng = world, random.Random(1973)
        self.floors, self.ceilings, self.rooms, self.voids = (plan[k] for k in ("floors", "ceilings", "rooms", "voids"))
        self.moving, self.shops, self.perches, self.doors = (plan[k] for k in ("moving", "shops", "perches", "doors"))
        self.lanes = [Lane([tuple(p) for p in pts]) for pts in plan["lanes"]]
        self.floor = self.floors[0]
        xs, zs = zip(*self.rooms[0][0])
        self.box = min(xs), max(xs), min(zs), max(zs)
        for x0, z0, y0, x1, z1, y1, half in self.moving:    # escalators are sloped platforms, as the flights of a fire escape
            L = math.dist((x0, z0), (x1, z1))
            x, z, dx, dz = (x0 + x1) / 2, (z0 + z1) / 2, (x1 - x0) / L, (z1 - z0) / L
            foot, head = LEVEL if y1 > y0 else LEVEL[::-1]
            for a, b, ya, yb in (-.05, foot, y0, y0), (foot, L - head, y0, y1), (L - head, L + .05, y1, y1):
                part = 0, x0 + dx * (a + b) / 2, z0 + dz * (a + b) / 2, dx, dz, (b - a) / 2, half + .3, ya, yb
                for i in range(int((x - L) // 8), int((x + L) // 8) + 1):
                    for j in range(int((z - L) // 8), int((z + L) // 8) + 1):
                        world.pg2.setdefault((i, j), []).append(part)
        import gl3d
        import mall
        u, v = mall.C[0] * mall.CA + mall.C[1] * mall.SA, mall.C[1] * mall.CA - mall.C[0] * mall.SA
        self.grid = [*mall.C, self.floors[1]-self.floors[0], self.floors[0]]
        gl3d._sun_state["mallGrid"] = self.grid
        gl3d._sun_state["hall"] = [float(c) for a0, n0, a1, n1 in LIT for c in (u + (a0 + a1) / 2, v + (n0 + n1) / 2, (a1 - a0) / 2, (n1 - n0) / 2)], [
            mall.CA, mall.SA, self.floors[0] - .35, self.ceilings[2] + .1]
        self.people, self.pigeons = {}, []
        self.t = self.rest = 0.
        self.models = None

    # ------------------------------------------------------------------------------------------------------------ where one is
    def level(self, x, z, y):
        """Floor (0..2) somebody at height y is on inside the building, else None."""
        x0, x1, z0, z1 = self.box
        if y is None or not (x0 < x < x1 and z0 < z < z1):
            return None
        k = sum(y > f - .7 for f in self.floors[1:])
        return k if y < self.ceilings[2] and _in(x, z, self.rooms[k]) or self._ride(x, z, y) else None

    def in_hall(self, x, z):
        """For the city's own walkers, who know nothing of it."""
        x0, x1, z0, z1 = self.box
        return x0 < x < x1 and z0 < z < z1 and _in(x, z, self.rooms[0])

    def _ride(self, x, z, y):
        for m in self.moving:
            x0, z0, y0, x1, z1, y1, half = m
            L = math.dist((x0, z0), (x1, z1))
            dx, dz = (x1 - x0) / L, (z1 - z0) / L
            s, v = (x - x0) * dx + (z - z0) * dz, (z - z0) * dx - (x - x0) * dz
            if 0. < s < L and abs(v) < half and abs(climb(s, L, y0, y1) - y) < .5:
                return dx, dz
        return None

    def view(self, x, z, y, px, pz, py):
        """The wanted camera spot (px, pz, py) of a walker at (x, z, y), drawn in until it is in the room and under its ceiling."""
        k = self.level(x, z, y)
        if k is None:
            return px, pz, py
        eye, n = y + 1.5, 24
        good = 0.
        for i in range(1, n + 1):
            t = i / n
            cx, cz, cy = x + (px - x) * t, z + (pz - z) * t, eye + (py - eye) * t
            if not self._free(cx, cz, cy):
                break
            good = t
        t = max(.12, good - .05 if good < 1. else 1.)
        return x + (px - x) * t, z + (pz - z) * t, eye + (py - eye) * t

    def _free(self, x, z, y):
        k = sum(y > f for f in self.floors[1:])
        if y > self.ceilings[k] - .25 and not (y < self.ceilings[2] - .25 and any(_in(x, z, [v]) for v in self.voids[min(k, 1)])):
            return False
        return any(_in(x + dx, z + dz, self.rooms[k]) for dx, dz in ((0, 0),)) and all(
            _in(x + dx, z + dz, self.rooms[k]) or any(_in(x + dx, z + dz, [v]) for v in (self.voids[k - 1] if k else ()))
            for dx, dz in ((.3, 0), (-.3, 0), (0, .3), (0, -.3))) or (k > 0 and any(_in(x, z, [v]) for v in self.voids[k - 1]))

    # ------------------------------------------------------------------------------------------------------------ every frame
    def update(self, sim, dt=1 / 60):
        self.t += dt
        wk = sim.walker if sim.mode == "foot" else None
        if wk is not None:
            wk.roof = self if wk.health > 0 and self.level(wk.x, wk.y, wk.az) is not None else None
            if wk.roof and wk.z <= .05 and (way := self._ride(wk.x, wk.y, wk.az)):
                wk.x += way[0] * SPEED * dt
                wk.y += way[1] * SPEED * dt
        if not sim.client:
            self._people(sim, dt)
        self._birds(sim, dt)

    def door_key(self, sim):
        return False

    def draw(self, cam):
        """The steps of the escalators, between the still sides of the model."""
        import pyray as rl
        p, q = cam.position, self.moving[len(self.moving) // 2]
        if abs(p.x - q[0]) > 110 or abs(p.z - q[1]) > 70 or p.y > self.ceilings[2] + 6:
            return
        if self.models is None:
            self.models = [self._steps(k / PHASES) for k in range(PHASES)]
        rl.begin_mode_3d(cam)
        try:
            rl.draw_model(self.models[int(self.t * SPEED / STEP * PHASES) % PHASES], (0, 0, 0), 1., rl.WHITE)
        finally:
            rl.end_mode_3d()

    def _steps(self, phase):
        import numpy as np
        import gl3d
        P, K = [], []

        def face(a, b, c, d, col):
            P.extend((a, b, c, a, c, d, a, c, b, a, d, c))
            K.extend([(*col, 255)] * 12)
        for x0, z0, y0, x1, z1, y1, half in self.moving:
            L = math.dist((x0, z0), (x1, z1))
            dx, dz, up = (x1 - x0) / L, (z1 - z0) / L, y1 > y0
            n = round(L / STEP)
            at = lambda s, v, y: (x0 + dx * s - dz * v, y, z0 + dz * s + dx * v)
            half += .22
            for i in range(-1, n + 1):
                a, b = max(0., (i + phase) * STEP), min(L, (i + 1 + phase) * STEP)
                if b - a < .02:
                    continue
                y, o = (climb((i + k + phase) * STEP, L, y0, y1) + .005 for k in ((1, 0) if up else (0, 1)))
                face(at(a, -half, y), at(b, -half, y), at(b, half, y), at(a, half, y), (92, 95, 101) if i % 2 else (84, 87, 93))
                s = a if up else b
                face(at(s, -half, o), at(s, half, o), at(s, half, y), at(s, -half, y), (54, 56, 61))
                e = b - .035 if not up else a
                face(at(e, -half, y + .004), at(e + .035, -half, y + .004), at(e + .035, half, y + .004), at(e, half, y + .004), (222, 176, 40))
        return gl3d.make_model(np.asarray(P, np.float32), np.zeros((len(P), 2), np.float32), np.asarray(K, np.uint8))

    def labels(self, cam, sw, sh):
        pass

    def markers(self, sim, cam, sw, sh):
        pass

    # ------------------------------------------------------------------------------------------------------------ people
    def open_shops(self, pois):
        """Counters where one can buy take the place of the map's places in the building."""
        import poi_vendors
        for key, places in list(pois.cells.items()):
            pois.cells[key] = [p for p in places if not self.in_hall(p[0], p[1])]
        for i, s in enumerate(self.shops):
            x, z = s["at"]
            s["name"] = SHOP_ALIASES.get(s["name"], s["name"])
            category = "equipment" if s["kind"] == "equipment" else "shop"
            place = x, z, category, s["name"], s["y"], math.atan2(s["z"] - z, s["x"] - x)
            if category == "shop":
                title, paid, free = poi_vendors.V[VENDOR.get(s["kind"], s["kind"])]
                rng = random.Random(i)
                pois._menus[x, z, s["y"]] = title, rng.sample(paid, min(3, len(paid))) + rng.sample(free, min(1, len(free)))
            pois.cells.setdefault((int(x // poi.CELL), int(z // poi.CELL)), []).append(place)
        pois.served = self.sold

    def _ped(self, sim, arch, x, z, y, h):
        import actors
        p = actors.Ped()
        p.arch, p.shirt, p.skin = arch, self.rng.randrange(3), self.rng.randrange(4)
        p.x, p.y, p.gz, p.h, p.mode, p.v, p.guest = x, z, y, h, "play", 0., True
        sim.peds.list.append(p)
        return p

    def _people(self, sim, dt):
        fx, fz = sim.focus()[:2]
        x0, x1, z0, z1 = self.box
        near = x0 - NEAR < fx < x1 + NEAR and z0 - NEAR < fz < z1 + NEAR 
        if not near and not self.people:
            return
        self.rest -= dt
        if self.rest <= 0:
            self.rest = .5
            here = {id(p) for p in sim.peds.list}
            wk = sim.walker if sim.mode == "foot" else None
            y = wk.az if wk is not None and wk.az is not None else self.floors[0]
            for key, p in list(self.people.items()):        # gone, hit or far
                away = math.dist((p.x, p.y), (fx, fz)) > FAR or abs(p.gz - y) > 7.
                if id(p) not in here or p.mode != "play":
                    del self.people[key]
                elif away or not near:
                    del self.people[key]
                    sim.peds.list.remove(p)
            if near:
                self._fill(sim, fx, fz, y)
        for key, p in self.people.items():
            if p.mode == "play" and key[0] == "walk":
                self._stroll(sim, p, dt)
            elif p.mode == "play" and key[0] == "sell":
                close = sim.mode == "foot" and sim.walker is not None and math.dist((p.x, p.y), (sim.walker.x, sim.walker.y)) < 7 and abs((sim.walker.az or 0.) - p.gz) < 2
                want = math.atan2(sim.walker.y - p.y, sim.walker.x - p.x) if close else p.post + .5 * math.sin(self.t * .23 + p.pid)
                p.h += ((want - p.h + math.pi) % math.tau - math.pi) * min(1., 5 * dt)
                p.atk_t = 0.
                p.pose = "reach" if getattr(p, "give", 0.) > self.t else "gossip" if close and int(self.t * .4 + p.pid) % 3 == 0 else None
                if p.pose:
                    p.phase = (self.t * .5) % 1
                if close and p.say_at < self.t:
                    p.say_at = self.t + self.rng.uniform(16, 34)
                    sim.ev("shout", text=self.rng.choice(CALLS), x=p.x, y=p.y, who=vehicles.ped_who(p))

    def _fill(self, sim, fx, fz, y):
        rng, hour = self.rng, sim.clock.hour
        open_ = 8. <= hour < 21.5
        busy = .25 if not open_ else .6 + .4 * math.sin((hour - 8.) / 13.5 * math.pi)
        for i, s in enumerate(self.shops):
            d = math.dist((s["x"], s["z"]), (fx, fz))
            if d > NEAR * .75 or abs(s["y"] - y) > 5.5 or not open_:
                continue
            if ("sell", i) not in self.people:
                p = self._ped(sim, s["seller"], s["x"], s["z"], s["y"], s["h"])
                p.post, p.say_at = s["h"], self.t + rng.uniform(1, 9)
                self.people["sell", i] = p
            for j, (x, z, h) in enumerate(s["seats"]):
                if ("sit", i, j) not in self.people and (i * 7 + j * 5 + int(hour)) % 5 < 5 * busy - 2:
                    p = self._ped(sim, VISITORS[(i * 5 + j * 11) % len(VISITORS)], x, z, s["y"], h)
                    p.pose = "sit" if (i + j) % 2 else "sit_cross"
                    self.people["sit", i, j] = p
        walkers = sum(k[0] == "walk" for k in self.people)
        lanes = [e for e in self.lanes if abs(e.pts[0][2] - y) < 5.5 and e.box[0] - NEAR < fx < e.box[1] + NEAR and e.box[2] - NEAR < fz < e.box[3] + NEAR]
        for _ in range(24 if lanes else 0):
            if walkers >= self.guest_limit * busy:
                break
            lane = rng.choice(lanes)
            s = rng.uniform(0, lane.s[-1])
            x, z, h, _, ride = lane.at(s)
            if ride or abs(h - y) > 5.5 or not self.spawn_distance < math.dist((x, z), (fx, fz)) < NEAR:
                continue
            p = self._ped(sim, rng.choice(VISITORS), x, z, h, 0.)
            p.lane, p.along, p.pace, p.aside, p.halt = lane, s, rng.uniform(.8, 1.35), rng.uniform(-self.spread, self.spread), 0.
            p.look = rng.uniform(3, 14)
            self.people["walk", p.pid] = p
            walkers += 1

    def _stroll(self, sim, p, dt):
        """Round and round the lane, with stops before the windows; on an escalator one stands."""
        rng = self.rng
        x, z, y, h, ride = p.lane.at(p.along)
        wk = sim.walker if sim.mode == "foot" else None
        p.look -= dt
        if p.halt > 0:
            p.halt -= dt
            p.vx = p.vy = 0.
            return
        if p.look <= 0 and not ride:
            p.look = rng.uniform(8, 25)
            if rng.random() < .6:
                p.halt = rng.uniform(2, 6)
                p.h += rng.choice((-1, 1)) * math.pi / 2
        speed = SPEED if ride else p.pace
        ahead = h + math.pi / 2
        aside = p.aside * (.25 if ride else 1.)
        if wk is not None and wk.az is not None and abs(wk.az - y) < 1.5:      # give way
            dx, dz = wk.x - p.x, wk.y - p.y
            if math.hypot(dx, dz) < 1.1 and dx * math.cos(h) + dz * math.sin(h) > 0:
                if ride:
                    speed = SPEED
                else:
                    p.vx = p.vy = 0.
                    return
        p.along += speed * dt
        x, z, y, h, ride = p.lane.at(p.along)
        tx, tz = x + math.cos(ahead) * aside, z + math.sin(ahead) * aside
        k = min(1., 4. * dt)
        ox, oz = p.x, p.y
        p.x, p.y, p.gz = p.x + math.cos(h) * speed * dt, p.y + math.sin(h) * speed * dt, y
        p.x, p.y = p.x + (tx - p.x) * k, p.y + (tz - p.y) * k
        p.vx, p.vy = (0., 0.) if ride else ((p.x - ox) / max(dt, 1e-3), (p.y - oz) / max(dt, 1e-3))
        p.anim += 0. if ride else math.dist((ox, oz), (p.x, p.y))
        p.h += ((h - p.h + math.pi) % math.tau - math.pi) * min(1., 6. * dt)

    def sold(self, place):
        """The seller of a counter hands something over."""
        for i, s in enumerate(self.shops):
            if s["name"] == place[3] and s["y"] == place[4] and ("sell", i) in self.people:
                p = self.people["sell", i]
                p.give, p.say_at = self.t + 1.6, self.t + 20

    # ------------------------------------------------------------------------------------------------------------ pigeons
    def _birds(self, sim, dt):
        flock = getattr(sim, "birds", None)
        if flock is None:
            return
        fx, fz = sim.focus()[:2]
        rng = self.rng
        if math.dist((fx, fz), self.perches[0][:2]) > 170:
            if self.pigeons:
                self.pigeons = []
                flock.live = birds.wild(flock.live)
            return
        if not self.pigeons:
            for x, z, y in rng.sample(self.perches, 18):
                b = Pigeon(x + rng.uniform(-1, 1) * .2, z + rng.uniform(-1, 1) * .2, "pigeon", rng)
                b.z = b.gy = y
                self.pigeons.append(b)
        flock.live = birds.wild(flock.live) + self.pigeons
        wk = sim.walker if sim.mode == "foot" else None
        for b in self.pigeons:
            b.anim += dt * (16 if b.state == "fly" else 6 if b.sp > .3 else 0)
            b.t -= dt
            low = b.gy < self.floors[0] + .3
            if b.state != "fly":
                scared = wk is not None and wk.az is not None and abs(wk.az - b.z) < 2.5 and math.dist((wk.x, wk.y), (b.x, b.y)) < (2.6 if wk.speed > 1 else 1.2)
                if scared or b.t <= 0 and rng.random() < .12:
                    x, z, y = rng.choice(self.perches)
                    b.start = b.x, b.y, b.z
                    b.goal = x + rng.uniform(-.6, .6) * (y < self.floors[0] + .3), z + rng.uniform(-.6, .6) * (y < self.floors[0] + .3), y
                    b.dur = b.t = max(1.2, math.dist(b.start, b.goal) / 6.5)
                    b.state, b.sp = "fly", 6.5
                    if scared and rng.random() < .3:
                        sim.ev("bird_call", x=b.x, y=b.y, call=birds.CALLS["pigeon"])
                    continue
            if b.state == "fly":
                k = max(0., min(1., 1 - b.t / b.dur))
                e = k * k * (3 - 2 * k)
                b.h = math.atan2(b.goal[1] - b.start[1], b.goal[0] - b.start[0])
                b.x, b.y = (p + (q - p) * e for p, q in zip(b.start[:2], b.goal[:2]))
                b.z = b.start[2] + (b.goal[2] - b.start[2]) * e + 1.1 * math.sin(math.pi * k)
                if k >= 1.:
                    b.state, b.t, b.sp, b.gy = "idle", rng.uniform(1, 6), 0., b.goal[2]
            elif b.state == "walk":
                b.x += math.cos(b.h) * .7 * dt
                b.y += math.sin(b.h) * .7 * dt
                b.sp = .7
                if b.t <= 0:
                    b.state, b.t, b.sp = "idle", rng.uniform(1, 4), 0.
            elif b.t <= 0:
                b.state, b.t = ("peck", rng.uniform(1, 3)) if b.state == "idle" else ("idle", rng.uniform(1, 4))
                if low and rng.random() < .4:
                    home = min(self.perches, key=lambda q: math.dist(q[:2], (b.x, b.y)) + 9 * abs(q[2] - b.gy))
                    b.h = math.atan2(home[1] - b.y, home[0] - b.x) if math.dist(home[:2], (b.x, b.y)) > 1.5 else rng.uniform(0, math.tau)
                    b.state, b.t = "walk", rng.uniform(.6, 1.6)


install(sys.modules[__name__], Hall)
