"""Day shift on the actual streamed lawn. Coordinates are world metres."""

import math
import zlib
import numpy as np
import pyray as rl

GROW = 360.0
TARGET = 0.85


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
    for a, b, r, *_ in w.points_near(x0 + size / 2, z0 + size / 2, size / 2 + 2):
        ok[box(a, b, a, b, r + 0.45)] = False
    if w.hilly:
        xx, zz = np.meshgrid(x[::2], z[::2])
        heights = w.th_v(xx.ravel(), zz.ravel()).reshape(ok.shape)
        ok &= np.hypot(*np.gradient(heights)) < 0.16
    out = []
    for length, width in ((18, 10), (12, 8), (9, 5), (6, 4)):
        for dx, dz in ((length, width), (width, length)):
            # One metre clearance on all sides for turns and the trimmer.
            a, b = dx + 2, dz + 2
            sums = np.pad(ok, ((1, 0), (1, 0))).cumsum(0).cumsum(1)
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
                if len(out) >= 12:
                    return out
    return out


class Field:
    def __init__(self, site):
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
        self.working = False

    def stamp(self, x, z, radius, now):
        hit = (self.cols - x) ** 2 + (self.rows[:, None] - z) ** 2 <= radius**2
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
                    self.route.reverse()
                    self.next = 1
                    self.rest = now + GROW * 0.8
                    self.speed = 0.0
        else:
            throttle, self.steer, mouse = controls
            self.yaw += self.steer * dt * 2.35
            self.speed += (throttle * (2.25 if self.foot else 4.5) - self.speed) * min(1, dt * 9)
            if self.foot:
                self.swing = max(-1.0, min(1.0, old + mouse * 0.012))
        pad = 0.12 if self.foot else 0.45
        self.p = min(self.x + self.w - pad, max(self.x + pad, self.p + self.speed * dt * math.cos(self.yaw)))
        self.q = min(self.z + self.h - pad, max(self.z + pad, self.q + self.speed * dt * math.sin(self.yaw)))
        self.phase += self.speed * dt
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
        self.reward = 30 + int(self.todo.sum() * (0.65 if self.foot else 0.22))
        self.left = 22 + self.todo.sum() * (0.38 if self.foot else 0.11)
        self.started = now
        self.score = self.speed = 0.0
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
            self.rest = self.started + GROW * 0.7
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
        self.now = 0.0
        self.fields = {}
        self.visible = []
        self.models = {}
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
                if key not in self.fields:
                    self.fields[key] = Field(site)
                f = self.fields[key]
                if math.hypot(f.cx - x, f.cz - z) > 88:
                    continue
                self.visible.append(f)
                f.working = day and self.now >= f.rest
                if not f.working:
                    continue
                d = math.hypot(f.p - x, f.q - z)
                vol = 0.49 * max(0, 1 - d / 42) ** 2
                if dt > 0 and f.move(dt, self.now) and vol > 0.01:
                    aud.play("trim_swipe", vol, 1 + 0.12 * f.swing)
                levels[f.foot] = max(
                    levels.get(f.foot, (0.0, 1.0)), (vol, 0.85 + 0.09 * abs(f.speed) + 0.12 * abs(f.swing))
                )
                if not available or sim.mode != "foot" or d > 12 or self.now - f.paid < GROW * 0.65:
                    continue
                if np.count_nonzero(self.now - f.cut >= GROW * 0.65) < f.cut.size * 0.15:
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
        if self.offer and rl.is_key_pressed(rl.KEY_Y):
            self.active = self.offer
            self.active.start(self.now)
            self.result = ""

    def draw(self, sim, overhead=False):
        import mowart

        for f in self.visible:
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
            if 7 <= sim.clock.hour < 19 and sim.clock.dark < 0.45:
                mowart.draw(f, sim.w, self.models, getattr(sim, "lik", 0) if self.active is f else None)
        f = self.active
        if f:
            for i, j in ((0, 0), (0, f.h), (f.w, 0), (f.w, f.h)):
                x, z = f.x + i, f.z + j
                y = sim.w.ground_y(x, z)
                rl.draw_cylinder(rl.Vector3(x, y, z), 0.02, 0.035, 0.78, 7, rl.WHITE)
                rl.draw_cube(rl.Vector3(x + 0.14, y + 0.72, z), 0.3, 0.19, 0.04, rl.ORANGE)

    def prompt(self, w, h):
        import font

        if self.offer:
            label = "тримерот" if self.offer.foot else "косилката"
            rl.draw_rectangle(w // 2 - 180, h // 5, 360, 40, rl.Color(12, 33, 29, 235))
            font.draw_text("[Y]  Преземи " + label, w // 2 - 153, h // 5 + 7, 22, rl.WHITE)

    def frame(self, sim, renderer, particles, present, aud, say, w, h, dt, t):
        import font

        f = self.active
        if rl.is_key_pressed(rl.KEY_ESCAPE) or (self.result and rl.is_key_pressed(rl.KEY_ENTER)):
            self.active = None
            self.sound(aud, {})
            font.clear_latch()
            return
        mouse = rl.get_mouse_delta().x
        if not self.result:
            down = rl.is_key_down
            controls = down(rl.KEY_W) - down(rl.KEY_S), down(rl.KEY_D) - down(rl.KEY_A), mouse
            swipe, reward = f.play(dt, controls)
            if swipe:
                aud.play("trim_swipe", 0.65, 1 + 0.15 * f.swing)
            self.sound(aud, {f.foot: (0.56, 0.84 + 0.08 * abs(f.speed) + 0.23 * min(1, abs(mouse) / 10) * f.foot)})
            if reward:
                sim.money += reward
                self.result = f"Одлично!   +{f.reward} ден."
                aud.play("cash", 0.8)
            elif not f.left:
                self.result = "Времето истече"
            if self.result:
                self.sound(aud, {})
                say("Браво, мајсторе!" if reward else "Ајде, ќе довршам јас.", f.p, f.q, "Rabotnik", True)
        aud.update(paused=True)
        aud.reap()
        x, z = f.p, f.q
        y = sim.w.ground_y(x, z)
        c, s = math.cos(f.yaw), math.sin(f.yaw)
        r = 3.1 if f.foot else 4.7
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

    def hud(self, w, h):
        import font

        f = self.active
        dark = rl.Color(12, 33, 29, 238)
        lime = rl.Color(191, 243, 92, 255)
        rl.draw_rectangle(0, 0, w, 76, dark)
        label = self.result or f"{math.ceil(f.left)} сек.     {int(100 * f.score)}% / 85%     Награда  {f.reward} ден."
        font.draw_text(label, 20, 9, 24, lime)
        action = "Глушец лево / десно  замавни" if f.foot else "Коси со возење"
        guide = (
            "Enter  назад" if self.result else "W/S  напред / назад     A/D  сврти     " + action + "     Esc  излез"
        )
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
        for m in self.grass.values():
            gl3d.free_model(m)
