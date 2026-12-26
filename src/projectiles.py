"""Real projectiles: bullets, pellets and rockets fly at a visible speed and hit whatever they meet first -
people, parked or moving cars, building walls, trees / posts, or the ground at the end of their range.

Each hit raises an event the renderer turns into a puff, sparks, debris or an explosion, pays денари, and leaves
a mark: cars lose health (and burn then explode), walls keep bullet holes / scorch marks (capped list)."""
import math
import slang

import vehicles

# kind -> (speed m/s, radius m, tracer colour)
KINDS = {"bullet": (38.0, 0.06, (255, 236, 150)), "pellet": (32.0, 0.05, (255, 220, 140)),
         "rocket": (20.0, 0.16, (255, 160, 60)), "shell30": (76.0, 0.09, (255, 210, 120))}     # БТР-80 30 mm: twice a Калаш round's speed
CONE = math.tan(math.radians(0.25))          # a 30 mm shell hits whatever is within 0.25 degrees of its line, not only on it
AIM_CONE = math.tan(math.radians(2.5))       # the player's bullets and pellets hit whatever is within 2.5 degrees of their line
SPLASH = 3.0                                 # m: shrapnel and sparks round a 30 mm hit
PAY = {"ped": 5, "kill": 20}
FINE = {"car": 20, "wall": 5, "tree": 5}      # what a bullet damages (a wreck: Sim.FINES)
MARKS_MAX = 600
STEP = 1.2                                   # metres per collision sub-step


def _npc(src):
    """Fired by someone other than the player: a guard (a Ped) or a hostile police / army vehicle (Body.hostile, set by wanted.py)."""
    return src is not None and (not hasattr(src, "kind") or getattr(src, "hostile", False))


class Projectiles:
    def __init__(self, sim):
        self.sim = sim
        self.list = []                       # [x, y, vx, vy, travelled, reach, dmg, kind, z, src]  src: who fired (None = the player on foot)
        self.marks = []                      # (x, y, z, nx, ny, size, dark) wall damage drawn by the renderer

    def fire(self, x, y, ang, kind, dmg, reach, z=1.15, src=None, speed=None, visual=False):
        if not visual and src is not None and hasattr(self.sim, "mp_send") and src is self.sim.car:
            self.sim.mp_send(dict(t="tracer", kind=kind, weapon=self.sim.weapon, shot=[x, y, ang, reach, z]))
        sp = speed or KINDS[kind][0]
        self.list.append([x, y, math.cos(ang) * sp, math.sin(ang) * sp, 0.0, reach, dmg, kind, z, src, visual])

    def update(self, dt):
        for q in self.sim.peds.list:                            # knocked-down police / soldiers: the 10 s on the ground, bleeding
            if q.down_t > 0.0:
                q.down_t -= dt
                q.bleed_t = getattr(q, "bleed_t", 0.0) - dt
                if q.bleed_t <= 0.0:
                    q.bleed_t = 0.6
                    self.sim.ev("bleed", x=q.x + self.sim.rng.uniform(-0.3, 0.3), y=q.y + self.sim.rng.uniform(-0.3, 0.3))
        if not self.list:
            return
        keep = []
        arresting = getattr(getattr(self.sim, "compounds", None), "bust", None) is not None
        for p in self.list:
            if arresting and _npc(p[9]):
                continue
            sp = math.hypot(p[2], p[3]) or 1.0
            dist = sp * dt
            n = max(1, int(dist / STEP) + 1)
            hit = False
            for _ in range(n):
                ox, oy = p[0], p[1]
                p[0] += p[2] * dt / n
                p[1] += p[3] * dt / n
                p[4] += dist / n
                if not p[10] and self._collide(p, ox, oy):
                    hit = True
                    break
                if p[4] >= p[5]:
                    if not p[10]:
                        self._impact(p, "ground", None, p[0], p[1])
                    hit = True
                    break
            if not hit:
                if p[7] == "rocket":
                    self.sim.ev("rocket_trail", x=p[0], y=p[1])
                keep.append(p)
        self.list = keep

    # ------------------------------------------------------------------ what did it hit?
    def _collide(self, p, ox, oy):
        sim, w = self.sim, self.sim.w
        x, y = p[0], p[1]
        r = 0.45 if p[7] != "rocket" else 0.7
        src = p[9]
        npc = _npc(src)                                             # fired by a guard (a Ped) or a police / army vehicle, not by the player or the player's БТР
        cone = p[4] * (CONE if p[7] == "shell30" else AIM_CONE if p[7] in ("bullet", "pellet") and not npc else 0.0)
        r += cone
        if npc and sim.mode == "foot" and sim.walker is not None and sim.walker.health > 0:
            wk = sim.walker
            if (wk.x - x) ** 2 + (wk.y - y) ** 2 < r * r:
                return self._impact(p, "walker", wk, x, y)
        for rp in sim.remote_foot.values():                      # another player on foot: the hit is reported to him (mpgame)
            if (rp["x"] - x) ** 2 + (rp["y"] - y) ** 2 < r * r:
                if p[7] == "rocket":
                    return self._impact(p, "tree", None, x, y)
                sim._pvp_hit(rp["pid"], "shot", p[6])
                sim.ev("hit", x=rp["x"], y=rp["y"], kick=True)
                return True
        for q in sim.peds.list:
            if q is src or (npc and q.mode == "guard"):
                continue
            if q.mode not in ("dead", "air") and abs(q.x - x) < 1 + r and abs(q.y - y) < 1 + r and (q.x - x) ** 2 + (q.y - y) ** 2 < r * r:
                return self._impact(p, "ped", q, x, y)
        for b in sim.bodies:
            if b is src or (b is sim.car and sim.mode == "car" and not npc) or (npc and b is not sim.car and getattr(b, "police", False)):
                continue                                                # (the police do not shoot up their own cars)
            if abs(b.x - x) < 6 + cone and abs(b.y - y) < 6 + cone:
                L, Wd = vehicles.CIRC[b.kind][0], vehicles.CIRC[b.kind][1]
                fx, fy = math.cos(b.h), math.sin(b.h)
                lx, ly = (x - b.x) * fx + (y - b.y) * fy, -(x - b.x) * fy + (y - b.y) * fx
                if abs(lx) < L + 0.4 + cone and abs(ly) < Wd + 0.1 + cone:
                    if getattr(b, "pid", None) is not None:
                        sim._pvp_hit(b.pid, "car", p[6] * 0.35)    # another player's car
                    return self._impact(p, "car", b, x, y)
        for c in sim.traffic.cars:
            if abs(c.x - x) < 7.0 + cone and abs(c.y - y) < 7.0 + cone:
                ck = getattr(c, "kind", None)
                if ck is not None and hasattr(c, "h"):            # the whole car body (buses are 12 m long), so you can hide behind any vehicle
                    L, Wd = vehicles.CIRC[ck % len(vehicles.CIRC)][0], vehicles.CIRC[ck % len(vehicles.CIRC)][1]
                    fx, fy = math.cos(c.h), math.sin(c.h)
                    lx, ly = (x - c.x) * fx + (y - c.y) * fy, -(x - c.x) * fy + (y - c.y) * fx
                    if abs(lx) < L + 0.5 + cone and abs(ly) < Wd + 0.1 + cone:
                        return self._impact(p, "traffic", c, x, y)
                elif (c.x - x) ** 2 + (c.y - y) ** 2 < (2.0 + cone) ** 2:
                    return self._impact(p, "traffic", c, x, y)
        boards = getattr(w, "billboards", None)
        ad = boards.projectile_hit(ox, oy, x, y, p[8]) if boards is not None else None
        missions = getattr(sim, "missions", None)
        quest_hit = missions.shot((ox, oy), (x, y), src is None) if missions is not None else None
        first = min(ad[0] if ad else 1.0, quest_hit if quest_hit is not None else 1.0)
        end_x, end_y = ox + first * (x - ox), oy + first * (y - oy)
        for ax, ay, bx, by in w.edges_near(end_x, end_y, 0.3):   # only walls between the shot and the panel can block it
            if _cross(ox, oy, end_x, end_y, ax, ay, bx, by):
                nx, ny = by - ay, -(bx - ax)
                ln = math.hypot(nx, ny) or 1.0
                return self._impact(p, "wall", (nx / ln, ny / ln), end_x, end_y)
        if quest_hit is not None and first == quest_hit:
            missions.hit_target(sim)
            return self._impact(p, "tree", None, end_x, end_y)
        if ad:
            sim.chaos.smash(ad[1], p[2], p[3], fly=False)
            if not _npc(src):
                sim.fine("prop", end_x, end_y)
            return self._impact(p, "tree", None, end_x, end_y)
        for tx, ty, tr, lo, hi in w.points_near(x, y, 1.0):     # trees, posts, lamps
            if lo <= p[8] <= hi and (tx - x) ** 2 + (ty - y) ** 2 < tr * tr:
                return self._impact(p, "tree", None, x, y)
        return False

    def _impact(self, p, what, obj, x, y):
        sim = self.sim
        kind, dmg, src = p[7], p[6], p[9]
        npc = _npc(src)
        if kind == "rocket":
            if what == "car" and hasattr(obj, "wreck"):          # a direct Зоља hit is the one thing that stops a БТР
                obj.wreck()
            sim.blast(x, y, mine=not npc)
            self._mark(x, y, p[8], obj if what == "wall" else None, 1.6, 1)
            return True
        fx, fy = p[2], p[3]
        sp = math.hypot(fx, fy) or 1.0
        fx, fy = fx / sp, fy / sp
        pay = cost = 0
        if what == "walker":                                    # a guard's bullet found you
            wk = obj
            wk.health -= dmg
            wk.hurt_t = 0.35
            sim.ev("hit", x=wk.x, y=wk.y, kick=True)
            sim.ev("hurt", dmg=dmg)
            if wk.health <= 0:
                wk.cause = "shot"
                sim.ev("walker_dead", cause="shot")
            return True
        if what == "ped":
            q = obj
            q.hp -= dmg
            if q.mode == "guard":                               # police and soldiers: the first hit knocks them down for 10 s (bleeding), a second kills
                sim.ev("hit", x=q.x, y=q.y, kick=True, npc=npc)
                if kind == "shell30" or getattr(q, "down_t", 0.0) > 0.0:
                    q.hp = 0.0
                else:
                    q.down_t, q.bleed_t = 10.0, 0.0
                    q.vx = q.vy = 0.0
                    q.hp = max(q.hp, 1.0)
                    q.ghp = min(q.ghp, q.hp - 0.02) if hasattr(q, "ghp") else 0.0       # a hit guard: compounds.py takes the gloves off
                    sim.ev("ped_down", x=q.x, y=q.y)
                if q.hp <= 0:
                    q.mode, q.t = "dead", sim.clear_time()
                    sim.stats["peds"] += 1
                    sim.ev("ped_shot", x=q.x, y=q.y, npc=npc)
                if kind == "shell30":
                    self._splash(p, x, y)
                return True
            q.vx, q.vy = fx * 3, fy * 3
            sim.ev("hit", x=q.x, y=q.y, kick=True, npc=npc)
            pay = PAY["ped"]
            if q.hp > 0 and sim.rng.random() < 0.85:           # one bullet kills most pedestrians and services
                q.hp = 0.0
            if q.hp <= 0:
                q.mode, q.t = "dead", sim.clear_time()
                sim.stats["peds"] += 1
                sim.ev("ped_shot", x=q.x, y=q.y, npc=npc)
                pay += PAY["kill"]
            else:
                q.mode, q.t = "flee", 4.0
                q.vx, q.vy = fx * 4, fy * 4
        elif what in ("car", "traffic"):
            b = obj
            if what == "traffic":                               # the driver bails out, the car is now a body
                b = sim.traffic.make_body(obj)
                sim.traffic.cars.remove(obj)
                b.empty = True
                sim.bodies.append(b)
                import actors
                dx_, dy_ = actors.door_point(b, 1.0)
                ax_, ay_ = dx_ - b.x, dy_ - b.y
                al_ = math.hypot(ax_, ay_) or 1.0
                vx_, vy_ = (ax_ / al_ * 0.6 + fx * 0.4) * 5.8, (ay_ / al_ * 0.6 + fy * 0.4) * 5.8     # away from the car and the gunman
                q = sim.peds.eject(dx_, dy_, math.atan2(vy_, vx_), gz=b.az, flee=(vx_, vy_))
                sim.ev("shout", text=sim.rng.choice(slang.DRIVER_RAGE), x=q.x, y=q.y)
            was = b.health
            if hasattr(b, "shot"):                              # БТР-80: armour, counted in hits
                b.shot(kind)
            elif _npc(src):                                     # a soldier's round into your car
                b.health -= dmg
            else:
                b.health -= dmg * 0.35
            b.dirty = True
            cost = sim.FINES["wreck"] if was > 0 >= b.health else FINE["car"]
            sim.ev("bullet_car", x=x, y=y, nx=-fx, ny=-fy)
        elif what == "wall":
            cost = FINE["wall"]
            self._mark(x, y, p[8], obj, 0.18 if kind != "shell30" else 0.7, 0 if kind != "shell30" else 1)
            sim.ev("bullet_wall", x=x, y=y, nx=obj[0], ny=obj[1])
        elif what == "tree":
            cost = FINE["tree"]
            sim.ev("bullet_tree", x=x, y=y)
        else:
            sim.ev("bullet_ground", x=x, y=y)
        if kind == "shell30":
            self._splash(p, x, y, obj)
        if pay and not _npc(src):
            sim.award(pay, x, y, kind="shot")
        if cost and not npc:
            sim.fine(cost, x, y)
        return True

    def _splash(self, p, x, y, skip=None):
        """30 mm hit: shrapnel hurts people and dents cars within SPLASH metres, props break, lots of sparks."""
        sim = self.sim
        src = p[9]
        sim.ev("shell_hit", x=x, y=y, z=p[8])
        for q in sim.peds.list:
            if q is skip or q.mode in ("dead", "air"):
                continue
            d = math.hypot(q.x - x, q.y - y)
            if d < SPLASH:
                q.hp -= 120.0 * (1.0 - d / SPLASH)
                if q.hp <= 0:
                    q.mode, q.t = "dead", sim.clear_time()
                    sim.stats["peds"] += 1
                    sim.ev("ped_shot", x=q.x, y=q.y, npc=_npc(src))
        for b in sim.bodies:
            if b is skip or b is src or (b is sim.car and sim.mode == "car"):
                continue
            d = math.hypot(b.x - x, b.y - y)
            if d < SPLASH + 1.0 and b.alive:
                b.health -= 30.0 * (1.0 - d / (SPLASH + 1.0))
                b.dirty = True
        wk = sim.walker
        if sim.mode == "foot" and wk is not None and wk.health > 0 and math.hypot(wk.x - x, wk.y - y) < SPLASH:
            wk.health -= 40.0 * (1.0 - math.hypot(wk.x - x, wk.y - y) / SPLASH)
            if wk.health <= 0:
                wk.cause = "shot"
        sim.chaos.blast(x, y, 2.5, peds=False, mine=not _npc(src))

    def _mark(self, x, y, z, n, size, dark):
        if n is None:
            return
        self.marks.append((x - n[0] * 0.05, y - n[1] * 0.05, z, n[0], n[1], size, dark))
        if len(self.marks) > MARKS_MAX:
            del self.marks[: len(self.marks) - MARKS_MAX]


def _cross(x1, y1, x2, y2, x3, y3, x4, y4):
    """Do segments 1-2 and 3-4 intersect?"""
    d = (x2 - x1) * (y4 - y3) - (y2 - y1) * (x4 - x3)
    if abs(d) < 1e-12:
        return False
    t = ((x3 - x1) * (y4 - y3) - (y3 - y1) * (x4 - x3)) / d
    u = ((x3 - x1) * (y2 - y1) - (y3 - y1) * (x2 - x1)) / d
    return 0 <= t <= 1 and 0 <= u <= 1
