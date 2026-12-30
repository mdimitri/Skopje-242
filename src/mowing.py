"""Day shift on the actual streamed lawn. Coordinates are world metres."""

import math
import random
import zlib
import numpy as np
import pyray as rl

GROW = 360.0
TARGET = 0.85
MOUNT = 0.65


def sites(w, key, mask):
    """Worker side. Fit unobstructed strips to the grass raster, longest first."""
    size = int(w.chunk)
    x0, z0 = (k * size for k in key)
    u = np.arange(size * 2) * 0.5 + 0.25
    px = ((u + w.margin) * len(mask) / (size + 2 * w.margin)).astype(int)
    ok = mask[np.ix_(px, px)]
    x, z = x0 + u, z0 + u
    ix, iz = ((x + w.hx) // w.cell).astype(int), ((z + w.hy) // w.cell).astype(int)
    surface = np.frombuffer(w.surf, np.uint8).reshape(w.ncy, w.ncx)
    ok &= surface[np.ix_(iz.clip(0, w.ncy - 1), ix.clip(0, w.ncx - 1))] == 0
    for i in np.unique(x // 300):
        for j in np.unique(z // 300):
            raw = (w.road_surface_tiles or {}).get((i, j))
            if raw:
                tile = np.frombuffer(zlib.decompress(raw), "B").reshape(600, 600)
                a, b = x // 300 == i, z // 300 == j
                ok[np.ix_(b, a)] &= tile[np.ix_((z[b] * 2 % 600).astype(int), (x[a] * 2 % 600).astype(int))] == 0
    ok = ok.reshape(size, 2, size, 2).all(axis=(1, 3))
    near = np.zeros_like(ok)

    def box(a, b, c, d, pad):
        return (
            slice(max(0, math.floor(b - z0 - pad)), max(0, math.ceil(d - z0 + pad))),
            slice(max(0, math.floor(a - x0 - pad)), max(0, math.ceil(c - x0 + pad))),
        )

    for bi in w.chunks.get(key, {}).get("b", ()):
        bounds = w.buildings[bi]["bb"]
        ok[box(*bounds, 1)] = False
        near[box(*bounds, 6)] = True
    if not ok.any():
        return []
    points = w.points_near(x0 + size / 2, z0 + size / 2, size / 2 + 2)
    if points:
        # Accumulate rectangle corners once, including repeated and clipped obstacles.
        boxes = np.asarray([p[:3] for p in points], dtype=float)
        centres = boxes[:, :2] - (x0, z0)
        pad = boxes[:, 2:] + .45
        left, top = np.floor(centres - pad).clip(0, size).astype(int).T
        right, bottom = np.ceil(centres + pad).clip(0, size).astype(int).T
        delta = np.zeros((size+1, size+1), np.int32)
        np.add.at(delta, (top, left), 1)
        np.add.at(delta, (bottom, right), 1)
        np.add.at(delta, (top, right), -1)
        np.add.at(delta, (bottom, left), -1)
        delta.cumsum(0, out=delta)
        delta.cumsum(1, out=delta)
        ok &= delta[:-1, :-1] == 0
    if w.hilly:
        xx, zz = np.meshgrid(x[::2], z[::2])
        heights = w.th_v(xx.ravel(), zz.ravel()).reshape(ok.shape)
        ok &= np.hypot(*np.gradient(heights)) < 0.16
    if not ok.any():
        return []
    sums = np.zeros((size + 1, size + 1), np.int32)
    dirty = True
    out = []
    # Largest first. Two cut samples per shader byte pair allow up to 360 m².
    for length, width in ((24, 14), (21, 12), (18, 10), (15, 9), (12, 8),
                          (14, 7), (12, 6), (10, 5), (9, 5), (8, 4), (6, 4)):
        for dx, dz in ((length, width), (width, length)):
            # One metre clearance on all sides for turns and the trimmer.
            a, b = dx + 2, dz + 2
            if dirty:
                # The integral image stays valid until a strip is actually reserved.
                ok.cumsum(0, dtype=np.int32, out=sums[1:, 1:])
                sums[1:, 1:].cumsum(1, out=sums[1:, 1:])
                dirty = False
            rows, cols = np.where(sums[b:, a:] + sums[:-b, :-a] - sums[:-b, a:] - sums[b:, :-a] == a * b)
            for k in range(0, len(rows), max(1, len(rows) // 80)):
                i, j = int(cols[k]), int(rows[k])
                if not ok[j : j + b, i : i + a].all():
                    continue
                foot = width < 8 or near[j : j + b, i : i + a].any()
                if foot and width >= 8:
                    continue
                out.append((x0 + i + 1, z0 + j + 1, dx, dz, bool(foot)))
                ok[max(0, j - 14) : j + b + 14, max(0, i - 14) : i + a + 14] = False
                dirty = True
                if len(out) >= 12:
                    return out
    return out


class Field:
    def __init__(self, site, day=0):
        self.x, self.z, self.w, self.h, self.foot = site
        self.cx, self.cz = self.x + self.w / 2, self.z + self.h / 2
        self.cut = np.full((2 * self.h, 2 * self.w), -GROW, np.float64)
        self.cols = np.arange(2 * self.w) * 0.5 + self.x + 0.25
        self.rows = np.arange(2 * self.h) * 0.5 + self.z + 0.25
        self.swing = self.phase = self.speed = self.steer = self.cool = 0.0
        self.route = []
        # The long axis minimises the number of headland turns.
        length, width = max(self.w, self.h), min(self.w, self.h)
        lanes = math.ceil(width / (1.3 if self.foot else 1.65))
        for i in range(lanes):
            for end in (i % 2, 1 - i % 2):
                u = 0.45 + end * (length - 0.9)
                v = width * (i + 0.5) / lanes
                a, b = (u, v) if self.w >= self.h else (v, u)
                self.route.append((self.x + a, self.z + b))
        self.p, self.q = self.route[0]
        self.yaw = 0.0 if self.w >= self.h else math.pi / 2
        self.next = 1
        self.rest = 0.0
        self.spoken = -100.0
        self.paid = -GROW
        self.day, self.passes = day, 0
        self.state = "work"
        # A slatted bench in the site's clear one-metre border, facing the cut.
        self.bench = (self.cx, self.z - 0.55, math.pi / 2) if self.w >= self.h else (self.x - 0.55, self.cz, 0)
        self.worker = self.p, self.q, self.yaw
        self.stride = self.elapsed = self.motor = 0.0
        self.watching = False
        self.bounce = self.spring = self.pitch = self.roll = 0.0
        self.pitch_rate = self.roll_rate = self.previous_speed = 0.0
        self.rng = random.Random(self.x * 521 + self.z)
        self.flying = []
        self.scatter()

    @property
    def working(self):
        return self.state == "work"

    def scatter(self):
        self.debris = [(self.rng.choice(self.cols), self.rng.choice(self.rows), i % 2 + 1)
                       for i in range(max(3, self.cut.size // 60))]

    def finish_pass(self, now):
        self.passes += 1
        self.rest = now + GROW
        self.state, self.elapsed = "out", 0.0
        self.speed = 0.0
        if self.passes == 1:
            self.route.reverse()
            self.next = 0

    def walk(self, dt, now):
        """Walk across the cleared site, away from the parked tool or back to it."""
        self.elapsed += dt
        if self.state == "rest":
            if self.passes == 2 and self.elapsed >= 12:
                self.state = "leave"
            elif self.passes == 1 and now >= self.rest:
                self.scatter()
                self.state = "back"
            else:
                return
        if self.state == "back":
            goal = self.p, self.q
        elif self.state == "leave":
            goal = self.x + self.w + 0.6, self.z + self.h + 0.6
        elif self.state == "watch":
            a, b, yaw = self.bench
            goal = a + .6 * math.cos(yaw), b + .6 * math.sin(yaw)
        else:
            goal = self.bench[:2]
        x, z, yaw = self.worker
        dx, dz = goal[0] - x, goal[1] - z
        dist = math.hypot(dx, dz)
        step = min(1.48 * dt, dist)
        self.stride += step
        if dist > step:
            self.worker = x + dx * step / dist, z + dz * step / dist, math.atan2(dz, dx)
        elif self.state != "watch":
            self.worker = self.bench if self.state == "out" else (*goal, self.yaw)
            self.state = {"back": "work", "out": "rest", "leave": "gone"}[self.state]
            self.elapsed = 0.0
        else:
            self.watching = True
            self.worker = *goal, math.atan2(self.q - goal[1], self.p - goal[0])

    def eject(self, x, z, kind):
        a = self.yaw + self.rng.uniform(0.55, 2.45)
        v = self.rng.uniform(1.2, 4.2)
        self.flying.append((x, z, v * math.cos(a), v * math.sin(a), self.rng.uniform(1.3, 3.6), kind, 0.0))

    def animate(self, w, dt, running):
        self.flying = [(x, z, u, v, up, k, t + dt) for x, z, u, v, up, k, t in self.flying if t + dt < up / 4.905]
        if not running:
            return
        self.motor += dt
        if self.foot:
            return
        c, s = math.cos(self.yaw), math.sin(self.yaw)
        heights = [w.ground_y(self.p + a*c - b*s, self.q + a*s + b*c)
                   for a in (-0.52, 0.58) for b in (-0.49, 0.49)]
        rear_l, rear_r, fl, fr = heights
        dt = min(dt, 0.05)
        accel = max(-7, min(7, (self.speed - self.previous_speed) / max(dt, .001)))
        self.previous_speed = self.speed
        pitch = (fl + fr - rear_l - rear_r) / 2.2 + .009 * accel
        roll = (rear_r + fr - rear_l - fl) / 1.96 + .019 * self.speed * self.steer
        # Uneven turf excites the springs by distance travelled, independent of engine vibration.
        pitch += .022 * math.sin(3.6 * self.phase)
        roll += .029 * math.sin(4.3 * self.phase)
        self.pitch_rate += (104 * (pitch - self.pitch) - 9 * self.pitch_rate) * dt
        self.roll_rate += (88 * (roll - self.roll) - 8 * self.roll_rate) * dt
        self.pitch += self.pitch_rate * dt
        self.roll += self.roll_rate * dt
        target = sum(heights) / 4 - w.ground_y(self.p, self.q) + .032 * math.sin(5 * self.phase)
        self.spring += (145 * (target - self.bounce) - 9 * self.spring) * dt
        self.bounce += self.spring * dt

    def stamp(self, x, z, radius, now):
        hit = (self.cols - x) ** 2 + (self.rows[:, None] - z) ** 2 <= radius**2
        fresh = np.count_nonzero(hit & (now - self.cut >= GROW * 0.65))
        outlet = .18 if self.foot else .83
        for _ in range(min(12, fresh * 3)):
            self.eject(x - outlet*math.sin(self.yaw), z + outlet*math.cos(self.yaw), 0)
        for item in self.debris[:]:
            a, b, kind = item
            if (a - x)**2 + (b - z)**2 <= radius**2:
                self.debris.remove(item)
                self.eject(a, b, kind)
                if not self.foot:
                    side = (b-z)*math.cos(self.yaw) - (a-x)*math.sin(self.yaw)
                    self.spring = 1.05 if kind == 1 else .78
                    self.roll_rate = math.copysign(1.35, side)
                    self.pitch_rate = .95 if self.speed >= 0 else -.95
                    self.speed *= .78
        self.cut[hit] = now

    def head(self):
        a = self.yaw + self.swing
        return self.p + 1.12 * math.cos(a), self.q + 1.12 * math.sin(a)

    def move(self, dt, now, controls=None):
        old = self.swing
        if controls is None:
            a, b = self.route[self.next]
            dx, dz = a - self.p, b - self.q
            dist = math.hypot(dx, dz)
            turn = math.remainder(math.atan2(dz, dx) - self.yaw, math.tau)
            self.steer = max(-1.0, min(1.0, turn * 2))
            self.yaw += max(-dt * 3, min(dt * 3, turn))
            self.speed = 0.0 if abs(turn) > 0.05 else min(dist / dt, 0.83 if self.foot else 2.1)
            if self.foot:
                self.swing = 0.87 * math.sin(now * 5.8)
            if dist < 0.04:
                self.next += 1
                if self.next == len(self.route):
                    self.finish_pass(now)
        else:
            throttle, steer, mouse = controls
            if self.foot:
                self.steer = steer
                self.yaw += steer * dt * 2.35
                self.speed += (throttle * 2.25 - self.speed) * min(1, dt * 9)
                self.swing = max(-1.0, min(1.0, old + mouse * 0.012))
            else:
                self.steer += (steer - self.steer) * (1 - math.exp(-5.5 * dt))
                rate = 3.2 if not throttle else 8.5 if throttle * self.speed < 0 else 4.4
                target = throttle * (4.5 if throttle > 0 else 2.8)
                self.speed += max(-rate * dt, min(rate * dt, target - self.speed))
                turn = 1.23 - .09 * abs(self.speed)
                self.yaw += self.steer * turn * dt * (-1 if self.speed < 0 else 1)
        pad = 0.12 if self.foot else 0.45
        self.p = min(self.x + self.w - pad, max(self.x + pad, self.p + self.speed * dt * math.cos(self.yaw)))
        self.q = min(self.z + self.h - pad, max(self.z + pad, self.q + self.speed * dt * math.sin(self.yaw)))
        self.phase += self.speed * dt
        if controls is None:
            self.worker = self.p, self.q, self.yaw
        if not self.foot:
            self.stamp(self.p, self.q, 0.99, now)
        elif abs(old - self.swing) > 0.001:
            end = self.swing
            steps = math.ceil(abs(end - old) / 0.14)
            for i in range(1, steps + 1):
                self.swing = old + (end - old) * i / steps
                self.stamp(*self.head(), 0.48, now)
            self.swing = end
        self.cool -= dt
        if self.foot and abs(old - self.swing) > 0.035 and self.cool <= 0:
            self.cool = 0.36
            return True
        return False

    def start(self, now):
        self.todo = now - self.cut >= GROW * 0.65
        # Leave the most recent strip short when taking over a nearly finished job.
        needed = math.ceil(self.cut.size * .90) - np.count_nonzero(self.todo)
        if needed > 0:
            short = np.flatnonzero(~self.todo)
            regrow = short[np.argsort(self.cut.flat[short], kind="stable")[:needed]]
            self.cut.flat[regrow] = now - GROW
            self.todo.flat[regrow] = True
        self.reward = 30 + int(self.todo.sum() * (0.65 if self.foot else 0.22))
        self.left = 22 + self.todo.sum() * (0.38 if self.foot else 0.11)
        self.started = now
        self.score = self.speed = self.steer = self.previous_speed = 0.0
        self.finished = False

    def play(self, dt, controls):
        """Apply one player input, returning a swipe and a one-time payout."""
        if self.finished:
            return False, 0
        elapsed = min(dt, self.left)
        swipe = self.move(min(elapsed, 0.06), self.started, controls)
        self.left -= elapsed
        if self.progress():
            self.finished = True
            self.paid = self.started
            self.finish_pass(self.started)
            self.speed = 0.0
            return swipe, self.reward
        self.finished = self.left <= 0
        return swipe, 0

    def progress(self):
        self.score = np.count_nonzero(self.todo & (self.cut >= self.started)) / max(1, self.todo.sum())
        return self.score >= TARGET


# Four outer courts and the two halves of the central lawn at Novo Lisiče.
NOVO = {
    (31, 10): (3800, 1260),
    (35, 10): (4240, 1270),
    (31, 13): (3780, 1620),
    (35, 13): (4240, 1620),
    (33, 11): (4030, 1410),
    (33, 12): (4050, 1450),
}


def assign(key, candidates):
    if not candidates:
        return None
    i, j = key
    if 31 <= i <= 35 and 10 <= j <= 13 and key not in NOVO:
        return None
    x, z = NOVO.get(key, ((i + 0.5) * 120, (j + 0.5) * 120))

    def cost(site):
        a, b, w, h, foot = site
        return math.hypot(a + w / 2 - x, b + h / 2 - z) - 0.24 * w * h

    return min(candidates, key=cost)


class Shift:
    def __init__(self):
        import modelpool
        self.poses = modelpool.Builder(limit=4)
        self.now = 0.0
        self.fields = {}
        self.visible = []
        self.models = {}
        self.parts = {}
        self.grass = {}
        self.active = self.offer = None
        self.result = ""

    def growth(self, f):
        now = f.started if self.active is f else self.now
        return np.clip((now - f.cut) / GROW, 0, 1).astype(np.float32)

    def tufts(self, w, f):
        if f not in self.grass:
            import grass, medians

            rng = np.random.default_rng((f.x * 521 + f.z) & 0xFFFFFFFF)
            x, z = np.meshgrid(f.cols, f.rows)
            x = np.repeat(x, 3) + rng.uniform(-0.24, 0.24, x.size * 3)
            z = np.repeat(z, 3) + rng.uniform(-0.24, 0.24, z.size * 3)
            n = len(x)
            h = w.th_v(x, z) if w.hilly else np.zeros(n)
            arrays = medians.sprites(
                np.column_stack((x, h, z)),
                rng.uniform(0.24, 0.42, n),
                rng.uniform(0.43, 0.75, n),
                112 + rng.integers(0, 12, n),
                np.full((n, 3), (196, 225, 164)),
            )
            self.grass[f] = grass.flower_model(arrays)
        return self.grass[f]

    def sound(self, aud, levels):
        for foot, name in enumerate(("lawn_motor", "trim_motor")):
            vol, pitch = levels.get(bool(foot), (0.0, 1.0))
            aud.loop(name, vol, pitch, bus="sfx")

    def update(self, sim, dt, aud, say, available):
        import gl3d

        self.now += dt
        w = sim.w
        x, z = sim.focus()[:2]
        day = 7 <= sim.clock.hour < 19 and sim.clock.dark < 0.45
        self.visible = []
        self.offer = None
        levels = {}
        best = 4.5
        i, j = math.floor(x / w.chunk), math.floor(z / w.chunk)
        for a in range(i - 1, i + 2):
            for b in range(j - 1, j + 2):
                key = a, b
                site = w.lawns.get(key)
                if not site:
                    continue
                f = self.fields.get(key)
                if f is None or f.day != sim.clock.day:
                    f = self.fields[key] = Field(site, sim.clock.day)
                    if not day:
                        f.state = "off"
                    else:
                        pose = (f.foot, -1, 0, None, "work", 8)
                        if pose not in self.models:
                            self.poses.want(pose, ("groundskeeper", *pose))
                if math.hypot(f.cx - x, f.cz - z) > 88:
                    continue
                self.visible.append(f)
                if f.state == "off" and day:
                    f.state = "work"
                if f.state in ("off", "gone"):
                    continue
                if not day:
                    f.state = "leave"
                if not f.working:
                    f.animate(w, dt, False)
                    f.walk(dt, self.now)
                    if f.state == "rest" and f.elapsed - dt < 0.65 <= f.elapsed:
                        volume = 0.65 * max(0, 1 - math.dist((x, z), f.bench[:2]) / 18)
                        if volume:
                            aud.play("beer_open", volume)
                    continue
                d = math.hypot(f.p - x, f.q - z)
                vol = 0.49 * max(0, 1 - d / 42) ** 2
                if dt > 0 and f.move(dt, self.now) and vol > 0.01:
                    aud.play("trim_swipe", vol, 1 + 0.12 * f.swing)
                f.animate(w, dt, f.working)
                if not f.working:
                    continue
                levels[f.foot] = max(
                    levels.get(f.foot, (0.0, 1.0)), (vol, 0.85 + 0.09 * abs(f.speed) + 0.12 * abs(f.swing))
                )
                if not available or sim.mode != "foot" or d > 12 or self.now - f.paid < GROW * 0.65:
                    continue
                if self.now - f.spoken > 50:
                    say(
                        "Сакаш да пробаш со тримерот?" if f.foot else "Ајде, преземи ја косилката!",
                        f.p,
                        f.q,
                        "Rabotnik",
                    )
                    f.spoken = self.now
                if d < best:
                    best, self.offer = d, f
        for f in list(self.grass):
            if f not in self.visible:
                gl3d.free_model(self.grass.pop(f))
        self.sound(aud, levels)

    def take_over(self, sim):
        f = self.active = self.offer
        self.offer = None
        f.start(self.now)
        self.result = ""
        wk = sim.walker
        self.origin = wk.x, wk.y, wk.h
        self.side = 1 if (wk.y - f.q)*math.cos(f.yaw) >= (wk.x - f.p)*math.sin(f.yaw) else -1
        self.duration = MOUNT + max(MOUNT, math.hypot(wk.x - f.p, wk.y - f.q) / 2.4)
        self.entry = 0.0
        self.exit = None
        f.state = "watch"
        f.watching = False
        f.worker = f.p + self.side * math.sin(f.yaw), f.q - self.side * math.cos(f.yaw), f.yaw

    def beside(self, f):
        return f.p - self.side * math.sin(f.yaw), f.q + self.side * math.cos(f.yaw)

    def release(self, sim):
        f = self.active
        wk = sim.walker
        if self.entry < self.duration - MOUNT:
            wk.x, wk.y, wk.h = self.origin
        else:
            wk.x, wk.y = self.beside(f)
            wk.h = f.yaw
        wk.lx, wk.ly = wk.x, wk.y
        wk.vx = wk.vy = wk.vz = wk.z = 0.0
        wk.az = sim.w.ground_y(wk.x, wk.y)
        wk.moving = False
        if f.state == "watch":
            f.state = "work" if self.entry < MOUNT else "back"
            if f.working:
                f.worker = f.p, f.q, f.yaw
            else:
                f.next = max(0, f.next - 1)
            f.watching = False
        f.speed = 0
        self.active = None

    def draw(self, sim, overhead=False, frustum=None):
        import mowart

        for key, data in self.poses.ready():
            if key not in self.models:
                mowart.upload_pose(self.models, key, data)
        if self.visible:
            # The city's meshes are two-sided. Only the glow should skip depth writes.
            rl.rl_disable_backface_culling()
            rl.rl_enable_depth_mask()
        for f in self.visible:
            if frustum and f is not self.active and f is not self.offer:
                # Include the bench, worker and flying clippings beyond the lawn.
                radius = .5 * math.hypot(f.w, f.h) + 6
                if not frustum.sphere(f.cx, sim.w.ground_y(f.cx, f.cz), f.cz, radius):
                    continue
            if overhead:
                age = self.growth(f)
                # The overhead pass omits upright grass. Draw only cut strips.
                for row, line in enumerate(age):
                    ends = np.flatnonzero(np.diff(np.r_[False, line < 0.96, False]))
                    for a, b in ends.reshape(-1, 2):
                        x, z = f.x + float(a + b) * 0.25, f.z + row * 0.5 + 0.25
                        col = rl.Color(179, 203, 103, int(160 * (1 - line[a:b].mean())))
                        rl.draw_plane(
                            rl.Vector3(x, sim.w.ground_y(x, z) + 0.045, z), rl.Vector2(float(b - a) * 0.5, 0.51), col
                        )
            mowart.draw(f, sim.w, self.models, self, getattr(sim, "lik", 0))
        f = self.active or self.offer
        if f:
            mowart.border(f, sim.w, (self.entry if self.active else 0) + f.motor)
            for i, j in ((0, 0), (0, f.h), (f.w, 0), (f.w, f.h)):
                x, z = f.x + i, f.z + j
                y = sim.w.ground_y(x, z)
                rl.draw_cylinder(rl.Vector3(x, y, z), 0.02, 0.035, 0.78, 7, rl.WHITE)
                rl.draw_cube(rl.Vector3(x + 0.14, y + 0.72, z), 0.3, 0.19, 0.04, rl.ORANGE)

    def prompt(self, w, h):
        import font

        if self.offer:
            label = "тримерот" if self.offer.foot else "косилката"
            rl.draw_rectangle(w // 2 - 212, h // 5, 424, 40, rl.Color(12, 33, 29, 235))
            font.draw_text("[F / Enter]  Преземи " + label, w // 2 - 192, h // 5 + 7, 22, rl.WHITE)

    def frame(self, sim, renderer, particles, present, aud, say, w, h, dt, t):
        import font

        f = self.active
        if self.exit is None and (rl.is_key_pressed(rl.KEY_ESCAPE) or
                                  (self.result and (rl.is_key_pressed(rl.KEY_ENTER) or rl.is_key_pressed(rl.KEY_F)))):
            self.exit = 0.0
            self.sound(aud, {})
        mouse = rl.get_mouse_delta().x
        entering = self.entry < self.duration
        if self.exit is not None:
            self.exit += dt
        elif entering:
            self.entry = min(self.duration, self.entry + dt)
        if self.entry >= MOUNT and f.state == "watch":
            f.walk(dt, self.now)
        running = not entering and not self.result and self.exit is None
        if running:
            down = rl.is_key_down
            controls = down(rl.KEY_W) - down(rl.KEY_S), down(rl.KEY_D) - down(rl.KEY_A), mouse
            swipe, reward = f.play(dt, controls)
            if swipe:
                aud.play("trim_swipe", 0.65, 1 + 0.15 * f.swing)
            self.sound(aud, {f.foot: (0.56, 0.84 + 0.08 * abs(f.speed) + 0.23 * min(1, abs(mouse) / 10) * f.foot)})
            if reward:
                sim.money += reward
                self.result = f"Одлично!   +{f.reward} ден."
                self.exit = 0.0
                aud.play("cash", 0.8)
            elif not f.left:
                self.result = "Времето истече"
            if self.result:
                self.sound(aud, {})
                say("Браво, мајсторе!" if reward else "Ајде, ќе довршам јас.", f.p, f.q, "Rabotnik", True)
        f.animate(sim.w, dt, running)
        aud.update(paused=True)
        aud.reap()
        x, z = f.p, f.q
        y = sim.w.ground_y(x, z)
        c, s = math.cos(f.yaw), math.sin(f.yaw)
        r = (3.1 if f.foot else 4.7) + 2.8 * (1 - self.entry / self.duration)
        # Offset the foot camera so the operator does not hide the cutting head.
        side = 1.05 if f.foot else 0.0
        dx, dz = -r * c - side * s, -r * s + side * c
        reach = 1.0
        for ax, az, bx, bz in sim.w.edges_near(x, z, r + 1):
            ux, uz = bx - ax, bz - az
            det = dx * uz - dz * ux
            if abs(det) < 1e-6:
                continue
            along = ((ax - x) * uz - (az - z) * ux) / det
            wall = ((ax - x) * dz - (az - z) * dx) / det
            if 0 < along < reach and 0 <= wall <= 1:
                reach = max(0.1, along - 0.08)
        eye = rl.Vector3(x + reach * dx, y + r * (0.79 + 0.5 * (1 - reach)), z + reach * dz)
        target = rl.Vector3(x + c - 0.45 * side * s, y + 0.45, z + s + 0.45 * side * c)
        cam = rl.Camera3D(eye, target, rl.Vector3(0, 1, 0), 62, rl.CAMERA_PERSPECTIVE)
        rect = (x - 140, z - 140, x + 140, z + 140)
        renderer.heli_view = False
        renderer.view_far, renderer.far_keys, renderer.far_sprite = 850.0, (x, z), 420.0
        renderer.prepare_far(cam, 0.0)
        rl.begin_drawing()
        present.begin()
        try:
            rl.clear_background(rl.Color(115, 168, 204, 255))
            renderer.draw(cam, 0.0, rect, 26.0, sim, particles, t, True, 0.11, True)
            self.hud(w, h)
        finally:
            present.end(False, False)
            rl.end_drawing()
        # EndDrawing polls raylib. Returning earlier replays Esc/Enter in the city.
        if self.exit is not None and self.exit >= MOUNT:
            self.release(sim)
            font.clear_latch()

    def hud(self, w, h):
        import font

        f = self.active
        dark = rl.Color(12, 33, 29, 238)
        lime = rl.Color(191, 243, 92, 255)
        rl.draw_rectangle(0, 0, w, 76, dark)
        label = self.result or f"{math.ceil(f.left)} сек.     {int(100 * f.score)}% / 85%     Награда  {f.reward} ден."
        font.draw_text(label, 20, 9, 24, lime)
        action = "Глушец лево / десно  замавни" if f.foot else "Коси со возење"
        guide = "F / Enter  назад" if self.result else "W/S  напред / назад     A/D  сврти     " + action + "     Esc  излез"
        if self.exit is not None:
            guide = ""
        font.draw_text(guide, 20, 43, 17, rl.WHITE)
        rl.draw_rectangle(0, 72, int(w * f.score), 4, lime)
        # North-up field plan. Only bright cells count towards this contract.
        k = min(7, 180 // max(f.cut.shape))
        x, y = w - 22 - 2 * k * f.w, h - 22 - 2 * k * f.h
        rl.draw_rectangle(x - 6, y - 6, 2 * k * f.w + 12, 2 * k * f.h + 12, dark)
        remaining = f.todo & (f.cut < f.started)
        edges = np.diff(np.pad(remaining, ((0, 0), (1, 1))), axis=1)
        for j, row in enumerate(edges):
            for start, end in np.flatnonzero(row).reshape(-1, 2):
                rl.draw_rectangle(x + int(start) * k, y + j * k, int(end - start) * k, k, lime)
        px, py = x + int(2 * k * (f.p - f.x)), y + int(2 * k * (f.q - f.z))
        if f.foot:
            hx, hz = f.head()
            rl.draw_circle(x + int(2 * k * (hx - f.x)), y + int(2 * k * (hz - f.z)), 3, rl.WHITE)
        rl.draw_circle(px, py, 5, rl.ORANGE)
        rl.draw_line(px, py, px + int(14 * math.cos(f.yaw)), py + int(14 * math.sin(f.yaw)), rl.WHITE)

    def close(self):
        import gl3d

        for m, _ in self.models.values():
            gl3d.free_model(m)
        for m in self.parts.values():
            gl3d.free_model(m)
        for m in self.grass.values():
            gl3d.free_model(m)
