"""Visual effects: particles (smoke, sparks, fire, debris, leaves), floating text pop-ups, speech bubbles."""
from texts import TXT
import math
import random

import pyray as rl
import font   # noqa: E402

QUADS = rl.RL_QUADS
GROUND = None            # callable (x, z) -> terrain height; set by main so effects sit on the hill, not inside it


def _gy(x, z):
    return GROUND(x, z) if GROUND else 0.0


# UV columns in particles.frag. Dust and tyre mist share a porous edge.
_CLOUD = {"s": 0, "e": 1, "p": 2, "f": 3, "x": 4, "u": 6}
_NOISE = _SHADER = _LIGHTING = None


def warm_particles():
    """Tileable, mipmapped turbulence, shared by every plume. Run on the GL thread."""
    global _NOISE, _SHADER, _LIGHTING
    if _NOISE is not None:
        return
    import numpy as np
    import renderer_v2
    rng = np.random.default_rng(242)
    size = 256
    noise = np.zeros((size, size, 4), np.float32)
    for count in (8, 16, 32, 64, 128):
        grid = rng.standard_normal((count, count, 4), dtype=np.float32)
        i, t = np.divmod(np.arange(size), size // count)
        t = (t / (size // count)).astype(np.float32)
        t = (t * t * (3 - 2 * t))[:, None, None]
        j = (i + 1) % count
        rows = grid[i] * (1 - t) + grid[j] * t
        t = t.transpose(1, 0, 2)
        noise += (rows[:, i] * (1 - t) + rows[:, j] * t) * (8 / count)**.72
    pixels = np.clip(128 + noise * 45, 0, 255).astype(np.uint8)
    img = rl.Image(rl.ffi.from_buffer(pixels), size, size, 1, rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8)
    _NOISE = rl.load_texture_from_image(img)
    rl.gen_texture_mipmaps(_NOISE)
    rl.set_texture_filter(_NOISE, rl.TEXTURE_FILTER_TRILINEAR)
    rl.set_texture_wrap(_NOISE, rl.TEXTURE_WRAP_REPEAT)
    _SHADER = rl.load_shader_from_memory(rl.ffi.NULL, renderer_v2.shader("particles.frag"))
    _LIGHTING = rl.get_shader_location(_SHADER, "lighting")


def flat_quad(kind, grow):
    """Only untextured fragments use a plain coloured quad."""
    return not (kind in _CLOUD or kind in ("l", "t", "j", "r") or grow > 1.0 or kind in _GLOW)


class Particles:
    """World-space particles, batched by material and blend mode."""
    __slots__ = ("p", "rng", "max", "jets")

    def __init__(self, rng=None, max_particles=1500):
        self.p = []
        self.jets = []
        self.rng = rng or random.Random(3)
        self.max = max_particles

    def emit(self, kind, x, z, y=0.6, vx=0.0, vz=0.0, vy=0.0, n=1, size=0.5, life=1.0, col=(255, 255, 255), spread=1.0, grow=1.0, grav=0.0, base=None):
        r = self.rng
        gy = _gy(x, z) if base is None else base   # vehicles can be on a deck above terrain
        g0 = gy + 0.05
        for _ in range(n):
            if len(self.p) >= self.max:
                self.p.pop(0)
            ttl = life * r.uniform(0.7, 1.2)
            self.p.append([x + r.uniform(-spread, spread) * 0.3, y + gy, z + r.uniform(-spread, spread) * 0.3,
                           vx + r.uniform(-spread, spread), vy + r.uniform(0, spread * 0.5) if vy == 0 else vy + r.uniform(-.3, .3),
                           vz + r.uniform(-spread, spread), ttl, ttl, size * r.uniform(0.7, 1.3), col, grow, grav, r.uniform(0, 6.28), kind, g0])

    def smoke(self, x, z, dark=0.0, n=1, y=0.8, vx=0, vz=0, big=1.0, base=None):
        c = int(207 - 167 * dark)
        self.emit("s", x, z, y, vx * .2, vz * .2, .85 + 1.35 * dark, n, .94 * big, 1.6 + 1.6 * dark,
                  (c, c, c), .48, 1.8 + dark, .32, base)

    def dust(self, x, z, base, col, power=1., n=20, vx=0., vz=0.):
        """Dust under beating wings: the air they push down hits the ground and rolls out in a ring, takes the fine dust along and drops the grit.
        power: speed of that air, 1 = 2.8 m/s, a pigeon that jumps into the air."""
        r = self.rng
        turn = r.uniform(0, 6.28)
        for i in range(n):
            if len(self.p) >= self.max:
                break
            a, v, grit = turn+(i+r.uniform(-.4, .4))*6.283/n, 2.8*power*r.uniform(.25, 1.2), i % 5 == 4
            c, s, d = math.cos(a), math.sin(a), r.uniform(.05, .13)
            ttl = r.uniform(.5, .8) if grit else r.uniform(.9, 1.9)*(.6+.4*min(1., power))
            tone = r.uniform(.6, .8) if grit else r.uniform(.92, 1.06)
            self.p.append([x+c*d, base+.015, z+s*d, vx+c*v, r.uniform(.5, 1.5)*power if grit else v*r.uniform(.05, .22), vz+s*v, ttl, ttl,
                           r.uniform(.005, .012) if grit else r.uniform(.12, .24), tuple(min(255, int(q*tone)) for q in col), .06 if not grit else 0.,
                           -9.81 if grit else 0., r.uniform(0, 6.28), "d" if grit else "u", base+.004])

    @staticmethod
    def fire_source(b):
        import vehicles
        heat = 0. if b.out else b.fire_lvl
        if not b.exploded:
            heat *= min(1., .42 + b.burn * .58)
        length, _, _, belt, roof = vehicles.DIMS[b.kind]
        hx, hz = math.cos(b.h), math.sin(b.h)
        offset = length * (.1 if b.exploded else .31)
        x, z = b.x + hx*offset, b.y + hz*offset
        height = belt + (roof - belt) * (.58 if b.exploded else .08)
        return x, z, height, heat

    def fire_lights(self, bodies, eye, t):
        lights = []
        for q in self.p:
            if q[13] == "flash":
                # Intense ignition followed by a much dimmer tail as the fuel burns off.
                strength = 13. * math.exp(-12. * (q[7] - q[6])) * q[6] / q[7]
                lights.append((q[0], q[1], q[2], strength))
        for b in bodies:
            if b.alive or b.out or b.fire_lvl <= 0.:
                continue
            x, z, height, heat = self.fire_source(b)
            y = b.az if b.az is not None else _gy(x, z)
            flicker = 1. + .17*math.sin(13*t+x) + .11*math.sin(23*t+z)
            lights.append((x, y + height + .6, z, heat*flicker))
        lights.sort(key=lambda l: (16. + (l[0]-eye.x)**2 + (l[2]-eye.z)**2) / l[3])
        return lights[:4]

    def burning(self, b, dt):
        import vehicles
        x, z, height, heat = self.fire_source(b)
        r = self.rng
        if r.random() < dt * (1.3 + 9 * heat):
            self.smoke(x, z, .24 + .73 * heat, 1, height + .33, b.vx, b.vy, .65 + heat*.48, b.az)
        if b.exploded:
            along = r.uniform(-.28, .22) * vehicles.DIMS[b.kind][0]
            x, z = x + math.cos(b.h)*along, z + math.sin(b.h)*along
        n = int(dt * (34 if b.exploded else 52) * heat + r.random())
        if n:
            self.fire(x, z, n, height, .45 + .62 * heat, b.az)

    def tailpipe(self, car, dt, traffic=False):
        import vehicles
        kind = car.kind
        engine = vehicles.ENGINE_SOUND[kind]
        if kind in vehicles.FLY or engine in ("engine_ev", "engine_cycle") or car.health <= 0:
            return
        diesel = engine in ("engine_bus", "engine_truck", "engine_diesel", "engine_tractor", "engine_tdi")
        if traffic:
            load = .55 if 0 < car.v < 6 and not car.braking else .15
            rate = 3. + load*7 if diesel else .46
        else:
            if car.exploded or (car.empty and car.ctl is None) or car.fuel <= 0:
                return
            load = abs(car.ctl[0] if car.ctl else getattr(car, "drive_pedal", 0.))
            rate = 6. + load*11 if diesel else 6. + load*6
        n = int(rate * dt + self.rng.random())
        if not n:
            return
        hx, hz = math.cos(car.h), math.sin(car.h)
        vx, vz = (hx * car.v, hz * car.v) if traffic else (car.vx, car.vy)
        rear, side = vehicles.HALF_L[kind], vehicles.HALF_W[kind] * .6
        for _ in range(n):
            self.exhaust(car.x - hx*rear + hz*side, car.y - hz*rear - hx*side, hx, hz, vx, vz, diesel, load, car.gz if traffic else car.az)

    def exhaust(self, x, z, hx, hz, vx, vz, diesel, load, base):
        # A compact jet with some vehicle momentum, entrained into the air within a few tenths of a second.
        jet = 1.4 + 2.4 * load
        c = int(142 - 85 * load) if diesel else 194
        life = (.95 if diesel else .62) / (1. + .05 * math.hypot(vx, vz))
        self.emit("e", x, z, .39 if diesel else .26, .76 * vx - hx * jet, .76 * vz - hz * jet,
                  .44, 1, .34 if diesel else .23, life, (c, c, c+2), .09, 3.2, .65, base)

    def wheel_spray(self, car, dt, wet, dark, player):
        import runoff
        import vehicles
        import weather
        speed = car.speed if player else abs(car.v)
        if speed < 3.5 or car.kind in vehicles.FLY or getattr(car, "air", False):
            return
        hx, hz = math.cos(car.h), math.sin(car.h)
        vx, vz = (car.vx, car.vy) if player else (hx * car.v, hz * car.v)
        rate = min(32 if player else 12, 1.8 * (speed - 2.5))
        axle = vehicles.rear_axle_x(car.kind)
        base = car.az if player else car.gz
        for side in (-1, 1):
            sx, sz = -hz * side, hx * side
            # The front tyres part the water: a splash every half metre, thrown by the depth under the tyre and the speed.
            if self.rng.random() < speed * dt / .5:
                x = car.x - hx * axle + sx * vehicles.HALF_W[car.kind] * .9
                z = car.y - hz * axle + sz * vehicles.HALF_W[car.kind] * .9
                shape = weather.puddle_at(x, z, wet)
                depth = shape * (1. + 5. * runoff.pools.level(x, z, wet)) + 4. * runoff.pools.running(x, z)
                if depth > .6:
                    runoff.splashes.add(x, _gy(x, z) if base is None else base, z, vx, vz, sx, sz, depth)
                    runoff.pools.push(x, z, sx, sz, max(.5, speed * dt))
            x = car.x + hx * axle + sx * vehicles.HALF_W[car.kind] * .85
            z = car.y + hz * axle + sz * vehicles.HALF_W[car.kind] * .85
            for _ in range(int(rate * dt + self.rng.random())):
                depth = weather.puddle_at(x, z, wet)
                if depth > .12:
                    if self.rng.random() < .5:
                        self.splash(x, z, vx, vz, sx, sz, speed, dark, wet * depth, base=base)
                elif speed > 14 and self.rng.random() < .24 * wet:
                    self.splash(x, z, vx, vz, sx, sz, speed, dark, wet, False, base)

    def splash(self, x, z, car_vx=0.0, car_vz=0.0, side_x=0.0, side_z=0.0, speed=10.0, dark=0.0, wet=1.0, in_puddle=True, base=None):
        """A low veil of atomised water.  The heavy drops are runoff.Splashes."""
        if wet <= 0 or speed < 3.5:
            return
        s = min(1.5, speed / 21) * wet
        c = int(222 - 120 * dark)
        col = (c-17, c-6, c+9)
        kick = 3.6 * s if in_puddle else .3
        self.emit("p", x, z, .15, car_vx*.46 + side_x*kick, car_vz*.46 + side_z*kick,
                  .5 + kick*.54, 1, .28 + .16*kick, .25 + kick*.075, col, .22, 2.8, -4.5, base)

    def rain_hit(self, x, z, dark):
        c = int(213 - 110 * dark)
        col = (c-19, c-6, c+10)
        self.emit("r", x, z, .022, 0, 0, 0, 1, .04, .26, col, 0, 2.3)
        for i in range(3):
            a = i * 2.094 + self.rng.random()
            self.emit("j", x, z, .055, .38*math.cos(a), .38*math.sin(a), .88, 1, .026, .23, col, 0, 0, -9.81)

    def water_entry(self, x, z, dark, big):
        scale = 1.5 if big else 1.
        c = int(218 - 105 * dark)
        col = (c-22, c-8, c+12)
        self.emit("r", x, z, .03, 0, 0, 0, 1, .4, .72, col, 0, 6.*scale)
        for i in range(18):
            a = i * math.tau / 18
            v = self.rng.uniform(.9, 2.8) * scale
            vx, vz = v*math.cos(a), v*math.sin(a)
            self.emit("j", x, z, .11, vx, vz, self.rng.uniform(1., 3.6)*scale, 1, .055, .9, col, .15, 0, -9.81)
            if i % 3 == 0:
                self.emit("p", x, z, .12, vx, vz, 1.5*scale, 1, .6, .48, col, .12, 1.7, -5.)

    def hoses(self, jobs, hands, t, dt, dark):
        for job in jobs:
            if job.kind != "fire" or job.state != "work":
                continue
            b = job.target
            x, z, height, heat = self.fire_source(b)
            y = b.az if b.az is not None else _gy(x, z)
            for c in job.crew:
                if c.pose != "spray":
                    continue
                angle = c.h + getattr(c,"whip_angle",0.)
                hx, hz = math.cos(angle), math.sin(angle)
                hand = hands.get(id(c))
                if hand is None:
                    base = c.gz if c.gz is not None else _gy(c.x, c.y)
                    hand = c.x + .4*hx, base + 1.2, c.y + .4*hz
                # Match the brass nozzle tip in Renderer._draw_ped_models.
                start = hand[0] + .24*hx, hand[1] - .025, hand[2] + .24*hz
                sweep = .33 * math.sin(t*3.1 + c.h)
                hit = x - .55*hx - sweep*hz, y + height + .12, z - .55*hz + sweep*hx
                u = getattr(c,"whip",0.)
                if u:
                    stray = c.x+4*hx, (c.gz or 0.)+.06, c.y+4*hz
                    hit = tuple(a+(b-a)*u for a,b in zip(hit,stray))
                self.jet(start, hit, t, dt, dark, heat*(1-u), y)

    def jet(self, start, hit, t, dt, dark, heat=0., base=None):
        self.jets.append((start, hit, t))
        x, y, z = hit
        if base is None:
            base = _gy(x, z)
        h = y - base
        c = int(218 - 105 * dark)
        col = (c-22, c-8, c+12)
        r = self.rng
        for _ in range(int(dt*16 + r.random())):
            self.emit("j", x, z, h, r.uniform(-2,2), r.uniform(-2,2), r.uniform(.4,2.4), 1, .037, .7, col, .28, 0, -9.81, base)
        if r.random() < dt*8:
            self.emit("p", x, z, h, 0, 0, .66, 1, .56, .39, col, .63, 2.3, -3., base)
        if r.random() < dt*4*heat:
            self.smoke(x, z, .04, 1, h+.16, big=.74, base=base)

    def _draw_jets(self, dx, dy, dz):
        """One tapered ribbon per nozzle. Aim a 16 m/s stream to reach the hit under gravity."""
        import raylib as RL
        rl.begin_shader_mode(_SHADER)
        RL.rlSetTexture(_NOISE.id)
        RL.rlBegin(QUADS)
        for (x,y,z), (ex,ey,ez), t in self.jets:
            vx, vy, vz = ex-x, ey-y, ez-z
            flight = math.hypot(vx, vz) / 16.
            rise = 4.905 * flight**2
            RL.rlColor4ub(int((t*2.7 % 1.)*255), 0, 0, 255)
            for i in range(13):
                u = i/12.
                tilt = vy + rise*(1.-2.*u)
                rx, ry, rz = tilt*dz-vz*dy, vz*dx-vx*dz, vx*dy-tilt*dx
                width = (.035 + .19*u*u) / max(.001, math.sqrt(rx*rx + ry*ry + rz*rz))
                px, py, pz = x+vx*u, y+vy*u+rise*u*(1.-u), z+vz*u
                left = px-rx*width, py-ry*width, pz-rz*width
                right = px+rx*width, py+ry*width, pz+rz*width
                if i:
                    RL.rlTexCoord2f(10., prev); RL.rlVertex3f(*a)
                    RL.rlTexCoord2f(11., prev); RL.rlVertex3f(*b)
                    RL.rlTexCoord2f(11., u); RL.rlVertex3f(*right)
                    RL.rlTexCoord2f(10., u); RL.rlVertex3f(*left)
                prev, a, b = u, left, right
        RL.rlEnd()
        rl.end_shader_mode()

    def sparks(self, x, z, n=8, y=0.8):
        self.emit("k", x, z, y, 0, 0, 2.5, n, 0.14, 0.45, (255, 220, 120), 5.0, 0.6, -9.0)

    def fire(self, x, z, n=2, y=1.0, big=1.0, base=None):
        self.emit("f", x, z, y, 0, 0, 2.45 * big, n, 1.08 * big, .59, (255, 156, 37), .96, 0, 1.4, base)
        if self.rng.random() < .12 * n:
            self.emit("k", x, z, y + .5, 0, 0, 3., 1, .054, 1.2, (255, 170, 60), .88, 0, .8, base)

    def stink(self, x, z, y=1.2, n=1):
        """A wavy green-yellow wisp of rubbish stink, rising from a bin and spreading."""
        self.emit("g", x, z, y, 0, 0, 0.55, n, 0.5, 2.8, (160, 175, 40), 0.35, 2.6)

    def debris(self, x, z, col, n=6, y=0.6):
        self.emit("d", x, z, y, 0, 0, 4.0, n, 0.26, 1.4, col, 6.0, 0.9, -9.0)

    def leaves(self, x, z, n=8, species=None):
        self.leaf_burst(x, z, (150, 195, 115), n=n, y=3.2, rad=0.8, speed=(0.8, 3.4), yspan=(-0.8, 1.4), species=species)

    def leaf_burst(self, x, z, col, n=60, y=4.0, rad=0.3, speed=(1.5, 7.0), yspan=(-1.5, 2.5), species=None):
        """A tree shaken hard: 3D tumbling botanical leaves & snapping twigs fly off the crown and flutter to the ground."""
        r, e = self.rng, self.emit
        slot = _species_leaf_slot(species)
        for i in range(n):
            a, sp = r.uniform(0, 6.2832), r.uniform(*speed)
            q = r.uniform(0, rad) if rad else 0.0
            is_twig = (i % 9 == 0 and speed[1] >= 1.5)
            if is_twig:
                # Snapping dark woody twig arcing faster with heavier gravity
                c = (int(96 * r.uniform(0.8, 1.15)), int(76 * r.uniform(0.8, 1.15)), int(56 * r.uniform(0.8, 1.15)))
                tw_slot = 6 + (i & 1)
                e("t", x + math.cos(a) * q, z + math.sin(a) * q, y + r.uniform(*yspan),
                  math.cos(a) * sp * 1.15, math.sin(a) * sp * 1.15, r.uniform(1.0, 3.8),
                  1, r.uniform(0.28, 0.44), r.uniform(2.2, 3.4), c, 0.25, float(tw_slot), -7.5)
            else:
                # Vivid sunlit botanical leaf colour variation (bright enough for crisp full-colour sprites)
                lift = r.uniform(0.92, 1.18)
                c = (
                    max(95, min(255, int((col[0] * 0.45 + 135) * lift))),
                    max(120, min(255, int((col[1] * 0.45 + 152) * lift))),
                    max(75, min(255, int((col[2] * 0.45 + 108) * lift))),
                )
                l_slot = slot if slot is not None else r.randrange(6)
                sz = r.uniform(0.48, 0.88)
                vy0 = r.uniform(0.2, 2.4) if speed[1] > 3.0 else r.uniform(-0.8, 0.3)
                e("l", x + math.cos(a) * q, z + math.sin(a) * q, y + r.uniform(*yspan),
                  math.cos(a) * sp, math.sin(a) * sp, vy0,
                  1, sz, r.uniform(3.2, 5.2), c, 0.35, float(l_slot), -2.6)

    def explosion(self, x, z, big=1.0, base=None):
        e, r = self.emit, self.rng
        if base is None:
            base = _gy(x, z)
        e("flash", x, z, 1.55, 0, 0, 0., 1, 7. * big, .48, (255, 237, 197), 0., 0., base=base)
        # A ground-hugging pressure front kicks up dust. Higher lobes roll up into soot.
        for i in range(14):
            a = (i + r.random()) * math.tau / 14
            v = r.uniform(11, 16) * big
            e("p", x, z, .26, math.cos(a)*v, math.sin(a)*v, .58, 1, 1.5*big, .93, (157, 145, 128), .16, 4., base=base)
        for i in range(18):
            a = (i + r.random()) * math.tau / 18
            v = r.uniform(2, 7.6) * big
            e("x", x, z, .85, math.cos(a)*v, math.sin(a)*v, r.uniform(1.7, 5.), 1,
              1.1*big, 1.04, (255, 164, 40), .35, 10.5*big, base=base)
        for _ in range(8):
            self.smoke(x, z, 1., 1, 1.3, r.uniform(-11,11), r.uniform(-11,11), 1.65*big, base)
        for _ in range(25):
            a, v = r.uniform(0, math.tau), r.uniform(6., 23.) * big
            e("k", x, z, 1., math.cos(a)*v, math.sin(a)*v, r.uniform(1., 12.), 1,
              .045, 1.27, (255, 183, 68), 0., 0., -9.81, base)
        for _ in range(10):
            a, v = r.uniform(0, math.tau), r.uniform(3., 11.)
            e("d", x, z, 1., math.cos(a)*v, math.sin(a)*v, r.uniform(4., 9.), 1, .14, 1.6, (52, 48, 46), 0., 0., -9.81, base)

    def update(self, dt):
        out = []
        for q in self.p:
            q[6] -= dt
            if q[6] <= 0:
                continue
            k = q[13]
            age = q[7] - q[6]
            g0 = q[14]
            if k == "l":                                        # 3D aerodynamic leaf flutter & gentle ground settling
                if q[1] > g0 + 0.02:
                    phase = q[12]
                    # Air resistance + helical figure-8 gliding flutter
                    q[3] += math.sin(age * 4.8 + phase) * 2.6 * dt
                    q[5] += math.cos(age * 3.9 + phase * 1.3) * 2.6 * dt
                    q[4] += q[11] * dt
                    # Terminal glide velocity so leaves float gracefully and reach the ground visibly
                    term = -1.85 - 0.65 * (0.5 + 0.5 * math.sin(phase * 3.7))
                    if q[4] < term:
                        q[4] += (term - q[4]) * min(1.0, 5.5 * dt)
                    drag = max(0.0, 1.0 - 2.4 * dt)
                    q[3] *= drag
                    q[5] *= drag
                    q[0] += q[3] * dt
                    q[1] += q[4] * dt
                    q[2] += q[5] * dt
                    q[12] += (2.4 + 1.6 * math.sin(phase)) * dt
                    if q[1] <= g0 + 0.02:
                        q[1] = g0 + 0.02
                        q[3] *= 0.15
                        q[4] = 0.0
                        q[5] *= 0.15
                else:
                    # Settled on ground: tiny breeze slide then rest
                    q[0] += q[3] * dt
                    q[2] += q[5] * dt
                    q[3] *= max(0.0, 1.0 - 6.0 * dt)
                    q[5] *= max(0.0, 1.0 - 6.0 * dt)
                out.append(q)
                continue
            if k == "t":                                        # snapping woody twig tumbling & bouncing once
                q[4] += q[11] * dt
                q[0] += q[3] * dt
                q[1] += q[4] * dt
                q[2] += q[5] * dt
                if q[1] > g0 + 0.03:
                    q[12] += 7.5 * dt
                else:
                    q[1] = g0 + 0.03
                    if q[4] < -1.2:
                        q[4] = -q[4] * 0.28
                        q[3] *= 0.55
                        q[5] *= 0.55
                    else:
                        q[4] = 0.0
                        q[3] *= max(0.0, 1.0 - 7.0 * dt)
                        q[5] *= max(0.0, 1.0 - 7.0 * dt)
                out.append(q)
                continue
            if k == "u":                                        # fine dust goes where the air goes: the ring slows as it widens, eddies lift and spread it
                damp = math.exp(-3.4 * dt)
                phase = q[12] + age * 5.
                q[0] += (q[3] + .16 * math.sin(phase) + .22 * age) * dt
                q[2] += (q[5] + .16 * math.cos(phase * 1.3) + .16 * age) * dt
                q[1] = max(g0 + q[8] * .36, q[1] + (q[4] + .10 * math.sin(phase * .7) - .04) * dt)
                q[3] *= damp
                q[4] *= damp
                q[5] *= damp
                q[8] = math.sqrt(q[8] * q[8] + q[10] * dt)
                out.append(q)
                continue
            drag = 5. if k == "e" else 3.4 if k == "x" else 1.2
            damp = math.exp(-drag * dt)
            travel = (1. - damp) / drag
            q[0] += q[3] * travel
            q[1] += (q[4] + .5 * q[11] * dt) * dt
            q[2] += q[5] * travel
            if k == "g":                                        # stink: rises in a lazy sideways wave
                wv = age * 3.1 + q[12]
                q[0] += math.sin(wv) * 0.55 * dt
                q[2] += math.cos(wv * 0.8) * 0.45 * dt
            q[4] += q[11] * dt
            if k in ("s", "e", "f", "x"):
                # Hot gases drift with the breeze and shear as they rise.
                phase = q[12] + age * 3.6
                wind = .55 + min(1.7, age * 1.15) if k == "s" else .55
                q[0] += (.34 * math.sin(phase) - wind) * dt
                q[2] += .35 * math.cos(phase * 1.4) * dt
            if k == "j" and q[1] <= g0 and q[4] < 0:
                continue
            q[3] *= damp
            q[5] *= damp
            if q[11] < 0.0 or q[4] < 0.0:
                if q[1] < g0:
                    q[1] = g0
                    q[4] = 0
            # Fireball expansion loses speed at the same rate as the outward motion.
            if k == "x":
                q[8] += q[10] * travel
                q[10] *= damp
            else:
                q[8] += q[10] * .5 * dt
            out.append(q)
        self.p = out

    def draw(self, cam=None, dark=0.):
        if cam is not None:
            rl.begin_mode_3d(cam)
        try:
            self._draw(dark)
        finally:
            if cam is not None:
                rl.end_mode_3d()

    def _draw(self, dark):
        if not self.p and not self.jets:
            return
        global _SOFT, _RING, _LEAF_TEX
        if _SOFT is None:
            _SOFT = _soft_texture()
            _RING = _soft_texture(ring=True)
        if _LEAF_TEX is None and any(q[13] in ("l", "t") for q in self.p):
            _LEAF_TEX = _leaf_texture()
        rl.rl_draw_render_batch_active()                                # flush whatever the 3D passes left queued
        rl.rl_active_texture_slot(0)                                    # a shader pass may leave slot 3 active: the puff texture would then miss the default shader (solid squares)
        warm_particles()
        # Camera right/up and backward axes work for both the chase view and straight down.
        view = rl.rl_get_matrix_modelview()
        ax, ay, az = view.m0, view.m4, view.m8
        bx, by, bz = view.m1, view.m5, view.m9
        dx, dy, dz = view.m2, view.m6, view.m10
        rl.set_shader_value(_SHADER, _LIGHTING, rl.ffi.new("float[2]", [dark, dy*dy]), rl.SHADER_UNIFORM_VEC2)
        rl.rl_disable_depth_mask()
        buckets = {}
        for q in self.p:
            k = q[13]
            if k in _CLOUD:
                tex = _NOISE.id
            elif k in ("l", "t"):
                tex = _LEAF_TEX.id if _LEAF_TEX else 0
            else:
                tex = 0 if flat_quad(k, q[10]) else (_RING.id if k == "r" else _SOFT.id)
            buckets.setdefault((k in _GLOW, k in ("l", "t"), tex), []).append(q)
        import raylib as RL
        c4, tc, v3 = RL.rlColor4ub, RL.rlTexCoord2f, RL.rlVertex3f
        cos_, sin_ = math.cos, math.sin
        for (add, is_leaf, tex), qs in sorted(buckets.items(), key=lambda kv: (kv[0][0], kv[0][1])):
            clouds = tex == _NOISE.id
            if clouds:
                qs.sort(key=lambda q: q[0]*dx + q[1]*dy + q[2]*dz)
                rl.begin_shader_mode(_SHADER)
            if is_leaf:
                rl.rl_disable_backface_culling()
            rl.begin_blend_mode(rl.BLEND_ADDITIVE if add else rl.BLEND_ALPHA)   # explicit: never inherit the night passes' blend state
            RL.rlSetTexture(tex)
            RL.rlBegin(QUADS)
            for x, y, z, _vx, _vy, _vz, life, life0, size, col, slot_or_g, _gr, rot, k, g0 in qs:
                f = min(1.0, max(0.0, life / life0))
                age = 1.0 - f
                if is_leaf:
                    # 3D tumbling botanical leaf / snapping twig with sunlit top-face glint & flat ground settling!
                    slot = int(slot_or_g) % 8
                    u0 = (slot % 4) * 0.25 + 0.004
                    u1 = u0 + 0.242
                    v0 = (slot // 4) * 0.5 + 0.008
                    v1 = v0 + 0.484
                    h = size * 0.5
                    cy, sy = cos_(rot), sin_(rot)
                    airborne = y > g0 + 0.035
                    if airborne:
                        pitch = sin_(age * 7.5 + rot * 1.4) * (1.35 if k == "l" else 1.55)
                        roll = cos_(age * 6.1 + rot * 0.9) * 1.15
                        cp, sp = cos_(pitch), sin_(pitch)
                        cr, sr = cos_(roll), sin_(roll)
                        # 3D rotated right & up half-extents
                        rx = (cy * cr) * h
                        ry = (sr) * h
                        rz = (sy * cr) * h
                        ux = (-sy * cp - cy * sr * sp) * h
                        uy = (cr * cp) * h
                        uz = (cy * cp - sy * sr * sp) * h
                        # Sunlit top-face flash vs deeper underside shade as leaf tumbles!
                        ny = abs(ry * uz - rz * uy) / (h * h + 1e-6)
                        sh = 0.72 + 0.36 * min(1.0, ny)
                    else:
                        # Settled flat on ground
                        rx, ry, rz = cy * h, 0.0, sy * h
                        ux, uy, uz = -sy * h, 0.0, cy * h
                        sh = 0.86
                    a = int(255 * min(1.0, f * 3.5))
                    c4(min(255, int(col[0] * sh)), min(255, int(col[1] * sh)), min(255, int(col[2] * sh)), a)
                    tc(u0, v1); v3(x - rx - ux, y - ry - uy, z - rz - uz)
                    tc(u1, v1); v3(x + rx - ux, y + ry - uy, z + rz - uz)
                    tc(u1, v0); v3(x + rx + ux, y + ry + uy, z + rz + uz)
                    tc(u0, v0); v3(x - rx + ux, y - ry + uy, z - rz + uz)
                    continue
                u0 = v0 = 0.
                if clouds:
                    u0, v0 = 2. * _CLOUD[k], 2. * int(rot * 40.)
                    r_, g_, b_, a = *col, int(age * 255)
                elif k == "r":
                    r_, g_, b_, a = *col, int(98 * f * f)
                elif k == "j":
                    r_, g_, b_, a = *col, int(210 * min(1., f*3))
                elif k == "flash":
                    r_, g_, b_, a = *col, int(255 * math.exp(-22. * (life0-life)))
                elif k == "b":
                    r_, g_, b_, a = col[0], col[1], col[2], int(255 * f)
                elif k == "g":                                  # stink: sickly green-yellow, fades in and out, spreads as it rises
                    r_, g_, b_ = int(168 + 50 * age), int(208 - 10 * age), 70
                    a = int(255 * math.sin(math.pi * min(1.0, max(0.0, age))) * 0.30)
                elif k == "k":
                    r_, g_, b_ = 255, int(col[1] * (0.5 + 0.5 * f)), int(col[2] * f)
                    a = int(255 * min(1.0, f * 2.0))
                else:
                    r_, g_, b_ = col[0], col[1], col[2]
                    a = int(255 * min(1.0, f * 1.6) * (0.85 if col[0] > 200 and col[1] < 200 else 0.7))
                c4(int(r_), int(g_), int(b_), a)
                h = size * .5
                if k == "r":
                    rx, ry, rz, ux, uy, uz = h, 0., 0., 0., 0., -h
                else:
                    if k in ("j", "k"):
                        # Project velocity onto the image plane for short motion streaks.
                        vx = ax*_vx + ay*_vy + az*_vz
                        vy = bx*_vx + by*_vy + bz*_vz
                        speed = math.hypot(vx, vy)
                        c, s = (vy/speed, -vx/speed) if speed > .001 else (1., 0.)
                        height = h + min(.34, speed * (.012 if k == "k" else .006))
                    elif k == "f":
                        lean = .21 * sin_(rot + 5.*age)
                        c, s = cos_(lean), sin_(lean)
                        h *= 1. - .58*age
                        height = h * (1. + 1.16*by)
                    elif clouds:
                        c, s = 1., 0.
                        height = h * (.72 if k == "p" else 1.)
                    elif k == "d":
                        angle = rot + 12. * age
                        c, s = cos_(angle), sin_(angle)
                        height = h * (.35 + .23 * cos_(angle * 1.6))
                    else:
                        c, s = cos_(rot), sin_(rot)
                        height = h
                    rx, ry, rz = (ax*c + bx*s)*h, (ay*c + by*s)*h, (az*c + bz*s)*h
                    ux, uy, uz = (bx*c - ax*s)*height, (by*c - ay*s)*height, (bz*c - az*s)*height
                tc(u0, v0+1); v3(x - rx - ux, y - ry - uy, z - rz - uz)
                tc(u0+1, v0+1); v3(x + rx - ux, y + ry - uy, z + rz - uz)
                tc(u0+1, v0); v3(x + rx + ux, y + ry + uy, z + rz + uz)
                tc(u0, v0); v3(x - rx + ux, y - ry + uy, z - rz + uz)
            RL.rlEnd()
            if clouds:
                rl.end_shader_mode()
            rl.end_blend_mode()
            if is_leaf:
                rl.rl_enable_backface_culling()
        if self.jets:
            self._draw_jets(dx, dy, dz)
        rl.rl_draw_render_batch_active()
        rl.rl_set_texture(0)
        rl.rl_enable_depth_mask()


_GLOW = {"flash", "b", "k"}     # kinds drawn additively
_RING = None
_SOFT = None
_LEAF_TEX = None
_LEAF_SHEET = None

_SPECIES_LEAF_MAP = {
    "plane": 0, "maple": 0, "sycamore": 0, "norwaymaple": 0, "fieldmaple": 0,
    "oak": 1, "turkeyoak": 1, "pubescentoak": 1, "whitepoplar": 1,
    "linden": 2, "beech": 2, "hackberry": 2, "crabapple": 2, "mulberry": 2, "catalpa": 2, "paulownia": 2, "judas": 2,
    "willow": 3,
    "oldpine": 4, "blackpine": 4, "scotspine": 4, "spruce": 4, "bluespruce": 4, "fir": 4, "cedar": 4, "atlascedar": 4, "cypress": 4,
    "birch": 5, "hornbeam": 5, "cherry": 5, "chestnut": 5, "locust": 5, "ailanthus": 5, "ash": 5, "mannaash": 5, "walnut": 5, "sophora": 5, "poplar": 5,
}


def _species_leaf_slot(species):
    return _SPECIES_LEAF_MAP.get(species) if species else None


def warm_leaf_atlas():
    """CPU-only build of the 512x256 RGBA8 falling-leaf & twig atlas (safe to call on a background loading thread)."""
    global _LEAF_SHEET
    if _LEAF_SHEET is not None:
        return _LEAF_SHEET
    from pathlib import Path
    import numpy as np
    from PIL import Image, ImageDraw
    S = 128
    sheet = np.zeros((2 * S, 4 * S, 4), dtype=np.uint8)
    root = Path(__file__).resolve().parents[1] / "assets" / "trees"
    sources = ("palmate_1.png", "lobed_1.png", "ovate_1.png", "narrow_1.png", "needles_1.png", "serrate_1.png")
    for idx, fname in enumerate(sources):
        r, c = divmod(idx, 4)
        p = root / fname
        if p.exists():
            with Image.open(p) as im:
                im = im.convert("RGBA").resize((S, S), Image.Resampling.LANCZOS)
                arr = np.asarray(im, dtype=np.float32)
                # Normalize brightness and crisp up alpha with radial margin so zero square card borders ever appear
                arr[:, :, :3] = np.clip(arr[:, :, :3] * 1.42 + 24.0, 0, 255)
                yy, xx = np.mgrid[0:S, 0:S].astype(np.float32) / (S - 1) * 2.0 - 1.0
                rad = np.sqrt(xx * xx + yy * yy)
                mask = np.clip((0.96 - rad) / 0.24, 0.0, 1.0)
                a = (arr[:, :, 3] / 255.0) * mask
                arr[:, :, 3] = np.where(a < 0.42, 0.0, np.clip(a * 1.25, 0.0, 1.0) * 255.0)
                sheet[r * S:(r + 1) * S, c * S:(c + 1) * S] = arr.astype(np.uint8)
    # Slots 6 & 7: crisp forked dark woody snapping twigs
    for idx in (6, 7):
        r, c = divmod(idx, 4)
        tw = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        dr = ImageDraw.Draw(tw)
        if idx == 6:
            dr.line([(16, 108), (64, 62), (110, 22)], fill=(195, 165, 130, 255), width=7)
            dr.line([(58, 68), (40, 28)], fill=(175, 145, 112, 255), width=4)
            dr.line([(78, 50), (108, 64)], fill=(175, 145, 112, 255), width=4)
        else:
            dr.line([(20, 98), (74, 54), (112, 34)], fill=(185, 155, 122, 255), width=6)
            dr.line([(66, 60), (92, 18)], fill=(168, 138, 108, 255), width=4)
        sheet[r * S:(r + 1) * S, c * S:(c + 1) * S] = np.asarray(tw, dtype=np.uint8)
    _LEAF_SHEET = sheet
    return sheet


def _leaf_texture():
    """Upload the cached 512x256 RGBA8 falling-leaf & snapping-twig atlas to the GPU."""
    sheet = warm_leaf_atlas()
    img = rl.gen_image_color(sheet.shape[1], sheet.shape[0], rl.BLACK)
    rl.image_format(img, rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8)
    tex = rl.load_texture_from_image(img)
    rl.unload_image(img)
    rl.update_texture(tex, rl.ffi.new("unsigned char[]", sheet.tobytes()))
    rl.gen_texture_mipmaps(tex)
    rl.set_texture_filter(tex, rl.TEXTURE_FILTER_TRILINEAR)
    rl.set_texture_wrap(tex, rl.TEXTURE_WRAP_CLAMP)
    return tex


def _soft_texture(ring=False):
    """64x64 white disc whose alpha falls smoothly to 0 at the rim, so puffs have no square edges."""
    n = 64
    img = rl.gen_image_color(n, n, rl.Color(255, 255, 255, 0))
    for j in range(n):
        for i in range(n):
            d = math.hypot((i + 0.5) / n * 2 - 1, (j + 0.5) / n * 2 - 1)
            t = max(0.0, 1.0 - abs(d - 0.8) / 0.2) if ring else max(0.0, 1.0 - d)
            rl.image_draw_pixel(img, i, j, rl.Color(255, 255, 255, int(255 * t * t * (3 - 2 * t))))
    tex = rl.load_texture_from_image(img)
    rl.unload_image(img)
    rl.set_texture_filter(tex, rl.TEXTURE_FILTER_BILINEAR)
    return tex


def soft_id():
    """Texture id of the shared soft disc (also used for ground blobs)."""
    return soft_tex().id


def soft_tex():
    """Shared soft radial disc Texture2D (created lazily on first use)."""
    global _SOFT, _RING
    if _SOFT is None:
        _SOFT = _soft_texture()
        _RING = _soft_texture(ring=True)
    return _SOFT


def read_time(text, secs):
    """Show time grows with the text length: about 14 characters a second plus a pause, never shorter than asked, a bit longer in general."""
    return max(secs * 1.3, 1.4 + len(text) * 0.075)


_PED_ACCENTS = (
    (232, 92, 88),   # warm coral
    (52, 148, 228),  # bright sky
    (144, 96, 224),  # soft lavender
    (232, 136, 40),  # tangerine
    (212, 78, 142),  # berry rose
    (36, 168, 158),  # seafoam teal
    (88, 114, 230),  # periwinkle
    (204, 102, 110), # dusty rose
)


def _name_accent(name):
    h = 2166136261
    for ch in name:
        h = ((h ^ ord(ch)) * 16777619) & 0xFFFFFFFF
    return _PED_ACCENTS[h % len(_PED_ACCENTS)]


def _wrap_lines(text, size, max_w, bold=False):
    """Wrap callout text into at most 2-3 compact comic lines."""
    if font.measure_text(text, size, bold) <= max_w:
        return [text]
    words = text.split()
    if len(words) <= 1:
        return [text]
    lines, cur = [], words[0]
    for w in words[1:]:
        cand = cur + " " + w
        if font.measure_text(cand, size, bold) <= max_w:
            cur = cand
        else:
            lines.append(cur)
            cur = w
    lines.append(cur)
    if len(lines) > 3:
        lines = lines[:2] + [" ".join(lines[2:])]
    return lines


def _spring_pop(age):
    """Cute elastic overshoot pop-in (0.28 -> 1.12 -> 0.98 -> 1.0) over 0.24 s."""
    if age <= 0.0:
        return 0.28
    if age >= 0.26:
        return 1.0
    u = age / 0.26
    return 1.0 - 0.72 * math.exp(-8.0 * u) * math.cos(u * math.pi * 2.15)


def _tri_both(a, b, c, col):
    rl.draw_triangle(a, b, c, col)
    rl.draw_triangle(a, c, b, col)


class Popups:
    """Expressive comic speech bubbles, directional edge callouts, and arcade impact stamps."""

    def __init__(self):
        self.items = []     # [text, x, y(height), z, ttl, ttl0, color, size, followed object, height above ground, meta?]
        self.street = False # street-level camera: fewer ambient bubbles
        self.t = 0.0
        self.last = -9.0

    def add(self, text, x, z, y=3.0, ttl=2.4, color=(255, 255, 255), size=22, obj=None, prio=False, who=None, role=None):
        raw_who = who
        body = text
        if raw_who is None and role in ("ped", "cop", "heli", "encounter", "mission", "bus") and ": " in text:
            head, rest = text.split(": ", 1)
            if len(head) <= 28:
                raw_who, body = head, rest
        disp_who = raw_who.split("#")[0].strip() if raw_who else ""
        if role is None:
            role = "ped" if disp_who else "sfx"
        ttl = read_time(body, ttl)
        # Avoid piling identical callouts on one spot
        for it in self.items:
            if it[0] == body and abs(it[1] - x) < 3 and abs(it[3] - z) < 3:
                return
        if self.street and not prio:              # seen from the street they fill the screen: one every 2.5 s, three at most
            if self.t - self.last < 2.5 or len(self.items) >= 3:
                return
            self.last = self.t
        meta = {
            "who": disp_who,
            "raw_who": raw_who or "",
            "role": role,
            "prio": bool(prio),
            "seed": random.random() * 6.283,
            "loud": ("!" in body) or role in ("cop", "heli", "hero"),
            "sx": None,
            "sy": None,
        }
        self.items.append([body, x, y + _gy(x, z), z, ttl, ttl, color, size, obj, y, meta])
        if len(self.items) > 24:
            self.items.pop(0)

    def update(self, dt):
        self.t += dt
        for it in self.items:
            it[4] -= dt
            meta = it[10] if len(it) > 10 else None
            # Speech callouts stay tethered over the speaker instead of drifting away into the sky.
            if meta is None or meta["role"] == "sfx":
                it[9] += dt * 0.55
            if it[8] is not None:                 # stays over the head of whoever said it
                it[1], it[3] = it[8].x, it[8].y
            it[2] = it[9] + _gy(it[1], it[3])
        self.items = [i for i in self.items if i[4] > 0]

    def _theme(self, role, disp_who, col, t_now):
        """-> (bg_rgb, text_rgb, border_rgb, badge_bg_rgb, badge_txt_rgb, is_dark)"""
        if role == "hero":
            return (244, 255, 249), (18, 36, 28), (38, 192, 130), (30, 168, 114), (255, 255, 255), False
        if role in ("cop", "heli"):
            pulse = math.sin(t_now * (14.0 if role == "heli" else 10.0)) >= 0.0
            siren = (242, 62, 74) if pulse else (54, 146, 255)
            return (18, 24, 44), (255, 236, 126), siren, siren, (255, 255, 255), True
        if role == "encounter":
            return (255, 250, 234), (36, 26, 16), (228, 154, 28), (218, 140, 22), (255, 255, 255), False
        if role == "mission":
            return (255, 244, 252), (42, 18, 38), (214, 62, 150), (198, 48, 138), (255, 255, 255), False
        if role == "bus":
            return (255, 249, 244), (34, 22, 18), (220, 68, 46), (208, 56, 38), (255, 255, 255), False
        if role == "ped":
            acc = _name_accent(disp_who or "ped")
            return (255, 252, 245), (26, 24, 32), acc, acc, (255, 255, 255), False
        # World impact / SFX popup
        return (22, 24, 34), col, col, col, (22, 24, 34), True

    def _draw_wave_bars(self, x, cy, bar_col, phase, energy):
        """Three tiny cute animated equalizer bars next to the speaker's name."""
        for j in range(3):
            v = 0.5 + 0.5 * math.sin(phase * 11.5 + j * 1.9)
            bh = max(3.0, (3.0 + 7.5 * v) * max(0.35, min(1.25, energy)))
            rl.draw_rectangle_rounded(rl.Rectangle(x + j * 4.5, cy - bh * 0.5, 2.8, bh), 0.8, 4, bar_col)

    def _draw_tail(self, bx, by, bw, bh, ax, ay, bg_c, bd_c, stacked=False):
        """Draw a comic speech tail from the bubble bottom edge pointing straight at the speaker's head (ax, ay)."""
        base_x = max(bx + 18.0, min(bx + bw - 18.0, ax))
        base_y = by + bh - 1.0
        dx, dy = ax - base_x, ay - base_y
        dist = math.hypot(dx, dy)
        if dist < 4.0:
            dx, dy, dist = 0.0, 14.0, 14.0
        max_len = 13.0 if stacked else 22.0
        if dist > max_len:
            tip_x = base_x + dx * (max_len / dist)
            tip_y = base_y + dy * (max_len / dist)
            # Cute floating comic connector dot when speaker is below (only if not colliding with a stacked bubble)
            if not stacked and dist > 38.0:
                dot_x = base_x + dx * (min(dist - 8.0, max_len + 11.0) / dist)
                dot_y = base_y + dy * (min(dist - 8.0, max_len + 11.0) / dist)
                rl.draw_circle(int(dot_x), int(dot_y), 3.8, bd_c)
                rl.draw_circle(int(dot_x), int(dot_y), 2.3, bg_c)
        else:
            tip_x, tip_y = ax, max(base_y + 7.0, ay)
        hw = 7.2
        nx, ny = dx / dist, dy / dist
        _tri_both(
            rl.Vector2(base_x - hw - 1.8, base_y - 1.0),
            rl.Vector2(tip_x + nx * 2.2, tip_y + ny * 2.2),
            rl.Vector2(base_x + hw + 1.8, base_y - 1.0),
            bd_c,
        )
        _tri_both(
            rl.Vector2(base_x - hw + 0.4, base_y - 2.5),
            rl.Vector2(tip_x - nx * 0.5, tip_y - ny * 0.5),
            rl.Vector2(base_x + hw - 0.4, base_y - 2.5),
            bg_c,
        )

    def _draw_edge_callout(self, sw, sh, fx, fy, dist_m, disp_who, body, role, col, a_frac, age, t_now, used_edges):
        """Compact directional edge pill when an important/nearby speaker is off-screen or behind the camera."""
        bg_r, txt_r, bd_r, bdg_r, bdg_t, _dark = self._theme(role, disp_who, col, t_now)
        ang = math.atan2(fy, fx)
        ca, sa = math.cos(ang), math.sin(ang)
        margin_x, margin_y = 26.0, 58.0
        short = body if len(body) <= 26 else body[:24].rstrip() + "..."
        label = f"{disp_who} ({int(dist_m)}m)" if disp_who else f"{int(dist_m)}m"
        sz_b, sz_t = 12, 14
        wb = font.measure_text(label, sz_b, True) + 14
        wt = font.measure_text(short, sz_t, False)
        pw = max(wb + 16, wt + 24)
        ph = 42.0
        # Intersect ray from screen center with padded screen rectangle
        cx, cy = sw * 0.5, sh * 0.5
        hx = max(40.0, cx - pw * 0.5 - margin_x)
        hy = max(40.0, cy - ph * 0.5 - margin_y)
        tx = hx / abs(ca) if abs(ca) > 1e-4 else 1e9
        ty = hy / abs(sa) if abs(sa) > 1e-4 else 1e9
        t_edge = min(tx, ty)
        px = cx + ca * t_edge - pw * 0.5
        py = cy + sa * t_edge - ph * 0.5
        px = max(margin_x, min(sw - margin_x - pw, px))
        py = max(margin_y, min(sh - margin_y - ph, py))
        for _ in range(4):
            hit = next((u for u in used_edges if px < u[0] + u[2] + 6 and u[0] < px + pw + 6 and py < u[1] + u[3] + 6 and u[1] < py + ph + 6), None)
            if hit is None:
                break
            py = hit[1] - ph - 8 if py > sh * 0.5 else hit[1] + hit[3] + 8
        py = max(margin_y, min(sh - margin_y - ph, py))
        used_edges.append((px, py, pw, ph))

        a_bg = int(232 * a_frac)
        a_tx = int(255 * a_frac)
        sh_c = rl.Color(0, 0, 0, int(95 * a_frac))
        bg_c = rl.Color(bg_r[0], bg_r[1], bg_r[2], a_bg)
        bd_c = rl.Color(bd_r[0], bd_r[1], bd_r[2], int(245 * a_frac))
        # Directional pointer arrow outside the pill edge pointing straight toward the speaker
        arrow_cx = px + pw * 0.5 + ca * (pw * 0.5 + 10.0)
        arrow_cy = py + ph * 0.5 + sa * (ph * 0.5 + 10.0)
        arrow_cx = max(10.0, min(sw - 10.0, arrow_cx))
        arrow_cy = max(10.0, min(sh - 10.0, arrow_cy))
        tip = rl.Vector2(arrow_cx + ca * 7.0, arrow_cy + sa * 7.0)
        left = rl.Vector2(arrow_cx - ca * 4.0 - sa * 6.5, arrow_cy - sa * 4.0 + ca * 6.5)
        right = rl.Vector2(arrow_cx - ca * 4.0 + sa * 6.5, arrow_cy - sa * 4.0 - ca * 6.5)
        _tri_both(tip, left, right, bd_c)

        rl.draw_rectangle_rounded(rl.Rectangle(px + 2, py + 3, pw, ph), 0.36, 8, sh_c)
        rl.draw_rectangle_rounded(rl.Rectangle(px, py, pw, ph), 0.36, 8, bg_c)
        rl.draw_rectangle_rounded_lines_ex(rl.Rectangle(px, py, pw, ph), 0.36, 8, 2.0, bd_c)
        # Mini speaker badge strip
        rl.draw_rectangle_rounded(rl.Rectangle(px + 7, py - 9, wb, 18), 0.55, 6, rl.Color(bdg_r[0], bdg_r[1], bdg_r[2], int(248 * a_frac)))
        font.draw_text(label, int(px + 14), int(py - 6), sz_b, rl.Color(bdg_t[0], bdg_t[1], bdg_t[2], a_tx), True)
        font.draw_text(short, int(px + 11), int(py + 16), sz_t, rl.Color(txt_r[0], txt_r[1], txt_r[2], a_tx), False)

    def draw(self, cam, hide=None, speaking=None):
        """hide: (x, z) of the player's car in the street view: no bubbles on or right round it.
        speaking: optional (who_str, loudness_float) from audio.voice_level to animate live sound waves."""
        p, q = cam.position, cam.target
        sw, sh = rl.get_screen_width(), rl.get_screen_height()
        if sw <= 0 or sh <= 0:
            sw, sh = 1920, 1080
        # Camera basis for off-screen directional edge pointers
        fx_c, fy_c, fz_c = q.x - p.x, q.y - p.y, q.z - p.z
        fn = math.sqrt(fx_c * fx_c + fy_c * fy_c + fz_c * fz_c) or 1.0
        fx_c, fy_c, fz_c = fx_c / fn, fy_c / fn, fz_c / fn
        cup = getattr(cam, "up", None)
        ux0, uy0, uz0 = (cup.x, cup.y, cup.z) if cup is not None else (0.0, 1.0, 0.0)
        rx_c = fy_c * uz0 - fz_c * uy0
        ry_c = fz_c * ux0 - fx_c * uz0
        rz_c = fx_c * uy0 - fy_c * ux0
        rn = math.sqrt(rx_c * rx_c + ry_c * ry_c + rz_c * rz_c) or 1.0
        rx_c, ry_c, rz_c = rx_c / rn, ry_c / rn, rz_c / rn
        ux_c = ry_c * fz_c - rz_c * fy_c
        uy_c = rz_c * fx_c - rx_c * fz_c
        uz_c = rx_c * fy_c - ry_c * fx_c

        spk_who, spk_loud = speaking if speaking is not None else (None, 0.0)
        used = []       # on-screen boxes so overlapping bubbles stack cleanly
        used_edges = [] # off-screen edge boxes
        t_now = self.t

        for it in self.items:
            text, x, y, z, ttl, ttl0, col, size, obj, _h = it[:10]
            meta = it[10] if len(it) > 10 else None
            if meta is None:
                role = "ped" if ": " in text else "sfx"
                disp_who = text.split(": ", 1)[0] if role == "ped" else ""
                body = text.split(": ", 1)[1] if role == "ped" else text
                raw_who, prio, seed, loud_tag = disp_who, False, 0.0, ("!" in body)
            else:
                role, disp_who, body = meta["role"], meta["who"], text
                raw_who, prio, seed, loud_tag = meta["raw_who"], meta["prio"], meta["seed"], meta["loud"]

            is_speech = role != "sfx"
            if hide is not None and not prio and (x - hide[0]) ** 2 + (z - hide[1]) ** 2 < 36.0:
                continue

            age = max(0.0, ttl0 - ttl)
            fade_in = min(1.0, age / 0.14) if age < 0.14 else 1.0
            fade_out = min(1.0, ttl / 0.32) if ttl < 0.32 else 1.0
            a_frac = fade_in * fade_out
            if a_frac <= 0.01:
                continue

            vx, vy, vz = x - p.x, y - p.y, z - p.z
            fwd_d = vx * fx_c + vy * fy_c + vz * fz_c
            dist_m = math.sqrt(vx * vx + vy * vy + vz * vz)

            sp = rl.get_world_to_screen(rl.Vector3(x, y, z), cam) if fwd_d > 0.2 else None
            on_screen = sp is not None and -40.0 <= sp.x <= sw + 40.0 and -20.0 <= sp.y <= sh + 40.0

            if not on_screen:
                # Show cute directional edge callout for important or nearby off-screen speakers!
                if is_speech and (prio or role in ("cop", "heli", "encounter", "mission", "hero") or dist_m < 45.0):
                    right_d = vx * rx_c + vy * ry_c + vz * rz_c
                    up_d = vx * ux_c + vy * uy_c + vz * uz_c
                    if fwd_d <= 0.2:
                        # Behind the camera: project strongly toward left/right/bottom edge
                        up_d = -abs(up_d) - 0.55 * max(1.0, abs(fwd_d))
                    self._draw_edge_callout(sw, sh, right_d, -up_d, dist_m, disp_who, body, role, col, a_frac, age, t_now, used_edges)
                continue

            # Smooth screen anchor tracking so moving speakers glide instead of jittering
            ax, ay = float(sp.x), float(sp.y)
            if meta is not None:
                if meta["sx"] is None or abs(ax - meta["sx"]) > 160.0 or abs(ay - meta["sy"]) > 160.0:
                    meta["sx"], meta["sy"] = ax, ay
                else:
                    meta["sx"] += (ax - meta["sx"]) * 0.38
                    meta["sy"] += (ay - meta["sy"]) * 0.38
                ax, ay = meta["sx"], meta["sy"]

            # Elastic spring pop-in + gentle exit shrink + distance scaling
            pop_s = _spring_pop(age)
            exit_s = 0.88 + 0.12 * fade_out
            dist_s = 1.0 if not is_speech else max(0.84, min(1.06, 1.10 - dist_m * 0.0045))
            scale = pop_s * exit_s * dist_s
            eff_size = max(13, int(round(size * dist_s)))

            bg_r, txt_r, bd_r, bdg_r, bdg_t, is_dark = self._theme(role, disp_who, col, t_now)
            a_bg = int((236 if is_speech else 212) * a_frac)
            a_tx = int(255 * a_frac)
            a_bd = int(248 * a_frac)
            bg_c = rl.Color(bg_r[0], bg_r[1], bg_r[2], a_bg)
            txt_c = rl.Color(txt_r[0], txt_r[1], txt_r[2], a_tx)
            bd_c = rl.Color(bd_r[0], bd_r[1], bd_r[2], a_bd)
            sh_c = rl.Color(0, 0, 0, int(92 * a_frac))

            # Expanding sound-origin ripple ring right at the speaker's head during the first 0.50 s!
            if is_speech and age < 0.50:
                ru = age / 0.50
                r1 = 5.0 + 26.0 * (1.0 - (1.0 - ru) * (1.0 - ru))
                ra1 = int(190 * (1.0 - ru) * a_frac)
                rl.draw_ring(rl.Vector2(ax, ay + 4.0), max(1.0, r1 - 2.2), r1, 0, 360, 24, rl.Color(bd_r[0], bd_r[1], bd_r[2], ra1))
                if age > 0.10:
                    ru2 = (age - 0.10) / 0.40
                    r2 = 4.0 + 18.0 * (1.0 - (1.0 - ru2) * (1.0 - ru2))
                    ra2 = int(150 * (1.0 - ru2) * a_frac)
                    rl.draw_ring(rl.Vector2(ax, ay + 4.0), max(1.0, r2 - 1.6), r2, 0, 360, 20, rl.Color(bd_r[0], bd_r[1], bd_r[2], ra2))
                if loud_tag and age < 0.34:
                    bu = age / 0.34
                    ba = int(210 * (1.0 - bu) * a_frac)
                    for k_ in (-0.85, 0.0, 0.85):
                        a_ray = -math.pi * 0.5 + k_
                        r0, r_end = 10.0 + 10.0 * bu, 18.0 + 18.0 * bu
                        rl.draw_line_ex(
                            rl.Vector2(ax + math.cos(a_ray) * r0, ay + math.sin(a_ray) * r0),
                            rl.Vector2(ax + math.cos(a_ray) * r_end, ay + math.sin(a_ray) * r_end),
                            2.2, rl.Color(bd_r[0], bd_r[1], bd_r[2], ba),
                        )

            # Word-wrap speech text into compact comic proportions
            max_line_w = 340 if role in ("cop", "heli", "encounter", "mission") else 290
            lines = _wrap_lines(body, eff_size, max_line_w, bold=(not is_speech or role in ("cop", "heli")))
            line_ws = [font.measure_text(ln, eff_size, bold=(not is_speech or role in ("cop", "heli"))) for ln in lines]
            text_w = max(line_ws) if line_ws else 40
            line_h = int(eff_size * 1.18)
            pad_x, pad_y = (14.0, 8.0) if is_speech else (12.0, 6.0)
            top_extra = 8.0 if (is_speech and disp_who) else 0.0
            bw = max(text_w + pad_x * 2.0, 76.0 if is_speech else 44.0)
            bh = len(lines) * line_h + pad_y * 2.0 + top_extra - int(eff_size * 0.14)

            # Badge sizing (perched neatly on top-left lip of bubble)
            badge_h = 19.0
            badge_sz = max(11, min(14, eff_size - 5))
            has_badge = is_speech and bool(disp_who)
            is_active_talker = bool(spk_who and raw_who and (spk_who == raw_who or spk_who.split("#")[0] == disp_who))
            show_waves = has_badge and (is_active_talker or age < 1.15)
            badge_w = (font.measure_text(disp_who, badge_sz, True) + 22.0 + (16.0 if show_waves else 0.0)) if has_badge else 0.0
            if has_badge:
                bw = max(bw, badge_w + 18.0)

            # Cute gentle bob + shout impact wiggle + exit lift
            bob = math.sin(age * 4.2 + seed) * 2.6 if is_speech else 0.0
            shake_x = (math.sin(age * 52.0) * 3.4 * (1.0 - age / 0.26)) if (loud_tag and age < 0.26) else 0.0
            exit_lift = (1.0 - fade_out) * 12.0

            # Position bubble neatly above speaker head (ax, ay) and clamp cleanly on screen
            tail_gap = 15.0 if is_speech else 6.0
            bx = ax - bw * 0.5 + shake_x
            by = ay - bh - tail_gap + bob - exit_lift
            bx = max(12.0, min(sw - bw - 12.0, bx))
            by = max(24.0 if has_badge else 10.0, min(sh - bh - 18.0, by))

            # Stack cleanly without colliding: try pushing up, or sidestep left/right when near the top of the screen
            top_pad = (badge_h * 0.65 + 4.0) if has_badge else 4.0
            top_min = 24.0 if has_badge else 8.0
            stacked = False
            for _ in range(6):
                hit = next((u for u in used if bx < u[0] + u[2] + 8 and u[0] < bx + bw + 8 and (by - top_pad) < u[1] + u[3] + 10 and u[1] < by + bh + 16), None)
                if hit is None:
                    break
                up_y = hit[1] - bh - 18.0
                if up_y >= top_min:
                    by = up_y
                    stacked = True
                else:
                    # Near top edge: slide horizontally to whichever side of the blocker fits better
                    right_x = hit[0] + hit[2] + 12.0
                    left_x = hit[0] - bw - 12.0
                    if (ax >= hit[0] + hit[2] * 0.5 and right_x + bw <= sw - 12.0) or left_x < 12.0:
                        bx = min(sw - bw - 12.0, right_x)
                    else:
                        bx = max(12.0, left_x)
                    stacked = True
            by = max(top_min, by)
            used.append((bx, by - top_pad, bw, bh + top_pad))

            # Apply spring pop-in scale anchored around the bottom-center (tail origin)
            sw_b, sh_b = bw * scale, bh * scale
            sbx = bx + (bw - sw_b) * 0.5
            sby = by + (bh - sh_b)

            if is_speech:
                # 1. Soft drop shadow
                rl.draw_rectangle_rounded(rl.Rectangle(sbx + 2.5, sby + 4.0, sw_b, sh_b), 0.36, 10, sh_c)
                # 2. Directional comic tail pointing straight at speaker's head (ax, ay)
                if scale > 0.45:
                    self._draw_tail(sbx, sby, sw_b, sh_b, ax, ay, bg_c, bd_c, stacked=stacked)
                # 3. Main rounded bubble card + subtle inner top gloss + crisp colored outline
                rl.draw_rectangle_rounded(rl.Rectangle(sbx, sby, sw_b, sh_b), 0.36, 10, bg_c)
                if not is_dark and sh_b > 16.0:
                    rl.draw_rectangle_rounded(rl.Rectangle(sbx + 5.0, sby + 2.5, max(8.0, sw_b - 10.0), max(4.0, sh_b * 0.26)), 0.5, 6, rl.Color(255, 255, 255, int(115 * a_frac)))
                rl.draw_rectangle_rounded_lines_ex(rl.Rectangle(sbx, sby, sw_b, sh_b), 0.36, 10, 2.2 if role in ("cop", "heli", "hero") else 1.8, bd_c)
                # 4. Re-stamp tiny seamless fill patch over the tail join so outline doesn't cut across tail base
                if scale > 0.45:
                    tbx = max(sbx + 18.0, min(sbx + sw_b - 18.0, ax))
                    rl.draw_rectangle(int(tbx - 6.5), int(sby + sh_b - 3.5), 13, 4, bg_c)

                # 5. Cute floating speaker badge pill perched on the top-left lip
                if has_badge and scale > 0.55:
                    bsx, bsy = sbx + 10.0, sby - badge_h * 0.56
                    rl.draw_rectangle_rounded(rl.Rectangle(bsx + 1.0, bsy + 2.0, badge_w, badge_h), 0.55, 8, rl.Color(0, 0, 0, int(70 * a_frac)))
                    rl.draw_rectangle_rounded(rl.Rectangle(bsx, bsy, badge_w, badge_h), 0.55, 8, rl.Color(bdg_r[0], bdg_r[1], bdg_r[2], int(252 * a_frac)))
                    # Little indicator dot inside badge (pulses on cops/active talkers)
                    dot_r = 3.2 if role in ("cop", "heli", "hero") else 2.6
                    rl.draw_circle(int(bsx + 8.5), int(bsy + badge_h * 0.5), dot_r, rl.Color(bdg_t[0], bdg_t[1], bdg_t[2], int(235 * a_frac)))
                    font.draw_text(disp_who, int(bsx + 15.0), int(bsy + (badge_h - badge_sz) * 0.5), badge_sz, rl.Color(bdg_t[0], bdg_t[1], bdg_t[2], a_tx), True)
                    if show_waves:
                        wx = bsx + badge_w - 16.0
                        energy = (0.55 + spk_loud * 2.8) if is_active_talker else max(0.35, 1.0 - age / 1.3)
                        self._draw_wave_bars(wx, bsy + badge_h * 0.5, rl.Color(bdg_t[0], bdg_t[1], bdg_t[2], int(235 * a_frac)), t_now + seed, energy)

                # 6. Crisp wrapped dialogue text
                if scale > 0.55:
                    ty_txt = sby + pad_y * scale + top_extra * scale
                    is_bold_body = role in ("cop", "heli")
                    for li, ln in enumerate(lines):
                        tx_txt = sbx + (sw_b - line_ws[li]) * 0.5
                        font.draw_text(ln, int(tx_txt), int(ty_txt + li * line_h), eff_size, txt_c, is_bold_body)
            else:
                # Cute punchy arcade/comic impact pill for non-speech SFX (+1 бурек, БУМ!, БИП!, etc.)
                rl.draw_rectangle_rounded(rl.Rectangle(sbx + 2.0, sby + 3.0, sw_b, sh_b), 0.45, 8, sh_c)
                rl.draw_rectangle_rounded(rl.Rectangle(sbx, sby, sw_b, sh_b), 0.45, 8, bg_c)
                rl.draw_rectangle_rounded_lines_ex(rl.Rectangle(sbx, sby, sw_b, sh_b), 0.45, 8, 1.8, bd_c)
                if scale > 0.55:
                    ty_txt = sby + pad_y * scale
                    for li, ln in enumerate(lines):
                        tx_txt = sbx + (sw_b - line_ws[li]) * 0.5
                        font.draw_text(ln, int(tx_txt), int(ty_txt + li * line_h), eff_size, txt_c, True)


class Gains:
    """+N ден. numbers that pop up where you earned them, wiggle, then fly into the money counter with a coin trail."""

    def __init__(self):
        self.items = []     # [amount, world x, world z, age, screen start (x, y) or None, seed]
        self.pulse = 0.0    # the counter swells when money lands

    def add(self, amount, x, z):
        for it in self.items:                      # merge rapid gains at the same spot (machine-gun fire)
            if it[3] < 0.35 and abs(it[1] - x) < 4 and abs(it[2] - z) < 4 and (it[0] < 0) == (amount < 0):
                it[0] += amount
                return
        self.items.append([amount, x, z, 0.0, None, random.random() * 6.28])
        if len(self.items) > 30:
            self.items.pop(0)

    def update(self, dt):
        for it in self.items:
            it[3] += dt
        n0 = len(self.items)
        self.items = [i for i in self.items if i[3] < 1.6]
        if len(self.items) < n0:
            self.pulse = 1.0
        self.pulse = max(0.0, self.pulse - dt * 2.5)

    def draw(self, cam, target):
        tx, ty = target
        for it in self.items:
            amt, x, z, age, start, seed = it
            if start is None:
                sp = rl.get_world_to_screen(rl.Vector3(x, 2.0 + _gy(x, z), z), cam)
                start = it[4] = (sp.x, sp.y)
            if amt < 0:                                  # a fine: red, sinks and fades where the thing broke
                txt, size = f"{amt}" + TXT("fx.0001"), int(26 + min(14.0, (-amt) ** 0.5 * 0.7))
                a, w = int(255 * min(1.0, (1.6 - age) / 0.5)), font.measure_text(txt, size, True)
                px, py = start[0] - w / 2 + math.sin(age * 45 + seed) * 5 * max(0.0, 1 - age * 3), start[1] - 40 + 45 * age
                font.draw_text(txt, int(px) + 2, int(py) + 2, size, rl.Color(0, 0, 0, a // 2), bold=True)
                font.draw_text(txt, int(px), int(py), size, rl.Color(255, 74, 60, a), bold=True)
                continue
            if age < 0.55:                               # pop + wiggle on the spot
                k = age / 0.55
                px = start[0] + math.sin(age * 38 + seed) * 6 * (1 - k)
                py = start[1] - 34 * math.sin(k * 1.57)
                big = min(18.0, amt ** 0.5 * 1.6)                                      # bigger pay, bigger number
                over = 1.0 + 0.45 * math.sin(min(1.0, age / 0.3) * 3.14) * (1 - k)     # overshoot "pop" that settles
                size = int((20 + big + 18 * math.sin(min(1.0, age / 0.18) * 1.57)) * over - 6 * k)
                if age < 0.4:                                                          # burst of sparks around the hit
                    kb = age / 0.4
                    for j in range(8):
                        an = seed + j * 0.785
                        r0, r1 = 10 + 26 * kb, 18 + 40 * kb
                        rl.draw_line_ex(rl.Vector2(px + math.cos(an) * r0, py + math.sin(an) * r0),
                                        rl.Vector2(px + math.cos(an) * r1, py + math.sin(an) * r1), 3 * (1 - kb) + 1,
                                        rl.Color(255, 230, 120, int(230 * (1 - kb))))
            else:                                        # swoop into the counter on a curve
                k = min(1.0, (age - 0.55) / 1.0)
                e = k * k * (3 - 2 * k)
                sx, sy = start[0], start[1] - 34
                cx, cy = (sx + tx) / 2 + 120 * math.sin(seed), min(sy, ty) - 80
                px = (1 - e) ** 2 * sx + 2 * (1 - e) * e * cx + e * e * tx
                py = (1 - e) ** 2 * sy + 2 * (1 - e) * e * cy + e * e * ty
                py += math.sin(age * 22 + seed) * 4 * (1 - e)
                size = int(30 - 14 * e)
                for j in range(1, 4):                    # coin trail
                    e2 = max(0.0, e - j * 0.06)
                    qx = (1 - e2) ** 2 * sx + 2 * (1 - e2) * e2 * cx + e2 * e2 * tx
                    qy = (1 - e2) ** 2 * sy + 2 * (1 - e2) * e2 * cy + e2 * e2 * ty
                    rl.draw_circle(int(qx), int(qy), 6 - j, rl.Color(250, 210, 60, 200 - j * 50))
            txt = (f'+{amt}' + TXT("fx.0001"))
            w = font.measure_text(txt, size, True)
            a = 255 if age < 1.4 else int(255 * (1.6 - age) / 0.2)
            font.draw_text(txt, int(px - w / 2) + 2, int(py) + 2, size, rl.Color(0, 0, 0, a // 2), bold=True)
            hot = min(1.0, amt / 60.0)                                                  # small pay is gold, big pay glows orange-red
            font.draw_text(txt, int(px - w / 2), int(py), size, rl.Color(255, int(215 - 110 * hot), int(70 - 30 * hot), a), bold=True)
