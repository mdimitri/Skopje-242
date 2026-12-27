"""Solo parking enforcement. The offender is a normal traffic car until the turn-in."""
import math
import random

import carbody
import carmesh
import livery
import vehicles
import pajakrig as rig
from pajak_lines import LINES

TOW = vehicles.IDS.index("Pajak Vlechna Sluzhba")
WORKER = vehicles.PED_IDS.index("Komunalec")


def near(a, b):
    return math.hypot(a.x-b[0], a.y-b[1])


def clear(w, point, radius):
    import actors
    x, y = point[:2]
    return (actors._bld_top(w, x, y) is None and
            not any(math.hypot(x-p[0], y-p[1]) < radius+.23 for p in w.points_near(x, y, radius+1)))


def empty(sim, point, h, length, width, ignore=()):
    co, si = math.cos(h), math.sin(h)
    for group in (sim.bodies, sim.traffic.cars):
        for other in group:
            if other in ignore or near(other, point) > length+12:
                continue
            x, y = other.x-point[0], other.y-point[1]
            c, s = abs(math.cos(h-other.h)), abs(math.sin(h-other.h))
            l, w = vehicles.DIMS[other.kind][:2]
            if (abs(co*x+si*y) < length+.5*(c*l+s*w) and
                    abs(co*y-si*x) < width+.5*(s*l+c*w)):
                return False
    return True


def park_site(sim, c):
    w = sim.w
    if vehicles.STYLE[c.kind] not in ("hatch", "mini", "sedan") or vehicles.DIMS[c.kind][0] > 4.35:
        return
    if not carbody.has(vehicles.IDS[c.kind]) or c.rev or c.stuck or not 1 < c.v < 14:
        return
    ahead = max(9., 1.5*c.v)
    centre = rig.offset((c.x, c.y, 0), c.h, ahead, 0)
    for step in range(4, 17):
        spot = rig.offset(centre, c.h, 0, step*.2)
        if not w._asphalt(*spot[:2]):
            break
    else:
        return
    if not empty(sim, spot, c.h, 3.2, 1.16, (c,)):
        return
    for i in (-2, 0, 2):
        for side in (-.68, .68):
            p = rig.offset(spot, c.h, i, side)
            if not clear(w, p, .56) or (w._asphalt(*p[:2]) != (side < 0)):
                return
            if side > 0 and not w.pedestrian_ground(*p[:2]):
                return
    heights = [w.ground_y(*rig.offset(spot, c.h, 0, side)[:2]) for side in (-.7, .7)]
    if abs(heights[0]-heights[1]) > .24:
        return
    return (*spot[:2], sum(heights)*.5), -math.atan2(heights[1]-heights[0], 1.4)


def berth(sim, spot, h, ignore, approach=None):
    w = sim.w
    options = [(1.12,-3.45), (6.6,-1.85), (-6.6,-1.85), (5,-3.3), (-5,-3.3)]
    if approach:
        options.extend([(-7.8,-1.85),(-7.8,-2.62),(7.8,-1.85)])
        options.sort(key=lambda pair: near(approach,rig.offset(spot,h,*pair)))
    for along, side in options:
        pos = rig.offset(spot, h, along, side)
        if approach and near(approach,pos)>4.8:
            continue
        if not empty(sim, pos, h, 4., 1.65, ignore):
            continue
        deck_ground = w.ground_y(*pos[:2])
        if abs(deck_ground-spot[2]) > .42:
            continue
        if any(not w._asphalt(*p[:2]) or abs(w.ground_y(*p[:2])-deck_ground) > .25 or not clear(w, p, .55)
               for i in range(-4, 5) for j in (-1.22, 0, 1.22)
               for p in (rig.offset(pos, h, i*.92, j),)):
            continue
        if any(not clear(w, rig.offset(rig.mix(spot, pos, k/6), h, i, j), .66)
               for k in range(1, 7) for i in (-2, -1, 0, 1, 2) for j in (-.9, 0, .9)):
            continue
        return (*pos[:2], deck_ground)


class Patrol:
    def __init__(self):
        self.rng = random.Random(24207)
        self.job = None
        self.wait = 7.

    def update(self, sim, dt):
        if sim.mp_view is not None:
            return
        if self.job:
            if self.job.step(dt):
                self.job.finish()
                self.job = None
                self.wait = self.rng.uniform(32, 79)
            return
        self.wait -= dt
        if self.wait > 0:
            return
        self.wait = 1.8
        cars = sim.traffic.cars
        focus = sim.focus()
        rect = getattr(sim, "view_rect", None)
        candidates = self.rng.sample(list(cars), min(18, len(cars)))
        if rect and self.rng.random()<.35 and hasattr(sim.w,"drive_cells"):
            import actors
            w = sim.w
            for _ in range(5):
                a = self.rng.uniform(-math.pi,math.pi)
                x,y = focus[0]+82*math.cos(a),focus[1]+82*math.sin(a)
                edges = w.drive_cells.get((int(x//w.sg),int(y//w.sg)),())
                if not edges:
                    continue
                edge = w.edges[self.rng.choice(tuple(edges))]
                if edge["len"]<42 or edge.get("bridge") or edge.get("tunnel"):
                    continue
                x,y,dx,dy = w.edge_point(edge,self.rng.uniform(12,edge["len"]-20))
                c = actors.Car()
                c.kind,c.color,c.h,c.v = self.rng.choice((0,1)),self.rng.randrange(4),math.atan2(dy,dx),6.
                lane = actors.Traffic.lanes_of(edge,1)[-1]
                c.x,c.y = x-dy*lane,y+dx*lane
                candidates.insert(0,c)
        for c in candidates:
            if not 16 < near(c, focus) < 98:
                continue
            site = park_site(sim, c)
            if not site:
                continue
            spot, roll = site
            if not any(walkable(sim.w, spot, c.h, d) for d in (1, -1)):
                continue
            seeded = c not in cars
            if seeded and any(rect[0]-24 < x < rect[2]+24 and rect[1]-24 < y < rect[3]+24
                              for x,y in ((c.x,c.y),spot[:2])):
                continue
            self.job = Incident(sim, self.rng, c, spot, roll)
            if seeded or (rect and near(c, focus) > 60 and self.rng.random() < .55 and
                    all(not (rect[0]-12 < x < rect[2]+12 and rect[1]-12 < y < rect[3]+12)
                        for x, y in ((c.x, c.y), spot[:2]))):
                j = self.job
                j.car.x, j.car.y, j.car.az = spot
                j.car.roll, j.car.empty = roll, True
                j.owner = j.person(j.errand)
                j.waypoint = 3
                j.change("complain")
                j.t = self.rng.uniform(0, j.wait)
            return


def walkable(w, spot, h, direction):
    return all(w.pedestrian_ground(*p[:2]) and clear(w, p, .24)
               for i in range(8) for p in (rig.offset(spot, h, direction*i, 1.55),))


class Incident:
    def __init__(self, sim, rng, c, spot, roll):
        import services
        self.sim, self.rng, self.spot, self.roll = sim, rng, spot, roll
        self.car = car = sim.traffic.make_body(c)
        if c in sim.traffic.cars:
            sim.traffic.cars.remove(c)
        sim.bodies.append(car)
        car.locked, car.empty, car.civic = True, False, True
        car.az = sim.w.ground_y(car.x, car.y)
        car.vx = car.vy = car.w = 0.
        self.h, self.start = c.h, rig.origin(car)
        layout = carbody.layout(vehicles.IDS[c.kind], vehicles.DIMS[c.kind][0])
        self.axles = layout["ax_f"], layout["ax_r"]
        self.half = vehicles.DIMS[c.kind][1]/2
        if carmesh.has(vehicles.IDS[c.kind]):
            wheels = carmesh.axle_spots(vehicles.IDS[c.kind])
            if len(wheels) == 2:
                self.axles = wheels[0][0], wheels[1][0]
                self.half = max(wheels[0][2], wheels[1][2])+.095
        self.dispatch = services.Job("tow", car, *spot[:2], 0)
        self.owner = self.caller = None
        self.team = []
        self.said = set()
        self.deal = rng.choice(LINES["deal"])
        self.clock = self.t = 0.
        self.stage = "park"
        self.wait = rng.uniform(5, 15)
        self.return_at = rng.choice([3, 10, 15, 20, 23, 28, 33])
        self.direction = 1 if walkable(sim.w, spot, self.h, 1) else -1
        self.shop = "продавницата"
        self.errand = self.at(self.direction*7, 1.55)
        self.pick_shop()
        self.duration = max(3., 2*math.dist(self.start, spot)/max(3., c.v))
        self.working = False
        self.purchase = rng.choice(('bread','melon','bag','bag','bread','flowers'))

    def at(self, x, z):
        return rig.offset(self.spot, self.h, x, z)

    def person(self, point, worker=False):
        import actors
        p = actors.Ped()
        p.x, p.y, p.h, p.gz = *point[:2], self.h, self.sim.w.ground_y(*point[:2])
        p.arch = WORKER if worker else self.rng.choice((0, 1, 2, 4, 7, 16, 22))
        p.mode, p.t, p.pose = "svc", 999., None
        p.shirt, p.skin = self.rng.randrange(3), self.rng.randrange(4)
        self.sim.peds.list.append(p)
        return p

    def say(self, p, key, phrase=None):
        if key in self.said:
            return
        self.said.add(key)
        name = "Газда" if p is self.owner else "Пајак" if p in self.team else "Сосед"
        self.sim.ev("shout", x=p.x, y=p.y, who=name,
                    text=phrase or self.rng.choice(LINES[key]).format(shop=self.shop))

    def move(self, p, dest, dt, pose=None, face=None, speed=1.65):
        p.pose = None
        p.phase = self.clock*1.1 % 1
        d = near(p, dest)
        if d > .08:
            p.h = math.atan2(dest[1]-p.y, dest[0]-p.x)
            step = min(speed*dt, d)
            p.x += math.cos(p.h)*step
            p.y += math.sin(p.h)*step
            p.anim += step
            p.traffic_run = speed > 3
        else:
            p.pose, p.traffic_run = pose, False
            if face is not None:
                p.h = math.atan2(face[1]-p.y, face[0]-p.x)
        return d < .24

    def change(self, stage):
        self.stage, self.t = stage, 0.

    def finish(self):
        sim = self.sim
        for p in (self.owner, self.caller, *self.team):
            if p is not None and p.mode == "svc":
                p.mode, p.pose, p.t, p.traffic_run = "walk", None, 0., False
                p.tx, p.ty = p.x, p.y
                if hasattr(sim.w,'nearest_walk_point'):
                    walk = sim.w.nearest_walk_point(p.x,p.y)
                    if walk:
                        p.e,p.s = walk
        for b in (self.car, self.dispatch.body):
            if not b or b.player_car:
                continue
            b.civic, b.locked, b.indicator, b.ctl = False, False, 0, None
            b.empty, b.service = True, False
            if b in sim.bodies and b.health > 0 and near(b, sim.focus()) > 120:
                sim.bodies.remove(b)
            if b not in sim.bodies and b.model is not None:
                sim.ev("free_model", model=b.model)

    def pick_shop(self):
        w = self.sim.w
        index = getattr(getattr(self.sim, "npc_life", None), "index", None)
        places = ((*rec[:2],cat,rec[2]) for cat in index.by_cat
                  for rec in (index.nearest_poi(cat,*self.errand[:2],max_d=12),) if rec) if index else ()
        candidates = [p for p in places if len(p) >= 4 and p[3] and
                      p[2] != "bench" and abs(p[0]-self.spot[0]) < 22 and abs(p[1]-self.spot[1]) < 22]
        for x, y, _, name, *_ in sorted(candidates, key=lambda p: math.dist(p[:2], self.errand[:2])):
            if math.dist((x, y), self.errand[:2]) > 12:
                continue
            self.shop = str(name)
            for i in range(1, 21):
                p = rig.mix(self.errand, (x, y, 0), i/20)
                if not clear(w, p, .34) or not w.pedestrian_ground(*p[:2]):
                    break
                self.errand = p
            break

    def step(self, dt):
        sim, car, j = self.sim, self.car, self.dispatch
        self.clock += dt
        self.t += dt
        t = self.t
        truck = j.body
        if (car.health <= 0 or car.player_car or (truck and (truck.health <= 0 or truck.player_car))
                or near(car, sim.focus()) > 260 or (self.clock > 210 and not self.working)):
            return True
        if self.stage == "depart":
            car.x, car.y, car.az = rig.cargo(self.spot, truck, 45)
            car.h, car.pitch, car.roll = truck.h, truck.pitch, truck.roll
            if near(truck,sim.focus()) > 170:
                return True
            if len(j.path)<2 or near(truck,j.path[-1]) < 10 or sim.services._ctl(j,dt,10.,False):
                goal = sim.services._spawn_node(truck.x,truck.y,200,350)
                if goal:
                    j.path = sim.services.route(truck.x,truck.y,*goal[:2])
                    j.pi = 1
                else:
                    return True
            return False
        car.indicator = 2
        if self.stage == "park":
            u = min(1., t/self.duration)
            f = 1-(1-u)**2
            car.az = rig.mix(self.start, self.spot, f)[2]
            lateral = (self.spot[1]-self.start[1])*math.cos(self.h)-(self.spot[0]-self.start[0])*math.sin(self.h)
            longitudinal = (self.spot[0]-self.start[0])*math.cos(self.h)+(self.spot[1]-self.start[1])*math.sin(self.h)
            car.x,car.y,_ = rig.offset(self.start,self.h,longitudinal*f,lateral*rig.ease(f,0,1))
            car.h = self.h+math.atan2(lateral*6*f*(1-f),longitudinal)
            car.vx = math.cos(car.h)*2*(1-u)*longitudinal/self.duration
            car.vy = math.sin(car.h)*2*(1-u)*longitudinal/self.duration
            car.roll = self.roll*rig.ease(f, .6, .35)
            car.wheel = .29*math.sin(math.tau*f)
            if u == 1:
                self.change("exit")
            return
        if self.stage == "exit":
            car.door = rig.ease(t, 0, .6)-rig.ease(t, 1.4, .55)
            if t > .65 and not self.owner:
                self.owner = self.person(self.at(.22, -1.24))
                self.say(self.owner, "park")
            if t > 2:
                car.empty = True
                self.change("complain")
            return
        if not self.owner or self.owner.mode != "svc":
            return True
        if self.stage == "board":
            self.say(self.owner, "lost")
            self.move(self.owner, self.errand, dt)
        elif not self.working or t < self.return_at:
            d = self.direction
            route = (self.at(d*2.7,-1.34), self.at(d*2.7,1.55), self.at(d*7,1.55), self.errand)
            k = getattr(self, "waypoint", 0)
            if self.move(self.owner, route[k], dt, "call") and k < 3:
                self.waypoint = k+1
        elif t < self.return_at+10:
            if self.move(self.owner, self.at(3.55*self.direction,1.67), dt, "argue", rig.origin(truck), 4.7):
                self.say(self.owner, "run")
                if t > self.return_at+4:
                    self.say(self.owner, "offer", self.deal[0])
                if t > self.return_at+6:
                    self.say(self.team[0], "no", self.deal[1])
        else:
            self.say(self.owner, "lost")
            self.move(self.owner, self.errand, dt)
        if self.stage == "complain":
            if t < self.wait:
                return
            if not self.caller:
                candidates = [p for p in sim.peds.list if p.mode == "walk" and not p.remote
                              and p.arch not in vehicles.RIDERS and near(p,self.spot)<8
                              and (p.y-car.y)*math.cos(self.h)-(p.x-car.x)*math.sin(self.h)>1]
                if candidates:
                    self.caller = self.rng.choice(candidates)
                    self.caller.mode = "svc"
                    self.caller.vx = self.caller.vy = 0.
                else:
                    self.caller = self.person(self.at(self.direction*6, 1.55))
            u = t-self.wait
            if self.caller.mode != "svc":
                return True
            self.move(self.caller, self.at(2.65*self.direction,1.16), dt,
                      "call" if u > 5 else "argue", self.spot)
            for delay, key in ((2,"angry"), (5,"call"), (8,"report")):
                if u > delay:
                    self.say(self.caller, key)
            if u > 10:
                self.say(self.caller, "plate", "Таблицата е "+livery.plate_number(car.kind,car.color))
            if u > 12:
                self.caller.pose = None
                self.dest = berth(sim, self.spot, self.h, (car,))
                if not self.dest:
                    return True
                self.change("dispatch")
        elif self.stage == "dispatch":
            ok = sim.services._spawn_vehicle(j, TOW, *self.dest[:2])
            if ok is False:
                return True
            if ok:
                truck = j.body
                truck.locked, truck.fade, truck.siren = True, 0., False
                j.path.append((*self.dest[:2], 3.))
                self.change("drive")
        elif self.stage == "drive":
            truck.fade = rig.ease(t, 0, 1.45)
            if t > 4 and truck.speed < 1 and near(truck, self.spot) < 13 and near(truck,self.dest)>4:
                self.stall = getattr(self,"stall",0.)+dt
                if self.stall > 1:
                    alt = berth(sim,self.spot,self.h,(car,truck),truck)
                    if alt:
                        self.dest = alt
                    self.stall = 0.
            if near(truck, self.dest) > 4.8:
                sim.services._ctl(j, dt, min(10., near(truck,self.dest)*.78), False)
                return t > 65
            if not empty(sim, self.dest, self.h, 3.8, 1.38, (truck, car)):
                truck.ctl = (0., 0., True)
                return t > 65
            self.approach, self.heading = rig.origin(truck), truck.h
            truck.civic = True
            truck.vx = truck.vy = truck.w = 0.
            self.change("align")
        elif self.stage == "align":
            u = rig.ease(t, 0, 2.5)
            truck.x, truck.y, truck.az = rig.mix(self.approach, self.dest, u)
            truck.h = self.heading+math.remainder(self.h-self.heading, math.tau)*u
            truck.fade = 1.
            truck.pitch *= 1-u
            truck.roll *= 1-u
            if u == 1:
                truck.indicator = 2
                self.team = [self.person(rig.offset(self.dest, self.h, 2.3, side*1.52), True)
                             for side in (-1, 1)]
                self.access = []
                dx, dy = truck.x-car.x, truck.y-car.y
                if dx*math.cos(self.h)+dy*math.sin(self.h) > 4:
                    # Clear the truck bed along the pavement before stepping around the bonnet.
                    self.access = [self.at(2.72, 0), self.at(2.72, -1.42)]
                self.say(self.caller, "arrive")
                self.working = True
                self.change("lift")
        elif self.stage == "lift":
            if any(p.mode != "svc" for p in self.team):
                return True
            op, helper = self.team
            self.move(op, rig.offset(self.dest, self.h, .46,-1.8), dt, "operate", self.spot)
            wheels = rig.points(self.spot, self.h, self.axles, self.half)
            if self.access:
                if self.move(helper, self.access[0], dt, speed=2.45):
                    self.access.pop(0)
            elif t < 19:
                i = min(3, max(0, int((t-8)/2.65)))
                k = rig.WHEELS[i]
                wheel = wheels[k]
                goal = rig.offset(wheel, self.h, 0, -.54 if k < 2 else .54)
                rounding = i == 2 and t < 14.9
                if rounding:
                    goal = self.at(2.58, -1.32 if t < 13.81 else 1.32)
                if self.move(helper, goal, dt, None if rounding else "reach", wheel, 2.75):
                    helper.phase = min(1., max(0., 1-abs(t-(9.75+i*2.65))))
            else:
                self.move(helper, self.at(-2.44, 1.93), dt, "flag", self.spot, 3.)
            for when, who, key in ((10, helper,"rig"), (19,helper,"up"), (25,self.caller,"watch"), (32,op,"down")):
                if t > when:
                    self.say(who, key)
            if t >= 20 and car in sim.bodies:
                sim.bodies.remove(car)
            car.x, car.y, car.az = rig.cargo(self.spot, truck, t)
            car.roll = self.roll*(1-rig.ease(t,20,1))
            if t > 42:
                self.change("board")
        elif self.stage == "board":
            for p, side in zip(self.team, (-1, 1)):
                self.move(p, rig.offset(self.dest, self.h, 2.3, side*1.52), dt, speed=2.6)
            if t > 5:
                for p in self.team:
                    if p in sim.peds.list:
                        sim.peds.list.remove(p)
                truck.civic, truck.indicator = False, 0
                sim.services._graph()
                nodes = [p for p in sim.services._nodes.values() if 180 < near(truck, p) < 280]
                j.path = sim.services.route(truck.x, truck.y, *self.rng.choice(nodes)) if nodes else []
                j.pi = 1
                self.change("depart")

    def draw(self, rl, grips):
        for p in (self.caller,self.owner,*self.team):
            if not p or not grips.get(id(p)):
                continue
            x,y,z = grips[id(p)][0]
            if p.pose == "call":
                rl.draw_cube(rl.Vector3(x,y,z),.067,.14,.026,rl.Color(33,39,45,255))
            elif p.pose == "operate":
                rl.draw_cube(rl.Vector3(x,y,z),.17,.085,.24,rl.DARKGRAY)
                for i in (-1,1):
                    rl.draw_sphere(rl.Vector3(x+i*.044,y+.055,z),.026,rl.RED if i<0 else rl.GREEN)
            elif p is self.owner and p.pose == "argue":
                rl.draw_cube(rl.Vector3(x,y-.07,z),.088,.18,.012,rl.RAYWHITE)
        p = self.owner
        if p and self.working and (self.stage == "lift" and self.t>=self.return_at or self.stage in ("board","depart")):
            x,z,y = rig.offset((p.x,p.y,p.gz or 0.),p.h,.06,-.34,.66)
            if self.purchase == "melon":
                rl.draw_sphere(rl.Vector3(x,y,z),.18,rl.Color(52,113,43,255))
            else:
                rl.draw_cube(rl.Vector3(x,y-.11,z),.23,.29,.145,rl.Color(207,173,116,255))
                if self.purchase == "bread":
                    rl.draw_cylinder_ex(rl.Vector3(x,y,z),rl.Vector3(x+.08,y+.28,z),.066,.05,9,rl.Color(183,109,42,255))
                elif self.purchase == "flowers":
                    for i in range(5):
                        rl.draw_sphere(rl.Vector3(x+.08*math.sin(i*2),y+.08,z+.08*math.cos(i*2)),.058,rl.RED)
        b = self.dispatch.body
        if b:
            t = self.t if self.stage == "lift" else 45 if self.working else 0
            rig.draw(rl, b, self.spot, self.axles, self.half, t, self.clock, self.roll)
