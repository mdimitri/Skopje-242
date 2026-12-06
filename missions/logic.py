"""Side-quest progression. All world positions use local metres, +y south."""

import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BRIEFS = Path(__file__).resolve().parent
ART = ROOT / "assets" / "side quests"
MULTIPLIERS = (1.3, 1.7, 2.5)
WALK_RANGE = 4.0
DRIVE_RANGE = 15.0
CALLOUT_RANGE = 24.0
_CALLOUT_CACHE = {}


def _trim_speech(text, limit=86):
    text = " ".join(text.split()).strip()
    if len(text) <= limit:
        return text
    cut = text[:limit - 1].rsplit(" ", 1)[0].rstrip(",;:-—– ")
    return (cut or text[:limit - 1]) + "…"


def _callout_line(path, mode, task_index=0, kind="talk"):
    """Return a short representative Macedonian callout sentence for a mission NPC."""
    ck = (str(path), mode, task_index, kind)
    cached = _CALLOUT_CACHE.get(ck)
    if cached is not None:
        return cached
    title, quote, headings = "", "", []
    for raw in path.read_text(encoding="utf-8-sig").splitlines():
        line = raw.strip()
        if line.startswith("# "):
            title = line[2:].strip()
        elif line.startswith("> ") and not quote:
            quote = line[2:].strip().strip("„“\"'»«")
        elif line.startswith("## "):
            headings.append(line[3:].strip())
    if mode == "offer":
        first = quote
        for sep in (". ", "! ", "? "):
            if sep in first:
                first = first.split(sep, 1)[0] + sep[0]
                break
        if first:
            pref = f"Еј! {first}"
            line = pref if len(pref) <= 86 else _trim_speech(first)
        else:
            line = _trim_speech(f"Еј, дојди ваму! Имам работа — {title}!")
    else:
        head = headings[task_index] if 0 <= task_index < len(headings) else title
        if kind == "choice":
            line = _trim_speech(f"Еј, дојди ваму! Време е да одлучиш — {head}!")
        else:
            line = _trim_speech(f"Еј, тука сум! Пријди да се договориме — {head}!")
    _CALLOUT_CACHE[ck] = line
    return line


def read_brief(path):
    """Read the title, intro and task sections from editable Markdown."""
    title = ""
    sections = [[]]
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if line.startswith("# "):
            title = line[2:].strip()
        elif line.startswith("## "):
            sections.append([line[3:].strip()])
        elif line:
            sections[-1].append(line)
    tasks = []
    for heading, *body in sections[1:]:
        tasks.append((heading, " ".join(line for line in body if not line.startswith("- ")),
                      tuple(line[2:] for line in body if line.startswith("- "))))
    return title, "\n".join(line.removeprefix("> ").strip() for line in sections[0]), tasks


def load_catalog():
    return json.loads((BRIEFS / "catalog.json").read_text(encoding="utf-8"))


def distance(position, target):
    return math.hypot(position[0] - target[0], position[1] - target[1])


def _join_speech(parts):
    out = []
    for raw in parts:
        part = raw.strip()
        if not part:
            continue
        tail = part.rstrip("„“\"'»«)")
        out.append(part if tail and tail[-1] in ".!?…" else part + ".")
    return " ".join(out)


class Missions:
    def __init__(self, world):
        self.world = world
        self.catalog = {q["id"]: q for q in load_catalog()
                        if all(abs(p[0]) < world.hx and abs(p[1]) < world.hy
                               for p in (q["start"], *(s["at"] for s in q["tasks"])))}
        self.cars = {}
        self.rivals = []
        self.enabled = True
        parking = {tuple(round(float(v), 2) for v in p[:2]): i for i, p in enumerate(world.parked)}
        self.parking = {parking[at] for q in self.catalog.values() if q.get("car")
                        and (at := tuple(round(v, 2) for v in q["start"][:2])) in parking}
        self.reset()

    def reset(self):
        self.done = set()
        self.closed = set()
        self.multiplier = 1.0
        self.active = None
        self.modal = None
        self.page = 0
        self.notice = ""
        self.notice_time = 0.0
        self._callout_key = None
        self._callout_cd = 0.0

    def save(self, sim):
        run = dict(self.active) if self.active else None
        if run and run["id"] in self.cars:
            car = self.cars[run["id"]]
            if car is sim.car:
                run["saved_car"] = True
            elif run.get("loan"):
                run["loan_pose"] = [car.x, car.y, car.h, car.health]
        return {"done": sorted(self.done), "closed": sorted(self.closed),
                "multiplier": self.multiplier, "active": run}

    def restore(self, sim, data):
        self.reset()
        if not isinstance(data, dict):
            return
        for field in ("done", "closed"):
            values = data.get(field)
            if isinstance(values, list):
                setattr(self, field, {v for v in values if isinstance(v, str) and v in self.catalog})
        mult = data.get("multiplier")
        if type(mult) in (float, int) and math.isfinite(mult) and mult >= 1:
            self.multiplier = float(mult)
        run = data.get("active")
        if not isinstance(run, dict):
            return
        key, index = run.get("id"), run.get("index")
        if not isinstance(key, str) or key not in self.catalog or key in self.done | self.closed:
            return
        if type(index) is not int or not 0 <= index < len(self.catalog[key]["tasks"]):
            return
        self.active = run
        if self.step()["kind"] == "tail" and run.get("chased"):
            run.pop("pursuit_spawned", None)
            run["lead"] = 0.0
        if run.pop("saved_car", False):
            self.cars[key] = sim.car

    def clear_entities(self, sim):
        for body in [*self.cars.values(), *self.rivals]:
            self.release(sim, body)
        self.cars.clear()
        self.rivals.clear()

    @staticmethod
    def release(sim, body):
        body.locked = False
        body.ctl = None
        body.quest_car = None
        if body is not sim.car and body in sim.bodies:
            sim.bodies.remove(body)
            if body.model is not None:
                sim.ev("free_model", model=body.model)

    def offer(self, key):
        return self.enabled and key not in self.done and key not in self.closed and (
            self.active is None or self.active["id"] != key)

    def pins(self, offers_only=False):
        if self.enabled:
            yield from (q["start"] for key, q in self.catalog.items()
                        if key not in self.done and key not in self.closed and (
                            not offers_only or self.offer(key)))

    def nearest_offer(self, pos):
        """Return (x, y) of the closest available mission offer to `pos`, or None."""
        if not self.enabled or self.active is not None:
            return None
        best_d, best_xy = math.inf, None
        px, py = pos[0], pos[1]
        for key, q in self.catalog.items():
            if not self.offer(key):
                continue
            x, y = q["start"][:2]
            d = (x - px) ** 2 + (y - py) ** 2
            if d < best_d:
                best_d, best_xy = d, (x, y)
        return best_xy

    def current(self):
        return self.catalog[self.active["id"]] if self.active else None

    def step(self):
        return self.current()["tasks"][self.active["index"]] if self.active else None

    def carried_item(self):
        """Return the 3D item_id currently carried by the player, or None."""
        if not self.enabled or not self.active:
            return None
        return self.active.get("carried")

    def destination(self):
        task = self.step()
        if not self.enabled or task is None:
            return None
        if task["kind"] == "board" and not self.active.get("loan"):
            return self.current()["start"][:2]
        if task["kind"] == "race":
            path = task["route"]
            return path[min(self.active.get("gate", 0), len(path) - 1)]
        if self.active.get("route") and task.get("alternate"):
            return task["alternate"]
        return task["at"]

    def brief(self, key):
        return read_brief(BRIEFS / f"{key}.md")

    def open(self, mode, key, page=0):
        self.modal = mode, key, self.brief(key)
        self.page = page

    def review(self):
        if self.active:
            self.open("review", self.active["id"], self.active["index"] + 1)

    def accept(self, key):
        if self.active or not self.offer(key):
            return
        self.active = {"id": key, "index": 0}
        self.review()

    def narration(self):
        """Return (cache_key, spoken_text) for the currently open modal, or (None, '')."""
        if self.modal is None:
            return None, ""
        mode, key, (title, intro, tasks) = self.modal
        page = self.page
        nkey = ("mission", mode, key, page)
        if mode == "abandon":
            text = ("Понудата ќе се повлече." if self.active and self.active.get("committed")
                    else "Можеш пак да ја прифатиш понудата.")
            return nkey, text
        if page == 0:
            return nkey, _join_speech([title, *intro.splitlines()])
        head, body, choices = tasks[page - 1]
        parts = [head, body]
        if mode == "choice" and choices:
            parts.extend(f"Избор {i + 1}: {label}" for i, label in enumerate(choices))
        return nkey, _join_speech(parts)

    def notify(self, message):
        self.notice, self.notice_time = message, 4.0

    def finish(self, sim):
        quest = self.current()
        run = self.active
        self.done.add(quest["id"])
        self.multiplier *= MULTIPLIERS[quest["difficulty"] - 1]
        base_cash = quest["cash"] + (quest.get("choice_cash", 0) if run.get("route") else 0)
        x, y = sim.focus()[:2]
        if hasattr(sim, "award"):
            cash = sim.award(base_cash, x, y, kind="mission", mission=True)
        else:
            cash = max(0, round(base_cash * self.multiplier))
            sim.money += cash
            sim.ev("pay", x=x, y=y, amount=cash, mission=True)
        if quest.get("item"):
            self.give(sim, quest["item"])
        self.notify(f"Завршена мисија  +{cash:,} ден.  (×{self.multiplier:,.2f})")
        self.end_run(sim)

    def end_run(self, sim):
        key = self.active["id"]
        if key in self.cars:
            self.release(sim, self.cars.pop(key))
        for body in self.rivals:
            self.release(sim, body)
        self.rivals.clear()
        self.active = None
        self.modal = None

    def fail(self, sim):
        if self.active is None:
            return
        if self.active.get("committed"):
            self.closed.add(self.active["id"])
            self.notify("Мисијата пропадна. Понудата е повлечена.")
        else:
            self.notify("Мисијата пропадна. Можеш да пробаш пак.")
        self.end_run(sim)

    def advance(self, sim):
        run = self.active
        if run["index"] + 1 == len(self.current()["tasks"]):
            self.finish(sim)
            return
        self.active = {k: v for k, v in run.items()
                       if k in ("id", "index", "committed", "route", "loan", "chased", "carried")}
        self.active["index"] += 1
        self.review()

    @staticmethod
    def give(sim, item):
        from actors import WEAPONS
        bag = sim.walker.guns if sim.walker is not None else sim.guns
        bag[item] = bag.get(item, 0) + WEAPONS[item][-1]

    @staticmethod
    def on_foot(sim):
        wk = sim.walker
        return sim.mode == "foot" and wk is not None and wk.health > 0 and wk.z < 1 and not (
            getattr(wk, "indoor", None) or sim.riding or sim.train_ride or sim.jack)

    def nearby_offer(self, sim):
        if not self.enabled or self.active or not self.on_foot(sim):
            return None
        p = sim.focus()[:2]
        height = sim.walker.az
        return next((key for key, q in self.catalog.items() if self.offer(key)
                     and distance(p, q["start"]) <= (5.0 if q.get("car") else WALK_RANGE)
                     and (height is None or abs(height - self.world.ground_y(*q["start"][:2])) < 2.5)), None)

    def at_step(self, sim, radius=WALK_RANGE):
        target = self.destination()
        if target is None or not self.on_foot(sim) or distance(sim.focus(), target) > radius:
            return False
        height = sim.walker.az
        return height is None or abs(height - self.world.ground_y(*target[:2])) < 2.5

    def requirements(self, sim, task):
        item = task.get("item")
        if item and (sim.walker is None or sim.walker.weapon != item or sim.walker.guns.get(item, 0) <= 0):
            from actors import WEAPONS
            return f"Избери {WEAPONS[item][0].lower()} со Tab."
        return ""

    def prompt(self, sim):
        if self.nearby_offer(sim):
            return "[F]  Отвори мисија"
        task = self.step()
        if task is None or not self.at_step(sim, 6 if task["kind"] == "board" else WALK_RANGE):
            return ""
        kind = task["kind"]
        if kind in ("target", "drive", "escape", "race", "tail", "park"):
            return ""
        if kind in ("basket", "warmup") and self.active.get("shooting"):
            return "[Space]  Шутирај"
        if kind == "hold" and self.active.get("watching"):
            return "Остани на означеното место"
        return self.requirements(sim, task) or {
            "look": "[F]  Разгледај", "get": "[F]  Земи", "talk": "[F]  Зборувај",
            "choice": "[F]  Избери", "tool": "[F]  Употреби алат", "crime": "[F]  Изврши задача",
            "board": "[F]  Влези во возилото", "hold": "[F]  Почни да набљудуваш",
            "basket": "[F]  Почни ја партијата", "warmup": "[F]  Почни со загревање",
        }[kind]

    def interact(self, sim):
        key = self.nearby_offer(sim)
        if key:
            self.open("offer", key)
            return True
        task = self.step()
        if task is None:
            return False
        kind = task["kind"]
        if kind in ("target", "drive", "escape", "race", "tail", "park") or not self.at_step(
                sim, 6 if kind == "board" else WALK_RANGE):
            return False
        if (error := self.requirements(sim, task)):
            self.notify(error)
            return True
        if kind in ("choice", "basket"):
            if not self.active.get("shooting"):
                self.open("choice", self.active["id"], self.active["index"] + 1)
        elif kind == "warmup":
            self.active.update(shooting=True, elapsed=0.0, score=0, shots=0)
        elif kind == "hold":
            self.active.update(watching=True, elapsed=0.0)
        elif kind == "board":
            body = self.cars.get(self.active["id"])
            if body is not None:
                if sim.car is not body:
                    body.locked = False
                    sim._board(body)
                self.active["loan"] = True
                if task.get("crime"):
                    self.crime(sim, "quest_theft", *self.current()["start"][:2])
                if not task.get("delivery"):
                    self.advance(sim)
        else:
            if task.get("give"):
                self.give(sim, task["give"])
            elif kind == "get":
                from .items import item_for_task
                item_id = item_for_task(self.active["id"], self.active["index"], task)
                if item_id:
                    self.active["carried"] = item_id
            if kind in ("tool", "crime") and task.get("crime"):
                self.crime(sim, task["crime"], *self.destination()[:2])
            self.advance(sim)
        return True

    def choose(self, sim, index):
        task = self.step()
        cost = task.get("cost", 0) if index else 0
        if sim.money < cost:
            self.notify(f"Ти требаат {cost} денари.")
            return
        sim.money -= cost
        if task.get("changes_route"):
            self.active["route"] = index
        self.modal = None
        if task["kind"] == "basket":
            self.active.update(shooting=True, elapsed=0.0, committed=True, score=0, shots=0)
        else:
            self.advance(sim)

    @staticmethod
    def crime(sim, kind, x, y):
        if sim.wanted is not None:
            sim.wanted.crime(kind, x, y)

    @staticmethod
    def new_car(sim, position, spec):
        from actors import Body
        body = Body(*position[:3], spec["kind"], spec["color"])
        body.az = sim.w.ground_y(body.x, body.y)
        body.set_health(spec.get("health", 100))
        body.fuel = 1.0
        sim.bodies.append(body)
        return body

    def sync_cars(self, sim, position):
        key = self.active["id"] if self.active else None
        for id_, quest in self.catalog.items():
            spec = quest.get("car")
            if not spec:
                continue
            body = self.cars.get(id_)
            if id_ == key and self.active.get("loan"):
                if body is None and (saved := self.active.pop("loan_pose", None)):
                    body = self.new_car(sim, saved, spec)
                    body.set_health(saved[3])
                    self.cars[id_] = body
                continue
            keep = (id_ == key or self.offer(id_)) and distance(position, quest["start"]) < 115
            if body is not None and (not keep or not body.alive or distance((body.x, body.y), quest["start"]) > 3.5):
                self.release(sim, body)
                self.cars.pop(id_)
                body = None
            if keep and body is None:
                body = self.new_car(sim, quest["start"], spec)
                body.quest_car, body.locked = id_, True
                self.cars[id_] = body

    def shot(self, a, b, player):
        """Return the segment fraction when a player projectile hits the mission prop."""
        task = self.step()
        if not player or task is None or task["kind"] != "target" or not self.enabled:
            return None
        x, y = self.destination()
        ax, ay = a
        dx, dy = b[0] - ax, b[1] - ay
        f = ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy or 1)
        if 0 <= f <= 1 and distance((ax + f * dx, ay + f * dy), (x, y)) <= 0.68:
            return f
        return None

    def hit_target(self, sim):
        task = self.step()
        if task and task["kind"] == "target":
            if task.get("crime"):
                self.crime(sim, task["crime"], *self.destination()[:2])
            self.advance(sim)

    def meter(self):
        run = self.active
        if not self.enabled or not run or not run.get("shooting"):
            return None
        elapsed, shots = run.get("elapsed", 0.0), run.get("shots", 0)
        position = 1 - abs((elapsed * (1.2 + 0.14 * shots)) % 2 - 1)
        return position, 0.38 + 0.15 * math.sin(shots * 1.8), run.get("score", 0), shots

    def basketball(self, sim, dt, shoot):
        run = self.active
        if not run.get("shooting"):
            return
        if not self.at_step(sim, 12):
            if self.step()["kind"] == "basket":
                self.fail(sim)
            else:
                run.pop("shooting", None)
            return
        run["elapsed"] += dt
        if not shoot:
            return
        position, middle, score, shots = self.meter()
        warmup = self.step()["kind"] == "warmup"
        # Six chances. The honest route aims for 11, and the agreed fix needs exactly 9.
        score += (1 if warmup else 3) if abs(position - middle) < .16 else (
            2 if not warmup and abs(position - middle) < .30 else 0)
        run.update(score=score, shots=shots + 1)
        achieved = score >= 11 if run.get("route") else score == 9
        if (warmup and score >= 2) or (not warmup and achieved):
            self.advance(sim)
        elif not warmup and (shots >= 5 or (not run.get("route") and score > 9)):
            self.fail(sim)

    def arrive_in_car(self, sim, pos, destination, task, stop=False):
        import vehicles
        return (sim.mode == "car" and sim.car.alive and sim.car.kind not in vehicles.FLY
                and (not task.get("loan") or sim.car is self.cars.get(self.active["id"]))
                and (not task.get("vehicle") or vehicles.STYLE[sim.car.kind] in task["vehicle"])
                and distance(pos, destination) <= task.get("radius", DRIVE_RANGE)
                and (not stop or sim.car.speed < 2.5))

    def callout_target(self, pos):
        """Return (mode, key, idx, x, y, kind, arch) for an interactive mission NPC within CALLOUT_RANGE, or None."""
        if not self.enabled:
            return None
        import vehicles
        walkers = sorted(vehicles.WALKERS)
        if self.active is not None:
            task = self.step()
            at = self.destination()
            if task and at and task["kind"] in ("talk", "choice") and not task.get("prop"):
                if distance(pos, at) <= CALLOUT_RANGE:
                    arch = walkers[(int(self.active["id"]) + self.active["index"] + 3) % len(walkers)]
                    return ("task", self.active["id"], self.active["index"], at[0], at[1], task["kind"], arch)
            return None
        best_d, best = CALLOUT_RANGE, None
        for key, q in self.catalog.items():
            if not self.offer(key) or q.get("car"):
                continue
            d = distance(pos, q["start"])
            if d <= best_d:
                best_d = d
                arch = walkers[q["arch"] % len(walkers)]
                best = ("offer", key, 0, q["start"][0], q["start"][1], "offer", arch)
        return best

    def update(self, sim, dt, shoot=False):
        if not self.enabled:
            return
        pos = sim.focus()[:2]
        self.notice_time = max(0.0, self.notice_time - dt)
        self._callout_cd = max(0.0, self._callout_cd - dt)
        self.sync_cars(sim, pos)
        if self.modal is None:
            tgt = self.callout_target(pos)
            if tgt is None:
                self._callout_key = None
            else:
                ck = (tgt[0], tgt[1], tgt[2])
                if ck != self._callout_key or self._callout_cd <= 0.0:
                    import vehicles
                    text = _callout_line(BRIEFS / f"{tgt[1]}.md", tgt[0], tgt[2], tgt[5])
                    who = vehicles.PED_NAMES[tgt[6]] if 0 <= tgt[6] < len(vehicles.PED_NAMES) else ""
                    sim.ev("shout", text=text, x=tgt[3], y=tgt[4], who=who, mission=True)
                    self._callout_key = ck
                    self._callout_cd = 12.0
        run, task = self.active, self.step()
        if task is None:
            return
        if any(event in ("busted", "respawn") for event, _ in sim.events) or (
                sim.walker is not None and sim.walker.health <= 0 and sim.walker.cause != "fight"):
            self.fail(sim)
            return
        loan = self.cars.get(run["id"])
        if run.get("loan") and loan is not None and (not loan.alive or loan not in sim.bodies):
            self.fail(sim)
            return
        kind, dest = task["kind"], self.destination()
        if kind in ("basket", "warmup"):
            self.basketball(sim, dt, shoot)
        elif kind == "hold" and run.get("watching"):
            if self.at_step(sim, 8):
                run["elapsed"] += dt
                if run["elapsed"] >= task.get("seconds", 5):
                    self.advance(sim)
            else:
                run.pop("watching", None)
        elif kind in ("drive", "park") or (kind == "board" and run.get("loan")):
            if self.arrive_in_car(sim, pos, dest, task, kind in ("park", "board")):
                self.advance(sim)
        elif kind == "race":
            limit = task.get("seconds", 45)
            if "remaining" not in run and sim.mode == "car":
                run["remaining"] = limit
                if task.get("one_shot"):
                    run["committed"] = True
            if "remaining" in run:
                run["remaining"] -= dt
                if run["remaining"] <= 0:
                    self.fail(sim)
                elif self.arrive_in_car(sim, pos, dest, task):
                    run["gate"] = run.get("gate", 0) + 1
                    if run["gate"] >= len(task["route"]):
                        self.advance(sim)
        elif kind == "tail":
            if run.get("chased") or self.arrive_in_car(sim, pos, dest, task):
                self.pursuit(sim, pos, dt, task)
        elif kind == "escape":
            if distance(pos, dest) <= DRIVE_RANGE and not (
                    sim.wanted and sim.wanted.active and (sim.wanted.level or sim.wanted.pending)):
                self.advance(sim)

    def pursuit(self, sim, pos, dt, task):
        run = self.active
        if not run.get("chased"):
            run.update(chased=True, committed=task.get("one_shot", False) or run.get("committed", False))
        if not self.rivals and not run.get("pursuit_spawned"):
            run["pursuit_spawned"] = True
            yaw = sim.car.h
            for gap in (26, 43):
                p = self.world.nearest_drive_point(pos[0] - math.cos(yaw) * gap,
                                                   pos[1] - math.sin(yaw) * gap, 25)
                if p and distance(p, pos) > 10:
                    car = self.new_car(sim, (*p[:2], yaw), {"kind": 4, "color": 0})
                    car.locked, car.empty = True, False
                    self.rivals.append(car)
        run["remaining"] = run.get("remaining", task.get("seconds", 60)) - dt
        if run["remaining"] <= 0:
            self.fail(sim)
            return
        close = False
        for car in self.rivals:
            if not car.alive or car not in sim.bodies:
                continue
            gap = distance((car.x, car.y), pos)
            close |= gap < 57.0
            angle = math.remainder(math.atan2(pos[1] - car.y, pos[0] - car.x) - car.h, math.tau)
            car.ctl = (1.0 if gap < 95 else 0.0, max(-1, min(1, -angle * 1.8)), gap < 3)
        run["lead"] = 0 if close else run.get("lead", 0.0) + dt
        if run["lead"] >= 2.0:
            for car in self.rivals:
                self.release(sim, car)
            self.rivals.clear()
            self.advance(sim)
