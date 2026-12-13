"""Round 13: children at playgrounds, school yards and pitches.

Sites come from the world build (props "sites": kind, x, y, radius).  Kids are ordinary Ped objects in mode "play"
(cars can still knock them over).  Each site runs two small games, both O(kids) per frame with no per-kid searching
beyond the handful of kids on the site:
  tag  - one kid is "it": counts a moment, chases the nearest kid with a little lead, taps them (arm out) and the tagged
         kid becomes "it"; the others run away and dodge sideways when "it" gets close.
  ball - a group passes one ball around: the receiver runs to it, traps it at the feet, then kicks it (kick pose) to
         another kid, sometimes as a lob.  Pitches are all ball; playgrounds and schools with 5+ kids split in two groups.
Kids with nobody to play with just wander and jump."""
import math
import random

import numpy as np

import peds_lines
import vehicles

HOURS = {"playground": (8.5, 20.5), "school": (7.5, 14.5), "pitch": (9.0, 21.5)}


def _in_underpass(w, pts, pad=2.5):
    """For each (x, y) of `pts`: is it in an underpass cutting?"""
    p = np.asarray(pts, np.float64).reshape(-1, 2)
    hit = np.zeros(len(p), bool)
    for u in getattr(w, "underpass", None) or ():
        q = np.asarray(u.get("camera_pts") or u.get("pts") or (), np.float64)
        if len(q) < 2:
            continue
        a, d = q[:-1, :2], np.diff(q[:, :2], axis=0)
        v = p[:, None] - a
        t = np.clip((v * d).sum(2) / np.maximum((d * d).sum(1), 1e-12), 0.0, 1.0)
        hit |= (((v - d * t[..., None]) ** 2).sum(2) < (float(u.get("hw", 6.0)) + pad) ** 2).any(1)
    return hit


class Kids:
    def __init__(self, sim):
        self.sim = sim
        sites = [tuple(s) for s in (getattr(sim.w, "sites", None) or [])]
        self.sites = [s for s, under in zip(sites, _in_underpass(sim.w, [s[1:3] for s in sites])) if not under]
        self.live = {}            # site index -> [ped]
        self.balls = {}           # pitch site index -> [x, y, vx, vy, z, vz]
        self.rng = random.Random(77)
        kid = [i for i, n in enumerate(vehicles.PED_IDS) if n == "Dete"]
        self.kid = kid or [5]
        self._grid = {}
        for k, (_kind, x, y, _r) in enumerate(self.sites):
            self._grid.setdefault((int(x // 240), int(y // 240)), []).append(k)
        self._acc = 0.0
        self._skip = 0

    def update(self, dt):
        if not self.sites:
            return
        self._acc += dt
        self._skip = (self._skip + 1) % 3
        if self._skip:
            return
        dt, self._acc = self._acc, 0.0
        sim, rng = self.sim, self.rng
        fx, fy = sim.focus()[:2]
        wanted = getattr(sim, "wanted", None)
        wanted_level = int(getattr(wanted, "level", 0) or 0)
        hour = sim.clock.hour
        peds = sim.peds.list
        cand = set(self.live.keys())
        gx0, gy0 = int(fx // 240), int(fy // 240)
        grid = self._grid
        for gx in (gx0 - 1, gx0, gx0 + 1):
            for gy in (gy0 - 1, gy0, gy0 + 1):
                cand.update(grid.get((gx, gy), ()))
        if not cand:
            return
        ped_ids = {id(p) for p in peds}
        sites = self.sites
        for k in cand:
            kind, x, y, r = sites[k]
            d = abs(x - fx) + abs(y - fy)
            lst = self.live.get(k)
            lo, hi = HOURS.get(kind, (8, 20))
            open_ = lo <= hour <= hi
            if d > 230 or not open_:
                if lst:
                    for p in lst:
                        if id(p) in ped_ids and p.mode == "play":
                            peds.remove(p)
                    del self.live[k]
                self.balls.pop(k, None)
                continue
            if lst is None:
                n = {"playground": rng.randint(3, 7), "school": rng.randint(6, 12), "pitch": rng.randint(4, 10)}.get(kind, 4)
                lst = self.live[k] = []
                nb = n if kind == "pitch" else (0 if n < 5 else 2 if n < 7 else 3)
                for i in range(n):
                    p = self._kid(kind, x + rng.uniform(-r, r) * 0.7, y + rng.uniform(-r, r) * 0.7)
                    p.kr = "b" if i < nb else "t"
                    lst.append(p)
                    ped_ids.add(id(p))
            alive = [p for p in lst if id(p) in ped_ids and p.mode == "play"]      # hit, scared, knocked out: no longer ours
            self.live[k] = alive
            alert = 30.0 + 3.0 * wanted_level
            for p in alive:
                d2 = (p.x - fx) ** 2 + (p.y - fy) ** 2
                if wanted_level <= 0 or (p.sc <= 0.0 and d2 >= alert * alert):
                    p.wanted_level = 0
                elif d2 < alert * alert and getattr(p, "wanted_level", 0) < wanted_level:
                    p.wanted_level = wanted_level
                    p.sc, p.scx, p.scy = rng.uniform(6.0, 10.0), fx, fy
                    p.hv = 0.0
                    p.wanted_quote = peds_lines.wanted_panic(vehicles.PED_IDS[p.arch], wanted_level, rng)
                    p.wanted_quote_t = rng.uniform(0.0, 0.6)
            scared = [p for p in alive if p.sc > 0.0]
            for p in scared:                                      # scattering: run from the danger, shouting, then back to play
                p.sc -= dt
                a = math.atan2(p.y - p.scy, p.x - p.scx)
                self._step(p, math.cos(a) * 4.8, math.sin(a) * 4.8, dt, x, y, 1e9)
                if p.sc <= 0.0:
                    p.t = 0.0
            alive = [p for p in alive if p.sc <= 0.0]
            tag = [p for p in alive if p.kr == "t"]
            ball = [p for p in alive if p.kr == "b"]
            if len(ball) >= 2:
                b = self.balls.get(k)
                if b is None:
                    b = self.balls[k] = [x, y, 0.0, 0.0, 0.0, 0.0, None, 0.0]
                self._roll(b, x, y, r, dt)
                self._ball_game(ball, b, x, y, r, dt)
            else:
                self.balls.pop(k, None)
                tag += ball
            if len(tag) >= 2:
                self._tag_game(tag, x, y, r, dt)
            else:
                for p in tag:
                    self._wander(p, x, y, r, dt)

    def _kid(self, kind, x, y):
        import actors
        rng = self.rng
        p = actors.Ped()
        p.arch = rng.choice(self.kid)
        p.shirt, p.skin = rng.randrange(3), rng.randrange(4)
        p.hp = 20.0
        p.x, p.y, p.h = x, y, rng.uniform(0, 6.28)
        p.mode, p.t = "play", rng.uniform(0.5, 3.0)
        p.v = rng.uniform(1.6, 3.2)
        p.vx = p.vy = 0.0
        p.kr, p.st, p.side, p.gx, p.gy, p.sc, p.scx, p.scy = "t", "run", 0.5, None, None, 0.0, 0.0, 0.0
        self.sim.peds.list.append(p)
        return p

    SHOUTS = ("Помош!", "Мамо!", "Бегајте!", "Ајде бегај!", "Ауу, се бие!", "Помагајте!")

    def scare(self, x, y, r):
        """Shots, blasts or a fight within r metres: playing kids run away from the spot and shout for help."""
        sim, rng = self.sim, self.rng
        r2, n = r * r, 0
        for lst in self.live.values():
            for p in lst:
                if p.mode == "play" and (p.x - x) ** 2 + (p.y - y) ** 2 < r2:
                    if p.sc <= 0.0 and n < 2 and rng.random() < 0.7:
                        n += 1
                        sim.ev("shout", text=rng.choice(self.SHOUTS), x=p.x, y=p.y, who=vehicles.ped_who(p))
                    p.sc, p.scx, p.scy = rng.uniform(6.0, 10.0), x, y
                    p.hv = 0.0

    def _roll(self, b, cx, cy, r, dt):
        """The ball rolls, slows down on the grass, bounces, and is turned back at the edge of the pitch."""
        k = max(0.0, 1.0 - 0.9 * dt)
        b[2] *= k
        b[3] *= k
        nx, ny = b[0] + b[2] * dt, b[1] + b[3] * dt
        if math.hypot(nx - cx, ny - cy) > r or self._wall(nx, ny, 0.3):
            b[2], b[3] = -b[2] * 0.5, -b[3] * 0.5
        else:
            b[0], b[1] = nx, ny
        if b[4] > 0 or b[5]:
            b[4] += b[5] * dt
            b[5] -= 9.8 * dt
            if b[4] <= 0:
                b[4], b[5] = 0.0, (-b[5] * 0.45 if b[5] < -1.5 else 0.0)

    def _wall(self, x, y, r):
        """A wall within r of (x, y). edges_near returns everything in the grid cells around, near or not."""
        for ax, ay, bx, by in self.sim.w.edges_near(x, y, r):
            dx, dy = bx - ax, by - ay
            l2 = dx * dx + dy * dy
            t = 0.0 if l2 == 0 else max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / l2))
            if (ax + dx * t - x) ** 2 + (ay + dy * t - y) ** 2 < r * r:
                return True
        return False

    def _step(self, p, tx, ty, dt, cx, cy, r):
        """Move a kid toward the wanted velocity (tx, ty): quick acceleration, turns to face the way it runs, never through a wall.
        anim is ground covered, so feet stay planted; traffic_run picks the running pose."""
        w = self.sim.w
        a = min(1.0, 9.0 * dt)
        p.vx += (tx - p.vx) * a
        p.vy += (ty - p.vy) * a
        sp = math.hypot(p.vx, p.vy)
        if sp < 0.05:
            p.vx = p.vy = 0.0
        else:
            nx, ny = p.x + p.vx * dt, p.y + p.vy * dt
            if math.hypot(nx - cx, ny - cy) > r or self._wall(nx, ny, 0.4):
                p.vx = p.vy = 0.0                         # a wall or the yard's edge: stop, the game picks a new way
                p.t = min(p.t, 0.0)
            else:
                p.x, p.y = nx, ny
                p.anim += sp * dt
                d = (math.atan2(p.vy, p.vx) - p.h + math.pi) % (2 * math.pi) - math.pi
                p.h += max(-12.0 * dt, min(12.0 * dt, d))
        p.traffic_run = sp > 2.3
        if p.atk_t > 0:
            p.atk_t -= dt
        if p.hv or p.hy > 0:
            p.hy = max(0.0, p.hy + p.hv * dt)
            p.hv = p.hv - 12.0 * dt if p.hy > 0 else 0.0
        p.gz = w.level(p.x, p.y, p.gz if p.gz is not None else -1e9)

    def _face(self, p, x, y):
        p.h = math.atan2(y - p.y, x - p.x)

    def _wander(self, p, cx, cy, r, dt):
        rng = self.rng
        p.t -= dt
        tx, ty = p.vx, p.vy
        if p.t <= 0:
            p.t = rng.uniform(0.8, 3.5)
            if rng.random() < 0.25:
                tx = ty = 0.0
            else:
                a = rng.uniform(0, 6.28)
                if math.hypot(p.x - cx, p.y - cy) > r * 0.7:
                    a = math.atan2(cy - p.y, cx - p.x) + rng.uniform(-0.7, 0.7)
                tx, ty = math.cos(a) * p.v, math.sin(a) * p.v
            if rng.random() < 0.15:
                p.hv = 3.0
        self._step(p, tx, ty, dt, cx, cy, r)

    def _tag_game(self, ps, cx, cy, r, dt):
        rng = self.rng
        it = next((p for p in ps if p.st == "it"), None)
        if it is None:
            it = rng.choice(ps)
            it.st, it.t = "it", 1.5
        for p in ps:
            if p is it:
                if p.t > 0:                                       # counting with eyes shut
                    p.t -= dt
                    self._step(p, 0.0, 0.0, dt, cx, cy, r)
                    continue
                tgt = min((q for q in ps if q is not p), key=lambda q: (q.x - p.x) ** 2 + (q.y - p.y) ** 2)
                d = math.hypot(tgt.x - p.x, tgt.y - p.y)
                if d < 0.85:                                      # got you: a tap with the arm, you're it
                    self._face(p, tgt.x, tgt.y)
                    p.atk_t, p.atk_kind = 0.35, 4
                    p.st, tgt.st, tgt.t = "run", "it", 1.6
                    p.hv = 2.5
                    tgt.hv = 0.0
                    self._step(p, 0.0, 0.0, dt, cx, cy, r)
                    continue
                lead = min(0.35, d / 4.0)
                ax, ay = tgt.x + tgt.vx * lead, tgt.y + tgt.vy * lead
                a = math.atan2(ay - p.y, ax - p.x)
                s = 3.6
                self._step(p, math.cos(a) * s, math.sin(a) * s, dt, cx, cy, r)
                continue
            dx, dy = p.x - it.x, p.y - it.y
            d = math.hypot(dx, dy)
            p.t -= dt
            if d < 6.5 and it.t <= 0.0:                           # running away, dodging sideways when it gets close
                if p.t <= 0.0 or (d < 2.2 and p.t > 0.3 and rng.random() < 0.05):
                    p.t = rng.uniform(0.3, 0.7) if d > 2.2 else rng.uniform(0.2, 0.4)
                    p.side = rng.choice((-1.0, 1.0)) * (rng.uniform(0.3, 0.8) if d > 2.2 else rng.uniform(1.0, 1.6))
                a = math.atan2(dy, dx) + p.side
                if math.hypot(p.x - cx, p.y - cy) > r * 0.75:     # don't get cornered at the fence: curve back toward the middle
                    a = math.atan2(cy - p.y, cx - p.x) + p.side * 0.5
                s = 2.5 + 0.25 * p.v
                self._step(p, math.cos(a) * s, math.sin(a) * s, dt, cx, cy, r)
            else:                                                 # off duty: stroll and rest
                vx, vy = p.vx, p.vy
                if p.t <= 0.0:
                    p.t = rng.uniform(0.8, 2.5)
                    if rng.random() < 0.4:
                        vx = vy = 0.0
                    else:
                        a = rng.uniform(0, 6.28)
                        if math.hypot(p.x - cx, p.y - cy) > r * 0.7:
                            a = math.atan2(cy - p.y, cx - p.x) + rng.uniform(-0.7, 0.7)
                        vx, vy = math.cos(a) * 1.5, math.sin(a) * 1.5
                self._step(p, vx, vy, dt, cx, cy, r)

    def _ball_game(self, ps, b, cx, cy, r, dt):
        """b = [x, y, vx, vy, z, vz, receiver, hold]: the receiver runs to the ball, traps it, then passes it on."""
        rng = self.rng
        tgt = b[6]
        if tgt not in ps:
            tgt = b[6] = min(ps, key=lambda q: (q.x - b[0]) ** 2 + (q.y - b[1]) ** 2)
            b[7] = 0.0
        for p in ps:
            if p is tgt:
                continue
            p.t -= dt                                             # the others find open space and wait for the pass
            if p.gx is None or (p.t <= 0.0 and (rng.random() < 0.5 or math.hypot(p.gx - p.x, p.gy - p.y) < 0.6)):
                a, rr = rng.uniform(0, 6.28), r * rng.uniform(0.3, 0.8)
                p.gx, p.gy = cx + math.cos(a) * rr, cy + math.sin(a) * rr
                p.t = rng.uniform(1.0, 2.5)
            dx, dy = p.gx - p.x, p.gy - p.y
            d = math.hypot(dx, dy)
            if d > 0.6:
                self._step(p, dx / d * 2.0, dy / d * 2.0, dt, cx, cy, r)
            else:
                self._step(p, 0.0, 0.0, dt, cx, cy, r)
                self._face(p, b[0], b[1])
        if b[7] > 0.0:                                            # trapped: ball at the feet, a beat, then the pass
            b[7] -= dt
            b[0], b[1], b[2], b[3], b[4], b[5] = tgt.x + math.cos(tgt.h) * 0.45, tgt.y + math.sin(tgt.h) * 0.45, 0.0, 0.0, 0.0, 0.0
            self._step(tgt, 0.0, 0.0, dt, cx, cy, r)
            if b[7] <= 0.0:
                other = rng.choice([q for q in ps if q is not tgt])
                dx, dy = other.x - tgt.x, other.y - tgt.y
                d = max(0.5, math.hypot(dx, dy))
                a = math.atan2(dy, dx)
                s = max(2.5, min(12.0, d * 1.0))
                b[2], b[3] = math.cos(a) * s, math.sin(a) * s
                if d > 7.0 and rng.random() < 0.4:
                    b[5] = rng.uniform(3.0, 5.0)                  # a lob
                tgt.h, tgt.atk_t, tgt.atk_kind = a, 0.3, 5        # kick pose
                b[6] = other
            return
        sp = math.hypot(b[2], b[3])
        lead = 0.4 if sp > 1.0 else 0.0
        ax, ay = b[0] + b[2] * lead, b[1] + b[3] * lead
        dx, dy = ax - tgt.x, ay - tgt.y
        d = math.hypot(dx, dy)
        if math.hypot(b[0] - tgt.x, b[1] - tgt.y) < 0.75 and b[4] < 0.6:
            b[7] = rng.uniform(0.35, 0.7)
            b[2] = b[3] = 0.0
            self._step(tgt, 0.0, 0.0, dt, cx, cy, r)
        else:
            s = 3.8 if d > 1.5 else 2.4
            self._step(tgt, dx / max(d, 0.01) * s, dy / max(d, 0.01) * s, dt, cx, cy, r)
