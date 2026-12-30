"""player.js and performer.js over a real city: how the pigeon walks, hops, flies and lands. No drawing.
Lengths are the model's centimetres; self.floor(x, z, y) gives the height underfoot and self.wall(x, z, y) whether that spot is solid."""
import math
import random

import numpy as np

from .bird import D2R, KEYS, MOVES, clamp, noise, ss, zero

NECK_YAW, NECK_UP, NECK_DOWN = 165, 78, -88
G, STALL, CRUISE, MAXV = 981, 420, 1300, 3600
THRUST = .36
STEP = 16                                                       # a kerb the bird simply walks up
CEILING = 45000
REACH, DWELL, LOOSE = 3400., .55, 5.                               # cm; seconds; degrees of mouse that let go of an ordinary landing spot
SNAP, SEEN = 9., 24.                                             # degrees from the middle of the view: the view holds on to a perch; a perch is marked
# what a pigeon does when nobody tells it what to do: how often, and the gestures it picks from
RESTLESS = {"look": 5, "peck": 3, "talk": 2.6, "shuffle": 2.2, "wander": 1.6, "ruffle-and-shake": .7, "preen-left-wing": .7, "scratch-head": .5,
            "stretch-left-wing-and-leg": .35, "yawn": .2, "bow-and-coo": .3}
TURNS = {"yaw", "pitch", "roll", "ryaw", "hyaw", "hpitch", "hroll"}
sin, cos, tau, pi = math.sin, math.cos, math.tau, math.pi


def lerp(a, b, t):
    return a+(b-a)*t


def wrap(a):
    return (a+180) % 360-180


def sign(x):
    return 1 if x > 0 else -1 if x < 0 else 0


def hump(x):
    return sin(pi*clamp(x))


def win(t, a, b, r=.15):
    return ss(a, a+r, t)*(1-ss(b-r, b, t))


def swing(u, lift):
    """Toes peel off, bunch while passing, open before touchdown."""
    return {"py": lift*max(0, sin(pi*min(1, u*1.04)**.85))**1.1, "pp": -62*(1-ss(0, .55, u))-26*win(u, .05, .75, .3)+16*win(u, .6, 1, .18),
            "te": 58*(1-ss(0, .22, u))+14*win(u, .62, 1, .16), "cu": .95*win(u, .06, .74, .26), "ts": win(u, .62, 1.3, .25)}


class Smooth:
    """After cut() the pose carries on from where it was, with its speed, and settles into the new motion like a damped spring."""
    def __init__(self):
        self.out, self.want, self.w = None, False, 0

    def apply(self, c, dt):
        keys = KEYS+["Hx", "Hy", "Hz"]
        c["Hx"], c["Hy"], c["Hz"] = c["H"]
        if self.out is None:
            self.out = {k: c[k] for k in keys}
            self.vel, self.off, self.ov = ({k: 0. for k in keys} for _ in range(3))
        o, off, ov, vel = self.out, self.off, self.ov, self.vel
        if self.want:
            self.want = False
            self.w = 6 if abs(o["alt"]-c["alt"]) > 8 or abs(o["air"]-c["air"]) > .5 else 11
            for k in keys:
                x = o[k]-c[k]
                off[k] = x = wrap(x) if k in TURNS else x
                lim = abs(x)*6+(40 if k in TURNS else 4)
                ov[k] = clamp(vel[k], -lim, lim)
        w = self.w
        e = math.exp(-w*dt)
        for k in keys:
            x = off[k]
            if x or ov[k]:
                a = ov[k]+w*x
                off[k] = x = (x+a*dt)*e
                ov[k] = (ov[k]-w*a*dt)*e
                if abs(x)+abs(ov[k]) < 1e-4:
                    off[k] = ov[k] = x = 0.
            v = c[k]+x
            if dt > 0:
                d = v-o[k]
                vel[k] = (wrap(d) if k in TURNS else d)/dt
            o[k] = c[k] = v
        c["H"] = c["Hx"], c["Hy"], c["Hz"]
        return c


class Foot:
    def __init__(self, x, z, yaw):
        self.x, self.z, self.y, self.yaw, self.k, self.dur = x, z, 0., yaw, -1, .2
        self.x0, self.z0, self.yaw0 = x, z, yaw


class Player:
    def __init__(self, meta, floor, wall, wet=lambda x, z, y: False, bounds=(1e9, 1e9), magnet=lambda x, z, y: None, rng=None, perches=lambda x, z: ()):
        self.meta, self.floor, self.wall, self.wet, self.bounds, self.magnet, self.perches = meta, floor, wall, wet, bounds, magnet, perches
        self.rng = rng or random.Random()
        self.hx, self.hy = meta["head"][:2]
        self.ft = {T: meta["leg"][T]["ft"] for T in "LR"}
        self.heard = []                                          # (sound, loudness, pitch) made since the last look
        self.over = []                                           # gestures on top: [name, seconds]
        self.time = 0.
        self.place(0, 0, 0, 0)

    def place(self, x, y, z, heading):
        self.x, self.y, self.z, self.heading = map(float, (x, y, z, heading))
        self.yaw = self.pitch = 0.
        self.mode, self.label = "ground", "Стои"
        self.v = self.gamma = self.bank = self.lift = self.phase = self.airT = self.vy = self.wing = self.t = self.sink = 0.
        self.landT, self.crouchT, self.holdT, self.man = 9., -1, -1, None
        self.smooth, self.s = Smooth(), {}
        self.head = [x, 0, z]
        self.headFrom, self.thrust, self.thrustT = list(self.head), 1, .1
        self.view, self.bump, self.over = None, 0., []
        self.aim = self.mark = self.perch = None                 # the thin perch it flies to, the one it looks at, the one it holds
        self.rest, self.look, self.pull, self.push, self.twist, self.tilt, self.rail, self.magnetism = 0., 0., [0., 0.], 0., 0., 0., False, 1.
        self.bob = None
        self.dwell, self.ray, self.place_, self.soft, self.ready = 0., None, None, False, 0.         # how long it has looked at one landable place, the search for it, landing there
        self.stalled = False
        self.wheel = 0.                                          # the A and D keys, winding in and out like the wheel of a car
        self.lively, self.lean = 1., 1.                          # sliders: how restless, how far the view leans into a turn
        self.ground_y = self.y
        self.still, self.next, self.talk, self.glances, self.glance, self.todo = 0., 1., 4., [], [0., 0., 0.], None
        self.plant()
        hx, _, hz = self.world(self.hx, 0)
        self.head = [hx, self.hy, hz]

    def dir(self):
        return cos(self.heading), -sin(self.heading)

    def world(self, x, z):
        c, s = cos(self.heading), sin(self.heading)
        return self.x+x*c+z*s, 0, self.z-x*s+z*c

    def local(self, x, z):
        c, s = cos(self.heading), sin(self.heading)
        x, z = x-self.x, z-self.z
        return x*c-z*s, x*s+z*c

    def home(self, T):
        f = self.ft[T]
        x, _, z = self.world(f[0], f[2]*.84)
        return x, z

    def plant(self):
        self.feet = {T: Foot(*self.home(T), self.heading) for T in "LR"}

    def carry(self, x0, z0, x1, z1, turn, up):
        """What the bird stands on went from (x0, z0) to (x1, z1), turned and rose."""
        c, s = cos(turn), sin(turn)

        def at(x, z):
            x, z = x-x0, z-z0
            return x1+x*c-z*s, z1+x*s+z*c
        self.x, self.z = at(self.x, self.z)
        self.heading -= turn
        for f in self.feet.values():
            (f.x, f.z), (f.x0, f.z0) = at(f.x, f.z), at(f.x0, f.z0)
            f.yaw -= turn
            f.yaw0 -= turn
        for h in (self.head, self.headFrom):
            h[0], h[2] = at(h[0], h[2])
        self.y += up
        self.ground_y += up
        if self.mode == "land":
            self.ld["y"] += up

    def settle(self, dt, rate):
        """Onto the middle of a lamp post, a pole or somebody's head."""
        m = self.magnet(self.x, self.z, self.y)
        if m:
            k = 1-math.exp(-rate*dt)
            self.x += (m[0]-self.x)*k
            self.z += (m[1]-self.z)*k
        return m

    def to(self, k, target, rate, dt):
        c = self.s.get(k, target)
        c = self.s[k] = c+(target-c)*(1-math.exp(-rate*dt))
        return c

    def move(self, d):
        """Slide along walls. Returns how much of the way was free (1 = all)."""
        dx, dz = self.dir()
        dx, dz = dx*d, dz*d
        n = max(1, math.ceil(abs(d)/20))
        gone, r = 0., 13*(sign(d) or 1)
        fx, fz = cos(self.heading)*r, -sin(self.heading)*r
        hx, hz = self.bounds
        for _ in range(n):
            x, z = clamp(self.x+dx/n, -hx, hx), clamp(self.z+dz/n, -hz, hz)
            if not self.wall(x+fx, z+fz, self.y):
                self.x, self.z = x, z
                gone += 1
            elif not self.wall(x+fx, self.z, self.y) and not self.wall(x, self.z, self.y):
                self.x = x
                gone += abs(dx)/(abs(dx)+abs(dz)+1e-9)*.8
            elif not self.wall(self.x, z+fz, self.y) and not self.wall(self.x, z, self.y):
                self.z = z
                gone += abs(dz)/(abs(dx)+abs(dz)+1e-9)*.8
            else:
                break
        self.ground_y = float(self.floor(self.x, self.z, self.y+(STEP if self.mode == "ground" else 25)))
        return gone/n

    def sound(self, name, vol=1., pitch=1.):
        self.heard.append((name, vol, pitch))

    def play(self, name):
        self.over = [o for o in self.over if o[0] != name]
        self.over.append([name, 0.])
        self.smooth.want = True

    def update(self, dt, inp):
        self.t += dt
        self.time += dt
        c = zero()
        c["H"] = None
        yaw = self.yaw+inp["yaw"]
        over = yaw-sign(yaw)*NECK_YAW if abs(yaw) > NECK_YAW else 0
        self.yaw = clamp(yaw, -NECK_YAW, NECK_YAW)
        if self.mode == "ground" and over:                       # past the neck's limit small steps turn the body
            self.heading += over*D2R
        back = ss(110, 165, abs(self.yaw))
        self.pitch = clamp(self.pitch+inp["pitch"], lerp(NECK_DOWN, -55, back), lerp(NECK_UP, 40, back))
        self.twist = over
        key = inp["left"]-inp["right"]
        self.wheel += (key-self.wheel)*(1-math.exp(-(3.2 if key else 6.7)*dt))
        if abs(self.wheel) < .004 and not key:
            self.wheel = 0.
        self.seek(dt, inp)
        was = self.mode
        {"ground": self.ground, "jump": self.jump, "grab": self.grab, "perch": self.perched}.get(was, self.air)(dt, inp, c)
        if c["H"] is None:                                       # the head rides on the body in the air
            a, r, y = (c["pitch"]+self.meta["posture"])*D2R, c["roll"]*D2R, self.hy-11
            y, z = y*cos(r), y*sin(r)
            c["H"] = self.hx*cos(a)-y*sin(a)+c["x"], 11+self.hx*sin(a)+y*cos(a)+c["y"], z+c["z"]
        if was != self.mode:
            self.smooth.want = True
        c["hyaw"] += self.yaw
        c["hpitch"] += self.pitch
        c["st"] = -.75 if self.man else .25
        self.fidget(dt, inp, c)
        self.gestures(dt, c)
        if was in ("ground", "perch") and self.v < 3:            # breathing
            c["puff"] += .035*sin(tau*self.time*.75)
        k = math.floor(self.time/2.7)
        u = self.time-k*2.7-float(noise(k))*1.8
        if 0 < u < .2 and was in ("ground", "perch"):                       # no blinking in the air
            c["blL"] += hump(u/.2)
            c["blR"] += hump(u/.2)
        return self.smooth.apply(c, dt)

    def fidget(self, dt, inp, c):
        """Never quite still: quick glances, a peck, a shuffle, a mutter; in the air it keeps looking about and calls."""
        rng, perch = self.rng, self.mode == "perch"
        ground = perch or self.mode == "ground"
        busy = any(v for k, v in inp.items() if k not in ("yaw", "pitch")) or abs(inp["yaw"])+abs(inp["pitch"]) > .4
        self.still = 0. if busy or not ground else self.still+dt
        if busy:
            self.todo = None
        self.next -= dt*self.lively
        self.talk -= dt*self.lively
        if self.talk < 0:
            self.talk = rng.uniform(7, 16) if self.still > 1 else rng.uniform(9, 22)
            self.sound(rng.choice(("murmur", "murmur", "grunt")), rng.uniform(.35, .6), rng.uniform(.92, 1.1))
        if self.next < 0 and not self.over and not self.man:
            idle = self.still > .9
            what = rng.choices(list(RESTLESS), RESTLESS.values())[0] if idle else "look"
            self.next = rng.uniform(.7, 2.4) if idle else rng.uniform(1.6, 4.5)
            if what == "look":
                wide, tall = (62, 26) if idle else (24, 9) if ground else (34, 14)
                side = rng.choice((-1, 1))
                for _ in range(rng.randint(1, 4 if idle else 2)):
                    self.glances.append((rng.uniform(.3, 1.1), side*rng.uniform(.3, 1)*wide, rng.uniform(-1, .7)*tall, rng.uniform(-1, 1)*(16 if idle else 7)))
                    side = -side if rng.random() < .7 else side
                self.glances.append((.05, 0, 0, 0))
            elif what == "talk":
                self.sound(rng.choice(("coo", "murmur", "murmur", "grunt")), rng.uniform(.5, .8), rng.uniform(.93, 1.08))
            elif perch and what in ("shuffle", "wander"):
                self.bob = [rng.uniform(.9, 2.)]
            elif perch and what == "stretch-left-wing-and-leg":
                self.play("ruffle-and-shake")
            elif what == "shuffle":
                self.todo = ["turn", rng.uniform(.25, .5), rng.choice((-1, 1))*rng.uniform(40, 95)]
            elif what == "wander":
                self.todo = ["step", rng.uniform(.4, 1.1), 1]
            else:
                self.play(what)
                if what == "peck":
                    self.next = rng.uniform(.5, 1.1)             # rarely just one
        if self.todo:                                            # small steps, but never over an edge; the view stays where it was
            q = self.todo
            q[1] -= dt
            if q[0] == "turn":
                self.heading += q[2]*D2R*dt
                self.yaw = clamp(self.yaw-q[2]*dt, -NECK_YAW, NECK_YAW)
            if q[1] <= 0:
                self.todo = None
        if self.glances:
            q = self.glances[0]
            aim = q[1:]
            self.glances[0] = (q[0]-dt, *aim)
            if q[0] <= dt:
                self.glances.pop(0)
        else:
            aim = (0, 0, 0)
        k = 1-math.exp(-(17 if ground else 9)*dt)                # birds look in jerks
        self.glance = [a+(b-a)*k for a, b in zip(self.glance, aim)]
        for key, a in zip(("hyaw", "hpitch", "hroll"), self.glance):
            c[key] += a

    def stroll(self):
        """Walking by itself, as long as there is floor ahead."""
        if not self.todo or self.todo[0] != "step":
            return False
        d = self.dir()
        ok = all(abs(self.floor(self.x+d[0]*r, self.z+d[1]*r, self.y+STEP)-self.y) < 6 for r in (10, 22))
        if not ok:
            self.todo = None
        return ok

    def gestures(self, dt, c):
        for o in self.over:
            dur, frames = MOVES[o[0]]
            o[1] += dt
            f = min(o[1]*30, len(frames)-1.001)
            i = int(f)
            pose = frames[i]+(frames[i+1]-frames[i])*(f-i)
            for k, v in zip(KEYS, pose.tolist()):
                if v:
                    c[k] += v
        n = len(self.over)
        self.over = [o for o in self.over if o[1] < MOVES[o[0]][0]]
        if len(self.over) < n:
            self.smooth.want = True

    def steer(self, dt, rate, most):
        d = clamp(self.yaw*rate, -most, most)*dt
        if abs(d) > abs(self.yaw):
            d = self.yaw
        self.heading += d*D2R
        self.yaw -= d
        return d/dt if dt else 0

    def ground(self, dt, inp, c):
        run = inp["fast"] and inp["fwd"]
        want = self.v if self.crouchT >= 0 else (82 if run else 26) if inp["fwd"] else -13 if inp["back"] else 17 if self.stroll() else 0
        self.v += clamp(want-self.v, -(90 if self.v > 40 else 160)*dt, 160*dt)
        turn = self.steer(dt, 5, 260) if inp["fwd"] and not inp["free"] else 0
        self.heading += self.wheel*150*D2R*dt
        turn += self.wheel*150
        free = self.move(self.v*dt)
        if free < .3:
            self.v *= math.exp(-20*dt)
        if self.landT < 1.2 and abs(self.v) < 20:
            self.settle(dt, 6)
        drop = self.y-self.ground_y
        if drop > 30:                                            # over the edge: flutter down
            self.mode, self.vy, self.gamma, self.bank, self.wing, self.man, self.view = "jump", 0, 0, 0, 0, None, None
            self.holdT = -1
            self.s.update(amp=1, spread=.8, leg=0)
            self.crouchT = -1
        self.y += (self.ground_y-self.y)*(1-math.exp(-22*dt)) if drop <= 30 else 0
        d, av = self.dir(), abs(self.v)
        moving = av > 3
        runK = ss(40, 70, av)
        T = lerp(lerp(.62, .46, ss(8, 26, av)), .27, runK)
        duty = lerp(.62, .43, runK)
        reach, sg = max(.6, av*duty*T/2), sign(self.v) or 1

        # step clock: every half cycle one foot lifts and the head thrusts forward
        if moving:
            a = math.floor(self.phase*2)
            self.phase += dt/T
            b = math.floor(self.phase*2)
            if b != a:
                self.start("R" if b % 2 else "L", (1-duty)*T)
                self.headFrom, self.thrust, self.thrustT = list(self.head), 0, THRUST*T/2
        else:
            worst, e = None, 0
            for S, f in self.feet.items():
                h = self.home(S)
                x = math.hypot(f.x-h[0], f.z-h[1])+abs(wrap((f.yaw-self.heading)/D2R))*.07
                if f.k >= 0:
                    e = 99
                elif x > max(e, 1.2):
                    e, worst = x, S
            if worst and e < 99:
                self.start(worst, .17)
        for S, f in self.feet.items():
            sd = 1 if S == "R" else -1
            if f.k >= 0:
                f.k += dt/f.dur
                k = min(f.k, 1)
                hx, hz = self.home(S)
                lead = (1-k)*f.dur*self.v+(reach*sg if moving else 0)
                o = swing(k, lerp(1.7, 2.9, clamp(av/50))*(1 if moving else .7))
                e = ss(0, .94, k)
                f.x, f.z, f.y = lerp(f.x0, hx+d[0]*lead, e), lerp(f.z0, hz+d[1]*lead, e), o["py"]
                f.yaw = f.yaw0+wrap((self.heading+turn*D2R*.1-f.yaw0)/D2R)*D2R*ss(0, .9, k)
                if f.k >= 1:
                    f.k, f.y = -1, 0
                    self.sound("step", .45+.5*clamp(av/90))
            else:
                k = ss(.35, 1.05, clamp((self.ft[S][0]-self.local(f.x, f.z)[0])/3.9)*(sg > 0))
                o = {"pp": -60*k, "te": 56*k, "cu": 0, "ts": 1-k}
                f.y = .8*k
            lx, lz = self.local(f.x, f.z)
            c["px"+S], c["pz"+S], c["py"+S] = lx-self.ft[S][0], lz-self.ft[S][2], f.y
            c["pw"+S] = wrap((f.yaw-self.heading)/D2R)
            for q in ("pp", "te", "cu", "ts"):
                c[q+S] += o[q]
            if f.k >= 0:
                c["roll"] += sd*-3.4*hump(f.k)
                c["z"] += sd*-.45*hump(f.k)
        # body
        self.landT += dt
        ab, sp, mv = win(self.landT, 0, .55, .16), self.to("run", runK, 8, dt), self.to("mv", float(moving), 10, dt)
        c["y"] += -.75*mv-.5*sp+.3*mv*cos(self.phase*4*pi)-2.8*ab
        c["pitch"] += -8*sp+1.2*mv*sin(self.phase*4*pi)-6*ab
        c["ty"] += -3*mv*cos(self.phase*tau)
        c["roll"] += clamp(turn*-.02, -4, 4)
        c["fan"] += .5*ab
        # head: held still over the ground, then a quick thrust to the next spot; running birds stop bobbing
        m = max(0, self.v*T/2*(1-THRUST)/2)*(1-runK)
        gx, _, gz = self.world(self.hx, 0)
        goal = [gx+d[0]*m, self.hy-.5*mv, gz+d[1]*m]

        def pull(k):
            self.head = [lerp(a, b, k) for a, b in zip(self.head, goal)]
        if moving and runK < .95:
            if self.thrust < 1:
                self.thrust = min(1, self.thrust+dt/self.thrustT)
                k = ss(0, 1, self.thrust)
                self.head = [lerp(a, b, k) for a, b in zip(self.headFrom, goal)]
                self.head[1] -= .28*hump(self.thrust)
            if runK > 0:
                pull(runK)
        else:
            pull(1-math.exp(-14*dt))
        far = math.dist(self.head, goal)
        if far > 5:
            pull(1-5/far)
        hx, hz = self.local(self.head[0], self.head[2])
        down, behind = ss(-25, -80, self.pitch), ss(90, 165, abs(self.yaw))
        c["H"] = hx+1.6*down-1.1*behind, self.head[1]-1.2*down+.5*behind, hz
        # space: crouch, then leap; keep holding it to take off
        if self.mode == "ground" and (inp["up"] or inp["tap"]) and self.crouchT < 0:
            self.crouchT = self.holdT = 0
        if self.crouchT >= 0:
            self.crouchT += dt
            k = ss(0, .11, self.crouchT)
            c["y"] -= 3*k
            c["pitch"] += 5*k
            for S in "LR":
                c["f"+S], c["fl"+S] = .7*k, 45*k
            self.holdT = self.holdT+dt if inp["up"] and self.holdT >= 0 else -1
            if self.crouchT > .1:
                self.mode, self.crouchT, self.vy, self.gamma, self.bank, self.wing, self.man, self.view = "jump", -1, 290, 0, 0, 0, None, None
                self.s.update(amp=1, spread=.8, leg=0)
        elif self.landT < .4:
            k = 1-ss(.05, .4, self.landT)
            for S in "LR":
                c["f"+S], c["fl"+S], c["wr"+S] = k, 38*k, .4*(1-k)
        if run:
            for S in "LR":
                c["f"+S] = max(c["f"+S], .04*sp)
        self.label = ("Скока" if self.crouchT >= 0 or self.mode == "jump" else "Слетува" if self.landT < .45 else ("Се врти" if turn else "Стои") if not moving
                      else "Назад" if self.v < 0 else "Трча" if runK > .5 else "Шета")

    def start(self, S, dur):
        f = self.feet[S]
        f.k, f.dur, f.x0, f.z0, f.yaw0 = 0, dur, f.x, f.z, f.yaw

    def jump(self, dt, inp, c):
        """A tap of space is a fluttering hop over an obstacle; held for a second it turns into flight."""
        if inp["tap"]:
            self.holdT = 0
        self.holdT = self.holdT+dt if inp["up"] and self.holdT >= 0 else -1
        held = self.holdT >= 0
        if held:
            self.vy += (170-self.vy)*(1-math.exp(-3*dt))
        else:
            self.vy = max(self.vy-(620 if self.vy > 0 else 480)*dt, -260)      # the wings keep a long drop gentle
        want = (260 if inp["fast"] else 150) if inp["fwd"] else -60 if inp["back"] else 0
        self.v += clamp(want-self.v, -300*dt, 500*dt)
        turn = 0 if inp["free"] else self.steer(dt, 4, 200)
        self.heading += self.wheel*150*D2R*dt
        turn += self.wheel*150
        self.y += self.vy*dt
        if self.move(self.v*dt) < .3:
            self.v *= math.exp(-12*dt)
        h = self.y-self.ground_y
        down = ss(26, 3, h) if self.vy < 0 else 0
        self.wing_pose(dt, c, 8, 62 if held or self.vy > 0 else 40, 1, 0, 0, 14, 5, 20)
        c["air"] = 1
        c["pitch"] = self.to("hop", clamp(self.vy*.07, -10, 22)+14*down, 9, dt)
        c["roll"] = clamp(turn*-.05, -10, 10)
        c["fan"], c["tp"] = self.to("fan", .55, 8, dt), self.to("tp", 8, 6, dt)
        tu = self.to("leg", .6*(1-down), 9, dt)
        for S in "LR":
            c["tu"+S], c["px"+S], c["pp"+S], c["te"+S], c["ts"+S] = tu, 1.6*down, 20*down, 20*down, 1.3*down
        self.flight_head(dt, c)
        self.label = "Скока"
        if self.holdT >= 1:
            self.take_off()
            self.airT = .25
            self.lift = self.vy-self.v*sin(32*D2R)
        elif h <= 0 and self.vy < 0:
            self.touch(c)

    def take_off(self):
        self.v = max(self.v, 120)
        self.mode, self.holdT, self.airT, self.gamma, self.sink, self.lift, self.man = "air", -1, 0, 32, 0, 60, None

    def touch(self, c):
        self.y = self.ground_y
        if self.wet(self.x, self.z, self.y):                     # no duck: straight up again
            self.sound("splat", .9, .7)
            self.take_off()
            self.v = 260
            self.label = "Вода!"
            self.smooth.want = True
            return
        for t in self.perches(self.x, self.z) if self.magnetism > 0 else ():     # came down on something thin: hold on to it
            if abs(t[1]-self.y) < 30 and math.hypot(t[0]-self.x, t[2]-self.z) < 30:
                self.soft = False
                self.reach_for(t)
                return
        self.mode, self.vy, self.landT, self.gamma = "ground", 0, 0, 0
        self.plant()
        x, _, z = self.world(self.hx, 0)
        self.head, self.thrust, self.view = [x, self.hy+c["hy"], z], 1, None
        self.sound("touch", .8)

    def air(self, dt, inp, c):
        self.airT += dt
        if self.mode == "land":
            return self.landing(dt, inp, c)
        launching, flap_in = self.airT < .85, inp["fwd"] or inp["up"]
        turn, freq, amp, spread, wrist, sweep, dihedral, fan, tilt, leg, tips, beat = 0, 5, 0, 1, 0, 0, 8, .08, 0, 1, 5, 14
        if not self.man:
            if inp["rollL"] or inp["rollR"]:
                self.man = ["roll", 0, .72, -1 if inp["rollL"] else 1]
            elif inp["tumble"]:
                self.man = ["tumble", 0, .85, 1]
            if self.man:
                self.sound("whoosh", .7)
        aim = self.aim
        hover = inp["hover"] or (inp["back"] and self.v < 330)
        dive, spin = inp["fast"] and not hover and aim is None, inp["spin"] and not hover
        # attitude follows the eyes unless free look is held
        target = self.gamma if inp["free"] else self.pitch
        if launching:
            target = max(target, 32)
        elif dive:
            target = min(target, 0)-38
        elif not hover:                                          # no steeper than its speed can pay for: it settles into a glide, or into an easy climb
            target = min(target, lerp(16, 58, ss(480, 950, self.v)) if flap_in else lerp(-math.atan(min(self.drag(self.v, 1/cos(clamp(self.bank, -75, 75)*D2R)), 700)/G)/D2R, 50, ss(920, 1500, self.v)))
            self.stalled = not flap_in and self.v < (STALL*1.35 if self.stalled else STALL)
            if self.stalled:                                     # too slow to fly: the nose drops until the wings carry again
                target = min(target, -32)
        target = -58 if spin else 0 if hover else clamp(target, -82, 58 if flap_in else 50)
        if aim is not None:
            far = math.hypot(aim[0]-self.x, aim[2]-self.z)
            target = clamp(math.atan2(aim[1]+4-self.y, far)/D2R, -82, 70)
            flap_in = target > -12 or self.v < 500
        rate = (target-self.gamma)*(1-math.exp(-(2.6 if dive else 3.2 if aim is None else 9)*dt))
        if aim is None and not launching and not hover:          # wings pull harder the faster the air goes over them
            most = max(.45, self.load()-cos(self.gamma*D2R))*G/max(self.v, 300)/D2R*dt
            rate = clamp(rate, -most, most)
        self.gamma += rate
        if aim is not None or hover or launching or spin:
            if not inp["free"] and not spin:
                turn = self.steer(dt, *((2.1, 160 if hover else 118) if aim is None else (6, 260)))
            if aim is None:
                k = self.wheel*(120 if hover else 85)
                self.heading += k*D2R*dt
                turn += k
            self.bank += (clamp(-turn*(.25+self.v/CRUISE*.55), -68, 68)-self.bank)*(1-math.exp(-5*dt))
        else:                                                    # it leans first, and the lift of the leaning wings turns it
            look, key, v = 0 if inp["free"] else clamp(self.yaw*2.1, -118, 118), self.wheel*85, max(self.v, 300)
            most = math.acos(1/clamp(self.load(), 1.15, 3 if flap_in else 2))
            lean = clamp(math.atan(-(look+key)*D2R*v/G), -most, most)/D2R
            self.bank += (lean-self.bank)*(1-math.exp(-6*dt))
            turn = -G*math.tan(clamp(self.bank, -75, 75)*D2R)/v/D2R
            self.heading += turn*D2R*dt
            self.yaw = clamp(self.yaw-turn*dt*abs(look)/(abs(look)+abs(key)+1e-6), -NECK_YAW, NECK_YAW)
        spin_v = self.to("spinV", 420 if spin else 0, 3, dt)
        if spin_v > 2:
            self.heading += spin_v*D2R*dt

        # speed: gravity along the path, drag by wing area, thrust from the wings
        s = sin(self.gamma*D2R)
        if hover:
            acc = (40*(5 if inp["fwd"] else -1.5 if inp["back"] and inp["hover"] else 0)-self.v)*2.2
        elif inp["back"]:
            acc = -G*s-250-6e-4*self.v**2                        # wings and tail against the air
        elif launching:
            acc = -G*s*.35-6.2e-5*self.v**2+105+max(0, 1-self.v/CRUISE)*950
        else:
            acc = -G*s-(9e-5*self.v**2 if spin else 1.7e-5*self.v**2 if dive else self.drag(self.v, 1/cos(clamp(self.bank, -75, 75)*D2R)))
            if flap_in:                                          # so much power, more of it for a climb: the faster, the less push
                acc += min(950, (1.45e5+3.6e5*ss(0, 25, self.gamma))/max(self.v, 100))
        if aim is not None:                                      # slower the closer it gets
            acc = clamp((clamp(math.sqrt(1300*math.dist(aim[:3], (self.x, self.y, self.z))), 260, max(self.v, 700))-self.v)*5, -2600, 500)
        self.v = clamp(self.v+acc*dt, -60 if hover or inp["back"] else 60, MAXV)
        self.lift *= math.exp(-2.6*dt)
        therm = self.thermal() if self.y < CEILING else 0
        gliding = aim is None and not (flap_in or dive or hover or spin or inp["back"])
        self.sink = self.to("sink", 0 if flap_in or hover or aim is not None else 420*ss(STALL, 150, self.v), 3, dt)
        vy = self.v*s+self.lift-self.sink+(therm*260 if gliding else 0)
        if hover:
            vy = (130 if inp["up"] else -130 if inp["fast"] else -170 if not inp["hover"] else self.pitch*.9*inp["fwd"])+6*sin(self.t*3)
        if self.y > CEILING:
            vy = min(vy, 0)
        self.vy = vy
        self.y += vy*dt
        free = self.move(self.v*cos(self.gamma*D2R)*dt)
        if free < .5 and self.v > 40:                            # a facade: brake with the wings instead of going through
            if self.v > 500 and self.bump <= 0:
                self.sound("clap", .8)
                self.bump = 1.
            self.v = max(40, self.v*math.exp(-9*dt))
        self.bump -= dt
        h = self.y-self.ground_y

        # near the ground: skim if powered and level, otherwise flare and land
        if (aim is None and not launching and not self.man and vy < -12 and h < clamp(-vy*.55, 55, 420)
                and not (flap_in and not inp["back"] and self.pitch > -12)):
            self.mode = "land"
            self.ld = {"t": 0, "h": max(h, 1), "vy": vy, "v": self.v, "T": clamp(.55+self.v/1900+h/700, .6, 1.9), "pitch": self.gamma, "y": self.ground_y}
        if h < 9 and aim is None:
            h = max(0, lerp(h, 9, 0 if launching else 1-math.exp(-12*dt)))
            self.y = self.ground_y+h
            if self.gamma < 0:
                self.gamma *= .8

        if launching:
            freq, amp, dihedral, fan, tilt, leg, label = 8, 66, 14, .8, 18*(1-self.airT), ss(.2, .8, self.airT), "Полетува"
        elif spin:
            spread, wrist, fan, label = .55, .75, .3, "Вител"
        elif hover:
            freq, amp, tilt, fan, leg, beat, label = 8, 60, 46, .9, .25, 34, "Лебди" if inp["hover"] else "Слегува"
        elif dive:
            spread, wrist, sweep, dihedral, fan, label = .5, .85, -18, 3, 0, "Нурка"
        elif inp["back"]:
            freq, amp, tilt, fan, leg, dihedral, beat, label = 7, 46, 34, 1, .5, 18, 30, "Кочи"
        elif flap_in:
            climb, slow = ss(5, 45, self.gamma), ss(900, 450, self.v)
            freq, amp, fan, label = 5+climb+1.5*slow, 38+16*climb+14*slow, .08+.25*slow, "Се качува" if climb > .4 else "Мавта"
        elif therm > .25:
            dihedral, fan, tips, label = 11, .85, 9, "На топла струја"
        else:
            fast = ss(1100, 2000, self.v)
            wrist, spread, fan, label = .1+.45*fast, 1-.25*fast, .55*ss(700, 400, self.v), "Тоне" if self.v < STALL else "Плови"
        self.wing_pose(dt, c, freq, amp, spread, wrist, sweep, dihedral, tips, beat)
        c["air"] = 1
        c["fan"], c["tp"], c["ty"] = self.to("fan", fan, 7, dt), self.to("tp", 10 if hover else 12, 6, dt), clamp(turn*.09, -12, 12)
        tu = self.to("leg", leg, 5, dt)
        for S in "LR":
            c["tu"+S], c["cu"+S] = tu, .3*(1-tu)
            if launching:
                c["te"+S], c["pp"+S] = 35*(1-ss(0, .3, self.airT)), -45*(1-ss(.05, .4, self.airT))
        c["pitch"] = self.gamma-7+self.to("tilt", tilt, 6, dt)+self.to("nose", 0 if hover or dive else 9*ss(1150, 600, self.v), 4, dt)
        c["roll"] = self.bank
        self.view = [self.bank*.28*self.lean, 0]
        if self.man:
            q = self.man
            q[1] += dt
            u, k = ss(0, 1, q[1]/q[2]), hump(q[1]/q[2])
            if q[0] == "roll":
                label = "Буре"
                c["roll"] += q[3]*360*u
                self.view[0] += q[3]*360*u
            else:
                label = "Салто"
                c["pitch"] += 360*u
                self.view[1] = 360*u
                c["fan"] += k
            for S in "LR":
                c["wr"+S] += .5*k
                c["tu"+S] = max(c["tu"+S], k)
            if q[1] >= q[2]:
                self.man = None
        self.flight_head(dt, c)
        self.label = label

    def drag(self, v, load=1.):
        """Air resistance of spread wings: the body's grows with the speed, that of the lift when it is slow or pulls hard. Least at 11 m/s, where it
        glides 10 m for every metre down."""
        v = max(v, 1)
        return 4.05e-5*v*v+5.9e7*min(load, (v/STALL)**2)**2/(v*v)     # below the stall the wings cannot carry the load, nor drag as if they did

    def load(self):
        """How many times its own weight the wings can lift at this speed."""
        return min(5., (self.v/STALL)**2)

    def thermal(self):
        """Warm air rises over some of the roofs: one column in every 180 m of the city, up to 35 m wide."""
        i, j = math.floor(self.x/18000), math.floor(self.z/18000)
        a, b, c = (float(noise(i*3.7+j*17.3+n)) for n in (.1, 5.2, 9.4))
        x, z, r = (i+.25+.5*a)*18000, (j+.25+.5*b)*18000, 1800+1700*c
        return 1-ss(r*.5, r, math.hypot(self.x-x, self.z-z))

    def wing_pose(self, dt, c, freq, amp, spread, wrist, sweep, dihedral, tips, beat):
        S = self.s
        k = S["amp"] = lerp(S.get("amp", 0), float(amp > 0), 1-math.exp(-7*dt))
        if amp:
            S["a"] = lerp(S.get("a", amp), amp, 1-math.exp(-8*dt))
        f = self.to("freq", freq, 6, dt)
        beats = math.floor(self.wing)
        self.wing += dt*f if k > .02 else 0
        if math.floor(self.wing) > beats and k > .25:
            a = S.get("a", 40)
            self.sound("flap", clamp(a*k/60, .2, 1), lerp(1.15, .9, clamp(a/90)))
        sp, wr, sw = self.to("spread", spread, 7, dt), self.to("wrist", wrist, 7, dt), self.to("sweep", sweep, 7, dt)
        di, ti, bs = self.to("dih", dihedral, 6, dt), self.to("tips", tips, 6, dt), self.to("bs", beat, 6, dt)
        # wingbeat: strong downstroke with spread primaries, folded-wrist upstroke
        p, A = self.wing % 1, S.get("a", 40)
        down = p < .54
        u = p/.54 if down else (p-.54)/.46
        a = cos(pi*u)*(1 if down else -1)
        up, dn = (0, hump(u)) if down else (hump(u), 0)
        for T, sd, q in (("L", -1, 1), ("R", 1, 0)):
            c["f"+T] = sp
            c["fl"+T] = lerp(di+1.2*sin(self.t*3.1+q), di+A*a, k)
            c["wr"+T] = min(1, wr+k*.55*up**.8)
            c["be"+T] = lerp(ti, A*(.42*dn-.55*up), k)
            c["sw"+T] = sw+k*bs*(lerp(-.5, 1, u) if down else lerp(1, -.5, u))
            c["tw"+T] = k*(-14*dn+20*up)+clamp(self.bank*sd*.06, -4, 4)
        c["y"] += k*.5*(-1 if down else 1)*cos(pi*u)

    def flight_head(self, dt, c):
        b = ss(90, 165, abs(self.yaw))
        c["hx"], c["hy"] = 1.2-1.6*b, self.to("hy", -2.4, 6, dt)+2.2*b
        if self.view is None:
            self.view = [0, 0]

    def flare(self, dt, c, u, pitch):
        """The body on its way down, u from 0 to 1."""
        k, e = ss(0, .55, u), ss(.84, 1, u)
        self.wing_pose(dt, c, 7.4, 24+32*k, 1, 0, 0, 16, 5, 36)
        c["pitch"] = lerp(pitch-7, 46, k)*(1-.72*e)+3
        c["roll"], c["fan"], c["tp"], c["air"] = self.bank, self.to("fan", 1, 8, dt), 9, 1-ss(.9, 1, u)
        tu, r = self.to("leg", 1-ss(.08, .5, u), 14, dt), ss(.3, .75, u)*(1-e)
        for S in "LR":
            c["tu"+S], c["px"+S], c["pp"+S], c["te"+S], c["ts"+S], c["cu"+S] = tu*(1-e), 3.3*r, 34*r, 24*r, 1.5*ss(.3, .7, u), -.25*r
        self.view = [self.bank*.28*self.lean, 0]
        self.flight_head(dt, c)

    def seek(self, dt, inp):
        """In flight: mark the thin perch the bird looks at; look close to it and the view holds on to it and the bird flies there.
        A clear move of the mouse, or any key that brakes or turns, lets go."""
        self.rest -= dt
        self.ready = 1. if self.aim is not None else clamp(self.dwell/DWELL)
        if self.mode != "air" or self.man or self.airT < .85 or self.magnetism <= 0:
            self.aim = self.mark = self.ray = None
            self.dwell = 0.
            return
        x, y, z = self.x, self.y, self.z

        def way(t):
            flat = math.hypot(t[0]-x, t[2]-z)
            return math.atan2(z-t[2], t[0]-x)/D2R, math.atan2(t[1]-y-12, flat)/D2R, math.dist(t[:3], (x, y, z))
        if self.aim is not None:
            t = self.mark = self.aim
            bearing, up, d = way(t)
            self.look -= dt
            blocked = False
            if self.look < 0:
                self.look, blocked = .2, not self.clear(t) or self.soft and abs(self.floor(t[0], t[2], t[1]+20)-t[1]) > 8
            self.pull = [a*math.exp(-3*dt)+b for a, b in zip(self.pull, (inp["yaw"]+self.wheel*110*dt, inp["pitch"]))]
            if blocked or math.hypot(*self.pull) > (LOOSE if self.soft else SNAP*self.magnetism+6) or any(inp[k] for k in ("back", "hover", "spin", "rollL", "rollR", "tumble", "free")):
                self.aim = self.mark = None
                self.dwell, self.rest = 0., .6 if self.soft else 1.2
            else:
                self.yaw = clamp(wrap(bearing-self.heading/D2R)+self.pull[0], -NECK_YAW, NECK_YAW)
                self.pitch = clamp(up-self.tilt+self.pull[1], NECK_DOWN, NECK_UP)
                if d < clamp(self.v*.4, 130, 260):
                    self.reach_for(t)
            return
        area = self.spot(dt)
        self.look -= dt
        if self.look <= 0 or self.soft or self.mark is None:
            if self.look <= 0:                                   # ten times a second is enough
                old = None if self.soft else self.mark
                self.look, self.mark, self.soft = .1, None, False
                self.thin(old, way)
            if self.mark is None and self.aim is None and area is not None:
                self.mark, self.soft = area, True
                if self.dwell >= DWELL and self.rest <= 0:
                    bearing, up, _ = way(area)
                    self.aim, self.look = area, .2
                    self.pull = [wrap(self.heading/D2R+self.yaw-bearing), self.pitch+self.tilt-up]
                    self.sound("murmur", .2, 1.05)

    def spot(self, dt):
        """The landable place the bird has been looking at for a moment, or None. The line of sight is followed a few steps every frame."""
        if self.ray is None:
            a, b = self.heading+self.yaw*D2R, (self.pitch+self.tilt)*D2R
            self.ray = [(self.x, self.y+12, self.z), (cos(a)*cos(b), sin(b), -sin(a)*cos(b)), 60.]
            if b > 0:                                            # up there is only sky
                self.ray = self.place_ = None
                self.dwell = 0.
                return None
        (x, y, z), (u, v, w), t = self.ray
        hit = done = None
        for _ in range(5):
            s = t+clamp(t*.07, 35, 130)
            a, h, b = x+u*s, y+v*s, z+w*s
            if self.wall(a, b, h) and self.floor(a, b, h+60) < h:         # a facade; low steps and kerbs are floors
                done = True
                break
            if self.floor(a, b, y+v*t) >= h:
                lo, hi = t, s
                for _ in range(5):
                    m = (lo+hi)/2
                    lo, hi = (lo, m) if self.floor(x+u*m, z+w*m, y+v*t) >= y+v*m else (m, hi)
                hit, done = (x+u*hi, y+v*t, z+w*hi), True
                break
            t = s
            if t > REACH:
                done = True
                break
        self.ray[2] = t
        old = self.place_
        if done:
            self.ray = None
            if hit:
                a, top, b = hit
                h = float(self.floor(a, b, top))
                flat = all(abs(self.floor(a+i, b+j, h+20)-h) < 9 for i, j in ((16, 0), (-16, 0), (0, 16), (0, -16)))
                hit = np.array((a, h, b, math.nan)) if flat and not self.wet(a, b, h) and not self.wall(a, b, h+20) else None
            if hit is None:
                self.place_, self.dwell = None, 0.
                return None
            if old is None or self.apart(old, hit) > 4.5:        # looking somewhere else now: start again
                self.dwell = 0.
                self.place_ = hit
            old = self.place_
        if old is None:
            return None
        self.dwell += dt
        return old if self.dwell > .12 else None

    def apart(self, a, b):
        """Angle between two places as the bird sees them, in degrees."""
        a, b = (np.array((q[0]-self.x, q[1]-self.y-12, q[2]-self.z)) for q in (a, b))
        return math.degrees(math.acos(clamp(float(a @ b)/max(1e-6, float(np.linalg.norm(a)*np.linalg.norm(b))), -1, 1)))

    def thin(self, old, way):
        """The thin perch it looks at: marked, and close to the middle of the view it holds on at once."""
        x, y, z = self.x, self.y, self.z
        q = self.perches(x, z)
        if not len(q):
            return
        dx, dy, dz = q[:, 0]-x, q[:, 1]-y-12, q[:, 2]-z
        flat = np.hypot(dx, dz)
        up = np.degrees(np.arctan2(dy, flat))
        side = (np.degrees(np.arctan2(-dz, dx)-self.heading)-self.yaw+180) % 360-180
        off, d = np.hypot(side*np.cos(np.radians(up)), up-self.pitch-self.tilt), np.hypot(flat, dy)
        score = np.where((off < SEEN) & (d > 150) & (d < 4500), off/SEEN+d/9000, 9)
        if old is not None:                                      # no flicker between two that are as good
            score[np.abs(q[:, :3]-old[:3]).max(1) < 1] -= .12
        for i in np.argsort(score)[:2]:                          # the best one that nothing hides
            if score[i] < 9 and self.clear(q[i]):
                self.mark = q[i]
                if off[i] < SNAP*self.magnetism and d[i] < 2800 and self.rest <= 0:
                    bearing, up, _ = way(q[i])
                    self.aim, self.look = q[i], .2
                    self.pull = [wrap(self.heading/D2R+self.yaw-bearing), self.pitch+self.tilt-up]
                    self.sound("murmur", .3, 1.15)
                break

    def clear(self, t):
        """Is there free air from the bird to just before a perch?"""
        a, b = (self.x, self.y+10, self.z), (t[0], t[1]+12, t[2])
        d = math.dist(a, b)
        n = math.ceil(d/90)
        return not any(self.wall(*(lerp(a[k], b[k], i/n) for k in (0, 2, 1))) for i in range(1, n) if d*(1-i/n) > 90)

    def reach_for(self, t):
        """The last metres: straight onto the perch."""
        soft = self.soft
        rail = not math.isnan(t[3])
        turn = 0.
        if rail:                                                 # across a railing, whichever way is nearer
            turn = wrap(-t[3]/D2R+90-self.heading/D2R)
            turn = turn-180*sign(turn) if abs(turn) > 90 else turn
        h = self.heading+turn*D2R
        foot = self.ft["L"][0]                                   # the feet, not the middle of the body, go onto it
        goal = float(t[0])-cos(h)*foot, float(t[1])-(0 if soft else .4), float(t[2])+sin(h)*foot
        c = cos(self.gamma*D2R)*self.v
        d = math.dist(goal, (self.x, self.y, self.z))
        self.gb = {"t": 0., "T": clamp(2*d/max(self.v, 200), .5, .9), "from": (self.x, self.y, self.z), "to": goal,
                   "v": (c*cos(self.heading), self.vy, -c*sin(self.heading)), "turn": turn, "done": 0., "pitch": self.gamma}
        self.mode, self.perch, self.aim, self.mark, self.rail = "grab", None if soft else t, None, None, rail
        self.airT, self.dwell, self.ray = 9., 0., None

    def grab(self, dt, inp, c):
        q = self.gb
        if inp["tap"] and q["t"] < q["T"]*.6:
            return self.let_go(dt, inp, c)
        q["t"] += dt
        u = min(1, q["t"]/q["T"])
        a, b, w = 2*u**3-3*u*u+1, 3*u*u-2*u**3, (u**3-2*u*u+u)*q["T"]
        self.x, self.y, self.z = (p*a+g*b+v*w for p, g, v in zip(q["from"], q["to"], q["v"]))
        turn = q["turn"]*ss(0, .9, u)
        self.heading += (turn-q["done"])*D2R
        self.yaw = clamp(self.yaw-(turn-q["done"]), -NECK_YAW, NECK_YAW)
        q["done"] = turn
        self.pitch += (clamp(self.pitch, -18, 20)-self.pitch)*(1-math.exp(-3*dt))
        self.v = lerp(math.hypot(*q["v"]), 0, u)
        self.vy = 0.
        self.bank *= math.exp(-5*dt)
        self.ground_y = float(self.floor(self.x, self.z, self.y-25))
        self.flare(dt, c, u, q["pitch"])
        self.label = "Слетува"
        if u >= 1:
            if self.soft:                                        # an ordinary place: just stand there
                self.soft = False
                self.v = self.gamma = 0.
                self.ground_y = float(self.floor(self.x, self.z, self.y+STEP))
                self.touch(c)
            else:
                self.settle_on()

    def settle_on(self):
        self.x, self.y, self.z = self.gb["to"]
        self.mode, self.v, self.vy, self.gamma, self.landT, self.view = "perch", 0., 0., 0., 0., None
        self.sway, self.dip, self.flip, self.wobble = [0., 0.], [0., 0.], None, 1.
        self.bob = None
        self.sound("touch", .8)

    def let_go(self, dt, inp, c):
        """Only space gets it off a perch."""
        self.take_off()
        self.rest, self.perch = 1.5, None
        self.sound("flap", .9)
        return self.air(dt, {**inp, "tap": 0}, c)

    def perched(self, dt, inp, c):
        """Holding on to something thin: rock from side to side, lean, look around. It cannot fall off."""
        self.landT += dt
        if (inp["tap"] and self.landT > .15) or self.lost():
            return self.let_go(dt, inp, c)
        side, lean = inp["right"]-inp["left"], inp["fwd"]-inp["back"]
        if self.bob:                                             # by itself, when nobody tells it what to do
            self.bob[0] -= dt
            side = side or sin(self.bob[0]*7)*.7
            if self.bob[0] < 0:
                self.bob = None
        for q, goal, w in ((self.sway, side, 9.), (self.dip, lean, 7.)):         # a soft spring: it swings a little too far and back
            q[1] += ((goal-q[0])*w*w-q[1]*w*.9)*dt
            q[0] += q[1]*dt
        self.wobble *= math.exp(-2.6*dt)                         # finds its balance after landing
        w = self.wobble*sin(self.landT*13)
        s, d = self.sway[0]+.35*w, self.dip[0]+.25*w
        # looking further than the neck goes: turn on the spot, on a railing about face
        if self.rail:
            if self.flip is None and self.twist:
                self.push += self.twist
                if abs(self.push) > 25:
                    self.flip, self.push = [0., sign(self.push)], 0.
                    self.sound("flap", .5, 1.1)
            else:
                self.push *= math.exp(-2*dt)
        else:
            self.around(self.twist)
        hop = 0.
        if self.flip:
            f = self.flip
            was, f[0] = ss(0, 1, f[0]/.55), f[0]+dt
            now = ss(0, 1, f[0]/.55)
            self.around(180*f[1]*(now-was))
            self.yaw = clamp(self.yaw-180*f[1]*(now-was), -NECK_YAW, NECK_YAW)
            hop = hump(f[0]/.55)
            if f[0] >= .55:
                self.flip = None
        self.ground_y = float(self.floor(self.x, self.z, self.y-25))
        c["z"] += 2.3*s
        c["roll"] += 11*s
        c["ty"] += -6*s
        c["y"] += -1.1*abs(s)-1.4*abs(d)-.6+5*hop-2.6*win(self.landT, 0, .5, .16)
        c["pitch"] += -13*d-3*win(self.landT, 0, .5, .16)
        c["x"] += 1.5*d
        c["tp"] += 9*d
        c["fan"] += .3*min(1, abs(s)+self.wobble)+.6*hop
        near = 1. if self.rail else .3                           # on a point the feet stand together
        for S in "LR":
            sd = 1 if S == "R" else -1
            open_ = max(.55*self.wobble*(1-ss(0, .9, self.landT)), .5*hop, .16*max(0., s*-sd-.8))
            c["f"+S], c["fl"+S], c["wr"+S] = open_, 45*open_, .4*open_
            c["pz"+S], c["py"+S] = -self.ft[S][2]*(1-near), 5*hop
            c["cu"+S] = .55*(1-hop)
        # the head stays where it is while the body moves under it
        down, behind = ss(-25, -80, self.pitch), ss(90, 165, abs(self.yaw))
        c["H"] = self.hx+1.6*down-1.1*behind+2.2*d, self.hy-.8-1.2*down+.5*behind-.4*abs(d)+3*hop, .6*s
        x, _, z = self.world(self.hx, 0)
        self.head = [x, self.hy, z]
        self.plant()
        self.label = "Се врти" if self.flip else "Се клати" if abs(side)+abs(lean) else "Се држи за ограда" if self.rail else "Седи на врв"

    def around(self, deg):
        """Turn about the feet."""
        if deg:
            f = self.ft["L"][0]
            x, z = self.x+cos(self.heading)*f, self.z-sin(self.heading)*f
            self.heading += deg*D2R
            self.x, self.z = x-cos(self.heading)*f, z+sin(self.heading)*f

    def lost(self):
        """Has the perch been knocked over?"""
        self.look -= 1/60
        if self.look > 0:
            return False
        self.look = 1.
        q, t = self.perches(self.x, self.z), self.perch
        return not len(q) or not (np.abs(q[:, :3]-t[:3]).max(1) < 1).any()

    def landing(self, dt, inp, c):
        """Pitch up, beat forwards, spread the tail, reach out with the feet, touch down."""
        q = self.ld
        if inp["up"] and q["t"] < q["T"]*.8:
            self.mode, self.airT, self.gamma, self.lift = "air", 0, 25, 60
            return self.air(dt, inp, c)
        q["t"] += dt
        u = min(1, q["t"]/q["T"])
        self.v = lerp(q["v"], 42, ss(0, .92, u))
        if not inp["free"]:
            self.steer(dt, 2, 90)
        h, T = q["h"], q["T"]
        self.y = q["y"]+max(0, h*(2*u**3-3*u*u+1)+max(q["vy"], -2.9*h/T)*T*(u**3-2*u*u+u)-14*T*(u**3-u*u))
        free = self.move(self.v*dt)
        if free < .3:
            q["v"] = self.v = self.v*.5
        if self.settle(dt, 8):
            q["v"] *= math.exp(-9*dt)
        if abs(self.ground_y-q["y"]) > 45:                       # an edge or a step on the way: glide on and look again
            self.mode, self.airT, self.v = "air", 1, max(self.v, min(260, q["v"]))
            return self.air(dt, inp, c)
        q["y"] += (self.ground_y-q["y"])*(1-math.exp(-10*dt))
        self.bank *= math.exp(-5*dt)
        self.lift = 0
        self.flare(dt, c, u, q["pitch"])
        self.label, self.vy = "Слетува", -h/T
        if u >= 1:
            self.touch(c)
